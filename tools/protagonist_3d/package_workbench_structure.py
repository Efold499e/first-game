"""Verify the baked controls and assemble comparison images from captured frames."""
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output/asset-production/character-structure"
REVIEW = OUT / "review"
TEMP = ROOT / "tmp/character-structure-review"
FONT = Path("C:/Windows/Fonts/msyh.ttc")
BACKGROUND = "#eef0ec"
INK = "#202421"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rgb_on(path, color):
    with Image.open(path) as picture:
        background = Image.new("RGBA", picture.size, color)
        return Image.alpha_composite(background, picture.convert("RGBA")).convert("RGB")


def label(draw, where, value, size=20, fill=INK):
    draw.text(where, value, font=ImageFont.truetype(str(FONT), size), fill=fill, anchor="lt")


def inspect_images(entries):
    checked = {}
    for entry in entries:
        name = entry["file"]
        path = OUT / name
        assert sha(path) == entry["sha256"], name
        with Image.open(path) as picture:
            assert picture.mode == "RGBA" and picture.size == (512, 512), name
            alpha = picture.getchannel("A")
            bbox = alpha.point(lambda a: 255 if a >= 12 else 0).getbbox()
            assert bbox and min(bbox[0], bbox[1], 512 - bbox[2], 512 - bbox[3]) > 5, name
            assert alpha.getextrema() == (0, 255), name
            checked[name] = bbox
    return checked


def bike_layers(riding):
    checked = []
    for ride in riding:
        layers = ride["files"]
        directory = (OUT / layers["character"]["file"]).parent
        with Image.open(OUT / layers["character"]["file"]) as character, \
                Image.open(OUT / layers["character-visible"]["file"]) as rider_visible, \
                Image.open(OUT / layers["bike"]["file"]) as bicycle, \
                Image.open(OUT / layers["bike-visible"]["file"]) as bike_visible:
            covered_bike = ImageChops.subtract(bicycle.getchannel("A"), bike_visible.getchannel("A"))
            covered_rider = ImageChops.subtract(character.getchannel("A"), rider_visible.getchannel("A"))
            assert sum(covered_bike.histogram()[128:]) > 20
            assert sum(covered_rider.histogram()[128:]) > 20
            front_alpha = ImageChops.multiply(covered_rider, bike_visible.getchannel("A"))
            front = bike_visible.copy()
            front.putalpha(front_alpha)
            front_path = directory / "bike-in-front-of-character.png"
            front.save(front_path)
            checked.append({
                "phase_radians": ride["phase_radians"],
                "opaque_rider_pixels_occluded_by_bike": sum(front_alpha.histogram()[200:]),
                "opaque_bike_pixels_occluded_by_rider": sum(covered_bike.histogram()[200:]),
                "front_overlap_file": str(front_path.relative_to(OUT)).replace("\\", "/"),
                "front_overlap_sha256": sha(front_path),
            })
    return checked


def size_comparison():
    canvas = Image.new("RGB", (1024, 880), BACKGROUND)
    draw = ImageDraw.Draw(canvas)
    label(draw, (32, 23), "实验楼 · 人物显示尺寸对照", 30)
    label(draw, (32, 65), "上方三条保留 960×600 普通镜头的原像素比例。下方是侧向近景。", 18)
    samples = (
        ("G01 第 5 版站姿", "g01"),
        ("向右走 · 24 帧底稿", "walk"),
        ("向右骑姿 · 曲柄相位 0", "ride"),
    )
    for index, (title, filename) in enumerate(samples):
        y = 103 + 143*index
        label(draw, (32, y), title, 17)
        with Image.open(REVIEW / f"normal-{filename}.png") as screenshot:
            canvas.paste(screenshot.crop((0, 268, 960, 371)), (32, y + 27))
        x = 32 + index*325
        with Image.open(REVIEW / f"close-{filename}.png") as screenshot:
            detail = screenshot.crop((315, 169, 645, 432))
            detail.thumbnail((308, 250), Image.Resampling.LANCZOS)
            canvas.paste(detail, (x, 568))
        label(draw, (x, 822), title, 17)
    canvas.save(REVIEW / "size-comparison.png")


