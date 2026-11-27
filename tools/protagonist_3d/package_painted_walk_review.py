"""Check the exported sprite bundle and package the E-facing review images."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PROJECT = Path(__file__).resolve().parents[2]
OUTPUT = PROJECT / "output/asset-production/g01-painted-walk-E"
REVIEW = OUTPUT / "review"
BASELINE = OUTPUT.parent / "character-structure/controls/stand-E.png"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_bundle(manifest, output):
    frames = [manifest["stand"], *manifest["start"]["frames"], *manifest["walk"]]
    assert len(manifest["walk"]) == 12
    assert len(manifest["start"]["frames"]) == 4
    assert len(manifest["stops"]) == len(manifest["walk"])
    assert manifest["start"]["frames"][0]["file"] == manifest["stand"]["file"]
    assert math.isclose(sum(f["duration_seconds"] for f in manifest["walk"]), 1.)
    for index, stop in enumerate(manifest["stops"]):
        assert len(stop["frames"]) == 4
        assert stop["entry_frame"] == index
        assert stop["frames"][0]["file"] == manifest["walk"][index]["file"]
        assert all(math.dist(stop["frames"][0]["feet"][side]["ankle_pixel"],
                             manifest["walk"][index]["feet"][side]["ankle_pixel"]) < .01 for side in ("L", "R"))
        frames.extend(stop["frames"])
    canvas = tuple(manifest["camera"]["canvas"])
    checked = {}
    for frame in frames:
        filename = frame["file"]
        path = output / filename
        assert sha(path) == frame["sha256"], filename
        if filename in checked:
            continue
        with Image.open(path) as image:
            assert image.mode == "RGBA" and image.size == canvas, filename
            alpha = image.getchannel("A")
            box = alpha.getbbox()
            assert alpha.getextrema() == (0, 255), filename
            assert box and box[0] > 0 and box[1] > 0 and box[2] < canvas[0] and box[3] < canvas[1], filename
            checked[filename] = {"alpha_bbox": box, "sha256": frame["sha256"]}
    assert len({frame["sha256"] for frame in manifest["walk"]}) == 12
    assert sha(output / manifest.get("blend_file", "g01-painted-walk-E.blend")) == manifest["blend_sha256"]
    layer_path = output / manifest["layer_review"]["file"]
    with Image.open(layer_path) as layers:
        assert layers.mode == "RGBA" and layers.size == canvas
        layer_pixels = {channel: sum(layers.getchannel(channel).histogram()[224:]) for channel in ("R", "G", "B")}
        assert all(count > 60 for count in layer_pixels.values()), layer_pixels
    checked_motion = manifest["contact_audit"]
    for label, result in [("walk", checked_motion["walk"]), ("start", checked_motion["start"]),
                          *enumerate(checked_motion["stops"])]:
        assert result["support_max_drift_world"] < .003, label
        assert result["support_max_sole_height_world"] < .005, label
        assert result["minimum_shoe_height_world"] > -.002, label
    return {"checked_unique_rgba_frames": len(checked), "visible_layer_pixels": layer_pixels,
            "asset_bounding_boxes": checked}


def proportion_board():
    font_path = Path("C:/Windows/Fonts/msyh.ttc")
    title = ImageFont.truetype(str(font_path), 29)
    label = ImageFont.truetype(str(font_path), 18)
    canvas = Image.new("RGBA", (982, 504), "#ece8e4")
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 20), "G01 同镜头比例对照", font=title, fill="#392c2c")
    draw.text((26, 67), "上排为 960×600 普通镜头原比例，下排放大观察轮廓。各版保持近似相同站高。", font=label, fill="#524441")
    variants = [("旧结构 3.81", BASELINE),
                ("候选 4.50", REVIEW / "ratio-4.5/stand.png"),
                ("当前小样 4.65", OUTPUT / "stand.png"),
                ("候选 4.80", REVIEW / "ratio-4.8/stand.png")]
    for index, (caption, path) in enumerate(variants):
        x = 24 + index * 238
        draw.rounded_rectangle((x, 102, x+220, 431), 8, fill="#bdbfb2")
        draw.line((x+14, 164, x+206, 164), fill="#a9ad9f", width=1)
        draw.line((x+14, 369, x+206, 369), fill="#a9ad9f", width=1)
        with Image.open(path) as view:
            normal = view.resize((73, 73), Image.Resampling.LANCZOS)
            close = view.resize((265, 265), Image.Resampling.LANCZOS)
            canvas.alpha_composite(normal, (x+74, 107))
            canvas.alpha_composite(close, (x-22, 162))
        draw.text((x+110, 448), caption, font=label, fill="#392c2c", anchor="mt")
    canvas.convert("RGB").save(REVIEW / "proportion-comparison.png")


def contact_sheet(manifest, output):
    canvas = Image.new("RGBA", (1060, 718), "#eee9e4")
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 26)
    small = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
    draw.text((22, 14), "E 向走路 · 12 帧 · 每圈 1 秒", font=title, fill="#382d30")
    for index, frame in enumerate(manifest["walk"]):
        x = 20 + (index % 6) * 174
        y = 58 + (index // 6) * 235
        draw.rounded_rectangle((x, y, x+156, y+204), 5, fill=("#c9c5c2" if index < 6 else "#846e6c"))
        with Image.open(output / frame["file"]) as image:
            resized = image.resize((242, 242), Image.Resampling.LANCZOS)
            canvas.alpha_composite(resized, (x-43, y-41))
        supported = " / ".join(side for side in ("L", "R") if frame["feet"][side]["supported"])
        draw.text((x+78, y+212), f"{index+1:02} · 支撑 {supported}", font=small, anchor="mt", fill="#382d30")
    draw.text((22, 548), "起步 4 帧与收步 4 帧（第 01 帧相位释放）", font=title, fill="#382d30")
    for index, frame in enumerate(manifest["start"]["frames"] + manifest["stops"][0]["frames"]):
        x = 23 + index * 130
        y = 595
        draw.rounded_rectangle((x, y, x+107, y+108), 5, fill="#c9c5c2")
        with Image.open(output / frame["file"]) as image:
            resized = image.resize((129, 129), Image.Resampling.LANCZOS)
            canvas.alpha_composite(resized, (x-10, y-16))
    canvas.convert("RGB").save(output / "review/contact-sheet.png")


def package_engine_capture(path, review):
    report = json.loads((path / "engine-checks.json").read_text(encoding="utf-8"))
    assert all(report["checks"].values()), report["checks"]
    for name in ("normal-stand", "normal-walk", "close-stand"):
        with Image.open(path / (name + ".png")) as image:
            image.save(review / (name + ".png"))
    frames = []
    for filename in sorted(path.glob("play-*.png")):
        with Image.open(filename) as screenshot:
            frames.append(screenshot.crop((288, 145, 672, 552)).convert("RGB"))
    assert len(frames) >= 20
    durations = [round((i+1)*100/12)*10 - round(i*100/12)*10 for i in range(len(frames))]
    durations[0] += 230
    durations[-1] += 330
    frames[0].save(review / "walk-in-godot.gif", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=2)
    return {"checks": report["checks"], "close_capture_frames": len(frames)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--bundle", type=Path, default=OUTPUT)
    args = parser.parse_args()
    output = args.bundle.resolve()
    review = output / "review"
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    report = audit_bundle(manifest, output)
    if output == OUTPUT:
        proportion_board()
    contact_sheet(manifest, output)
    if args.capture:
        report["engine"] = package_engine_capture(args.capture, review)
    (review / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Verified {report['checked_unique_rgba_frames']} RGBA frames and three visible layer masks.")


if __name__ == "__main__":
    main()
