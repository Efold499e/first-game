"""Experimental ComfyUI line-art pose control; not a production animation."""
import json
import time
import urllib.request
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
INPUT = Path('D:/ComfyUI/input')
BASE = 'http://127.0.0.1:8194'

def prepare():
    s = Image.open(ROOT / 'assets/drafts/lab/protagonist-side-walk-v4-edited.png').convert('RGB')
    s = s.crop((0, 0, s.width // 4, s.height))
    a = np.asarray(s).copy()
    mask = (a[:,:,1] > 140) & (a[:,:,1] > a[:,:,0]*1.4) & (a[:,:,1] > a[:,:,2]*1.4)
    a[mask] = 255
    Image.fromarray(a).resize((384, 512)).save(INPUT / 'codex_motion_character.png')
    g = Image.open(ROOT / 'assets/references/motion/walkcycle_robin_lamb_cc0.png').convert('RGB')
    g = g.crop((40, 48, 165, 231)).resize((384, 512))
    edge = cv2.Canny(np.array(g), 45, 110)
    Image.fromarray(255-edge).convert('RGB').save(INPUT / 'codex_motion_guide.png')

def node(cls, **kwargs):
    return {'class_type': cls, 'inputs': kwargs}

prepare()
p = {
 '1': node('CheckpointLoaderSimple', ckpt_name='codex-motion-sd15-fp16.safetensors'),
 '2': node('IPAdapterLoadEmbeds', embeds='codex_motion_identity_pos.ipadpt'),
 '3': node('IPAdapterModelLoader', ipadapter_file='ip-adapter_sd15.safetensors'),
 '4': node('LoadImage', image='codex_motion_character.png'),
 '15': node('IPAdapterLoadEmbeds', embeds='codex_motion_identity_neg.ipadpt'),
 '5': node('IPAdapterEmbeds', model=['1',0], ipadapter=['3',0], pos_embed=['2',0], neg_embed=['15',0], weight=0.85, weight_type='linear', start_at=0.0, end_at=1.0, embeds_scaling='V only'),
 '6': node('CLIPTextEncode', clip=['1',1], text='full body side view chibi anime girl walking left, white beret, dark brown short hair with small ponytail, white blouse and white skirt, white shoes, soft painterly illustration, plain white background'),
 '7': node('CLIPTextEncode', clip=['1',1], text='photograph, realistic, extra legs, extra arms, deformed, multiple characters, cropped, text, watermark'),
 '8': node('ControlNetLoader', control_net_name='codex-lineart-fp16.safetensors'),
 '9': node('LoadImage', image='codex_motion_guide.png'),
 '10': node('ControlNetApplyAdvanced', positive=['6',0], negative=['7',0], control_net=['8',0], image=['9',0], strength=0.65, start_percent=0.0, end_percent=0.8),
 '11': node('VAEEncode', pixels=['4',0], vae=['1',2]),
 '12': node('KSampler', model=['5',0], positive=['10',0], negative=['10',1], latent_image=['11',0], seed=845719, steps=20, cfg=6.0, sampler_name='euler', scheduler='normal', denoise=0.42),
 '13': node('VAEDecode', samples=['12',0], vae=['1',2]),
 '14': node('SaveImage', images=['13',0], filename_prefix='codex_motion_lineart_test'),
}
request = urllib.request.Request(BASE + '/prompt', data=json.dumps({'prompt':p}).encode(), headers={'Content-Type':'application/json'})
try:
    response = json.load(urllib.request.urlopen(request))
except urllib.error.HTTPError as e:
    print(e.read().decode()); raise
pid = response['prompt_id']
print('prompt_id', pid, flush=True)
for _ in range(180):
    history = json.load(urllib.request.urlopen(BASE + '/history/' + pid))
    if pid in history:
        result = history[pid]
        print(json.dumps({'status': result['status'], 'outputs': result.get('outputs', {})}, ensure_ascii=False))
        if result['status']['status_str'] != 'success':
            raise SystemExit(1)
        break
    time.sleep(2)
else:
    raise TimeoutError(pid)
