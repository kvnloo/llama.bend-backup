# Draft: reproducible Android / Arch ARM proot 135M results

Stack on the phone diagnostics draft. Refs #1 and #3; does not update the independently active remote worker's PR #2 branch.

- `REPORT.md`: local-execution/hardware proof, native compatibility, measured thread scaling, paired rejection, model-loading/prefill limits, memory/frequency profiles, actual verification and downstream handoff.
- `bench/phone/2026-10-14`: 249 accepted trial receipts, 192 distinct matrix configurations, archived native stdout/stderr, independent bit/token oracles and SHA256 manifest.
- `bench/phone/README.md`: stdlib-only offline integrity/reanalysis and existing-toolchain native reproduction; no extra agent/access environment.
- `NOTES.md`: record the phone experiment without attributing these measurements to Renan or promoting a losing candidate.

No production numerical code/defaults change in this results commit. Five A/B pairs at each generation length did not satisfy the conservative 5% decode gate. Candidate loading medians fell at higher peak RSS, but proot/cache effects and unreadable temperature prevent qualification. The SIMD-friendly owned-reader prototype was rejected. Four permitted app cores are not all eight physical cores; eight/sixteen workers oversubscribe them.

The underlying code passed both proof kernels, original 135M correctness gates, 23 freshly saved native baseline bit snapshots and 16 diagnostic tests. Chosen-logit bits and token IDs matched across all confirmation pairs; full matvec results matched the independent four-sum F32 oracle. Fresh baseline snapshots are not Renan's historical x86/Bend-version bits. Only 135M CPU inference was tested.

Credit Renan Vinícius (@nuxyel) for the original model, proofs and upstream baselines. These OMP-collected phone results are separate from Intel and remote sandbox measurements. No remote write has occurred from this session. Parent must check live authorization, exact heads and downstream destination before pushing/opening this draft; cached receipts never substitute for those checks.
