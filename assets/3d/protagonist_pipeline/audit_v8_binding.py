import bpy, json, os
p=os.path.dirname(os.path.abspath(__file__));bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'protagonist_vroid_candidate_v8.blend'));rig=bpy.data.objects['Armature'];report=[]
for o in bpy.data.objects:
 if o.type!='MESH':continue
 arms=[m for m in o.modifiers if m.type=='ARMATURE' and m.object==rig];valid={g.index for g in o.vertex_groups if g.name in rig.data.bones};unweighted=sum(1 for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in valid)<1e-5)
 report.append({'mesh':o.name,'vertices':len(o.data.vertices),'armature_modifiers':len(arms),'unweighted':unweighted})
with open(os.path.join(p,'v8_bind_audit.json'),'w',encoding='utf8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
print('meshes',len(report),'bad',[(r['mesh'],r['unweighted'],r['armature_modifiers']) for r in report if r['unweighted'] or r['armature_modifiers']!=1])