def contacts_board(riding):
    canvas = Image.new("RGB", (1064, 576), BACKGROUND)
    draw = ImageDraw.Draw(canvas)
    label(draw, (24, 19), "G02 骑姿 · 接触点", 28)
    colors = {
        "saddle": ("座面", "#a65318", (-82, -38)),
        "palm_L": ("左手", "#2356a7", (20, -28)),
        "palm_R": ("右手", "#a12648", (20, -15)),
        "sole_L": ("左脚", "#2356a7", (-79, 15)),
        "sole_R": ("右脚", "#a12648", (31, 16)),
    }
    for i, ride in enumerate(riding):
        x, y = i*528 + 12, 50
        composite = OUT / ride["files"]["composite"]["file"]
        canvas.paste(rgb_on(composite, "#f8f6f1"), (x, y))
        label(draw, (x + 14, y + 16), "相位 0 · G02 构图" if i == 0 else "相位 π · 对侧高低踏板", 18)
        for name, point in ride["contact_records"].items():
            description, color, (dx, dy) = colors[name]
            px, py = point["target"]["pixel"]
            px, py = px + x, py + y
            label_at = (px + dx, py + dy)
            draw.ellipse((px-4, py-4, px+4, py+4), fill=color, outline="white")
            draw.line((px, py, label_at[0] + (38 if dx < 0 else 0), label_at[1] + 7), fill=color, width=2)
            label(draw, label_at, description, 15, color)
    canvas.save(REVIEW / "g02-contacts.png")


def motion_review(frames):
    strip = Image.new("RGB", (996, 720), BACKGROUND)
    draw = ImageDraw.Draw(strip)
    label(draw, (19, 15), "向右走 · 24 帧", 27)
    for i, frame in enumerate(frames):
        tile = rgb_on(OUT / frame["file"], "#f7f4ed" if i % 2 == 0 else "#262a29")
        tile = tile.crop((160, 128, 356, 429))
        tile.thumbnail((155, 143), Image.Resampling.LANCZOS)
        x, y = 18 + 162*(i % 6), 56 + 164*(i//6)
        strip.paste(tile, (x + (155-tile.width)//2, y))
        label(draw, (x + 6, y + 144), f"{i:02}  {frame['sample_seconds']:.3f}s", 13)
    strip.save(REVIEW / "walk-contact-sheet.png")
    engine_checks = json.loads((REVIEW / "engine-checks.json").read_text(encoding="utf-8"))
    assert all(engine_checks["checks"].values())
    capture_list = [TEMP / name for name in engine_checks["walk_captures"]]
    assert len(capture_list) >= 72, len(capture_list)
    captured = []
    for path in capture_list:
        with Image.open(path) as picture:
            captured.append(picture.convert("RGB"))
    durations = [round((i+1)*100/FPS)*10 - round(i*100/FPS)*10 for i in range(len(captured))]
    captured[0].save(REVIEW / "walk-in-engine.gif", save_all=True, append_images=captured[1:], duration=durations, loop=0)
    return len(captured)


FPS = 24
manifest = json.loads((OUT / "structure-manifest.json").read_text(encoding="utf-8"))
assert sha(OUT / "g01-workbench-structure.blend") == manifest["blend_sha256"]
frames = manifest["walk"]["frames"]
assert [frame["source_frame"] for frame in frames] == list(range(1, FPS+1))
assert abs(sum(frame["duration_seconds"] for frame in frames) - 1.) < .0001
assert len({frame["sha256"] for frame in frames}) == FPS
metrics = manifest["walk"]["metrics"]
assert metrics["frames_without_support_interval"] == 0
assert metrics["max_support_world_drift"] < .009
assert metrics["max_support_shoe_height_error"] < .005
assert metrics["endpoint_max_bone_matrix_delta"] < 1e-5
assert 3.5 <= manifest["standing_measurements"]["measured_head_ratio"] <= 4.
assert manifest["standing_measurements"]["rest_brim_left_avg_height"] < manifest["standing_measurements"]["rest_brim_right_avg_height"]
riding = manifest["riding"]
assert max(p["target_to_surface_world_distance"] for ride in riding for p in ride["contact_records"].values()) < .008
entries = [*frames, *manifest["stand"].values(), *(entry for ride in riding for entry in ride["files"].values())]
images = inspect_images(entries)
occlusion = bike_layers(riding)
size_comparison()
contacts_board(riding)
frame_count = motion_review(frames)
report = {"checked_png_bounds_and_hash": images, "occlusion": occlusion, "engine_walk_captured_frames": frame_count}
(REVIEW / "asset-checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"Verified {len(images)} RGBA controls, two bidirectional occlusion pairs, and {frame_count} Godot walk captures.")
