"""Validate the cloth fix and baked bicycle frames and package the reviews."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from package_eight_way_walk import BUNDLE, EAST, FONT, HEADINGS, LABELS, PRODUCTION, sha


RIDE = PRODUCTION/"g01-bicycle"
CLOTH = PRODUCTION/"g01-walk-clearance"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def audit_frames(base, entries, dimensions):
    for heading, frames in entries.items():
        size = dimensions(heading)
        for file, fingerprint in frames.items():
            path = base/heading/file
            assert sha(path) == fingerprint, path
            with Image.open(path) as sprite:
                assert sprite.mode == "RGBA" and sprite.size == (size, size), path
                alpha = sprite.getchannel("A")
                box = alpha.getbbox()
                assert alpha.getextrema() == (0, 255) and box, path
                assert min(box[:2]) > 1 and max(box[2:]) < size-1, (file, box)
    return sum(map(len, entries.values()))


def motion_board(manifest, target):
    board = Image.new("RGBA", (912, 492), "#eee8df")
    d = ImageDraw.Draw(board)
    title = ImageFont.truetype(str(FONT), 23)
    label = ImageFont.truetype(str(FONT), 16)
    d.text((17, 13), "G01 八向上车、踩踏与下车", font=title, fill="#392b32")
    for index, heading in enumerate(HEADINGS):
        x, y = (index%4)*226+9, (index//4)*212+50
        d.rounded_rectangle((x, y, x+219, y+206), radius=8, fill="#d7d8ca")
        d.text((x+9, y+8), LABELS[index], font=label, fill="#392b32")
    n = manifest["mount_steps"]
    route = [(f"right/{i:02}.png", 90) for i in range(n)]
    route += [(f"ride/{i:02}.png", 75) for _ in range(2) for i in range(manifest["ride_frames"])]
    route += [("ride/00.png", 180), *((f"right/{i:02}.png", 90) for i in reversed(range(n)))]
    cache = {}
    frames = []
    for file, _ in route:
        if file not in cache:
            current = board.copy()
            for index, heading in enumerate(HEADINGS):
                x, y = (index%4)*226+9, (index//4)*212+50
                with Image.open(RIDE/heading/file) as src:
                    sprite = src.resize((224, 224), Image.Resampling.LANCZOS)
                    current.alpha_composite(sprite, (x-2, y+8))
            cache[file] = current.convert("RGB")
        frames.append(cache[file])
    durations = [duration for _, duration in route]
    durations[0] = durations[-1] = 300
    frames[0].save(target, save_all=True, append_images=frames[1:], duration=durations, loop=0, disposal=2)


def compare_walk():
    board = Image.new("RGBA", (865, 480), "#eee8df")
    d = ImageDraw.Draw(board)
    title = ImageFont.truetype(str(FONT), 23)
    label = ImageFont.truetype(str(FONT), 16)
    d.text((18, 12), "原姿势和相机下的裙摆修复", font=title, fill="#392b32")
    for index, (heading, file, label_text) in enumerate((("E", "walk/06.png", "右侧 · 第二半步"),
                                                         ("NE", "stops/06/01.png", "斜后 · 半步收步"))):
        y = index*210+49
        d.text((18, y+18), label_text, font=label, fill="#392b32")
        prior = EAST if heading == "E" else BUNDLE/heading
        for slot, (path, caption) in enumerate(((prior/file, "修复前"), (CLOTH/heading/file, "修复后"))):
            x = 240 + slot*281
            d.rounded_rectangle((x-12, y, x+245, y+199), radius=8, fill="#c7c9bd")
            d.text((x, y+8), caption, font=label, fill="#392b32")
            with Image.open(path) as sprite:
                board.alpha_composite(sprite.resize((295, 295), Image.Resampling.LANCZOS), (x-36, y-43))
    board.convert("RGB").save(CLOTH/"clearance-comparison.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--headless", type=Path, required=True)
    args = parser.parse_args()
    motion_sha = sha(EAST/"manifest.json")
    bike, cloth = read(RIDE/"manifest.json"), read(CLOTH/"manifest.json")
    assert bike["source_sha256"] == cloth["source_sha256"] == motion_sha
    assert sha(RIDE/"g01-bicycle-actions.blend") == bike["actions_sha256"]
    assert set(bike["directions"]) == set(cloth["directions"]) == set(HEADINGS)
    worst_contact = max(gap for frame in bike["audit"] for gap in frame["mesh_to_marker"].values())
    assert worst_contact < .008
    assert all(row["after"] == 0 for row in (*bike["cloth"].values(), *cloth["checks"].values()))
    ride_count = audit_frames(RIDE, bike["directions"], lambda _: 312)
    cloth_count = audit_frames(CLOTH, cloth["directions"], lambda heading: 416 if heading == "E" else 257)
    visible = read(args.capture/"engine-checks.json")
    headless = read(args.headless/"engine-checks.json")
    assert all(len(report["checks"]) == 44 and all(report["checks"].values()) for report in (visible, headless))
    assert visible["captured_images"] == 25
    with Image.open(args.capture/"live-bicycle.png") as photo:
        photo.save(RIDE/"godot-live-bicycle.png")
    motion_board(bike, RIDE/"mount-ride-dismount.gif")
    compare_walk()
    (RIDE/"checks.json").write_text(json.dumps({
        "bike_frames": ride_count, "walk_replacements": cloth_count, "worst_ride_surface_gap": worst_contact,
        "windowed": visible, "headless": headless,
    }, indent=2), encoding="utf-8")
    print(f"Verified {ride_count} bicycle and {cloth_count} corrected walk frames.")


if __name__ == "__main__":
    main()
