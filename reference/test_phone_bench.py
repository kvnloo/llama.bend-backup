"""Consumer-visible correctness gates for phone benchmark records."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from phone_bench import checked_generation, checked_matvec, parse_cpu_list

SAMPLE = """weights loaded in 4.400s
prompt ids: 31 23
  id 42  logit 100 0.5  t=0.200s
  id 43  logit 101 0.6  t=0.280s
text: sample
"""


class PhoneBenchTests(unittest.TestCase):
    def test_correct_tokens_keep_decode_separate_from_loading(self):
        result = checked_generation(SAMPLE, [42, 43], 2)
        self.assertEqual(result["generated_ids"], [42, 43])
        self.assertEqual(result["logit_bits"], [100, 101])
        self.assertEqual(result["prompt_tokens"], 2)
        self.assertEqual(result["decode_mean_ms"], 80.0)
        self.assertEqual(result["load_s"], 4.4)

    def test_wrong_or_incomplete_tokens_cannot_be_a_successful_benchmark(self):
        for expected, count in (([42, 99], 2), ([42, 43, 44], 3), ([42], 1)):
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(ValueError, "token"):
                    checked_generation(SAMPLE, expected, count)

    def test_backwards_clock_is_not_a_speedup(self):
        with self.assertRaisesRegex(ValueError, "not monotonic"):
            checked_generation(SAMPLE.replace("t=0.280s", "t=0.100s"), [42, 43], 2)

    def test_empty_or_missing_prompt_data_is_rejected(self):
        for raw in ("", SAMPLE.replace("prompt ids: 31 23\n", "")):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    checked_generation(raw, [42, 43], 2)

    def test_matvec_times_exclude_load_and_require_exact_output_bits(self):
        raw = "matvec_ms=200 repetitions=10 load_ms=25 checksum=8\nbits: 1 2\n"
        result = checked_matvec(raw, [1, 2], 10)
        self.assertEqual(result["matvec_mean_ms"], 20.0)
        self.assertEqual(result["load_s"], 0.025)
        for expected, repeats in (([1, 3], 10), ([1], 10), ([1, 2], 9)):
            with self.subTest(expected=expected, repeats=repeats):
                with self.assertRaises(ValueError):
                    checked_matvec(raw, expected, repeats)
        with self.assertRaises(ValueError):
            checked_matvec(raw.replace("matvec_ms=200", "matvec_ms=0"), [1, 2], 10)

    def test_affinity_ranges_are_exact_and_invalid_ranges_fail(self):
        self.assertEqual(parse_cpu_list("0-1,4,6-7"), {0, 1, 4, 6, 7})
        for raw in ("", "4-2", "-1", "0,,2", "a"):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    parse_cpu_list(raw)


if __name__ == "__main__":
    unittest.main()
