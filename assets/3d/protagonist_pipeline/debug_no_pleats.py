import bpy,os
from mathutils import Vector
p=os.path.abspath('output/protagonist-3d/v10-debug-no-pleats.png');r=bpy.data.objects['Armature'];s=bpy.context.scene;r.animation_data.action=bpy.data.actions['walk'];s.frame_set(3)
for o in bpy.data.objects:
 if o.name.startswith('skirt pleat'):o.hide_render=True
c=bpy.data.objects['CharacterCamera'];s.camera=c;c.data.ortho_scale=1.4;c.location=(-5,0,1.8);c.rotation_euler=(Vector((0,0,.58))-c.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=s.render.resolution_y=360;s.render.filepath=p;bpy.ops.render.render(write_still=True)
