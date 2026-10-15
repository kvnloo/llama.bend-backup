"""Screening is never confirmation; failed mechanisms cannot be rescued by pooling."""
from pathlib import Path
import fcntl
import os
import json
import tempfile
import signal
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from phone_autoresearch import decision, candidate_bank, load_plan, main, bind_budget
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
            candidate_bank([0], [])
        restricted = candidate_bank([0, 1, 4, 5], [4, 5])
        self.assertTrue(all(set(row['candidate']['cpus']) <= {0, 1, 4, 5} for row in restricted))

    def test_restricted_budget_only_adds_distinct_head_attention_and_layer_isolations(self):
        bank = candidate_bank([0, 1, 4, 5], [])
        opts = [row['candidate'].get('opts') for row in bank]
        self.assertIn([0, 5, 0, 0], opts)
        self.assertIn([0, 0, 0, 1], opts)
        self.assertIn([1, 0, 0, 0], opts)
        self.assertNotIn([2, 5, 0, 0], opts)
        self.assertTrue(all(set(row['candidate']['cpus']) <= {0, 1, 4, 5} for row in bank))

    def test_budget_can_be_narrower_than_current_app_allowance_without_widening(self):
        before = os.sched_getaffinity(0)
        self.addCleanup(os.sched_setaffinity, 0, before)
        budget = sorted(before)[:1]
        bind_budget(budget)
        self.assertEqual(os.sched_getaffinity(0), set(budget))
        with self.assertRaises(ValueError):
            bind_budget([max(before) + 1000])

    def test_changed_frozen_plan_is_not_a_resumable_new_experiment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = {'schema': 1, 'primary': 'wall_ms'}
            (root / 'plan.sha256').write_text(canonical_hash(original))
            (root / 'plan.json').write_text(json.dumps(original | {'primary': 'peak_rss'}))
            with self.assertRaises(ValueError):
                load_plan(root)

    def test_duplicate_service_refusal_preserves_active_progress(self):
        self.addCleanup(signal.signal, signal.SIGTERM, signal.getsignal(signal.SIGTERM))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = {'state': 'running', 'candidate': 'full-mask-four-workers'}
            (root / 'status.json').write_text(json.dumps(active))
            with (root / 'service.lock').open('a') as lease:
                fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with patch('phone_autoresearch.require_phone'), patch.object(sys, 'argv', ['research', 'run', '--out', str(root)]):
                    with self.assertRaises(SystemExit) as failure:
                        main()
            self.assertEqual(failure.exception.code, 1)
            self.assertEqual(json.loads((root / 'status.json').read_text()), active)


if __name__ == '__main__':
    unittest.main()
