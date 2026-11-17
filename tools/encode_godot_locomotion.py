"""Encode Godot's numbered capture PNGs into normal and quarter-speed videos.

This only packages scripted captures. It does not review motion, establish
shoe contacts, or constitute a human playtest. The PNGs are retained.
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True,
                        help="Directory with down/left/right/up subdirectories")
    parser.add_argument("--manifest", type=Path, required=True,
                        help="Exact sprite manifest used during capture")
    parser.add_argument("--output", type=Path, required=True,
                        help="New video output directory")
    parser.add_argument("--fps", type=int, default=60, help="Capture input FPS (default 60)")
    parser.add_argument("--slow-factor", type=int, default=4, help="Slow-motion factor (default 4)")
    parser.add_argument("--directions", nargs="+", choices=("down", "left", "right", "up"),
                        default=["down", "left", "right", "up"], help="Captured directions; default all four")
    args = parser.parse_args()
    if args.fps <= 0 or args.slow_factor <= 0 or args.fps % args.slow_factor:
        parser.error("fps must be positive and divisible by slow-factor")
    if not args.manifest.is_file():
        parser.error("manifest does not exist")
    capture_source = args.capture / "capture_source.json"
    if not capture_source.is_file():
        parser.error("capture_source.json is missing; use the current Godot capture scripts")
    source = json.loads(capture_source.read_text(encoding="utf-8"))
    if source.get("manifest_sha256") != digest(args.manifest):
        parser.error("manifest differs from the version loaded during capture")
    if not source.get("frames"):
        parser.error("capture source record contains no image frames")
    expected_samples = source.get("expected_samples_per_direction")
    if not isinstance(expected_samples, int) or expected_samples <= 0:
        parser.error("capture source record lacks a valid expected sample count")
    for frame in source["frames"]:
        path = Path(frame["path"])
        if not path.is_file() or digest(path) != frame["sha256"]:
            parser.error(f"source image differs from the version loaded during capture: {path}")
    if args.output.resolve() == args.capture.resolve():
        parser.error("output must not be the capture directory")
    if args.output.exists() and any(args.output.iterdir()):
        parser.error("output directory must be new or empty")

    directions = args.directions
    if len(set(directions)) != len(directions):
        parser.error("directions must not repeat")
    inventory = {}
    for direction in directions:
        folder = args.capture / direction
        telemetry = folder / "telemetry.csv"
        pngs = list(folder.glob("frame-*.png"))
        expected = {folder / f"frame-{i:03}.png" for i in range(len(pngs))}
        if not telemetry.is_file() or not pngs or set(pngs) != expected:
            parser.error(f"missing CSV, empty frames, or noncontiguous frame numbering: {folder}")
        if len(pngs) != expected_samples:
            parser.error(f"capture incomplete: expected {expected_samples} frames in {folder}")
        with telemetry.open(newline="", encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        if len(rows) != len(pngs) or [int(row["sample"]) for row in rows] != list(range(len(pngs))):
            parser.error(f"telemetry rows do not match frame numbers: {folder}")
        sequence_hash = hashlib.sha256()
        for i in range(len(pngs)):
            path = folder / f"frame-{i:03}.png"
            sequence_hash.update(path.name.encode("utf-8"))
            sequence_hash.update(bytes.fromhex(digest(path)))
        inventory[direction] = {"frames": len(pngs), "sequence_sha256": sequence_hash.hexdigest(),
                                "telemetry_sha256": digest(telemetry)}

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    version = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True, check=True).stdout.splitlines()[0]
    args.output.mkdir(parents=True, exist_ok=True)
    videos = []
    for direction in directions:
        for label, fps in (("normal", args.fps), ("slow", args.fps // args.slow_factor)):
            output = args.output / f"{direction}-{label}.mp4"
            command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-n", "-framerate", str(fps),
                       "-start_number", "0", "-i", str(args.capture / direction / "frame-%03d.png"),
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                       "-movflags", "+faststart", str(output)]
            subprocess.run(command, check=True)
            decoded_frames, seconds = imageio_ffmpeg.count_frames_and_secs(str(output))
            if decoded_frames != inventory[direction]["frames"]:
                raise RuntimeError(f"encoded frame count does not match input: {output}")
            videos.append({"direction": direction, "speed": label, "fps": fps,
                           "file": output.name, "frames": decoded_frames,
                           "seconds": seconds, "sha256": digest(output)})
    report = {"status": "scripted_capture_not_human_playtest", "manifest": str(args.manifest.resolve()),
              "manifest_sha256": digest(args.manifest), "capture": str(args.capture.resolve()),
              "capture_source_sha256": digest(capture_source),
              "capture_kind": source.get("capture_kind", "unknown"),
              "directions": directions,
              "capture_fps": args.fps, "slow_factor": args.slow_factor,
              "ffmpeg": version, "inputs": inventory, "videos": videos,
              "note": "Videos require visual review at normal and slow speed; no conclusion is implied."}
    (args.output / "capture_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Encoded and counted {len(videos)} videos; visual review and human play are not claimed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
