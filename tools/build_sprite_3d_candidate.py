"""Assemble unapproved four-direction test frames on a common 3D canvas.

This is an isolated QA bundle, not a final asset or a game default. Every input
is retained separately. Each frame is resized uniformly to the original 512px
render canvas; optional --fit-source applies one further equal scale per action
and direction, based on median source-pose height, never per-frame resizing.
Its horizontal translation tracks its corresponding 3D hair
centroid. A *single* vertical translation per action/direction matches the
median 3D silhouette bottom; it does not pin each foot to the floor. Inspect
the report, every frame, motion, foot contacts and seams before approval.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/protagonist-3d"
SIDE = ("down", "right", "up", "left")
CANVAS = 576
MODEL_CANVAS = 512
PAD = 32


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hair_center(image):
    a = np.asarray(image.convert("RGBA"), dtype=np.int16)
    h, w = a.shape[:2]
    r, g, b, alpha = (a[:, :, i] for i in range(4))
    y = np.arange(h)[:, None]
    # Hair is often muted reddish brown (green and blue can be almost equal).
    # The former g > b + 5 rule selected sparse highlights rather than hair.
    mask = ((alpha > 200) & (r > g + 8) & (g >= b - 3) & (r < 180) &
            (g < 150) & (y < h * .45))
    yy, xx = np.nonzero(mask)
    if len(xx) < max(50, h * w * .003):
        raise ValueError("Insufficient hair pixels for candidate registration")
    return float(xx.mean() / w), float(yy.mean() / h)


def inputs(action, direction, i, run_left_bob_art=None):
    if action == "idle":
        return (OUT / f"idle-four-way-test-v3-frames/idle_{direction}_000.png",
                OUT / f"v12_idle_directions/idle/{direction}/000.png")
    if action == "walk":
        if direction == "down":
            art = ([OUT / "walk4-down-test-v3-frames/walk_down_000.png",
                    OUT / "walk-down-frame001-v4-composite.png"][i] if i < 2 else
                   OUT / f"walk9-down-test-v2-frames/walk_down_{i:03}.png")
            return art, OUT / f"v13_walk9_frontback/walk/down/{i:03}.png"
        dirs = {"up": "walk9-up-test-v1-frames", "left": "walk9-board-test-v2-frames",
                "right": "walk9-right-test-v1-frames"}
        raw = {"up": "v13_walk9_frontback", "left": "v10_walk9_test_raw", "right": "v12_walk9_right"}
        return OUT / dirs[direction] / f"walk_{direction}_{i:03}.png", OUT / raw[direction] / f"walk/{direction}/{i:03}.png"
    if action == "run" and direction == "left" and run_left_bob_art:
        return (run_left_bob_art / f"run_left_{i:03}.png",
                OUT / f"v14-bob035-run9/run/left/{i:03}.png")
    dirs = {"down": "run9-down-test-v1-frames", "up": "run9-up-test-v1-frames",
            "left": "run9-left-test-v2-frames", "right": "run9-right-test-v1-frames"}
    raw = "v12_run9_left" if direction == "left" else "v12_remaining9"
    return OUT / dirs[direction] / f"run_{direction}_{i:03}.png", OUT / raw / f"run/{direction}/{i:03}.png"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("output", type=Path, help="New directory, relative to project root or absolute")
    fitting = ap.add_mutually_exclusive_group()
    fitting.add_argument("--fit-source", action="store_true", help="uniformly fit each action/direction group to its 3D source height")
    fitting.add_argument("--fit-hair-ground", action="store_true", help="uniformly fit each group using the source hair-to-ground distance")
    ap.add_argument("--remove-resize-green", action="store_true",
                    help="remove green-dominant pixels introduced by resizing on this non-green character")
    ap.add_argument("--despill-hair-edge", action="store_true",
                    help="reduce remaining olive spill on semi-transparent brown hair edges")
    ap.add_argument("--run-left-bob-art", type=Path,
                    help="experimental left-run-only v14 frames; other directions retain old run art")
    args = ap.parse_args()
    if args.run_left_bob_art and not args.run_left_bob_art.is_absolute():
        args.run_left_bob_art = ROOT / args.run_left_bob_art
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if output.exists():
        raise ValueError("Output exists; use a new versioned directory")
    result = {"status": "EXPERIMENTAL_NOT_APPROVED", "canvas": [CANVAS, CANVAS],
              "anchor": [PAD + 256, PAD + 469], "display_height": None,
              "animations": {x: {} for x in ("idle", "walk", "run")}}
    provenance, idle_heights = [], []
    for action in ("idle", "walk", "run"):
        for direction in SIDE:
            n = 1 if action == "idle" else 9
            items = []
            for i in range(n):
                art_path, source_path = inputs(action, direction, i, args.run_left_bob_art)
                if not art_path.is_file() or not source_path.is_file():
                    raise FileNotFoundError(f"Missing source {art_path} or {source_path}")
                art = Image.open(art_path).convert("RGBA")
                raw = Image.open(source_path).convert("RGBA")
                if not art.getchannel("A").getbbox() or not raw.getchannel("A").getbbox():
                    raise ValueError(f"Empty image: {art_path}")
                (ax, ay), (rx, ry) = hair_center(art), hair_center(raw)
                ab, rb = art.getchannel("A").getbbox(), raw.getchannel("A").getbbox()
                items.append((i, art_path, source_path, art, ax, rx, ab, rb, ay, ry))
            # One vertical translation for the whole group preserves frame-to-
            # frame bob and does not falsely claim to repair the actual pose.
            art_bottom = np.median([it[6][3] / it[3].height for it in items])
            raw_bottom = np.median([it[7][3] / MODEL_CANVAS for it in items])
            art_height = np.median([(it[6][3] - it[6][1]) / it[3].height for it in items])
            raw_height = np.median([(it[7][3] - it[7][1]) / MODEL_CANVAS for it in items])
            if args.fit_hair_ground:
                art_span = np.median([it[6][3] / it[3].height - it[8] for it in items])
                raw_span = np.median([it[7][3] / MODEL_CANVAS - it[9] for it in items])
                if min(art_span, raw_span) <= 0:
                    raise ValueError("Invalid hair-to-ground registration")
                group_scale = float(raw_span / art_span)
            else:
                group_scale = float(raw_height / art_height) if args.fit_source else 1.0
            dy = int(round((raw_bottom - art_bottom * group_scale) * MODEL_CANVAS))
            entries = []
            for i, art_path, raw_path, art, ax, rx, ab, rb, ay, ry in items:
                dx = int(round((rx - ax * group_scale) * MODEL_CANVAS))
                target_size = int(round(MODEL_CANVAS * group_scale))
                resized = art.resize((target_size, target_size), Image.Resampling.LANCZOS)
                corrected_count = 0
                if args.remove_resize_green:
                    pixels = np.asarray(resized, dtype=np.uint8).copy()
                    r = pixels[:, :, 0].astype(np.int16)
                    g = pixels[:, :, 1].astype(np.int16)
                    b = pixels[:, :, 2].astype(np.int16)
                    polluted = (pixels[:, :, 3] > 0) & (g > np.maximum(r, b) + 2)
                    corrected_count = int(polluted.sum())
                    pixels[:, :, 1][polluted] = np.maximum(r, b)[polluted].astype(np.uint8)
                    resized = Image.fromarray(pixels, "RGBA")
                hair_despill_count = 0
                if args.despill_hair_edge:
                    pixels = np.asarray(resized, dtype=np.uint8).copy()
                    r = pixels[:, :, 0].astype(np.int16)
                    g = pixels[:, :, 1].astype(np.int16)
                    b = pixels[:, :, 2].astype(np.int16)
                    alpha = pixels[:, :, 3]
                    y_coords = np.arange(target_size)[:, None]
                    # Character hair is dark brown, never green. Restrict this
                    # correction to semitransparent dark brown/olive head-edge
                    # pixels; opaque hair, pale skin and clothing are untouched.
                    polluted = ((alpha > 0) & (alpha < 245) & (y_coords < target_size * .53) &
                                (r < 200) & (r > b + 5) & (g > b + 3) & (g >= r - 3))
                    hair_despill_count = int(polluted.sum())
                    target_green = np.maximum(0, np.rint(.55 * r + .45 * b)).astype(np.uint8)
                    pixels[:, :, 1][polluted] = np.minimum(pixels[:, :, 1][polluted], target_green[polluted])
                    resized = Image.fromarray(pixels, "RGBA")
                bbox = resized.getchannel("A").getbbox()
                x, y = PAD + dx, PAD + dy
                target_bounds = (bbox[0]+x, bbox[1]+y, bbox[2]+x, bbox[3]+y)
                if min(target_bounds[:2]) < 1 or max(target_bounds[2:]) >= CANVAS:
                    raise ValueError(f"Potential clipping {action}/{direction}/{i}: {target_bounds}")
                frame = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
                frame.alpha_composite(resized, (x, y))
                name = f"{action}_{direction}_{i:03}.png"
                output.mkdir(parents=True, exist_ok=True)
                frame.save(output / name)
                duration = 1.0 if action == "idle" else (.6 / 9 if action == "walk" else .4 / 9)
                entries.append({"file": name, "seconds": duration})
                if action == "idle":
                    idle_heights.append(target_bounds[3] - target_bounds[1])
                provenance.append({"action": action, "direction": direction, "index": i,
                    "art": str(art_path.relative_to(ROOT)), "art_sha256": sha(art_path),
                    "3d_pose": str(raw_path.relative_to(ROOT)), "3d_pose_sha256": sha(raw_path),
                    "source_art_canvas": list(art.size), "uniform_output_scale": target_size / art.width,
                    "group_fit_to_3d_height": group_scale,
                    "resize_green_pixels_corrected": corrected_count,
                    "hair_edge_pixels_despilled": hair_despill_count,
                    "translation_from_model_canvas": [dx, dy], "output_bbox": target_bounds,
                    "registration": "corresponding 3D hair x, group median 3D bottom y"})
            result["animations"][action][direction] = entries
    visible_height = float(np.median(idle_heights))
    result["display_height"] = CANVAS * 133.0 / visible_height
    result["note"] = ("QA candidate only; source, proportions, pose, contact and switching require visual review"
                      + ("; only left run uses experimental v14 bob" if args.run_left_bob_art else ""))
    (output / "manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "provenance.json").write_text(json.dumps({"frames": provenance,
        "idle_median_visible_height_px": visible_height,
        "cycle_seconds": {"walk": .6, "run": .4},
        "timing_note": "left-walk exploratory settings; not yet calibrated for other directions or running"},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(provenance)} candidate frames to {output}; visual review required")


if __name__ == "__main__":
    main()
