"""Package Godot idle comparisons and Blender samples of stock walks."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PROJECT = Path(__file__).resolve().parents[2]
OUT = PROJECT / "output/asset-production/g01-stock-motion-trial"
REVIEW = OUT / "review"
FONT = "C:/Windows/Fonts/msyh.ttc"


def load(path, mode="RGB"):
    with Image.open(path) as image:
        return image.convert(mode)


def idle_board(capture):
    board = Image.new("RGB", (1000, 501), "#ebe8e2")
    draw = ImageDraw.Draw(board)
    heading = ImageFont.truetype(FONT, 30)
    label = ImageFont.truetype(FONT, 18)
    small = ImageFont.truetype(FONT, 14)
    draw.text((24, 17), "G01 待机姿势对照", fill="#332829", font=heading)
    draw.text((26, 64), "同一个 Godot 场景、朝向、人物位置和相机", fill="#534943", font=small)
    draw.text((24, 183), "普通镜头", fill="#332829", font=label)
    draw.text((24, 210), "原像素裁切", fill="#534943", font=small)
    draw.text((24, 322), "跟随近景", fill="#332829", font=label)
    versions = (("当前待机", "current"), ("现成动作直套", "stock"), ("按主角校准", "adapted"))
    for index, (caption, name) in enumerate(versions):
        x = 176+index*269
        draw.rounded_rectangle((x, 103, x+245, 479), radius=7, fill="#f7f4f0")
        draw.text((x+122, 116), caption, fill="#332829", font=label, anchor="mt")
        normal = load(capture/f"normal-{name}.png").crop((322, 282, 484, 373))
        near = load(capture/f"close-{name}.png").crop((385, 185, 575, 424))
        board.paste(normal, (x+41, 139))
        board.paste(near, (x+27, 236))
    board.save(REVIEW/"idle-comparison.png")


def idle_gif(capture, fps, count):
    frames = [load(capture/f"idle-{index:02}.png").crop((364, 175, 595, 423)) for index in range(count)]
    durations = [round((i+1)*100/fps)*10-round(i*100/fps)*10 for i in range(count)]
    target = REVIEW/"idle-in-godot.gif"
    frames[0].save(target, save_all=True, append_images=frames[1:], duration=durations, loop=0, disposal=2)
    with Image.open(target) as gif:
        assert gif.n_frames > 1
        return gif.n_frames


def walk_board():
    board = Image.new("RGBA", (905, 402), "#ece8e2")
    draw = ImageDraw.Draw(board)
    title = ImageFont.truetype(FONT, 26)
    label = ImageFont.truetype(FONT, 17)
    draw.text((20, 12), "现成走路动作套到 G01 后的四个相位", fill="#332829", font=title)
    for row, (name, caption) in enumerate((("Walk_forwards", "普通走路"), ("Walk_formal", "端正走路"))):
        y = 52+row*170
        draw.text((18, y+61), caption, fill="#332829", font=label)
        for index in range(4):
            x = 132+index*186
            tile = Image.new("RGBA", (174, 160), "#c4c1b8")
            image = load(OUT/name/f"{index:02}.png", "RGBA")
            image = image.crop((111, 84, 310, 371)).resize((108, 155), Image.Resampling.LANCZOS)
            tile.alpha_composite(image, (33, 2))
            board.alpha_composite(tile, (x, y))
    board.convert("RGB").save(REVIEW/"stock-walk-comparison.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads((OUT/"report.json").read_text(encoding="utf-8"))
    REVIEW.mkdir(exist_ok=True)
    idle_board(args.capture)
    frames = idle_gif(args.capture, report["candidate_fps"], report["candidate_frames"])
    walk_board()
    print(f"Three Godot poses, {frames} GIF frames, and eight Blender walk samples packaged.")


if __name__ == "__main__":
    main()
