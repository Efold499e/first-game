"""Adapt KinemIQ 2D projections to a tentative chibi canvas for model testing."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
src = root / 'assets/references/motion/kinemiq_poses'
out = root / 'assets/references/motion/chibi_pose_guides'
out.mkdir(parents=True, exist_ok=True)
limbs = [(0,1),(1,2),(2,3),(3,4),(1,5),(5,6),(6,7),(1,8),(8,9),(9,10),(1,11),(11,12),(12,13),(0,14),(0,15),(14,16),(15,17)]
colors = [(255,0,0),(255,85,0),(255,170,0),(255,255,0),(170,255,0),(85,255,0),(0,255,0),(0,255,85),(0,255,170),(0,255,255),(0,170,255),(0,85,255),(0,0,255),(85,0,255),(170,0,255),(255,0,255),(255,0,170)]
for path in sorted(src.glob('*.pose')):
    data = json.loads(path.read_text(encoding='utf-8'))
    pts = np.asarray(data['keypoints'], dtype=float)
    pts[:,0] = 192 + (pts[:,0]-256)*0.8
    pts[:,1] = np.interp(pts[:,1], [70, 100, 125, 255, 465, 490], [85, 125, 225, 325, 470, 490])
    image = Image.new('RGB',(384,512),'black')
    draw = ImageDraw.Draw(image)
    for i,(a,b) in enumerate(limbs):
        if pts[a,2] > 0 and pts[b,2] > 0:
            draw.line([tuple(pts[a,:2]),tuple(pts[b,:2])],fill=colors[i],width=5)
    for i,(x,y,c) in enumerate(pts):
        if c > 0: draw.ellipse((x-4,y-4,x+4,y+4),fill=colors[i % len(colors)])
    image.save(out / (path.stem+'.png'))
    data['width'], data['height'], data['keypoints'] = 384, 512, pts.tolist()
    data['metadata']['adaptation'] = 'Piecewise vertical scaling and horizontal compression for chibi experiment; not physical retargeting.'
    (out / path.name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('prepared',len(list(out.glob('*.png'))),'pose guides')
