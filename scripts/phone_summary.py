#!/usr/bin/env python3
"""Aggregate completed phone records, preserving paired trials and caveats."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
PHASES = ("affinity", "matvec", "memory", "adaptive", "confirm", "prefill")


def paired(rows: list[dict], tokens: int) -> dict:
    pairs = {}
    for row in rows:
        tag = row["tag"].split("-")
        if tag[1] != str(tokens):
            continue
        arms = pairs.setdefault(tag[2], {})
        if tag[3] in arms:
            raise ValueError("duplicate confirmation arm; analyze one campaign at a time")
        arms[tag[3]] = row
    if len(pairs) != 5 or any(set(arms) != {"A", "B"} for arms in pairs.values()):
        raise ValueError(f"{tokens}-token confirmation is incomplete (need five A/B pairs)")
    differences = [100 * (arms["A"]["decode_mean_ms"] - arms["B"]["decode_mean_ms"])
                   / arms["A"]["decode_mean_ms"] for arms in pairs.values()]
    bit_identity = all(arms["A"]["logit_bits"] == arms["B"]["logit_bits"]
                       and arms["A"]["generated_ids"] == arms["B"]["generated_ids"] for arms in pairs.values())
    affinities_held = all(row["affinityHeld"] is True for arms in pairs.values() for row in arms.values())
    return {"tokens": tokens, "pairs": 5,
            "controlMedianMs": statistics.median(arms["A"]["decode_mean_ms"] for arms in pairs.values()),
            "candidateMedianMs": statistics.median(arms["B"]["decode_mean_ms"] for arms in pairs.values()),
            "pairedImprovementPercent": differences,
            "medianPairedImprovementPercent": statistics.median(differences),
            "minPairedImprovementPercent": min(differences), "maxPairedImprovementPercent": max(differences),
            "chosenLogitBitsAndTokensIdentical": bit_identity,
            "controlLoadMedianS": statistics.median(arms["A"]["load_s"] for arms in pairs.values()),
            "candidateLoadMedianS": statistics.median(arms["B"]["load_s"] for arms in pairs.values()),
            "controlPeakRssMedianKiB": statistics.median(arms["A"]["peakRssKiB"] for arms in pairs.values()),
            "candidatePeakRssMedianKiB": statistics.median(arms["B"]["peakRssKiB"] for arms in pairs.values()),
            "allAffinitiesHeld": affinities_held,
            "meetsFivePercentPairedDecodeThreshold": bit_identity and affinities_held and min(differences) >= 5}


def summarize(directory: Path) -> dict:
    phases = {}
    hashes = {}
    for phase in PHASES:
        file = directory / (phase + ".jsonl")
        data = file.read_bytes()
        phases[phase] = [json.loads(line) for line in data.splitlines()]
        hashes[phase] = hashlib.sha256(data).hexdigest()
        if not phases[phase]:
            raise ValueError(f"empty phase: {phase}")
    mv = phases["matvec"]
    distinct = {tuple(sorted(row["matvecConfig"].items())) + (("threads", row["threads"]),) for row in mv}
    if len(distinct) < 100:
        raise ValueError("fewer than 100 distinct matvec configurations completed")
    best = []
    for weight in sorted({row["matvecConfig"]["weight"] for row in mv}):
        for threads in (1, 4, 8):
            rows = [row for row in mv if row["matvecConfig"]["weight"] == weight and row["threads"] == threads]
            winner = min(rows, key=lambda row: row["matvec_mean_ms"])
            best.append({"weight": weight, "threads": threads, **winner["matvecConfig"],
                         "matvecMeanMs": winner["matvec_mean_ms"]})
    return {
        "environment": "Android / Arch ARM proot",
        "phaseCounts": {phase: len(rows) for phase, rows in phases.items()},
        "recordSha256": hashes, "distinctMatvecConfigurations": len(distinct),
        "bestExploratoryMatvecConfigurations": best,
        "affinity": [{key: row[key] for key in ("tag", "threads", "initialAffinity", "decode_mean_ms",
                     "decode_p50_ms", "decode_p95_ms", "load_s", "peakRssKiB", "affinityHeld")}
                     for row in phases["affinity"]],
        "adaptive": [{key: row[key] for key in ("tag", "decode_mean_ms", "load_s", "peakRssKiB")}
                     for row in phases["adaptive"]],
        "memoryAccess": [{key: row[key] for key in ("tag", "matvec_mean_ms", "repetitions", "peakRssKiB")}
                         for row in phases["memory"]],
        "confirm": [paired(phases["confirm"], tokens) for tokens in (128, 512)],
        "prefill": [{key: row[key] for key in ("tag", "prompt_tokens", "load_s", "wallS",
                    "first_generated_ms_since_generation_start", "firstEmittedWallSUpperBound", "peakRssKiB")}
                    for row in phases["prefill"]],
        "limitations": ["Temperature telemetry unavailable: no sustained thermal ceiling qualification.",
                        "Only CPUs 0,1,4,5 available; 8/16 threads are oversubscription, not 8/16 cores.",
                        "Loading includes proot overhead; cold cache and native Android cost not isolated.",
                        "Generation timestamps include printing and have 1ms resolution.",
                        "First generated timestamp combines serial prefill and first logits, not pure prefill.",
                        "Grouped-reader diagnostics use unequal repeat counts and are not positive A/B claims.",
                        "Single-sample exploration selects candidates; only paired confirmation tests a win."]}


def thread_confirmation(file: Path) -> dict:
    """Confirm only worker count changes, not binaries, masks or prompts."""
    data = file.read_bytes()
    rows = [json.loads(line) for line in data.splitlines()]
    tags = {f"confirm-{tokens}-pair{pair}-{arm}"
            for tokens in (128, 512) for pair in range(5) for arm in ("A", "B")}
    if len(rows) != 20 or {row["tag"] for row in rows} != tags:
        raise ValueError("thread confirmation needs exactly five A/B pairs at both lengths")
    baseline = rows[0]
    fields = ("environment", "executableSha256", "sourceHead", "sourceHashes",
              "requestedCpus", "prompt_tokens")
    if baseline["environment"] != "Android / Arch ARM proot" or baseline["requestedCpus"] != [0, 1, 4, 5]:
        raise ValueError("thread confirmation requires the fixed original four-core mask")
    common_command = None
    for row in rows:
        if any(row[key] != baseline[key] for key in fields):
            raise ValueError("mixed executable, source, affinity or prompt metadata")
        _, count, _, arm = row["tag"].split("-")
        tokens = int(count)
        threads = 8 if arm == "A" else 4
        if (row["threads"] != threads or row["tokens"] != tokens
                or len(row["generated_ids"]) != tokens or len(row["logit_bits"]) != tokens
                or row["mode"] != "generation" or row["correctness"] != "reference-token-identical"
                or row["initialAffinity"] != baseline["requestedCpus"]):
            raise ValueError("wrong worker arm, token count or generation contract")
        command = row["command"]
        if command[:2] == ["stdbuf", "-oL"]:
            command = command[2:]
        if (len(command) != 6 or Path(command[0]).name != "gen" or command[1:3] != ["--threads", str(threads)]
                or command[-1] != str(tokens)):
            raise ValueError("thread confirmation must use only the original generator")
        signature = (command[0], command[3], command[4])
        if common_command is not None and signature != common_command:
            raise ValueError("mixed generator, model directory or prompt")
        common_command = signature
    return {
        "environment": baseline["environment"], "acceptedTrials": len(rows),
        "recordSha256": hashlib.sha256(data).hexdigest(),
        "comparison": {"controlThreads": 8, "candidateThreads": 4,
                       **{key: baseline[key] for key in fields if key != "environment"}},
        "confirm": [paired(rows, tokens) for tokens in (128, 512)],
        "limitations": [
            "Fixed CPUs 0,1,4,5: eight workers oversubscribe this imposed mask, not the whole phone.",
            "Current preflight allowed CPUs 0-7; this does not measure the best full-eight-core configuration.",
            "No idle/mains or thermal-ceiling qualification; temperature visibility is reported per receipt.",
            "Loader includes proot/conversion/cache effects; cold cache and native Android cost are not isolated.",
            "Generation clocks have 1ms resolution and include output overhead.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=ROOT / ".scratch/phone")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--thread-confirm", type=Path,
                        help="analyze a standalone original-generator 8-vs-4-worker JSONL")
    args = parser.parse_args()
    result = thread_confirmation(args.thread_confirm) if args.thread_confirm else summarize(args.directory)
    text = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
