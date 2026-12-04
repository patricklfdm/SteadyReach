"""Operator controls and reporting regressions. Native evidence is checked separately."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ras_workflow.common import ROOT,read
from ras_workflow.report_decision import edition_tests
from pagosa_demo import session
from pagosa_demo.dependencies import DIRECT
from pagosa_demo.steps import IDS,defaults,validate
from pagosa_demo.sources import verify

class PagosaDemoTests(unittest.TestCase):
    def setUp(self):
        scratch=ROOT/'status'/'scratch';scratch.mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=scratch);self.addCleanup(self.temp.cleanup)
        self.patcher=patch.object(session,'BASE',Path(self.temp.name));self.patcher.start();self.addCleanup(self.patcher.stop)
        self.sid=session.new()

    def test_one_instruction_one_transition(self):
        s=session.view(self.sid);v=s['inputs']
        session.change(self.sid,s['revision'],'scope',v,'save')
        edited=session.view(self.sid)
        self.assertEqual(edited['done'],[])
        with self.assertRaises(ValueError):session.change(self.sid,s['revision'],'scope',v)
        with self.assertRaises(ValueError):session.change(self.sid,edited['revision'],'sources',{})
        session.change(self.sid,edited['revision'],'scope',v)
        after=session.view(self.sid);self.assertEqual((after['status'],after['next_step']),('paused','sources'))
        self.assertEqual(after['receipts'][0]['inputs'],v)
        self.assertEqual(after['input_owners'],['scope'])
        with self.assertRaises(ValueError):session.change(self.sid,edited['revision'],'scope',v)
        self.assertEqual(session.view(self.sid)['done'],after['done'])

    def test_failure_retry_and_branch_preserve_evidence(self):
        s=session.view(self.sid)
        with patch.object(session,'stage',side_effect=ValueError('bad source')):
            with self.assertRaises(ValueError):session.change(self.sid,s['revision'],'scope',s['inputs'])
        s=session.view(self.sid)
        self.assertFalse(s['done']);self.assertEqual(s['next_step'],'scope');self.assertIn('bad source',s['error'])
        v=dict(s['inputs'],latitude=37.2666);session.change(self.sid,s['revision'],'scope',v)
        after=session.view(self.sid);receipt=after['done'][0]
        session.change(self.sid,after['revision'],'scope',{},'rewind')
        branched=session.view(self.sid);self.assertEqual(branched['inputs'],v)
        self.assertEqual(branched['history'][0]['archived'],[receipt])
        self.assertTrue((ROOT/receipt['path']).is_file())

    def test_scenario_contracts(self):
        self.assertEqual(set(IDS),set(DIRECT))
        for name in ('up_low','up_high','down_low','down_high'):
            v=defaults(name,{})
            with self.assertRaises(ValueError):validate(name,{'multiplier':1},v)
            validate(name,v,v)
        with self.assertRaises(ValueError):session.folder('../pg_demo')
        with self.assertRaises(ValueError):validate('map_plan',dict(contour_interval_ft=2,map_margin_fraction=1),defaults('map_plan',{}))

    def test_unchanged_wse_is_a_result_in_both_languages(self):
        data=dict(edition_sensitivity=[dict(max_abs_matched_xs_change_ft=0)]*4,edition_spacing=[dict(profile='Q100',last_two_max_xs_deltas_ft=[.3301,1.2739])])
        for cn in (True,False):
            lines=list(edition_tests(data,cn));self.assertIn('0.000 ft',lines[0]);self.assertIn('0.330 / 1.274',lines[1])
        self.assertEqual(list(edition_tests({},False)),[])

if __name__=='__main__':unittest.main()
