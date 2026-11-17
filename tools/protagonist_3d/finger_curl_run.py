"""Add a gentle closed-hand run pose to an existing VRoid candidate copy.
Usage: blender -b animated.blend -P tools/protagonist_3d/finger_curl_run.py -- output.blend
Keeps idle and walk actions intact; inspect hands in the rendered images.
"""
import bpy,sys,argparse,math
from mathutils import Quaternion
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
parser=argparse.ArgumentParser();parser.add_argument('output');parser.add_argument('--twist',type=float,default=0.0);parser.add_argument('--phase-twist',action='store_true');args=parser.parse_args(argv)
rig=bpy.data.objects['Armature'];act=bpy.data.actions['run'];rig.animation_data.action=act
# Imported bone-local Z is -Y in the rest world; opposite signs curl both hands.
for side,sign in [('L',1),('R',-1)]:
 for digit in ['Index','Middle','Ring','Little','Thumb']:
  for joint in [1,2,3]:
   name=f'J_Bip_{side}_{digit}{joint}'
   if name not in rig.pose.bones: continue
   b=rig.pose.bones[name];b.rotation_mode='QUATERNION'
   for frame in (1,19):
    b.rotation_quaternion=Quaternion((0,0,1),sign*(.90 if joint<3 else .60))
    b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=name)
for side,sign in [('L',1),('R',-1)]:
 b=rig.pose.bones[f'J_Bip_{side}_Hand'];b.rotation_mode='QUATERNION'
 for frame in range(1,20):
  factor=-math.cos(2*math.pi*(frame-1)/18) if args.phase_twist else 1
  b.rotation_quaternion=Quaternion((1,0,0),sign*args.twist*factor)
  b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name)
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=args.output)
