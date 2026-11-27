"""Bridge the approved idle and walk, using ACCAD motion for the arms."""

import json
import math
import sys
from pathlib import Path
from shutil import copyfile

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_workbench_structure as rig


PROJECT = Path(__file__).resolve().parents[2]
PRODUCTION = PROJECT / "output/asset-production"
IDLE_SOURCE = PRODUCTION / "g01-stock-motion-trial"
WALK_SOURCE = PRODUCTION / "g01-refined-walk-E"
ACCAD = PROJECT / "assets/references/motion/accad"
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


def arm_snapshot():
    return {side: (rig.limb(side, "Hand").head - rig.limb(side, "UpperArm").head,
                   rig.limb(side, "Hand").matrix.to_3x3()) for side in SIDES}


def accad_track(file, ranges, target_count):
    bpy.ops.import_anim.bvh(filepath=str(file), global_scale=.01, use_fps_scale=False)
    source = bpy.context.object
    action = source.animation_data.action
    tracks = []
    for first, last in ranges:
        samples = []
        for index in range(target_count+1):
            time = first + (last-first)*index/target_count
            rig.SCENE.frame_set(int(time), subframe=time%1)
            bones = source.pose.bones
            samples.append({side: -(source.matrix_world.to_3x3() @
                           (bones[f"{prefix}Hand"].head-bones[f"{prefix}Arm"].head)).y
                            for side, prefix in (("L", "Left"), ("R", "Right"))})
        tracks.extend(samples if not tracks else samples[1:])
    bpy.data.objects.remove(source, do_unlink=True)
    bpy.data.actions.remove(action)
    return tracks


