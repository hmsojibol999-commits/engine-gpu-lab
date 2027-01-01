import bpy, math, sys, os, json, time
from mathutils import Vector

out, assets, mode, wid, wn = sys.argv[sys.argv.index('--')+1:][:5]
wid, wn = int(wid), int(wn)
here = os.path.dirname(os.path.abspath(__file__))
g = {'__name__': 'scene'}
exec(compile(open(os.path.join(here,'scene.py')).read().split('\ndef shot(')[0], 'scene.py', 'exec'), g)
S, cam, co, P, A0, A1 = g['S'], g['cam'], g['co'], g['P'], g['A0'], g['A1']
FPS = 24
TL = json.load(open(os.path.join(assets,'timeline.json')))
TOTAL = int(TL[-1]['end']*FPS)

S.render.use_persistent_data = True
if not os.environ.get('CPU'):
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX','CUDA'):
        try:
            prefs.compute_device_type = kind; prefs.get_devices()
        except Exception:
            continue
        if any(d.type == kind for d in prefs.devices): break
    for d in prefs.devices: d.use = d.type == prefs.compute_device_type
    assert any(d.use for d in prefs.devices), 'no GPU device'
    S.cycles.device = 'GPU'; S.cycles.denoising_use_gpu = True

# remove still airflow, add moving pulses
for o in list(S.collection.objects):
    if o.name.split('.')[0] in ('dash','Cone'): bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8)
base = bpy.context.object; ball = base.data; bpy.data.objects.remove(base)
pulses = []
def path(kind, pts, mat, r, n):
    me = ball.copy(); me.materials.clear(); me.materials.append(mat)
    V = [Vector(p) for p in pts]
    for k in range(n):
        o = bpy.data.objects.new(kind, me); S.collection.objects.link(o)
        pulses.append((o, kind, V, k/n, r))
for a in (-70,-25,20,62,88):
    path('blue', [P(x,r,a) for x,r in ((-1.9,0.72),(-0.8,0.78),(-0.25,0.82),(0.45,0.84),(1.1,0.82),(1.75,0.74),(2.6,0.69))], g['AIRB'], 0.018, 11)
for a in (-45,45):
    path('orange', [P(x,r,a) for x,r in ((-1.9,0.46),(-0.75,0.45),(-0.3,0.47),(0.1,0.34),(0.6,0.34),(0.85,0.345),(1.15,0.33),(1.65,0.4),(2.6,0.32))], g['AIRO'], 0.014, 14)

rot = []
for o in S.collection.objects:
    n = o.name.split('.')[0]; x = o.location.x
    if n in ('fan','spinner','swirl','fanhub'): rot.append((o, o.rotation_euler.x, 70.0, False))
    elif n == 'rotor': rot.append((o, o.rotation_euler.x, 70.0 if x < 0.06 else 130.0, True))
    elif n == 'trot': rot.append((o, o.rotation_euler.x, 130.0 if x < 1.18 else 70.0, True))

fnt = bpy.data.materials['flame'].node_tree
nz = [n for n in fnt.nodes if n.type == 'TEX_NOISE'][0]
geo = [n for n in fnt.nodes if n.type == 'NEW_GEOMETRY'][0]
add = fnt.nodes.new('ShaderNodeVectorMath'); add.operation = 'ADD'
fnt.links.new(geo.outputs['Position'], add.inputs[0]); fnt.links.new(add.outputs[0], nz.inputs['Vector'])

SHOTS = {
 'hero':  (30,10,13.2,(0.35,0,-0.4),70,1.4),
 'hero2': (22,14,12.0,(0.45,0,-0.25),72,1.4),
 'fan':   (66,6,10.5,(-0.6,0,0.05),80,1.0),
 'split': (38,14,8.0,(-0.15,0,0.3),85,1.6),
 'comp':  (20,16,6.0,(0.25,0,0.2),85,2.0),
 'comb':  (18,17,5.2,(0.87,0,0.25),90,2.0),
 'turb':  (8,15,5.6,(1.32,0,0.2),85,2.0),
 'shaft': (10,8,7.6,(0.6,0,0),80,2.0),
 'bypass':(12,19,10.5,(0.4,0,0.35),75,1.6),
}
def flat(s): return [s[0],s[1],s[2],*s[3],s[4],s[5]]

def state(f):
    t = f/FPS
    i = next((k for k,s in enumerate(TL) if t < s['end']), len(TL)-1)
    s = TL[i]
    cur = flat(SHOTS[s['shot']]); prev = flat(SHOTS[TL[max(0,i-1)]['shot']])
    u = min(1.0, (t-s['start'])/0.9); u = u*u*(3-2*u)
    v = [a+(b-a)*u for a,b in zip(prev,cur)]
    yaw = math.radians(v[0] + 2.0*math.sin(t*0.45)); pit = math.radians(v[1]); dist = v[2]; tgt = Vector(v[3:6])
    pos = tgt + Vector((-math.sin(yaw)*math.cos(pit), -math.cos(yaw)*math.cos(pit), math.sin(pit)))*dist
    co.location = pos; co.rotation_euler = (tgt-pos).to_track_quat('-Z','Y').to_euler()
    cam.lens = v[6]; cam.dof.aperture_fstop = v[7]; cam.dof.focus_distance = dist-0.5
    for o, a0, speed, sector in rot:
        a = math.degrees(a0) + speed*t
        if sector: a = A0 + (a-A0) % (A1-A0)
        o.rotation_euler.x = math.radians(a)
    for o, kind, V, ph, r in pulses:
        q = (ph + t*0.22) % 1.0 * (len(V)-1); j = min(int(q), len(V)-2)
        p = V[j].lerp(V[j+1], q-j); d = V[j+1]-V[j]
        o.location = p; o.rotation_euler = d.to_track_quat('X','Z').to_euler()
        o.scale = (r*4.5, r, r)
        o.hide_render = (not s[kind]) or -1.2 < p.x < -0.32
    add.inputs[1].default_value = (-t*0.9, 0.05*math.sin(t*9), t*0.35)

def settings(samples, w, h):
    S.cycles.samples = samples; S.render.resolution_x = w; S.render.resolution_y = h

cfg = os.path.join(assets,'cfg.json')
def render(f, name):
    state(f); S.render.filepath = os.path.join(out, name)
    t0 = time.time(); bpy.ops.render.render(write_still=True); return time.time()-t0

if mode == 'preview':
    settings(48, 1080, 1920)
    marks = [int((s['start']+s['end'])/2*FPS) for s in TL]
    times = [render(marks[k], 'p%d.jpg' % k) for k in (0, 2, 6, 9)]
    per = sum(times[1:])/3
    hours = per*TOTAL/wn/3600
    choice = (48,1080,1920)
    if hours > 8: choice = (24,1080,1920)
    if hours > 16: choice = (24,720,1280)
    json.dump(choice, open(cfg,'w'))
    print('PREVIEW sec/frame', round(per,1), 'frames', TOTAL, 'est_hours', round(hours,1), flush=True)
    print('SETTINGS', choice, flush=True)
else:
    settings(*json.load(open(cfg)))
    todo = list(range(wid, TOTAL, wn))
    t0 = time.time()
    for n, f in enumerate(todo):
        name = 'f%05d.jpg' % f
        if os.path.exists(os.path.join(out,name)): continue
        render(f, name)
        if n % 20 == 0:
            per = (time.time()-t0)/(n+1)
            print('FRAME gpu', wid, n+1, '/', len(todo), 'hours_left', round(per*(len(todo)-n-1)/3600,1), flush=True)
