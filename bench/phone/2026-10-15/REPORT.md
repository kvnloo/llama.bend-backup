# Original-generator worker confirmation — Android / Arch ARM proot

OMP-collected continuation, 2026-10-15. Original model, proofs and upstream baselines: **Renan Vinícius (@nuxyel)**. Independent phone evidence, not Renan's Intel measurements or the downstream remote dot/factory worker.

## Exact code and changed environment

- Previous retained results head: `ccf355377a609bdc2316781f4f7c56a73a9b1408`; original diagnostics head `5bb4fa5fe78c7f0e75de619a4712ab6a4e3c2292`.
- Tested continuation code: `67a7ee49439231bed560420fb05089ac3882db76`, branch `perf/phone-thread-confirm`.
- Original `.scratch/gen` executable SHA256: `c53979f5f69193d55d50eb59ad4c052a1354265a1259211042f50fee99a7bcf5`. Packaging verified this is the same binary as the earlier affinity experiment, not the experimental loader.
- The released Bend model/generator/proofs and all seven recorded timed-source files remained unchanged. Only Python experiment orchestration/analysis and behavior tests were extended.
- Current shell is still local to the phone: `omp` → `bash` → `tern-bin`, `libproot.so` tracer, actual Android UID 10756, no capabilities, `NoNewPrivs=1`, Arch Linux ARM. No SSH connection variables were set.
- `uname -a`: `Linux localhost 6.6.98-android15-8-pd6ff1cd-abogkiS938USQSCCZF9-4k #1 SMP PREEMPT Tue Aug 11 06:32:03 UTC 2026 aarch64 GNU/Linux`.
- **Preflight allowed CPUs 0–7**, unlike the earlier app restriction to 0,1,4,5. Both experiment arms deliberately impose the old four-core mask. This is not a benchmark of the best current full-eight-core configuration, and CPU 6 is not claimed to remain unavailable.

No new environment, agent, compiler installation, governor setting, root privilege, thermal bypass, model download or GPU workload was introduced. Existing native AArch64 binary/model/oracles were reused. Original two publication refs and bundle were left intact.

## Design and actual results

Control A: original generator, **eight workers**, fixed CPUs **0,1,4,5**.
Candidate B: the **same binary/model/prompt**, **four workers**, same fixed mask.
Five randomized pairs each at 128 and 512 generated tokens, seed 20261014, one timed trial at a time, one-second pause that does not certify cooling. Prompt: `Once upon a time`. Public pinned 135M model and existing independent PyTorch 512-token oracle; no numeric tolerance relaxation.

Actual campaign: **20 accepted native trials**, first/last process-start receipts at 05:32:30 / 05:55:00 UTC. Serialized command and summary completed successfully in **1442.18 s**. Every requested affinity held; reference IDs matched all requested positions; chosen-logit bits and token IDs matched between every A/B pair.

| Generated tokens | Eight-worker pooled median ms/token | Four-worker pooled median ms/token | Median paired improvement | Paired improvement range | Every pair at least 5%? |
| ---: | ---: | ---: | ---: | --- | --- |
| 128 | 177.504 | 163.102 | 24.93% | -14.10% to 32.03% | No |
| 512 | 168.072 | 165.885 | 7.42% | 0.50% to 25.75% | No |

Pooled medians are not the median of paired ratios. In particular, the 512-token pooled medians are close even though the median paired improvement is 7.42%. Showing only a favorable pooled mean/minimum or the paired median would hide the variance.

**Decision: no production promotion.** Four workers often avoid oversubscription cost on this imposed mask, but one 128-token pair regressed and several 512-token improvements were below 5%. Both strict gates are false. No robust 25% speedup, default change or full-phone optimum is claimed. This confirms why the original single-sample thread-scaling result needed paired testing rather than automatic promotion.

| Generated tokens | Loader median A / B s | Peak RSS median A / B KiB |
| ---: | --- | --- |
| 128 | 12.192 / 12.220 | 760,872 / 755,584 |
| 512 | 12.825 / 12.663 | 798,232 / 791,564 |

Loader variation is not an isolated IO/proot benchmark: it includes proot, F32/array preparation and uncontrolled page cache. No cold-cache eviction or native-Android control was attempted. Generation clocks have 1 ms resolution and include preceding output work; parent wall includes collection/sampling overhead.

## Memory, thermal and limits

Peak child RSS across trials: **755,400–798,544 KiB**. Sampled policy0 frequency: **1,555,200–3,532,800 kHz**. Policy6 readings concern cores outside the imposed benchmark mask, not measured prime-core performance. **Zero readable temperature samples**: no thermal ceiling, throttling attribution, steady-state temperature normalization or idle/mains certification. Ordinary Android activity and frequency/latency variation remain uncontrolled despite serial timed trials and randomized order. The latency drift cannot be assigned to heat.

