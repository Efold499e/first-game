"""Verify a projected walking sequence contains plausible alternating steps."""
import json
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[1]
folder = root / 'assets/references/motion/kinemiq_poses'
files = sorted(folder.glob('*.pose'))
assert len(files) == 8, f'expected 8 poses, got {len(files)}'
data = [json.loads(path.read_text(encoding='utf-8')) for path in files]
points = np.array([x['keypoints'] for x in data], dtype=float)
assert points.shape == (8, 18, 3)
assert np.isfinite(points).all() and (points[:,:,2] > 0).all()
assert ((points[:,:,:2] >= 0) & (points[:,:,:2] < 512)).all()
ankle_delta = points[:,10,0] - points[:,13,0]
assert ankle_delta.min() < -40 and ankle_delta.max() > 40, 'feet do not swap fore/aft order'
frame_delta = np.linalg.norm(np.diff(points[:,:,:2],axis=0),axis=2).mean(axis=1)
assert (frame_delta > 1).all(), 'duplicate consecutive poses'
print('8 poses, 18 valid joints each; ankle separation: %.1f to %.1f px' % (ankle_delta.min(), ankle_delta.max()))
print('Consecutive mean joint displacement:', np.round(frame_delta,1).tolist())
