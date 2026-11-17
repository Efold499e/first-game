import bpy,os
from mathutils import Vector
p=os.path.dirname(os.path.abspath(__file__));m=bpy.data.materials['soft gray stitch'];m.use_nodes=True;nd=m.node_tree.nodes;nd.clear();e=nd.new('ShaderNodeEmission');e.inputs['Color'].default_value=(.38,.37,.36,1);out=nd.new('ShaderNodeOutputMaterial');m.node_tree.links.new(e.outputs[0],out.inputs['Surface'])
outpath=os.path.join(p,'protagonist_vroid_v11_seam_test.blend');bpy.ops.wm.save_as_mainfile(filepath=outpath)
r=bpy.data.objects['Armature'];s=bpy.context.scene;r.animation_data.action=bpy.data.actions['walk'];s.frame_set(3);c=bpy.data.objects['CharacterCamera'];s.camera=c;c.data.ortho_scale=1.4;c.location=(-5,0,1.8);c.rotation_euler=(Vector((0,0,.58))-c.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=s.render.resolution_y=360;s.render.filepath=os.path.abspath('output/protagonist-3d/v11-seam-compare.png');bpy.ops.render.render(write_still=True)
