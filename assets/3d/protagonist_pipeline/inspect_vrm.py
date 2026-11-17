import bpy, os, json
from mathutils import Vector
P=os.path.dirname(os.path.abspath(__file__))
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=os.path.join(P,'Sendagaya_Shibu_source.vrm'))
for o in bpy.context.scene.objects:
 print('OBJ',o.name,o.type,'parent',o.parent and o.parent.name,'loc',tuple(o.location),'scale',tuple(o.scale))
 if o.type=='ARMATURE':
  print('BONES',[(b.name,tuple(round(x,3) for x in b.head_local),tuple(round(x,3) for x in b.tail_local),b.parent and b.parent.name) for b in o.data.bones])
 if o.type=='MESH': print('MATS',[(x.name if x else None) for x in o.data.materials])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(P,'vroid_source_import.blend'))
