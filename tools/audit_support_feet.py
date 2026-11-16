"""Measure candidate sole positions and predict drift during support frames.

The contact selection is manually reviewed for the current source sheets.
This does not prove which leg is which, cover vertical projection or replace
watching footage. Abort if source content or component layout changes.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
folder = root / "game/assets/lab_candidates"
data = json.loads((folder / "protagonist_locomotion_metadata.json").read_text())
expected = {
    "walk": "protagonist-walk-unified-q-v1.png",
    "run": "protagonist-grounded-run-four-way-v1.png",
}
# Left/right contact pixels chosen from the frontmost shoe, then the same
# assumed support shoe in the subsequent passing frame (visual review needed).
selected = {
    ("walk", "left"): [0, 0, 0, 0],
    ("walk", "right"): [1, 0, 1, 0],
}
rates = {"walk": 8.0, "run": 10.0}
tile_durations = {"walk": .52}
report = []
for (action, direction), indices in selected.items():
    item = data[action]
    if item["filename"] != expected[action]:
        raise SystemExit(f"Contact selections need rechecking: {action} sheet changed")
    img = np.asarray(Image.open(folder / item["filename"]).convert("RGB"), dtype=np.int16)
    positions = []
    for frame, spec in enumerate(item["directions"][direction]):
        x, y, width, height = spec["region"]
        area = img[y:y+height, x:x+width]
        mask = area[:, :, 1] - np.maximum(area[:, :, 0], area[:, :, 2]) < 70
        bottom = int(spec["bottom"])
        occupancy = mask[max(0, bottom - 6):bottom + 1].sum(axis=0) > 1
        xs = np.where(occupancy)[0]
        chunks = [c for c in np.split(xs, np.where(np.diff(xs) > 2)[0] + 1) if len(c) > 2]
        if len(chunks) <= indices[frame]:
            raise SystemExit(f"No selected sole for {action}/{direction}/{frame}")
        positions.append((float(np.mean(chunks[indices[frame]])) - spec["head_x"]) * item["scale"])
    sign = -1 if direction == "left" else 1
    movement = 80.0 / tile_durations[action] / rates[action]
    drifts = [sign * movement + positions[i+1] - positions[i] for i in (0, 2)]
    row = {"action": action, "direction": direction,
           "selected_sole_x_relative_head": [round(x, 2) for x in positions],
           "world_units_per_frame": round(movement, 2),
           "estimated_support_drift": [round(x, 2) for x in drifts],
           "assumption": "same support shoe in frames 0→1 and 2→3; review visually"}
    report.append(row)
    print(f"{action:4} {direction:5} contact={row['selected_sole_x_relative_head']} movement/frame={movement:.2f} predicted drift={row['estimated_support_drift']}")
for direction in ('left', 'right'):
    specs = data['run']['directions'][direction]
    sign = -1 if direction == 'left' else 1
    residuals = []
    for base in (0, 4):
        for i in range(base, base + 3):
            movement = 350.0 * specs[i]['duration'] / 20.0
            residuals.append(round(sign * movement + specs[i+1]['support_x'] - specs[i]['support_x'], 3))
    row = {'action': 'run', 'direction': direction,
           'selected_sole_x_relative_head': [x['support_x'] for x in specs],
           'durations': [x['duration'] for x in specs],
           'estimated_support_drift': residuals,
           'assumption': 'same support shoe in frames 0→1→2→3 and 4→5→6→7; review visually'}
    report.append(row)
    print(f"run {direction:5} predicted support transition drift={residuals} world units")
out = root / "output/isolated-locomotion/support-measurements.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

# Every captured sample is measured independently.  With held sprite frames,
# a sole moves with the body until the picture changes, then jumps to its next
# drawn location.  The range within a support frame exposes that sliding even
# when the start-to-start displacement happens to match.
import csv
for row in report:
    direction = row["direction"]
    path = out.parent / direction / "telemetry.csv"
    if not path.exists():
        continue
    samples = list(csv.DictReader(path.open(encoding="utf-8")))
    runs = []
    current = []
    for sample in samples:
        if sample["action"] != row["action"] + "_" + direction:
            if current:
                runs.append(current)
                current = []
            continue
        frame = int(sample["animation_frame"])
        support_frames = (0, 2) if row['action'] == 'walk' else (0, 1, 2, 4, 5, 6)
        if frame not in support_frames:
            if current:
                runs.append(current)
                current = []
            continue
        if current and int(current[-1]["animation_frame"]) != frame:
            runs.append(current)
            current = []
        current.append(sample)
    if current:
        runs.append(current)
    ranges = [abs(float(run[-1]["x"]) - float(run[0]["x"])) for run in runs if len(run) >= 2]
    print(f"{row['action']:4} {direction:5} measured world sliding while holding one frame: "
          f"{[round(v, 2) for v in ranges]} world units (60 Hz sampling)")
    if row['action'] == 'run':
        starts = []
        last = None
        for sample in samples:
            if sample['action'] != 'run_' + direction:
                last = None
                continue
            frame = int(sample['animation_frame'])
            if last != frame:
                starts.append((sample, last is None))
                last = frame
        observed = []
        for (first, partial_entry), (second, _) in zip(starts, starts[1:]):
            index = int(first['animation_frame'])
            if index not in (0, 1, 2, 4, 5, 6) or int(second['animation_frame']) != index + 1:
                continue
            # Switching walk/run can enter partway through a frame. Its elapsed
            # support interval cannot be measured from this capture.
            if partial_entry:
                continue
            a = float(first['x']) + row['selected_sole_x_relative_head'][index]
            b = float(second['x']) + row['selected_sole_x_relative_head'][index+1]
            observed.append(round(b-a, 2))
        row['observed_transition_drift'] = observed
        print(f"run {direction:5} actual sampled frame-transition sole drift: {observed} world units")
out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
