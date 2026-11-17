import bpy,os,json,math
from mathutils import Vector
rig=bpy.data.objects['Armature']; scene=bpy.context.scene; deps=bpy.context.evaluated_depsgraph_get()
objs=[o for o in bpy.data.objects if o.type=='MESH' and (o.name.startswith('beret') or o.name.startswith('half ponytail') or o.name in ['left hairpin','ponytail tie'])]
report={}
for action,n in [('walk',24),('run',18)]:
 rig.animation_data.action=bpy.data.actions[action]; bases={}; maxerr={o.name:0.0 for o in objs}
 for frame in range(1,n+1):
  scene.frame_set(frame);bpy.context.view_layer.update();head_inv=rig.pose.bones['J_Bip_C_Head'].matrix.inverted()
  for o in objs:
   ev=o.evaluated_get(deps); mesh=ev.to_mesh(); pts=[head_inv @ v.co for v in mesh.vertices]
   if o.name not in bases:bases[o.name]=pts
   err=max(((a-b).length for a,b in zip(pts,bases[o.name])),default=0);maxerr[o.name]=max(maxerr[o.name],err);ev.to_mesh_clear()
 report[action]=maxerr
print(json.dumps(report,indent=2));f=os.path.join(os.path.dirname(bpy.data.filepath),'v9_head_accessory_binding_audit.json');open(f,'w').write(json.dumps(report,indent=2))
