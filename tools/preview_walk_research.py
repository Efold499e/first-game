"""Create a visual-only comparison of two candidate walk sheets."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / 'assets/drafts/lab/protagonist-side-walk-v4-edited.png'
NEW = ROOT / 'assets/drafts/lab/protagonist-left-walk-research-v1.png'
OUT = ROOT / 'output/video/left-walk-research-comparison.gif'

def split(path, count):
    sheet = Image.open(path).convert('RGBA')
    frames = []
    for i in range(count):
        frame = sheet.crop((sheet.width*i//count, 0, sheet.width*(i+1)//count, sheet.height))
        pixels = frame.load()
        for y in range(frame.height):
            for x in range(frame.width):
                r, g, b, a = pixels[x, y]
                if g > 150 and g > r * 1.35 and g > b * 1.35:
                    pixels[x, y] = (0, 0, 0, 0)
        box = frame.getbbox()
        frame = frame.crop(box)
        frame.thumbnail((220, 290), Image.Resampling.LANCZOS)
        frames.append(frame)
    return frames

old, new = split(OLD, 4), split(NEW, 6)
font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 18)
images = []
for i in range(12):
    canvas = Image.new('RGB', (580, 360), '#eeeeea')
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 12), 'Existing - 4 frames', font=font, fill='#303030')
    draw.text((315, 12), 'Candidate - 6 frames', font=font, fill='#303030')
    draw.line((290, 0, 290, 360), fill='#bbbbbb', width=1)
    draw.line((15, 327, 565, 327), fill='#aaaaaa', width=1)
    for center, frame in ((145, old[i % 4]), (435, new[i % 6])):
        canvas.paste(frame, (center-frame.width//2, 327-frame.height), frame)
    images.append(canvas)
OUT.parent.mkdir(parents=True, exist_ok=True)
images[0].save(OUT, save_all=True, append_images=images[1:], duration=125, loop=0, disposal=2)
print(OUT)
