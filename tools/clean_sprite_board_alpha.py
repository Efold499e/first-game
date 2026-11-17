"""Remove isolated background alpha specks while preserving nearby edge alpha.

This is a conservative cleanup for a square workboard, not character drawing.
Inspect each cleaned board on light/dark backgrounds. The original is untouched.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--threshold", type=int, default=16)
    ap.add_argument("--radius", type=int, default=3)
    ap.add_argument("--grid", type=int, choices=(1, 2, 3), default=2)
    args = ap.parse_args()
    if args.source.resolve() == args.output.resolve() or args.output.exists():
        raise ValueError("Output must be a new file, distinct from source")
    with Image.open(args.source) as im:
        rgba = np.array(im.convert("RGBA"))
    h, w = rgba.shape[:2]
    if h % args.grid or w % args.grid:
        raise ValueError("Board dimensions must be divisible by grid size")
    cleaned = rgba.copy()
    reports = []
    cw, ch = w // args.grid, h // args.grid
    for cell in range(args.grid * args.grid):
        x, y = (cell % args.grid) * cw, (cell // args.grid) * ch
        region = rgba[y:y+ch, x:x+cw]
        alpha = region[:, :, 3]
        labels, count = ndimage.label(alpha > args.threshold)
        sizes = np.bincount(labels.ravel(), minlength=count + 1)
        sizes[0] = 0
        if sizes.max(initial=0) < 500:
            raise ValueError(f"Cell {cell} has no sufficiently large foreground")
        main_id = int(sizes.argmax())
        main = labels == main_id
        near = ndimage.binary_dilation(main, iterations=args.radius)
        removed = (alpha > 0) & ~near
        part = cleaned[y:y+ch, x:x+cw]
        part[~near] = 0
        reports.append({"cell": cell, "foreground_pixels_over_threshold": int(main.sum()),
                        "removed_nonzero_alpha_pixels": int(removed.sum())})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(cleaned, "RGBA").save(args.output)
    args.output.with_suffix(".json").write_text(json.dumps({
        "source": str(args.source), "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
        "threshold": args.threshold, "radius_px": args.radius, "grid": args.grid, "cells": reports,
        "note": "Inspect small disconnected details and alpha edges manually; this is not visual approval."},
        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
