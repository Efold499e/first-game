"""Export the moving-skirt corrections as an overlay on the eight-way walk."""

import json
import math
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from connect_refined_idle import WALK_SOURCE, image, rig
from g01_skirt_clearance import SkirtClearance
from render_eight_way_walk import DIRECTIONS, clip_jobs, configure_view, prepare_action


def main():
    source = WALK_SOURCE/"idle-integration/manifest.json"
    motion = json.loads(source.read_text(encoding="utf-8"))
    assert rig.sha(bpy.data.filepath) == motion["blend_sha256"]
    camera = rig.SCENE.camera
    east_view = camera.matrix_world.copy()
    lights = [(o, o.matrix_world.copy()) for o in rig.SCENE.objects if o.type == "LIGHT"]
    original_far = [v.value for v in rig.BODY.data.attributes["G01_far_limb"].data]
    limbs = [v.value for v in rig.BODY.data.attributes["G01_limb_weight"].data]
    clearance = SkirtClearance()
    report = {"version": 1, "source_sha256": rig.sha(source), "directions": {}, "checks": {}}
    headings = ["E", *[name for name in DIRECTIONS if name != "E"]]
    for heading in headings:
        configure_view(camera, east_view, lights, original_far, limbs, DIRECTIONS[heading]*math.pi/4)
        rig.SCENE.render.resolution_percentage = 100 if heading == "E" else 62
        frames = {}
        for name, clip, first in clip_jobs(motion):
            if name == "G01_Idle_Relaxed_Adapted":
                continue
            action = prepare_action(name)
            for index in range(first, len(clip)):
                file = clip[index]["file"]
                if heading != "E" and not report["checks"][file]["before"]:
                    continue
                rig.display_action(action, index+1)
                audit = clearance.prepare()
                assert audit["after"] == 0, (heading, file, audit)
                if heading == "E":
                    report["checks"][file] = audit
                if audit["before"]:
                    frames[file] = image(f"{heading}/{file}")["sha256"]
        report["directions"][heading] = frames
        print(f"G01 clearance {heading} | {len(frames)} repaired frames", flush=True)
    (rig.OUT/"manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
