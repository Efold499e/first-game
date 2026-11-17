"""Split a *transparent* 2x2 or 3x3 workboard without drawing or rescaling.

Run from the project root; the sidecar JSON is the output of
protagonist_style_board.py. Mechanical checks cannot establish character
identity, pose fidelity, or animation quality; those require visual review.
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

from PIL import Image


class BoardError(ValueError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_source_manifest(sidecar: Path, text: str) -> Path:
    candidate = Path(text)
    if candidate.is_absolute() and candidate.is_file():
        return candidate.resolve()
    matches = []
    for candidate in (sidecar.parent / candidate, Path.cwd() / candidate):
        if candidate.is_file() and candidate.resolve() not in matches:
            matches.append(candidate.resolve())
    if len(matches) != 1:
        raise BoardError(f"source_manifest must resolve unambiguously: {text!r}")
    return matches[0]


def load_records(sidecar: Path, grid: int):
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("source_manifest"), str):
        raise BoardError("Sidecar is missing source_manifest")
    cells = data.get("cells")
    count = grid * grid
    if not isinstance(cells, list) or len(cells) != count or any(not isinstance(c, dict) for c in cells):
        raise BoardError(f"Sidecar must contain exactly {count} cell objects")
    if any(type(c.get("cell")) is not int for c in cells) or {c["cell"] for c in cells} != set(range(count)):
        raise BoardError(f"Sidecar cells must be numbered 0 to {count - 1} exactly once")
    source_path = resolve_source_manifest(sidecar, data["source_manifest"])
    source = json.loads(source_path.read_text(encoding="utf-8"))
    source_records = source.get("frames")
    if not isinstance(source_records, list):
        raise BoardError("Source manifest is missing its frames list")
    source_canvas = source.get("canvas")
    if not isinstance(source_canvas, list) or len(source_canvas) != 2 or any(type(v) is not int or v <= 0 for v in source_canvas):
        raise BoardError("Source manifest must specify a positive integer canvas")
    required = ("action", "direction", "index", "source_frame", "seconds", "file")
    seen = set()
    for c in cells:
        if any(k not in c for k in required):
            raise BoardError(f"Cell {c['cell']} lacks source metadata")
        if not all(isinstance(c[k], str) and re.fullmatch(r"[A-Za-z0-9_-]+", c[k]) for k in ("action", "direction")):
            raise BoardError("action and direction must be plain identifiers")
        if type(c["index"]) is not int or c["index"] < 0:
            raise BoardError("Frame index must be a non-negative integer")
        if any(not isinstance(c[k], (int, float)) or isinstance(c[k], bool) or not math.isfinite(c[k]) for k in ("source_frame", "seconds")) or c["seconds"] <= 0:
            raise BoardError("Frame time and duration must be finite; duration must be positive")
        if not isinstance(c["file"], str) or not c["file"]:
            raise BoardError("Source frame file must be a nonempty path")
        key = (c["action"], c["direction"], c["index"])
        if key in seen:
            raise BoardError(f"Duplicate source frame: {key}")
        seen.add(key)
        matches = [r for r in source_records if isinstance(r, dict) and all(r.get(k) == c[k] for k in required)]
        if len(matches) != 1:
            raise BoardError(f"Cell {c['cell']} does not uniquely match source manifest")
        if not (source_path.parent / c["file"]).is_file():
            raise BoardError(f"Missing source pose: {c['file']}")
    return source_path, tuple(source_canvas), sorted(cells, key=lambda c: c["cell"])


def examine(board_path: Path, cells: list[dict], gap: int, grid: int):
    with Image.open(board_path) as image:
        if "A" not in image.getbands() and "transparency" not in image.info:
            raise BoardError("Image has no alpha channel; a white/green background is not transparency")
        board = image.convert("RGBA")
    w, h = board.size
    if w < 16 * grid or h < 16 * grid or w % grid or h % grid:
        raise BoardError(f"Workboard dimensions must be divisible by {grid}, with cells >= 16: {w}x{h}")
    cw, ch = w // grid, h // grid
    if gap < 1 or gap * 2 >= min(cw, ch):
        raise BoardError("Invalid clear-edge width")
    alpha = board.getchannel("A")
    amin, amax = alpha.getextrema()
    if amin != 0 or amax == 0:
        raise BoardError("Board must include both fully transparent pixels and visible content")
    # Reject anything touching the outer border or crossing either split line.
    strips = [(0, 0, w, gap), (0, h-gap, w, h), (0, 0, gap, h), (w-gap, 0, w, h)]
    strips += [(x*cw-gap, 0, x*cw+gap, h) for x in range(1, grid)]
    strips += [(0, y*ch-gap, w, y*ch+gap) for y in range(1, grid)]
    if any(alpha.crop(box).getbbox() is not None for box in strips):
        raise BoardError(f"Visible pixels touch the board edge or {grid}x{grid} split gutter; inspect and repair the board")
    outputs, reports = [], []
    for c in cells:
        i = c["cell"]
        ox, oy = (i % grid) * cw, (i // grid) * ch
        crop = board.crop((ox, oy, ox + cw, oy + ch))
        a = crop.getchannel("A")
        bbox = a.getbbox()
        if bbox is None:
            raise BoardError(f"Cell {i} is empty")
        x0, y0, x1, y1 = bbox
        bw, bh = x1 - x0, y1 - y0
        if not (0.025 <= bw / cw <= 0.92 and 0.18 <= bh / ch <= 0.96):
            raise BoardError(f"Cell {i} foreground bounds {bbox} are implausible for canvas {cw}x{ch}")
        if abs((x0 + x1) / 2 - cw / 2) > 0.35 * cw:
            raise BoardError(f"Cell {i} foreground is unusually far off-center: {bbox}")
        visible = sum(a.histogram()[1:])
        if visible < max(24, int(cw * ch * 0.001)):
            raise BoardError(f"Cell {i} has too few visible pixels: {visible}")
        reports.append({"cell": i, "board_rect": [ox, oy, ox+cw, oy+ch],
                        "visible_bbox": list(bbox), "visible_pixels": visible})
        outputs.append(crop)
    heights = [r["visible_bbox"][3] - r["visible_bbox"][1] for r in reports]
    widths = [r["visible_bbox"][2] - r["visible_bbox"][0] for r in reports]
    if max(heights) / min(heights) > 1.8 or max(widths) / min(widths) > 2.5:
        raise BoardError("Large size difference between cells; inspect proportions and composition")
    return board.size, (cw, ch), outputs, reports


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--board", type=Path, required=True, help="Transparent ImageGen-edited PNG")
    p.add_argument("--mapping", type=Path, required=True, help="Source sidecar JSON from protagonist_style_board.py")
    p.add_argument("--output", type=Path, required=True, help="New output directory; existing files are never overwritten")
    p.add_argument("--grid", type=int, choices=(2, 3), default=2, help="Grid side length: 2 or 3 (default 2)")
    p.add_argument("--clearance", type=int, default=2, help="Required transparent pixels on either side of cuts, default 2")
    args = p.parse_args()
    try:
        if not args.board.is_file() or not args.mapping.is_file():
            raise BoardError("Board or mapping file is missing")
        source_path, source_canvas, cells = load_records(args.mapping, args.grid)
        board_size, cell_size, images, reports = examine(args.board, cells, args.clearance, args.grid)
        if cell_size[0] * source_canvas[1] != cell_size[1] * source_canvas[0]:
            raise BoardError(f"Cell aspect {cell_size} differs from source canvas {source_canvas}; inspect the composition")
        names = [f"{c['action']}_{c['direction']}_{c['index']:03d}.png" for c in cells]
        outputs = [args.output / name for name in names] + [args.output / "split_report.json"]
        if any(path.exists() for path in outputs):
            raise BoardError("An output file already exists; use a new directory")
        args.output.mkdir(parents=True, exist_ok=True)
        for image, path in zip(images, outputs):
            image.save(path, format="PNG")
        records = [{**cell, **report, "output_file": name} for cell, report, name in zip(cells, reports, names)]
        result = {"status": "mechanical_checks_only_visual_review_required", "board": str(args.board.resolve()),
                  "board_sha256": sha256(args.board), "mapping": str(args.mapping.resolve()),
                  "source_manifest": str(source_path), "board_size": list(board_size),
                  "frame_canvas": list(cell_size), "source_canvas": list(source_canvas), "grid": [args.grid, args.grid], "clearance": args.clearance,
                  "rescaled": False, "cells": records}
        outputs[-1].write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"PASS: {len(images)} {cell_size[0]}x{cell_size[1]} RGBA frames; source mapping saved; visual review still required")
        return 0
    except (BoardError, OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
