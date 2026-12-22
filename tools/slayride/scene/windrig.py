"""The near plane's plants, rigged and blown about in Blender (4.2, headless; Jiggle Physics from the user profile, so
never --factory-startup). Each kit piece becomes a grid mesh cut to its drawing, a branch chain from its cut stem to its
tip with a chain for every twig, leaf and berry bunch, skinned by bone heat (symrig.py's own steps), then two clips:

  calm   240 f, loops: the plant breathing in moving air - slow swells that start at the stem and reach the tip late
  gust   105 f, once: a gust arriving. The stem gives a little INTO it first, bends hard and holds against it, shivering;
         let go it swings back past its rest and rings down, tips and berries last. Stiff at the root, loose at the tips

The main chain is a driven spring per bone (stiffness falls toward the tip); every sub-chain is handed to Jiggle Physics
and baked. What is written is each bone's turn against its parent, in degrees, clockwise on the picture, every second
frame. scenery.js plays calm all the time and lays gusts over it as they cross the screen.

  blender -b --python tools/slayride/scene/windrig.py -- base|snowed|naughty|stash|nog ... [--sheet]
-> art/slayride/scene/<world>/rig.json;  --sheet also renders a contact sheet of the gust per piece (qa/shots/scenes)."""
import bpy, importlib.util, json, math, os, random, sys
ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, 'tools', 'slayride', 'scene'))
spec = importlib.util.spec_from_file_location('symrig', os.path.join(ROOT, 'tools', 'slayride', 'blender', 'symrig.py'))
S = importlib.util.module_from_spec(spec); sys.modules['symrig'] = S; spec.loader.exec_module(S)
from worlds import NEAR, RIGS
S.SRC = os.path.join(ROOT, 'art', 'slayride', 'scene', 'kit'); S.GRID = 13
S.JIG.update(soft=dict(angle=.52, length=.98, drag=.2, gravity=0.), whip=dict(angle=.4, length=.98, drag=.15, gravity=0.),
             leaf=dict(angle=.58, length=.98, drag=.24, gravity=0.), berry=dict(angle=.3, length=.97, drag=.1, gravity=.35))
CALM, GUST, STEP = 240, 105, 2
# how far each kind bends at its tip in a full gust (degrees, summed along the chain) and how stiff it is (Hz)
BEND = {'pine_long': (15, 1.25), 'pine_up': (17, 1.35), 'bare': (13, 1.9), 'grass': (34, 1.05), 'holly_big': (14, 1.5), 'holly_small': (17, 1.6),
        'bramble': (13, 1.5), 'bramble_l': (13, 1.5), 'bramble_ice': (10, 2.1), 'thornbush': (12, 1.7), 'reeds': (20, 1.2), 'thistle': (17, 1.3),
        'cattail': (26, 1.0), 'chain': (16, .55), 'tied': (12, 1.6)}


def spring(drive, hz, damp):
    """What a sprung thing does under a push: one value a frame (30 fps, 4 steps each)"""
    w = 2 * math.pi * hz; x = v = 0.; out = []
    for i in range(len(drive)):
        for k in range(4): v += ((drive[i] - x) * w * w - 2 * damp * w * v) / 120; x += v / 120
        out.append(x)
    return out


def push(rnd):
    """The gust itself: a lull that leans the plant into it, a hard front, a hold that shivers, and it lets go"""
    f = []
    p1, p2 = rnd.uniform(0, 6), rnd.uniform(0, 6)
    for i in range(GUST):
        a = -.16 * S.smooth(i / 5) * (1 - S.smooth((i - 5) / 5)) + S.smooth((i - 7) / 8) * (1 - S.smooth((i - 38) / 16))
        f.append(a * (1 + .17 * math.sin(i * .62 + p1) + .1 * math.sin(i * 1.17 + p2)))
    return f


