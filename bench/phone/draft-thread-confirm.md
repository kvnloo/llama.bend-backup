# Draft: confirm original-generator worker scaling without promoting noisy gains

Downstream-only continuation of the phone diagnostics/results stack; refs #1 and #3, not a shared PR #2 update or an upstream/BendHub release.

## Scope

- Standalone `thread-confirm` phase: five randomized eight-versus-four-worker pairs at both 128 and 512 tokens, same original native generator, model and prompt, fixed CPUs 0,1,4,5.
- Strict standalone summary rejects mixed masks/binaries/sources/prompts, wrong worker labels, missing/duplicate arms and incomplete token/bit counts. Existing bit/affinity/paired-improvement acceptance is reused.
- Four new behavior regressions; previous six-phase output remains byte-identical.
- New raw/native-log receipts, manifests, report and offline reproduction under `bench/phone/2026-10-15/`.

## Measured decision

All 20 native trials matched public reference IDs and observed affinity; chosen-logit bits and IDs matched between every paired arm. Four workers were often faster, but **both conservative 5% decode gates failed**: a 128-token pair regressed, and some 512-token improvements were below 5%. No production defaults or mathematical/numerical paths changed. Full paired spreads are retained rather than selecting favorable samples.

Preflight now allowed all eight CPUs. This comparison deliberately imposed the historical four-core mask and does not establish the current full-phone optimum. Temperature remained unreadable; frequency/background activity and proot/page-cache effects are not isolated. Label results Android / Arch ARM proot, not native Android.

## Actual verification

New tests failed before implementation for the missing summary function. Final `make phone-check` passed 15 phone tests plus five latency tests and all three proof checks. Serialized native phase plus summary completed in 1442.18 seconds. Packaging matched timed-source hashes and the exact earlier original-generator binary; compressed/native-log/source/oracle integrity and byte-identical offline summary reconstruction passed. Prior full reference/bit checks were not rerun or represented as new results.

Credit Renan Vinícius (@nuxyel) for the original model, proofs and upstream baselines; these phone measurements were collected by OMP. Preserve both existing local publication refs. Do not close broader optimization or thermal-qualification issues based on this measurement-only continuation.

No push/comment/PR/merge occurred. Parent publication only after live authorization, destination/ownership checks and exact current base/head reads; cached receipts are never authorization. Intended stack base is the retained phone-results branch, reconciled with live state before any write.
