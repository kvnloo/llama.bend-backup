"""Real subprocess safety tests, not model-performance evidence."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from campaign_runner import run_manifest, plan_trials


class AutoresearchRunnerTests(unittest.TestCase):
    def fixture(self, root, code):
        return {'schema': 1, 'seed': 7, 'warmups': 0, 'rounds': 1, 'label': 'safety-fixture',
                'lock': str(root / 'lock'), 'stop_on_failure': True,
                'budget': {'timeout_s': 5, 'memory_mb': 256, 'min_free_mb': 1, 'max_output_mb': 1},
                'cases': [{'id': 'case', 'variants': [{'id': 'a', 'argv': [sys.executable, '-c', code],
                    'cwd': str(root), 'validation': {'kind': 'stdout_sha256',
                    'sha256': hashlib.sha256(b'ok\n').hexdigest()}}]}]}

    def test_native_child_inherits_mask_parent_restored_and_receipt_attests_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before = os.sched_getaffinity(0)
            cpu = min(before)
            code = f'import os,time;time.sleep(.12);assert os.sched_getaffinity(0)=={{{cpu}}};print("ok")'
            manifest = self.fixture(root, code)
            manifest['cases'][0]['variants'][0]['cpus'] = [cpu]
            self.assertEqual(run_manifest(manifest, root / 'out'), 0)
            self.assertEqual(os.sched_getaffinity(0), before)
            event = json.loads((root / 'out/journal.jsonl').read_text().splitlines()[-1])
            self.assertIs(event['affinity_held'], True)
            self.assertEqual(event['observed_affinity_masks'], [[cpu]])

    def test_correctness_failure_stops_before_another_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.fixture(root, 'from pathlib import Path;Path("a").touch();raise SystemExit(7)')
            manifest['cases'][0]['variants'].append({**manifest['cases'][0]['variants'][0], 'id': 'b',
                'argv': [sys.executable, '-c', 'from pathlib import Path;Path("b").touch();raise SystemExit(7)']})
            first = plan_trials(manifest)[0]['variant']
            self.assertEqual(run_manifest(manifest, root / 'out'), 1)
            self.assertTrue((root / first).exists())
            self.assertFalse((root / ('b' if first == 'a' else 'a')).exists())

    def test_stop_file_prevents_child_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stop = root / 'STOP'
            stop.touch()
            manifest = self.fixture(root, 'from pathlib import Path;Path("launched").touch();print("ok")')
            manifest['stop_file'] = str(stop)
            self.assertEqual(run_manifest(manifest, root / 'out'), 2)
            self.assertFalse((root / 'launched').exists())
            event = json.loads((root / 'out/journal.jsonl').read_text().splitlines()[-1])
            self.assertEqual(event['reason'], 'stop_requested')

    def test_negative_cooldown_cannot_bypass_pause_contract(self):
        manifest = self.fixture(ROOT, 'print("ok")')
        manifest['cooldown_s'] = -1
        with self.assertRaises(ValueError):
            plan_trials(manifest)

    def test_cpu_ceiling_pauses_real_busy_child_without_altering_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code = '\n'.join(('import time', 'start=time.process_time()', 'while time.process_time()-start < .2: pass', 'print("ok")'))
            manifest = self.fixture(root, code)
            manifest['budget']['cpu_target_pct'] = 50
            manifest['cases'][0]['variants'][0]['cpus'] = [min(os.sched_getaffinity(0))]
            self.assertEqual(run_manifest(manifest, root / 'out'), 0)
            event = json.loads((root / 'out/journal.jsonl').read_text().splitlines()[-1])
            self.assertGreater(event['cpu_throttled_s'], 0)
            self.assertEqual(event['cpu_target_pct'], 50)
            self.assertEqual(event['stdout_sha256'], hashlib.sha256(b'ok\n').hexdigest())


if __name__ == '__main__':
    unittest.main()
