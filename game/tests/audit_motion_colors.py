"""Measure clothing-like pixels in every rendered character pose, not perceptual approval."""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

folder = Path(sys.argv[1])
background = np.asarray(Image.open(folder / "background.png").convert("RGB"), dtype=np.int16)
colors = []
for direction in ("down", "up", "left", "right"):
    names = [f"idle_{direction}-0"]
    if direction == "down":
        names.append("idle_down-1")
    names += [f"walk_{direction}-{i}" for i in range(4)]
    names += [f"investigate_{direction}-{i}" for i in range(5)]
    for name in names:
        image = np.asarray(Image.open(folder / f"{name}.png").convert("RGB"), dtype=np.int16)
        mask = (np.max(np.abs(image - background), axis=2) > 20).astype(np.uint8)
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        if len(stats) < 2:
            raise SystemExit(f"FAIL {name}: no character")
        component = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        x, y, width, height, _ = stats[component]
        pixels = image[y:y + height, x:x + width]
        active = labels[y:y + height, x:x + width] == component
        red, green, blue = (pixels[:, :, i] for i in range(3))
        cloth = active & (red > 175) & (np.abs(red - green) < 32) & (np.abs(green - blue) < 34)
        if np.count_nonzero(cloth) < 100:
            raise SystemExit(f"FAIL {name}: not enough clothing-like pixels")
        median = np.median(pixels[cloth], axis=0)
        colors.append(median)
        print(f"{name}: clothing median RGB {median.astype(int).tolist()}")
spread = np.ptp(np.array(colors), axis=0)
print(f"Clothing median range across all frames: {spread.tolist()}")
if np.max(spread) > 12:
    raise SystemExit("FAIL: clothing median differs by more than 12 RGB levels")
print("PASS: clothing-like median colors within tolerance; hair/skin and style still need visual review")
