"""Assemble the locked-camera Blender and Godot portrait comparisons."""

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "output/asset-production/g01-refined-static"
REVIEW = BUNDLE / "review"
FONT = "C:/Windows/Fonts/msyh.ttc"
VARIANTS = [
    ("A  上版", "此前的三渲二站姿", "A-original"),
    ("B  头部精修", "帽子、鼻眼和鬓角", "B-head"),
    ("C  增加后发与服装层次", "分束、缝隙暗部和鞋底", "C-head-hair-cloth"),
]
NORMAL_CROP = (322, 282, 484, 373)
CLOSE_CROP = (380, 181, 581, 409)
HEAD_CROP = (145, 94, 254, 231)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_image(path, mode="RGB"):
    with Image.open(path) as image:
        return image.convert(mode)


def diff_box(first, second, min_change=0):
    box = ImageChops.difference(first, second).getbbox(alpha_only=False)
    if min_change:
        mask = ImageChops.difference(first.convert("RGB"), second.convert("RGB"))
        channels = mask.split()
        peak = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
        box = peak.point(lambda x: 255 if x > min_change else 0).getbbox()
    return box


def contained(box, region):
    return box is not None and box[0] >= region[0] and box[1] >= region[1] \
        and box[2] <= region[2] and box[3] <= region[3]


def draw_review(source, normal, close):
    canvas = Image.new("RGBA", (1100, 795), "#ebe7e2")
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(FONT, 33)
    section = ImageFont.truetype(FONT, 20)
    small = ImageFont.truetype(FONT, 15)
    draw.text((25, 23), "G01 静态站姿精修对照", font=title, fill="#332829")
    draw.text((26, 72), "三版共用骨架、站姿、镜头与光照。先看游戏原尺寸，再看近景细节。", font=small, fill="#574a45")
    draw.text((25, 191), "Godot 普通镜头", font=section, fill="#332829")
    draw.text((25, 222), "960 × 600 原比例裁切", font=small, fill="#574a45")
    draw.text((25, 347), "Godot 跟随近景", font=section, fill="#332829")
    draw.text((25, 378), "同焦距、同位置对比", font=small, fill="#574a45")
    draw.text((25, 593), "头部与领口", font=section, fill="#332829")
    draw.text((25, 624), "Blender 透明图放大", font=small, fill="#574a45")

    for index, (caption, subtitle, _) in enumerate(VARIANTS):
        x = 220 + index*290
        draw.rounded_rectangle((x, 112, x+267, 772), radius=9, fill="#f7f4f0")
        draw.text((x+133, 130), caption, font=section, fill="#392b2c", anchor="mt")
        draw.text((x+133, 160), subtitle, font=small, fill="#584c47", anchor="mt")
        canvas.paste(normal[index].crop(NORMAL_CROP), (x+52, 194))
        canvas.paste(close[index].crop(CLOSE_CROP), (x+33, 306))
        detail = source[index].crop(HEAD_CROP).resize((182, 229), Image.Resampling.LANCZOS)
        tile = Image.new("RGBA", (234, 230), "#c4c3b9")
        tile.alpha_composite(detail, (26, 0))
        canvas.alpha_composite(tile, (x+16, 539))
    canvas.convert("RGB").save(REVIEW / "same-camera-comparison.png")


def main():
    manifest = json.loads((BUNDLE / "comparison.json").read_text(encoding="utf-8"))
    for record in manifest["images"].values():
        file = BUNDLE / record["file"]
        assert sha(file) == record["sha256"], file
        with Image.open(file) as image:
            alpha = image.getchannel("A")
            bbox = alpha.getbbox()
            assert image.mode == "RGBA" and image.size == (416, 416)
            assert alpha.getextrema() == (0, 255)
            assert bbox and all(0 < v < 416 for v in bbox)
    assert sha(BUNDLE / "g01-refined-static.blend") == manifest["comparison_source_sha256"]
    source = [read_image(BUNDLE / f"{stem}.png", "RGBA") for _, _, stem in VARIANTS]
    normal = [read_image(REVIEW / f"normal-{stem}.png") for _, _, stem in VARIANTS]
    close = [read_image(REVIEW / f"close-{stem}.png") for _, _, stem in VARIANTS]
    assert all(image.size == (960, 600) for image in normal+close)
    report = {
        "head_only_source_change": diff_box(source[0], source[1], min_change=4),
        "hair_and_cloth_source_change": diff_box(source[1], source[2], min_change=4),
        "normal_camera_change_bounds": [diff_box(normal[0], candidate, min_change=3) for candidate in normal[1:]],
        "close_camera_change_bounds": [diff_box(close[0], candidate, min_change=3) for candidate in close[1:]],
    }
    assert all(contained(box, NORMAL_CROP) for box in report["normal_camera_change_bounds"]), report
    assert all(contained(box, CLOSE_CROP) for box in report["close_camera_change_bounds"]), report
    draw_review(source, normal, close)
    (REVIEW / "image-checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Verified three RGBA source renders and six Godot captures; scene pixels outside the comparison crop match.")


if __name__ == "__main__":
    main()
