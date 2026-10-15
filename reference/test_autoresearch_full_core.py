"""CPU headroom is a ceiling, not fabricated utilization or dummy load."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from campaign_runner import cpu_pause_seconds
from phone_autoresearch import full_core_bank


class FullCoreTests(unittest.TestCase):
    def test_full_core_variants_use_all_allowed_workers_and_masks(self):
        for cpus in (list(range(8)), [0, 1, 4, 5]):
            bank = full_core_bank(cpus)
            for row in bank:
                for role in ('control', 'candidate'):
                    self.assertEqual(row[role]['threads'], len(cpus))
                    self.assertEqual(row[role]['cpus'], cpus)
                self.assertNotEqual(row['control']['opts'], row['candidate']['opts'])

    def test_95_percent_ceiling_adds_only_required_pause(self):
        self.assertAlmostEqual(cpu_pause_seconds(1.6, .2, 8, 95), .010526315789, places=9)
        self.assertEqual(cpu_pause_seconds(.8, .2, 8, 95), 0)
        self.assertEqual(cpu_pause_seconds(1.6, .2, 8, 100), 0)
        self.assertAlmostEqual(cpu_pause_seconds(.4, .1, 4, 95), .005263157895, places=9)

    def test_invalid_capacity_is_rejected_not_silently_unlimited(self):
        for cores, percent in ((0, 95), (8, 0), (8, 101), (8, float('nan'))):
            with self.assertRaises(ValueError):
                cpu_pause_seconds(1, 1, cores, percent)


if __name__ == '__main__':
    unittest.main()
