import base64
import csv
import io
import unittest

from ras_workflow.bank_coverage import summary_row
from ras_workflow.evidence_extent import build


class EventClaims(unittest.TestCase):
    def test_selected_comparison_replaces_default_only_for_same_quantity_and_profile(self):
        profiles=[dict(profile_id=s,flow_cfs=20,metrics={'roadway_flow_software_cfs':3}) for s in ('event','design')]
        hyd=dict(run_id='frozen',model_type='culvert',profiles=profiles)
        for state in ('missing','met','exceeded'):
            choice=dict(profile='event',quantity='overtopping',state=state,observed_wet=True,event='flood')
            rows=build(dict(hydraulics=hyd),dict(purpose='review'),[],[choice])
            for profile in ('event','design'):
                scope=[r for r in rows if r['profile']==profile]
                states={r['quantity']:r['state'] for r in scope}
                self.assertEqual(len(states),len(scope))
                self.assertEqual(states['overtopping'],state if profile=='event' else 'MODELED_ONLY')
                self.assertEqual(states['road_flow'],'MODELED_ONLY')
                self.assertEqual(states['crossing_balance'],'MISSING_COMPONENT')
                self.assertEqual(states['headwater'],'NO_REGISTERED_HOLDOUT')

    def test_dependent_balance_remains_identifiable(self):
        profile=dict(profile_id='x',flow_cfs=20,qa={'flow_balance_residual_cfs':0},
                     metrics=dict(roadway_flow_software_cfs=3,culvert_total_flow_cfs=17),
                     culvert_total_flow_basis='DERIVED_Q_TOTAL_MINUS_OBSERVED_Q_WEIR')
        rows=build(dict(hydraulics=dict(model_type='culvert',profiles=[profile])),dict(purpose='review'),[])
        balance=next(r for r in rows if r['quantity']=='crossing_balance')
        self.assertEqual(balance['state'],'DERIVED_BALANCE')

    def test_distinct_banks_and_readable_offline_worksheet(self):
        left=dict(rs='421',side='left',stage_ft=20,end_ft=19.5,depth_ft=.5,status='WET')
        right=dict(left,side='right',end_ft=21,depth_ft=-1,status='DRY')
        rec=summary_row(dict(run_id='native'),'=profile',[left,right])
        raw=base64.b64decode(rec['worksheet']).decode('utf-8-sig')
        rows=list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual([(r['bank'],r['status']) for r in rows],[('left','WET'),('right','DRY')])
        self.assertEqual(rows[0]['profile'],"'=profile")
        self.assertIn('left RS 421',rec['en'])
        self.assertIn('右侧均高于水位',rec['zh'])
        self.assertIsNone(summary_row({},'missing',None)['worksheet'])
