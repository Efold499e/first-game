"""Experimental v13: keep walk swing, move wrists out from the skirt.

Only the walk action on a copy is changed. The elbow bend comes from the
evaluated pose; render and review the entire cycle after this operation.
"""
import math
import sys

import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
if len(args) != 1:
    raise SystemExit("Expected output .blend path")
rig = bpy.data.objects["Armature"]
action = bpy.data.actions["walk"]
rig.animation_data.action = action
if hasattr(action, "slots") and len(action.slots) == 1:
    rig.animation_data.action_slot = action.slots[0]


def aim(name, child, target):
    bone, next_bone = rig.pose.bones[name], rig.pose.bones[child]
    bpy.context.view_layer.update()
    origin = bone.head.copy()
    old = (next_bone.bone.head_local - bone.bone.head_local).normalized()
    direction = (target - origin).normalized()
    rotation = old.rotation_difference(direction).to_matrix() @ bone.bone.matrix_local.to_3x3()
    bone.matrix = Matrix.Translation(origin) @ rotation.to_4x4()
    bpy.context.view_layer.update()


for frame in range(1, 26):
    bpy.context.scene.frame_set(frame)
    for side, sign in (("L", 1), ("R", -1)):
        upper, lower, hand = (f"J_Bip_{side}_{name}" for name in ("UpperArm", "LowerArm", "Hand"))
        p, q, r = (rig.pose.bones[n] for n in (upper, lower, hand))
        shoulder, original_elbow, original_wrist = p.head.copy(), q.head.copy(), r.head.copy()
        a = (q.bone.head_local - p.bone.head_local).length
        b = (r.bone.head_local - q.bone.head_local).length
        wrist = original_wrist + Vector((-sign * .045, 0, 0))
        v = wrist - shoulder
        distance = max(min(v.length, a + b - .0001), abs(a - b) + .0001)
        unit = v.normalized()
        elbow_relative = original_elbow - shoulder
        bend = elbow_relative - unit * elbow_relative.dot(unit)
        if bend.length < .00001:
            backwards = Vector((0, -1, 0))
            bend = backwards - unit * backwards.dot(unit)
        bend.normalize()
        along = (a * a - b * b + distance * distance) / (2 * distance)
        cross = math.sqrt(max(0, a * a - along * along))
        aim(upper, lower, shoulder + along * unit + cross * bend)
        aim(lower, hand, wrist)
        for bone in (p, q):
            bone.rotation_mode = "QUATERNION"
            bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone.name)
            bone.keyframe_insert("location", frame=frame, group=bone.name)

bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=args[0])
