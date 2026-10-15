# Phone measurements: reproduction and offline review

Measured findings, hardware limits, credit, exact tested code head and checks: [REPORT.md](../../REPORT.md). Raw corpus: [2026-10-14](2026-10-14). This corpus is **Android / Arch ARM proot**, not native Android or a remote host.

## Retained public artifacts

- Six `*.jsonl.gz` phase receipts: commands, source/executable hashes, observed affinity, full memory/frequency samples, timing and strict correctness results. `smoke.jsonl.gz` retains early exploratory receipts separately.
- `summary.json`: reproducible aggregation, including paired spreads and rejected 5% gates.
- `manifest.json`: compressed/uncompressed SHA256, individual native-log/oracle hashes, tested-source hashes and profile ranges. Absolute receipt paths describe the original phone workspace; they are not instructions to access a parent machine's paths.
- `native-output.tar.gz`: stdout/stderr for accepted trials; archive paths are relative to the phone's `.scratch/` directory.
- `oracles.tar.gz`: independent full-vector bit oracles, PyTorch token IDs, exact prompt definitions and public checkpoint/version manifest. No weights, credentials, model binaries, venv or private prompts are committed.

The six-phase corpus contains 249 accepted trials and 192 distinct matrix configurations. Earlier smoke collector hashes are historical: the collector evolved before the campaign. Six-phase timed-source hashes were checked against the final code without changing those sources after timing.

## Offline reanalysis: no phone, model download or remote access

Run from this repository with Python 3.14 (stdlib only for this step):

```sh
python3 - <<'PY'
from pathlib import Path
import gzip, hashlib, json, tarfile

root = Path('bench/phone/2026-10-14')
manifest = json.loads((root / 'manifest.json').read_text())
review = Path('.scratch/phone-review')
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
for name, expected in manifest['sourceSnapshotSha256'].items():
    assert sha(Path(name).read_bytes()) == expected, name
print('Artifact, native-log, oracle and timed-source hashes verified')
PY
python3 scripts/phone_summary.py .scratch/phone-review --output .scratch/phone-review/summary.json
cmp .scratch/phone-review/summary.json bench/phone/2026-10-14/summary.json
```

This validates archived evidence; it does not authorize any remote write or prove a current remote head.

## Reuse this phone's existing native toolchain

No ADB, Termux, SSH, extra agent, root, governor change or system install is needed. Existing tool paths:

```sh
export TOOLS=/root/workspace/llama-bend-tools
export PATH="$TOOLS/bend/bin:$TOOLS/lean-4.34.0-linux_aarch64/bin:$TOOLS/prefix/usr/bin:/usr/bin:/bin"
export CC="$TOOLS/prefix/usr/bin/clang"
export LD_LIBRARY_PATH="$TOOLS/prefix/usr/lib"
export BEND_HOME="$TOOLS/bend"
export BEND_NO_TELEMETRY=1
export TMPDIR="$TOOLS/tmp"
make phone-check
```

Explicit `CC` matters: Lean's bundled clang lacked the necessary C resource headers in this environment. Native Clang 23.1.1 uses Bend's stock C11/O3 build, without fast-math or march-native experiments. Existing Python is `reference/.venv/bin/python`; NumPy 2.5.3, torch 2.14.1+cpu and transformers 5.19.0 are pinned in the prepared venv. Initial uv hardlink/copy errors were resolved with workspace-local venv ensurepip and ordinary pip `--no-cache-dir`, not a global Python change.

Workspace-local Arch ARM packages were hash-verified against preexisting pacman metadata before extraction:

| Package | SHA256 |
| --- | --- |
| clang | `b2a2be3f213d5ef06d55eb4cecce2c3ff969b4b3dd08f4ad7be7d2c21c40b809` |
| gcc support files | `067a2aa64f5c7e626e3910fed6fd1f173a1fd9eb6bebaebdd7a7f5be58e170c4` |
| make | `c5c8b56bfbacd875d72823f10c910747714730c4180994d94a176c89ecea1e06` |
| guile | `28fdd4e5d274c0498a8e3026b7ca3694105b880a6143b6114a25fb8e9eda36af` |
| gc | `6667e978482949ffc35931f1ef195354e14af47c3783dd62b2646a4d25573aa3` |

