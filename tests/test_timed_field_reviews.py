import copy
import csv
import io
import unittest
from ras_workflow import bank_survey as banks, event_timing, quantity_return, validation_plan
from ras_workflow.coverage_study import validate_extension
from test_section_joint import fixture


class TimedReview(unittest.TestCase):
    def setUp(self):
        self.plan=dict(rs='200',profile='Flood',event='E',date='2020-06-20',role='holdout',
                       basis='Registered internal limit',tolerance_ft=.3,window_start='2020-06-20T10:00:00-06:00',
                       window_end='2020-06-20T10:15:00-06:00')
        self.geometry,self.sampler=fixture()
        self.xs=self.geometry['cross_sections'][0]
        self.row=dict(profile='Flood',event='E',date='2020-06-20',rs='200',side='left',edge='<0',
                      left_end='0',axis_unit='ft',survey_time='10:01',flow_time='10:03',clock_basis='-06:00',
                      source='Software regression worksheet',role='holdout',measurement_method='surveyed_edge',
                      total_method='independent_measurement',flow='20',flow_unit='cfs',edge_uncertainty='.2',accuracy_m='.4',
                      crs=self.geometry['horizontal_crs'],left_x=-10,left_y=-2,right_x=10,right_y=2)
        self.hyd={'Flood':[dict(rs='200',side='left',status='WET',depth_ft=.5)]}

    def check(self,changes=None):
        stream=io.StringIO(newline='')
        w=csv.DictWriter(stream,fieldnames=banks.COLUMNS);w.writeheader();w.writerow(dict(self.row,**(changes or {})))
        return banks.inspect(stream.getvalue(),self.hyd,self.geometry,[self.plan],{('Flood','200'):20.})[0]

    def test_survey_bound_and_checked_coordinates(self):
        r=self.check()
        self.assertEqual((r['extent'],r['located'],r['paired']),('OUTSIDE_UNBOUNDED',True,True))
        self.assertEqual(banks.selected([r],r)['side'],'left')
        for changes in [dict(survey_time='11:00'),dict(left_y='50'),dict(role='boundary'),dict(total_method='reconstruction'),
                        dict(accuracy_m=''),dict(edge_uncertainty=''),dict(clock_basis='local'),dict(flow=''),dict(flow='25')]:
            row=self.check(changes)
            with self.assertRaises(ValueError):banks.selected([row],row)
        self.assertEqual(self.check(dict(edge='<10'))['extent'],'BOUND_ONLY')
        self.assertEqual(self.check(dict(edge='.1'))['extent'],'UNCERTAIN_EDGE')
        self.assertEqual(self.check(dict(left_end=''))['extent'],'UNKNOWN_AXIS')

    def test_scoped_extension_leaves_other_bank_and_adjacent_sections_intact(self):
        bank=banks.selected([self.check()],self.check())
        geo=copy.deepcopy(self.geometry)
        # Shift the neighboring test section away so the selected left end can be extended.
        other=geo['cross_sections'][1]
        for p in other['cutline_xy']:p[1]+=60
        self.sampler.stamp(other)
        result=banks.extend_one(geo,self.sampler,120,bank,[dict(profile='Flood',rs='200',left_excess_ft=2.,wse_ft=2.)])
        self.assertEqual(result['checked_neighbors'],[100.])
        self.assertEqual(result['changes'][0]['right_added_ft'],0)
        self.assertGreater(result['changes'][0]['left_added_ft'],0)
        self.assertEqual(result['geometry']['cross_sections'][1],other)
        validate_extension(geo,result['geometry'],self.sampler,120,bank)
        self.assertEqual(result['search']['side'],'left')
        with self.assertRaises(ValueError):validate_extension(geo,result['geometry'],self.sampler,120,dict(bank,side='right'))
        geo['cross_sections'][0].pop('terrain_sampling')
        held=banks.extend_one(geo,self.sampler,120,bank,[dict(profile='Flood',rs='200',left_excess_ft=2.,wse_ft=2.)])
        self.assertFalse(held['changes'])

    def test_field_tasks_name_only_the_failed_pairing_checks_in_both_languages(self):
        from base64 import b64decode
        self.assertEqual(self.check()['pair_gaps'],[])
        for values,expected in [(dict(flow='25'),['FLOW_MISMATCH']), (dict(flow=''),['FIELD_FLOW']),
                                (dict(total_method='rating_curve'),['TOTAL_METHOD']),
                                (dict(survey_time='11:00',edge_uncertainty=''),['EDGE_PRECISION','WINDOW'])]:
            row=self.check(values)
            self.assertEqual(row['pair_gaps'],expected)
            export=list(csv.DictReader(io.StringIO(b64decode(banks.worksheet([row])).decode('utf-8-sig'))))[0]
            brief=banks.brief([row])[0]
            for code in expected:
                for index,lang in enumerate(('en','zh')):
                    message=banks.PAIR_GAPS[code][index]
                    self.assertIn(message,row['pair_details'][lang])
                    self.assertIn(message,export['pair_details_'+lang])
                    self.assertIn(message,brief[lang])

    def test_stage_score_uses_reserved_time_and_both_methods(self):
        hyd=dict(profiles=[dict(profile_id='Flood')])
        summary=dict(hydraulics=hyd,configuration={'production_scope':{'validation_plan':[self.plan]}})
        flows={('Flood',rs):20 for rs in ('100','200','300')}
        base=dict(event='E',date='2020-06-20',profile='Flood',location={'rs':'200'},role='holdout',kind='stage',
                  observed_ft=3.,model_ft=3.05,residual_ft=.05,uncertainty_ft=.1,flow_cfs=20.,
                  observed_at='2020-06-20T16:02:00Z',flow_at='2020-06-20T10:03:00-06:00',total_method='independent_measurement',
                  measurement_method='direct_stage')
        for change,state in [({},'WITHIN'),({'flow_at':'2020-06-20T19:00:00Z'},'PENDING'),({'observed_at':''},'PENDING'),
                             ({'total_method':'reconstruction'},'PENDING'),({'role':'boundary'},'BOUNDARY'),
                             ({'role':'calibration'},'CALIBRATION'),({'measurement_method':'flood_reconstruction'},'PENDING')]:
            self.assertEqual(validation_plan.score(summary,[dict(base,**change)],flows)[0]['state'],state)
        with self.assertRaises(ValueError):event_timing.window(dict(self.plan,window_end='2020-06-20T11:01'))

    def test_late_metadata_preserves_known_reading(self):
        old=dict(observed=7.,total_method='unknown',observed_at='',uncertainty=None)
        self.assertTrue(quantity_return.supplements(old,dict(old,uncertainty=.2,total_method='independent_measurement')))
        self.assertFalse(quantity_return.supplements(old,dict(old,observed=6.9)))
        self.assertFalse(quantity_return.supplements(dict(old,uncertainty=.2),dict(old,uncertainty=.1)))

    def test_same_bank_occupation_accepts_only_new_metadata(self):
        old=self.check(dict(edge_uncertainty='',source='survey'));new=self.check(dict(source='accuracy sheet'))
        first=banks.combine({},[old])
        combined=banks.combine(first,[new]);row=next(iter(combined.values()))
        self.assertTrue(row['paired'])
        self.assertEqual(row['source_history'],['survey','accuracy sheet'])
        self.assertEqual(banks.combine(combined,[new]),combined)
        self.assertFalse(next(iter(first.values()))['paired'])
        for change in [dict(edge='1'),dict(role='calibration'),dict(edge_uncertainty='.1')]:
            with self.assertRaises(ValueError):banks.combine(combined,[self.check(change)])

    def test_supplement_preview_save_and_replay(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from ras_workflow import app_core,common as c
        def sheet(**changes):
            stream=io.StringIO(newline='')
            w=csv.DictWriter(stream,fieldnames=banks.COLUMNS);w.writeheader();w.writerow(dict(self.row,**changes))
            return stream.getvalue()
        inspect=lambda summary,text:banks.inspect(text,self.hyd,self.geometry,[self.plan],{('Flood','200'):20.})
        with TemporaryDirectory() as tmp, patch.object(c,'ROOT',Path(tmp)),patch.object(app_core,'folder',return_value=Path(tmp)), \
             patch.object(app_core,'persist'),patch.object(app_core,'require_idle'),patch.object(banks,'review',side_effect=inspect):
            path=Path(tmp)/'summary.json';c.save(path,{});ref=c.item(path)
            model=dict(revision=0,summary=ref)
            def submit(**body):
                return banks.submit('test',dict(**body,revision=model['revision'],summary_hash=ref['sha256']))
            with patch.object(app_core,'model',return_value=model):
                original=sheet(edge_uncertainty='');supplement=sheet(source='accuracy appendix')
                for text in (original,supplement):
                    preview=submit(csv=text)
                    self.assertEqual(submit(csv=text,save=True,token=preview['token'])['solver_runs'],0)
                again=submit(csv=original)
                self.assertTrue(again['rows'][0]['paired'])
                submit(csv=original,save=True,token=again['token'])
                history=submit(history=True)['rows']
                self.assertEqual((len(history),model['revision']),(1,2))
                self.assertTrue(history[0]['paired'])
                self.assertEqual(len(history[0]['source_history']),2)
                with self.assertRaises(ValueError):submit(csv=sheet(edge='-3'))
                refs=[r['csv'] for r in model['bank_survey_returns']]
                self.assertTrue(c.intact(refs))
