"""Audit the directional sprite frames and assemble the comparison boards."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

from package_painted_walk_review import PROJECT, sha


PRODUCTION = PROJECT / "output/asset-production"
BUNDLE = PRODUCTION / "g01-eight-way-walk"
EAST = PRODUCTION / "g01-refined-walk-E/idle-integration"
HEADINGS = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
LABELS = ("S 正面", "SE 右前", "E 右侧", "NE 右后", "N 背面", "NW 左后", "W 左侧", "SW 左前")
FONT = Path("C:/Windows/Fonts/msyh.ttc")


def all_frames(motion):
    return [*motion["idle"], *motion["walk"], *motion["start"][1:],
            *(frame for stop in motion["stops"] for frame in stop[1:])]


def audit(motion, index):
    paths = {frame["file"]: frame["sha256"] for frame in all_frames(motion)}
    assert len(paths) == 81
    assert set(index["directions"]) == set(HEADINGS)-{"E"}
    result = {}
    for heading in HEADINGS:
        data = index["directions"].get(heading)
        catalog = data["frames"] if data else paths
        assert set(catalog) == set(paths)
        size = index["resolution"] if data else 416
        directory = BUNDLE/heading if data else EAST
        for file, digest in catalog.items():
            path = directory/file
            assert sha(path) == digest, path
            with Image.open(path) as image:
                assert image.mode == "RGBA" and image.size == (size, size), path
                alpha = image.getchannel("A")
                bbox = alpha.getbbox()
                assert alpha.getextrema() == (0, 255) and bbox, path
                assert min(bbox[:2]) > 2 and max(bbox[2:]) < size-2, path
        assert len({catalog[f"walk/{f:02}.png"] for f in range(12)}) == 12
        result[heading] = {"checked_rgba_frames": len(catalog), "canvas": size}
    return result


def draw_direction_loop(target):
    grid = Image.new("RGBA", (760, 426), "#eee8df")
    draw = ImageDraw.Draw(grid)
    title = ImageFont.truetype(str(FONT), 23)
    label = ImageFont.truetype(str(FONT), 17)
    draw.text((18, 11), "G01 八方向起步、行走和收步", font=title, fill="#392b32")
    cells = {}
    for index, heading in enumerate(HEADINGS):
        x, y = (index%4)*187+9, (index//4)*183+49
        draw.rounded_rectangle((x, y, x+181, y+176), radius=9, fill="#d7d8ca")
        draw.text((x+12, y+9), LABELS[index], font=label, fill="#382e32")
        cells[heading] = (x-30, y-24)
    timeline = [("loop/00.png", 420)]
    timeline += [(f"start/{index:02}.png", 70) for index in range(1, 4)]
    timeline += [(f"walk/{index%12:02}.png", 70) for index in range(36)]
    timeline += [("walk/00.png", 70), *((f"stops/00/{index:02}.png", 70) for index in range(1, 4))]
    timeline += [("loop/00.png", 400)]
    cache = {}
    frames = []
    for file, _ in timeline:
        if file not in cache:
            frame = grid.copy()
            for heading, point in cells.items():
                directory = EAST if heading == "E" else BUNDLE/heading
                with Image.open(directory/file) as sprite:
                    sprite = sprite.resize((240, 240), Image.Resampling.LANCZOS)
                    frame.alpha_composite(sprite, point)
            cache[file] = frame.convert("RGB")
        frames.append(cache[file])
    frames[0].save(target, save_all=True, append_images=frames[1:],
                   duration=[duration for _, duration in timeline], loop=0, disposal=2)


def draw_engine_board(capture, target):
    board = Image.new("RGB", (960, 548), "#ebe7de")
    draw = ImageDraw.Draw(board)
    title = ImageFont.truetype(str(FONT), 22)
    label = ImageFont.truetype(str(FONT), 16)
    draw.text((17, 8), "Godot 同一近景下的八个方向", font=title, fill="#392b32")
    for index, heading in enumerate(HEADINGS):
        x, y = (index%4)*240, (index//4)*251+40
        draw.text((x+16, y), LABELS[index], font=label, fill="#392b32")
        for slot, kind in enumerate(("stand", "walk")):
            filename = capture/f"{kind}-{heading}.png"
            with Image.open(filename) as image:
                crop = image.crop((405, 184, 555, 409)).resize((112, 168), Image.Resampling.LANCZOS)
                board.paste(crop, (x+8+slot*115, y+26))
        draw.text((x+16, y+201), "待机　　　　　　行走", font=label, fill="#392b32")
    board.save(target)


def package_styles(styles):
    variants = ("current", "cel", "warm-paint")
    names = ("当前 · 柔光", "方案 A · 漫画色块", "方案 B · 暖色厚涂")
    report = json.loads((styles/"manifest.json").read_text(encoding="utf-8"))
    assert report["source"] == sha(EAST/"manifest.json")
    for sample in report["samples"].values():
        assert len(sample) == 14
        for frame in sample:
            assert sha(styles/frame["file"]) == frame["sha256"]
    for style in variants[1:]:
        for frame in report["samples"]["current"]:
            name = frame["file"].removeprefix("current/")
            with Image.open(styles/"current"/name) as before, Image.open(styles/style/name) as after:
                alpha = before.getchannel("A")
                assert not ImageChops.difference(alpha, after.getchannel("A")).getbbox()
                diff = ImageChops.difference(before.convert("RGB"), after.convert("RGB"))
                assert ImageChops.multiply(diff, Image.merge("RGB", (alpha,)*3)).getbbox()

    def base(height):
        board = Image.new("RGBA", (966, height), "#eee7df")
        draw = ImageDraw.Draw(board)
        draw.text((20, 12), "G01 同机位渲染对照", font=ImageFont.truetype(str(FONT), 24), fill="#342931")
        for slot, name in enumerate(names):
            x = 10+slot*320
            draw.rounded_rectangle((x, 53, x+306, height-10), radius=12, fill="#dcd6cc")
            draw.text((x+14, 65), name, font=ImageFont.truetype(str(FONT), 17), fill="#342931")
        return board

    def composite(board, folder, name, slot, y):
        with Image.open(styles/folder/name) as view:
            board.alpha_composite(view.resize((290, 290), Image.Resampling.LANCZOS), (18+slot*320, y))

    board = base(580)
    draw = ImageDraw.Draw(board)
    small = ImageFont.truetype(str(FONT), 15)
    for slot, variant in enumerate(variants):
        composite(board, variant, "SE/idle.png", slot, 28)
        composite(board, variant, "E/walk-06.png", slot, 250)
        x = 10+slot*320
        draw.rounded_rectangle((x+13, 502, x+292, 555), radius=7, fill="#cfd2c3")
        draw.text((x+26, 520), "实机显示大小", font=small, fill="#342931")
        with Image.open(styles/variant/"SE/idle.png") as view:
            board.alpha_composite(view.resize((73, 73), Image.Resampling.LANCZOS), (x+192, 487))
    board.convert("RGB").save(styles/"style-comparison.png")
    frames = []
    for index in range(12):
        board = base(301)
        for slot, variant in enumerate(variants):
            composite(board, variant, f"E/walk-{index:02}.png", slot, 32)
        frames.append(board.convert("RGB"))
    frames[0].save(styles/"style-in-motion.gif", save_all=True, append_images=frames[1:],
                   duration=[70]*12, loop=0, disposal=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--headless", type=Path)
    parser.add_argument("--styles", type=Path)
    args = parser.parse_args()
    east_manifest = EAST/"manifest.json"
    motion = json.loads(east_manifest.read_text(encoding="utf-8"))
    index = json.loads((BUNDLE/"manifest.json").read_text(encoding="utf-8"))
    assert index["source_sha256"] == sha(east_manifest)
    checks = audit(motion, index)
    engine = json.loads((args.capture/"engine-checks.json").read_text(encoding="utf-8"))
    assert engine["checks"] and all(engine["checks"].values()), engine
    report = {"sprites": checks, "engine": engine}
    if args.headless:
        headless = json.loads((args.headless/"engine-checks.json").read_text(encoding="utf-8"))
        assert headless["checks"] and all(headless["checks"].values()), headless
        report["headless"] = headless
    review = BUNDLE/"review"
    review.mkdir(exist_ok=True)
    draw_direction_loop(review/"eight-directions.gif")
    draw_engine_board(args.capture, review/"engine-directions.png")
    (review/"checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.styles:
        package_styles(args.styles)
    print(f"G01 verified {sum(x['checked_rgba_frames'] for x in checks.values())} sprites "
          f"and {len(engine['checks'])} Godot checks.")


if __name__ == "__main__":
    main()
