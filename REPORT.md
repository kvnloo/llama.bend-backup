# Android / Arch ARM proot: SmolLM2-135M campaign

OMP-collected phone measurements, 2026-10-14. Model implementation, mathematical proofs and upstream reference baselines: **Renan Vinícius (@nuxyel)**. These are separate measurements, not Renan's Intel results and not the remote dot/factory experiment in downstream issue #3.

## Exact source and scope

- Public downstream diagnostics baseline / draft PR #2: `3a5f626dd9f2a6b3bcee51292b10c4e203cb74de`.
- Experiment drivers/oracles commit: `9d724a2cb466f8c3c0866bdc22e09ee5746377c5`.
- Tested code head: `5bb4fa5fe78c7f0e75de619a4712ab6a4e3c2292`, local branch `perf/phone-arm64-diagnostics`.
- Local results branch: `perf/phone-arm64`, based on that exact code head. The results-only commit does not change timed code; its final head is provided in the workspace-local publication handoff.
- Workspace: `/root/workspace/llama.bend`, same existing Tern/OMP session; no other agent or phone-access environment was created.
- Context: [issue #1](https://github.com/kvnloo/llama.bend/issues/1), [issue #3](https://github.com/kvnloo/llama.bend/issues/3), [draft PR #2](https://github.com/kvnloo/llama.bend/pull/2), [Renan's baseline](https://github.com/nuxyel/llama.bend/blob/main/BENCHMARK.md).

The released `llama/main.bend`, original `demo/gen.bend`, F32 reduction order, KV-cache representation and proofs are unchanged. No package version, BendHub publication, upstream release, provider or ChatGPT-facing archive export was changed. The separate gh-contrib-archive work remains in `/root/workspace/oss-factory-phone/archive-integration/source` with its own report.

## Local hardware and execution evidence

| Item | Observation |
| --- | --- |
| Execution | Local phone: OMP parent chain includes `tern-bin`; its tracer is `libproot.so`; Android app UID 10756, zero effective capabilities, `NoNewPrivs=1`; no SSH connection |
| Guest | Arch Linux ARM rolling, aarch64; **Android / Arch ARM proot**, not native Android |
| Kernel | `6.6.98-android15-8-pd6ff1cd-abogkiS938USQSCCZF9-4k` |
| Phone model | Samsung Galaxy S25 Ultra, user-reported; model/SKU not independently read through an Android service |
| CPU | Eight Qualcomm Oryon cores; six-core policy maximum 3,532,800 kHz; two-core policy maximum 4,473,600 kHz; governor `walt`, driver `scmi` |
| Actual affinity | Only CPUs **0,1,4,5** available to this app; CPU 6 pin failed with EINVAL; eight/sixteen threads oversubscribe four permitted cores |
| RAM | Kernel-visible `MemTotal=11,379,972 KiB` (~10.85 GiB); swap `12,582,908 KiB` (12 GiB). This is not a RAM SKU, DDR type or dedicated GPU-memory claim |
| Disk | Workspace on f2fs `/dev/block/dm-72`; ~221 GiB filesystem, ~34 GiB free after local tool/model preparation |
| GPU | Existing Turnip 26.3.0 ICD enumerates **Adreno (TM) 830v1**, Vulkan device API 1.4.359; default renderer is software llvmpipe. CPU campaign does not use the GPU |
| Hidden interfaces | PCI/USB/storage enumeration and thermal interfaces unavailable in this guest. Absence of enumeration is not absence of hardware |

Native Bend **2.0.37** compatibility was established before builds. All timed binaries were checked as ELF machine 183 (AArch64). No x86 emulation was used. Existing NDK host binaries were x86_64 and were not used. Workspace-local native Clang **23.1.1**, GNU make **4.4.1** and Lean **4.34.0** supplied the missing toolchain; no system package installation or root escalation occurred. The Lean-shipped clang shadowed the working compiler and initially failed on `stdbool.h`; explicit `CC` fixed that actual failure.

Bend ARM64 asset SHA256: `b65d452e5c68a4c486e353220d4298ba5d76f535db47109a7d76ffdf72efafb1`.
Lean ARM64 asset SHA256: `40b04fdb7fb849d3c80e10c3bbeebc7b7354b6d3f07450b9168c2149b40d2a82`.
Arch mirror TLS validation failed; package downloads used the canonical pacman HTTP URLs and were accepted only after comparison with SHA256 values from the preexisting pacman database. No TLS bypass was used. Exact package hashes and reproduction environment are in [bench/phone/README.md](bench/phone/README.md).

## Working baseline and experiments

First successful baseline: original native generator, one thread pinned to CPU 4, 32 generated tokens: loader **13.907 s**, decode mean **396.29 ms/token**, p50 **398 ms**, p95 **411 ms**, wall **28.0718 s**, peak RSS **1,171,348 KiB**; exact reference IDs and actual affinity held. Buffered stdout prevented an emitted-token wall estimate; that value is null, not an invented TTFT.

Six-phase campaign: **249 accepted trials**. Exploration ran 07:38–07:54 UTC; confirmation/prefill ran separately 16:45–17:18 UTC. Same pinned code/binaries, but not one uninterrupted thermally controlled session.

| Phase | Accepted trials | Purpose |
| --- | ---: | --- |
| Matvec | 192 distinct configurations | Eight actual checkpoint matrices; 1/4/8 threads; depths 0–6; additional minimum-row grains 16/64/128 |
| Memory-access | 8 | Bounded scalar vs four-word owned-array reader diagnostics on Q/K |
| Affinity/thread scaling | 9 | Four individually permitted cores; 1/2/4/8/16 workers on permitted mask |
| Adaptive bands | 12 | Whole-model depth/embedding-depth and minimum-row shape coalescing |
| Confirmation | 20 | Five randomized A/B pairs each at 128 and 512 generated tokens |
| Prefill | 8 | Exactly 4/32/128/512 prompt tokens, one generated token, both arms |

### Existing implementation: thread scaling

Single exploratory 32-token trials, shared mask 0,1,4,5. These exercise existing parallelism, not a new kernel speedup.

| Workers | Decode mean ms/token | p50 ms | p95 ms | Loader s | Peak RSS KiB |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 380.968 | 386 | 395 | 13.866 | 1,171,248 |
| 2 | 383.194 | 385 | 393 | 13.784 | 1,171,276 |
| 4 | 178.194 | 181 | 187 | 14.970 | 748,488 |
| 8 | 203.387 | 209 | 221 | 15.565 | 751,212 |
| 16 | 320.065 | 315 | 399 | 15.591 | 760,468 |

Four workers are the measured exploratory choice for this app's four-core allowance; one/two workers leave upstream bands sequential, while eight/sixteen oversubscribe. This is not a controlled claim about the inaccessible prime cores or all Galaxy S25 Ultra processes.

### Band-depth candidate: rejected for promotion

Control A: `(layer depth=4, embedding depth=5, minimum rows=0, parallel attention=1)`.
Exploratory candidate B: `(2,3,0,1)`. Both use four workers on the same permitted mask. Five randomized pairs per length, same prompt and public weights, exact PyTorch greedy IDs. Candidate selection was single-sample exploration; these pairs are the confirmation.

| Generated tokens | Control pooled median ms/token | Candidate pooled median ms/token | Median paired improvement | Paired improvement range | Loader median A / B s | Peak RSS median A / B KiB |
| ---: | ---: | ---: | ---: | --- | --- | --- |
| 128 | 201.693 | 204.268 | 2.50% | -1.28% to 8.39% | 14.279 / 12.912 | 755,368 / 796,500 |
| 512 | 226.624 | 218.481 | 2.78% | 0.64% to 6.07% | 15.097 / 14.037 | 791,768 / 832,568 |

Neither length meets the conservative gate requiring every paired decode improvement to be at least 5%, with exact chosen-logit bits/IDs and observed affinity. Pooled medians are not the median of paired ratios; the 128-token pooled candidate median is actually worse. Candidate startup medians are lower, at ~40 MiB higher peak RSS, but no isolated cold-cache/proot control or thermal qualification establishes a production loading win. **No production default or library optimization was promoted.**

### Matvec and SIMD-friendly reader

Matvec runs use real layer-0 Q/K/V/O/gate/up/down and embedding weights, all-ones input, stock four-accumulator F32 order, and a checksum consuming every repeated result. Every final vector matches an independent NumPy F32 oracle bit-for-bit. Timed loops include affine input duplication/output conversion/checksum and may include final weight-value disposal; they are not isolated native-C dot timings. Small matrices use 256 repetitions; embedding uses eight.

Exploratory embedding minimum: four workers, depth 2, **21.125 ms/product**, versus one-worker minimum **70.875 ms/product**. These are minima selected from a sweep, not repeated A/B optimization evidence; full configurations are retained in `summary.json` and raw receipts.

The safe four-word reader retains arithmetic order but is strongly negative:

| Weight / depth, one worker on CPU 4 | Scalar mean ms/product, 256 repeats | Blocks ms/product, one repeat |
| --- | ---: | ---: |
| K / 4 | 0.328125 | 367 |
| K / 6 | 0.38671875 | 141 |
| Q / 4 | 0.91796875 | 4620 |
| Q / 6 | 0.98828125 | 1098 |

An earlier Q/256-repeat blocks attempt timed out after 60 s; no orphan native benchmark remained in the subsequent process inspection. The bounded diagnostics above all matched the full bit oracle. Unequal repetitions deliberately limit an obviously losing prototype: this is not a positive A/B comparison. No NEON instruction optimization or allocation-cause profile was established. `phone_blocks.bend` is an opt-in reproducible rejected experiment, never used by the released model.

### Prefill and loading

First-generated clock excludes the separately reported loader but combines serial prefill and first logits. It is **not pure prefill or isolated tokenization**. One sample per cell; no promotion claim.

| Prompt tokens | Control first-generated ms | Candidate first-generated ms | Control loader s | Candidate loader s |
| ---: | ---: | ---: | ---: | ---: |
| 4 | 581 | 563 | 15.672 | 14.159 |
| 32 | 5837 | 5449 | 15.481 | 14.256 |
| 128 | 24996 | 23660 | 15.650 | 14.307 |
| 512 | 105438 | 101839 | 15.660 | 14.307 |

Loader measurements include file IO, F32/array/band preparation and proot overhead. Page cache was not evicted or certified cold; repeated checkpoint hashing/preparation can warm it. No native-Android baseline isolates proot cost. Parent-sampled emitted-token wall values are nullable upper bounds, not exact TTFT. Printed generation clocks have 1 ms resolution and interval timing includes preceding output work.

## Memory and thermal evidence

Per-trial child peak RSS, 0.2 s RSS samples, actual per-thread affinity masks and CPU-frequency samples are retained. Every accepted campaign trial held its requested mask. Confirmation peak RSS spans **755,284–834,796 KiB**; matvec **20,328–625,408 KiB**. Sampled policy0 frequency spans **748,800–3,532,800 kHz** across the campaign. Policy6 readings concern cores unavailable to the benchmark, not prime-core performance.

**Zero readable temperature samples.** `/sys/class/thermal` is unavailable and `sensors` cannot read the kernel interface; Android service tools are absent. Therefore no thermal-throttling attribution, sustained thermal ceiling, idle/mains-power certification or temperature-normalized speedup is claimed. Frequency variation and latency drift are observed but cannot be assigned to heat. No root, governor writes, thermal bypass or background-app controls were used. A fixed one-second pause is not proof of cooling. The longest confirmation process was ~140 s; the repeated 512-token sequence is not a qualified thermal stress test.

## Changes and actual checks

- `phone_gen.bend`: opt-in shape/depth loader; original generation/cache/forward functions retained.
- `phone_matvec.bend` and `phone_blocks.bend`: real-checkpoint kernel experiment and losing grouped-reader reproduction.
- `reference/phone_ref.py`: local pinned-model PyTorch IDs and independent rotating-four-sum NumPy bit oracles.
- `phone_bench.py`: native ARM/proot guard, strict token/bit counts, host-wide nonblocking trial lock, actual affinity and memory/frequency samples, hashes, bounded child execution. No remote authorization or write API.
- `phone_campaign.py`: serial randomized exploration and paired confirmation; `phone_summary.py`: reject missing/duplicate arms, bit changes, unknown affinity and misleading positive medians.
- Test-first collector/summary regressions were observed failing before implementation/fixes, then passed. The preexisting captured-output length/positive-timing assertion was removed, not repinned; actual native output exercises the parser.
- `make phone-check` and CI run lightweight diagnostic behavior tests and all three experiment proof checks; no benchmark, model download or phone requirement in that target.

| Executed check | Actual result |
| --- | --- |
| `prep.py`, then `prep.py --check` | Passed; 272 public tensors, 134,515,008 numbers, exact bf16-to-F32 conversion |
| `make laws` | Both kernels passed; `bad_weight` and `bad_cap` rejected |
| Native `make check` with explicit CC | Passed, 0 failures, 738.56 s; tokenizer/detokenizer, three layer cases, 11 forward prompts / 88 positions, all 12 generation cases |
| Forward reference | All 88 argmax positions matched; worst maximum logit error 3.02e-5, below 2e-4 bound |
| Generation reference | IDs/text matched all cases; largest reported chosen-logit error ~1.8e-5 |
| `bits.py save`, then native `make bits` | 921.36 s total; all 11 forward + 12 generation outputs byte-identical; 0 failures |
| Final `make phone-check` | 11 new behavior tests + 5 retained latency tests passed; all three drivers `ALL PROOFS CHECK` |
| All six campaign phases | 249 accepted native trials, reference IDs or full matvec oracle bits exact; no overlapping timed trials in this runner |
| Paired 128/512-token confirmation | All chosen-logit bits and token IDs identical across arms; both 5% decode gates false |
| Actual summary CLI / packaging | Passed; 192 unique matrix configurations; raw-file hashes and every campaign timed-source hash matched current source; ~6.34 MB public artifacts |
| Documented offline consumer | All compressed/uncompressed and native-log/oracle hashes verified; reconstructed summary byte-identical (`cmp` exit 0) |

The saved bit snapshots were freshly generated from the unchanged native baseline on this phone; this is repeatability evidence, **not comparison with Renan's historical x86/Bend-2.0.36 snapshots**. Only SmolLM2-135M was exercised; 360M/1.7B inference and GPU inference were not tested. No all-model equivalence claim is made.

Checkpoint revision: `93efa2f097d58c2a74874c7e644dbc9b0cee75a2`; SHA256 `80521b40281d6ce74e35c9282c22539e75aa0ac8578892b2a59955ef78d55da1`. Oracle versions: NumPy 2.5.3, PyTorch 2.14.1+cpu, transformers 5.19.0. Exact raw profiles, source/executable hashes, stdout/stderr and reference IDs are retained under [bench/phone/2026-10-14](bench/phone/2026-10-14).

## Downstream-only publication handoff

User selected **parent publishes local branches**. Nothing has been pushed, commented, opened as a PR or merged. Local commits use nonidentifying `OMP phone experiment <omp-phone@localhost>` because no author identity was configured; no global identity or credentials were read/changed.

Prepare two downstream **drafts**, not edits to the independently active issue-#3 remote worker's branch:

1. Diagnostics: local `perf/phone-arm64-diagnostics`, based on downstream PR #2's exact baseline; body `bench/phone/draft-diagnostics.md`. No production promotion.
2. Results: local `perf/phone-arm64`, stacked on diagnostics; body `bench/phone/draft-results.md`. Contains measured evidence and explicit rejection/visibility limits.

Before any remote write, the parent must independently verify live authorization, destination `kvnloo/llama.bend`, current PR/branch ownership and **exact live base/head**. The cached baseline/source receipts cannot authorize a push or prove current remote heads. If PR #2 or the desired base moved, reconcile locally and recheck affected source before publication; do not blindly update shared PR #2, force-push, target upstream, or publish BendHub packages. The workspace-local handoff contains exact branch IDs and a git bundle for transport; [bench/phone/README.md](bench/phone/README.md) contains offline reanalysis and native reproduction commands.

## 2026-10-15 continuation: original-generator worker confirmation

Separate [continuation report and receipts](bench/phone/2026-10-15/REPORT.md), tested code
`67a7ee49439231bed560420fb05089ac3882db76`, branch `perf/phone-thread-confirm`.
The current phone session allowed CPUs 0–7; this comparison deliberately imposed the old four-core mask on
both eight-worker and four-worker arms. It does not establish the current full-phone optimum.

Twenty additional randomized native trials passed reference-token, paired chosen-logit-bit and observed-affinity
checks. Both conservative decode gates remained false; no production default was promoted. The old six-phase
corpus and original two branch refs remain intact, and old summary output was verified byte-identical.
These trials are separate from the historical 249-trial corpus, bringing retained campaign trials to 269
without claiming additional distinct matrix configurations or thermal qualification.

## Evidence-guided autoresearch setup

Live downstream issues/comments and draft PR #4 were checked before choosing the continuing search. The inspected
PR head is `4efda835bc4cba8240aed7d3b1fcec3b5b96ffe2`; its runner and completeness-aware primary-metric summary
were reused, with phone affinity/resource/pause/stop controls. The completed remote synthetic sweep, rejected
prefill/loader/two-thread-layer policies and blocked packed-model lane are not repeated.

Tested autoresearch code head: `96cdb8a9561654e06c85992bac09ad7af904ec54`, local branch `perf/phone-autoresearch`.
[`AUTORESEARCH.md`](bench/phone/AUTORESEARCH.md) gives the bounded novel phone search, exact controls and limits.
The implementation retains proofs and native mathematical binaries, uses frozen model/oracle/source hashes,
requires fresh complete confirmation and independent replication at both token lengths, and never changes defaults.
The final integrated `make phone-check` passed 67 behavior tests and all three existing proof verdicts.

Initial setup smokes passed. A duplicate-service fix required a distinct frozen run; that run then stopped on an
actual eight-to-six-core Android affinity change during screening. No failed pair was hidden or counted as a win.
The continuing plan explicitly budgets CPUs 0,1,4,5 and isolates head-only/attention-only/layer-only mechanisms.
Prior logs remain separate; actual continuing-run startup and service details are recorded after execution.

The stable-budget startup checkpoint completed ten accepted native evaluations across separate smoke and resume
invocations. Head-only screening was rejected (0.39% median paired total-wall saving, one -3.73% pair), and its
dependent tweaks were skipped. [`autoresearch-startup.json`](bench/phone/autoresearch-startup.json) preserves the
verified checkpoint; the continuing persistent service `PhoneLlamaAutoresearch` then passed a new native
attention-only child. No confirmation, replication or qualified speedup is inferred from these startup samples.

## User-selected full-core95 profile

At the user's request, the earlier two-worker loop was stopped cleanly and a distinct frozen plan was created
at `.scratch/autoresearch-full-core95`. Code head `ba85e0d351e30b67ad1a5a4642ca7740d41d403f` adds a full-core
profile and measured best-effort process-group CPU ceiling. All compared arms use eight workers and CPUs 0–7.
The 95% ceiling is not a utilization guarantee, dummy load, system-wide cap or thermal bypass.

Final checks: 71 behavior tests and three proof verdicts passed, including real busy-child pause/output integrity.
Two native full-core smokes passed exact numerical/text and affinity checks. Their actual whole-trial utilization
was 29.27% / 28.28%, with no throttling needed; no sustained-95% or performance-win claim is made.
Persistent replacement service `PhoneLlamaFullCore95` continued into screening and passed a new native warmup.
The [control guide](bench/phone/AUTORESEARCH.md) records commands and unchanged safety limits.
