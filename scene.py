"""Four-stroke engine cutaway, animated. blender -b -P scene.py -- WORK FRAMES probe|INDEX TOTAL"""
import bpy, bmesh, math, sys, os, time, json, random
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
work, frames = args[0], args[1]
assets = os.path.join(work, 'assets')
FPS, SCALE, SAMPLES = (int(os.environ[k]) for k in ('FPS', 'SCALE', 'SAMPLES'))
TL = json.load(open(os.path.join(work, 'timeline.json')))
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def mat(name, col, metal=1.0, rough=0.35, bump=0.15, scale=14, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_fake_user = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Metallic'].default_value = metal
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8
    nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.3; mr.inputs['From Max'].default_value = 0.7
    mr.inputs['To Min'].default_value = rough*0.7; mr.inputs['To Max'].default_value = min(1, rough*1.4)
    nt.links.new(n.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], b.inputs['Roughness'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.03
    nt.links.new(n.outputs['Fac'], bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    if emit:
        b.inputs['Emission Color'].default_value = (*col, 1)
        b.inputs['Emission Strength'].default_value = emit
    return m

ALU = mat('alu', (0.55,0.57,0.6), rough=0.42, bump=0.35, scale=22)
STEEL = mat('steel', (0.42,0.43,0.45), rough=0.24, bump=0.08)
DARK = mat('iron', (0.07,0.075,0.085), rough=0.45, bump=0.3, scale=30)
CUT = mat('cut', (0.55,0.03,0.015), metal=0.3, rough=0.32, bump=0.05)
BRASS = mat('brass', (0.75,0.48,0.16), rough=0.28)
GOLD = mat('piston', (0.68,0.66,0.62), rough=0.2, bump=0.1, scale=40)
CERAM = mat('ceramic', (0.85,0.83,0.78), metal=0, rough=0.15, bump=0.02)
AIR = mat('air', (0.08,0.45,1.0), metal=0, rough=0.5, emit=2.5)
SMOKE = mat('smoke', (0.3,0.3,0.32), metal=0, rough=0.7, emit=0.25)

def flame_mat():
    m = bpy.data.materials.new('flame'); m.use_nodes = True; m.use_fake_user = True
    nt = m.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF'])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.name = 'move'
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 3.2; n.inputs['Detail'].default_value = 6
    ramp = nt.nodes.new('ShaderNodeValToRGB'); e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.42, (0,0,0,1)
    e[1].position, e[1].color = 0.68, (1.0,0.55,0.08,1)
    e.new(0.53).color = (0.8,0.08,0.005,1)
    em = nt.nodes.new('ShaderNodeEmission'); em.name = 'glow'
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], n.inputs['Vector'])
    nt.links.new(n.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Volume'])
    return m
FLAME = flame_mat()

def obj(name, verts, faces, m, fmat=None, bevel=0.018):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o)
    me.materials.append(m)
    if fmat:
        me.materials.append(CUT)
        for i in fmat: me.polygons[i].material_index = 1
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    if bevel:
        md = o.modifiers.new('bev', 'BEVEL'); md.width = bevel; md.segments = 3; md.limit_method = 'ANGLE'
    return o

def prism(name, pts, y0, y1, m, bevel=0.018, cutfront=False):
    n = len(pts)
    v = [(x,y0,z) for x,z in pts] + [(x,y1,z) for x,z in pts]
    f = [tuple(range(n)), tuple(range(2*n-1, n-1, -1))]
    f += [(i, (i+1)%n, (i+1)%n+n, i+n) for i in range(n)]
    return obj(name, v, f, m, [0] if cutfront else None, bevel)

def halfring(name, ri, ro, z0, z1, m, seg=64):
    v = []; f = []
    for i in range(seg+1):
        a = math.pi*i/seg
        for r,z in ((ri,z0),(ro,z0),(ro,z1),(ri,z1)):
            v.append((r*math.cos(a), r*math.sin(a), z))
    for i in range(seg):
        for k in range(4):
            f.append((i*4+k, i*4+(k+1)%4, (i+1)*4+(k+1)%4, (i+1)*4+k))
    f.append((0,1,2,3)); f.append((seg*4+3,seg*4+2,seg*4+1,seg*4))
    return obj(name, v, f, m, [len(f)-2, len(f)-1], 0.012)

def cyl(name, r, p0, p1, m, verts=48, bevel=0.012):
    p0, p1 = Vector(p0), Vector(p1); d = p1-p0
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(p0+p1)/2)
    o = bpy.context.object; o.name = name
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z','Y')
    o.data.materials.append(m)
    if bevel:
        md = o.modifiers.new('bev','BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'
    return o

def torus(r, t, loc, m, rx=0):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=t, major_segments=72, location=loc, rotation=(rx,0,0))
    o = bpy.context.object; o.data.materials.append(m); return o

