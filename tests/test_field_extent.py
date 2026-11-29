import unittest
from ras_workflow.purpose_acceptance import evaluate


class FieldExtent(unittest.TestCase):
    def test_holdout_uses_station_discharge_for_profiles_with_flow_changes(self):
        from ras_workflow.evidence_extent import build
        h=dict(model_type='river',run_id='test',profiles=[dict(profile_id='Q',flow_cfs=300)])
        point=dict(profile='Q',rs='200',role='holdout',event='event',date='2026-01-01',state='WITHIN',
                   flow_cfs=220,residual_ft=.2,uncertainty_ft=.1,tolerance_ft=.5)
        stage=build(dict(hydraulics=h),dict(purpose='review'),[point])[0]
        self.assertEqual(stage['flow_cfs'],220)
        self.assertIn('220 cfs',stage['zh'])
        self.assertNotIn('300 cfs',stage['en'])

    def test_modeled_zero_and_absent_road_flow_are_distinct(self):
        profiles=[dict(profile_id='Q1',metrics={'roadway_flow_software_cfs':0}),dict(profile_id='Q2')]
        summary=dict(hydraulics=dict(model_type='culvert',run_id='run',profiles=profiles))
        extent=evaluate(summary)['evidence_extent']
        self.assertEqual([(r['profile'],r['state']) for r in extent if r['quantity']=='road_flow'],
                         [('Q1','MODELED_ONLY'),('Q2','MISSING_NATIVE')])
        self.assertTrue(all(r['run']=='run' for r in extent))
        self.assertFalse(any(r['state']=='WITHIN' for r in extent))
