"""Render a *draft* Blender character's actions with one orthographic setup.

Example: blender -b character.blend -P tools/protagonist_sprite_render.py --
  --output output/protagonist-3d/raw --actions walk --directions left --samples 4

The produced PNG files are source poses, not final painted sprites. Camera
directions default to a model looking along -Y; --front +y supports the VRM
candidate. Both use Z up and ground at Z=0. Inspect orientations after export.
"""
import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--actions", nargs="+", default=["idle", "walk", "run"])
    parser.add_argument("--directions", nargs="+", default=["down", "right", "up", "left"])
    parser.add_argument("--samples", type=int, default=12)
    parser.add_argument("--rig", default="ProtagonistRig")
    parser.add_argument("--front", choices=["-y", "+y"], default="-y")
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--ortho-scale", type=float, default=3.5)
    parser.add_argument("--target-z", type=float, default=1.27)
    parser.add_argument("--camera-height", type=float, default=3.2)
    parser.add_argument("--camera-distance", type=float, default=7.0)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    # Blender's image writer and Python do not agree on the base of a relative
    # path on every platform. Resolve it once before writing anything.
    args.output = os.path.abspath(args.output)
    scene = bpy.context.scene
    rig = bpy.data.objects.get(args.rig)
    if not rig:
        raise RuntimeError("Missing rig: " + args.rig)
    if not rig.animation_data:
        rig.animation_data_create()
    camera_data = bpy.data.cameras.new("SpriteRenderCamera")
    camera = bpy.data.objects.new("SpriteRenderCamera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = args.ortho_scale
    scene.render.resolution_x = scene.render.resolution_y = args.size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    # Fixed world-space lighting; only the camera orbits the character.
    # Character forward is -Y; these camera positions project forward in the
    # labelled screen direction without mirroring the asymmetric hair clip.
    distance, height = args.camera_distance, args.camera_height
    sign = -1 if args.front == "-y" else 1
    positions = {"down": (0, sign * distance, height), "right": (sign * distance, 0, height),
                 "up": (0, -sign * distance, height), "left": (-sign * distance, 0, height)}
    target = Vector((0, 0, args.target_z))
    periods = {"idle": 48.0, "walk": 24.0, "run": 18.0}
    manifest = {"status": "raw_3d_draft_not_final", "fps": 24,
                "canvas": [args.size, args.size], "camera": {"type": "ORTHO",
                "scale": args.ortho_scale, "target": list(target)}, "frames": []}
    os.makedirs(args.output, exist_ok=True)
    for action_name in args.actions:
        action = bpy.data.actions.get(action_name)
        if action is None:
            raise RuntimeError("Missing action " + action_name)
        rig.animation_data.action = action
        if hasattr(action, "slots") and len(action.slots) == 1:
            rig.animation_data.action_slot = action.slots[0]
        for direction in args.directions:
            camera.location = positions[direction]
            camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
            folder = os.path.join(args.output, action_name, direction)
            os.makedirs(folder, exist_ok=True)
            for i in range(args.samples):
                source_frame = 1 + periods[action_name] * i / args.samples
                scene.frame_set(math.floor(source_frame), subframe=source_frame % 1)
                scene.render.filepath = os.path.join(folder, f"{i:03}.png")
                bpy.ops.render.render(write_still=True)
                manifest["frames"].append({"action": action_name, "direction": direction,
                    "index": i, "source_frame": source_frame,
                    "seconds": periods[action_name] / 24 / args.samples,
                    "file": os.path.relpath(scene.render.filepath, args.output).replace("\\", "/")})
    with open(os.path.join(args.output, "raw_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
