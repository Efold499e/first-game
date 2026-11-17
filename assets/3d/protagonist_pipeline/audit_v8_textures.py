import bpy,os
p=os.path.dirname(os.path.abspath(__file__));bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'protagonist_vroid_candidate_v8.blend'))
for im in bpy.data.images:
 if im.source=='FILE': print(im.name,'packed',bool(im.packed_file),'file',im.filepath)
