"""Compare recorded state transitions to their corresponding 3D pose heads.

Hair-color centroids are approximate diagnostics, not visual acceptance or
support-foot measurements. Scene movement is common to both deltas and cancels.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def hair_stats(path):
    a = np.asarray(Image.open(path).convert("RGBA"), dtype=np.int16)
    h, w = a.shape[:2]
    r, g, b, z = (a[:, :, i] for i in range(4))
    yy = np.arange(h)[:, None]
    mask = (z > 200) & (r > g+8) & (g >= b-3) & (r < 180) & (g < 150) & (yy < h*.48)
    y, x = np.nonzero(mask)
    if len(x) < max(50, h * w * .003):
        raise ValueError(f"Insufficient hair pixels: {path}")
    return np.array([float(x.mean()), float(y.mean())]), int(x.max()-x.min()+1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--capture", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    manifest = json.loads((args.candidate / "manifest.json").read_text(encoding="utf-8"))
    prov = json.loads((args.candidate / "provenance.json").read_text(encoding="utf-8"))["frames"]
    scale = manifest["display_height"] / manifest["canvas"][1]
    cache = {}
    for p in prov:
        key = (p["action"], p["direction"], p["index"])
        art, aw = hair_stats(args.candidate / f"{key[0]}_{key[1]}_{key[2]:03}.png")
        raw, rw = hair_stats(ROOT / p["3d_pose"])
        cache[key] = {"art": art, "source": raw + 32, "art_width": aw, "source_width": rw}
    events = []
    for direction in ("down", "right", "up", "left"):
        with (args.capture / direction / "telemetry.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        for before, after in zip(rows, rows[1:]):
            if before["animation"] == after["animation"]:
                continue
            def key(row):
                a, d = row["animation"].rsplit("_", 1)
                return a, d, int(row["frame"])
            k0, k1 = key(before), key(after)
            p0, p1 = cache[k0], cache[k1]
            delta_2d = (p1["art"] - p0["art"]) * scale
            delta_3d = (p1["source"] - p0["source"]) * scale
            residual = delta_2d - delta_3d
            events.append({"sequence": direction, "sample": int(after["sample"]),
                "from": list(k0), "to": list(k1),
                "observed_head_delta_scene": delta_2d.round(3).tolist(),
                "source_pose_head_delta_scene": delta_3d.round(3).tolist(),
                "residual_scene": residual.round(3).tolist(),
                "residual_length_scene": round(float(np.linalg.norm(residual)), 3),
                "hair_width_before_after_px": [p0["art_width"], p1["art_width"]]})
    report = {"status": "diagnostic_only", "scale": scale, "events": events,
              "note": "Approximate hair mask; does not assess contact, style or motion. Source pose itself may be imperfect."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for e in sorted(events, key=lambda e: e["residual_length_scene"], reverse=True):
        print(e["sequence"], e["sample"], e["from"], "->", e["to"], "residual scene", e["residual_scene"])


if __name__ == "__main__":
    main()
