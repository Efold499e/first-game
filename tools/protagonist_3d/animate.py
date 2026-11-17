"""Create in-place idle/walk/grounded-run actions for the prototype rig.

Usage: blender -b model.blend -t 2 --python tools/protagonist_3d/animate.py -- out.blend
The actions are prototypes: renderer and visual/contact audit must verify them on the actual mesh.
Coordinates: +Z up, -Y forward. 24 fps. Root stays in place.
"""
import bpy
import math
import sys
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if len(argv) != 1:
    raise SystemExit('usage: -- output.blend')
rigs = [ob for ob in bpy.data.objects if ob.type == 'ARMATURE']
required = {'root','spine','head','upper_arm.L','upper_arm.R','forearm.L','forearm.R','thigh.L','thigh.R','shin.L','shin.R','foot.L','foot.R'}
rig = next((o for o in rigs if required.issubset(o.pose.bones.keys())), None)
if not rig:
    raise RuntimeError('No armature matches expected bone names')
scene = bpy.context.scene
scene.render.fps = 24
bpy.context.view_layer.objects.active = rig
rig.animation_data_create()

# Set an absolute armature-space pose orientation, keeping bone roll from rest.
def aim(name, point):
    pb = rig.pose.bones[name]
    bone = pb.bone
    bpy.context.view_layer.update()
    origin = pb.head.copy()
    direction = (point - origin).normalized()
    rest_direction = (bone.tail_local - bone.head_local).normalized()
    rotation = rest_direction.rotation_difference(direction).to_matrix() @ bone.matrix_local.to_3x3()
    pb.matrix = Matrix.Translation(origin) @ rotation.to_4x4()
    bpy.context.view_layer.update()

def orient_at_head(name, rotation):
    pb = rig.pose.bones[name]
    bpy.context.view_layer.update()
    origin = pb.head.copy()
    pb.matrix = Matrix.Translation(origin) @ rotation.to_4x4() @ pb.bone.matrix_local.to_3x3().to_4x4()
    bpy.context.view_layer.update()

def set_leg(side, foot_y, foot_z):
    upper = rig.pose.bones['thigh.' + side]
    lower = rig.pose.bones['shin.' + side]
    foot = rig.pose.bones['foot.' + side]
    bpy.context.view_layer.update()
    hip = upper.head.copy()
    ankle = Vector((foot.bone.head_local.x, foot_y, foot_z))
    a, b = upper.bone.length, lower.bone.length
    delta = ankle - hip
    distance = max(min(delta.length, a + b - 1e-4), abs(a - b) + 1e-4)
    direction = delta.normalized()
    # Bend knee toward forward (-Y), perpendicular to hip/ankle axis.
    forward = Vector((0,-1,0))
    bend = (forward - direction * forward.dot(direction)).normalized()
    along = (a*a - b*b + distance*distance) / (2*distance)
    across = math.sqrt(max(0, a*a - along*along))
    knee = hip + along*direction + across*bend
    aim(upper.name, knee)
    aim(lower.name, ankle)
    orient_at_head(foot.name, Matrix.Identity(3))

def set_arm(side, phase, running):
    # Swing in the body's sagittal plane; forearm bend is visibly stronger when running.
    upper = rig.pose.bones['upper_arm.' + side]
    fore = rig.pose.bones['forearm.' + side]
    sign = 1 if side == 'L' else -1
    swing = sign * math.cos(2*math.pi*phase)
    amp = 0.46 if running else 0.23
    angle = amp*swing
    orient_at_head(upper.name, Matrix.Rotation(angle, 3, 'X'))
    # Bend forward (negative Y) to keep arms loose, particularly in run.
    elbow_angle = angle - (0.75 if running else 0.16)
    orient_at_head(fore.name, Matrix.Rotation(elbow_angle, 3, 'X'))

# foot_y goes from front to rear during contact; opposite feet share >= 50% support.
def foot_motion(phase, stride, lift, stance):
    phase %= 1.0
    if phase < stance:
        return -stride/2 + stride*phase/stance, 0.0
    t = (phase - stance)/(1-stance)
    # Smooth swing frontwards, with zero height at boundaries.
    smooth = t*t*(3-2*t)
    return stride/2 - stride*smooth, lift*math.sin(math.pi*t)

