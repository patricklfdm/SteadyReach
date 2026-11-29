import unittest
from unittest.mock import patch

from ras_workflow import crossing_choice, edition_advice, edition_history, river_review


class EditionLimits(unittest.TestCase):
    def test_culvert_working_choice_requires_each_end_and_road_output(self):
        group=dict(group_id=0,name='Box',shape='box',barrel_count=3,flow_cfs=430.,representative_barrel_flow_cfs=143.33)
        profile=dict(profile_id='Q100',flow_cfs=457.,metrics=dict(headwater_wse_ft=730.,roadway_flow_software_cfs=27.),culvert_groups=[group])
        controls=dict(missing=[],documented=True,groups=1)
        summary=dict(configuration=dict(model_type='culvert',acceptance_geometry=dict(crossing=controls),revision_origin={'project_id':'source'}),
                     hydraulics=dict(run_id='new',profiles=[profile]))
        pairs=[dict(profile='Q100',metric=k,previous=v,current=v,change=0.,location_status='SAME_CENTER')
               for k,v in profile['metrics'].items()]
        comp=dict(status='COMPARISON_NOT_ACCEPTANCE',parent=dict(summary=dict(path='old')),rows=pairs,sources=[])
        with patch.object(crossing_choice,'intact',return_value=True),patch.object(crossing_choice,'read',return_value=summary):
            def advice(): return edition_advice.build(summary,comp)
            self.assertEqual(advice()['choice'],'current')
            self.assertTrue(any('430.000 → 430.000' in r['en'] for r in advice()['rows']))
            controls.update(documented=False,missing=['g.structure.groups.0.ds_invert_ft'])
            self.assertEqual(advice()['choice'],'wait')
            self.assertIn('group 1 outlet',advice()['rows'][1]['en'])
            controls.update(documented=True,missing=[])
            pairs[1]['change']=None
            profile['metrics']['roadway_flow_software_cfs']=None
            self.assertEqual(advice()['choice'],'wait')
            self.assertTrue(any('— cfs' in r['en'] for r in advice()['rows']))

    def test_multiflow_exclusions_are_specific_to_event_and_station(self):
        def summary(q):
            return dict(hydraulics=dict(profiles=[dict(profile_id=n,flow_cfs=v) for n,v in q]))
        old=summary([('Q50',10),('Q100',20),('Q200',30),('August',12)])
        new=summary([('Q50',10),('Q100',20),('Q200',35),('August',12)])
        def native(s,name):
            if name=='August':return {}
            return {100.:(70.,.3,.1),200.:(71.,.4,.1)}
        with patch('ras_workflow.lateral_coverage.hydraulic_context',side_effect=native):
            delta=river_review.overbank_changes(old,new,{'100':dict(location_status='SAME_CENTER'),'200':dict(location_status='MOVED')})
        self.assertEqual([(r['profile'],r['station']) for r in delta['rows']],[('Q100',100.),('Q50',100.)])
        limits=edition_history.comparison_limits(dict(status='COMPARISON_NOT_ACCEPTANCE',overbank_changes=delta))
        en=' '.join(r['en'] for r in limits)
        for value in ('Q200. Profile or discharge differs','Q50 · RS 200','August. Native floodplain table unavailable'):
            self.assertIn(value,en)

    def test_corrupt_prior_evidence_cannot_generate_advice(self):
        summary=dict(configuration=dict(revision_origin=dict(hydraulic_limits=[dict(path='absent')])),
                     hydraulics=dict(run_id='r',model_type='river'))
        with self.assertRaisesRegex(ValueError,'Restore'):
            edition_advice.build(summary)
