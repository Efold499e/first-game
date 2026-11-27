"""Compare stock locomotion and a grounded idle on the existing G01 model."""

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
CURRENT_STAND = PROJECT / "output/asset-production/g01-refined-walk-E/stand.png"
SOURCES = {
    "Idle_relaxed": "assets/references/motion/kinemiq/Idle_relaxed.fbx",
    "Walk_forwards": "assets/references/motion/walk_forwards_kinemiq_cc0.fbx",
    "Walk_formal": "assets/references/motion/kinemiq/Walk_formal.fbx",
}
SIDES = ("L", "R")
FPS = 12
IDLE_FRAMES = 30
TORSO = ("Hips", "Spine", "Chest", "UpperChest", "Neck", "Head")


def retarget_clip(clip, source_path):
    rig.RIG.animation_data.action = None
    rig.reset()
    originals = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(source_path))
    imported = set(bpy.data.objects)-originals
    source = next(obj for obj in imported if obj.type == "ARMATURE")
    original = source.animation_data.action
    settings = rig.SCENE.bp_retarget
    settings.source, settings.target, settings.action = source, rig.RIG, original
    settings.root_motion = "IN_PLACE"
    settings.clamp_feet = True
    settings.forearm_twist = .20
    settings.overwrite = False
    settings.name_template = f"Stock_{clip}"
    detected = [settings.detected_source, settings.detected_target]
    assert bpy.ops.bpr.retarget() == {"FINISHED"}, settings.last_report
    result = rig.RIG.animation_data.action
    source_fps = rig.SCENE.render.fps
    info = {"source": str(source_path.relative_to(PROJECT)), "sha256": rig.sha(source_path),
            "source_fps": source_fps, "source_bake_range": list(result.frame_range),
            "source_rig": detected[0], "target_rig": detected[1], "retarget_report": settings.last_report}
    origin = result.frame_range[0]
    for layer in result.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.co.x = 1+(key.co.x-origin)*FPS/source_fps
                        key.handle_left.x = 1+(key.handle_left.x-origin)*FPS/source_fps
                        key.handle_right.x = 1+(key.handle_right.x-origin)*FPS/source_fps
                    curve.update()
    result.frame_start, result.frame_end = result.curve_frame_range
    info["baked_frame_range"] = list(result.frame_range)
    settings.source = None
    for obj in imported:
        bpy.data.objects.remove(obj, do_unlink=True)
    if original.users == 0:
        bpy.data.actions.remove(original)
    return result, info


def shoe_vertices():
    return {side: rig.foot_vertices(side) for side in SIDES}


def clip_contacts(action, shoes, sample_count):
    rig.RIG.animation_data.action = None
    rig.reset()
    start, end = action.frame_range
    data = {side: [] for side in SIDES}
    for index in range(sample_count):
        rig.display_action(action, start+(end-start)*index/(sample_count-1))
        mesh = rig.BODY.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        for side in SIDES:
            foot = rig.limb(side, "Foot").head.copy()
            data[side].append((foot, min(mesh.vertices[i].co.z for i in shoes[side])))
    return {side: {"sole_min_world": min(z for _, z in values),
                   "sole_max_world": max(z for _, z in values),
                   "ankle_range_world": [max(p[j] for p, _ in values)-min(p[j] for p, _ in values) for j in range(3)],
                   "first_ankle_world": list(values[0][0])}
            for side, values in data.items()}


def render_clip(action, name, count):
    rig.RIG.animation_data.action = None
    rig.reset()
    start, end = action.frame_range
    folder = rig.OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        rig.display_action(action, start+(end-start)*i/count)
        rig.SCENE.render.filepath = str(folder/f"{i:02}.png")
        bpy.ops.render.render(write_still=True)


def sample_stock_idle(source):
    rig.RIG.animation_data.action = None
    rig.reset()
    first, last = source.frame_range
    torso = [name for name in TORSO if f"J_Bip_C_{name}" in rig.RIG.pose.bones]
    rig.display_action(source, first)
    rest_rotations = {name: rig.center_bone(name).matrix_basis.to_quaternion() for name in torso}
    rest_z = rig.center_bone("Hips").head.z
    timing = []
    for index in range(IDLE_FRAMES+1):
        p = index/IDLE_FRAMES
        rig.display_action(source, first+(last-first)*p)
        rotation = {name: rest_rotations[name].inverted() @ rig.center_bone(name).matrix_basis.to_quaternion()
                    for name in torso}
        timing.append((rotation, rig.center_bone("Hips").head.z-rest_z))
    # Remove only the measured endpoint mismatch, preserving the interior rhythm.
    tail_rotations, tail_z = timing[-1]
    for index, (rotations, z) in enumerate(timing):
        t = index/IDLE_FRAMES
        rotations = {name: rot @ Quaternion().slerp(tail_rotations[name].inverted(), t)
                     for name, rot in rotations.items()}
        timing[index] = (rotations, z-t*tail_z)
    return timing


