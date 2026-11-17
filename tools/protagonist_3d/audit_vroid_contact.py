"""Audit weighted foot geometry in a Blender VRoid action candidate.

Usage: blender -b candidate.blend --python tools/protagonist_3d/audit_vroid_contact.py -- report.json
Samples every half source frame; does not replace checks of visible footwear, visuals,
foot sliding, or style. Thresholds are model-space diagnostics, not artistic approval.
"""
import bpy, json, sys
from pathlib import Path
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if len(args)!=1: raise SystemExit('expected report.json')
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE' and 'J_Bip_L_Foot' in o.pose.bones)
obj=bpy.data.objects['Body'];graph=bpy.context.evaluated_depsgraph_get()
indices={}
for side in 'LR':
 names=['J_Bip_%s_%s'%(side,s) for s in ('Foot','ToeBase','ToeBase_end')]
 groups={obj.vertex_groups[n].index for n in names if n in obj.vertex_groups}
 indices[side]=[v.index for v in obj.data.vertices if sum(g.weight for g in v.groups if g.group in groups)>.8]
 if not indices[side]: raise RuntimeError('no weighted foot vertices for '+side)
report={'file':bpy.data.filepath,'mesh':obj.name,'bone_weight_threshold':.8,'sample_interval_frames':.5,'both_off_ground_threshold':.012,'weighted_vertices':{s:len(ids) for s,ids in indices.items()},'actions':{},'limitations':'Body mesh foot-weighted vertices; does not prove visible shoes contact, ground slope, dynamic appearance, or zero sliding.'}
for action,n in [('idle',48),('walk',24),('run',18)]:
 rig.animation_data.action=bpy.data.actions[action];samples=[]
 for step in range(n*2):
  frame=1+step/2;bpy.context.scene.frame_set(int(frame),subframe=frame%1);bpy.context.view_layer.update()
  ev=obj.evaluated_get(graph); mesh=ev.to_mesh()
  if len(mesh.vertices)!=len(obj.data.vertices):raise RuntimeError('evaluated vertex topology differs')
  zs={side:min((ev.matrix_world@mesh.vertices[i].co).z for i in indices[side]) for side in 'LR'};ev.to_mesh_clear()
  samples.append({'frame':frame,'left_min_z':zs['L'],'right_min_z':zs['R']})
 report['actions'][action]={'samples':samples,'lowest_z':min(min(v['left_min_z'],v['right_min_z']) for v in samples),'highest_nearest_foot_z':max(min(v['left_min_z'],v['right_min_z']) for v in samples),'both_above_threshold_count':sum(min(v['left_min_z'],v['right_min_z'])>.012 for v in samples)}
Path(args[0]).write_text(json.dumps(report,indent=2),encoding='utf-8')
print('wrote',args[0])
