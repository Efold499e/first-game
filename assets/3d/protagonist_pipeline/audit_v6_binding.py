import bpy, os, json, math
from mathutils import Vector, Quaternion
p=os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'protagonist_vroid_candidate_v6.blend'))
rig=bpy.data.objects['Armature']; report=[]
for o in bpy.data.objects:
 if o.type!='MESH':continue
 arms=[m for m in o.modifiers if m.type=='ARMATURE' and m.object==rig]
 valid=set(g.index for g in o.vertex_groups if g.name in rig.data.bones)
 unweighted=sum(1 for v in o.data.vertices if sum(gg.weight for gg in v.groups if gg.group in valid)<1e-5)
 report.append({'mesh':o.name,'vertices':len(o.data.vertices),'armature_modifiers':len(arms),'unweighted':unweighted})
print('BIND_REPORT',json.dumps(report,ensure_ascii=False))
with open(os.path.join(p,'v6_bind_audit.json'),'w',encoding='utf8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
# Static tests: raising arm, bending knee, turning head; world axis expressed in local bone basis.
def rotate(name,axis,angle):
 pb=rig.pose.bones[name];q=pb.bone.matrix_local.to_quaternion();pb.rotation_mode='QUATERNION';pb.rotation_quaternion=pb.rotation_quaternion @ (q.inverted() @ Quaternion(axis,angle) @ q)
rotate('J_Bip_L_UpperArm',(1,0,0),-.65)
rotate('J_Bip_L_LowerArm',(1,0,0),.5)
rotate('J_Bip_R_UpperLeg',(1,0,0),.45)
rotate('J_Bip_R_LowerLeg',(1,0,0),-.7)
rotate('J_Bip_C_Head',(0,0,1),.18)
bpy.context.view_layer.update()
scene=bpy.context.scene;c=scene.camera
for name,loc in [('S',(0,5,1.8)),('E',(-5,0,1.8)),('N',(0,-5,1.8)),('W',(5,0,1.8))]:
 c.location=loc;c.rotation_euler=(Vector((0,0,.58))-c.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=os.path.join(p,'v6_binding_pose_'+name+'.png');bpy.ops.render.render(write_still=True)
