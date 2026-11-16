"""Analyze actual Godot captures; numerical flags require visual review."""
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1] / "output/character-audit"
inventory = json.loads((root / "inventory.json").read_text(encoding="utf-8"))
results = []
for entry in inventory:
    image = np.asarray(Image.open(root / entry["image"]).convert("RGB"))
    bg = image[0, 0].astype(int)
    mask = (np.max(np.abs(image.astype(int) - bg), axis=2) > 18).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    if n < 2:
        raise SystemExit(f"Missing character: {entry['image']}")
    # Separate silhouette fragments occur when dark hair blends with the gray
    # clear color. Keep all significant components, including disconnected feet.
    ids = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 5]
    combined = np.isin(labels, ids)
    yy, xx = np.where(combined)
    x, y = int(xx.min()), int(yy.min())
    w, h = int(xx.max()-x+1), int(yy.max()-y+1)
    local = combined[y:y+h, x:x+w]
    rgb = image[y:y+h, x:x+w].astype(int)
    # Upper 32% is a silhouette proxy, not an anatomical head measurement.
    head = local[:max(1, round(h * .32))]
    hx = np.where(head)[1]
    head_width = int(hx.max() - hx.min() + 1)
    r, g, b = (rgb[:, :, i] for i in range(3))
    cloth = local & (r > 175) & (abs(r-g) < 32) & (abs(g-b) < 34)
    hair = local & (r > 35) & (r < 145) & (r > g + 4) & (g >= b - 8)
    color = lambda m: np.median(rgb[m], axis=0).round(1).tolist() if m.sum() >= 20 else None
    results.append({**entry, "bbox": [int(x), int(y), int(w), int(h)], "head_width_proxy": head_width,
                    "head_to_height_proxy": round(head_width / h, 3),
                    "cloth_rgb": color(cloth), "cloth_pixels": int(cloth.sum()),
                    "hair_rgb": color(hair), "hair_pixels": int(hair.sum())})
(root / "measurements.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
flags = []
for item in results:
    action, direction = item["animation"].split("_")
    reference = next(r for r in results if r["animation"] == "idle_" + direction and r["frame"] == 0)
    head_delta = abs(item["head_width_proxy"] - reference["head_width_proxy"]) / reference["head_width_proxy"]
    if head_delta > .15:
        flags.append(f"{item['image']}: head silhouette proxy differs from idle by {head_delta:.0%}")
    for key in ("cloth_rgb", "hair_rgb"):
        if item[key] is None or reference[key] is None:
            flags.append(f"{item['image']}: insufficient {key} pixels")
        elif max(abs(np.asarray(item[key]) - np.asarray(reference[key]))) > 12:
            flags.append(f"{item['image']}: {key} differs from same-direction idle by >12 RGB levels")
(root / "flags.txt").write_text("\n".join(flags) if flags else "No numerical flags. Visual review still required.", encoding="utf-8")
print(f"NUMERICAL_FLAGS={len(flags)} (screening only, not visual acceptance)")
with (root / "measurements.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=results[0].keys()); writer.writeheader(); writer.writerows(results)
for direction in ("down", "left", "right", "up"):
    rows = [r for r in results if r["animation"].endswith("_" + direction)]
    canvas = Image.new("RGB", (8 * 192, 4 * 205), "white")
    draw = ImageDraw.Draw(canvas)
    for row, action in enumerate(("idle", "walk", "run", "investigate")):
        group = [r for r in rows if r["animation"] == action + "_" + direction]
        for col, item in enumerate(group):
            img = Image.open(root / item["image"]).convert("RGB")
            x, y, w, h = item["bbox"]
            # Same crop dimensions and scale preserve size differences.
            tile = img.crop((480-95, 270-140, 480+95, 270+45))
            canvas.paste(tile, (col*192, row*205+20))
            draw.text((col*192+2, row*205+2), f"{action} {item['frame']} h={h} head={item['head_width_proxy']}", fill="black")
    canvas.save(root / f"contact-{direction}.png")
for entry in results:
    print(f"{entry['animation']:19} {entry['frame']} height={entry['bbox'][3]:3} head={entry['head_width_proxy']:3} cloth={entry['cloth_rgb']} hair={entry['hair_rgb']}")
