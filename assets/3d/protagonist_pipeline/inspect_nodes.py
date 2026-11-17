import bpy,os
p=os.path.dirname(os.path.abspath(__file__));bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'vroid_source_import.blend'))
for m in bpy.data.materials:
 if m.use_nodes and ('Tops' in m.name or 'Hair_00' in m.name or 'Body_00' in m.name):
  print(m.name,[(n.name,n.type) for n in m.node_tree.nodes], [(l.from_node.name,l.from_socket.name,l.to_node.name,l.to_socket.name) for l in m.node_tree.links])
