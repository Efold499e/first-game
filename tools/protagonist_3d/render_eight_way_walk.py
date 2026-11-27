"""Render all seven new G01 views from the approved Blender pose source."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from connect_refined_idle import WALK_SOURCE, image, rig


DIRECTIONS = {"S": 2, "SE": 1, "E": 0, "NE": -1, "N": -2, "NW": -3, "W": 4, "SW": 3}


def configure_view(camera, east_view, lights, original_far, all_limbs, turn):
    rotation = Matrix.Rotation(turn, 4, "Z")
    camera.matrix_world = rotation @ east_view
    for light, transform in lights:
        light.matrix_world = rotation @ transform
    lateral = math.cos(turn)
    far = rig.BODY.data.attributes["G01_far_limb"]
    strength = abs(lateral)
    for data, old, total in zip(far.data, original_far, all_limbs, strict=True):
        data.value = strength*(old if lateral > 0 else max(0., total-old))
    rig.BODY.data.update()
    rig.update()


def clip_jobs(motion):
    yield "G01_Idle_Relaxed_Adapted", motion["idle"], 0
    yield "G01_Walk_ACCAD_Arms", motion["walk"], 0
    yield "G01_Idle_To_Walk", motion["start"], 1
    for index, stop in enumerate(motion["stops"]):
        yield f"G01_Walk_To_Idle_{index:02}", stop, 1


def prepare_action(name):
    # The idle doesn't key the follow-through bones used by the walk and stops.
    rig.RIG.animation_data.action = None
    rig.reset()
    return bpy.data.actions[name]


def main():
    source = WALK_SOURCE/"idle-integration/manifest.json"
    motion = json.loads(source.read_text(encoding="utf-8"))
    assert rig.sha(bpy.data.filepath) == motion["blend_sha256"]
    base = json.loads((WALK_SOURCE/"manifest.json").read_text(encoding="utf-8"))
    camera = rig.SCENE.camera
    rig.SIZE = base["camera"]["canvas"][0]
    root = base["camera"]["ground_root_pixel"]
    east_view = camera.matrix_world.copy()
    lights = [(o, o.matrix_world.copy()) for o in rig.SCENE.objects if o.type == "LIGHT"]
    # Read both attributes before writing either. Blender may relocate attribute
    # data when the mesh is updated.
    old = [v.value for v in rig.BODY.data.attributes["G01_far_limb"].data]
    limbs = [v.value for v in rig.BODY.data.attributes["G01_limb_weight"].data]
    rig.SCENE.render.resolution_percentage = 62
    report = {"version": 1, "resolution": rig.SIZE*62//100, "source_sha256": rig.sha(source),
              "directions": {}, "source_camera": base["camera"]}
    manifest = rig.OUT/"manifest.json"
    idle_only = "--idle-only" in sys.argv[sys.argv.index("--")+2:]
    if idle_only:
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        assert all(previous[key] == report[key] for key in ("version", "resolution", "source_sha256"))
        report = previous
    for heading, steps in DIRECTIONS.items():
        if heading == "E":
            continue
        turn = steps*math.pi/4
        configure_view(camera, east_view, lights, old, limbs, turn)
        assert math.dist(rig.pixel(camera, Vector()), root) < .001
        projection = [a-b for a, b in zip(rig.pixel(camera, rig.FRONT), root, strict=True)]
        assert abs(projection[0]-steps_to_x(steps)*rig.SIZE/camera.data.ortho_scale) < .001
        node = (report["directions"][heading] if idle_only else
                {"yaw_degrees": steps*45, "forward_pixels": projection, "frames": {}})
        for action_name, frames, start in clip_jobs(motion):
            if idle_only and frames is not motion["idle"]:
                continue
            action = prepare_action(action_name)
            for index in range(start, len(frames)):
                file = frames[index]["file"]
                rig.display_action(action, index+1)
                rendered = image(f"{heading}/{file}")
                node["frames"][file] = rendered["sha256"]
        assert len(node["frames"]) == 81
        report["directions"][heading] = node
        print(f"G01 {heading} | {'30 idle' if idle_only else '81'} rendered poses", flush=True)
    manifest.write_text(json.dumps(report, indent=2), encoding="utf-8")


def steps_to_x(steps):
    return math.cos(steps*math.pi/4)


if __name__ == "__main__":
    main()
