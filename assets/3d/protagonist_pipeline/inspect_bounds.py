import bpy,os
from collections import defaultdict
p=os.path.dirname(os.path.abspath(__file__));bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'protagonist_vroid_candidate.blend'));o=bpy.data.objects['Body']
for i,m in enumerate(o.data.materials):
 vs=set(v for f in o.data.polygons if f.material_index==i for v in f.vertices)
 if vs:
  pts=[o.data.vertices[v].co for v in vs]
  print(m.name,len(vs),'range',[(round(min(p[j] for p in pts),3),round(max(p[j] for p in pts),3)) for j in range(3)])
