import copy
import unittest
from unittest.mock import patch

from ras_workflow import edition_advice
from ras_workflow.common import digest


class EditionAdviceTests(unittest.TestCase):
    def setUp(self):
        self.h=dict(run_id='revision',model_type='river',profiles=[dict(profile_id='Q100',flow_cfs=500)])
        self.summary=dict(hydraulics=self.h)
        self.ref=dict(path='analysis',sha256=digest('test'))
        self.case=dict(source=self.ref,case='down_low',profile='Q100',paths=['boundary_slopes.downstream'],
            signed_peak_ft=.5,peak_rs='100.00',affected=[dict(rs='100.00',delta_ft=.5),dict(rs='400',delta_ft=.2)])
        self.question=dict(question='boundary',status='FIELD_REVIEW_BEFORE_ANOTHER_BATCH',threshold_ft=.15,cases=[self.case])

    def test_boundary_uses_confirmed_threshold_and_only_affected_stations(self):
        case=dict(id='down_low',changes=[dict(path='boundary_slopes.downstream',before=.01,after=.004)])
        studies=[dict(analysis=self.ref,cases=[case])]
        a=edition_advice.build(self.summary,question=self.question,studies=studies)
        self.assertEqual(a['choice'],'wait')
        evidence=a['rows'][1]['en']
        for value in ('0.01 → 0.004 ft/ft','+0.500 ft @ RS 100','0.15 ft','2 sections (RS 100, 400)'):
            self.assertIn(value,evidence)
        changed=edition_advice.build(self.summary,question=dict(self.question,threshold_ft=.2),studies=studies)
        self.assertNotEqual(a['token'],changed['token'])
        self.assertNotIn('200',evidence)

    def test_incomplete_or_untested_boundary_cannot_recommend_current(self):
        for status in ('INSUFFICIENT_EVIDENCE','FIELD_REVIEW_BEFORE_ANOTHER_BATCH'):
            self.assertEqual(edition_advice.build(self.summary,question=dict(self.question,status=status,cases=[]))['choice'],'wait')
        self.assertIsNone(edition_advice.build(self.summary,question=dict(self.question,question='roughness')))

    def test_split_requires_common_center_same_flow_and_material_share_change(self):
        water=dict(profile='Q100',station='201',previous=90.,current=90.2,location_status='SAME_CENTER')
        split=dict(station=201.,previous_percent=[2.,0.],current_percent=[50.,0.])
        finding=dict(kind='overbank_share',profile='Q100',station=201.,side='left')
        comp=dict(status='COMPARISON_NOT_ACCEPTANCE',parent=dict(summary=self.ref),sources=[self.ref],
                  review=dict(investigation=[finding]),cross_sections=[water],overbank_changes=dict(rows=[split]))
        parent=copy.deepcopy(self.h);parent['run_id']='original'
        with patch.object(edition_advice,'intact',return_value=True),patch.object(edition_advice,'read',return_value=dict(hydraulics=parent)):
            a=edition_advice.build(self.summary,comp)
            self.assertEqual(a['choice'],'parent')
            self.assertIn('2.00% → 50.00%',a['rows'][1]['en'])
            self.assertEqual(edition_advice.build(self.summary,comp,self.question)['choice'],'wait')
            split['current_percent'][0]=3.
            self.assertIsNone(edition_advice.build(self.summary,comp))
            split['current_percent'][0]=50.;water['location_status']='MOVED'
            self.assertIsNone(edition_advice.build(self.summary,comp))
            water['location_status']='SAME_CENTER';parent['profiles'][0]['flow_cfs']=450.
            self.assertIsNone(edition_advice.build(self.summary,comp))
