"""Re-key the C preview's transitions between the accepted idle and the original walk."""

import json
import math
import sys
from pathlib import Path
from shutil import copyfile

import bpy
from mathutils import Quaternion

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_workbench_structure as rig


PROJECT = Path(__file__).resolve().parents[2]
PRODUCTION = PROJECT / "output/asset-production"
IDLE_SOURCE = PRODUCTION / "g01-stock-motion-trial"
WALK_SOURCE = PRODUCTION / "g01-refined-walk-E"
FPS = 12
STEPS = 4
SIDES = ("L", "R")


def capture(action, frame):
    rig.RIG.animation_data.action = None
    rig.reset()
    rig.display_action(action, frame)
    return {b.name: (b.location.copy(), b.matrix_basis.to_quaternion()) for b in rig.RIG.pose.bones}


def joint_snapshot():
    return {side: rig.limb(side, "Foot").head.copy() for side in SIDES}


def set_pose(pose):
    for name, (position, rotation) in pose.items():
        bone = rig.RIG.pose.bones[name]
        bone.location = position
        bone.rotation_quaternion = rotation
    rig.update()


def blend_pose(source, old, new, factor):
    return {name: (position + factor*(new[name][0]-old[name][0]),
                   rotation @ Quaternion().slerp(old[name][1].inverted() @ new[name][1], factor))
            for name, (position, rotation) in source.items()}


def preserve_step_anchors(ankles, offset, weight):
    for side in SIDES:
        thigh, knee, foot = [rig.limb(side, key) for key in ("UpperLeg", "LowerLeg", "Foot")]
        target = ankles[side]+weight*offset[side]
        rotation = foot.matrix.to_3x3() @ foot.bone.matrix_local.to_3x3().inverted()
        axis = (target-thigh.head).normalized()
        bend = knee.head-thigh.head
        pole = bend - axis*bend.dot(axis)
        if pole.length < .001:
            pole = rig.FRONT
        rig.solve_limb(thigh, knee, foot, target, pole)
        rig.set_rotation(foot, rotation)


def image(file):
    target = rig.OUT/file
    target.parent.mkdir(parents=True, exist_ok=True)
    rig.SCENE.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)
    return {"file": file, "sha256": rig.sha(target)}


def key_transition(original, label, old, idle, ankle_offset, starting):
    samples = []
    for index in range(STEPS+1):
        pose = capture(original, index+1)
        samples.append((pose, joint_snapshot()))
    keyed = {"Root", "J_Bip_C_Hips", "J_Bip_C_Spine", "J_Bip_C_Head"}
    extras = [b for b in rig.RIG.pose.bones if b.name not in keyed
              and not b.name.startswith(("J_Bip_L_", "J_Bip_R_"))]

    def pose_at(index):
        t = index/STEPS
        ease = t*t*(3.-2.*t)
        factor = 1.-ease if starting else ease
        if factor == 1.:
            set_pose(idle)
        elif factor == 0.:
            set_pose(samples[index][0])
        else:
            source, ankles = samples[index]
            set_pose(blend_pose(source, old, idle, factor))
            preserve_step_anchors(ankles, ankle_offset, factor)

    return rig.key_action(label, STEPS+1, pose_at, extras), samples


def check_pose(action, frames, shoes):
    lowest = math.inf
    for position in frames:
        rig.display_action(action, position)
        mesh = rig.BODY.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        lowest = min(lowest, min(mesh.vertices[i].co.z for ids in shoes.values() for i in ids))
    return lowest


def maximum_ankle_move(action, original, starting):
    values = []
    for index in range(STEPS+1):
        if (starting and index == 0) or (not starting and index == STEPS):
            continue
        rig.display_action(action, index+1)
        for side, ankle in joint_snapshot().items():
            values.append((ankle-original[index][1][side]).length)
    return max(values)


def main():
    old_action = bpy.data.actions["G01_painted_stand_E"]
    idle_action = bpy.data.actions["G01_Idle_Relaxed_Adapted"]
    base_manifest = json.loads((WALK_SOURCE/"manifest.json").read_text(encoding="utf-8"))
    trial = json.loads((IDLE_SOURCE/"report.json").read_text(encoding="utf-8"))
    assert rig.sha(bpy.data.filepath) == trial["blend_sha256"]
    old = capture(old_action, 1)
    original_ankles = joint_snapshot()
    idle = capture(idle_action, 1)
    idle_ankles = joint_snapshot()
    offset = {side: idle_ankles[side]-original_ankles[side] for side in SIDES}
    rig.OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"version": 1, "fps": FPS, "motion_manifest_sha256": rig.sha(WALK_SOURCE/"manifest.json"),
                "idle": [], "start": [], "stops": [], "checks": {}}
    (rig.OUT/"loop").mkdir(exist_ok=True)
    for source in sorted((IDLE_SOURCE/"adapted-idle").glob("*.png")):
        file = f"loop/{source.name}"
        copyfile(source, rig.OUT/file)
        manifest["idle"].append({"file": file, "sha256": rig.sha(rig.OUT/file)})
    assert len(manifest["idle"]) == trial["candidate_frames"]

    shoes = {side: rig.foot_vertices(side) for side in SIDES}
    transition_cases = [("start", bpy.data.actions["G01_painted_start_E"], True)]
    transition_cases.extend((f"stops/{s['entry_frame']:02}", bpy.data.actions[f"G01_painted_stop_E_{s['entry_frame']:02}"], False)
                            for s in base_manifest["stops"])
    for directory, action, starting in transition_cases:
        name = "G01_Idle_To_Walk" if starting else f"G01_Walk_To_Idle_{directory[-2:]}"
        adapted, original = key_transition(action, name, old, idle, offset, starting)
        lowest = check_pose(adapted, (1+i/4 for i in range(STEPS*4+1)), shoes)
        drift = maximum_ankle_move(adapted, original, starting)
        assert lowest > -.0035, (directory, lowest)
        assert drift < .033, (directory, drift)
        rig.display_action(adapted, 5 if starting else 1)
        transition_match = joint_snapshot()
        assert all((transition_match[s]-original[STEPS if starting else 0][1][s]).length < .0001 for s in SIDES)
        rig.display_action(adapted, 1 if starting else 5)
        idle_match = joint_snapshot()
        assert all((idle_match[side]-idle_ankles[side]).length < .0001 for side in SIDES)
        frames = [{}]
        for index in range(1, STEPS):
            rig.display_action(adapted, index+1)
            frames.append(image(f"{directory}/{index:02}.png"))
        if starting:
            manifest["start"] = frames
        else:
            manifest["stops"].append(frames)
        manifest["checks"][directory] = {"minimum_sole_world": lowest, "max_interior_ankle_change_world": drift}

    rig.display_action(idle_action, 1)
    rig.SCENE.frame_start, rig.SCENE.frame_end = 1, len(manifest["idle"])
    rig.SCENE.render.filepath = "//loop/"
    bpy.context.preferences.filepaths.save_version = 0
    blend = rig.OUT/"g01-idle-transitions.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    manifest["blend_sha256"] = rig.sha(blend)
    (rig.OUT/"manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("C IDLE | 30 idle frames and 13 phase-matched transition Actions", flush=True)


if __name__ == "__main__":
    main()
