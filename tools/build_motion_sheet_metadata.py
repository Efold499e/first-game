"""Measure sprite-sheet cells and head anchors; preserve original PNGs."""
import json
import hashlib
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'game/assets/lab_candidates/protagonist_locomotion_metadata.json'
SHEETS = {
    'walk': 'protagonist-walk-unified-q-v1.png',
    'run': 'protagonist-grounded-run-four-way-v1.png',
}
directions = ('down', 'left', 'right', 'up')
result = {}
for action, filename in SHEETS.items():
    img = np.asarray(Image.open(ROOT / 'game/assets/lab_candidates' / filename).convert('RGB'), dtype=np.int16)
    height, width = img.shape[:2]
    foreground = img[:, :, 1] - np.maximum(img[:, :, 0], img[:, :, 2]) < 70
    # Generated rows are not reliably on a perfectly uniform grid. A uniform
    # crop can cut off the next row's hats and mistake them for the prior feet.
    blank_rows = np.flatnonzero(foreground.sum(axis=1) == 0)
    boundaries = [0]
    for row in range(1, 4):
        expected = row * height // 4
        choices = blank_rows[np.abs(blank_rows - expected) < height // 16]
        if not len(choices):
            raise ValueError(f'{filename}: no clear row separator near {expected}')
        boundaries.append(int(min(choices, key=lambda value: abs(value - expected))))
    boundaries.append(height)
    rows = {}
    for row, direction in enumerate(directions):
        frames = []
        for col in range(4):
            x0, x1 = col*width//4, (col+1)*width//4
            y0, y1 = boundaries[row], boundaries[row+1]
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
    result[action] = {'filename': filename, 'size': [width, height], 'scale': 0.48, 'directions': rows}
# Eight-frame grounded running is stored in separate directional source sheets.
# Retain the four-frame sheet as a fallback and preserve its original metadata.
run = result['run']
run['filenames'] = {}
run['scales'] = {}
for direction in directions:
    version = 'v2' if direction == 'right' else 'v1'
    filename = f'protagonist-grounded-run-{direction}-eight-{version}.png'
    source = ROOT / 'game/assets/lab_candidates' / filename
    reviewed_hash = {
        'left': 'bc51bac364d11682ae98b4d0b14e4535b8195adee9a279547c9ab33208705ea5',
        'right': 'e251591bc13d061015b6e3304dd9f94a28ceb0f3d973b769086c69ca0ba6288a',
    }
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if direction in reviewed_hash and digest != reviewed_hash[direction]:
        raise ValueError(f'{filename}: source changed; support selections require review')
    img = np.asarray(Image.open(source).convert('RGB'), dtype=np.int16)
    height, width = img.shape[:2]
    mask = img[:, :, 1] - np.maximum(img[:, :, 0], img[:, :, 2]) < 70
    def splits(count, length, counts):
        blank = np.flatnonzero(counts == 0)
        edges = [0]
        for index in range(1, count):
            expected = index * length // count
            choices = blank[np.abs(blank - expected) < length // (count * 3)]
            if not len(choices):
                raise ValueError(f'{filename}: no blank divider near {expected}')
            edges.append(int(min(choices, key=lambda x: abs(x - expected))))
        return edges + [length]
    xx = splits(4, width, mask.sum(axis=0))
    yy = splits(2, height, mask.sum(axis=1))
    specs = []
    for row in range(2):
        for col in range(4):
            x0, x1, y0, y1 = xx[col], xx[col+1], yy[row], yy[row+1]
            ys, xs = np.where(mask[y0:y1, x0:x1])
            top, bottom = int(ys.min()), int(ys.max())
            hx = xs[ys < top + (bottom - top) * .35]
            specs.append({'region': [x0, y0, x1-x0, y1-y0],
                          'head_x': (int(hx.min()) + int(hx.max())) / 2,
                          'top': top, 'bottom': bottom})
    typical_height = float(np.median([s['bottom'] - s['top'] + 1 for s in specs]))
    run['filenames'][direction] = filename
    run['scales'][direction] = round(158.0 / typical_height, 5)
    if direction in ('left', 'right'):
        # Reviewed contact selection for these exact sheets. The contact moves
        # from the front to the rear in each four-frame half-cycle.
        picks = [0, 0, 0, 1, 0, 0, 0, 0] if direction == 'left' else [1, 0, 0, 0, 1, 0, 0, 0]
        contacts = []
        for spec, pick in zip(specs, picks):
            x0, y0, w, h = spec['region']
            area = mask[y0:y0+h, x0:x0+w]
            bottom = spec['bottom']
            occupancy = area[max(0, bottom-8):bottom+1].sum(axis=0) > 1
            xs = np.where(occupancy)[0]
            chunks = [c for c in np.split(xs, np.where(np.diff(xs) > 2)[0]+1) if len(c) > 3]
            if len(chunks) <= pick:
                raise ValueError(f'{filename}: support shoe not found')
            contact = (float(np.mean(chunks[pick])) - spec['head_x']) * run['scales'][direction]
            spec['support_x'] = round(contact, 4)
            contacts.append(contact)
        for base in (0, 4):
            for offset in range(3):
                i = base + offset
                distance = abs(contacts[i+1] - contacts[i])
                if distance < 2 or distance > 40:
                    raise ValueError(f'{filename}: implausible contact transition {i}: {distance}')
                # SpriteFrames duration is measured in units of 1 / 20 s.
                specs[i]['duration'] = round(distance / 350.0 * 20.0, 5)
            specs[base+3]['duration'] = 1.0
    run['directions'][direction] = specs
OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print('measured 16 walk and 32 grounded run frames:', OUTPUT)