def wrist_curves():
    start_file = ACCAD/"Female1_B01_StandToWalk.bvh"
    stop_files = [ACCAD/"Female1_B02_WalkToStand.bvh", ACCAD/"Female1_B02_WalkToStandT2.bvh"]
    start = accad_track(start_file, [(33, 53)], STEPS)
    walk = accad_track(start_file, [(94, 115), (115, 136)], FPS//2)
    stop = [accad_track(file, [frames], STEPS)
            for file, frames in zip(stop_files, [(112, 139), (109, 134)])]
    for side in SIDES:
        # Remove the small difference between measured contacts one stride apart.
        drift = walk[-1][side]-walk[0][side]
        for i, pose in enumerate(walk):
            pose[side] -= drift*i/FPS
        center = (max(p[side] for p in walk)+min(p[side] for p in walk))*.5
        for pose in walk:
            pose[side] = (pose[side]-center)*.65
    return start, walk, stop, {file.name: rig.sha(file) for file in (start_file, *stop_files)}


def apply_arms(idle_arms, forward, amount=1.):
    """Keep G01's shoulder width and relaxed wrists while fitting the motion path."""
    for side, sign in (("L", -1.), ("R", 1.)):
        upper, lower, hand = (rig.limb(side, part) for part in ("UpperArm", "LowerArm", "Hand"))
        neutral, rest_hand = idle_arms[side]
        reach = neutral.length*(1.-.016*amount)
        lateral = neutral.x + sign*.010*amount
        fore = forward[side]
        vertical = -math.sqrt(reach**2-lateral**2-fore**2)
        rig.solve_limb(upper, lower, hand, upper.head+Vector((lateral, fore, vertical)),
                       Vector((sign*.48, -.88, 0.)))
        hand_orientation = Matrix.Rotation(.55*(fore-neutral.y), 3, "X") @ rest_hand
        rig.set_rotation(hand, hand_orientation @ hand.bone.matrix_local.to_3x3().inverted())


def wrist_bridge(samples, index, initial, final, weight, mirrored=False):
    t = index/STEPS
    ease = t*t*(3.-2.*t)
    result = {}
    for side, other in (("L", "R"), ("R", "L")):
        source = other if mirrored else side
        source_line = (1.-t)*samples[0][source]+t*samples[-1][source]
        residual = samples[index][source]-source_line
        result[side] = (1.-ease)*initial[side]+ease*final[side]+weight*residual
    return result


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


def key_transition(original, label, old, idle, ankle_offset, starting, arms):
    samples = []
    for index in range(STEPS+1):
        pose = capture(original, index+1)
        samples.append((pose, joint_snapshot()))
    def pose_at(index):
        t = index/STEPS
        ease = t*t*(3.-2.*t)
        factor = 1.-ease if starting else ease
        if factor == 1.:
            set_pose(idle)
            return
        if factor == 0.:
            set_pose(samples[index][0])
        else:
            source, ankles = samples[index]
            set_pose(blend_pose(source, old, idle, factor))
            preserve_step_anchors(ankles, ankle_offset, factor)
        arms(index, 1.-factor)

    return rig.key_action(label, STEPS+1, pose_at, extra_joints()), samples


def extra_joints():
    keyed = {"Root", "J_Bip_C_Hips", "J_Bip_C_Spine", "J_Bip_C_Head"}
    return [b for b in rig.RIG.pose.bones if b.name not in keyed
            and not b.name.startswith(("J_Bip_L_", "J_Bip_R_"))]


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
    idle_arms = arm_snapshot()
    idle_offset = {side: idle_arms[side][0].y for side in SIDES}
    accad_start, accad_walk, accad_stops, sources = wrist_curves()
    offset = {side: idle_ankles[side]-original_ankles[side] for side in SIDES}
    rig.OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"version": 1, "fps": FPS, "motion_manifest_sha256": rig.sha(WALK_SOURCE/"manifest.json"),
                "idle": [], "walk": [], "start": [], "stops": [], "checks": {},
                "arm_motion_sources": sources}
    (rig.OUT/"loop").mkdir(exist_ok=True)
    for source in sorted((IDLE_SOURCE/"adapted-idle").glob("*.png")):
        file = f"loop/{source.name}"
        copyfile(source, rig.OUT/file)
        manifest["idle"].append({"file": file, "sha256": rig.sha(rig.OUT/file)})
    assert len(manifest["idle"]) == trial["candidate_frames"]

    original_walk = bpy.data.actions["G01_painted_walk_E"]
    walk_poses = []
    walk_ankles = []
    for index in range(FPS):
        walk_poses.append(capture(original_walk, index+1))
        walk_ankles.append(joint_snapshot())

    def pose_walk(index):
        set_pose(walk_poses[index % FPS])
        apply_arms(idle_arms, accad_walk[index])

    walk = rig.key_action("G01_Walk_ACCAD_Arms", FPS+1, pose_walk, extra_joints())
    arm_positions = []
    for index in range(FPS):
        rig.display_action(walk, index+1)
        current_arms, current_ankles = arm_snapshot(), joint_snapshot()
        assert all((current_ankles[s]-walk_ankles[index][s]).length < .0001 for s in SIDES)
        arm_positions.append({side: list(current_arms[side][0]) for side in SIDES})
        manifest["walk"].append(image(f"walk/{index:02}.png"))
    manifest["walk_wrist_offsets"] = arm_positions

    shoes = {side: rig.foot_vertices(side) for side in SIDES}
    transition_cases = [("start", bpy.data.actions["G01_painted_start_E"], True)]
    transition_cases.extend((f"stops/{s['entry_frame']:02}", bpy.data.actions[f"G01_painted_stop_E_{s['entry_frame']:02}"], False)
                            for s in base_manifest["stops"])
    for directory, action, starting in transition_cases:
        name = "G01_Idle_To_Walk" if starting else f"G01_Walk_To_Idle_{directory[-2:]}"
        phase = 0 if starting else int(directory[-2:])
        initial, final = (idle_offset, accad_walk[0]) if starting else (accad_walk[phase], idle_offset)
        source = accad_start if starting else accad_stops[int(phase >= FPS//2)]

        def arms(index, amount):
            wrists = wrist_bridge(source, index, initial, final, .45 if starting else .20,
                                  not starting and phase >= FPS//2)
            apply_arms(idle_arms, wrists, amount)

        adapted, original = key_transition(action, name, old, idle, offset, starting, arms)
        lowest = check_pose(adapted, (1+i/4 for i in range(STEPS*4+1)), shoes)
        drift = maximum_ankle_move(adapted, original, starting)
        assert lowest > -.0035, (directory, lowest)
        assert drift < .033, (directory, drift)
        rig.display_action(adapted, 5 if starting else 1)
        transition_match = joint_snapshot()
        assert all((transition_match[s]-original[STEPS if starting else 0][1][s]).length < .0001 for s in SIDES)
        transition_arms = arm_snapshot()
        assert all((transition_arms[s][0]-Vector(arm_positions[phase][s])).length < .0001 for s in SIDES)
        rig.display_action(adapted, 1 if starting else 5)
        idle_match = joint_snapshot()
        assert all((idle_match[side]-idle_ankles[side]).length < .0001 for side in SIDES)
        frames = [{}]
        for index in range(1, STEPS):
            rig.display_action(adapted, index+1)
            frames.append(image(f"{directory}/{index:02}.png"))
        if starting:
            manifest["start"] = frames
            manifest["start_wrist_offsets"] = []
            for index in range(STEPS+1):
                rig.display_action(adapted, index+1)
                wrists = arm_snapshot()
                manifest["start_wrist_offsets"].append({side: list(wrists[side][0]) for side in SIDES})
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
    print("C MOTION | 30 approved idle frames, 12 walk poses and 13 phase-matched transitions", flush=True)


if __name__ == "__main__":
    main()
