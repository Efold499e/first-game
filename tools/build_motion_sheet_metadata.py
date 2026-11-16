"""Measure sprite-sheet cells and head anchors; preserve original PNGs."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'game/assets/lab_candidates/protagonist_locomotion_metadata.json'
SHEETS = {
    'walk': 'protagonist-walk-casual-four-way-v1.png',
    'run': 'protagonist-run-four-way-v1.png',
}
directions = ('down', 'left', 'right', 'up')
result = {}
for action, filename in SHEETS.items():
    img = np.asarray(Image.open(ROOT / 'game/assets/lab_candidates' / filename).convert('RGB'), dtype=np.int16)
    height, width = img.shape[:2]
    rows = {}
    for row, direction in enumerate(directions):
        frames = []
        for col in range(4):
            x0, x1 = col*width//4, (col+1)*width//4
            y0, y1 = row*height//4, (row+1)*height//4
            area = img[y0:y1, x0:x1]
            mask = area[:,:,1] - np.maximum(area[:,:,0], area[:,:,2]) < 70
            ys, xs = np.where(mask)
            if not len(xs):
                raise ValueError(f'empty {action}/{direction}/{col}')
            top, bottom = int(ys.min()), int(ys.max())
            head_x = xs[ys < top + (bottom-top)*0.35]
            center = (int(head_x.min()) + int(head_x.max())) / 2
            frames.append({'region': [x0, y0, x1-x0, y1-y0], 'head_x': center, 'top': top, 'bottom': bottom})
        rows[direction] = frames
    result[action] = {'filename': filename, 'size': [width, height], 'scale': 0.56 if action == 'walk' else 0.61, 'directions': rows}
OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print('measured 32 frames:', OUTPUT)
