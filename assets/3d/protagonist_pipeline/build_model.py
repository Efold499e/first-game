import bpy, math, os
from mathutils import Vector
from math import sin, cos, pi

BASE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
for d in bpy.data.materials: bpy.data.materials.remove(d)

def mat(n, rgb, rough=0.9):
    m=bpy.data.materials.new(n); m.diffuse_color=(*rgb,1); m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF'); b.inputs['Base Color'].default_value=(*rgb,1); b.inputs['Roughness'].default_value=rough
    return m
skin=mat('skin warm muted',(.78,.60,.56)); skin_light=mat('skin light',(.86,.69,.64)); hair=mat('deep brown hair',(.105,.072,.068)); hair_hi=mat('hair strands',(.16,.108,.096));
shirt=mat('white cotton blouse',(.83,.82,.79)); skirtmat=mat('white pleated skirt',(.73,.72,.70)); crease=mat('soft pleat edges',(.54,.53,.52)); white=mat('soft white',(.91,.90,.87)); shoe=mat('off white shoes',(.81,.80,.77)); sole=mat('shoe sole',(.68,.67,.65)); eye_white=mat('eye whites',(.91,.87,.84)); iris=mat('warm dark brown eyes',(.19,.125,.105)); pupil=mat('pupils',(.055,.039,.037)); blush=mat('mouth',(.46,.29,.28)); clip=mat('hairpin silver',(.65,.63,.59))

arm_data=bpy.data.armatures.new('ProtagonistRig'); rig=bpy.data.objects.new('ProtagonistRig',arm_data); bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig; rig.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
def bone(n,a,b,parent=None):
    x=arm_data.edit_bones.new(n); x.head=a; x.tail=b
    if parent: x.parent=arm_data.edit_bones[parent]
    return x
bone('root',(0,0,.95),(0,0,1.05)); bone('spine',(0,0,.97),(0,0,1.55),'root'); bone('head',(0,0,1.55),(0,0,2.20),'spine')
for s,k in [('L',1),('R',-1)]:
    bone('upper_arm.'+s,(k*.26,0,1.46),(k*.41,0,1.15),'spine')
    bone('forearm.'+s,(k*.41,0,1.15),(k*.45,-.02,.90),'upper_arm.'+s)
    bone('thigh.'+s,(k*.12,0,.98),(k*.14,0,.53),'root')
    bone('shin.'+s,(k*.14,0,.53),(k*.14,0,.15),'thigh.'+s)
    bone('foot.'+s,(k*.14,0,.15),(k*.14,-.20,.08),'shin.'+s)
bpy.ops.object.mode_set(mode='OBJECT'); rig.show_in_front=True; rig.select_set(False)

def bind(obj,bn):
    bpy.context.view_layer.objects.active=obj; obj.select_set(True); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); obj.select_set(False)
    g=obj.vertex_groups.new(name=bn); g.add([v.index for v in obj.data.vertices],1.0,'REPLACE'); mod=obj.modifiers.new('Rig','ARMATURE'); mod.object=rig
    return obj

def uv(n,loc,sc,m,bn,seg=32,rings=20,rot=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=rings,location=loc); o=bpy.context.object; o.name=n; o.scale=sc
    if rot: o.rotation_euler=rot
    o.data.materials.append(m)
    for p in o.data.polygons: p.use_smooth=True
    return bind(o,bn)
def tube(n,pts,r,m,bn):
    cu=bpy.data.curves.new(n,'CURVE'); cu.dimensions='3D'; cu.resolution_u=16; cu.bevel_depth=r; cu.bevel_resolution=3
    spl=cu.splines.new('BEZIER'); spl.bezier_points.add(len(pts)-1)
    for p,co in zip(spl.bezier_points,pts): p.co=co; p.handle_left_type='AUTO'; p.handle_right_type='AUTO'
    o=bpy.data.objects.new(n,cu); bpy.context.collection.objects.link(o); o.data.materials.append(m); bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.convert(target='MESH'); o.select_set(False); return bind(o,bn)
