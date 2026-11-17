import bpy,os,random
p=os.path.dirname(os.path.abspath(__file__));bpy.ops.wm.open_mainfile(filepath=os.path.join(p,'protagonist_vroid_candidate.blend'));o=bpy.data.objects['Body'];a=o.data.attributes['leg_skin_mask'];b=o.data.attributes['sock_mask'];l=[v for v in o.data.vertices if .12<v.co.z<.25 and .01<abs(v.co.x)<.11];print('count',len(l));
for v in l[::max(1,len(l)//12)]:print(tuple(round(t,3) for t in v.co),a.data[v.index].value,b.data[v.index].value)