def circle(cx, cz, r, a0=0, a1=360, n=40):
    return [(cx+r*math.cos(math.radians(a0+(a1-a0)*i/n)), cz+r*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]

def curve(name, pts, radius, m, kind):
    c = bpy.data.curves.new(name,'CURVE'); c.dimensions = '3D'; c.bevel_depth = radius; c.bevel_resolution = 8; c.use_fill_caps = True
    sp = c.splines.new(kind)
    if kind == 'BEZIER':
        sp.bezier_points.add(len(pts)-1)
        for p, co in zip(sp.bezier_points, pts):
            p.co = co; p.handle_left_type = p.handle_right_type = 'AUTO'
    else:
        sp.points.add(len(pts)-1)
        for p, co in zip(sp.points, pts): p.co = (*co, 1)
    o = bpy.data.objects.new(name, c); S.collection.objects.link(o); c.materials.append(m)

def spring(x, z0, z1):
    curve('spring', [(x+0.15*math.cos(a), 0.15*math.sin(a), z0+(z1-z0)*a/(12*math.pi))
                     for a in (i/259*12*math.pi for i in range(260))], 0.032, DARK, 'POLY')

R, L = 0.6, 1.8

def lift_at(theta, peak):
    phi = math.radians(((theta - peak + 360) % 720 - 360) / 2)
    return 0.17 * max(0.0, math.cos(phi))**3, phi

def build(theta, stroke, u):
    for o in list(bpy.data.objects):
        if o.type != 'CAMERA' and not o.get('keep'): bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)
    t = math.radians(theta)
    px, pz = R*math.sin(t), R*math.cos(t)
    wz = pz + math.sqrt(L*L-px*px)
    halfring('liner', 0.76, 0.84, 0.95, 3.15, STEEL)
    halfring('barrel', 0.84, 0.98, 1.0, 3.15, ALU)
    for i in range(11):
        z = 1.22+i*0.17
        halfring('fin', 0.98, 1.28+0.012*i, z, z+0.055, ALU)
    prism('back', circle(0,0,1.32), 0.56, 0.72, DARK)
    prism('wall', circle(0,0,1.32,128,412,80)+circle(0,0,1.12,412,128,80), -0.05, 0.56, ALU, 0.02, True)
    for a in (150,190,230,270,310,350,390):
        x, z = 1.22*math.cos(math.radians(a)), 1.22*math.sin(math.radians(a))
        cyl('washer', 0.085, (x,-0.08,z), (x,-0.05,z), STEEL)
        cyl('bolt', 0.058, (x,-0.15,z), (x,-0.07,z), DARK, 6)
    for sx in (-1,1):
        prism('foot', [(sx*0.55,-1.55),(sx*1.45,-1.55),(sx*1.45,-1.36),(sx*1.0,-0.85),(sx*0.55,-1.2)], 0.0, 0.62, DARK, 0.03)
    teeth = []
    for i in range(180):
        a = math.radians(i*2) - t; r = 1.62 if (i%4) < 2 else 1.54
        teeth.append((r*math.cos(a), r*math.sin(a)))
    prism('flywheel', teeth, 0.8, 0.98, STEEL, 0.008)
    base = math.degrees(math.atan2(pz,px))
    for y0,y1 in ((-0.34,-0.18),(0.18,0.34)):
        prism('web', circle(0,0,0.92,base+115,base+245,30)+circle(px,pz,0.27,base-90,base+90,20), y0, y1, STEEL, 0.03)
    cyl('crankpin', 0.17, (px,-0.44,pz), (px,0.4,pz), GOLD)
    cyl('journal', 0.27, (0,0.18,0), (0,1.05,0), STEEL)
    cyl('nose', 0.2, (0,-0.5,0), (0,-0.3,0), STEEL)
    cyl('nut', 0.13, (0,-0.6,0), (0,-0.49,0), BRASS, 6)
    d = Vector((-px, wz-pz)).normalized(); n = Vector((-d.y, d.x))
    a, b = Vector((px,pz)), Vector((0,wz))
    rod = [a+n*0.2+d*0.22, b+n*0.12-d*0.15, b-n*0.12-d*0.15, a-n*0.2+d*0.22]
    prism('rod', [(p.x,p.y) for p in rod], -0.1, 0.1, ALU, 0.04)
    for y in (-0.135,0.135):
        prism('rib', [(p.x,p.y) for p in (a+n*0.05+d*0.3, b+n*0.03-d*0.22, b-n*0.03-d*0.22, a-n*0.05+d*0.3)], y-0.03, y+0.03, STEEL)
    for (cx,cz,r) in ((px,pz,0.29),(0,wz,0.2)):
        torus(r-0.06, 0.075, (cx,-0.08,cz), ALU, math.pi/2)
        torus(r-0.125, 0.025, (cx,-0.14,cz), BRASS, math.pi/2)
    for s in (-1,1):
        q = a+n*0.29*s
        cyl('capbolt', 0.055, (q.x,-0.2,q.y), (q.x,-0.02,q.y), DARK, 6)
    top = wz+0.45
    cyl('crown', 0.748, (0,0,wz+0.12), (0,0,top), GOLD, 96, 0.04)
    halfring('skirt', 0.62, 0.745, wz-0.36, wz+0.14, GOLD)
    for k in (0.37,0.29,0.19):
        torus(0.748, 0.022, (0,0,wz+k), DARK)
    cyl('wrist', 0.11, (0,-0.3,wz), (0,0.66,wz), STEEL)
    prism('head', [(-1.2,3.15),(1.2,3.15),(1.2,3.85),(0.95,4.05),(-0.95,4.05),(-1.2,3.85)], 0.24, 1.0, ALU, 0.05, True)
    for x0,x1 in ((-0.98,-0.64),(-0.1,0.1),(0.64,0.98)):
        prism('seat', [(x0,3.15),(x1,3.15),(x1,3.27),(x0,3.27)], -0.02, 0.24, ALU, 0.012, True)
    for x,peak,sx in ((-0.37,90,-1),(0.37,630,1)):
        lift, phi = lift_at(theta, peak)
        z = 3.19-lift
        cyl('vface', 0.26, (x,0,z-0.035), (x,0,z+0.015), STEEL)
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.26, radius2=0.06, depth=0.13, location=(x,0,z+0.08))
        bpy.context.object.data.materials.append(STEEL)
        cyl('stem', 0.055, (x,0,z+0.1), (x,0,4.35-lift), GOLD)
        cyl('guide', 0.095, (x,0,3.3), (x,0,3.55), BRASS)
        spring(x, 3.57, 4.14-lift)
        cyl('retainer', 0.19, (x,0,4.14-lift), (x,0,4.22-lift), DARK)
        cam = []
        for i in range(72):
            q = i*math.pi/36; r = 0.17+0.17*max(0,math.cos(q))**3
            cam.append((x+r*math.cos(q-math.pi/2+phi), 4.52+r*math.sin(q-math.pi/2+phi)))
        prism('cam', cam, -0.13, 0.13, STEEL, 0.02)
        cyl('camshaft', 0.085, (x,-0.22,4.52), (x,0.8,4.52), DARK)
        # bearing tower so the camshaft is carried by the head
        prism('tower', [(x-0.16,4.0),(x+0.16,4.0),(x+0.13,4.66),(x-0.13,4.66)], 0.42, 0.66, ALU, 0.04)
        torus(0.1, 0.04, (x,0.41,4.52), BRASS, math.pi/2)
        pm = ALU if sx < 0 else DARK
        curve('port', [(sx*0.8,0.55,3.5),(sx*1.45,0.5,3.55),(sx*2.2,0.5,3.2),(sx*4.5,0.6,3.0)], 0.23, pm, 'BEZIER')
        torus(0.25, 0.06, (sx*1.22,0.53,3.54), STEEL, 0).rotation_euler = (0, math.pi/2, 0)
    cyl('tip', 0.022, (0,-0.03,2.99), (0,-0.03,3.2), STEEL)
    cyl('thread', 0.085, (0,-0.03,3.18), (0,-0.03,3.62), STEEL)
    for i in range(9): torus(0.087, 0.012, (0,-0.03,3.22+i*0.045), DARK)
    cyl('hex', 0.14, (0,-0.03,3.62), (0,-0.03,3.8), STEEL, 6, 0.02)
    cyl('insul', 0.085, (0,-0.03,3.8), (0,-0.03,4.22), CERAM)
    for i in range(4): torus(0.085, 0.018, (0,-0.03,3.88+i*0.075), CERAM)
    cyl('term', 0.055, (0,-0.03,4.22), (0,-0.03,4.34), BRASS)

    lo, hi = top+0.03, 3.13
    if stroke == 'power':
        heat = max(0.0, 1.0-u)**0.7
        if heat > 0.02:
            halfring_o = halfring('fire', 0.001, 0.74, lo, max(lo+0.06, hi), FLAME)
            halfring_o.data.materials.clear(); halfring_o.data.materials.append(FLAME); halfring_o.modifiers.clear()
            FLAME.node_tree.nodes['move'].inputs['Location'].default_value = (0, 0, -u*2.5)
            FLAME.node_tree.nodes['glow'].inputs['Strength'].default_value = 22*heat
            li = bpy.data.lights.new('boom','POINT'); li.energy = 160*heat; li.color = (1,0.35,0.08); li.shadow_soft_size = 0.15
            o = bpy.data.objects.new('boom', li); S.collection.objects.link(o); o.location = (0,-0.15,3.02)
        return
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    me = bpy.data.meshes.new('dot'); bm.to_mesh(me); bm.free()
    me.materials.append(SMOKE if stroke == 'exhaust' else AIR)
    def dot(p, r):
        o = bpy.data.objects.new('g', me); S.collection.objects.link(o); o.location = p; o.scale = (r,r,r)
    rnd = random.Random(7)
    inside = int(380*min(1.0, u*1.4)) if stroke == 'intake' else int(380*(1-u*0.85)) if stroke == 'exhaust' else 380
    for i in range(380):
        x, y, h, r, ph = rnd.uniform(-0.66,0.66), rnd.uniform(-0.02,0.5), rnd.random(), rnd.uniform(0.008,0.028), rnd.uniform(0,6.3)
        if i < inside:
            dot((x+0.025*math.sin(u*14+ph), y, lo+(hi-lo)*h), r)
    if stroke in ('intake','exhaust'):
        sx = -1 if stroke == 'intake' else 1
        for i in range(170):
            s, jy, jz, r = rnd.random(), rnd.uniform(-0.05,0.25), rnd.uniform(-0.08,0.08), rnd.uniform(0.01,0.028)
            # k = 0 far end of the port, 1 at the valve
            k = (s + u*2.0) % 1.0 if sx < 0 else (s - u*2.0) % 1.0
            dot((sx*(1.9-1.5*k), -0.02+jy*(1-k), 2.95+0.4*math.sin(k*3.0)+jz), r)

