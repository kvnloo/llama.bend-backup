#!/usr/bin/env python3
"""Serialized phone experiments; build/check/oracles must finish before timing.

Each trial is delegated to phone_bench.py's native-ARM/proot/token-or-bit gates
and host-wide lock. No remote execution or agent processes. Phases can be run
separately; no source is edited by this runner.
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".scratch/phone"
ORACLES = ROOT / "data/smollm2-135m/phone-oracles"
WEIGHTS = {"h0.q": (576, 576), "h0.k": (192, 576), "h0.v": (192, 576),
           "h0.o": (576, 576), "h0.gate": (1536, 576), "h0.up": (1536, 576),
           "h0.down": (576, 1536), "emb": (49152, 576)}
CPUS = "0-1,4-5"


def trial(phase: str, options: list[str], cooldown: float) -> dict:
    command = [sys.executable, str(ROOT / "scripts/phone_bench.py"),
               "--records", str(OUT / (phase + ".jsonl")), "--logs", str(OUT / "logs"),
               "--source", str(ROOT / "demo/phone_gen.bend"),
               "--source", str(ROOT / "demo/phone_matvec.bend"),
               "--source", str(ROOT / "demo/phone_blocks.bend"), *options]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if completed.returncode:
        raise RuntimeError(f"trial failed: {command!r}\n{completed.stderr}")
    summary = json.loads(completed.stdout)
    print(json.dumps(summary), flush=True)
    time.sleep(cooldown)
    return summary


def generation(tag: str, threads: int, cpus: str, count=32, opts=None,
               expected=None, prompt="Once upon a time") -> list[str]:
    options = ["--exe", str(ROOT / ".scratch" / ("phone-gen" if opts is not None else "gen")),
               "--threads", str(threads), "--cpus", cpus, "--tokens", str(count),
               "--tag", tag, "--line-buffer", "--prompt", prompt, "--timeout", "600"]
    if expected:
        options += ["--expected", str(expected)]
    if opts is not None:
        options += [str(value) for value in opts]
    return options


def run_affinity(rng, cooldown):
    configs = [(1, str(cpu)) for cpu in (0, 1, 4, 5)]
    configs += [(threads, CPUS) for threads in (1, 2, 4, 8, 16)]
    rng.shuffle(configs)
    for threads, cpus in configs:
        trial("affinity", generation(f"affinity-t{threads}-c{cpus}", threads, cpus), cooldown)


def run_matvec(rng, cooldown):
    # 192 scalar shape/thread/depth/grain configurations. The negative grouped
    # reader gets a separate bounded phase, not a full-model-sized stress sweep.
    configs = [(name, threads, depth, 0, "scalar")
               for name, threads, depth in itertools.product(WEIGHTS, (1, 4, 8), range(7))]
    # Shape-adaptive coalescing is distinct from changing the dot kernel.
    configs += [(name, 4, 4, grain, "scalar")
                for name, grain in itertools.product(WEIGHTS, (16, 64, 128))]
    rng.shuffle(configs)
    for name, threads, depth, grain, access in configs:
        rows, cols = WEIGHTS[name]
        repeats = 8 if name == "emb" else 256
        options = ["--mode", "matvec", "--exe", str(ROOT / ".scratch/phone-matvec"),
                   "--weight", name, "--rows", str(rows), "--cols", str(cols),
                   "--depth", str(depth), "--grain", str(grain), "--access", access,
                   "--repeats", str(repeats), "--threads", str(threads),
                   "--cpus", "4" if threads == 1 else CPUS,
                   "--expected", str(ORACLES / (name + ".bits")),
                   "--tag", f"mv-{name}-t{threads}-d{depth}-g{grain}-{access}"]
        trial("matvec", options, cooldown)
    print(json.dumps({"distinct_planned_matvec_configs": len(configs)}), flush=True)

def run_memory(cooldown):
    for name, depth, access in itertools.product(("h0.k", "h0.q"), (4, 6), ("scalar", "blocks")):
        rows, cols = WEIGHTS[name]
        # Unequal repeat counts deliberately bound a clearly negative prototype;
        # these are diagnostics, not an A/B speedup acceptance experiment.
        trial("memory", ["--mode", "matvec", "--exe", str(ROOT / ".scratch/phone-matvec"),
              "--weight", name, "--rows", str(rows), "--cols", str(cols),
              "--depth", str(depth), "--access", access, "--repeats", "1" if access == "blocks" else "256",
              "--threads", "1", "--cpus", "4", "--timeout", "10",
              "--expected", str(ORACLES / (name + ".bits")),
              "--tag", f"memory-{name}-d{depth}-{access}"], cooldown)



def run_adaptive(rng, cooldown):
    configs = [(d, min(d + 1, 6) if d else 0, 0, 0 if d == 0 else 1) for d in range(7)]
    configs += [(4, 5, grain, 1) for grain in (16, 32, 64, 128, 256)]
    rng.shuffle(configs)
    for opts in configs:
        tag = "adaptive-" + "-".join(map(str, opts))
        trial("adaptive", generation(tag, 4, CPUS, opts=opts), cooldown)


def best_adaptive() -> tuple[int, ...]:
    rows = [json.loads(line) for line in (OUT / "adaptive.jsonl").read_text().splitlines()]
    usable = [row for row in rows if row["correctness"] == "reference-token-identical"
              and row["affinityHeld"] is True]
    if not usable:
        raise ValueError("no affinity-qualified adaptive trial")
    winner = min(usable, key=lambda row: row["decode_mean_ms"])
    return tuple(int(word) for word in winner["tag"].removeprefix("adaptive-").split("-"))


def run_confirm(rng, cooldown):
    candidate = best_adaptive()
    control = (4, 5, 0, 1)
    print(json.dumps({"candidate": candidate, "control": control,
                      "selection": "exploratory, not yet a speedup claim"}), flush=True)
    for tokens in (128, 512):
        for pair in range(5):
            order = [("A", control), ("B", candidate)]
            rng.shuffle(order)
            results = {}
            for arm, opts in order:
                result = trial("confirm", generation(f"confirm-{tokens}-pair{pair}-{arm}", 4, CPUS,
                               count=tokens, opts=opts, expected=ORACLES / "decode512.ids"), cooldown)
                results[arm] = result["decode_mean_ms"]
            print(json.dumps({"tokens": tokens, "pair": pair, "arms_ms": results}), flush=True)


def run_thread_confirm(rng, cooldown):
    destination = OUT / "thread-confirm.jsonl"
    if destination.exists() and destination.stat().st_size:
        raise ValueError("preserve the existing thread-confirm campaign before running another")
    print(json.dumps({"controlThreads": 8, "candidateThreads": 4, "cpus": CPUS,
                      "scope": "same original generator; imposed four-core mask, not full-phone optimum"}), flush=True)
    for tokens in (128, 512):
        for pair in range(5):
            order = [("A", 8), ("B", 4)]
            rng.shuffle(order)
            for arm, threads in order:
                trial("thread-confirm",
                      generation(f"confirm-{tokens}-pair{pair}-{arm}", threads, CPUS,
                                 count=tokens, expected=ORACLES / "decode512.ids"), cooldown)


def run_prefill(cooldown):
    cases = json.loads((ORACLES / "prompts.json").read_text())
    candidate = best_adaptive()
    for count in (4, 32, 128, 512):
        name = f"prefill{count}"
        for arm, opts in (("A", (4, 5, 0, 1)), ("B", candidate)):
            case = cases[name]
            trial("prefill", generation(f"{name}-{arm}", 4, CPUS, count=1, opts=opts,
                  expected=ORACLES / (name + ".ids"), prompt=case["prompt"]), cooldown)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("affinity", "matvec", "memory", "adaptive", "confirm", "prefill", "thread-confirm"))
    parser.add_argument("--seed", type=int, default=20261014)
    parser.add_argument("--cooldown", type=float, default=1.0,
                        help="fixed pause, not proof of thermal recovery")
    args = parser.parse_args()
    if args.cooldown < 0:
        parser.error("cooldown must be nonnegative")
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    if args.phase == "affinity":
        run_affinity(rng, args.cooldown)
    elif args.phase == "matvec":
        run_matvec(rng, args.cooldown)
    elif args.phase == "memory":
        run_memory(args.cooldown)
    elif args.phase == "adaptive":
        run_adaptive(rng, args.cooldown)
    elif args.phase == "confirm":
        run_confirm(rng, args.cooldown)
    elif args.phase == "thread-confirm":
        run_thread_confirm(rng, args.cooldown)
    else:
        run_prefill(args.cooldown)


if __name__ == "__main__":
    main()