def loft(n,levels,m,bn,segments=48,pleats=0):
    verts=[]; faces=[]
    for z,rx,ry in levels:
        for i in range(segments):
            a=2*pi*i/segments; f=1+pleats*cos(12*a); verts.append((rx*cos(a)*f,ry*sin(a)*f,z))
    for j in range(len(levels)-1):
        for i in range(segments): a=j*segments+i; b=j*segments+(i+1)%segments; faces.append((a,b,b+segments,a+segments))
    faces += [tuple(reversed(range(segments))),tuple((len(levels)-1)*segments+i for i in range(segments))]
    me=bpy.data.meshes.new(n); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new(n,me); bpy.context.collection.objects.link(o); me.materials.append(m)
    for p in me.polygons: p.use_smooth=True
    bevel=o.modifiers.new('soft cloth edge','BEVEL'); bevel.width=.012; bevel.segments=2
    return bind(o,bn)
def ellipsoid_between(n,a,b,r1,r2,m,bn):
    mid=(Vector(a)+Vector(b))/2; length=(Vector(b)-Vector(a)).length; direction=Vector(b)-Vector(a)
    o=uv(n,mid,(r1,r2,length/2),m,bn)
    # previous bind applies transform, so rotate entire mesh about midpoint
    for v in o.data.vertices: v.co = mid + direction.to_track_quat('Z','Y') @ (v.co-mid)
    return o

# Legs and dress are separate for later adjustments.
for s,k in [('L',1),('R',-1)]:
    ellipsoid_between('thigh '+s,(k*.12,0,.93),(k*.14,0,.50),.115,.11,skin,'thigh.'+s)
    ellipsoid_between('calf '+s,(k*.14,0,.55),(k*.14,0,.18),.09,.085,skin_light,'shin.'+s)
    uv('sock '+s,(k*.14,0,.18),(.094,.09,.16),white,'shin.'+s)
    uv('sole '+s,(k*.14,-.075,.061),(.115,.20,.06),sole,'foot.'+s)
    uv('sneaker '+s,(k*.14,-.075,.105),(.112,.19,.083),shoe,'foot.'+s)
    for y in [-.11,-.06,-.01]: tube('lace '+s,[(k*.09,y,.178),(k*.19,y,.178)],.007,white,'foot.'+s)
# skirt pleats and blouse
loft('pleated skirt',[(.67,.34,.24),(.70,.34,.24),(.95,.255,.20),(1.08,.23,.18)],skirtmat,'root',pleats=.045)
loft('blouse',[(1.02,.235,.175),(1.14,.25,.18),(1.39,.285,.195),(1.47,.265,.18),(1.52,.19,.15)],shirt,'spine')
loft('waistband',[(.99,.248,.19),(1.055,.244,.185)],white,'root')
# front placket and collar
for z in [1.15,1.24,1.33,1.41]: uv('shirt button',(0,-.187,z),(.011,.008,.011),sole,'spine',16,8)
tube('shirt front seam',[(0,-.184,1.08),(0,-.192,1.42)],.006,white,'spine')
for k in [-1,1]: tube('collar '+str(k),[(k*.025,-.14,1.50),(k*.105,-.20,1.41),(k*.16,-.17,1.47)],.012,white,'spine')
for s,k in [('L',1),('R',-1)]:
    ellipsoid_between('sleeve '+s,(k*.245,0,1.46),(k*.35,0,1.25),.135,.12,shirt,'upper_arm.'+s)
    ellipsoid_between('upper arm '+s,(k*.34,0,1.27),(k*.41,0,1.13),.087,.08,skin,'upper_arm.'+s)
    ellipsoid_between('forearm '+s,(k*.41,0,1.15),(k*.45,-.02,.91),.073,.072,skin_light,'forearm.'+s)
    uv('hand '+s,(k*.45,-.02,.90),(.075,.075,.10),skin_light,'forearm.'+s)
