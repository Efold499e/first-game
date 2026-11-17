import bpy,os
p=os.path.dirname(os.path.abspath(__file__));bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'vroid_source_import.blend'))
for o in bpy.data.objects:
 if o.type=='MESH': print('MESH',o.name,len(o.data.vertices),'keys',bool(o.data.shape_keys),'groups',len(o.vertex_groups))
for m in bpy.data.materials:
 if not m.use_nodes: continue
 print('MAT',m.name,[(n.name,n.image and n.image.name) for n in m.node_tree.nodes if n.type=='TEX_IMAGE'])
for i in bpy.data.images:
 if i.size[0]>0:
  i.filepath_raw=os.path.join(p,'source_'+i.name.replace('/','_').replace('\\','_')+'.png');i.file_format='PNG'
  try:i.save()
  except:pass
