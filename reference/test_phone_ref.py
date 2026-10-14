"""Guard the experiment oracle's rounding order, including rotated tails."""
import unittest
import numpy as np
from phone_ref import four_sum_ones


class PhoneRefTests(unittest.TestCase):
    def test_four_accumulators_are_not_a_sequential_reduction(self):
        weights = np.array([[1e20, 1, -1e20, 1, 3, 5, 7, 11]], dtype=np.float32)
        result = four_sum_ones(weights)
        self.assertEqual(result.view(np.uint32).tolist(), [0])
        sequential = np.float32(0)
        for value in weights[0]:
            sequential = np.float32(sequential + value)
        self.assertEqual(float(sequential), 27.0)

    def test_rotated_tail_matches_released_dotr_not_left_to_right(self):
        weights = np.array([[1e20, -1e20, 1], [1, 2, 3]], dtype=np.float32)
        self.assertEqual(four_sum_ones(weights).tolist(), [0.0, 6.0])


if __name__ == "__main__":
    unittest.main()
