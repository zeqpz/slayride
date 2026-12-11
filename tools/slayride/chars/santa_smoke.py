"""Santa's own cigar breath: Mantaflow gas sims in the game's inked toon look, made with the shared smoke pipeline
(tools/slayride/blender/smoke_sim.py builds, bakes and draws; tools/slayride/smoke_pack.py packs) but with presets of
his own, in a work folder of his own, written as NEW clips (frontend/assets/fx/smoke/santa_*.json + .webp) - the shared
clips (wisp_*, burst, billow_*, flue_*) are left as they are.

Why his own: his exhale was the shared `burst` (a puff blown out all round, lumpy lobes, ash palette) - it read as
hard white popcorn at his lips. A breath out of a mouth is a stream: it leaves the lips small and fast, sideways (he
faces -x in the rig's drawing; the game mirrors it with him), slows, spreads, turns up on its own warmth and thins
away. So: the shared wisps' proven sim (a source puffing, climbing on its own heat, swaying, curling and thinning -
tools/slayride/blender/smoke_sim.py wisp_*) with a breath's pulses and seeds of his own, drawn SOFT: low Worley `lobe`
and a big `cell` (round soft billows instead of popcorn lumps), more blur and smoothing, a finer ink line, the cream
cigar-smoke palette. Where it goes is the player's part, as for every puff: charrig.js leans it out of his lips and
drifts it away (rig.json smoke: rot, dx, dy), so it leaves sideways and climbs.
(Tried and dropped, 2026-12-10: pushing the gas sideways in the sim - a small source's initial velocity is crushed
by the pressure solve in a frame, and a wind field on the lips either stalls it or tears it apart in a few frames.)

  blender -b --python tools/slayride/chars/santa_smoke.py -- <preset[,preset..]|all> [bake] [render]
  .venv/Scripts/python.exe tools/slayride/chars/santa_smoke.py pack [preset ...]

-> art/slayride/chars/santa/smk/<preset>/ (cache, frames, meta.json) -> frontend/assets/fx/smoke/<preset>.*
The rig names them in rig.json `smoke` (char_rig.py), and charrig.js plays them at his lips."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SIM = os.path.join(ROOT, "tools", "slayride", "blender", "smoke_sim.py")
# (short: under this project's deep folder a Mantaflow VDB path past 260 characters is silently not written)
WORK = os.path.join(ROOT, "art", "slayride", "chars", "santa", "smk")

_SOFT = dict(domain=((-.5, -.25, 0), (.5, .25, 2.0)), turb=(1.2, .28, 11), time=2.2, heat=4.0, vort=.7, dissolve=70,
             res=128, px=(512, 1024), pal="cream", blur=1.5, rel=.17, fade=(.5, .95), smooth=12, vox=.008, line=4.2,
             hatch=14.0, lobe=.28, cell=.24, normal=0.0)
PRESETS = {
    # the long breath out after a pull: one steady stream, drifting off on a light air
    "santa_exhale_a": dict(_SOFT, emitter=((0, 0, .12), .065), pulses=[(1, 26)], vel=(-.15, 0, .9),
                           turb=(1.1, .3, 13), wind=-.3, frames=86),
    # the tail of the breath, a beat behind the first: shorter, thinner
    "santa_exhale_b": dict(_SOFT, emitter=((0, 0, .12), .055), pulses=[(1, 14)], vel=(-.1, 0, 1.0),
                           turb=(1.2, .28, 29), wind=-.2, frames=76),
    # the laugh: three short huffs, each a little puff that climbs and breaks apart
    "santa_puff": dict(_SOFT, emitter=((0, 0, .12), .05), pulses=[(1, 5), (9, 13), (17, 21)], vel=(-.05, 0, .95),
                       turb=(1.0, .35, 47), wind=.15, frames=80, rel=.2),
}


def jet(P):
    """The breath: a wind field on the lips aimed out (-x) and up by P['jet'] tilt, full strength within dmin, falling
    off to nothing at dmax, its strength keyed over the exhale (constant interpolation between keys is not wanted:
    the default bezier eases it)."""
    import math
    import bpy
    J = P["jet"]
    (ex, ey, ez), _ = P["emitter"]
    th = -math.radians(90 - J["tilt"])          # the field blows along its local +Z: (sin th, 0, cos th)
    bpy.ops.object.effector_add(type="WIND", location=(ex, ey, ez), rotation=(0, th, 0))
    w = bpy.context.active_object
    w.name = "breath"
    fd = w.field
    fd.falloff_type = "SPHERE"
    fd.falloff_power = J.get("power", 1.0)
    fd.use_min_distance, fd.distance_min = True, J["dmin"]
    fd.use_max_distance, fd.distance_max = True, J["dmax"]
    fd.noise = J.get("noise", .3)
    for f, v in J["keys"]:
        fd.strength = v
        w.keyframe_insert("field.strength", frame=f)
    return w


def sim_module():
    """smoke_sim.py's functions without running its main() (it runs at import), with this work folder and presets."""
    src = open(SIM, encoding="utf-8").read().rstrip()
    assert src.endswith("main()"), "smoke_sim.py no longer ends with main()"
    g = {"__file__": SIM, "__name__": "smoke_sim_santa"}
    exec(compile(src[:-len("main()")], SIM, "exec"), g)
    g["WORK"] = WORK
    g["PRESETS"].update(PRESETS)
    return g


def blender_main():
    import bpy
    g = sim_module()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv[0].split(",") if argv and argv[0] != "all" else list(PRESETS)
    stages = [a for a in argv[1:] if a in ("bake", "render")] or ["bake", "render"]
    # tuning: key=value overrides (res, frames, dissolve, heat, ...; jetk scales the jet's strength keys) and tag=x,
    # which bakes into <preset>_x so a test never overwrites the real clip
    over = dict(a.split("=") for a in argv[1:] if "=" in a)
    tag = over.pop("tag", "")
    for base in names:
        P = dict(PRESETS[base])
        for k, v in over.items():
            if k == "nojet":
                P.pop("jet", None)
            elif k == "jetnoise":
                P["jet"] = dict(P["jet"], noise=float(v))
            elif k == "jetk":
                P["jet"] = dict(P["jet"], keys=[(f, s * float(v)) for f, s in P["jet"]["keys"]])
            elif "," in v:
                P[k] = tuple(int(x) if x.lstrip("-").isdigit() else float(x) for x in v.split(","))
            else:
                P[k] = int(v) if isinstance(P.get(k), int) else float(v)
        name = base + ("_" + tag if tag else "")
        g["PRESETS"][name] = P
        assert len(os.path.join(WORK, name, "cache", "data", "fluid_data_0001.vdb")) < 260, "path too long for Mantaflow"
        if "bake" in stages:
            sc, dom, em = g["build"](name, P)
            if P.get("jet"):
                jet(P)
            g["bake"](sc, dom)
        if "render" in stages:
            g["render"](name, P)


def pack_main(names):
    sys.path.insert(0, os.path.join(ROOT, "tools", "slayride"))
    import smoke_pack
    smoke_pack.WORK = WORK
    smoke_pack.SCALE["santa"] = .4
    for n in names or list(PRESETS):
        assert n.startswith("santa_"), n            # never a shared clip
        smoke_pack.pack(n)


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        blender_main()
    except ImportError:
        if sys.argv[1:2] == ["pack"]:
            pack_main(sys.argv[2:])
        else:
            print(__doc__)
