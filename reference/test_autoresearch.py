"""Screening is never confirmation; failed mechanisms cannot be rescued by pooling."""
from pathlib import Path
import json
import tempfile
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from phone_autoresearch import decision, candidate_bank, load_plan
from campaign_runner import canonical_hash


def summary(purpose='exploratory', saving=10, gate=False, complete=True):
    metrics = {'wall_ms': {'median_saving_pct': saving, 'min_saving_pct': saving,
                           'meets_primary_5pct_gate': gate}}
    return {'purpose': purpose, 'completion': {'complete': complete}, 'failures': [],
            'cases': {'decode128': {'paired': {'candidate': {'metrics': metrics}}},
                      'decode512': {'paired': {'candidate': {'metrics': metrics}}}}}


class ResearchDecisionTests(unittest.TestCase):
    def test_incomplete_batch_stays_pending_and_failed_child_halts(self):
        self.assertEqual(decision('confirmation', summary('confirmatory', gate=True, complete=False)), 'pending')
        result = summary()
        result['failures'] = [{'error': 'wrong IDs'}]
        self.assertEqual(decision('screen', result), 'halt')

    def test_screen_only_admits_fresh_confirmation_never_qualifies(self):
        self.assertEqual(decision('screen', summary()), 'confirmation')
        self.assertEqual(decision('screen', summary(saving=4.9)), 'rejected')
        result = summary()
        result['cases']['decode128']['paired']['candidate']['metrics']['wall_ms']['min_saving_pct'] = -1
        self.assertEqual(decision('screen', result), 'rejected')

    def test_both_lengths_and_independent_replication_are_required(self):
        result = summary('confirmatory', gate=True)
        self.assertEqual(decision('confirmation', result), 'replication')
        self.assertEqual(decision('replication', result), 'qualified_local')
        result['cases']['decode512']['paired']['candidate']['metrics']['wall_ms']['meets_primary_5pct_gate'] = False
        self.assertEqual(decision('confirmation', result), 'rejected')
        self.assertEqual(decision('replication', result), 'rejected')

    def test_bank_uses_observed_prime_cores_and_excludes_failed_layer_policy(self):
        bank = candidate_bank(list(range(8)), [6, 7])
        self.assertTrue(any(row['candidate']['cpus'] == [6, 7] for row in bank))
        self.assertTrue(any(row['candidate'].get('opts') == [0, 5, 0, 0] for row in bank))
        self.assertFalse(any(row['candidate'].get('opts', [])[:2] == [2, 5] for row in bank))
        with self.assertRaises(ValueError):
            candidate_bank([0, 1, 4, 5], [])
        restricted = candidate_bank([0, 1, 4, 5], [4, 5])
        self.assertTrue(all(set(row['candidate']['cpus']) <= {0, 1, 4, 5} for row in restricted))

    def test_changed_frozen_plan_is_not_a_resumable_new_experiment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = {'schema': 1, 'primary': 'wall_ms'}
            (root / 'plan.sha256').write_text(canonical_hash(original))
            (root / 'plan.json').write_text(json.dumps(original | {'primary': 'peak_rss'}))
            with self.assertRaises(ValueError):
                load_plan(root)


if __name__ == '__main__':
    unittest.main()
