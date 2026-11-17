"""Key a green-background sprite board; preserve the original, review edges.

Suitable only when the subject is known not to contain green. This estimates
coverage from green excess and unmixes the measured background color; it is
not a general-purpose segmentation tool or a substitute for visual review.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--floor", type=float, default=0.09)
    args = ap.parse_args()
    if args.output.exists() or args.source.resolve() == args.output.resolve():
        raise ValueError("Output must be a new file")
    with Image.open(args.source) as im:
        rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
    r, g, b = (rgb[:, :, i] for i in range(3))
    excess = np.maximum(0.0, g - np.maximum(r, b))
    confident_background = (g > 170) & (excess > 120)
    if confident_background.mean() < .2:
        raise ValueError("Image does not contain enough identifiable green background")
    background = np.median(rgb[confident_background], axis=0)
    bg_excess = float(background[1] - max(background[0], background[2]))
    if bg_excess < 120:
        raise ValueError("Estimated background is not strongly green")
    alpha = np.clip(1.0 - excess / bg_excess, 0.0, 1.0)
    alpha[alpha < args.floor] = 0.0
    safe = np.maximum(alpha, 1e-6)[:, :, None]
    foreground = np.clip((rgb - (1.0 - alpha[:, :, None]) * background) / safe, 0, 255)
    rgba = np.concatenate((foreground, alpha[:, :, None] * 255), axis=2).astype(np.uint8)
    rgba[alpha == 0] = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(args.output)
    args.output.with_suffix(".json").write_text(json.dumps({
        "source": str(args.source), "source_sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
        "background_rgb_median": background.tolist(), "background_excess": bg_excess,
        "alpha_floor": args.floor, "fully_transparent_pixels": int((alpha == 0).sum()),
        "note": "Visual review required: edge color, holes, fine hair and actual pose."},
        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
