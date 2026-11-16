"""Check rendered action-frame alignment against a matching background capture."""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

folder = Path(sys.argv[1])
base = np.asarray(Image.open(folder / "background.png").convert("RGB"), dtype=np.int16)
results = []
for name in ["idle_down-0", "idle_down-1"] + [f"investigate_down-{i}" for i in range(5)] + [f"walk_down-{i}" for i in range(4)] + [f"walk_up-{i}" for i in range(4)]:
    image = np.asarray(Image.open(folder / f"{name}.png").convert("RGB"), dtype=np.int16)
    mask = (np.max(np.abs(image - base), axis=2) > 15).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    components = [row for row in stats[1:] if row[4] > 200]
    if not components:
        raise SystemExit(f"FAIL {name}: no character detected")
    x, y, width, height, area = max(components, key=lambda row: row[4])
    center = x + width / 2
    bottom = y + height
    results.append((name, center, bottom))
    print(f"{name}: center={center:.1f}, bottom={bottom}")
centers = [row[1] for row in results]
bottoms = [row[2] for row in results]
if max(centers) - min(centers) > 3 or max(bottoms) - min(bottoms) > 2:
    raise SystemExit("FAIL: inconsistent anchor across frames")
print(f"PASS: center range {max(centers)-min(centers):.1f}px; bottom range {max(bottoms)-min(bottoms)}px")

for direction in ("left", "right", "up"):
    feet = []
    for name in [f"idle_{direction}-0"] + [f"investigate_{direction}-{i}" for i in range(5)]:
        image = np.asarray(Image.open(folder / f"{name}.png").convert("RGB"), dtype=np.int16)
        mask = (np.max(np.abs(image - base), axis=2) > 15).astype(np.uint8)
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        component = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        x, y, width, height, area = stats[component]
        window = max(6, round(height * 0.08))
        _, foot_x = np.where(labels[y + height - window:y + height] == component)
        center = (foot_x.min() + foot_x.max()) / 2
        bottom = y + height
        feet.append((center, bottom))
        print(f"{name}: foot center={center:.1f}, bottom={bottom}")
    dx = max(row[0] for row in feet) - min(row[0] for row in feet)
    dy = max(row[1] for row in feet) - min(row[1] for row in feet)
    if dx > 2 or dy > 2:
        raise SystemExit(f"FAIL {direction}: foot anchor varies {dx:.1f}px horizontally, {dy}px vertically")
    print(f"PASS {direction}: foot center range {dx:.1f}px; bottom range {dy}px")

for direction in ("left", "right"):
    head_positions = []
    for name in [f"idle_{direction}-0"] + [f"walk_{direction}-{i}" for i in range(4)]:
        image = np.asarray(Image.open(folder / f"{name}.png").convert("RGB"), dtype=np.int16)
        mask = (np.max(np.abs(image - base), axis=2) > 15).astype(np.uint8)
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        component = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        x, y, width, height, area = stats[component]
        _, head_x = np.where(labels[y:y + int(height * 0.35)] == component)
        center = (head_x.min() + head_x.max()) / 2
        head_positions.append((center, y, y + height))
        print(f"{name}: head={center:.1f}, top={y}, bottom={y+height}")
    for axis in range(3):
        values = [row[axis] for row in head_positions]
        if max(values) - min(values) > 2:
            raise SystemExit(f"FAIL {direction} walk: anchor axis {axis} varies by {max(values)-min(values):.1f}px")
    print(f"PASS {direction} walk: head center, top, and foot baseline stay within 2px")
