"""Compute reference embeddings independently to keep ComfyUI RAM use lower."""
import json, time, urllib.request

base = 'http://127.0.0.1:8194'
def node(name, **inputs): return {'class_type': name, 'inputs': inputs}
graph = {
 '1': node('LoadImage', image='codex_motion_character.png'),
 '2': node('CLIPVisionLoader', clip_name='codex-clip-vision-fp16.safetensors'),
 '3': node('IPAdapterModelLoader', ipadapter_file='ip-adapter_sd15.safetensors'),
 '4': node('IPAdapterEncoder', image=['1',0], clip_vision=['2',0], ipadapter=['3',0], weight=1.0),
 '5': node('IPAdapterSaveEmbeds', embeds=['4',0], filename_prefix='codex_motion_identity_pos'),
 '6': node('IPAdapterSaveEmbeds', embeds=['4',1], filename_prefix='codex_motion_identity_neg'),
}
req = urllib.request.Request(base+'/prompt', data=json.dumps({'prompt':graph}).encode(), headers={'Content-Type':'application/json'})
pid = json.load(urllib.request.urlopen(req))['prompt_id']
print('prompt_id',pid,flush=True)
for _ in range(120):
    result = json.load(urllib.request.urlopen(base+'/history/'+pid))
    if pid in result:
        status = result[pid]['status']
        print(json.dumps(status,ensure_ascii=False))
        if status['status_str'] != 'success': raise SystemExit(1)
        break
    time.sleep(2)
else: raise TimeoutError(pid)
