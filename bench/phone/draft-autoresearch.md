# Draft: evidence-guided local phone evaluation loop

Downstream-only continuation. Refs #1/#3; reuses PR #4 at inspected head `4efda835bc4cba8240aed7d3b1fcec3b5b96ffe2`, not a competing synthetic sweep or an update to its shared branch.

## Scope

- Reuse the reviewed frozen runner/primary-metric summary and 35 behavior tests. Add native phone affinity attestation, resource/deadline/pause/stop controls and fail-fast unattended execution.
- A frozen CPU-budget bank starts with head-only, attention-only and single-layer-only isolations. Head-depth neighbors require independent parent qualification. Previously rejected combined policies and blocked packed-model work are excluded.
- Correctness smoke → screening → fresh five-pair 128/512-token confirmation → independent replication. Only the prespecified total-wall primary can qualify; secondary metrics or pooled failed batches cannot rescue it.
- Immutable input/oracle/source hashes and append-only raw journals; resume revalidates evidence and never overwrites attempts. One service lease and shared benchmark lock prevent competing work.
- No source-writing model agent, additional toolchain, unsafe/proof/API change, default update or remote write. Existing native binaries and public model cache are reused.

## Exercised checks and limits

Final `make phone-check` passed 67 behavior tests and all three existing proof verdicts. Test-first regressions reproduced process-safety/state failures, duplicate-service cache corruption and unavailable restricted-context dispatch. Initial setup smokes and the eight-core screen's real affinity-change failure remain separate and unselected. Stable-budget startup evidence is recorded in `bench/phone/autoresearch-startup.json` after completion, not inferred from those fixtures or a plan.

The control guide is `bench/phone/AUTORESEARCH.md`. This measures Android / Arch ARM proot, not native Android or Renan's Intel baseline. Android's allowance varies: the continuing plan explicitly imposes 0,1,4,5 without weakening actual child-mask checks. Idle/mains and thermal ceilings are not qualified; pauses and sampled resource limits are safeguards, not temperature proof. A bounded local qualification never means fully optimized or publication-ready.

Credit Renan Vinícius (@nuxyel) for the original model, proofs and baselines; Kevin/downstream contributors for PR #4's runner; OMP for these independent phone changes. No Modular implementation is copied.

Parent-only publication after live authorization, destination/ownership and exact-head checks. Keep this topic separate from runtime optimizations, do not close the broader performance issues and do not target upstream or BendHub automatically.
