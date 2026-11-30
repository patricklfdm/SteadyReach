from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import sys
from ras_workflow import common as c, event_timing, steady_window as window, validation_plan as plan
from ras_workflow.method_review import samples
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from field_qualification import inputs,distribution_record


class SteadyWindowTest(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name)
        patch=mock.patch.object(c,'ROOT',root);patch.start();self.addCleanup(patch.stop)
        self.file=root/'event.csv'
        self.spec=dict(event='flood',date='2024-03-09',rs='2',profile='Q',role='holdout',basis='survey',
                       tolerance_ft=1,window_start='2024-03-09T23:50:00-06:00',window_end='2024-03-10T00:00:00-06:00')
        self.spec=event_timing.register({'validation_plan':[self.spec]}, {})['validation_plan'][0]

    def source(self,values,**changes):
        self.file.write_text('station,time,discharge,unit\n'+''.join(f'g,{stamp},{q},cfs\n' for stamp,q in values),encoding='utf8')
        source=dict(profile='Q',station='g',comparison=dict(event='flood',date='2024-03-09',rs='2',basis='field travel survey',
                    lag_minutes=5,travel_minutes=5,max_gap_minutes=10,max_deviation_pct=5)|changes,
                    source=dict(path='event.csv',sha256=c.sha(self.file)),source_sha256=c.sha(self.file))
        return dict(validation_plan=[self.spec],event_series=[source])

    def samples(self,values):
        return list(zip(('2024-03-10T05:40Z','2024-03-10T05:45Z','2024-03-10T05:55Z'),values))

    def test_window_crossing_midnight_and_unsteady_limbs(self):
        for v,expected in [([100,101,100],'SUPPORTED'),([90,95,100],'FLOW_CHANGED'),([100,96,85],'FLOW_CHANGED')]:
            scope=self.source(self.samples(v));a=window.assessment(scope,self.spec,100)
            self.assertEqual(a['code'],expected)
            self.assertEqual(a['samples'],3)
            e=dict(profile='Q',event='flood',date='2024-03-09',location={'rs':'2'},role='holdout',kind='stage',
                   observed_at=self.spec['window_start'],flow_at=self.spec['window_end'],measurement_method='direct_stage',
                   total_method='independent_measurement',model_ft=10.1,observed_ft=10,residual_ft=.1,uncertainty_ft=.1,flow_cfs=100)
            summary=dict(configuration=dict(production_scope=scope),hydraulics=dict(profiles=[dict(profile_id='Q')]))
            for edit,accepted in [({},expected=='SUPPORTED'),({'total_method':'reconstruction'},False),
                                  ({'role':'boundary'},False),({'flow_at':'2024-03-10T06:01Z'},False)]:
                score=plan.score(summary,[e|edit],{('Q','2'):100})[0]
                self.assertEqual(score['state']=='WITHIN',accepted)
    def test_coverage_integrity_and_legacy(self):
        scope=self.source(self.samples([100]*3),max_gap_minutes=9)
        self.assertEqual(window.assessment(scope,self.spec,100)['code'],'TIME_GAP')
        self.assertEqual(window.assessment(self.source(self.samples([100]*3),lag_minutes=-10),self.spec,100)['code'],'NO_COVERAGE')
        self.assertEqual(window.assessment({},self.spec,100)['code'],'NEED_SERIES')
        self.file.write_text('changed')
        with self.assertRaises(ValueError):window.assessment(scope,self.spec,100)
        self.assertIsNone(window.assessment(scope,{'profile':'Q'},100))
    def test_report_uses_native_section_and_approach_instead_of_nominal_discharge(self):
        from ras_workflow.method_review import conclusions
        scope=self.source(self.samples([100]*3))
        scope.update(delivery_quantity='road_flow',quantity_protocol=dict(self.spec))
        profile=dict(profile_id='Q',flow_cfs=100,headwater_rs='3.00')
        summary=dict(configuration=dict(production_scope=scope),hydraulics=dict(profiles=[profile]))
        with mock.patch.object(plan,'station_flows',return_value={('Q','2'):150,('Q','3'):100}) as native:
            rows=conclusions(summary,[],None)
            self.assertIn('departed',rows[0]['en'])
            self.assertIn('RS 3',rows[1]['zh'])
            self.assertIn('meets',rows[1]['en'])
            native.assert_called_once()
        pending=conclusions(summary,[],None)
        self.assertTrue(all('Verify the native discharge' in row['en'] for row in pending))
        self.assertIn('Preliminary',window.assessments(scope,[profile])[0][1]['en'])
        scope['calibration_dates']=[self.spec['date']]
        self.assertEqual(conclusions(summary,[],None),[])

    def test_local_date_can_fall_entirely_on_next_utc_day(self):
        from ras_workflow.method_review import describe
        scope=self.source(self.samples([100]*3))
        result=describe(self.file.read_bytes(),'2024-03-09','Q',100,scope['event_series'][0]['comparison'])
        self.assertEqual((result['day'],result['station']),('2024-03-09','g'))

    def test_csv_requires_explicit_time_and_consistent_station(self):
        with self.assertRaises(ValueError):samples(b'station,time,discharge,unit\ng,2024-01-01T01:00,10,cfs\n')
    def test_archived_engine_is_verified_without_replacing_live_code(self):
        from examples.field_checks.coverage_replay import registered_files
        original=b'archived source'
        directory=self.file.parent/'registered_code'/'ras_workflow';directory.mkdir(parents=True)
        path=directory/'inputs.py';path.write_bytes(original)
        ref=dict(path='ras_workflow/inputs.py',size_bytes=len(original),sha256=c.sha(path))
        self.assertTrue(registered_files(self.file.parent,[ref]))
        path.write_bytes(b'unknown edition')
        self.assertFalse(registered_files(self.file.parent,[ref]))
        self.assertFalse(registered_files(self.file.parent,[dict(ref,path='observations.json')]))

    def test_qualification_rejects_partial_and_changed_fixtures(self):
        folders=self.file.parent
        manifest=folders/'manifest.json'
        c.save(manifest,{});self.assertRaises(ValueError,inputs,manifest)
        c.save(manifest,{'status':'FIELD_CHECKS_PASSED'});self.assertRaises(ValueError,distribution_record,manifest,'abc')
