"""Prepare review crops and compare the E08–E10 ImageGen experiment to its 3D source."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import label

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT / "output/asset-production/round-01/walk-E-frame-trial"
CONTROLS = ROOT / "output/asset-production/character-structure"
FRAMES = (8, 9, 10)
SOURCE_WAIST_Y = 310
# Approximate shirt/waist seam picked from the visible rendering, before
# inspecting the feet. One scale and one cell pitch per source board.
ART_WAIST_Y = {1: 412, 2: 413}
# Lowest visible part of each shoe, marked on enlarged raw crops with a grid.
# In frame 08 part of the far sole overlaps the near shoe.
SOLE_BOTTOM = {
    "source": [[394, 401], [395, 403], [394, 406]],
    1: [[678, 670], [669, 675], [668, 685]],
    2: [[679, 659], [674, 673], [673, 685]],
}


def silhouette(img, start, end):
    alpha = np.asarray(img.getchannel("A"))
    tile = alpha[:, start:end]
    connected, _ = label(tile >= 128)
    count = np.bincount(connected.ravel())
    count[0] = 0
    core = connected == count.argmax()
    y, x = np.nonzero(core)
    return core, (int(x.min()), int(y.min()), int(x.max()), int(y.max()))


def head_reference(mask, top, rows=36):
    y, x = np.nonzero(mask[top:top+rows])
    return float(x.mean())


def heel_x(mask, start, end):
    y, x = np.nonzero(mask[start:end])
    assert y.size
    return int(x.min())


def render_on(img, color):
    return Image.alpha_composite(Image.new("RGBA", img.size, color), img).convert("RGB")


def normalize_board(attempt, source_top, source_x, ratio):
    path = TRIAL / "raw" / f"attempt-{attempt:02}.png"
    with Image.open(path) as original:
        assert original.mode == "RGBA"
        board = original.copy()
    assert board.width % 3 == 0
    cell = board.width // 3
    cores = [silhouette(board, i*cell, (i+1)*cell) for i in range(3)]
    centers = [
        head_reference(mask, bounds[1], 92) + i*cell
        for i, (mask, bounds) in enumerate(cores)
    ]
    pitch = (centers[-1] - centers[0]) / 2
    top = float(np.median([bounds[1] for _, bounds in cores]))
    scale = (SOURCE_WAIST_Y - source_top) / (ART_WAIST_Y[attempt] - top)
    images = []
    heels = []
    for i, (core, _) in enumerate(cores):
        starting_x = i*cell
        crop = board.crop((starting_x, 0, starting_x+cell, board.height))
        raw = np.array(crop)
        # Leave the raw board untouched. Clear only very faint alpha
        # speckling in the resampled comparison, keeping soft-edge pixels.
        raw[raw[:, :, 3] < 16, :] = 0
        crop = Image.fromarray(raw)
        origin = centers[0] + i*pitch - starting_x
        x_offset = source_x - origin*scale
        y_offset = source_top - top*scale
        aligned = crop.transform(
            (512, 512), Image.Transform.AFFINE,
            (1/scale, 0, -x_offset/scale, 0, 1/scale, -y_offset/scale),
            resample=Image.Resampling.BICUBIC,
        )
        output = TRIAL / f"aligned-{attempt:02}"
        output.mkdir(exist_ok=True)
        aligned.save(output / f"{FRAMES[i]:02}.png")
        images.append(aligned)
        heels.append(heel_x(core, 621, 681)*scale + x_offset)

    alpha = np.asarray(board.getchannel("A"))
    return images, heels, {
        "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "raw_size": list(board.size),
        "nonzero_alpha_pixels": int(((alpha > 0)).sum()),
        "very_faint_alpha_pixels_1_to_15": int(((alpha > 0) & (alpha < 16)).sum()),
        "uniform_scale": scale,
        "raw_board_pose_pitch": pitch,
        "far_heel_x_512": heels,
        "near_minus_far_sole_y_512": [
            (near - far)*scale for far, near in SOLE_BOTTOM[attempt]
        ],
        "normal_pixels_per_control_pixel": ratio,
    }


def draw_board(rows):
    subsection = (174, 134, 371, 432)
    canvas = Image.new("RGB", (832, 900), "#eff0ed")
    draw = ImageDraw.Draw(canvas)
    font = "C:/Windows/Fonts/msyh.ttc"
    title = ImageFont.truetype(font, 27)
    label_font = ImageFont.truetype(font, 16)
    draw.text((22, 21), "E 向走路 · 三帧逐帧生成对照", fill="#232524", font=title)
    for i, name in enumerate(("08  两脚经过", "09  向前摆", "10  继续前摆")):
        draw.text((177 + i*214, 71), name, fill="#232524", font=label_font)
    for j, (name, images) in enumerate(rows):
        y = 107+j*255
        draw.text((22, y+20), name, fill="#232524", font=label_font)
        for i, frame in enumerate(images):
            tile = render_on(frame.crop(subsection), "#dbded6" if i != 1 else "#2c3433")
            tile = tile.resize((160, 242), Image.Resampling.LANCZOS)
            canvas.paste(tile, (177+i*214, y))
    canvas.save(TRIAL / "comparison.png")


def draw_engine_review():
    groups = ("source", "aligned-01", "aligned-02")
    shots = [[TRIAL / "godot" / f"{group}-{i:02}.png" for i in FRAMES] for group in groups]
    if not all(path.exists() for line in shots for path in line):
        return
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
    labels = ("Blender 底稿", "首次生成", "只返修脚部")
    playback = []
    for index in range(len(FRAMES)):
        canvas = Image.new("RGB", (428, 506), "#eff0ed")
        draw = ImageDraw.Draw(canvas)
        draw.text((12, 8), f"Godot 普通镜头 · E{FRAMES[index]:02}", font=font, fill="#222624")
        draw.text((113, 33), "游戏原像素", font=font, fill="#222624")
        draw.text((252, 33), "同一画面放大 3 倍", font=font, fill="#222624")
        for line, row in enumerate(shots):
            y = 58+146*line
            with Image.open(row[index]) as patch:
                frame = patch.convert("RGB")
                assert frame.size == (68, 62)
                canvas.paste(frame, (113, y+34))
                detail = frame.crop((20, 8, 62, 54))
                detail = detail.resize((detail.width*3, detail.height*3), Image.Resampling.NEAREST)
                canvas.paste(detail, (252, y))
            draw.text((10, y+55), labels[line], font=font, fill="#222624")
        playback.append(canvas)
    playback[0].save(TRIAL / "godot-three-poses.gif", save_all=True, append_images=playback[1:],
                     duration=(420, 420, 680), loop=0)


manifest = json.loads((CONTROLS / "structure-manifest.json").read_text(encoding="utf-8"))
ratio = manifest["camera"]["godot_normal_pixels_per_unit_at_960x600"] / manifest["camera"]["pixels_per_world_unit"]
source = [Image.open(CONTROLS / manifest["walk"]["frames"][i]["file"]).copy() for i in FRAMES]
source_mask = [silhouette(im, 0, im.width) for im in source]
source_top = float(np.median([bounds[1] for _, bounds in source_mask]))
source_x = head_reference(source_mask[0][0], int(source_top))
source_heels = [heel_x(mask, 377, 404) for mask, _ in source_mask]
metrics = {
    "source_frame_indices": list(FRAMES),
    "source_seconds": [manifest["walk"]["frames"][i]["sample_seconds"] for i in FRAMES],
    "source_heel_x_512": source_heels,
    "source_left_ankle_x_512": [manifest["walk"]["frames"][i]["ankle_L"]["pixel"][0] for i in FRAMES],
    "source_near_minus_far_sole_y_512": [near - far for far, near in SOLE_BOTTOM["source"]],
    "comparison": {},
}
rows = [("Blender 底稿", source)]
for number, label_name in ((1, "首次生成"), (2, "只返修脚部")):
    images, heels, report = normalize_board(number, source_top, source_x, ratio)
    # Uniform registration lets us compare changes without forcing per-frame
    # heel or head positions to match. Add back the real source translation.
    planted_dx = (heels[-1] - heels[0]) - (source_heels[-1] - source_heels[0])
    report["plant_heel_net_drift_08_to_10_in_normal_px"] = planted_dx*ratio
    metrics["comparison"][f"attempt-{number:02}"] = report
    rows.append((label_name, images))
draw_board(rows)
draw_engine_review()
(TRIAL / "measurements.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
print(json.dumps(metrics, indent=2))
