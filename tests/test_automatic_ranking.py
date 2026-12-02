import copy
import unittest

from ras_workflow.automatic_ranking import rank_versions
from ras_workflow.automatic_review import token


def edition(name, water=700., share=.2, *, warnings=3, wet=0, critical=1, errors=0, missing=False):
    return dict(id=name, summary={}, hdf={}, native_file={}, flows={'Q100': 500.}, scope={'purpose':'screening'},
                model_type='river', stages={'Q100':{'100':water}}, jumps=[], missing_shares=['Q100'] if missing else [],
                shares={'Q100':{} if missing else {'100':[share,.1]}}, messages={},
                metrics=dict(errors=errors,wet_ends=wet,affected_locations=critical,critical=critical,
                             numerical=warnings-critical,low_ends=wet,warnings=warnings))


class AutomaticRankingTests(unittest.TestCase):
    def test_bent_overbank_cut_uses_actual_segments_and_one_crossing(self):
        from ras_workflow.section_joint import flow_crossing
        river = [[0, 0], [2, 0], [4, 0]]
        self.assertAlmostEqual(flow_crossing([[0, 3], [2, 0], [2, -2]], river), 2.)
        self.assertIsNone(flow_crossing([[0, 1], [2, -1], [4, 1]], river))
        self.assertIsNone(flow_crossing([[0, 1], [1, 0], [3, 0]], river))

    def test_fewer_messages_do_not_outweigh_unverified_head_change_on_dry_editions(self):
        rows=rank_versions([edition('baseline'),edition('fine',700.6,warnings=1)])
        self.assertEqual([r['id'] for r in rows],['baseline','fine'])
        self.assertTrue(rows[1]['stage_sensitive'])

    def test_lateral_change_detected_with_flat_profile(self):
        rows=rank_versions([edition('baseline'),edition('narrow_overbank',share=.42,warnings=1)])
        self.assertTrue(rows[0]['recommended'])
        self.assertEqual(rows[0]['id'],'baseline')
        self.assertAlmostEqual(rows[1]['split_difference']['delta_points'],22)
        self.assertEqual(rows[1]['split_difference']['side'],'left')

    def test_one_blank_side_preserves_the_other_native_flow(self):
        original,trial=edition('baseline'),edition('trial')
        original['shares']['Q100']['100']=[None,.2]
        trial['shares']['Q100']['100']=[None,.5]
        row=rank_versions([original,trial])[1]
        self.assertEqual(row['split_difference']['side'],'right')
        self.assertAlmostEqual(row['split_difference']['delta_points'],30)

    def test_verified_dry_extension_beats_truncated_original(self):
        rows=rank_versions([edition('baseline',wet=2),edition('extended',700.62,warnings=4)])
        self.assertEqual(rows[0]['id'],'extended')
        self.assertTrue(rows[0]['stage_sensitive'])
        self.assertEqual(sum(r['recommended'] for r in rows),1)

    def test_invalid_versions_and_missing_lateral_data(self):
        rows=rank_versions([edition('baseline',errors=1),edition('rerun',errors=2)])
        self.assertFalse(any(row['recommended'] for row in rows))
        rows=rank_versions([edition('baseline'),edition('unknown',warnings=0,critical=0,missing=True)])
        self.assertEqual(rows[0]['id'],'baseline')
        self.assertIsNone(rows[1]['split_difference'])

    def test_same_reference_stations_discharge_and_use_required(self):
        original=edition('baseline')
        for change in ({'flows':{'Q100':501.}}, {'scope':{'purpose':'review'}}, {'stages':{'Q100':{}}}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                rank_versions([original,dict(edition('candidate'),**change)])
        self.assertEqual(rank_versions([original,dict(copy.deepcopy(original),id='repeat')])[0]['id'],'baseline')

    def test_receipt_invalidated_by_revision_or_different_native_summary(self):
        m=dict(id='one',revision=3,summary={'sha256':'a'})
        self.assertNotEqual(token(m),token(dict(m,revision=4)))
        self.assertNotEqual(token(m),token(dict(m,summary={'sha256':'b'})))
