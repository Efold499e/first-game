"""Prepare a traceable square workboard from raw Blender pose PNGs.

The output is an image-edit input, not a sprite sheet or an approved asset.
Do not use this script to invent, stretch, or interpolate character drawings.
"""
import argparse
import json
from pathlib import Path

from PIL import Image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--action", required=True)
    parser.add_argument("--direction", required=True)
    parser.add_argument("--indices", nargs="+", type=int, required=True)
    parser.add_argument("--grid", type=int, default=2, choices=(2, 3))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len(args.indices) != args.grid * args.grid or len(set(args.indices)) != len(args.indices):
        parser.error("indices must contain exactly grid² distinct frames")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    records = [f for f in manifest["frames"]
               if f["action"] == args.action and f["direction"] == args.direction]
    by_index = {f["index"]: f for f in records}
    width, height = manifest["canvas"]
    board = Image.new("RGBA", (args.grid * width, args.grid * height), (255, 255, 255, 255))
    chosen = []
    for cell, index in enumerate(args.indices):
        record = by_index[index]
        raw = Image.open(args.manifest.parent / record["file"]).convert("RGBA")
        if raw.size != (width, height):
            raise ValueError(f"Unexpected raw frame size: {record['file']}: {raw.size}")
        board.alpha_composite(raw, ((cell % args.grid) * width, (cell // args.grid) * height))
        chosen.append({"cell": cell, **record})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    board.convert("RGB").save(args.output)
    args.output.with_suffix(".json").write_text(
        json.dumps({"source_manifest": str(args.manifest), "cells": chosen},
                   indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
