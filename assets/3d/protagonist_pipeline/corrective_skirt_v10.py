"""Pose-driven, per-side skirt clearance experiment on v8; preserve source .blend.
Knee and hip world-space Y positions drive localized shape keys on skirt cloth and pleat meshes.
"""
import bpy,math,os,sys
p=os.path.dirname(os.path.abspath(__file__))
out=os.path.join(p,'protagonist_vroid_v10_run_corrective.blend')
rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body']; skirt_index=body.data.materials.find('F00_001_01_Bottoms_01_CLOTH')
skirt_ids={i for poly in body.data.polygons if poly.material_index==skirt_index for i in poly.vertices}
def connect(key,side):
 fc=key.driver_add('value'); d=fc.driver;d.type='SCRIPTED'
 for name,bone in [('k','J_Bip_'+side+'_LowerLeg'),('h','J_Bip_'+side+'_UpperLeg')]:
  var=d.variables.new();var.name=name;var.type='TRANSFORMS';target=var.targets[0];target.id=rig;target.bone_target=bone;target.transform_type='LOC_Y';target.transform_space='WORLD_SPACE'
 d.expression='max(0.0,min(1.0,(k-h-0.060)/0.085))'
objects=[body]+[o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('skirt pleat')]
for obj in objects:
 obj.shape_key_add(name='Basis',from_mix=False)
 for side,center in [('L',-.06),('R',.06)]:
  key=obj.shape_key_add(name='skirt_clear_'+side,from_mix=False)
  for v in obj.data.vertices:
   if obj==body and v.index not in skirt_ids:continue
   x,y,z=v.co
   zfactor=max(0,min(1,(.51-z)/.12));front=max(0,min(1,(y+.015)/.11));sidefactor=math.exp(-((x-center)/.09)**2);other=math.exp(-((x+center)/.09)**2);sidefactor/=max(1.0,sidefactor+other)
   key.data[v.index].co.y += .09*zfactor*front*sidefactor
  connect(key,side)
rig.animation_data.action=bpy.data.actions['run'];bpy.context.scene.frame_set(7);bpy.context.view_layer.update()
print('corrective values frame7',[(k.name,k.value) for k in body.data.shape_keys.key_blocks])
bpy.ops.wm.save_as_mainfile(filepath=out)
