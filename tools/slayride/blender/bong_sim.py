"""The Christmas Bong's smoke, simulated INSIDE the glass (owner, 2026-12-22: "the smoke should be dynamic and render").

Mantaflow gas in the bong's own cavity: the belly over its water, the neck and a tube longer than any layout needs, all one
solid the smoke cannot cross. It is fed at the water beside the bowl's stem, boils up, fills the belly, is squeezed into the
neck, climbs, and a vortex round the axis makes it roll round the inside of the glass. A second sim is the breath out of the
lip: a jet from a pipe that mushrooms, drifts and thins. Each take has its own seed, twist and lean, so no two bongs match.

  blender -b --python tools/slayride/blender/bong_sim.py -- in_a [in_b in_c out_a out_b]     (bakes, then exports)
-> art/work/smoke/bong_<take>/cache (VDB) and density_####.npy (float16, x y z), meta.json
   then  <venv python> tools/slayride/fx/smoke_render.py   (lights the volumes and packs the frames)

Units: the tube is .5 across inside; z 0 is the middle of the belly. The numbers are bong_parts.py's own glass."""
import json, math, os, sys
import bpy, bmesh
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["in_a"]
sys.argv = [sys.argv[0], "--", "none"]                # (smoke_sim runs its main on import: give it nothing to do)
import importlib.util
src = open(os.path.join(HERE, "smoke_sim.py"), encoding="utf-8").read().rsplit("\nmain()", 1)[0]
S = type(sys)("smoke_sim"); S.__file__ = os.path.join(HERE, "smoke_sim.py"); exec(compile(src, S.__file__, "exec"), S.__dict__)

TUBE_R, BELLY_R, WATER = .25, .515, -.03
TAKES = {
    # turn: the vortex round the axis; lean: the feed's side; pulses: (from, to, density) of the feed
    "in_a": dict(turn=.5, seed=3, lean=.10, top=3.55, frames=58, vel=(0, 0, 1.0), turb=(9.0, .24), vort=.35, lift=2.6, orbit=(.20, 15, 0), pulses=[(1, 8), (11, 17), (20, 27), (31, 35), (40, 43)]),
    "in_b": dict(turn=-.6, seed=17, lean=-.12, top=3.55, frames=58, vel=(0, 0, 1.0), turb=(10.0, .20), vort=.4, lift=2.4, orbit=(.17, -11, 2), pulses=[(1, 10), (14, 19), (22, 29), (34, 38)]),
    "in_c": dict(turn=.3, seed=41, lean=.02, top=3.55, frames=58, vel=(0, 0, 1.1), turb=(12.0, .30), vort=.3, lift=2.8, orbit=(.24, 21, 4), pulses=[(1, 6), (9, 15), (18, 23), (26, 31), (37, 42)]),
    "ring": dict(out=True, ring=True, seed=5, drift=0, frames=26, vel=(0, 0, .1), turb=(3.0, .2), vort=.3),
    "out_a": dict(out=True, seed=9, drift=.55, frames=42, vel=(.1, 0, 7.5), turb=(2.4, .3), vort=.3),
    "out_b": dict(out=True, seed=23, drift=-.4, frames=42, vel=(-.2, 0, 6.8), turb=(3.2, .24), vort=.3),
}