def reset():
    for pb in rig.pose.bones:
        pb.location = (0,0,0)
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = (1,0,0,0)
        pb.scale = (1,1,1)
    bpy.context.view_layer.update()

def root_drop_for_stride(stride):
    # Preserve floor contact even at maximal extension; keep a modest knee bend.
    drop = 0.0
    for side in 'LR':
        thigh=rig.data.bones['thigh.'+side]
        shin=rig.data.bones['shin.'+side]
        foot=rig.data.bones['foot.'+side]
        vertical=thigh.head_local.z-foot.head_local.z
        lateral=thigh.head_local.x-foot.head_local.x
        front=max(abs(thigh.head_local.y-(foot.head_local.y-stride/2)),abs(thigh.head_local.y-(foot.head_local.y+stride/2)))
        reach=max(0.0, (thigh.length+shin.length-0.012)**2-lateral*lateral-front*front)**0.5
        drop=max(drop, vertical-reach)
    return max(0.0, drop)+0.012

def make_action(name, period, stride, lift, stance):
    rig.animation_data.action = None
    affected = [rig.pose.bones[n] for n in required]
    # Sample every 1/24s including duplicated closing pose. Keep it in the action
    # as a seam key; exports must sample [1, period] rather than duplicate frame.
    for i in range(period + 1):
        scene.frame_set(i+1)
        reset()
        # A small fixed knee bend keeps both planted feet reachable across a cycle.
        root=rig.pose.bones['root']
        root.matrix=Matrix.Translation((0,0,-root_drop_for_stride(stride))) @ root.bone.matrix_local
        bpy.context.view_layer.update()
        phase = i/period
        run = name == 'run'
        if name == 'idle':
            # Very small head/torso movement, no automated sprite scaling.
            orient_at_head('spine', Matrix.Rotation(0.012*math.sin(2*math.pi*phase), 3, 'X'))
            orient_at_head('head', Matrix.Rotation(-0.009*math.sin(2*math.pi*phase), 3, 'X'))
            for side in 'LR':
                foot = rig.pose.bones['foot.'+side].bone
                set_leg(side, foot.head_local.y, foot.head_local.z)
                set_arm(side, 0.25, False)
        else:
            # No root motion; upper body lean and gait come from the same model.
            lean = 0.07 if run else 0.015
            orient_at_head('spine', Matrix.Rotation(lean + 0.012*math.sin(4*math.pi*phase), 3, 'X'))
            orient_at_head('head', Matrix.Rotation(-lean*0.5, 3, 'X'))
            for side, offset in [('L',0),('R',0.5)]:
                foot = rig.pose.bones['foot.'+side].bone
                y, z = foot_motion(phase + offset, stride, lift, stance)
                set_leg(side, foot.head_local.y + y, foot.head_local.z + z)
                set_arm(side, phase, run)
        for pb in affected:
            pb.keyframe_insert(data_path='location', frame=i+1, group=pb.name)
            pb.keyframe_insert(data_path='rotation_quaternion', frame=i+1, group=pb.name)
            pb.keyframe_insert(data_path='scale', frame=i+1, group=pb.name)
    act=rig.animation_data.action
    act.name=name
    act.use_fake_user=True
    act['prototype_description'] = '24 fps; closed seam key; export frames 1..%d; stance %.3f' % (period, stance)
    # Dense keys with linear interpolation prevent Bezier overshoot below ground.
    for layer in act.layers:
        for strip in layer.strips:
            for channelbag in strip.channelbags:
                for curve in channelbag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation='LINEAR'
    print('ACTION_CREATED', name, act.frame_range[:], 'stride',stride,'lift',lift,'stance',stance)
    return act

idle=make_action('idle', 48, 0, 0, 0.62)
walk=make_action('walk', 24, 0.18, 0.055, 0.62)
run=make_action('run', 18, 0.28, 0.07, 0.58)
rig.animation_data.action=idle
scene.frame_start=1
scene.frame_end=48
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=argv[0])
