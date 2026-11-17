"""Add cyclic running weight shift while retaining original planted foot paths.

This experimental edit works on a copy of an animated VRoid model. Each run
cycle is lowered twice around mid-support, while inverse kinematics restores
the original ankle positions and foot orientations. Other actions are not
edited. Render and inspect the entire cycle and actual deformed shoe geometry.
"""
import argparse
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector


def aim(rig, name, child, target):
    bone, next_bone = rig.pose.bones[name], rig.pose.bones[child]
    bpy.context.view_layer.update()
    origin = bone.head.copy()
    old = (next_bone.bone.head_local - bone.bone.head_local).normalized()
    direction = (target - origin).normalized()
    rotation = old.rotation_difference(direction).to_matrix() @ bone.bone.matrix_local.to_3x3()
    bone.matrix = Matrix.Translation(origin) @ rotation.to_4x4()
    bpy.context.view_layer.update()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    parser.add_argument("--bob", type=float, default=.035)
    parser.add_argument("--metrics", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not 0 <= args.bob <= .08:
        raise ValueError("bob must be between 0 and 0.08 Blender units")
    rig = bpy.data.objects["Armature"]
    action = bpy.data.actions["run"]
    rig.animation_data.action = action
    if hasattr(action, "slots") and len(action.slots) == 1:
        rig.animation_data.action_slot = action.slots[0]
    scene = bpy.context.scene
    root = rig.pose.bones["Root"]
    metrics = []
    for frame in range(1, 20):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        phase = (frame - 1) / 18
        lower = args.bob * (1 - math.cos(4 * math.pi * phase)) / 2
        original_head = rig.pose.bones["J_Bip_C_Head"].head.copy()
        legs = {}
        for side in ("L", "R"):
            thigh, shin, foot = (rig.pose.bones[f"J_Bip_{side}_{name}"]
                                 for name in ("UpperLeg", "LowerLeg", "Foot"))
            legs[side] = {"hip": thigh.head.copy(), "knee": shin.head.copy(),
                          "ankle": foot.head.copy(), "foot_rotation": foot.matrix.to_3x3().copy()}
        root.matrix = Matrix.Translation((0, 0, -lower)) @ root.matrix
        root.rotation_mode = "QUATERNION"
        root.keyframe_insert("location", frame=frame, group=root.name)
        root.keyframe_insert("rotation_quaternion", frame=frame, group=root.name)
        bpy.context.view_layer.update()
        for side in ("L", "R"):
            thigh_name, shin_name, foot_name = (f"J_Bip_{side}_{name}"
                                               for name in ("UpperLeg", "LowerLeg", "Foot"))
            thigh, shin, foot = (rig.pose.bones[n] for n in (thigh_name, shin_name, foot_name))
            old = legs[side]
            hip = thigh.head.copy()
            a = (shin.bone.head_local - thigh.bone.head_local).length
            b = (foot.bone.head_local - shin.bone.head_local).length
            v = old["ankle"] - hip
            d = max(min(v.length, a + b - .0001), abs(a - b) + .0001)
            unit = v.normalized()
            old_knee_direction = old["knee"] - old["hip"]
            bend = old_knee_direction - unit * old_knee_direction.dot(unit)
            if bend.length < .00001:
                forward = Vector((0, 1, 0))
                bend = forward - unit * forward.dot(unit)
            bend.normalize()
            along = (a*a - b*b + d*d) / (2*d)
            cross = math.sqrt(max(0, a*a - along*along))
            aim(rig, thigh_name, shin_name, hip + along * unit + cross * bend)
            aim(rig, shin_name, foot_name, old["ankle"])
            bpy.context.view_layer.update()
            foot.matrix = Matrix.Translation(foot.head.copy()) @ old["foot_rotation"].to_4x4()
            for part in (thigh, shin, foot):
                part.rotation_mode = "QUATERNION"
                part.keyframe_insert("location", frame=frame, group=part.name)
                part.keyframe_insert("rotation_quaternion", frame=frame, group=part.name)
            bpy.context.view_layer.update()
        metrics.append({"frame": frame, "phase": phase, "requested_lowering": lower,
            "actual_head_delta_z": float(rig.pose.bones["J_Bip_C_Head"].head.z - original_head.z),
            "ankle_error": {side: float((rig.pose.bones[f"J_Bip_{side}_Foot"].head - legs[side]["ankle"]).length)
                            for side in ("L", "R")}})
    action["weight_shift_note"] = f"Two lowering cycles, maximum {args.bob:.4f} Blender units; ankle paths retained by IK."
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=args.output)
    with open(args.metrics, "w", encoding="utf-8") as f:
        json.dump({"bob": args.bob, "fps": scene.render.fps, "run_frames": metrics,
                   "note": "Ankle and head values are diagnostics, not a deformed-shoe or visual pass."},
                  f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
