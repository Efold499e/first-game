"""Prototype in-place motion adapter for a VRoid rig imported into Blender 5.1.

Run: blender -b candidate.blend -t 2 --python tools/protagonist_3d/animate_vroid.py -- animated.blend
The result requires visual inspection of the actual mesh, skirt, and feet.
Imported bone tails may not point to child joints: use joint head offsets instead.
"""
import bpy, math, sys, argparse
from mathutils import Matrix, Vector
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
parser=argparse.ArgumentParser()
parser.add_argument('output')
parser.add_argument('--run-stride',type=float,default=.30)
parser.add_argument('--run-lift',type=float,default=.075)
args=parser.parse_args(argv)
bones={'root':'Root','spine':'J_Bip_C_Spine','head':'J_Bip_C_Head'}
for side in 'LR':
 for short,long in [('upper_arm','UpperArm'),('forearm','LowerArm'),('hand','Hand'),('thigh','UpperLeg'),('shin','LowerLeg'),('foot','Foot')]:
  bones[short+'.'+side]='J_Bip_'+side+'_'+long
rig=next((o for o in bpy.data.objects if o.type=='ARMATURE' and set(bones.values()).issubset(o.pose.bones.keys())),None)
if not rig: raise RuntimeError('VRoid humanoid rig not found')
scene=bpy.context.scene;scene.render.fps=24
bpy.context.view_layer.objects.active=rig
rig.animation_data_create()
def pb(name): return rig.pose.bones[bones[name]]
def rest(name): return pb(name).bone

def aim_joint(name,child,target):
 b=pb(name); bpy.context.view_layer.update(); origin=b.head.copy()
 src=(rest(child).head_local-rest(name).head_local).normalized()
 dst=(target-origin).normalized()
 rot=src.rotation_difference(dst).to_matrix() @ b.bone.matrix_local.to_3x3()
 b.matrix=Matrix.Translation(origin) @ rot.to_4x4();bpy.context.view_layer.update()

def rotate_absolute(name,rotation):
 b=pb(name); bpy.context.view_layer.update(); origin=b.head.copy()
 b.matrix=Matrix.Translation(origin) @ rotation.to_4x4() @ b.bone.matrix_local.to_3x3().to_4x4()
 bpy.context.view_layer.update()

def seg_len(a,b): return (rest(b).head_local-rest(a).head_local).length

def root_drop(stride):
 drop=0
 for side in 'LR':
  thigh='thigh.'+side;shin='shin.'+side;foot='foot.'+side
  hip=rest(thigh).head_local; ankle=rest(foot).head_local
  a,b=seg_len(thigh,shin),seg_len(shin,foot)
  lateral=abs(hip.x-ankle.x); depth=max(abs(hip.y-ankle.y-stride/2),abs(hip.y-ankle.y+stride/2))
  maxz=math.sqrt(max(0,(a+b-.003)**2-lateral*lateral-depth*depth))
  drop=max(drop,hip.z-ankle.z-maxz)
 return max(0,drop)+.002

def leg(side,y,z):
 thigh='thigh.'+side; shin='shin.'+side; foot='foot.'+side
 hip=pb(thigh).head.copy(); ankle=Vector((rest(foot).head_local.x,y,z))
 a,b=seg_len(thigh,shin),seg_len(shin,foot)
 v=ankle-hip; d=max(min(v.length,a+b-.0001),abs(a-b)+.0001); unit=v.normalized()
 # VRoid candidate looks toward +Y.
 front=Vector((0,1,0)); bend=(front-unit*front.dot(unit)).normalized()
 along=(a*a-b*b+d*d)/(2*d); cross=math.sqrt(max(0,a*a-along*along))
 knee=hip+along*unit+cross*bend
 aim_joint(thigh,shin,knee)
 aim_joint(shin,foot,ankle)
 rotate_absolute(foot,Matrix.Identity(3))

def arm(side,phase,run,idle):
    upper='upper_arm.'+side; lower='forearm.'+side; hand='hand.'+side
    sign=1 if side=='L' else -1
    swing=0 if idle else -sign*math.cos(2*math.pi*phase)
    bpy.context.view_layer.update()
    shoulder=pb(upper).head.copy()
    a,b=seg_len(upper,lower),seg_len(lower,hand)
    length=a+b
    # Specify the wrist path first: hands alternate in front and behind the
    # shoulder; a backward-facing elbow gives a bend, not a forward reach.
    y=length*(.48 if run else .28)*swing
    z=-length*((.48-.08*swing) if run else .94)
    wrist=shoulder+Vector((-sign*length*(.15 if run else .10),y,z))
    v=wrist-shoulder; d=max(min(v.length,length-.0001),abs(a-b)+.0001); unit=v.normalized()
    backwards=Vector((0,-1,0));bend=(backwards-unit*backwards.dot(unit)).normalized()
    along=(a*a-b*b+d*d)/(2*d); cross=math.sqrt(max(0,a*a-along*along))
    elbow=shoulder+along*unit+cross*bend
    aim_joint(upper,lower,elbow)
    aim_joint(lower,hand,wrist)

def foot_motion(p,stride,lift,stance):
 p%=1
 if p<stance: return stride/2-stride*p/stance,0
 t=(p-stance)/(1-stance);smooth=t*t*(3-2*t)
 return -stride/2+stride*smooth,lift*math.sin(math.pi*t)

def reset():
 for b in rig.pose.bones:
  b.location=(0,0,0);b.rotation_mode='QUATERNION';b.rotation_quaternion=(1,0,0,0);b.scale=(1,1,1)
 bpy.context.view_layer.update()

def make(name,n,stride,lift,stance):
 rig.animation_data.action=None
 affected=[pb(k) for k in bones]
 for i in range(n+1):
  scene.frame_set(i+1);reset();phase=i/n
  root=pb('root');root.matrix=Matrix.Translation((0,0,-root_drop(stride))) @ root.bone.matrix_local
  bpy.context.view_layer.update()
  run=name=='run';idle=name=='idle'
  lean=(-.23 if run else -.015) if not idle else 0
  rotate_absolute('spine',Matrix.Rotation(lean+.009*math.sin(2*math.pi*phase),3,'X'))
  rotate_absolute('head',Matrix.Rotation(-lean*.4,3,'X'))
  for side,offset in [('L',0),('R',.5)]:
   foot=rest('foot.'+side)
   y,z=(0,0) if idle else foot_motion(phase+offset,stride,lift,stance)
   leg(side,foot.head_local.y+y,foot.head_local.z+z)
   arm(side,phase,run,idle)
  for b in affected:
   for prop in ('location','rotation_quaternion','scale'): b.keyframe_insert(data_path=prop,frame=i+1,group=b.name)
 a=rig.animation_data.action;a.name=name;a.use_fake_user=True
 a['prototype_description']='24fps; cyclic seam key at %d, playback 1..%d; stance %.3f' % (n+1,n,stance)
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for fc in bag.fcurves:
     for k in fc.keyframe_points:k.interpolation='LINEAR'
 print('ACTION_CREATED',name,'frames',n,'stance',stance,'drop',root_drop(stride))
 return a
idle=make('idle',48,0,0,.62)
walk=make('walk',24,.22,.055,.62)
run=make('run',18,args.run_stride,args.run_lift,.58)
rig.animation_data.action=idle;scene.frame_start=1;scene.frame_end=48;scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=args.output)