Only SmolLM2-135M CPU inference is covered. Full-eight-core inference, prime-core-only choices, other models, GPU inference and historical x86 bit equivalence were not measured by this continuation. Original proofs/numerical paths were unchanged; the previous full 135M reference and baseline-bit checks are historical evidence, not rerun claims for this resume.

## Changes and exercised checks

- `phone_campaign.py thread-confirm`: standalone file, refuses to mix a new campaign with a nonempty existing file; original generator only; five randomized pairs at both lengths.
- `phone_summary.py --thread-confirm FILE`: requires 20 unique expected arms; same executable/source, model, prompt and imposed mask; correct worker labels and complete token/bit counts. Existing paired bit/affinity/minimum-improvement acceptance is reused.
- Four new behavior regressions reject mixed masks/binaries/sources/prompts or mislabeled workers; incomplete/duplicate/truncated trials; changed bits, unknown affinity or a regressing pair. Valid paired data remains split by token length.

| Executed verification | Actual result |
| --- | --- |
| New test-first suite before implementation | ImportError for missing `thread_confirmation`, as expected |
| `make phone-check` after implementation | 15 phone behavior tests + 5 retained latency tests passed; all three experiment proof checks `ALL PROOFS CHECK`; 11.14 s including compatibility aggregation check |
| Original six-phase aggregation + `cmp` | Byte-identical to the archived 2026-10-14 summary; old corpus untouched |
| Native `thread-confirm` + standalone summary CLI | All 20 trials completed; full reference counts and paired bits/IDs exact; both affinity-qualified 5% gates false |
| Packaging | Current timed-source hashes matched every receipt; native binary matched previous affinity-binary SHA256; reused public oracle archive hash verified |
| Offline compressed/native-log/source/oracle verification | Passed; standalone summary reconstructed from compressed JSONL byte-identically (`cmp` exit 0) |

## Public artifacts and offline reproduction

- `thread-confirm.jsonl.gz`: all raw receipts and full RSS/frequency/affinity samples.
- `native-output.tar.gz`: every accepted stdout/stderr; member paths relative to original `.scratch/`.
- `summary.json`: complete paired spreads, medians, identity checks and false gates.
- `manifest.json`: compressed/raw/member/source/analysis hashes, preflight distinction and profile ranges. The referenced `../2026-10-14/oracles.tar.gz` is reused without duplication.

No weights, private prompts, credentials, venv or executables are added. Generated data artifacts total 214,254 bytes before this report.

From repository root, stdlib-only offline integrity/reanalysis:

```sh
python3 - <<'PY'
from pathlib import Path
import gzip, hashlib, json, tarfile
root = Path('bench/phone/2026-10-15')
manifest = json.loads((root / 'manifest.json').read_text())
review = Path('.scratch/thread-review')
review.mkdir(parents=True, exist_ok=True)
sha = lambda data: hashlib.sha256(data).hexdigest()
for name, receipt in manifest['artifacts'].items():
    data = (root / name).read_bytes()
    assert sha(data) == receipt['sha256'], name
    if 'uncompressedSha256' in receipt:
        plain = gzip.decompress(data)
        assert sha(plain) == receipt['uncompressedSha256'], name
        (review / name.removesuffix('.gz')).write_bytes(plain)
    if 'membersSha256' in receipt:
        with tarfile.open(root / name, 'r:gz') as archive:
            for member, expected in receipt['membersSha256'].items():
                assert sha(archive.extractfile(member).read()) == expected, member
for field in ('sourceSnapshotSha256', 'analysisSourceSha256'):
    for name, expected in manifest[field].items():
        assert sha(Path(name).read_bytes()) == expected, name
oracle = manifest['oracleArtifact']
assert sha((root / oracle['path']).read_bytes()) == oracle['sha256']
print('Continuation artifact, native-log, source and reused-oracle hashes verified')
PY
python3 scripts/phone_summary.py --thread-confirm .scratch/thread-review/thread-confirm.jsonl \
  --output .scratch/thread-review/summary.json
cmp .scratch/thread-review/summary.json bench/phone/2026-10-15/summary.json
```

Native rerun instructions are in [the parent README](../README.md#separate-fixed-mask-worker-confirmation). Preserve existing receipts before rerunning; the guard deliberately rejects appending an independent campaign. No further sweeping or favorable-sample selection is used to override the failed gate.

## Parent-only publication

Local branch `perf/phone-thread-confirm` is based on the old results head, preserving both original refs. [Draft body](../draft-thread-confirm.md) is downstream-only and does not close the broader performance issues or update shared PR #2. Exact final branch head and separate verified bundle are in `/root/workspace/llama-bend-tools/HANDOFF.md` after the results commit.

Nothing has been pushed, commented, opened as a PR or merged. Parent must obtain live authorization and re-read exact destination/base/head and ownership immediately before any remote write. Cached reports and historical branch IDs are evidence only, never authorization or current-head checks. No upstream or BendHub publication is authorized by these results.
