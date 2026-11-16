"""Run one CC0-pose-guided protagonist experiment through local ComfyUI."""
import argparse, json, shutil, time, urllib.request
from pathlib import Path
from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument('frame', type=int, choices=range(8))
parser.add_argument('--denoise', type=float, default=0.58)
parser.add_argument('--strength', type=float, default=0.85)
parser.add_argument('--legs-only', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
input_dir = Path('D:/ComfyUI/input')
guide = root / f'assets/references/motion/chibi_pose_guides/walk_forwards_kinemiq_cc0_LEFT_{args.frame:02}.png'
target = f'codex_motion_pose_{args.frame:02}.png'
shutil.copyfile(guide, input_dir / target)
def node(name, **inputs): return {'class_type': name, 'inputs': inputs}
p = {
 '1': node('CheckpointLoaderSimple', ckpt_name='codex-motion-sd15-fp16.safetensors'),
 '2': node('IPAdapterLoadEmbeds', embeds='codex_motion_identity_pos.ipadpt'),
 '3': node('IPAdapterModelLoader', ipadapter_file='ip-adapter_sd15.safetensors'),
 '4': node('LoadImage', image='codex_motion_character.png'),
 '15': node('IPAdapterLoadEmbeds', embeds='codex_motion_identity_neg.ipadpt'),
 '5': node('IPAdapterEmbeds', model=['1',0], ipadapter=['3',0], pos_embed=['2',0], neg_embed=['15',0], weight=0.85, weight_type='linear', start_at=0.0, end_at=1.0, embeds_scaling='V only'),
 '6': node('CLIPTextEncode', clip=['1',1], text='full body side view chibi anime girl walking left, white beret, dark brown short hair with small ponytail, white blouse and white skirt, white shoes, soft painterly illustration, plain white background'),
 '7': node('CLIPTextEncode', clip=['1',1], text='photograph, realistic, extra legs, extra arms, deformed, multiple characters, cropped, text, watermark'),
 '8': node('ControlNetLoader', control_net_name='codex-t2i-openpose-fp16.safetensors'),
 '9': node('LoadImage', image=target),
 '10': node('ControlNetApplyAdvanced', positive=['6',0], negative=['7',0], control_net=['8',0], image=['9',0], strength=args.strength, start_percent=0.0, end_percent=1.0),
 '11': node('VAEEncode', pixels=['4',0], vae=['1',2]),
 '12': node('KSampler', model=['5',0], positive=['10',0], negative=['10',1], latent_image=['11',0], seed=845719, steps=20, cfg=6.0, sampler_name='euler', scheduler='normal', denoise=args.denoise),
 '13': node('VAEDecode', samples=['12',0], vae=['1',2]),
 '14': node('SaveImage', images=['13',0], filename_prefix=f'codex_motion_pose_{args.frame:02}'),
}
if args.legs_only:
    mask = Image.new('RGB', (384,512), 'black')
    for y in range(275,512):
        v = min(255, int((y-275)*255/45))
        for x in range(384): mask.putpixel((x,y),(v,v,v))
    mask.save(input_dir / 'codex_motion_legs_mask.png')
    p['16'] = node('LoadImage', image='codex_motion_legs_mask.png')
    p['17'] = node('ImageToMask', image=['16',0], channel='red')
    p['18'] = node('SetLatentNoiseMask', samples=['11',0], mask=['17',0])
    p['12']['inputs']['latent_image'] = ['18',0]
    p['14']['inputs']['filename_prefix'] = f'codex_motion_legs_{args.frame:02}'
base = 'http://127.0.0.1:8194'
req = urllib.request.Request(base+'/prompt',data=json.dumps({'prompt':p}).encode(),headers={'Content-Type':'application/json'})
pid = json.load(urllib.request.urlopen(req))['prompt_id']
print('prompt_id', pid, flush=True)
for _ in range(180):
    hist = json.load(urllib.request.urlopen(base+'/history/'+pid))
    if pid in hist:
        result = hist[pid]
        print(json.dumps({'status':result['status'],'outputs':result.get('outputs',{})},ensure_ascii=False))
        if result['status']['status_str'] != 'success': raise SystemExit(1)
        break
    time.sleep(2)
else: raise TimeoutError(pid)
