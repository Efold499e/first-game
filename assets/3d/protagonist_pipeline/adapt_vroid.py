import bpy, math, os
from mathutils import Vector, Quaternion
p=os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'vroid_source_import.blend'))
if 'Icosphere' in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects['Icosphere'],do_unlink=True)
rig=bpy.data.objects['Armature']
# Convert to 2.8-head stylized proportions, retaining skinned meshes and source untouched.
def coord(v, is_head=False, is_arm=False):
 x,y,z=v
 if is_head: return Vector((x*1.60,y*1.60,.6575+(z-1.315)*1.65))
 xx=x*.8
 if is_arm and abs(x)>.108: xx=math.copysign(.0864+(abs(x)-.108)*.55,x)
 return Vector((xx,y*.80,z*.50))
for o in [x for x in bpy.data.objects if x.type=='MESH']:
 skirt_vertices=set()
 if o.name=='Body':
  skirt_idx=o.data.materials.find('F00_001_01_Bottoms_01_CLOTH')
  skirt_vertices={i for poly in o.data.polygons if poly.material_index==skirt_idx for i in poly.vertices}
  att=o.data.attributes.new('sock_mask','FLOAT','POINT'); skin=o.data.attributes.new('leg_skin_mask','FLOAT','POINT')
  for v in o.data.vertices:
   att.data[v.index].value=1.0 if v.co.z<.19 else 0.0
   skin.data[v.index].value=1.0 if .19<=v.co.z<.53 else 0.0
 if o.data.shape_keys:
  for block in o.data.shape_keys.key_blocks:
   for v in block.data:v.co=coord(v.co,True)
 else:
  armgroups={g.index for g in o.vertex_groups if any(k in g.name for k in ['_UpperArm','_LowerArm','_Hand','_Index','_Middle','_Ring','_Little','_Thumb'])}
  for v in o.data.vertices:
   weight=sum(x.weight for x in v.groups if x.group in armgroups)
   orig=v.co.copy(); a=coord(orig,o.name=='Hair001' or (o.name=='Body' and v.co.z>1.35)); arm=coord(orig,False,True)
   if o.name=='Body' and weight>0: a=a.lerp(arm,min(1.0,weight))
   if o.name=='Body' and v.index in skirt_vertices and a.z<.515:
    t=min(1,max(0,(.515-a.z)/.15));a.z=.515-(.515-a.z)*1.5; a.x*=1+.14*t; a.y*=1+.50*t
   v.co=a
 o.data.update()
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for b in rig.data.edit_bones:
 ishead=b.name.startswith('HairJoint-') or b.name.startswith('J_Adj_') or b.name=='J_Bip_C_Head'
 isarm=any(k in b.name for k in ['_Shoulder','_UpperArm','_LowerArm','_Hand','_Index','_Middle','_Ring','_Little','_Thumb'])
 b.head=coord(b.head,ishead,isarm);b.tail=coord(b.tail,ishead,isarm)
bpy.ops.object.mode_set(mode='OBJECT');rig.select_set(False)
# Imported VRM uses emissive textured materials. Apply color ramps while preserving texture alpha.
def ramp(n, colors):
 m=bpy.data.materials[n]; nd=m.node_tree.nodes; lk=m.node_tree.links; t=next(x for x in nd if x.type=='TEX_IMAGE'); e=next(x for x in nd if x.type=='EMISSION'); r=nd.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(*colors[0],1);r.color_ramp.elements[1].color=(*colors[1],1);lk.new(t.outputs['Color'],r.inputs[0]);lk.new(r.outputs[0],e.inputs['Color'])
for n in ['F00_000_Hair_00_HAIR_01','F00_000_Hair_00_HAIR_02','F00_000_HairBack_00_HAIR']:
 ramp(n,((.025,.014,.011),(.19,.115,.08)))
