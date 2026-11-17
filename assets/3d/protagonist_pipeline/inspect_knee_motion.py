import bpy,sys
r=bpy.data.objects['Armature'];s=bpy.context.scene
for name,n in [('walk',24),('run',18)]:
 r.animation_data.action=bpy.data.actions[name]
 for f in range(1,n+1):
  s.frame_set(f);out=[]
  for a in 'LR':
   h=r.pose.bones['J_Bip_'+a+'_UpperLeg'].head;k=r.pose.bones['J_Bip_'+a+'_LowerLeg'].head;out.append(round(k.y-h.y,4))
  print(name,f,*out)