def adapted_idle(source, shoes):
    timing = sample_stock_idle(source)
    sole_offsets = {side: [rig.BODY.data.vertices[i].co-rig.limb(side, "Foot").bone.head_local
                           for i in indices] for side, indices in shoes.items()}

    def pose(index):
        rotations, breathing = timing[index]
        hips = rig.center_bone("Hips")
        lift = min(.008, max(-.008, breathing*.55))
        rig.set_rotation(hips, rig.IDENTITY, hips.bone.head_local+rig.UP*(-.014+lift))
        for name in ("Spine", "Chest", "UpperChest", "Neck", "Head"):
            if name in rotations:
                rig.center_bone(name).rotation_quaternion = Quaternion().slerp(rotations[name], .50)
        rig.update()
        for side, sign, stagger in (("L", -1., .026), ("R", 1., -.018)):
            thigh, shin, foot = [rig.limb(side, key) for key in ("UpperLeg", "LowerLeg", "Foot")]
            sole = min(p.z for p in sole_offsets[side]) + foot.bone.head_local.z
            ankle = foot.bone.head_local + Vector((sign*.008, stagger, .0015-sole))
            rig.solve_limb(thigh, shin, foot, ankle, rig.FRONT+Vector((sign*.10, 0., 0.)))
            rig.set_rotation(foot, Matrix.Rotation(-sign*.075, 3, "Z"))

            upper, lower, hand = [rig.limb(side, key) for key in ("UpperArm", "LowerArm", "Hand")]
            upper_len = (lower.bone.head_local-upper.bone.head_local).length
            lower_len = (hand.bone.head_local-lower.bone.head_local).length
            reach = (upper_len+lower_len)*.982
            lateral = max(.032, .214-abs(upper.head.x))
            fore = .005 if side == "L" else -.023
            wrist = upper.head + Vector((sign*lateral, fore, -math.sqrt(reach**2-lateral**2-fore**2)))
            rig.solve_limb(upper, lower, hand, wrist, Vector((sign*.48, -.88, 0.)))
            rig.set_rotation(hand, Matrix.Rotation(sign*.89, 3, "Y") @ Matrix.Rotation(-.035, 3, "X"))

    torso_keys = [rig.center_bone(name) for name in ("Chest", "UpperChest", "Neck")
                  if f"J_Bip_C_{name}" in rig.RIG.pose.bones]
    return rig.key_action("G01_Idle_Relaxed_Adapted", IDLE_FRAMES+1, pose, torso_keys)


def main():
    addon_dir = Path(sys.argv[sys.argv.index("--")+2]).resolve()
    sys.path.insert(0, str(addon_dir))
    import bulletproof_retarget
    bulletproof_retarget.register()
    rig.OUT.mkdir(parents=True, exist_ok=True)
    report = {"source_model_sha256": rig.sha(bpy.data.filepath),
              "raw": {}, "candidate_fps": FPS, "candidate_frames": IDLE_FRAMES}
    shoes = shoe_vertices()
    actions = {}
    current = rig.OUT/"current"
    current.mkdir(exist_ok=True)
    copyfile(CURRENT_STAND, current/"00.png")
    for name, path in SOURCES.items():
        action, summary = retarget_clip(name, PROJECT/path)
        actions[name] = action
        summary["contact"] = clip_contacts(action, shoes, 81)
        report["raw"][name] = summary
        render_clip(action, name, 4)

    new_idle = adapted_idle(actions["Idle_relaxed"], shoes)
    report["adapted_contacts"] = clip_contacts(new_idle, shoes, 121)
    for contact in report["adapted_contacts"].values():
        assert contact["sole_min_world"] > -.002 and contact["sole_max_world"] < .006, contact
        assert max(contact["ankle_range_world"]) < .002, contact
    report["calibration"] = "KinemIQ Idle_relaxed upper-body timing, phase seam corrected; retargeted pose tightened and both feet locked by G01 IK"
    render_clip(new_idle, "adapted-idle", IDLE_FRAMES)
    rig.SCENE.render.fps = FPS
    rig.SCENE.frame_start, rig.SCENE.frame_end = 1, IDLE_FRAMES
    rig.display_action(new_idle, 1)
    rig.SCENE.render.filepath = "//adapted-idle/"
    bpy.context.preferences.filepaths.save_version = 0
    target = rig.OUT/"g01-stock-motion-trial.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(target))
    report["blend_sha256"] = rig.sha(target)
    (rig.OUT/"report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("STOCK MOTION TRIAL | three retargets and one grounded idle candidate", flush=True)


if __name__ == "__main__":
    main()
