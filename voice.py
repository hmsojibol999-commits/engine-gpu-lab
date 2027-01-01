import sys, json
import numpy as np, soundfile as sf
from kokoro import KPipeline

T = sys.argv[1]
# (line, camera shot, show blue, show orange)
L = [
 ('Most of the air in this engine never touches the fire.', 'hero', 1, 1),
 ("So what pushes the plane? Let's cut it open.", 'hero2', 0, 0),
 ('This giant fan pulls in a huge amount of air.', 'fan', 1, 0),
 ('Then the air splits into two paths.', 'split', 1, 1),
 ('A small part goes into the core.', 'split', 0, 1),
 ('Here, spinning blades squeeze it tight.', 'comp', 0, 1),
 ('Fuel sprays in, and it burns.', 'comb', 0, 1),
 ('The hot gas rushes through the turbine and spins it.', 'turb', 0, 1),
 ('One turbine drives the compressor.', 'shaft', 0, 0),
 ('Another turns the fan, through a shaft inside a shaft.', 'shaft', 0, 0),
 ('Now watch the other path.', 'bypass', 1, 0),
 ('Most of the air goes around the core.', 'bypass', 1, 0),
 ('It is never burned.', 'bypass', 1, 0),
 ('The fan simply throws it backward.', 'fan', 1, 0),
 ('Air goes back, and the engine moves forward.', 'hero2', 1, 1),
 ('In most airliners, this cool air gives most of the push.', 'bypass', 1, 0),
 ('So the fire has one main job: keep the fan spinning.', 'comb', 0, 1),
 ('Follow for more machines, opened up.', 'hero', 1, 1),
]
p = KPipeline(lang_code='a')
sr = 24000; audio = []; tl = []; t = 0.0
def stamp(s):
    ms = int(round(s*1000))
    return '%02d:%02d:%02d,%03d' % (ms//3600000, ms//60000%60, ms//1000%60, ms%1000)
srt = []
for i, (line, shot, blue, orange) in enumerate(L):
    a = np.concatenate([np.asarray(x[2]) for x in p(line, voice='am_michael', speed=1.02)])
    a = np.concatenate([a, np.zeros(int(sr*0.28), dtype=a.dtype)])
    d = len(a)/sr
    tl.append(dict(start=t, end=t+d, shot=shot, blue=blue, orange=orange))
    srt.append('%d\n%s --> %s\n%s\n' % (i+1, stamp(t), stamp(t+d-0.15), line))
    audio.append(a); t += d
sf.write(T+'/voice.wav', np.concatenate(audio), sr)
json.dump(tl, open(T+'/a/timeline.json','w'))
open(T+'/subs.srt','w').write('\n'.join(srt))
print('VOICE', round(t,1), 'sec')
