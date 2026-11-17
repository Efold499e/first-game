"""Register one ImageGen edit to its own pre-edit canvas without changing pose.

Uses a single uniform scale from brown-hair width, then aligns the hair center
and the pre-edit silhouette bottom. The reference must be the *same pose*, not
an arbitrary frame or a common floor. Silhouette bottom may be a raised foot;
this is image registration, not a contact or visual-quality guarantee.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def markers(image):
    pixels = np.asarray(image.convert("RGBA"), dtype=np.int16)
    h, w = pixels.shape[:2]
    r, g, b, a = (pixels[:, :, i] for i in range(4))
    y = np.arange(h)[:, None]
    mask = ((a > 200) & (r > g + 8) & (g >= b - 3) & (r < 180) &
            (g < 150) & (y < h * .45))
    yy, xx = np.nonzero(mask)
    if len(xx) < max(50, h * w * .003):
        raise ValueError("Insufficient dark brown hair for registration")
    box = image.getchannel("A").getbbox()
    if box is None:
        raise ValueError("Empty image")
    return {"hair_center_x": float(xx.mean()), "hair_width": int(xx.max() - xx.min() + 1),
            "silhouette_bottom": int(box[3])}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("edit", type=Path)
    ap.add_argument("same_pose_reference", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    if args.output.exists() or args.output.with_suffix(".json").exists():
        raise ValueError("Choose a new output path")
    edit = Image.open(args.edit).convert("RGBA")
    reference = Image.open(args.same_pose_reference).convert("RGBA")
    e, ref = markers(edit), markers(reference)
    scale = ref["hair_width"] / e["hair_width"]
    size = (round(edit.width * scale), round(edit.height * scale))
    if min(size) < 1:
        raise ValueError("Invalid scale")
    resized = edit.resize(size, Image.Resampling.LANCZOS)
    adjusted = markers(resized)
    x = round(ref["hair_center_x"] - adjusted["hair_center_x"])
    y = ref["silhouette_bottom"] - adjusted["silhouette_bottom"]
    bounds = resized.getchannel("A").getbbox()
    if bounds is None or bounds[0] + x < 0 or bounds[1] + y < 0 or bounds[2] + x > reference.width or bounds[3] + y > reference.height:
        raise ValueError("Registration clips the character")
    result = Image.new("RGBA", reference.size, (0, 0, 0, 0))
    result.alpha_composite(resized, (x, y))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.save(args.output)
    args.output.with_suffix(".json").write_text(json.dumps({"edit": str(args.edit),
        "same_pose_reference": str(args.same_pose_reference), "edit_markers": e,
        "reference_markers": ref, "uniform_scale": scale, "translation": [x, y],
        "note": "Single-frame canvas registration only; not a foot-contact or visual pass."},
        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