def build(piece, rig, seed, clip):
    sc, stage = S.scene(); R = RIGS[rig]; rnd = random.Random(seed)
    img = bpy.data.images.load(os.path.join(S.SRC, piece + '.webp'), check_existing=True); w, h = img.size
    px = lambda p: (p[0] * w, p[1] * h); main = [px(p) for p in R['main']]
    parts = []
    for name, pts, jig in R['subs']:
        # it hangs from the stretch of the main chain it starts nearest to
        q = px(pts[0]); par = min(range(len(main) - 1), key=lambda i: math.hypot((main[i][0] + main[i + 1][0]) / 2 - q[0], (main[i][1] + main[i + 1][1]) / 2 - q[1]))
        parts.append((name, par, [px(p) for p in pts], jig, 0, 0))
    S.SPEC[piece] = dict(spine=main, parts=parts, hang=R.get('hang', False))
    ob, info = S.icon(sc, piece); arm, names, jig, st = S.skeleton(sc, piece, ob, info)
    nmain = len(main) - 1; jig.pop('s%d' % (nmain - 1), None)              # the main chain is ours, the rest is the add-on's
    n = CALM if clip == 'calm' else GUST; deg, hz = BEND[rig]
    share = [(i + .6) ** 1.5 for i in range(nmain)]; share = [v / sum(share) for v in share]
    if R.get('hang'): share = [1.] + [.32 * .8 ** i for i in range(nmain - 1)]
    keys = {}
    if clip == 'gust':
        p = push(rnd)
        for i in range(nmain):
            lag = round(i * 1.6); d = [0.] * lag + p[:GUST - lag]
            r = spring(d, hz * (1.5 - .8 * i / max(1, nmain - 1)), .2 if not R.get('hang') else .07)
            keys['s%d' % i] = [v * deg * share[i] * (1 - S.smooth((f - (n - 16)) / 15)) for f, v in enumerate(r)]
        for name, par, pts, preset, _a, _b in parts:                      # the wind on each twig and leaf itself, shivering
            q1, q2 = rnd.uniform(.75, 1.25), rnd.uniform(0, 6)
            for k in range(len(pts) - 1):
                lag = 2 + 2 * k; d = [0.] * lag + p[:GUST - lag]
                keys['%s%d' % (name, k)] = [v * (4.5 + 3.5 * k) * q1 * (1 + .5 * math.sin(f * 1.35 + q2 + k)) * (1 - S.smooth((f - (n - 16)) / 15)) for f, v in enumerate(d)]
    else:
        w0 = 2 * math.pi / n; ph = [rnd.uniform(0, 6.28) for _ in range(4)]
        wave = lambda f, l: .55 * math.sin(w0 * (f - l) + ph[0]) + .3 * math.sin(2 * w0 * (f - l) + ph[1]) + .2 * math.sin(3 * w0 * (f - l) + ph[2]) + .1 * math.sin(7 * w0 * (f - l) + ph[3])
        for i in range(nmain): keys['s%d' % i] = [wave(f, 5 * i) * deg * .16 * share[i] for f in range(n)]
        for j, (name, par, pts, preset, _a, _b) in enumerate(parts):
            q0 = rnd.uniform(0, 6.28)
            for k in range(len(pts) - 1): keys['%s%d' % (name, k)] = [(math.sin(3 * w0 * (f - 4 * k) + q0) + .6 * math.sin(5 * w0 * f + 2 * q0)) * (.55 + .5 * k) for f in range(n)]
    for name, v in keys.items():
        pb = arm.pose.bones[name]
        for f in range(n): pb.rotation_euler = (0, 0, -math.radians(v[f])); pb.keyframe_insert('rotation_euler', frame=f)
    if jig:
        S.jiggle_on(sc, arm, jig); S.bake_jiggle(sc, arm, jig, n, settle=14 if clip == 'gust' else 1)
    return sc, ob, arm, info, names, (w, h), st


