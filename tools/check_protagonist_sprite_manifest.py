"""Check sprite bundle structure; output never substitutes for visual QA."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    canvas = tuple(manifest["canvas"])
    issues, report = [], []
    anchor = manifest["anchor"]
    if not (0 <= anchor[0] < canvas[0] and 0 <= anchor[1] < canvas[1]):
        issues.append("common anchor is outside the canvas")
    for action in ("idle", "walk", "run"):
        for direction in ("down", "right", "up", "left"):
            entries = manifest.get("animations", {}).get(action, {}).get(direction, [])
            if not entries:
                issues.append(f"missing {action}/{direction}")
                continue
            hashes = []
            for index, entry in enumerate(entries):
                path = args.manifest.parent / entry["file"]
                label = f"{action}/{direction}/{index}"
                try:
                    with Image.open(path) as image:
                        image.load()
                        if image.size != canvas:
                            issues.append(f"{label}: wrong canvas {image.size}")
                        if "A" not in image.getbands():
                            issues.append(f"{label}: missing alpha channel")
                        else:
                            alpha = image.getchannel("A")
                            bounds = alpha.getbbox()
                            if not bounds:
                                issues.append(f"{label}: empty image")
                            elif bounds[0] == 0 or bounds[1] == 0 or bounds[2] == canvas[0] or bounds[3] == canvas[1]:
                                issues.append(f"{label}: touches canvas edge; inspect possible clipping")
                            if alpha.getextrema()[0] != 0:
                                issues.append(f"{label}: no fully transparent pixels")
                        hashes.append(hashlib.sha256(image.tobytes()).hexdigest())
                except (OSError, ValueError) as exc:
                    issues.append(f"{label}: cannot decode {path}: {exc}")
                if not isinstance(entry.get("seconds"), (int, float)) or entry["seconds"] <= 0:
                    issues.append(f"{label}: invalid duration")
            report.append({"action": action, "direction": direction, "frames": len(entries),
                           "unique_pixel_arrays": len(set(hashes)),
                           "duration_s": round(sum(float(e.get("seconds", 0)) for e in entries), 4)})
    print(json.dumps({"sequences": report, "issues": issues,
                      "note": "Pixel checks do not establish visual or movement quality."},
                     ensure_ascii=False, indent=2))
    raise SystemExit(1 if issues else 0)


if __name__ == "__main__":
    main()
