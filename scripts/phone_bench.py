#!/usr/bin/env python3
"""One serialized Android / Arch ARM proot inference trial, with strict token gates.

Builds and oracle generation are deliberately outside the timed region. Stdlib
only; no root, power-control writes, remote execution or agent processes.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import struct
import subprocess
import time
import uuid

from latency_report import report

ROOT = Path(__file__).resolve().parents[1]
TOKEN_LINE = re.compile(r"^\s+id (\d+)\s+logit (\d+)\s", re.M)


def parse_cpu_list(raw: str) -> set[int]:
    cpus = set()
    for part in raw.split(","):
        if not part or not re.fullmatch(r"\d+(?:-\d+)?", part):
            raise ValueError("invalid CPU list")
        bounds = [int(value) for value in part.split("-")]
        lo, hi = bounds[0], bounds[-1]
        if hi < lo:
            raise ValueError("reversed CPU range")
        cpus.update(range(lo, hi + 1))
    return cpus


def checked_generation(raw: str, expected: list[int], count: int) -> dict:
    prompt = re.search(r"^prompt ids: ([0-9 ]+)\s*$", raw, re.M)
    if prompt is None or not prompt.group(1).split():
        raise ValueError("missing prompt token IDs")
    generated = [(int(id), int(bits)) for id, bits in TOKEN_LINE.findall(raw)]
    ids = [id for id, _ in generated]
    if len(expected) != count or len(ids) != count or ids != expected:
        raise ValueError(f"wrong/incomplete tokens: expected {count}, observed {len(ids)}")
    return {**report(raw), "generated_ids": ids,
            "logit_bits": [bits for _, bits in generated],
            "prompt_tokens": len(prompt.group(1).split())}


def checked_matvec(raw: str, expected: list[int], repetitions: int) -> dict:
    header = re.search(r"^matvec_ms=(\d+) repetitions=(\d+) load_ms=(\d+) checksum=(\d+)$", raw, re.M)
    vector = re.search(r"^bits: ([0-9 ]+)\s*$", raw, re.M)
    if header is None or vector is None or not expected:
        raise ValueError("missing matvec times or output bits")
    elapsed, actual_repetitions, load, checksum = map(int, header.groups())
    bits = [int(word) for word in vector.group(1).split()]
    if bits != expected or actual_repetitions != repetitions or elapsed <= 0:
        raise ValueError("matvec bits/repetitions differ or timer resolution is insufficient")
    return {"matvec_total_ms": elapsed, "matvec_mean_ms": elapsed / repetitions,
            "repetitions": repetitions, "load_s": load / 1000,
            "outputBitsSha256": hashlib.sha256(" ".join(map(str, bits)).encode()).hexdigest(),
            "checksum": checksum}


def status_values(pid: int) -> dict[str, str]:
    try:
        return dict(line.split(":", 1) for line in Path(f"/proc/{pid}/status").read_text().splitlines() if ":" in line)
    except (OSError, ProcessLookupError):
        return {}


def memory() -> dict[str, int]:
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree", "GpuTotal"):
            values[key + "KiB"] = int(value.split()[0])
    return values


def frequencies() -> dict[str, int | None]:
    result = {}
    for policy in (0, 6):
        try:
            result[f"policy{policy}KHz"] = int(Path(f"/sys/devices/system/cpu/cpufreq/policy{policy}/scaling_cur_freq").read_text())
        except OSError:
            result[f"policy{policy}KHz"] = None
    return result


def temperatures() -> dict[str, int]:
    result = {}
    for file in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        try:
            result[file.parent.name] = int(file.read_text())
        except (OSError, ValueError):
            pass
    return result


def sha256(file: Path) -> str:
    with file.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def run_once(args) -> dict:
    if platform.machine() != "aarch64" or "android" not in platform.release().lower():
        raise ValueError("phone results require an aarch64 Android kernel, not a remote x86 host")
    if "Arch Linux ARM" not in Path("/etc/os-release").read_text():
        raise ValueError("this runner requires the existing Arch ARM guest")
    own_status = status_values(os.getpid())
    tracer = int(own_status.get("TracerPid", "0"))
    if not tracer or "proot" not in Path(f"/proc/{tracer}/comm").read_text():
        raise ValueError("proot execution could not be established")
    exe = args.exe.resolve(strict=True)
    with exe.open("rb") as binary:
        header = binary.read(64)
    if header[:6] != b"\x7fELF\x02\x01" or len(header) < 20 or struct.unpack_from("<H", header, 18)[0] != 183:
        raise ValueError("executable is not a native little-endian AArch64 ELF")
    requested = parse_cpu_list(args.cpus) if args.cpus else None
    if requested is not None:
        os.sched_setaffinity(0, requested)
        if os.sched_getaffinity(0) != requested:
            raise ValueError("requested affinity is not available to this Android process")
    expected_path = args.expected or ROOT / "bench/expected-smollm2-135m.txt"
    expected = [int(word) for line in expected_path.read_text().splitlines()
                if not line.startswith("#") for word in line.split()]
    if args.mode == "generation":
        expected = expected[:args.tokens]
    args.logs.mkdir(parents=True, exist_ok=True)
    key = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    stdout_path = args.logs / (key + ".stdout")
    stderr_path = args.logs / (key + ".stderr")
    if args.mode == "generation":
        command = [str(exe), "--threads", str(args.threads), str(args.model.resolve()), args.prompt,
                   str(args.tokens), *args.extra]
    else:
        command = [str(exe), "--threads", str(args.threads), str(args.model.resolve()), args.weight,
                   str(args.rows), str(args.cols), str(args.depth), str(args.grain), str(args.repeats), args.access]
    if args.line_buffer:
        command = ["stdbuf", "-oL", *command]
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    source_files = [ROOT / "llama/main.bend", ROOT / "demo/gen.bend", Path(__file__), ROOT / "scripts/latency_report.py"]
    source_files += [Path(file) for file in args.source]
    info = {
        "environment": "Android / Arch ARM proot", "kernel": platform.release(),
        "architecture": platform.machine(), "sourceHead": head,
        "sourceHeadDescribesBaselineOnly": True,
        "sourceHashes": {str(file): sha256(file) for file in source_files},
        "executableSha256": sha256(exe), "command": command,
        "observedAt": datetime.now(timezone.utc).isoformat(),
        "requestedCpus": sorted(requested) if requested else None,
        "mode": args.mode, "stdoutLineBuffered": args.line_buffer,
        "matvecConfig": ({"weight": args.weight, "rows": args.rows, "cols": args.cols,
                          "depth": args.depth, "grain": args.grain, "access": args.access}
                         if args.mode == "matvec" else None),
        "initialAffinity": sorted(os.sched_getaffinity(0)), "threads": args.threads,
        "memoryBefore": memory(), "frequenciesBefore": frequencies(),
        "temperaturesBeforeMilliC": temperatures(),
        "samplingSeconds": args.sample_seconds, "coldCacheCertified": False,
        "prootFileLoadingOverheadIncluded": True,
        "stdout": str(stdout_path), "stderr": str(stderr_path), "tag": args.tag,
    }
    max_rss = 0
    samples = []
    first_emitted = None
    with stdout_path.open("wb") as out, stderr_path.open("wb") as err:
        started = time.perf_counter()
        proc = subprocess.Popen(command, cwd=ROOT, stdout=out, stderr=err)
        try:
            while proc.poll() is None:
                stamp = time.perf_counter() - started
                if stamp > args.timeout:
                    raise TimeoutError("inference trial timed out")
                state = status_values(proc.pid)
                rss = int(state.get("VmRSS", "0 kB").split()[0])
                max_rss = max(max_rss, rss)
                if first_emitted is None and TOKEN_LINE.search(stdout_path.read_text(errors="replace")):
                    first_emitted = time.perf_counter() - started
                masks = set()
                try:
                    for task in Path(f"/proc/{proc.pid}/task").iterdir():
                        task_status = status_values(int(task.name))
                        if "Cpus_allowed_list" in task_status:
                            masks.add(tuple(sorted(parse_cpu_list(task_status["Cpus_allowed_list"].strip()))))
                except (OSError, ProcessLookupError):
                    pass
                samples.append({"elapsedS": stamp, "rssKiB": rss,
                                "threadAffinityMasks": [list(mask) for mask in sorted(masks)],
                                "frequenciesKHz": frequencies(), "temperaturesMilliC": temperatures()})
                time.sleep(args.sample_seconds)
            exit_code = proc.wait()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        wall = time.perf_counter() - started
    if exit_code:
        raise ValueError(f"inference exited {exit_code}; see {stderr_path}")
    metrics = (checked_generation(stdout_path.read_text(), expected, args.tokens)
               if args.mode == "generation" else checked_matvec(stdout_path.read_text(), expected, args.repeats))
    masks = {tuple(mask) for sample in samples for mask in sample["threadAffinityMasks"]}
    info.update(metrics)
    info.update({
        "wallS": wall, "peakRssKiB": max(max_rss, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss),
        "memoryAfter": memory(), "firstEmittedWallSUpperBound": first_emitted,
        "affinityHeld": all(set(mask) == requested for mask in masks) if requested and masks else None,
        "thermalTelemetry": "available" if any(sample["temperaturesMilliC"] for sample in samples) else "unavailable",
        "samples": samples,
        "correctness": "reference-token-identical" if args.mode == "generation" else "four-accumulator-f32-oracle-bit-identical",
    })
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / ".scratch/gen")
    parser.add_argument("--model", type=Path, default=ROOT / "data/smollm2-135m")
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--prompt", default="Once upon a time")
    parser.add_argument("--mode", choices=("generation", "matvec"), default="generation")
    parser.add_argument("--access", choices=("scalar", "blocks"), default="scalar")
    parser.add_argument("--weight", default="h0.q")
    parser.add_argument("--rows", type=int)
    parser.add_argument("--cols", type=int)
    parser.add_argument("--depth", type=int, choices=range(7), default=0)
    parser.add_argument("--grain", type=int, default=0)
    parser.add_argument("--repeats", type=int, default=128)
    parser.add_argument("--line-buffer", action="store_true")
    parser.add_argument("--tokens", type=int, default=128)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--cpus")
    parser.add_argument("--tag", default="baseline")
    parser.add_argument("--logs", type=Path, default=ROOT / ".scratch/phone-runs")
    parser.add_argument("--records", type=Path, default=ROOT / ".scratch/phone-runs.jsonl")
    parser.add_argument("--lock", type=Path, default=ROOT.parent / ".llama-bend-benchmark.lock")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--sample-seconds", type=float, default=0.2)
    parser.add_argument("--source", action="append", default=[])
    parser.add_argument("extra", nargs="*", help="experiment executable arguments after token count")
    args = parser.parse_args()
    if min(args.tokens, args.threads, args.timeout, args.sample_seconds) <= 0:
        parser.error("counts, timeout and sampling interval must be positive")
    if args.mode == "matvec" and (args.expected is None or not args.rows or not args.cols
                                  or min(args.rows, args.cols, args.repeats) <= 0 or args.grain < 0):
        parser.error("matvec requires an oracle file, positive dimensions/repetitions and nonnegative grain")
    try:
        with args.lock.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = run_once(args)
            args.records.parent.mkdir(parents=True, exist_ok=True)
            with args.records.open("a") as records:
                records.write(json.dumps(result) + "\n")
    except (OSError, ValueError, TimeoutError) as error:
        parser.exit(1, f"phone benchmark: {error}\n")
    keys = ["environment", "tag", "threads", "initialAffinity", "load_s", "wallS",
            "peakRssKiB", "correctness", "thermalTelemetry", "affinityHeld"]
    keys += (["tokens", "decode_mean_ms", "decode_p50_ms", "decode_p95_ms"] if args.mode == "generation"
             else ["repetitions", "matvec_mean_ms", "outputBitsSha256"])
    summary = {key: result[key] for key in keys}
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
