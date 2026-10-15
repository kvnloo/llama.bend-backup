"""Thread-count evidence cannot silently mix masks, binaries or trial arms."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from phone_summary import thread_confirmation


def receipts():
    rows = []
    for tokens in (128, 512):
        for pair in range(5):
            for arm, threads, mean in (('A', 8, 100.0), ('B', 4, 90.0)):
                rows.append({
                    'tag': f'confirm-{tokens}-pair{pair}-{arm}',
                    'threads': threads, 'tokens': tokens, 'mode': 'generation',
                    'environment': 'Android / Arch ARM proot',
                    'requestedCpus': [0, 1, 4, 5], 'initialAffinity': [0, 1, 4, 5],
                    'command': ['stdbuf', '-oL', '/project/.scratch/gen', '--threads', str(threads),
                                '/project/data/smollm2-135m', 'Once upon a time', str(tokens)],
                    'executableSha256': 'same-native-binary', 'sourceHead': 'same-code-head',
                    'sourceHashes': {'llama/main.bend': 'same-source'},
                    'correctness': 'reference-token-identical', 'prompt_tokens': 4,
                    'generated_ids': [42] * tokens, 'logit_bits': [100] * tokens,
                    'decode_mean_ms': mean, 'load_s': 1.0, 'peakRssKiB': 1000,
                    'affinityHeld': True,
                })
    return rows


class ThreadConfirmationTests(unittest.TestCase):
    def aggregate(self, rows):
        scratch = ROOT / '.scratch'
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            path = Path(directory) / 'thread-confirm.jsonl'
            path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
            return thread_confirmation(path)

    def test_complete_same_binary_pairs_keep_lengths_separate(self):
        result = self.aggregate(receipts())
        self.assertEqual(result['acceptedTrials'], 20)
        self.assertEqual(result['comparison']['controlThreads'], 8)
        self.assertEqual(result['comparison']['candidateThreads'], 4)
        self.assertEqual([row['tokens'] for row in result['confirm']], [128, 512])
        self.assertTrue(all(row['meetsFivePercentPairedDecodeThreshold'] for row in result['confirm']))

    def test_mixed_masks_binaries_sources_or_worker_labels_are_rejected(self):
        for key, value in (('requestedCpus', list(range(8))), ('executableSha256', 'other-binary'),
                           ('sourceHashes', {'llama/main.bend': 'other-source'}), ('threads', 8)):
            with self.subTest(key=key):
                rows = receipts()
                rows[-1][key] = value
                with self.assertRaises(ValueError):
                    self.aggregate(rows)
        rows = receipts()
        rows[-1]['command'][-2] = 'different prompt'
        with self.assertRaises(ValueError):
            self.aggregate(rows)

    def test_missing_duplicate_and_truncated_trials_are_rejected(self):
        for rows in (receipts()[:-1], receipts() + [copy.deepcopy(receipts()[0])]):
            with self.assertRaises(ValueError):
                self.aggregate(rows)
        rows = receipts()
        rows[-1]['generated_ids'].pop()
        with self.assertRaises(ValueError):
            self.aggregate(rows)

    def test_bit_changes_unknown_affinity_and_slow_pair_do_not_qualify(self):
        for key, value in (('logit_bits', [101] * 512), ('affinityHeld', None), ('decode_mean_ms', 120.0)):
            with self.subTest(key=key):
                rows = receipts()
                rows[-1][key] = value
                self.assertFalse(self.aggregate(rows)['confirm'][1]['meetsFivePercentPairedDecodeThreshold'])


if __name__ == '__main__':
    unittest.main()
