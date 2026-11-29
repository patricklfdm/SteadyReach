import unittest
from ras_workflow.purpose_acceptance import evaluate


class FieldExtent(unittest.TestCase):
    def test_modeled_zero_and_absent_road_flow_are_distinct(self):
        profiles=[dict(profile_id='Q1',metrics={'roadway_flow_software_cfs':0}),dict(profile_id='Q2')]
        summary=dict(hydraulics=dict(model_type='culvert',run_id='run',profiles=profiles))
        extent=evaluate(summary)['evidence_extent']
        self.assertEqual([(r['profile'],r['state']) for r in extent if r['quantity']=='road_flow'],
                         [('Q1','MODELED_ONLY'),('Q2','MISSING_NATIVE')])
        self.assertTrue(all(r['run']=='run' for r in extent))
        self.assertFalse(any(r['state']=='WITHIN' for r in extent))
