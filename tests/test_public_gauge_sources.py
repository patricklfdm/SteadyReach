"""Published design statistics and historical observations have different uses."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ras_workflow import app_acquisition, app_core, hydrology, intake, source_gauges
from ras_workflow.common import ROOT, item


class GaugeSourcesTests(unittest.TestCase):
    def setUp(self):
        self.site = dict(latitude=38., longitude=-107.)
        self.stat = dict(id=20, statisticGroupType={'code':'PFS'}, regressionType={'code':'WPK1AEP'},
                         value=1000, unitType={'abbreviation':'ft^3/s'}, citation={'title':'Study A'}, citationID=1)
        self.gauge = dict(code='01234567', agencyID=1, name='River at sample', statistics=[self.stat],
                          location=dict(type='Point', coordinates=[-107.,38.]))

    def test_exact_station_group_probability_unit_and_distance(self):
        self.gauge['statistics'] += [
            dict(self.stat, statisticGroupType={'code':'FDS'}), dict(self.stat, regressionType={'code':'YRSPK'}),
            dict(self.stat, unitType={'abbreviation':'ft'}), dict(self.stat, value=None), dict(self.stat, citation={}),
            dict(self.stat, regressionType={'code':'PK0_2AEP'}, unitType={'abbreviation':'m^3/s'}, value=1)]
        rows=source_gauges.frequency_rows(self.gauge, '01234567', self.site)
        self.assertEqual([r['period'] for r in rows], [100,500])
        self.assertAlmostEqual(rows[-1]['value'], 1/.3048**3)
        self.assertEqual(source_gauges.frequency_rows(self.gauge,'01234567',dict(latitude=39,longitude=-107)),[])
        with self.assertRaises(ValueError):
            source_gauges.frequency_rows(self.gauge,'1234567',self.site)

    def test_select_within_study_and_profile_only(self):
        rows=[dict(station='01234567',period=100,citation='A',method=m) for m in ('PK','WPK','RPK')]
        rows.extend([dict(rows[0],citation='B'),dict(rows[0],period=200)])
        choices=list(source_gauges.frequency_choices(rows))
        self.assertEqual([(r['method'],r['citation'],r['period']) for r in choices],
                         [('WPK','A',100),('PK','B',100),('PK','A',200)])

    def test_historical_observations_keep_old_datum_and_missing_flow(self):
        crest=dict(stage=8.2, flow=-9999, occurredTime='1992-05-01T00:00:00Z', olddatum=True, preliminary='P')
        flood=dict(stageUnits='ft',flowUnits='cfs',crests=dict(historic=[crest],recent=[crest]))
        document=dict(flood=flood,status={'forecast':dict(stage=15,flow=900)})
        rows=source_gauges.crest_rows(document)
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['stage'],rows[0]['flow'],rows[0]['old_datum'],rows[0]['qualifier']),(8.2,None,True,'P'))
        self.assertEqual(source_gauges.crest_rows(dict(status=document['status'])),[])

    def test_failure_does_not_replace_a_verified_snapshot_or_mask_no_match(self):
        with TemporaryDirectory(dir=ROOT) as directory:
            path=Path(directory)/'raw.json';path.write_text('{}')
            prior=dict(route='USGS_GageStats',matches=[{'station':'01234567'}],sources=[item(path)])
            failed=dict(route=prior['route'],status='LOOKUP_FAILED',failures=['timed out'],sources=[])
            cached=source_gauges.retain_failed_search(failed,prior,'saved date')
            self.assertEqual((cached['status'],cached['saved_at']),('SAVED_EVIDENCE','saved date'))
            empty=dict(failed,status='NO_PUBLISHED_ESTIMATE')
            self.assertIs(source_gauges.retain_failed_search(empty,prior,'date'),empty)
            path.write_text('changed')
            self.assertIs(source_gauges.retain_failed_search(failed,prior,'date'),failed)
            self.assertEqual(source_gauges.replay_search(prior,self.site)['matches'],[])

    def test_replay_reads_the_saved_response_and_can_recover_a_restored_file(self):
        import json
        with TemporaryDirectory(dir=ROOT) as directory:
            path=Path(directory)/'raw.json'
            raw=json.dumps(self.gauge).encode()
            path.write_bytes(raw)
            ref=dict(**item(path),url=source_gauges.GAGESTATS+self.gauge['code'])
            attempt=dict(route='USGS_GageStats',status='MATCH_CANDIDATE',matches=[],failures=[],sources=[ref])
            path.write_bytes(b'{}')
            missing=source_gauges.replay_search(attempt,self.site)
            self.assertEqual(missing['status'],'SOURCE_CHANGED')
            path.write_bytes(raw)
            restored=source_gauges.replay_search(missing,self.site)
            self.assertEqual(restored['status'],'MATCH_CANDIDATE')
            self.assertEqual(set(restored),set(attempt))
            self.assertEqual(restored['matches'][0]['value'],1000)

    def test_labelled_local_report_uses_profile_units_without_overwriting_user_input(self):
        report=('Delineation Point (Latitude, Longitude): 38, -107\n'
                'Peak-Flow Statistics Flow Report [region]\n'
                '1-percent AEP flood 1,250 ft^3/s\n0.2-percent AEP flood 2 m^3/s\n')
        with TemporaryDirectory(dir=ROOT) as directory, patch.object(app_core,'BASE',Path(directory)/'projects'):
            m=app_core.create(dict(title='Document parser test',route='coordinates',model_type='culvert',
                                   latitude=38,longitude=-107,flow_cfs=100))
            m['session']=intake.prepare(ROOT/m['project'],'q100')['session']
            app_acquisition.add_file(m,'flow.txt',report.encode())
            app_core.persist(m)
            with patch.object(app_acquisition,'discover',side_effect=AssertionError('local only')):
                app_acquisition.analyze(m['id'],network=False)
            snapshot=app_acquisition.snapshot(app_core.model(m['id']))
            self.assertEqual(snapshot['auto_filled'],[])
            self.assertEqual([c['value'] for c in snapshot['candidates']],[1250])
            self.assertTrue(snapshot['candidates'][0]['requires_applicability_review'])
            self.assertEqual(snapshot['documents'][0]['streamstats']['project_distance_m'],0)
            self.assertEqual(len(snapshot['documents'][0]['streamstats']['profiles']),2)
        ambiguous=hydrology.document_report(report+'1-percent AEP flood 5 cfs\n',self.site)
        self.assertEqual(ambiguous['profiles'],[])
        self.assertIn('Duplicate',ambiguous['applicability_review_items'][0])
        self.assertEqual(hydrology.document_report(report+report,self.site)['profiles'],[])