# world, table, lights (kept between frames)
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes['Background']
e = nt.nodes.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(os.path.join(assets,'env.hdr'))
nt.links.new(e.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 0.7
wood = mat('wood', (0.18,0.09,0.04), metal=0, rough=0.5)
nt2 = wood.node_tree; tx = nt2.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(os.path.join(assets,'wood.jpg'))
tc = nt2.nodes.new('ShaderNodeTexCoord'); mp = nt2.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.18,0.18,0.18)
nt2.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt2.links.new(mp.outputs['Vector'], tx.inputs['Vector'])
nt2.links.new(tx.outputs['Color'], nt2.nodes['Principled BSDF'].inputs['Base Color'])
prism('table', [(-9,-2.1),(9,-2.1),(9,-1.55),(-9,-1.55)], -3.5, 4.5, wood, 0.05)['keep'] = 1
for name, loc, energy, size, color in (('key',(-5,-6,7),700,3,(1,0.93,0.84)), ('fill',(6,-5,2),180,5,(0.75,0.85,1)), ('rim',(3,4,6),650,2,(0.65,0.8,1))):
    li = bpy.data.lights.new(name,'AREA'); li.energy = energy; li.size = size; li.color = color
    o = bpy.data.objects.new(name, li); S.collection.objects.link(o); o.location = loc; o['keep'] = 1
    o.rotation_euler = (Vector((0,0,1.5))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); S.collection.objects.link(co); S.camera = co
cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 36; cam.dof.use_dof = True

S.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
kind = None
for k in ('OPTIX','CUDA'):
    try:
        prefs.compute_device_type = k; prefs.get_devices()
    except Exception:
        continue
    if any(d.type == k for d in prefs.devices):
        for d in prefs.devices: d.use = d.type == k
        kind = k; break
if not kind and os.environ.get('ALLOW_CPU') != '1':
    sys.exit('Blender found no GPU')
S.cycles.device = 'GPU' if kind else 'CPU'
print('DEVICE', kind or 'CPU', flush=True)
S.cycles.samples = SAMPLES; S.cycles.use_adaptive_sampling = True; S.cycles.adaptive_threshold = 0.015
S.cycles.use_denoising = True; S.cycles.denoiser = 'OPTIX' if kind == 'OPTIX' else 'OPENIMAGEDENOISE'
S.cycles.seed = 3
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 1080, 1920, SCALE
S.render.use_motion_blur = False
S.view_settings.view_transform = 'AgX'
S.render.image_settings.file_format = 'PNG'

# stroke: crank start angle, camera from, camera to, target, lens, f-stop
SHOTS = {
  'intake': (0, (-3.2,-12.6,3.0), (-2.4,-11.2,3.1), (0,0,1.7), 72, 0.35),
  'compression': (180, (1.6,-12.2,2.4), (0.6,-10.6,2.9), (0,0,2.0), 76, 0.35),
  'power': (360, (2.6,-10.2,3.6), (1.4,-7.8,3.7), (0,0,2.6), 82, 0.3),
  'exhaust': (540, (3.4,-11.4,4.0), (2.2,-9.6,3.9), (0.2,0,2.7), 80, 0.3),
}
count = round(TL['duration']*FPS)

