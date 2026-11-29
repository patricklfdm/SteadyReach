import unittest
from unittest.mock import patch

from ras_workflow.edition_brief import build
from ras_workflow.hydraulic_triage import recommendation, disposition


class OperatingActionTest(unittest.TestCase):
    def test_measured_failure_overrides_an_inherited_survey_and_stays_visible(self):
        summary = dict(configuration={},hydraulics=dict(model_type='river',run_id='saved',profiles=[]))
        issue = dict(tool='observations',profile='Peak')
        decision = dict(en='Review',zh='核对',rows=[dict(state='exceeded',action=issue,en='Local stage',zh='本地水位',
                     field_check=dict(rs='450',profile='Peak',residual_ft=-1.2,limit_ft=1))])
        convergence = dict(threshold_ft=.1,rows=[dict(profile='Peak',status='NOT_CONVERGED')])
        later = dict(threshold_ft=.2,rows=[dict(profile='Other',status='STABLE_AT_REVIEW_THRESHOLD')])
        retained = dict(investigation=dict(code='VERIFY_BARREL_INVERTS'))
        with patch('ras_workflow.issue_followup.baseline_choice',return_value=retained):
            result = build(summary,decision,[],studies=[dict(convergence=convergence),dict(convergence=later)])
        self.assertEqual(result['operating_action']['mode'],'STOP')
        self.assertIn('RS 450',result['rows'][1]['en'])
        self.assertIn('0.1 ft',result['rows'][1]['en'])
        self.assertIn(result['operating_action'],result['rows'][:result['first_row_count']])

    def test_missing_case_only_for_matching_profile_and_side(self):
        row = dict(state='missing',action=dict(tool='sensitivity',profile='q'),en='Boundary',zh='边界')
        decision = dict(en='',zh='',rows=[row],use_limits=[dict(profile='other',side='downstream',complete=False)])
        issue = recommendation(decision)
        self.assertEqual(disposition(issue,decision)['mode'],'REVIEW')
        record = decision['use_limits'][0]
        record['profile']='q'
        self.assertEqual(disposition(issue,decision)['mode'],'RUN')
        record['complete']=True
        self.assertEqual(disposition(issue,decision)['mode'],'REVIEW')

    def test_field_return_can_lead_to_rescore_without_recomputing(self):
        for code in ('VERIFY_BARREL_INVERTS','VERIFY_OUTLET_INFLUENCE','VERIFY_FLOW_PATH'):
            result=disposition(dict(code=code),{})
            self.assertEqual(result['mode'],'FIELD')
            self.assertIn('复核原运行',result['zh'])
