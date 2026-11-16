"""Plot the observed horizontal foot proxy during an isolated run capture."""
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1] / 'output/isolated-locomotion'
rows = json.loads((root / 'support-measurements.json').read_text())
fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
for ax, direction in zip(axes, ('left', 'right')):
    contact = next(r for r in rows if r['action'] == 'run' and r['direction'] == direction)
    samples = list(csv.DictReader((root / direction / 'telemetry.csv').open(encoding='utf-8')))
    points = []
    for sample in samples:
        frame = int(sample['animation_frame'])
        if sample['action'] != 'run_' + direction or frame not in (0, 1, 2, 4, 5, 6):
            if points:
                ax.plot([p[0] for p in points], [p[1] for p in points], marker='.', linewidth=1)
                points = []
            continue
        # Each half cycle is a different support foot; do not join them.
        if points and frame in (0, 4) and frame != points[-1][2]:
            ax.plot([p[0] for p in points], [p[1] for p in points], marker='.', linewidth=1)
            points = []
        foot = float(sample['x']) + contact['selected_sole_x_relative_head'][frame]
        points.append((int(sample['sample']) / 60.0, foot, frame))
    if points:
        ax.plot([p[0] for p in points], [p[1] for p in points], marker='.', linewidth=1)
    ax.set_title(f'{direction}: support-foot world X (a horizontal line means no slip)')
    ax.set_ylabel('World X')
    ax.grid(True, alpha=.3)
axes[-1].set_xlabel('Capture time (seconds, fixed 60 FPS)')
fig.tight_layout()
fig.savefig(root / 'support-drift.png', dpi=150)