def lathe(name, inner, outer_r):
    """A solid of revolution whose hollow is `inner` [(r, z)...] from the bottom up: its outside is a plain cylinder."""
    prof = inner + [(outer_r, inner[-1][1]), (outer_r, inner[0][1] - .12)] + ([(0, inner[0][1] - .12)] if inner[0][0] == 0 else [(inner[0][0], inner[0][1] - .12)])
    bm = bmesh.new(); n = 48; rings = []
    for r, z in prof:
        rings.append([bm.verts.new((0, 0, z))] if r == 0 else [bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:] + rings[:1]):
        if len(a) == 1 and len(b) == 1: continue
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([a[0], b[j], b[i]] if len(a) == 1 else [a[i], a[j], b[0]] if len(b) == 1 else [a[i], a[j], b[j], b[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return S.link(bpy.data.objects.new(name, me))


def build(name, T):
    out = T.get("out"); neck = math.sqrt(BELLY_R ** 2 - TUBE_R ** 2)
    if out:
        lo, hi = (-.95, -.6, -.3), (.95, .6, 1.75); res = 100
        P = dict(domain=(lo, hi), emitter=((0, 0, 0), .2), pulses=[(1, 16)], vel=T["vel"], turb=(*T["turb"], T["seed"]), wind=T["drift"], time=2.6, heat=7.0, normal=1.6,
                 vort=T["vort"], dissolve=46, res=res, frames=T["frames"], px=(400, 480), pal="cream")
        if T.get("ring"): P.update(domain=((-1, -1, -.3), (1, 1, .5)), emitter=((0, 0, 0), .16), pulses=[(1, 5)], normal=4.5, res=110, dissolve=44, heat=.4, time=1.7)
    else:
        lo, hi = (-.56, -.56, WATER - .04), (.56, .56, T["top"]); res = int(os.environ.get("BONG_RES", 200))
        P = dict(domain=(lo, hi), emitter=((T["lean"], -.05, WATER + .1), .165), pulses=T["pulses"], vel=T["vel"], turb=(*T["turb"], T["seed"]), wind=0, time=3.4, heat=6.0,
                 vort=T["vort"], dissolve=125, res=res, frames=T["frames"], px=(400, 1200), pal="cream", lift=(T["lift"], 1.6, 0.0))
        arc = [(BELLY_R * math.cos(t), BELLY_R * math.sin(t)) for t in [math.asin(WATER / BELLY_R) + i / 14 * (math.asin(neck / BELLY_R) - math.asin(WATER / BELLY_R)) for i in range(15)]]
        cav = arc + [(TUBE_R, neck + .06), (TUBE_R, T["top"] + .1)]
    sc, dom, em = S.build(name, P)
    if out:                                            # the breath and the kick of powder are in the open air: thrown, not piped
        if T.get("ring"): em.scale = (1, 1, .28)
        else:
            for f, z, q in ((1, -.05, .8), (4, .30, 1.15), (8, .55, 1.3), (12, .50, .9), (16, .1, .7)): em.location = (T["drift"] * .12 * z * 4, 0, z); em.scale = (q, q, q); em.keyframe_insert("location", frame=f); em.keyframe_insert("scale", frame=f)   # (the breath shoots up and the smoke is left along it: a head on a stalk)
        return sc, dom, P
    ob = lathe("glass", cav, 1.0)
    m = ob.modifiers.new("Fluid", "FLUID"); m.fluid_type = "EFFECTOR"; e = m.effector_settings; e.effector_type = "COLLISION"; e.use_effector = True; e.surface_distance = 0
    ob.hide_render = True
    # air is drawn in under the smoke and out of the top, as a pull on the pipe does: in a closed bore nothing would rise
    ds = dom.modifiers["Fluid"].domain_settings; ds.use_collision_border_bottom = bool(out); ds.cfl_condition = 3.0; ds.use_adaptive_timesteps = True; ds.timesteps_min, ds.timesteps_max = 1, 9     # (strong lift in a narrow bore: small steps, or it breaks up into grains)
    if T.get("lift"):                                  # a pull, then it coasts: the draw is strong at first and lets go
        w = next(o for o in bpy.data.objects if o.field and o.field.type == "WIND")
        for f, k in ((1, 1.2), (14, 1.0), (26, .85), (40, .7), (58, .6)): w.field.strength = T["lift"] * k; w.field.keyframe_insert("strength", frame=f)
    if T.get("orbit"):                                 # the feed goes round the belly, so the smoke leaves it as a corkscrew
        r, per, ph = T["orbit"]
        for f in range(1, T["frames"] + 1, 2):
            q = 2 * math.pi * f / per + ph; em.location = (r * math.cos(q), r * math.sin(q), WATER + .1 + .03 * math.sin(f * 1.7)); em.keyframe_insert("location", frame=f)
    if T.get("turn"):
        bpy.ops.object.effector_add(type="VORTEX", location=(0, 0, .6)); v = bpy.context.active_object
        v.field.strength = T["turn"]; v.field.falloff_power = 0; v.field.flow = 0
    return sc, dom, P


def export(name, P):
    import numpy as np, pyopenvdb as vdb
    d = os.path.join(S.WORK, name, "cache", "data"); out = os.path.join(S.WORK, name); lo, hi = P["domain"]
    fs = sorted(f for f in os.listdir(d) if f.endswith(".vdb")); meta = None
    for f in fs:
        n = int(f.rsplit("_", 1)[1][:4]); g = vdb.read(os.path.join(d, f), "density"); vs = g.transform.voxelSize()
        dims = [int(round((hi[i] - lo[i]) / vs[0])) for i in range(3)] if False else None
        if meta is None:
            k = max(hi[i] - lo[i] for i in range(3)) / P["res"]; meta = dict(dx=k, dims=[int(math.ceil((hi[i] - lo[i]) / k)) for i in range(3)], lo=lo, frames=[], fps=30)
        a = np.zeros(meta["dims"], np.float32); g.copyToArray(a, ijk=(0, 0, 0)); np.save(os.path.join(out, f"density_{n:04d}.npy"), a.astype(np.float16)); meta["frames"].append(n)
        if n % 12 == 0:
            z = np.where(a.max((0, 1)) > .05)[0]; print(name, n, "max", round(float(a.max()), 3), "front z", round(lo[2] + z.max() * meta["dx"], 2) if len(z) else None, "voxel", vs[0], flush=True)
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"))


for t in ARGV:
    n = "bong_" + t; sc, dom, P = build(n, TAKES[t]); S.bake(sc, dom); export(n, P)
