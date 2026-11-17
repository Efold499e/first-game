"""Experimentally reduce olive green on dark hair close to transparency.

Requires a character without green details; preserves alpha and never paints or
removes pixels. Saves a separate result and report; inspect fine hair against
black and white. This is not a general purpose chroma-key solution.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    if args.output.exists() or args.output.with_suffix(".json").exists():
        raise ValueError("Choose a new output")
    rgba = np.asarray(Image.open(args.source).convert("RGBA"), dtype=np.uint8).copy()
    h = rgba.shape[0]
    r, g, b = (rgba[:, :, i].astype(np.int16) for i in range(3))
    alpha = rgba[:, :, 3]
    near_alpha_edge = binary_dilation(alpha < 240, iterations=5)
    y = np.arange(h)[:, None]
    selected = ((alpha > 0) & near_alpha_edge & (y < h * .53) & (r < 200) &
                (r > b + 5) & (g > b + 6) & (g > r * .68))
    target = np.rint(.55 * r + .45 * b).clip(0, 255).astype(np.uint8)
    replacement = np.minimum(rgba[:, :, 1], target)
    changed = selected & (replacement < rgba[:, :, 1])
    rgba[:, :, 1][changed] = replacement[changed]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(args.output)
    args.output.with_suffix(".json").write_text(json.dumps({"source": str(args.source),
        "changed_pixels": int(changed.sum()), "note": "Experimental; alpha unchanged, review hair edges."},
        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
