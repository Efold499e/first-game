import bpy,os,json
rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];sc=bpy.context.scene;keys=body.data.shape_keys.key_blocks;report={}
for action,n in [('walk',24),('run',18)]:
 rig.animation_data.action=bpy.data.actions[action];out=[]
 for i in range(n*2+1):
  f=1+i*.5;sc.frame_set(int(f),subframe=f%1);bpy.context.view_layer.update();out.append([float(keys['skirt_clear_L'].value),float(keys['skirt_clear_R'].value)])
 report[action]={'samples_half_source_frame':out,'max_step':max(abs(out[i][j]-out[i-1][j]) for i in range(1,len(out)) for j in range(2)),'seam_error':max(abs(out[0][j]-out[-1][j]) for j in range(2))}
print(json.dumps({k:{'max_step':v['max_step'],'seam_error':v['seam_error']} for k,v in report.items()},indent=2));p=os.path.dirname(bpy.data.filepath);open(os.path.join(p,'v10_skirt_driver_audit.json'),'w').write(json.dumps(report,indent=2))