ramp('F00_000_00_EyeIris_00_EYE',((.04,.022,.018),(.34,.20,.14)))
ramp('F00_001_01_Tops_01_CLOTH',((.78,.77,.75),(.96,.95,.92)))
ramp('F00_001_01_Bottoms_01_CLOTH',((.58,.57,.55),(.91,.90,.87)))
ramp('F00_001_01_Shoes_01_CLOTH',((.72,.71,.69),(.95,.94,.91)))
# Remove the source model's triangular hair accessory; replace with a simple clip.
import bmesh
hairmesh=bpy.data.objects['Hair001']; hi=hairmesh.data.materials.find('F00_000_Hair_00_HAIR_02'); hm=bmesh.new();hm.from_mesh(hairmesh.data);bmesh.ops.delete(hm,geom=[f for f in hm.faces if f.material_index==hi],context='FACES');hm.to_mesh(hairmesh.data);hm.free();hairmesh.data.update()
# Remove the orange neck bow geometry only.
body=bpy.data.objects['Body']; idx=body.data.materials.find('F00_001_01_AccessoryNeck_01_CLOTH')
import bmesh
bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index==idx],context='FACES');bm.to_mesh(body.data);bm.free();body.data.update()
# Attribute masks recolor the original black high socks into bare lower leg and short white sock.
m=bpy.data.materials['F00_001_01_Body_00_SKIN'];nd=m.node_tree.nodes;lk=m.node_tree.links;e=next(x for x in nd if x.type=='EMISSION');t=next(x for x in nd if x.type=='TEX_IMAGE')
a=nd.new('ShaderNodeAttribute');a.attribute_name='leg_skin_mask';b=nd.new('ShaderNodeAttribute');b.attribute_name='sock_mask'
mix=nd.new('ShaderNodeMixRGB');mix.blend_type='MIX';mix.inputs[2].default_value=(.91,.57,.46,1);lk.new(a.outputs['Fac'],mix.inputs[0]);lk.new(t.outputs['Color'],mix.inputs[1])
mix2=nd.new('ShaderNodeMixRGB');mix2.blend_type='MIX';mix2.inputs[2].default_value=(.96,.95,.92,1);lk.new(b.outputs['Fac'],mix2.inputs[0]);lk.new(mix.outputs[0],mix2.inputs[1]);lk.new(mix2.outputs[0],e.inputs['Color'])
# Lower both arms from T-pose, through actual weighted skeleton.
for s,ang in [('L',-1.23),('R',1.23)]:
 pb=rig.pose.bones['J_Bip_'+s+'_UpperArm'];q=pb.bone.matrix_local.to_quaternion();pb.rotation_mode='QUATERNION';pb.rotation_quaternion=q.inverted() @ Quaternion((0,1,0),ang) @ q
# Attachable accessories follow the head bone via weighted armature.
def solid(n,c):
 m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);return m
def obj(n,loc,scale,material):
 bpy.ops.object.select_all(action='DESELECT');bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20,location=loc);o=bpy.context.object;o.name=n;o.scale=scale;bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
 o.data.materials.append(material)
 for poly in o.data.polygons:poly.use_smooth=True
 g=o.vertex_groups.new(name='J_Bip_C_Head');g.add([v.index for v in o.data.vertices],1,'REPLACE');mod=o.modifiers.new('Armature','ARMATURE');mod.object=rig
 return o
ivory=solid('Beret warm white',(.85,.83,.79));hair=solid('Ponytail brown',(.10,.06,.045));pin=solid('Simple hairpin',(.75,.73,.67));hairtie=solid('Hair tie dark brown',(.065,.038,.028))
for material,color in [(hair,(.105,.061,.040,1)),(hairtie,(.055,.03,.02,1))]:
 material.use_nodes=True;nodes=material.node_tree.nodes;nodes.clear();emit=nodes.new('ShaderNodeEmission');emit.inputs['Color'].default_value=color;out=nodes.new('ShaderNodeOutputMaterial');material.node_tree.links.new(emit.outputs[0],out.inputs['Surface'])
# World positions after body transform. +Y is front.
obj('beret brim',(0,-.006,1.097),(.19,.15,.025),ivory)
obj('beret crown',(.008,-.012,1.119),(.175,.135,.055),ivory)
# Half ponytail is created below using separate tapered strands and a hair tie.
obj('left hairpin',(-.095,.178,.985),(.045,.008,.008),pin)
# Garment seams and cloth structure on the source model, rigid to their parent torso/hip bones.
seam=solid('soft gray stitch',(.50,.49,.47))
def line(name,points,radius,material,bone,radii=None):
 cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.bevel_depth=radius;cu.bevel_resolution=3
 sp=cu.splines.new('POLY');sp.points.add(len(points)-1)
 for i,(pt,co) in enumerate(zip(sp.points,points)):
  pt.co=(*co,1)
  if radii:pt.radius=radii[i]
 bpy.ops.object.select_all(action='DESELECT');ob=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(ob);ob.data.materials.append(material);bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.convert(target='MESH');ob.select_set(False)
 g=ob.vertex_groups.new(name=bone);g.add([v.index for v in ob.data.vertices],1,'REPLACE');mod=ob.modifiers.new('Armature','ARMATURE');mod.object=rig
 return ob
# Tied, short upward-ended half ponytail, each strand follows the head.
for i in [-1,0,1]:
 line('half ponytail strand '+str(i),[(i*.012,-.200,1.010),(i*.018,-.235,.997),(i*.025,-.258,.966),(i*.026,-.268,.942),(i*.029,-.271,.953)],.018,hair,'J_Bip_C_Head',[.35,1,1.1,.75,.12])
line('ponytail tie',[(.025*math.sin(2*math.pi*i/24),-.229,1.001+.025*math.cos(2*math.pi*i/24)) for i in range(25)],.003,hairtie,'J_Bip_C_Head')
# Fine streaks clarify that the tied shape is made of hair.
hairdetail=solid('Ponytail strand highlight',(.16,.095,.065));hairdetail.use_nodes=True;nn=hairdetail.node_tree.nodes;nn.clear();em=nn.new('ShaderNodeEmission');em.inputs['Color'].default_value=(.16,.095,.065,1);oo=nn.new('ShaderNodeOutputMaterial');hairdetail.node_tree.links.new(em.outputs[0],oo.inputs['Surface'])
for i in [-1,0,1]:
 line('ponytail fine strand '+str(i),[(i*.011,-.270,.985),(i*.013,-.279,.965),(i*.015,-.280,.949)],.001,hairdetail,'J_Bip_C_Head')
