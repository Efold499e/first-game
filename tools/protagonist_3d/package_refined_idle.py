"""Verify the refined idle bundle and save the engine transition evidence."""

import argparse
import json
from pathlib import Path

from PIL import Image

from package_painted_walk_review import PROJECT, package_engine_capture, sha


BUNDLE = PROJECT / "output/asset-production/g01-refined-walk-E/idle-integration"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads((BUNDLE/"manifest.json").read_text(encoding="utf-8"))
    assert manifest["motion_manifest_sha256"] == sha(BUNDLE.parent/"manifest.json")
    assert manifest["blend_sha256"] == sha(BUNDLE/"g01-idle-transitions.blend")
    assert len(manifest["idle"]) == 30
    assert len(manifest["start"]) == 4 and len(manifest["stops"]) == 12
    assert len(manifest["walk"]) == 12
    startup = manifest["start_wrist_offsets"]
    assert all(abs(startup[1][side][1] - startup[0][side][1]) > .004 for side in ("L", "R"))
    entries = manifest["idle"] + manifest["walk"] + manifest["start"][1:]
    for stop in manifest["stops"]:
        assert len(stop) == 4
        entries.extend(stop[1:])
    for frame in entries:
        path = BUNDLE/frame["file"]
        assert sha(path) == frame["sha256"], path
        with Image.open(path) as png:
            assert png.mode == "RGBA" and png.size == (416, 416)
            assert png.getchannel("A").getextrema() == (0, 255)
    review = BUNDLE/"review"
    review.mkdir(exist_ok=True)
    result = {"verified_rgba_frames": len(entries),
              "engine": package_engine_capture(args.capture, review)}
    (review/"checks.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Refined idle verified: {len(entries)} RGBA frames and {len(result['engine']['checks'])} engine checks.")


if __name__ == "__main__":
    main()