The downloaded archives/extraction helper remain in `/root/workspace/llama-bend-tools`; do not substitute an x86 NDK host compiler. Default Vulkan enumeration is software; the preexisting Turnip ICD was used only for hardware identification, not these benchmarks.

## New native campaign

Precondition: use verified local public SmolLM2-135M data; preserve the existing `.scratch/phone` under an unused name before another campaign. The runner appends receipts, so mixing campaigns invalidates paired completeness. Do not run compiles, proof checks, oracle generation or another timed benchmark alongside timing. Reinspect the current app's affinity; these phase configurations are intentionally specific to the observed mask 0,1,4,5 and will fail rather than silently use unavailable CPU 6.

```sh
make laws check
reference/.venv/bin/python reference/phone_ref.py --matvec --generation
bend demo/phone_gen.bend -o .scratch/phone-gen
bend demo/phone_matvec.bend -o .scratch/phone-matvec
reference/.venv/bin/python scripts/phone_campaign.py matvec
reference/.venv/bin/python scripts/phone_campaign.py memory
reference/.venv/bin/python scripts/phone_campaign.py affinity
reference/.venv/bin/python scripts/phone_campaign.py adaptive
reference/.venv/bin/python scripts/phone_campaign.py confirm
reference/.venv/bin/python scripts/phone_campaign.py prefill
reference/.venv/bin/python scripts/phone_summary.py --output .scratch/phone/summary.json
```

The grouped reader is deliberately bounded to one repetition and a 10-second timeout; do not expand its losing experiment into a large stress sweep. Random seed is 20261014. The one-second pause is not cooling certification. Runner-wide `flock` prevents competing trials from this tooling; unrelated Android app activity remains uncontrolled.

For the upstream repeatability gate, a saved local baseline is required:

```sh
reference/.venv/bin/python reference/bits.py save .scratch/forward .scratch/gen
make bits
```

Freshly saving and comparing bits proves repeatability of the unchanged native baseline, not historical-version equivalence. Existing reference `make check` proves the actual PyTorch behavior. Paired confirmation additionally compares chosen-logit bits and IDs across experimental arms. Only 135M is covered; the released numeric kernel was not changed.

No result should be promoted merely because a single minimum or pooled median looks favorable. Both recorded decode gates failed, temperature was unavailable and loading was not separated from proot/caches. Keep production defaults unchanged unless new controlled, correctness-preserving evidence meets the downstream acceptance criteria.

## Separate fixed-mask worker confirmation

The resumed campaign compares the **original** `.scratch/gen` at eight workers (A) versus four (B), with both
arms explicitly restricted to CPUs 0,1,4,5. Preflight on 2026-10-15 allowed all CPUs 0–7, unlike the earlier
app restriction: this is therefore a deliberately imposed mask, not the current whole-phone optimum.

```sh
reference/.venv/bin/python scripts/phone_campaign.py thread-confirm
reference/.venv/bin/python scripts/phone_summary.py \
  --thread-confirm .scratch/phone/thread-confirm.jsonl \
  --output .scratch/phone/thread-summary.json
```

This phase refuses to append to an existing nonempty thread-confirm file. Preserve that file before a new
campaign; do not combine interrupted campaigns to manufacture five pairs. The original six phase files and
their summary remain unchanged.

Standalone analysis requires exactly five A/B pairs at each of 128/512 tokens; one executable/source identity,
model directory, prompt and fixed affinity; correct worker labels; and complete reference-checked token/bit
counts. Unknown observed affinity or changed bits prevent qualification. The old six-phase summary CLI retains
its previous output, verified byte-for-byte against the archived corpus.

No wrapper loader or mathematical kernel is changed for this comparison. Results still include proot and output
overhead; a paired decode threshold is not thermal qualification or permission to publish.

## Continuing evidence-guided evaluation

[`AUTORESEARCH.md`](AUTORESEARCH.md) documents the local resumable evaluation loop, the live downstream issue/PR
reconnaissance that determines its finite search bank, exact correctness/confirmation/replication boundaries,
resource stops and control commands. It reuses downstream PR #4's reviewed runner rather than repeating the
completed synthetic sweep or reviving failed prefill/loader/packed-model lanes. No source mutation, production
default change or remote write is automated.
