# Draft: native ARM/proot phone experiment gates

Refs #1 and #3; builds on diagnostics draft #2. Downstream-only experiment branch, not an upstream release or package update.

## Scope

- Native AArch64 / Android-kernel / Arch ARM proot guard, real task affinity, bounded child execution and a shared one-trial lock.
- Preserve the existing stdout-only latency report and released model API/arithmetic/proofs.
- Opt-in shape-adaptive band loader, real-checkpoint matvec loops and independent NumPy/PyTorch oracles.
- A bounded four-word reader experiment, retained only to reproduce a losing result; never used by the released model.
- Serial exploration and five randomized A/B pairs at 128 and 512 tokens. Reject incomplete/duplicate arms, changed bits, unknown affinity and a misleading positive median.
- CI `make phone-check`: diagnostic behavior tests and all experiment proof checks; no timed workload or new model download.

## Exercised verification

Native Bend 2.0.37 / Lean 4.34.0 / Clang 23.1.1 on Android / Arch ARM proot. `make laws`, full 135M `make check`, all 23 local native baseline `make bits` outputs, 16 diagnostic behavior tests and all three experiment `--verdict` checks passed. Full campaign has 249 accepted native trials and 192 distinct matvec configurations, with exact reference IDs/full matrix bits. Test-first regressions were red before implementation/fixes and green afterward.

## Non-promotion boundary

No production speedup/default change is proposed. Band-depth confirmation failed the conservative 5% paired decode gate at both lengths; grouped reads were strongly slower. Temperature telemetry was inaccessible, and loading includes proot/caches. Detailed receipts/report arrive in the separate stacked results draft. No claim of historical x86 bit equivalence, all-model inference, GPU acceleration or thermal ceiling.

Model/proof/baseline credit: Renan Vinícius (@nuxyel). Phone measurements are OMP-collected on the user's existing Tern/OmaLauncher session, distinct from the issue-#3 remote dot/factory worker. Do not close the broader performance issues merely by merging diagnostics.

Publication requires parent-side live authorization and exact base/head checks. This local body is not a published PR.
