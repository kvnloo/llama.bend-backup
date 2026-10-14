"""Phone experiment oracles: released four-sum matvec bits and PyTorch tokens.

No alternative weights, quantization or relaxed tolerances. Public pinned model
files must already have passed prep.py --check; no downloads happen here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from models import D, HF, MODEL, REV

WEIGHTS = {
    "h0.q": (576, 576), "h0.k": (192, 576), "h0.v": (192, 576),
    "h0.o": (576, 576), "h0.gate": (1536, 576), "h0.up": (1536, 576),
    "h0.down": (576, 1536), "emb": (49152, 576),
}


def four_sum_ones(weights: np.ndarray) -> np.ndarray:
    """Independent NumPy F32 oracle for dotr's rotating four accumulators.

    The input is all ones. Every multiply and add still rounds in F32; the
    final rotation also matches dotr for column counts not divisible by four.
    """
    rows, cols = weights.shape
    accumulators = np.zeros((4, rows), dtype=np.float32)
    for col in range(cols):
        lane = col % 4
        product = np.multiply(weights[:, col], np.float32(1), dtype=np.float32)
        accumulators[lane] = np.add(accumulators[lane], product, dtype=np.float32)
    accumulators = np.roll(accumulators, -(cols % 4), axis=0)
    return np.add(np.add(accumulators[0], accumulators[1], dtype=np.float32),
                  np.add(accumulators[2], accumulators[3], dtype=np.float32), dtype=np.float32)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matvec", action="store_true")
    parser.add_argument("--generation", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(D) / "phone-oracles")
    args = parser.parse_args()
    if MODEL != "smollm2-135m":
        parser.error("these actual-checkpoint dimensions are for smollm2-135m")
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {"model": MODEL, "revision": REV, "numpy": np.__version__}
    with (Path(HF) / "model.safetensors").open("rb") as checkpoint:
        manifest["checkpointSha256"] = hashlib.file_digest(checkpoint, "sha256").hexdigest()
    if args.matvec:
        for name, (rows, cols) in WEIGHTS.items():
            weights = np.fromfile(Path(D) / "w" / (name + ".bin"), dtype="<f4").reshape(rows, cols)
            bits = four_sum_ones(weights).view("<u4")
            (args.output / (name + ".bits")).write_text(" ".join(map(str, bits.tolist())) + "\n")
            print(f"matvec oracle: {name}, {rows}x{cols}, exact F32 rotation")
    if args.generation:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM
        from tokenizers import Tokenizer
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        model = AutoModelForCausalLM.from_pretrained(HF, dtype=torch.float32,
                                                   attn_implementation="eager").eval()
        tokenizer = Tokenizer.from_file(str(Path(HF) / "tokenizer.json"))
        manifest.update({"torch": torch.__version__, "transformers": transformers.__version__})
        prompts = [("decode512", "Once upon a time", 512)]
        for count in (4, 32, 128, 512):
            text = " ".join(["Hello"] * count)
            ids = tokenizer.encode(text, add_special_tokens=False).ids
            if len(ids) != count:
                raise ValueError(f"prefill prompt has {len(ids)} tokens, wanted {count}")
            prompts.append((f"prefill{count}", text, 1))
        cases = {}
        with torch.inference_mode():
            for name, text, count in prompts:
                ids = tokenizer.encode(text, add_special_tokens=False).ids
                source = torch.tensor([ids], dtype=torch.long)
                output = model.generate(source, max_new_tokens=count, do_sample=False,
                                        pad_token_id=0, eos_token_id=0)
                generated = output[0, len(ids):].tolist()
                if len(generated) != count:
                    raise ValueError(f"{name} stopped at {len(generated)} tokens, wanted {count}")
                (args.output / (name + ".ids")).write_text(" ".join(map(str, generated)) + "\n")
                cases[name] = {"prompt": text, "promptTokens": len(ids), "generatedTokens": count}
                print(f"token oracle: {name}, {len(ids)} prompt + {count} generated")
        (args.output / "prompts.json").write_text(json.dumps(cases, indent=2) + "\n")
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