def turns(sc, arm, names, n):
    """Each bone's turn against its parent, clockwise on the picture, from the posed skeleton itself"""
    ang = lambda a, b: math.atan2(-(b[2] - a[2]), b[0] - a[0])
    wrap = lambda v: (v + math.pi) % (2 * math.pi) - math.pi
    rest = {b: ang(arm.data.bones[b].head_local, arm.data.bones[b].tail_local) for b in names}
    out = {b: [] for b in names}
    for f in range(0, n, STEP):
        sc.frame_set(f); w = {b: wrap(ang(arm.pose.bones[b].head, arm.pose.bones[b].tail) - rest[b]) for b in names}
        for b in names:
            p = arm.pose.bones[b].parent; out[b].append(round(math.degrees(wrap(w[b] - (w[p.name] if p else 0))), 2))
    return out


def export(piece, rig, seed, sheet=False):
    J = {}
    for clip in ('calm', 'gust'):
        sc, ob, arm, info, names, (w, h), st = build(piece, rig, seed, clip)
        t = turns(sc, arm, names, CALM if clip == 'calm' else GUST)
        if clip == 'calm':                                               # close the loop: the last half second leans back into the first frames
            for b in names:
                v = t[b]; m = 16; k = len(v); d = v[0] - v[-1]
                t[b] = [round(x + d * S.smooth((i - (k - m)) / m), 2) for i, x in enumerate(v)]
            k = info['k']; un = lambda c: (c[0] / k + info['cx'], info['h'] - (c[2] / k + info['cy']))
            J['size'] = [w, h]; idx = {b: i for i, b in enumerate(names)}
            J['bones'] = [dict(n=b, p=idx[arm.data.bones[b].parent.name] if arm.data.bones[b].parent else -1, h=[round(v, 1) for v in un(arm.data.bones[b].head_local)]) for b in names]
            me = ob.data; J['v'] = []; J['w'] = []; gi = {g.index: idx[g.name] for g in ob.vertex_groups if g.name in idx}
            for v in me.vertices:
                x, y = un(v.co); J['v'] += [round(x, 1), round(y, 1)]
                g = sorted(((gi[e.group], e.weight) for e in v.groups if e.group in gi), key=lambda q: -q[1])[:2] or [(0, 1.)]
                if len(g) < 2: g.append((g[0][0], 0.))
                s = g[0][1] + g[1][1] or 1; J['w'] += [g[0][0], g[1][0], round(g[1][1] / s, 3)]
            J['t'] = [i for p in me.polygons for i in ((p.vertices[0], p.vertices[1], p.vertices[2]) + ((p.vertices[0], p.vertices[2], p.vertices[3]) if len(p.vertices) == 4 else ()))]
        J[clip] = [t[b] for b in names]
        if sheet and clip == 'gust':
            sc.camera.data.ortho_scale = 15; sc.render.resolution_x = sc.render.resolution_y = 200; d = os.path.join(ROOT, 'qa', 'shots', 'scenes', 'wind', piece); os.makedirs(d, exist_ok=True)
            for f in range(0, GUST, 7): sc.frame_set(f); sc.render.filepath = os.path.join(d, f'{f:03d}.png'); bpy.ops.render.render(write_still=True)
    print('WIND', piece, rig, st, 'verts', len(J['v']) // 2, 'tris', len(J['t']) // 3, 'bones', len(J['bones']),
          'tip', max(abs(x) for x in map(sum, zip(*J['gust'][:len(RIGS[rig]['main']) - 1]))), flush=True)
    return J


argv = sys.argv[sys.argv.index('--') + 1:]; sheet = '--sheet' in argv
for world in [a for a in argv if not a.startswith('--')]:
    todo = {}
    for g in 'LR':
        for it in NEAR[world][g]:
            if it[1]: todo[it[0]] = it[1]
    for it in NEAR[world].get('hang', []): todo[it[0]] = it[1]
    out = {p: export(p, r, sum(map(ord, p)) + i * 7, sheet) for i, (p, r) in enumerate(todo.items())}
    os.makedirs(os.path.join(ROOT, 'art', 'slayride', 'scene', world), exist_ok=True)
    json.dump(dict(fps=30 / STEP, pieces=out), open(os.path.join(ROOT, 'art', 'slayride', 'scene', world, 'rig.json'), 'w'), separators=(',', ':'))
    print('wrote', world, len(out), flush=True)
