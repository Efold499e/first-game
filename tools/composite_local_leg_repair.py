"""Preserve an original upper body and use ImageGen's corrected lower legs.

Both inputs must depict the same pose/camera/canvas proportions. This simply
composites already generated pixels, never draws or invents a character.
Review the seam, silhouette and neighboring frames; originals remain intact.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base", type=Path)
    ap.add_argument("repair", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--seam-y", type=int, required=True)
    ap.add_argument("--feather", type=int, default=4)
    args = ap.parse_args()
    if args.output.exists():
        raise ValueError("Output already exists")
    base = Image.open(args.base).convert("RGBA")
    repair = Image.open(args.repair).convert("RGBA")
    if repair.width * base.height != repair.height * base.width:
        raise ValueError("Input canvas aspect ratios differ")
    repair = repair.resize(base.size, Image.Resampling.LANCZOS)
    if not (0 <= args.seam_y < base.height) or args.feather < 1:
        raise ValueError("Invalid seam")
    # Blend in premultiplied alpha to avoid transparent-color edge artifacts.
    a = np.asarray(base, dtype=np.float32) / 255.0
    b = np.asarray(repair, dtype=np.float32) / 255.0
    t = np.clip((np.arange(base.height) - args.seam_y) / args.feather, 0, 1)[:, None, None]
    alpha = a[:, :, 3:4] * (1 - t) + b[:, :, 3:4] * t
    rgb_p = a[:, :, :3] * a[:, :, 3:4] * (1 - t) + b[:, :, :3] * b[:, :, 3:4] * t
    rgb = np.divide(rgb_p, alpha, out=np.zeros_like(rgb_p), where=alpha > 1e-7)
    result = np.concatenate((rgb, alpha), axis=2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.rint(result * 255), 0, 255).astype(np.uint8), "RGBA").save(args.output)
    args.output.with_suffix(".json").write_text(json.dumps({
        "base": str(args.base), "base_sha256": hashlib.sha256(args.base.read_bytes()).hexdigest(),
        "repair": str(args.repair), "repair_sha256": hashlib.sha256(args.repair.read_bytes()).hexdigest(),
        "canvas": list(base.size), "seam_y": args.seam_y, "feather_px": args.feather,
        "note": "Experimental compositing; inspect seam, pose and animation."},
        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
