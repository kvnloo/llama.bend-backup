# Evidence-guided phone autoresearch

**Four-core95 campaign completed:** `.scratch/autoresearch-four-core95`, 98 finished trials, all five candidates rejected.
The service exited normally (code 0); the final closeout section supersedes earlier running-service descriptions.

Local configuration research, not a promise of a global optimum or an autonomous source-writing agent.
Model/proof/upstream baseline credit: **Renan Vinícius (@nuxyel)**. Phone observations are OMP-collected and
must be labeled **Android / Arch ARM proot**. Nothing in this loop publishes, comments, merges, changes a provider,
installs a toolchain, changes a governor or weakens mathematical/numerical guarantees.

## Downstream guidance checked before choosing experiments

Public issues, all currently returned issue comments and draft PRs were read on 2026-10-15:

- [Issue #1](https://github.com/kvnloo/llama.bend/issues/1): separate startup/prefill/decode clocks; preserve correctness;
  randomized paired evidence and at least 5% improvement outside variation.
- [Issue #3](https://github.com/kvnloo/llama.bend/issues/3): adaptive shape/worker scheduling, explicit ownership and
  GEMV/GEMM distinctions; do not repeat already negative cloning/accumulator/native-march/GPU/parallel-byte work.
- [PR #4](https://github.com/kvnloo/llama.bend/pull/4), exact inspected head
  `4efda835bc4cba8240aed7d3b1fcec3b5b96ffe2`: existing resumable runner, strict numerical-output validation and
  completeness-aware primary-metric summaries. Reused here rather than building a second measurement mechanism.
- [Negative results](https://github.com/kvnloo/llama.bend/blob/4efda835bc4cba8240aed7d3b1fcec3b5b96ffe2/bench/campaign-20261014/negative-results.md)
  and [closeout](https://github.com/kvnloo/llama.bend/blob/4efda835bc4cba8240aed7d3b1fcec3b5b96ffe2/bench/campaign-20261014/closeout.md):
  synthetic kernel sweep complete, no selected runtime winner, packed model integration not accepted, prefill/loader
  and the layer-2/head-5 two-thread policy failed latency gates. The blocked packed-triage lane is not retried here.
- [Renan's comment](https://github.com/kvnloo/llama.bend/issues/1#issuecomment-6166576517) and
  [CONTRIBUTING](https://github.com/nuxyel/llama.bend/blob/main/CONTRIBUTING.md): small PRs, upstream `devel`, prior
  discussion for larger performance work. This is downstream-only; maintainer encouragement is not user authorization
  to publish. Parent publication still requires fresh authorization and exact-head/ownership checks.

The remote completed synthetic sweep is not real phone/model evidence. Its larger-model dimensions are not full
360M/1.7B inference. Original remote raw artifacts are not included in that public checkpoint; no replay or current
availability is inferred. The phone's 269 prior campaign trials remain separate and are not pooled with this loop.

## What the loop explores

`phone_autoresearch.py` detects current app allowance and frequency topology, then freezes an explicit CPU budget.
Android actually contracted a trial from eight to six cores and later restricted the app to 0,1,4,5; the guard
terminated that trial. The continuing plan deliberately imposes **0,1,4,5**, a subset of all those observed masks.
It does not claim full-phone or prime-core optimality. Actual mask checks remain mandatory, not bypassed.

The current bank has six configurations, with only three independent initial mechanisms:

- The closeout-proposed head-only policy on workers pinned to CPUs 4/5: sequential layers/attention, head depth 5.
  Control and candidate use the same existing opt-in loader, differing only in head depth.
- Attention-only forks with sequential layer/head bands, and separately a single layer fork with sequential
  head/attention. These isolate components; they do not retune or rerun the failed combined layer-2/head-5 policy.
- Three head-depth neighbors (2/4/6) are eligible only after independent parent qualification. A failed mechanism
  does not trigger endless neighbor retuning.

Full-mask/mixed/prime hypotheses remain available only in a distinct hardware-appropriate plan. The invalidated
eight-core screen is retained incomplete and is not automatically retried or pooled into this imposed-budget plan.

Existing `gen` and `phone-gen` binaries are reused; no new Bend arithmetic, loader primitive, packed layout, GPU,
quantization or unsafe code is generated. Core/cache proofs stay unchanged. The bank explicitly excludes the failed
phone layer-2/head-3 policy and downstream layer-2/head-5, prefill-skipping and loader-reuse work.

## Evaluation and continuation

1. **Smoke:** two strict native 32-token correctness children; no performance selection.
2. **Screen:** one warmup and three randomized pairs at 32 tokens. Median total-wall saving must be at least 5%
   with no regressing screen pair merely to admit a *fresh* confirmation. Screening never qualifies a policy.
3. **Confirmation:** fresh prespecified five paired samples plus warmups at **both 128 and 512** tokens.
4. **Replication:** a separately seeded, independent batch with the same complete plan at both lengths.

The sole primary is **total process wall including loading**. The reviewed summary's descriptive paired-bootstrap
lower bound must reach 5% at both lengths in each independent confirmatory batch. Five pairs have limited precision;
this is not a population-confidence guarantee. RSS, first-ID arrival, decode intervals and other secondary metrics
cannot rescue a failed primary. Failed batches are never pooled, extended until favorable, or used to select another
metric. Qualification is bounded local evidence; it never changes production defaults automatically.

All greedy IDs, chosen-logit U32 bits, prompt IDs and final text must match frozen native baseline outputs whose
IDs were independently checked against the pinned PyTorch oracle. The initial 32/128/512 baseline text is frozen
byte-exactly, not reconstructed by slicing text or replacing goldens. Files/binaries/model/config/tokenizer/oracle/
runner/source hashes are verified before execution, on resume and after each completed batch. A changed input or
journal corruption stops the loop. Complete trials resume only after raw-output/exit/metric revalidation; an interrupted
attempt keeps its raw files and gets a new attempt identifier. A correctness/resource failure halts for inspection,
not a hidden automatic retry.

## Resource and concurrency boundaries

- One service lease plus the existing host-wide `.llama-bend-benchmark.lock`; one timed child at a time.
- Child inherits requested affinity before exec; actual per-thread masks are sampled and checked, and runner-parent
  affinity is restored. An explicit budget does not widen when Android broadens availability; loss of the required
  budget or observed child-mask drift stops the trial rather than silently changing the experiment.
- Per-child timeout 600 seconds; sampled process-group RSS watchdog 1536 MiB; available-memory floor 768 MiB;
  free-disk floor 4096 MiB; stdout/stderr output cap 8 MiB. Watchdog interval 0.2 seconds, identical across arms.
  These are sampled watchdogs, not hard kernel memory limits. No RLIMIT_AS: Bend reserves a sparse virtual arena.
- Thirty-second pauses between children and two minutes between automatic continuous batches, outside measured intervals.
- Frozen campaign cap: 240 trials / 12 hours. No additional samples after a failed gate. A finite exhausted bank
  stops with `exhausted`; new mechanisms need an explicitly distinct preregistered plan, not indefinite p-hacking.
- Temperature telemetry was unavailable in prior phone trials. Pauses and RSS/frequency observations do **not**
  qualify a thermal ceiling, battery safety envelope or idle/mains state. Ordinary Android workloads remain uncontrolled.
- Foreground/model work has priority over this service: stop it before compiling, running another benchmark, moving
  the app to a different CPU allowance, or changing frozen inputs.

The process is a local evaluation scheduler, not another OMP/LLM agent; it consumes no model API or paid compute.
It cannot exclude unrelated Android activity. New masks measure configuration policies, not a causal per-kernel SIMD win.

## Commands from repository root

The earlier restricted run lives in `.scratch/autoresearch-stable-budget` and is now stopped; its commands below
describe that historical plan. Use the full-core95 controls in the final section for the current user-selected profile.
Use the existing `reference/.venv/bin/python`; do not run setup or duplicate the tool/model environment.

```sh
RUN=.scratch/autoresearch-stable-budget
# Create a new frozen plan only in a new output directory; never overwrite an old plan.
reference/.venv/bin/python scripts/phone_autoresearch.py init --out "$RUN" --cpus 0-1,4-5
# Foreground continuation; the same command resumes verified missing work.
reference/.venv/bin/python scripts/phone_autoresearch.py run --out "$RUN"
# Optional finite manual execution, e.g. one new complete batch.
reference/.venv/bin/python scripts/phone_autoresearch.py run --out "$RUN" --batches 1
# Read cached progress without model hashing or interfering with a timed window.
reference/.venv/bin/python scripts/phone_autoresearch.py status --out "$RUN"
# Request a graceful stop before the next child; current bounded child is allowed to finish.
reference/.venv/bin/python scripts/phone_autoresearch.py stop --out "$RUN"
```

After a requested stop, remove only that run's `STOP` marker and use `run` again. Do not change `plan.json`, its
fingerprint, inputs or completed evidence to make resume succeed. A permanent failure/deadline/exhaustion requires
review, not a background restart loop. SIGINT/SIGTERM preserve partial attempts and clean up the tracked child group.

The earlier `.scratch/autoresearch-phone` preserves two successful initial setup smokes. The corrected
`.scratch/autoresearch-phone-reviewed` then completed two smokes, two warmups and four screening measurements
before Android changed the requested mask on the next control. That failed trial was terminated and the final
pair was not completed. These are separate setup/context records, not completed performance confirmation.
No old hashes or attempts were overwritten; the current budget is a newly preregistered experiment.

`status.json` is cached progress, not evidence by itself. Revalidated manifests, append-only journals, immutable raw
stdout/stderr and per-batch summaries are authoritative. No cached file authorizes a GitHub write. Loop status and
service transport details are recorded separately in the workspace-local parent handoff after actual smoke proof.

## Verification target

`make phone-check` includes the imported 35 reviewed runner/summary behavior tests, existing 20 phone/latency tests,
new autoresearch policy/process-safety regressions, and the three existing experiment proof verdicts. Fixture child
processes are not model-performance counts. Native smoke/screen evidence and service startup are reported only after
execution; a frozen plan is never relabeled as an executed campaign.

## Exercised startup checkpoint

At code `96cdb8a9561654e06c85992bac09ad7af904ec54`, the explicit-budget plan fingerprint is
`bd2ce662d271b683b38399b75522bc571fd5811d2e6a8ce413afd9eb7acbdce5`.
Two separate foreground invocations completed the smoke and resumed into screening without rerunning completed
trials: **10 accepted native children**, comprising two correctness smokes, two warmups and six measured screen
children (three pairs). All frozen prompt IDs, greedy IDs, chosen-logit bits, final text and child masks passed.

The head-only screen's primary total-wall paired savings ranged from -3.73% to 15.57%, median 0.39%.
It was rejected; its three dependent depth tweaks were skipped. No confirmation or replication was performed
for that rejected policy. The next preregistered independent mechanism is attention-only, then layer-only.

`autoresearch-startup.json` is a compact, revalidated receipt of that checkpoint, not a live counter. Full raw
outputs and the frozen model/binary/oracle inputs remain local. The continuing service was actually started as
`PhoneLlamaAutoresearch`, marked persistent, and observed passing a new native attention-only child before handoff.
It continues within the existing finite deadline/budget; future outcomes must be read from its journals/status,
not inferred from this document. No speedup is selected.

Final verification: **67 behavior tests** (35 imported campaign, 20 existing phone/latency, 12 autoresearch) and
all three existing experiment proof verdicts passed. Tests include fail-fast child failure, wrong/missing/tampered
evidence, real affinity inheritance/restoration, changed frozen plans, duplicated-service rejection without progress
corruption, restricted-budget dispatch, incomplete confirmation and independent-replication decisions.

## User-requested full-core, 95% CPU ceiling

The two-worker service was stopped cleanly at the user's request. Its records and frozen plan remain intact.
The replacement plan is `.scratch/autoresearch-full-core95`, initialized on CPUs 0–7. Both control and candidate
use **eight workers and all eight CPUs**; five prespecified layer/head-band variations test parallel work balance.
This does not repeat the earlier eight-versus-four-worker comparison or mix its incomplete records.

The user requested 95%. This is implemented as a **best-effort benchmark CPU-time ceiling**, normalized by the
number of budgeted cores, not a utilization guarantee or a system-wide limiter. The watchdog samples process-group
CPU time and briefly SIGSTOP/SIGCONTs only its own child group when it exceeds the window budget. It never injects
dummy work. Loading, serial portions, memory stalls and ordinary safety pauses can make actual utilization much
lower. Other Android apps are not limited. Kernel scheduling latency and sampling permit short overshoots.

`cpu_target_pct`, `cpu_throttled_s` and measured whole-trial `measured_cpu_capacity_pct` are retained in raw receipts.
Timing includes the limiter's overhead and pauses inside a child, identically configured for both arms; results
must not be compared directly with uncapped historical batches. No governor, root or thermal-protection change.
If Android withdraws a required core, the existing affinity guard still stops rather than hiding the change.

```sh
RUN=.scratch/autoresearch-full-core95
# Creation was already executed; do not overwrite the existing frozen plan.
# python scripts/phone_autoresearch.py init --out "$RUN" --full-core --cpu-target-pct 95
reference/.venv/bin/python scripts/phone_autoresearch.py status --out "$RUN"
reference/.venv/bin/python scripts/phone_autoresearch.py stop --out "$RUN"
```

Fresh plans support `--full-core --cpu-target-pct 95` at init only. Existing timeout/RSS/free-memory/disk/output,
30-second child pauses, 120-second automatic batch pauses, 12-hour/240-trial cap and exact correctness gates remain.
The cap is not a thermal ceiling; temperature telemetry remains unavailable. The mathematical binaries/proofs
are unchanged. Final `make phone-check` passed 71 behavior tests and all three proof verdicts, including a real
busy-child pause/output-integrity regression and full-core allocation/95%-budget boundary tests.

Full-core95 was exercised at code `ba85e0d351e30b67ad1a5a4642ca7740d41d403f`: both 32-token native smokes passed
exact IDs/bits/text and observed CPUs 0–7. The limiter ceiling was 95%; neither trial required a CPU pause.

| Smoke arm | Measured whole-trial CPU capacity utilization | Limiter pause seconds |
| --- | ---: | ---: |
| Candidate, eight workers | 29.27% | 0 |
| Control, eight workers | 28.28% | 0 |

These measurements include loading and are **not** a claim of sustained 95% utilization. They are correctness
smokes, not a speedup gate. Replacement persistent service `PhoneLlamaFullCore95` was started and observed passing
a fresh full-core screening warmup. The old `PhoneLlamaAutoresearch` service exited cleanly after STOP.

## Approved fallback after Android withdrew eight-core access

The eight-core95 service subsequently stopped with `affinity_changed`; its partial screen is retained, not retried
or selected. The user explicitly chose the four-core pool with a 95% ceiling rather than waiting for stable
eight-core access. Replacement `PhoneLlamaFourCore95` uses four workers on CPUs 0,1,4,5, with the same 95% ceiling,
five frozen band hypotheses, correctness gates and safety limits. Its first native model child passed and the
service was marked persistent. This is 95% of the four-core benchmark budget, not 95% of the entire phone.

Current controls:

```sh
reference/.venv/bin/python scripts/phone_autoresearch.py status --out .scratch/autoresearch-four-core95
reference/.venv/bin/python scripts/phone_autoresearch.py stop --out .scratch/autoresearch-four-core95
```

## Four-core95 closeout

At 2026-10-15T15:33:52Z, `PhoneLlamaFourCore95Afternoon` exited normally with code 0 after exhausting the frozen
five-candidate bank. The final status records 98 finished trials. Candidates 3-5 and 4-6 were rejected at
confirmation; 5-5, 6-5 and 4-4 were rejected at screening. The final 4-6 confirmation completed all 24 planned
evaluations with no missing trial keys and no recorded failures. No candidate qualified for independent
replication or promotion; production defaults remain unchanged.

This is a completed negative-result campaign, not a crash or a continuous-load service. Do not restart the bank
to seek favorable samples. Frozen plans, journals, interruption artifacts and summaries remain at the original
run path. The 95% setting was a four-core process-group ceiling, not evidence of sustained 95% whole-phone use.
