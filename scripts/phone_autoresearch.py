#!/usr/bin/env python3
"""Local configuration research; no source mutation, model API or remote writes.

Reuse downstream PR #4's frozen runner/summary rather than a second trial engine.
Screening chooses only a fresh confirmation, never a winner. Failed policies are
not retuned or pooled. A finite novel hypothesis bank ends instead of p-hacking.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import platform
import signal
import struct
import subprocess
import sys
import time

import campaign_runner as runner
from campaign_summary import summarize
from phone_bench import parse_cpu_list, status_values

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'data/smollm2-135m'
STAGES = ('smoke', 'screen', 'confirmation', 'replication')
REVIEWED_HEAD = '4efda835bc4cba8240aed7d3b1fcec3b5b96ffe2'
SOURCES = [ROOT / path for path in (
    'scripts/phone_autoresearch.py', 'scripts/campaign_runner.py', 'scripts/campaign_summary.py',
    'scripts/phone_bench.py', 'scripts/latency_report.py', 'llama/main.bend', 'demo/gen.bend',
    'demo/phone_gen.bend', 'reference/models.py')]


def write_json(path, value):
    temporary = path.with_suffix('.tmp')
    with temporary.open('w') as output:
        json.dump(value, output, indent=2, sort_keys=True, allow_nan=False)
        output.write('\n'); output.flush(); os.fsync(output.fileno())
    temporary.replace(path)


def require_phone():
    if platform.machine() != 'aarch64' or 'android' not in platform.release().lower():
        raise ValueError('requires local native ARM64 Android kernel; no remote/x86 phone claims')
    if 'Arch Linux ARM' not in Path('/etc/os-release').read_text():
        raise ValueError('requires existing Arch ARM guest')
    tracer = int(status_values(os.getpid()).get('TracerPid', '0'))
    if not tracer or 'proot' not in Path(f'/proc/{tracer}/comm').read_text():
        raise ValueError('proot tracer not established')


def native(path):
    with path.open('rb') as binary:
        header = binary.read(20)
    if header[:6] != b'\x7fELF\x02\x01' or len(header) != 20 or struct.unpack_from('<H', header, 18)[0] != 183:
        raise ValueError(f'not native AArch64: {path}')


def topology():
    allowed = sorted(os.sched_getaffinity(0))
    policies = []
    for path in sorted(Path('/sys/devices/system/cpu/cpufreq').glob('policy*')):
        try:
            cpus = sorted(set(parse_cpu_list(path.joinpath('related_cpus').read_text().strip().replace(' ', ','))) & set(allowed))
            maximum = int(path.joinpath('cpuinfo_max_freq').read_text())
        except (OSError, ValueError):
            continue
        if cpus:
            policies.append({'cpus': cpus, 'max_khz': maximum})
    prime = []
    if len({row['max_khz'] for row in policies}) > 1:
        maximum = max(row['max_khz'] for row in policies)
        prime = sorted(cpu for row in policies if row['max_khz'] == maximum for cpu in row['cpus'])
    return {'allowed_cpus': allowed, 'prime_cpus': prime, 'policies': policies,
            'kernel': list(platform.uname()), 'environment': 'Android / Arch ARM proot'}


def candidate_bank(allowed, prime):
    """Distinct untested phone mechanisms, not the rejected EPYC/phone sweeps."""
    allowed, prime = sorted(allowed), sorted(prime)
    default = {'threads': len(allowed), 'cpus': allowed}
    bank = []
    def add(name, hypothesis, candidate, control=None, parent=None):
        bank.append({'id': name, 'hypothesis': hypothesis, 'control': control or default,
                     'candidate': candidate, 'parent': parent})
    if len(allowed) > 4:
        add('full-mask-four-workers', 'worker count with all currently available cores, unlike the old imposed mask',
            {'threads': 4, 'cpus': allowed})
    efficient = sorted(set(allowed) - set(prime))
    if prime:
        mixed = sorted(efficient[-2:] + prime)
        if mixed != allowed:
            add('mixed-prime-affinity', 'two observed prime cores plus two efficiency cores',
                {'threads': len(mixed), 'cpus': mixed})
        if efficient:
            add('efficiency-affinity', 'memory-bandwidth throughput without prime-core work migration',
                {'threads': len(efficient), 'cpus': efficient})
    pair = prime[:2] if len(prime) >= 2 else allowed[-2:]
    if len(pair) == 2:
        prefix = 'prime' if prime else 'budget'
        head_control = {'threads': 2, 'cpus': pair, 'opts': [0, 0, 0, 0]}
        parent = f'{prefix}-head-only-five'
        add(parent, 'closeout-proposed head-only scheduling; layers and attention remain sequential',
            {'threads': 2, 'cpus': pair, 'opts': [0, 5, 0, 0]}, head_control)
        for depth in (2, 4, 6):
            add(f'{prefix}-head-only-{depth}', 'head-grain neighbor only after independent parent qualification',
                {'threads': 2, 'cpus': pair, 'opts': [0, depth, 0, 0]}, head_control, parent=parent)
        add(f'{prefix}-attention-only', 'isolate attention forks; layer and tied-head bands remain sequential',
            {'threads': 2, 'cpus': pair, 'opts': [0, 0, 0, 1]}, head_control)
        add(f'{prefix}-layer-only-one', 'isolate a single layer fork with unchanged sequential head and attention',
            {'threads': 2, 'cpus': pair, 'opts': [1, 0, 0, 0]}, head_control)
    if prime:
        for cpu in prime:
            add(f'single-prime-{cpu}', 'newly accessible prime-core serial inference, not an efficiency-core rerun',
                {'threads': 1, 'cpus': [cpu]})
    if not bank:
        raise ValueError('no novel eligible hypothesis; do not repeat exhausted four-core sweeps')
    return bank


def full_core_bank(cpus):
    """Prespecified whole-model band variations; every arm uses the full budget."""
    cpus = sorted(cpus)
    if not cpus:
        raise ValueError('full-core profile requires available CPUs')
    control = {'threads': len(cpus), 'cpus': cpus, 'opts': [4, 5, 0, 1]}
    return [{'id': f'full-core-bands-{layer}-{head}',
             'hypothesis': 'full-core band balance, one scheduling dimension changed',
             'control': control,
             'candidate': {'threads': len(cpus), 'cpus': cpus, 'opts': [layer, head, 0, 1]},
             'parent': None}
            for layer, head in ((3, 5), (5, 5), (6, 5), (4, 4), (4, 6))]


def decision(stage, summary):
    if summary['failures']:
        return 'halt'
    if not summary['completion']['complete']:
        return 'pending'
    if stage == 'smoke':
        return 'screen'
    metrics = [case['paired']['candidate']['metrics'].get('wall_ms') for case in summary['cases'].values()]
    if not metrics or any(row is None for row in metrics):
        raise ValueError('missing preregistered total-wall primary')
    if stage == 'screen':
        return ('confirmation' if all(row['median_saving_pct'] >= 5 and row['min_saving_pct'] > 0
                                      for row in metrics) else 'rejected')
    if summary['purpose'] != 'confirmatory' or any(not row['meets_primary_5pct_gate'] for row in metrics):
        return 'rejected'
    return 'replication' if stage == 'confirmation' else 'qualified_local'


def frozen_oracles():
    independent = [int(word) for word in (MODEL / 'phone-oracles/decode512.ids').read_text().split()]
    oracles, paths = {}, []
    stock_hash = runner.file_hash(ROOT / '.scratch/gen')
    for count, journal in ((32, 'affinity.jsonl'), (128, 'thread-confirm.jsonl'), (512, 'thread-confirm.jsonl')):
        records = [json.loads(line) for line in (ROOT / '.scratch/phone' / journal).read_text().splitlines()]
        row = next(row for row in records if row['tokens'] == count and row['correctness'] == 'reference-token-identical'
                   and row['executableSha256'] == stock_hash and row['affinityHeld'] is True)
        for path in (ROOT / 'llama/main.bend', ROOT / 'demo/gen.bend'):
            if row['sourceHashes'][str(path)] != runner.file_hash(path):
                raise ValueError('historical baseline source changed; recreate a checked baseline, not new goldens')
        path = Path(row['stdout']); raw = path.read_bytes().decode('utf-8')
        prefix, separator, suffix = raw.partition('\ntext: ')
        if not separator or not suffix.endswith('\n'):
            raise ValueError('missing complete original baseline text')
        tokens = [runner.TOKEN.fullmatch(line) for line in prefix.splitlines() if runner.TOKEN.fullmatch(line)]
        prompt = next(runner.PROMPT.fullmatch(line) for line in prefix.splitlines() if runner.PROMPT.fullmatch(line))
        expected = {'prompt_ids': [int(word) for word in prompt[1].split()],
                    'generated_ids': [int(match[1]) for match in tokens],
                    'logit_bits': [int(match[2]) for match in tokens],
                    'text': suffix[:-1], 'requested_tokens': count}
        if expected['generated_ids'] != independent[:count] or len(expected['generated_ids']) != count:
            raise ValueError('native baseline differs from independent pinned PyTorch IDs')
        runner.validate_generation(raw, expected)
        oracles[str(count)] = expected
        paths.append(path)
    return oracles, paths


def initialize(out, cpus=None, full_core=False, cpu_target=None):
    require_phone()
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'plan.json').exists():
        raise ValueError('plan exists: use run to resume; do not overwrite evidence')
    hardware = topology()
    cpu_budget = sorted(parse_cpu_list(cpus)) if cpus else hardware['allowed_cpus']
    if not cpu_budget or not set(cpu_budget) <= set(hardware['allowed_cpus']):
        raise ValueError('requested frozen CPU budget is not currently available')
    for name in ('gen', 'phone-gen'):
        native(ROOT / '.scratch' / name)
    checkpoint = json.loads((MODEL / 'phone-oracles/manifest.json').read_text())
    if runner.file_hash(MODEL / 'hf/model.safetensors') != checkpoint['checkpointSha256']:
        raise ValueError('public checkpoint hash changed')
    oracles, raw_paths = frozen_oracles()
    files = set(SOURCES + raw_paths + [ROOT / '.scratch/gen', ROOT / '.scratch/phone-gen',
                MODEL / 'phone-oracles/manifest.json', MODEL / 'phone-oracles/decode512.ids'])
    files.update(path for path in MODEL.iterdir() if path.is_file())
    files.update((MODEL / 'w').glob('*.bin'))
    files.update((MODEL / 'hf').glob('*'))
    files = sorted(path for path in files if path.is_file())
    plan = {'schema': 1, 'hardware': hardware, 'cpu_budget': cpu_budget,
            'profile': 'full-core' if full_core else 'hypotheses', 'model': str(MODEL), 'prompt': 'Once upon a time',
            'source_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'reviewed_downstream_head': REVIEWED_HEAD,
            'guidance': ['https://github.com/kvnloo/llama.bend/issues/1',
                         'https://github.com/kvnloo/llama.bend/issues/3',
                         'https://github.com/kvnloo/llama.bend/pull/4'],
            'excluded': ['failed layer-depth-2/head-5 policy', 'failed four-worker layer-2/head-3 policy',
                         'prefill skipping', 'loader zero-band reuse', 'grouped owned-array reader',
                         'packed compiler/model triage', 'GPU', 'quantization', 'source mutation'],
            'candidates': full_core_bank(cpu_budget) if full_core else candidate_bank(cpu_budget, sorted(set(hardware['prime_cpus']) & set(cpu_budget))),
            'oracles': oracles, 'inputs': [{'path': str(path), 'sha256': runner.file_hash(path)} for path in files],
            'budget': {'timeout_s': 600, 'memory_mb': 1536, 'min_available_mb': 768,
                       'min_free_mb': 4096, 'max_output_mb': 8, 'poll_s': .2,
                       'cpu_target_pct': cpu_target,
                       'deadline_unix': time.time() + 12 * 3600},
            'max_trials': 240, 'cooldown_s': 30, 'batch_pause_s': 120,
            'lock': str(ROOT.parent / '.llama-bend-benchmark.lock'), 'seed': 20261015}
    write_json(out / 'plan.json', plan)
    (out / 'plan.sha256').write_text(runner.canonical_hash(plan) + '\n')
    print(json.dumps({'state': 'planned_not_executed', 'candidate_count': len(plan['candidates']),
                      'out': str(out), 'hardware': hardware, 'cpu_budget': cpu_budget}, indent=2), flush=True)


def load_plan(out):
    plan = json.loads((out / 'plan.json').read_text())
    if runner.canonical_hash(plan) != (out / 'plan.sha256').read_text().strip():
        raise ValueError('frozen plan changed; preserve old evidence and create a distinct plan')
    return plan


def manifest_for(plan, candidate, stage, out, selection):
    counts = (32,) if stage in ('smoke', 'screen') else (128, 512)
    cases = []
    for count in counts:
        variants = []
        for role in ('control', 'candidate'):
            config = candidate[role]
            executable = ROOT / '.scratch' / ('phone-gen' if 'opts' in config else 'gen')
            argv = ['stdbuf', '-oL', str(executable), '--threads', str(config['threads']),
                    plan['model'], plan['prompt'], str(count)]
            argv += [str(value) for value in config.get('opts', [])]
            variants.append({'id': role, 'argv': argv, 'cpus': config['cpus'], 'cwd': str(ROOT),
                             'stdout_buffering': 'stdbuf-line-identical-arms',
                             'validation': {'kind': 'generation', 'expected': plan['oracles'][str(count)]}})
        cases.append({'id': f'decode{count}', 'variants': variants})
    return {'schema': 1, 'seed': plan['seed'] + STAGES.index(stage),
            'warmups': 0 if stage == 'smoke' else 1, 'rounds': 1 if stage == 'smoke' else 3 if stage == 'screen' else 5,
            'label': f"Android / Arch ARM proot:{candidate['id']}:{stage}",
            'purpose': 'confirmatory' if stage in ('confirmation', 'replication') else 'exploratory',
            'primary_metric': 'wall_ms', 'selection_manifest_sha256': selection,
            'lock': plan['lock'], 'budget': plan['budget'], 'inputs': plan['inputs'],
            'cooldown_s': plan['cooldown_s'], 'stop_on_failure': True, 'stop_file': str(out / 'STOP'),
            'provenance': {'plan_sha256': runner.canonical_hash(plan), 'hypothesis': candidate['hypothesis'],
                           'source_head': plan['source_head'], 'model': 'public pinned SmolLM2-135M'},
            'cases': cases}


def inspect(plan, out):
    """Derive state from revalidated raw journals, not a trusted best-score cache."""
    completed, states, finished = {}, [], 0
    for candidate in plan['candidates']:
        parent = candidate.get('parent')
        if parent and completed.get(parent) != 'qualified_local':
            completed[candidate['id']] = 'skipped_parent_unqualified'
            states.append({'candidate': candidate['id'], 'state': completed[candidate['id']]})
            continue
        selection = None
        for stage in STAGES:
            manifest = manifest_for(plan, candidate, stage, out, selection)
            directory = out / 'batches' / candidate['id'] / stage
            if not (directory / 'manifest.json').exists():
                return {'state': 'pending', 'states': states, 'finished_trials': finished}, (candidate, stage, manifest, directory)
            stored = json.loads((directory / 'manifest.json').read_text())
            if runner.canonical_hash(stored) != runner.canonical_hash(manifest):
                raise ValueError('batch manifest differs from frozen research plan')
            if not (directory / 'journal.jsonl').exists():
                return {'state': 'pending', 'states': states, 'finished_trials': finished}, (candidate, stage, manifest, directory)
            result = summarize(directory)
            events = [json.loads(line) for line in (directory / 'journal.jsonl').read_text().splitlines()]
            finished += sum(event['event'] == 'finished' for event in events)
            specs = {(case['id'], variant['id']): variant for case in manifest['cases'] for variant in case['variants']}
            for event in events:
                if event['event'] == 'finished' and event['status'] == 'passed':
                    expected_mask = [sorted(specs[(event['case'], event['variant'])]['cpus'])]
                    if event.get('affinity_held') is not True or event.get('observed_affinity_masks') != expected_mask:
                        raise ValueError('passing phone evidence lacks requested child affinity')
            action = decision(stage, result)
            if action == 'halt':
                return {'state': 'halted_failure', 'states': states, 'finished_trials': finished,
                        'candidate': candidate['id'], 'stage': stage}, None
            if action == 'pending':
                return {'state': 'pending', 'states': states, 'finished_trials': finished}, (candidate, stage, manifest, directory)
            write_json(directory / 'summary.json', result)
            selection = runner.canonical_hash(manifest)
            if action in ('rejected', 'qualified_local'):
                completed[candidate['id']] = action
                states.append({'candidate': candidate['id'], 'state': action, 'stage': stage,
                               'summary': str(directory / 'summary.json')})
                break
    return {'state': 'exhausted', 'states': states, 'finished_trials': finished}, None


def status(out, value):
    value = value | {'updated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                     'environment': 'Android / Arch ARM proot', 'production_defaults_changed': False,
                     'thermal_ceiling_qualified': False}
    write_json(out / 'status.json', value)
    print(json.dumps(value, sort_keys=True), flush=True)


def bind_budget(cpus):
    requested = set(cpus)
    if not requested or not requested <= os.sched_getaffinity(0):
        raise ValueError('frozen CPU budget unavailable; preserve this hardware context')
    os.sched_setaffinity(0, requested)
    if os.sched_getaffinity(0) != requested:
        raise ValueError('frozen CPU budget not established')


def run(out, batches):
    require_phone()
    with (out / 'service.lock').open('a') as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan = load_plan(out)
        # An explicitly imposed budget may remain stable while Android widens its app cpuset.
        bind_budget(plan['cpu_budget'])
        runner.verify_inputs(plan)
        print(f'AUTORESEARCH_READY {out}', flush=True)
        executed = 0
        while True:
            current, action = inspect(plan, out)
            if action is None:
                status(out, current)
                return 1 if current['state'] == 'halted_failure' else 0
            candidate, stage, manifest, directory = action
            if (out / 'STOP').exists():
                status(out, current | {'state': 'stopped_by_user'})
                return 0
            if time.time() >= plan['budget']['deadline_unix']:
                status(out, current | {'state': 'deadline_exhausted'})
                return 0
            remaining = len(runner.plan_trials(manifest))
            if (directory / 'journal.jsonl').exists():
                rows = [json.loads(line) for line in (directory / 'journal.jsonl').read_text().splitlines()]
                remaining -= len({row['key'] for row in rows if row['event'] == 'finished' and row['status'] == 'passed'})
            if current['finished_trials'] + remaining > plan['max_trials']:
                status(out, current | {'state': 'trial_budget_exhausted'})
                return 0
            status(out, current | {'state': 'running', 'candidate': candidate['id'], 'stage': stage})
            code = runner.run_manifest(manifest, directory)
            if code:
                current, _ = inspect(plan, out)
                status(out, current | {'state': 'halted_failure' if code == 1 else 'blocked_resource_or_stop',
                                      'candidate': candidate['id'], 'stage': stage, 'runner_exit': code})
                return code
            runner.verify_inputs(plan)
            executed += 1
            current, _ = inspect(plan, out)
            status(out, current | {'last_completed_candidate': candidate['id'], 'last_completed_stage': stage})
            if batches is not None and executed >= batches:
                return 0
            if current['state'] == 'exhausted':
                return 0
            # Outside timed windows. STOP is checked every second during the pause.
            for _ in range(plan['batch_pause_s']):
                if (out / 'STOP').exists():
                    break
                time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('init', 'run', 'status', 'stop'))
    parser.add_argument('--out', type=Path, default=ROOT / '.scratch/autoresearch-phone')
    parser.add_argument('--batches', type=int, help='run this many new batches, then stop cleanly; default continues')
    parser.add_argument('--cpus', help='explicit imposed CPU budget, frozen during init only')
    parser.add_argument('--full-core', action='store_true', help='init-only: every arm uses every budgeted CPU and matching workers')
    parser.add_argument('--cpu-target-pct', type=float, help='init-only best-effort CPU ceiling, not a utilization guarantee')
    args = parser.parse_args()
    out = args.out.resolve()
    if args.batches is not None and args.batches < 1:
        parser.error('--batches must be positive')
    if args.cpus and args.command != 'init':
        parser.error('--cpus is init-only; a frozen run cannot change its CPU budget')
    if (args.full_core or args.cpu_target_pct is not None) and args.command != 'init':
        parser.error('CPU profile/ceiling is frozen at init')
    cpu_target = args.cpu_target_pct if args.cpu_target_pct is not None else (95 if args.full_core else None)
    if cpu_target is not None:
        runner.cpu_pause_seconds(0, 0, 1, cpu_target)
    def interrupted(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupted)
    try:
        if args.command == 'init':
            initialize(out, args.cpus, args.full_core, cpu_target)
        elif args.command == 'run':
            return run(out, args.batches)
        elif args.command == 'stop':
            (out / 'STOP').touch(exist_ok=True)
            print('Stop requested; current bounded child finishes before another is launched.')
        else:
            # Read-only cached progress: no model hashing or background benchmark interference.
            print((out / 'status.json').read_text())
    except KeyboardInterrupt:
        if out.exists():
            status(out, {'state': 'interrupted', 'raw_attempts_preserved': True})
        return 130
    except BlockingIOError:
        parser.exit(1, 'autoresearch already has an active service lease; use status or stop\n')
    except (OSError, ValueError, KeyError, StopIteration) as error:
        if out.exists():
            status(out, {'state': 'halted_error', 'error': str(error)})
        parser.exit(1, f'autoresearch stopped: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