def render(i):
    path = os.path.join(frames, f'f{i:05d}.png')
    if os.path.exists(path): return False
    now = i/FPS
    seg = next((s for s in TL['segments'] if now < s['end']), TL['segments'][-1])
    u = min(1.0, max(0.0, (now-seg['start'])/(seg['end']-seg['start'])))
    start, p0, p1, tgt, lens, fstop = SHOTS[seg['stroke']]
    build(start+180*u, seg['stroke'], u)
    pos = Vector(p0).lerp(Vector(p1), u*u*(3-2*u)); to = Vector(tgt)-pos
    co.location = pos; co.rotation_euler = to.to_track_quat('-Z','Y').to_euler()
    cam.lens = lens; cam.dof.focus_distance = to.length; cam.dof.aperture_fstop = fstop
    part = os.path.join(frames, f'part{i:05d}.png')
    S.render.filepath = part
    bpy.ops.render.render(write_still=True)
    os.replace(part, path)
    return True

if args[2] == 'probe':
    open(os.path.join(frames,'count'),'w').write(str(count))
    # a power-stroke frame has the flame, the slowest case
    s = TL['segments'][2]; i = int((s['start']+0.2)*FPS)
    t0 = time.time(); render(i); sec = max(1, round(time.time()-t0))
    old = os.path.join(frames,'probe')
    if not os.path.exists(old): open(old,'w').write(str(sec))
else:
    index, total = int(args[2]), int(args[3])
    for i in range(index, count, total):
        t0 = time.time()
        if render(i): print(f'FRAME {i} {time.time()-t0:.1f}s', flush=True)