# Keep most of the elongated skirt with the hips; retain some original skinning for flex.
body=bpy.data.objects['Body'];skirt_index=body.data.materials.find('F00_001_01_Bottoms_01_CLOTH')
skirt_ids={i for poly in body.data.polygons if poly.material_index==skirt_index for i in poly.vertices};hip=body.vertex_groups['J_Bip_C_Hips']
for vi in skirt_ids:
 vertex=body.data.vertices[vi];old=[(body.vertex_groups[ig.group],ig.weight) for ig in vertex.groups if body.vertex_groups[ig.group].name in rig.data.bones];total=sum(w for _,w in old)
 if total:
  for group,weight in old:group.add([vi],weight/total*.30,'REPLACE')
  hip_current=next((weight/total*.30 for group,weight in old if group.name==hip.name),0)
  hip.add([vi],hip_current+.70,'REPLACE')
# Derive seam positions from the source mesh surface so they remain outside cloth.
from mathutils.bvhtree import BVHTree
body=bpy.data.objects['Body']; verts=[v.co.copy() for v in body.data.vertices]
skirt_idx=body.data.materials.find('F00_001_01_Bottoms_01_CLOTH'); top_idx=body.data.materials.find('F00_001_01_Tops_01_CLOTH')
skirt_faces=[list(poly.vertices) for poly in body.data.polygons if poly.material_index==skirt_idx]
top_faces=[list(poly.vertices) for poly in body.data.polygons if poly.material_index==top_idx]
from mathutils.kdtree import KDTree
skirt_vids=sorted({v for face in skirt_faces for v in face});skirt_tree=KDTree(len(skirt_vids))
for vi in skirt_vids:skirt_tree.insert(verts[vi],vi)
skirt_tree.balance()
skirt_bvh=BVHTree.FromPolygons(verts,skirt_faces); top_bvh=BVHTree.FromPolygons(verts,top_faces); waist_bvh=BVHTree.FromPolygons(verts,skirt_faces+top_faces)
def surface(bvh,angle,z):
 d=Vector((math.sin(angle),math.cos(angle),0)); point,norm,idx,dist=bvh.ray_cast(d*.40+Vector((0,0,z)),-d,1)
 return tuple(point+d*.002) if point else None
placket=[surface(top_bvh,0,z) for z in [.49,.52,.55,.58,.61]]
placket=[pt for pt in placket if pt is not None]
if len(placket)>1: line('blouse button placket',placket,.0008,seam,'J_Bip_C_Chest')
waist=[surface(waist_bvh,2*math.pi*i/64,.465) for i in range(65)]
if all(waist): line('waist seam',waist,.002,seam,'J_Bip_C_Hips')
for a in range(16):
 angle=2*math.pi*a/16
 points=[surface(skirt_bvh,angle,z) for z in [.285,.32,.35,.38,.41,.44,.46]]
 points=[pt for pt in points if pt is not None]
 if len(points)>=2:
  pleat=line('skirt pleat %02d'%a,points,.0014,seam,'J_Bip_C_Hips')
  # Transfer nearby source skirt weights so drawn seams move with the skirt.
  pleat.vertex_groups.clear()
  groups={}
  for vert in pleat.data.vertices:
   co,vi,dist=skirt_tree.find(vert.co)
   for item in body.data.vertices[vi].groups:
    src=body.vertex_groups[item.group].name
    if src not in groups:groups[src]=pleat.vertex_groups.new(name=src)
    groups[src].add([vert.index],item.weight,'REPLACE')
# Soft studio and fixed orthographic camera.
world=bpy.context.scene.world or bpy.data.worlds.new('World');bpy.context.scene.world=world;world.color=(.8,.8,.8)
bpy.ops.object.camera_add();c=bpy.context.object;c.name='CharacterCamera';c.data.type='ORTHO';c.data.ortho_scale=1.4;bpy.context.scene.camera=c
bpy.ops.object.light_add(type='AREA',location=(0,3,4));bpy.context.object.data.energy=300;bpy.context.object.data.size=4
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=True;s.render.resolution_x=512;s.render.resolution_y=512;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.film_transparent=True
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(p,'protagonist_vroid_candidate_v8.blend'))
def cam(loc):c.location=loc;c.rotation_euler=(Vector((0,0,.58))-c.location).to_track_quat('-Z','Y').to_euler()
for name,loc in [('S',(0,5,1.8)),('E',(-5,0,1.8)),('N',(0,-5,1.8)),('W',(5,0,1.8))]:
 cam(loc);s.render.filepath=os.path.join(p,'vroid_candidate_v8_'+name+'.png');bpy.ops.render.render(write_still=True)
