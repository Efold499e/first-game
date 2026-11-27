"""Bake G01 and the workbench bicycle together so visible contacts share depth."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from connect_refined_idle import WALK_SOURCE, capture, extra_joints, image, rig, set_pose
from g01_skirt_clearance import SkirtClearance
from render_eight_way_walk import DIRECTIONS, configure_view, prepare_action


SIDES = ("L", "R")
RIDE_COUNT = 12
TRANSITION_STEPS = 8


def eased(t):
    t = min(1., max(0., t))
    return t*t*(3.-2.*t)


def joints():
    return {kind: {s: rig.limb(s, kind).head.copy() for s in SIDES} for kind in ("Foot", "Hand")}


def mount_pose(t, side, standing, seated, idle_joints, bike_joints, offset):
    if t >= 1.:
        set_pose(seated)
        return
    if t <= 0.:
        set_pose(standing)
        root = rig.RIG.pose.bones["Root"]
        rig.set_rotation(root, rig.IDENTITY, root.bone.head_local+offset)
        return
    toward_seat = eased((t-.14)/.69)
    upper_t = eased(t/.76)
    pose = {name: (p.lerp(seated[name][0], toward_seat), q.slerp(seated[name][1], upper_t))
            for name, (p, q) in standing.items()}
    set_pose(pose)
    root = rig.RIG.pose.bones["Root"]
    # Shift onto the supporting foot, lift to clear the step-through path,
    # then lower the pelvis onto the saddle as the second foot finds its pedal.
    root_offset = offset*(1.-toward_seat) + Vector((0., .14*math.sin(math.pi*t),
                                                  .20*math.sin(math.pi*t)**2))
    rig.set_rotation(root, rig.IDENTITY, root.bone.head_local+root_offset)
    crossing = "L" if side == "left" else "R"
    for s, sign in (("L", -1.), ("R", 1.)):
        old_foot = idle_joints["Foot"][s]+offset
        pedal = bike_joints["Foot"][s]
        upper, knee, foot = (rig.limb(s, k) for k in ("UpperLeg", "LowerLeg", "Foot"))
        relative = foot.matrix.to_3x3() @ foot.bone.matrix_local.to_3x3().inverted()
        if s == crossing:
            lift = eased((t-.10)/.44)
            land = eased((t-.54)/.29)
            high = Vector((sign*.09, .15, 1.04))
            foot_target = old_foot.lerp(high, lift).lerp(pedal, land)
        else:
            step = eased((t-.57)/.39)
            foot_target = old_foot.lerp(pedal, step)
            foot_target.z += .115*math.sin(math.pi*step)**2
        rig.solve_limb(upper, knee, foot, foot_target, Vector((sign*.31, 1., 0.)))
        rig.set_rotation(foot, relative)

        upper, elbow, hand = (rig.limb(s, k) for k in ("UpperArm", "LowerArm", "Hand"))
        relative = hand.matrix.to_3x3() @ hand.bone.matrix_local.to_3x3().inverted()
        reach = eased((t-.04)/(.54 if s == crossing else .66))
        wrist = (idle_joints["Hand"][s]+offset).lerp(bike_joints["Hand"][s], reach)
        rig.solve_limb(upper, elbow, hand, wrist, Vector((sign*.46, -.50, -.35)))
        rig.set_rotation(hand, relative)


def main():
    args = sys.argv[sys.argv.index("--")+2:]
    geo = Path(args[0]).resolve()
    geometry = json.loads(geo.read_text(encoding="utf-8"))
    scene = rig.SCENE
    camera = scene.camera
    view = camera.matrix_world.copy()
    lights = [(o, o.matrix_world.copy()) for o in scene.objects if o.type == "LIGHT"]
    original_far = [v.value for v in rig.BODY.data.attributes["G01_far_limb"].data]
    limbs = [v.value for v in rig.BODY.data.attributes["G01_limb_weight"].data]
    source = WALK_SOURCE/"idle-integration/manifest.json"
    motion = json.loads(source.read_text(encoding="utf-8"))
    assert rig.sha(bpy.data.filepath) == motion["blend_sha256"]
    assert len(geometry["phases"]) == RIDE_COUNT
    bikes = [rig.build_bike(phase) for phase in geometry["phases"]]
    clearance = SkirtClearance()
    shoes = {side: rig.foot_vertices(side) for side in SIDES}
    idle = capture(bpy.data.actions["G01_Idle_Relaxed_Adapted"], 1)
    idle_joints = joints()
    audits = []
    targets = []

    def ride_key(index):
        phase = geometry["phases"][index % RIDE_COUNT]
        actual, target = rig.ride_pose(phase)
        errors = {name: (actual[name]-point).length for name, point in target.items()}
        mesh_errors = {name: pair[1] for name, pair in rig.mesh_contacts(target, shoes).items()}
        assert max(mesh_errors.values()) < .008, (index, mesh_errors)
        targets.append(joints())
        audits.append({"marker_gap": errors, "mesh_to_marker": mesh_errors})

    extras = extra_joints()
    ride = rig.key_action("G01_Bicycle_Pedal", RIDE_COUNT+1, ride_key, extras)
    seated = capture(ride, 1)
    climbs = {}
    for side in ("left", "right"):
        stand = rig.godot_bike_to_blender(geometry["phases"][0]["anchors"][f"mount_{side}"])
        climbs[side] = rig.key_action(f"G01_Bicycle_Mount_{side}", TRANSITION_STEPS+1,
                                      lambda i: mount_pose(i/TRANSITION_STEPS, side, idle, seated,
                                                           idle_joints, targets[0], stand), extras)
    bundles = {"version": 1, "mount_steps": TRANSITION_STEPS, "ride_frames": RIDE_COUNT,
               "geometry_sha256": rig.sha(geo), "source_sha256": rig.sha(source),
               "audit": audits[:-1], "cloth": {}, "directions": {}}
    # The combined vehicle needs a wider shared camera canvas than the walk.
    camera.data.ortho_scale = 3.45
    rig.SIZE = scene.render.resolution_x
    bundles["camera"] = {"canvas": [rig.SIZE, rig.SIZE],
                         "ground_root_pixel": rig.pixel(camera, Vector()),
                         "vertical_span_world": camera.data.ortho_scale}
    scene.render.resolution_percentage = 75
    scene.eevee.taa_render_samples = 16
    headings = ("E",) if "--sample" in args else DIRECTIONS
    for heading in headings:
        configure_view(camera, view, lights, original_far, limbs, DIRECTIONS[heading]*math.pi/4)
        files = {}
        for clip, action, count in (("ride", ride, RIDE_COUNT),
                                    *((side, action, TRANSITION_STEPS) for side, action in climbs.items())):
            prepare_action(action.name)
            for index in range(count):
                which = index if clip == "ride" else 0
                for group_index, objects in enumerate(bikes):
                    for ob in objects:
                        ob.hide_render = which != group_index
                rig.display_action(action, index+1)
                audit = clearance.prepare()
                assert audit["after"] == 0, (heading, clip, index, audit)
                file = f"{clip}/{index:02}.png"
                if not bundles["directions"]:
                    bundles["cloth"][file] = audit
                files[file] = image(f"{heading}/{file}")["sha256"]
        bundles["directions"][heading] = files
        print(f"G01 bicycle {heading}: {len(files)} frames", flush=True)
    if "--sample" not in args:
        configure_view(camera, view, lights, original_far, limbs, 0.)
        for group_index, objects in enumerate(bikes):
            for ob in objects:
                ob.hide_render = group_index != 0
                ob.hide_set(group_index != 0)
        rig.display_action(ride, 1)
        clearance.ob.hide_render = True
        clearance.ob.hide_set(True)
        rig.BODY.hide_render = False
        scene.frame_start, scene.frame_end = 1, RIDE_COUNT
        scene.render.filepath = "//"
        bpy.context.preferences.filepaths.save_version = 0
        blend = rig.OUT/"g01-bicycle-actions.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
        bundles["actions_sha256"] = rig.sha(blend)
    (rig.OUT/"manifest.json").write_text(json.dumps(bundles, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
