"""Measure one visually selected shoe point in a partial 9-frame walk test.

This is a narrow diagnostic, not a complete foot-contact or visual audit. The
point is the leftmost opaque pixel on row 390 within a manually reviewed shoe
region in frames 0-4. Those frames appear to show one support interval in the
v2 left-walk experiment. Opaque edge location is only an approximate toe proxy.
"""
import argparse
import csv
import json
from pathlib import Path

from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=Path, required=True)
    ap.add_argument("--capture", type=Path, nargs="+", required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    row_y, x_min, x_max, opacity = 390, 80, 260, 128
    toe_x = {}
    for index in range(5):
        path = args.frames / f"walk_left_{index:03}.png"
        alpha = Image.open(path).convert("RGBA").getchannel("A")
        candidates = [x for x in range(x_min, x_max) if alpha.getpixel((x, row_y)) > opacity]
        if not candidates:
            raise RuntimeError(f"No shoe pixels at the chosen row for {path}")
        toe_x[index] = min(candidates)
    runs = []
    for capture in args.capture:
        source = json.loads((capture / "capture_source.json").read_text(encoding="utf-8"))
        assumptions = source["assumptions"]
        scale, anchor_x = assumptions["scale"], assumptions["anchor"][0]
        with (capture / "left" / "telemetry.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        # Sample a single contiguous occurrence of frames 0→4 while moving.
        active = [r for r in rows if r["display"] == "walk_left"]
        start = next(i for i, r in enumerate(active) if int(r["frame"]) == 0)
        selected = []
        previous = 0
        for r in active[start:]:
            frame = int(r["frame"])
            if frame > 4 or frame < previous:
                break
            previous = frame
            world_x = float(r["player_x"]) + (toe_x[frame] - anchor_x) * scale
            selected.append({"sample": int(r["sample"]), "frame": frame,
                             "player_x": float(r["player_x"]), "toe_proxy_world_x": world_x})
        if set(r["frame"] for r in selected) != set(range(5)):
            raise RuntimeError(f"Incomplete first 0–4 support interval: {capture}")
        values = [r["toe_proxy_world_x"] for r in selected]
        first, last = selected[0], selected[-1]
        runs.append({"capture": str(capture), "speed": assumptions["speed_scene_units_per_second"],
                     "cycle_seconds": assumptions["cycle_seconds"],
                     "sample_count": len(selected), "toe_proxy_world_range": max(values)-min(values),
                     "toe_proxy_start_to_end": values[-1]-values[0],
                     "first": first, "last": last, "observations": selected})
    report = {"scope": "exploratory left-walk frames 0–4 only; toe proxy is not verified physical contact",
              "source_row": row_y, "minimum_alpha": opacity, "toe_x_by_frame": toe_x,
              "runs": runs, "limitations": ["same-foot correspondence inferred visually",
                  "no full cycle, other direction, run, final art, or human-play verification",
                  "discrete frames necessarily move with the body while held"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"toe_x": toe_x, "runs": [{k: r[k] for k in
          ("capture", "speed", "cycle_seconds", "toe_proxy_world_range", "toe_proxy_start_to_end")}
          for r in runs]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
