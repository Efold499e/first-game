import bpy, os
from mathutils import Vector
p=os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'vroid_source_import.blend'))
# Ignore stray import placeholder
if 'Icosphere' in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects['Icosphere'],do_unlink=True)
world=bpy.context.scene.world or bpy.data.worlds.new('World'); bpy.context.scene.world=world; world.color=(.8,.8,.8)
bpy.ops.object.camera_add(); c=bpy.context.object;c.name='Camera';c.data.type='ORTHO';c.data.ortho_scale=1.9;bpy.context.scene.camera=c
bpy.ops.object.light_add(type='AREA',location=(0,3,4)); bpy.context.object.data.energy=300; bpy.context.object.data.size=4
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=True;s.render.resolution_x=512;s.render.resolution_y=512;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.film_transparent=True
def cam(loc):
 c.location=loc;c.rotation_euler=(Vector((0,0,.80))-c.location).to_track_quat('-Z','Y').to_euler()
for name,loc in [('S',(0,5,2)),('E',(-5,0,2)),('N',(0,-5,2)),('W',(5,0,2))]:
 cam(loc);s.render.filepath=os.path.join(p,'vroid_raw_'+name+'.png');bpy.ops.render.render(write_still=True)
