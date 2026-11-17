"""Compare Body skirt/upper-leg surface overlaps, as a diagnostic only.

Usage: blender -b animated.blend -P tools/protagonist_3d/audit_skirt_intersection.py -- report.json
Material, weight and mesh assumptions are specific to this VRoid candidate.
Counts include intentionally hidden waist/inside intersections. A high/low count
is not equivalent to visual failure/pass; compare same topology and sampled poses.
"""
import bpy,json,sys
from pathlib import Path
from mathutils.bvhtree import BVHTree
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if len(args)!=1:raise SystemExit('provide report.json')
ob=bpy.data.objects['Body'];rig=bpy.data.objects['Armature'];deps=bpy.context.evaluated_depsgraph_get()
def material(prefix):
 return next(i for i,m in enumerate(ob.data.materials) if m and m.name.startswith(prefix))
skirt_index=material('F00_001_01_Bottoms_01_CLOTH');skin_index=material('F00_001_01_Body_00_SKIN')
weights={ob.vertex_groups[n].index for n in ['J_Bip_L_UpperLeg','J_Bip_R_UpperLeg']}
legids={v.index for v in ob.data.vertices if sum(g.weight for g in v.groups if g.group in weights)>.2}
skirt=[list(p.vertices) for p in ob.data.polygons if p.material_index==skirt_index]
leg=[list(p.vertices) for p in ob.data.polygons if p.material_index==skin_index and any(v in legids for v in p.vertices)]
report={'file':bpy.data.filepath,'skirt_polygons':len(skirt),'leg_polygons':len(leg),'limitation':'Overlap counts include interior and waist contacts. They do not prove visible clipping or its absence. Only compare equal topology and poses.', 'actions':{}}
for name,n in [('walk',24),('run',18)]:
 rig.animation_data.action=bpy.data.actions[name]; rows=[]
 for frame in range(1,n+1):
  bpy.context.scene.frame_set(frame);bpy.context.view_layer.update();ev=ob.evaluated_get(deps);m=ev.to_mesh()
  if len(m.vertices)!=len(ob.data.vertices):raise RuntimeError('evaluated mesh topology changed')
  verts=[ev.matrix_world@v.co for v in m.vertices]
  count=len(BVHTree.FromPolygons(verts,skirt).overlap(BVHTree.FromPolygons(verts,leg)));ev.to_mesh_clear()
  rows.append({'frame':frame,'overlap_pairs':count})
 report['actions'][name]=rows
Path(args[0]).write_text(json.dumps(report,indent=2),encoding='utf-8')
print('wrote',args[0])