# Neck and head
uv('neck',(0,0,1.53),(.105,.105,.14),skin,'head')
uv('hair back',(0,.06,1.98),(.44,.31,.48),hair,'head',48,32)
uv('face',(0,-.095,2.00),(.385,.255,.402),skin_light,'head',48,32)
for k in [-1,1]:
    uv('ear '+str(k),(k*.37,-.035,1.99),(.065,.055,.09),skin_light,'head')
    uv('side hair '+str(k),(k*.365,-.015,1.86),(.105,.23,.32),hair,'head')
    # large, soft anime eyes with dark upper lash
    uv('eye white '+str(k),(k*.165,-.328,2.015),(.111,.026,.074),eye_white,'head')
    uv('iris '+str(k),(k*.165,-.352,2.014),(.061,.016,.068),iris,'head')
    uv('pupil '+str(k),(k*.165,-.366,2.016),(.028,.009,.045),pupil,'head')
    uv('eye glint '+str(k),(k*.18,-.375,2.042),(.014,.006,.014),white,'head',16,8)
    tube('upper lash '+str(k),[(k*.065,-.345,2.055),(k*.16,-.35,2.092),(k*.255,-.322,2.053)],.012,hair,'head')
    tube('brow '+str(k),[(k*.09,-.326,2.16),(k*.16,-.34,2.18),(k*.235,-.32,2.16)],.008,hair_hi,'head')
tube('mouth',[(-.045,-.349,1.89),(0,-.360,1.882),(.045,-.349,1.89)],.007,blush,'head')
# Hairline: layered bangs, simple lock geometry
for i,(x,z,sz,ang) in enumerate([(-.29,2.25,.23,-.18),(-.19,2.30,.21,-.12),(-.08,2.32,.20,-.08),(.045,2.32,.21,.08),(.17,2.30,.23,.15),(.28,2.27,.24,.2)]):
    uv('fringe lock %d'%i,(x,-.275,z),(.095,.11,sz),hair,'head',rot=(0,ang,0))
# half-up ponytail behind head
uv('half up hair tie',(0,.352,2.12),(.09,.06,.09),hair_hi,'head')
uv('short half ponytail',(0,.42,2.00),(.14,.12,.22),hair,'head',rot=(.18,0,0))
for k in [-1,1]: tube('pony tip '+str(k),[(k*.04,.45,2.03),(k*.11,.47,1.87),(k*.13,.42,1.81)],.027,hair,'head')
# soft white beret, tilted as reference
uv('beret brim',(0,.015,2.37),(.45,.33,.075),white,'head',rot=(0,.13,0))
uv('beret crown',(.015,.035,2.42),(.405,.30,.14),shirt,'head',rot=(0,.13,0))
uv('beret tip',(.05,.04,2.555),(.025,.025,.018),white,'head')
# clip on character left, visible front
for j in [0,1]: tube('left hair clip '+str(j),[(.205,-.367,2.245+j*.018),(.29,-.325,2.26+j*.018)],.009,clip,'head')

# camera / lights
world=bpy.context.scene.world or bpy.data.worlds.new('World'); bpy.context.scene.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(0.65,.65,.65,1); world.node_tree.nodes['Background'].inputs[1].default_value=.8
bpy.ops.object.light_add(type='AREA', location=(-3,-5,7)); key=bpy.context.object; key.name='Large softbox'; key.data.energy=450; key.data.shape='DISK'; key.data.size=7
bpy.ops.object.light_add(type='AREA', location=(3,2,5)); fill=bpy.context.object; fill.name='Fill'; fill.data.energy=260; fill.data.size=6
bpy.ops.object.camera_add(); cam=bpy.context.object; cam.name='OrthoCamera'; cam.data.type='ORTHO'; cam.data.ortho_scale=3.15; bpy.context.scene.camera=cam
scene=bpy.context.scene; scene.render.engine='CYCLES'; scene.cycles.samples=24; scene.cycles.use_denoising=True
scene.render.resolution_x=512; scene.render.resolution_y=512; scene.render.resolution_percentage=100; scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGBA'; scene.render.film_transparent=True
scene.view_settings.view_transform='AgX'; scene.render.image_settings.color_depth='8'
def cam_to(loc):
    cam.location=loc; cam.rotation_euler=(Vector((0,0,1.27))-cam.location).to_track_quat('-Z','Y').to_euler()
cam_to((0,-7,3.2))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BASE,'protagonist_model_draft.blend'))
for name,loc in [('S',(0,-7,3.2)),('E',(7,0,3.2)),('N',(0,7,3.2)),('W',(-7,0,3.2))]:
    cam_to(loc); scene.render.filepath=os.path.join(BASE,'draft_'+name+'.png'); bpy.ops.render.render(write_still=True)
