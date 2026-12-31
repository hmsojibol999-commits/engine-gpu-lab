"""Speak each line, then write voice.wav, timeline.json and captions.ass."""
import json, os, sys
sys.path.insert(0, os.environ['MING'])
import torch, torchaudio
from ming_tts import MingTTS

work, device = sys.argv[1], sys.argv[2]
# (stroke, spoken text, caption)
LINES = [
    ('intake', 'Intake. Fresh air and fuel rush in.', 'AIR + FUEL IN'),
    ('compression', 'Compression. The piston squeezes it tight.', 'SQUEEZE'),
    ('power', 'Power. One spark, and it explodes.', 'SPARK = BOOM'),
    ('exhaust', 'Exhaust. The burnt gas is pushed out.', 'GAS OUT'),
]
tts = MingTTS('inclusionAI/Ming-3.0-tts-0.5B', device=device, text_normalization=False)
# parts of the checkpoint load as bfloat16 while the speaker input is float32 (seen on CPU)
tts.model.float()
sr = tts.sample_rate
parts, segs, caps, t = [], [], [], 0.0
for stroke, text, cap in LINES:
    torch.manual_seed(1895)
    w = tts.synthesize(task='IP', text=text, language_id='English', controls={'ip': 'US_James'},
                       use_zero_spk_emb=True, max_length=60).detach().float().cpu()
    w = w.reshape(1, -1) if w.ndim == 1 else w
    voice = w.shape[1] / sr
    if voice < 0.5:
        sys.exit(f'voice too short for line: {text}')
    dur = max(2.4, voice + 0.35)
    pad = torch.zeros(1, round(dur * sr) - w.shape[1])
    parts.append(torch.cat([w, pad], 1))
    segs.append({'stroke': stroke, 'start': t, 'end': t + dur})
    caps.append((t + 0.05, t + dur - 0.05, cap))
    print(f'{stroke}: voice {voice:.2f}s', flush=True)
    t += dur
torchaudio.save(os.path.join(work, 'voice.wav'), torch.cat(parts, 1), sr)

def ts(s):
    c = round(s * 100)
    return f'{c // 360000}:{c // 6000 % 60:02d}:{c // 100 % 60:02d}.{c % 100:02d}'

head = '''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV
Style: C,DejaVu Sans,96,&H0000E5FF,&H00101010,&H80000000,1,1,7,2,2,60,60,300

[Events]
Format: Layer,Start,End,Style,Text
'''
with open(os.path.join(work, 'captions.ass'), 'w') as f:
    f.write(head + ''.join(f'Dialogue: 0,{ts(a)},{ts(b)},C,{c}\n' for a, b, c in caps))
# written last: its presence means the voice step is complete
with open(os.path.join(work, 'timeline.json'), 'w') as f:
    json.dump({'segments': segs, 'duration': t}, f)
print(f'total {t:.2f}s')
