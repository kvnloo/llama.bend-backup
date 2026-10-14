"""A noisy, incomplete or numerically changed comparison cannot claim a win."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from phone_summary import paired


def samples():
    rows = []
    for pair in range(5):
        for arm, mean in (("A", 100.0), ("B", 90.0)):
            rows.append({"tag": f"confirm-128-pair{pair}-{arm}", "decode_mean_ms": mean,
                         "generated_ids": [42], "logit_bits": [100], "load_s": 1.0,
                         "peakRssKiB": 1000, "affinityHeld": True})
    return rows


class PairedAcceptanceTests(unittest.TestCase):
    def test_one_regressing_pair_rejects_a_positive_median(self):
        rows = samples()
        rows[-1]["decode_mean_ms"] = 120.0
        result = paired(rows, 128)
        self.assertEqual(result["medianPairedImprovementPercent"], 10.0)
        self.assertEqual(result["minPairedImprovementPercent"], -20.0)
        self.assertFalse(result["meetsFivePercentPairedDecodeThreshold"])

    def test_missing_or_duplicate_arm_is_not_five_complete_pairs(self):
        with self.assertRaises(ValueError):
            paired(samples()[:-1], 128)
        with self.assertRaises(ValueError):
            paired(samples() + [samples()[0]], 128)

    def test_changed_bits_or_unknown_affinity_rejects_apparent_speedup(self):
        for key, value in (("logit_bits", [101]), ("affinityHeld", None)):
            rows = samples()
            rows[-1][key] = value
            self.assertFalse(paired(rows, 128)["meetsFivePercentPairedDecodeThreshold"])


if __name__ == "__main__":
    unittest.main()
