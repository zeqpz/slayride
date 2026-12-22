"""Slay Ride: every bit of smoke in the game is SIMULATED, not painted (owner, 2026-12-10: "Make sure the smoke is
computer generated in blender matching the art style drawing instead of just in the artwork itself").

Each preset is a Mantaflow gas simulation baked to OpenVDB, then drawn in the game's ink style frame by frame:
  * the density grid of each frame is meshed (Volume to Mesh at a threshold, then smoothed into round billows), so the
    puff shrinks and breaks up as the sim dissolves it - the motion is the fluid's, not keyed;
  * the mesh is flat-shaded in the art bible's cel bands from the scene map's key light (upper left), with pixel-exact
    diagonal hatching in the shadow band and cross-hatching in the core shadow (screen-space, like a pen);
  * Freestyle draws the ink: silhouettes and the inner contours where one billow passes over another, black, with
    varied weight (thick in the middle of a stroke, tapered ends, noise) and a small hand jitter.
Every clip is a ONE-SHOT (a puff released, rising, curling and dissolving): the game spawns them at an emitter (cigar
tip, chimney, jar lid, a burning tile) at its own rhythm, so there is no loop seam and no two puffs repeat in step.

Headless (no --factory-startup):
  blender -b --python tools/slayride/blender/smoke_sim.py -- <preset[,preset..]|all> [bake] [render] [frame=N]
-> art/work/smoke/<preset>/cache/ (VDB), art/work/smoke/<preset>/frames/####.png + meta.json
   then tools/slayride/smoke_pack.py packs the frames into frontend/assets/fx/smoke/<preset>.webp + .json
"""
import json, math, os, sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WORK = os.path.join(ROOT, "art", "work", "smoke")
FPS = 30


def srgb(h):
    """'#RRGGBB' -> scene-linear RGBA (the view transform is Standard, so this round-trips to the hex)."""
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


# cel bands (art bible: snow cream with lilac-blue shadows), darkest first, with the shade value each starts at
PALETTES = {
    "cream": [(0.00, "#76699A"), (0.30, "#B3A8D4"), (0.56, "#EEE5D6"), (0.86, "#FFFCF4")],   # cigar / joint smoke
    "ash":   [(0.00, "#4E4658"), (0.30, "#8C8597"), (0.56, "#CFC9CF"), (0.86, "#F1EDEB")],   # chimney, burn puffs
    "frost": [(0.00, "#4F6FA8"), (0.30, "#94B6E4"), (0.56, "#DDEEFF"), (0.86, "#FFFFFF")],   # cold breath / blizzard
}
INK = "#121014"

# domain = (min xyz, max xyz) in metres, z up; emitter = (centre, radius); inflow = frames the source emits;
# vel = initial velocity m/s; turb = (strength, size, seed) of a turbulence field; wind = x strength
PRESETS = {
    # cigar / joint / jar-lid wisps: a thin source puffing once or twice, rising, swaying and curling
    "wisp_a": dict(domain=((-.5, -.25, 0), (.5, .25, 2.0)), emitter=((0, 0, .12), .06), pulses=[(1, 14), (20, 32)],
                   vel=(.05, 0, .9), turb=(1.0, .3, 3), wind=.25, time=2.2, heat=4.0, vort=.6, dissolve=70, res=128,
                   frames=84, px=(512, 1024), pal="cream", blur=1.0, rel=.2, fade=(.55, .95), smooth=10, vox=.008,
                   line=5.0, hatch=14.0),
    "wisp_b": dict(domain=((-.5, -.25, 0), (.5, .25, 2.0)), emitter=((0, 0, .12), .06), pulses=[(1, 22)],
                   vel=(-.1, 0, 1.0), turb=(1.2, .28, 11), wind=-.2, time=2.2, heat=4.0, vort=.7, dissolve=70, res=128,
                   frames=80, px=(512, 1024), pal="cream", blur=1.0, rel=.2, fade=(.55, .95), smooth=10, vox=.008,
                   line=5.0, hatch=14.0),
    "wisp_c": dict(domain=((-.5, -.25, 0), (.5, .25, 2.0)), emitter=((0, 0, .12), .06), pulses=[(1, 9), (14, 22), (27, 35)],
                   vel=(.08, 0, .85), turb=(.9, .4, 27), wind=.35, time=2.2, heat=4.0, vort=.6, dissolve=70, res=128,
                   frames=90, px=(512, 1024), pal="cream", blur=1.0, rel=.2, fade=(.55, .95), smooth=10, vox=.008,
                   line=5.0, hatch=14.0),
    # chimney / big rising billows drifting right on the wind
    "billow_a": dict(domain=((-.6, -.45, 0), (1.4, .45, 3.0)), emitter=((0, 0, .25), .22), pulses=[(1, 24)],
                     vel=(.1, 0, 1.2), turb=(1.0, .45, 5), wind=1.2, time=2.0, heat=4.0, vort=.5, dissolve=80, res=128,
                     frames=96, px=(768, 1152), pal="ash", blur=1.0, rel=.2, fade=(.55, .95), smooth=10, vox=.012,
                     line=6.0, hatch=14.0),
    "billow_b": dict(domain=((-.6, -.45, 0), (1.4, .45, 3.0)), emitter=((0, 0, .25), .22), pulses=[(1, 16), (24, 36)],
                     vel=(.05, 0, 1.3), turb=(1.2, .4, 19), wind=1.0, time=2.0, heat=4.0, vort=.6, dissolve=80, res=128,
                     frames=96, px=(768, 1152), pal="ash", blur=1.0, rel=.2, fade=(.55, .95), smooth=10, vox=.012,
                     line=6.0, hatch=14.0),
    # The lounge chimney (2026-12-10, owner: "the smoke coming out of the chimney should actually appear coming out of the
    # chimney not just look like its spawning in front / on top of it"). The source sits INSIDE a hollow chimney (a
    # square flue, a collision obstacle turned 45 deg so the camera sees its corner, as the plate draws it): the gas
    # climbs the flue, leaves the rim as a thin dense column, then widens, rises, slows, leans and curls on the wind and
    # thins away. The chimney is a holdout in the render, so nothing shows below its rim (frame 0 is empty: no pop-in),
    # and the camera looks down on it by the plate's angle (its top face is a thin diamond there). Each clip is one
    # breath of the fire; the game releases them overlapping (layers.json chimney.every) for a continuous column.
    # Scale: the cap is 0.5 m a side (178 plate px across its corners: 252 plate px a metre).
    "flue_a": dict(domain=((-.6, -.6, 0), (1.3, .6, 3.2)), chimney=dict(outer=.25, inner=.15, top=.5),
                   emitter=((0, 0, .2), .11), pulses=[(1, 34)], vel=(0, 0, 1.0), turb=(1.1, .45, 41), wind=0.75,
                   lift=(4.0, .7, .9), time=1.3, heat=3.0, vort=0.7, dissolve=220, res=64, frames=130, px=(640, 960),
                   pal="ash", blur=1.0, rel=.14, floor=.03, fade=(.72, .98), smooth=10, vox=.010, line=5.0,
                   hatch=14.0, pitch=6.5, frame=((-.55, .3), (1.25, 3.2))),
    "flue_b": dict(domain=((-.6, -.6, 0), (1.3, .6, 3.2)), chimney=dict(outer=.25, inner=.15, top=.5),
                   emitter=((0, 0, .2), .11), pulses=[(1, 30)], vel=(0, 0, 1.15), turb=(1.2, .4, 59), wind=0.55,
                   lift=(4.4, .7, .9), time=1.3, heat=3.0, vort=0.75, dissolve=220, res=64, frames=130, px=(640, 960),
                   pal="ash", blur=1.0, rel=.14, floor=.03, fade=(.72, .98), smooth=10, vox=.010, line=5.0,
                   hatch=14.0, pitch=6.5, frame=((-.55, .3), (1.25, 3.2))),
    "flue_c": dict(domain=((-.6, -.6, 0), (1.3, .6, 3.2)), chimney=dict(outer=.25, inner=.15, top=.5),
                   emitter=((0, 0, .2), .11), pulses=[(1, 40)], vel=(.05, 0, .95), turb=(1.0, .5, 73), wind=0.6,
                   lift=(3.8, .7, .95), time=1.3, heat=3.0, vort=0.65, dissolve=220, res=64, frames=130, px=(640, 960),
                   pal="ash", blur=1.0, rel=.14, floor=.03, fade=(.72, .98), smooth=10, vox=.010, line=5.0,
                   hatch=14.0, pitch=6.5, frame=((-.55, .3), (1.25, 3.2))),
    # the Christmas Bong's pull (2026-12-22): milk-thick smoke climbing a glass tube - the box IS the tube (its side walls
    # are solid), fed from its floor for the whole clip, so it fills the glass, rolls against it and shoots out of the top
    "tube_a": dict(domain=((-.3, -.3, 0), (.3, .3, 2.4)), emitter=((0, 0, .1), .2), pulses=[(1, 60)], walls=True,
                   vel=(0, 0, 1.9), turb=(1.6, .3, 5), wind=0, lift=(3.0, 1.4, .3), time=2.4, heat=4.0, vort=1.0, dissolve=140,
                   res=112, frames=60, px=(480, 1920), pal="cream", blur=1.0, rel=.16, floor=.04, fade=(.98, 1.2), smooth=5, vox=.010,
                   line=4.0, hatch=12.0),
    # a puff blown out all round: burning tiles, the lighter, a cracker's bang, the Nog Bomb
    "burst": dict(domain=((-1, -1, -1), (1, 1, 1.4)), emitter=((0, 0, 0), .2), pulses=[(1, 3)], vel=(0, 0, .2), normal=2.2,
                  turb=(.8, .4, 7), wind=0.0, time=1.5, heat=1.5, vort=.3, dissolve=40, res=96, frames=40, px=(512, 600),
                  pal="ash", blur=1.6, rel=.3, fade=(.35, .95), smooth=12, vox=.016, line=3.4),
}


# ---------------------------------------------------------------- scene
# the drawn look (2026-12-10 sweep): Worley lobes about a third of the puff across, strong enough to split the outline
# into round puffs with creases between them - cartoon smoke - on top of each preset's simulated motion
LOOK = {"wisp": dict(lobe=.7, cell=.12, rel=.3, smooth=6), "billow": dict(lobe=.7, cell=.32, rel=.3, smooth=6),
        "burst": dict(lobe=.7, cell=.3, rel=.3, smooth=6), "flue": dict(lobe=.6, cell=.17, rel=.28, smooth=6),
        "tube": dict(lobe=.75, cell=.15, rel=.16, smooth=5)}
for _k, _v in PRESETS.items():
    _v.update(LOOK[_k.split("_")[0]])


def reset():
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    return sc


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(name, lo, hi):
    me = bpy.data.meshes.new(name)
    v = [(x, y, z) for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(v, [], f)
    return link(bpy.data.objects.new(name, me))


def ico(name, c, r):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r)
    bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me))
    ob.location = c
    return ob


def chimney(P, name="chimney"):
    """The flue (P['chimney']: outer / inner half-widths, top height, metres): four closed wall slabs round a square
    hole, from below the domain floor up to the rim, turned 45 deg about z so the camera (looking along +y) sees a
    corner, as the plate draws the lounge chimney."""
    C = P["chimney"]
    o, i, top, z0 = C["outer"], C["inner"], C["top"], -.2
    slabs = [((-o, -o, z0), (o, -i, top)), ((-o, i, z0), (o, o, top)),       # front, back
             ((-o, -i, z0), (-i, i, top)), ((i, -i, z0), (o, i, top))]       # left, right
    me = bpy.data.meshes.new(name)
    v, f = [], []
    for lo, hi in slabs:
        b = len(v)
        v += [(x, y, z) for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])]
        f += [tuple(b + k for k in q) for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    me.from_pydata(v, [], f)
    me.update()
    ob = link(bpy.data.objects.new(name, me))
    ob.rotation_euler = (0, 0, math.pi / 4)
    return ob


def build(name, P):
    sc = reset()
    lo, hi = P["domain"]
    dom = box("domain", lo, hi)
    if P.get("chimney"):                      # the flue the smoke climbs out of: a collision obstacle in the sim
        ch = chimney(P)
        cm = ch.modifiers.new("Fluid", "FLUID"); cm.fluid_type = "EFFECTOR"
        es = cm.effector_settings
        es.effector_type = "COLLISION"
        es.use_effector = True
        es.surface_distance = 0.0
        ch.hide_render = True
    m = dom.modifiers.new("Fluid", "FLUID"); m.fluid_type = "DOMAIN"
    ds = m.domain_settings
    ds.domain_type = "GAS"
    ds.resolution_max = P["res"]
    ds.cache_directory = os.path.join(WORK, name, "cache")
    ds.cache_type = "ALL"
    ds.cache_data_format = "OPENVDB"
    ds.cache_frame_start, ds.cache_frame_end = 1, P["frames"]
    ds.use_dissolve_smoke = True
    ds.dissolve_speed = P["dissolve"]
    ds.use_dissolve_smoke_log = True
    ds.vorticity = P["vort"]
    ds.beta = P.get("heat", 2.5)              # heat buoyancy: the smoke climbs on its own after the puff
    ds.time_scale = P.get("time", 1.0)        # sim seconds per frame second: the clip's pace
    ds.use_noise = False                      # chunky billows read as drawn smoke; fine noise reads as photo smoke
    for side in ("top", "left", "right", "front", "back"):      # open: smoke leaves the box instead of piling on a wall
        setattr(ds, "use_collision_border_" + side, bool(P.get("walls")) and side != "top")
    ds.use_adaptive_domain = False
    c, r = P["emitter"]
    em = ico("emitter", c, r)
    fm = em.modifiers.new("Fluid", "FLUID"); fm.fluid_type = "FLOW"
    fs = fm.flow_settings
    fs.flow_type = "SMOKE"
    fs.flow_behavior = "INFLOW"
    fs.flow_source = "MESH"
    fs.surface_distance = 1.5
    fs.smoke_color = (1, 1, 1)
    fs.temperature = 1.0
    fs.density = 1.0
    fs.use_initial_velocity = True
    fs.velocity_coord = P["vel"]
    fs.velocity_normal = P.get("normal", 0.0)
    fs.velocity_random = 0.25
    pulses = P.get("pulses") or [P["inflow"]]
    fs.use_inflow = False
    em.keyframe_insert(data_path='modifiers["Fluid"].flow_settings.use_inflow', frame=0)
    for a, b in pulses:
        for f, on in ((int(a), True), (int(b), True), (int(b) + 1, False)):
            fs.use_inflow = on
            em.keyframe_insert(data_path='modifiers["Fluid"].flow_settings.use_inflow', frame=f)
    fc = em.animation_data.action.fcurves.find('modifiers["Fluid"].flow_settings.use_inflow')
    for k in fc.keyframe_points:
        k.interpolation = "CONSTANT"
    em.hide_render = True
    s, size, seed = P["turb"]
    bpy.ops.object.effector_add(type="TURBULENCE", location=((lo[0] + hi[0]) / 2, 0, (lo[2] + hi[2]) / 2))
    t = bpy.context.active_object
    t.field.strength, t.field.size, t.field.seed, t.field.flow = s, size, seed, P.get("tflow", 0.0)
    if P["wind"]:
        bpy.ops.object.effector_add(type="WIND", location=(lo[0], 0, (lo[2] + hi[2]) / 2), rotation=(0, math.pi / 2, 0))
        w = bpy.context.active_object
        w.field.strength = P["wind"]
        w.field.noise = .4
    if P.get("lift"):
        # The rise. Mantaflow's heat buoyancy barely lifts gas at this scale (a 2026-12-10 check of the billow sims:
        # their tops stall about 1 m up and they only drift on the wind), so an upward wind does the work, strongest
        # at the rim and falling off as 1/height^power above lift[1] m - the plume shoots out, then rises ever slower.
        s_, d0, pw = P["lift"]
        rim = P["chimney"]["top"] if P.get("chimney") else lo[2]
        bpy.ops.object.effector_add(type="WIND", location=(0, 0, rim - d0 * .5), rotation=(0, 0, 0))
        u = bpy.context.active_object
        u.field.strength = s_
        u.field.noise = .25
        u.field.falloff_type = "SPHERE"
        u.field.falloff_power = pw
        u.field.use_min_distance = True
        u.field.distance_min = d0
    sc.frame_start, sc.frame_end = 1, P["frames"]
    return sc, dom, em


def bake(sc, dom):
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob == dom)
    bpy.context.view_layer.objects.active = dom
    with bpy.context.temp_override(scene=sc, active_object=dom, object=dom, selected_objects=[dom]):
        r = bpy.ops.fluid.bake_all()
    print(f"bake: {r}")


# ---------------------------------------------------------------- the drawing

def node(nt, kind, x, y, **kw):
    n = nt.nodes.new(kind); n.location = (x, y)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def math_(nt, op, x, y, a=None, b=None):
    n = node(nt, "ShaderNodeMath", x, y, operation=op)
    if a is not None: n.inputs[0].default_value = a
    if b is not None: n.inputs[1].default_value = b
    return n


def toon_material(pal, px, hatch=7.0):
    """Flat cel bands from N.L (key light upper left, towards the camera), pen hatching in screen pixels."""
    mat = bpy.data.materials.new("toon_smoke")
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear(); L = nt.links.new
    out = node(nt, "ShaderNodeOutputMaterial", 1400, 0)
    emi = node(nt, "ShaderNodeEmission", 1200, 0)
    geo = node(nt, "ShaderNodeNewGeometry", -800, 0)
    key = Vector((-.55, -.45, .70)).normalized()
    dot = node(nt, "ShaderNodeVectorMath", -600, 0, operation="DOT_PRODUCT")
    dot.inputs[1].default_value = key
    L(geo.outputs["Normal"], dot.inputs[0])
    shade = math_(nt, "MULTIPLY_ADD", -400, 0, .5, .5)          # N.L -1..1 -> 0..1
    L(dot.outputs["Value"], shade.inputs[0])
    ramp = node(nt, "ShaderNodeValToRGB", -200, 100)
    cr = ramp.color_ramp; cr.interpolation = "CONSTANT"
    stops = PALETTES[pal]
    while len(cr.elements) < len(stops):
        cr.elements.new(.99)
    for el, (pos, hexc) in zip(cr.elements, stops):
        el.position, el.color = pos, srgb(hexc)
    L(shade.outputs[0], ramp.inputs["Fac"])
    # pen hatching: lines every SP px at +45 deg in the shadow band, and at -45 deg too in the core shadow
    tc = node(nt, "ShaderNodeTexCoord", -800, -300)
    sep = node(nt, "ShaderNodeSeparateXYZ", -600, -300)
    L(tc.outputs["Window"], sep.inputs[0])
    W, H = px
    xs = math_(nt, "MULTIPLY", -400, -260, None, W); L(sep.outputs[0], xs.inputs[0])
    ys = math_(nt, "MULTIPLY", -400, -360, None, H); L(sep.outputs[1], ys.inputs[0])
    SP, WIDTH = hatch, .3
    masks = []
    for i, op in enumerate(("ADD", "SUBTRACT")):
        s = math_(nt, op, -200, -260 - 140 * i); L(xs.outputs[0], s.inputs[0]); L(ys.outputs[0], s.inputs[1])
        d = math_(nt, "DIVIDE", 0, -260 - 140 * i, None, SP); L(s.outputs[0], d.inputs[0])
        fr = math_(nt, "FRACT", 150, -260 - 140 * i); L(d.outputs[0], fr.inputs[0])
        ln = math_(nt, "LESS_THAN", 300, -260 - 140 * i, None, WIDTH); L(fr.outputs[0], ln.inputs[0])
        lim = (stops[1][0], stops[0][0] + .14)[i]                 # where each set of lines starts
        sh = math_(nt, "LESS_THAN", 300, -500 - 100 * i, None, lim); L(shade.outputs[0], sh.inputs[0])
        mk = math_(nt, "MULTIPLY", 450, -260 - 140 * i); L(ln.outputs[0], mk.inputs[0]); L(sh.outputs[0], mk.inputs[1])
        masks.append(mk)
    both = math_(nt, "MAXIMUM", 600, -300); L(masks[0].outputs[0], both.inputs[0]); L(masks[1].outputs[0], both.inputs[1])
    amt = math_(nt, "MULTIPLY", 750, -300, None, .8); L(both.outputs[0], amt.inputs[0])
    mix = node(nt, "ShaderNodeMix", 950, 0, data_type="RGBA", blend_type="MIX")
    L(amt.outputs[0], mix.inputs["Factor"])
    L(ramp.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = srgb(INK)
    L(mix.outputs[2], emi.inputs["Color"])
    L(emi.outputs[0], out.inputs["Surface"])
    return mat


def freestyle(sc, line_px):
    sc.render.use_freestyle = True
    sc.render.line_thickness_mode = "ABSOLUTE"
    sc.render.line_thickness = 1.0
    vl = sc.view_layers[0]
    vl.use_freestyle = True
    fs = vl.freestyle_settings
    fs.mode = "EDITOR"
    fs.crease_angle = math.radians(120)
    ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("ink")
    ls.select_by_visibility = True; ls.visibility = "VISIBLE"
    ls.select_by_edge_types = True
    for k in ("select_silhouette", "select_border", "select_contour", "select_external_contour"):
        setattr(ls, k, True)
    for k in ("select_crease", "select_suggestive_contour", "select_ridge_valley", "select_material_boundary",
              "select_edge_mark"):
        setattr(ls, k, False)
    st = ls.linestyle or bpy.data.linestyles.new("ink")
    ls.linestyle = st
    st.color = srgb(INK)[:3]
    st.thickness = line_px
    st.thickness_position = "CENTER"
    st.caps = "ROUND"
    st.chaining = "PLAIN"
    st.use_same_object = True
    st.geometry_modifiers.new("smooth", "BEZIER_CURVE").error = 3.0
    jit = st.geometry_modifiers.new("hand", "PERLIN_NOISE_1D")
    jit.frequency, jit.amplitude, jit.octaves = 14.0, 1.1, 2
    taper = st.thickness_modifiers.new("taper", "ALONG_STROKE")
    taper.mapping = "CURVE"
    cv = taper.curve.curves[0]
    cv.points[0].location = (0, .25); cv.points[1].location = (1, .25)
    cv.points.new(.5, 1.0)
    taper.curve.update()
    taper.value_min, taper.value_max = 0.0, 1.6
    wob = st.thickness_modifiers.new("weight", "NOISE")
    wob.amplitude, wob.period = line_px * .35, 18.0
    wob.blend = "ADD"


def framing(P):
    """(x0, z0), (x1, z1): the world box the frame shows (P['frame'], else the domain's x-z face)."""
    if P.get("frame"):
        return P["frame"]
    lo, hi = P["domain"]
    return (lo[0], lo[2]), (hi[0], hi[2])


def camera(sc, P):
    W, H = P["px"]
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    link(cam)
    cam.data.type = "ORTHO"
    (x0, z0), (x1, z1) = framing(P)
    w, h = x1 - x0, z1 - z0
    cam.data.ortho_scale = max(w, h * W / H) if W >= H else max(h, w * H / W)
    # looking along +y, tipped down by P['pitch'] degrees (the plate's view of the chimney top), aimed at the frame's
    # centre: an ortho camera's distance changes nothing but the clipping
    p = math.radians(P.get("pitch", 0.0))
    fwd = Vector((0, math.cos(p), -math.sin(p)))
    cam.location = Vector(((x0 + x1) / 2, 0, (z0 + z1) / 2)) - fwd * 10
    cam.rotation_euler = (math.pi / 2 - p, 0, 0)
    cam.data.clip_end = 100
    sc.camera = cam
    return cam


def px_per_m(P):
    """Rendered px per metre (the ortho framing of camera())."""
    W, H = P["px"]
    (x0, z0), (x1, z1) = framing(P)
    w, h = x1 - x0, z1 - z0
    return max(W, H) / (max(w, h * W / H) if W >= H else max(h, w * H / W))


def anchor_px(P):
    """Where the emitter sits in the rendered frame, in px from the top left - worked out from the camera() framing
    (an ortho camera centred on the frame box, ortho_scale across the frame's longer side, tipped down by pitch), not
    world_to_camera_view, which read a camera whose matrix had not been updated yet and put every anchor at the
    frame's centre. For a chimney clip the anchor is the middle of the flue's rim (where the game pins it)."""
    W, H = P["px"]
    (x0, z0), (x1, z1) = framing(P)
    w, h = x1 - x0, z1 - z0
    S = max(w, h * W / H) if W >= H else max(h, w * H / W)
    k = max(W, H) / S
    (ex, ey, ez), _ = P["emitter"]
    if P.get("chimney"):
        ex, ey, ez = 0.0, 0.0, P["chimney"]["top"]
    p = math.radians(P.get("pitch", 0.0))
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    up = (ey * math.sin(p) + (ez - cz) * math.cos(p))     # the camera's up axis is (0, sin p, cos p)
    return [round(W / 2 + (ex - cx) * k, 1), round(H / 2 - up * k, 1)]


_JIT = None


def lobes(a, g, lo, P):
    """Drawn smoke is bubbly: round lobes with creases between them, not one smooth lump. A cellular field (Worley F1:
    the distance to the nearest of a jittered lattice of points, cell P['cell'] world units) scales the density by
    1 +- P['lobe'] - most near the points, least on the Voronoi walls between them - so the iso-surface swells into a
    lobe round every point and folds in between. The lattice rides with the puff's density-weighted centre (and turns
    slowly with it), so the lobes travel with the smoke instead of the smoke sliding through a fixed pattern."""
    import numpy as np
    global _JIT
    if _JIT is None:
        _JIT = np.random.default_rng(7).random((16, 16, 16, 3)).astype(np.float32) * .8 + .1
    o = np.array(g.transform.indexToWorld(lo))
    vs = np.array(g.transform.indexToWorld((lo[0] + 1, lo[1] + 1, lo[2] + 1))) - o
    ax = [o[i] + np.arange(a.shape[i]) * vs[i] for i in range(3)]
    w = a / a.sum()
    cen = [float((w.sum(axis=tuple(j for j in range(3) if j != i)) * ax[i]).sum()) for i in range(3)]
    cell = P["cell"]
    X, Y, Z = np.meshgrid(*[(ax[i] - cen[i]) / cell for i in range(3)], indexing="ij")
    ci = [np.floor(X).astype(np.int32), np.floor(Y).astype(np.int32), np.floor(Z).astype(np.int32)]
    best = np.full(a.shape, 9.0, dtype=np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = ci[0] + dx, ci[1] + dy, ci[2] + dz
                j = _JIT[cx % 16, cy % 16, cz % 16]
                d = (cx + j[..., 0] - X) ** 2 + (cy + j[..., 1] - Y) ** 2 + (cz + j[..., 2] - Z) ** 2
                np.minimum(best, d, out=best)
    m = np.clip(1 - np.sqrt(best) / .8, 0, 1)
    return a * (1 + P["lobe"] * (2 * m - 1))


def shape_vdb(src, dst, P, t=0.0):
    """The sim's density, drawn-smoke shaped: blurred into soft lobes (a separable gaussian, sigma P['blur'] voxels),
    then divided by P['rel'] x this frame's peak, so the mesher's level 1.0 is one coherent puff however thin the
    sim gets (no crumbs). Over P['fade'] (clip fractions) the level climbs to the peak itself, so the puff shrinks
    smoothly to nothing - the end of a clip is a shape dissolving, not a cut. Returns (peak, level) or None."""
    import numpy as np
    import pyopenvdb as vdb
    g = next((x for x in vdb.readAllGridMetadata(src) if x.name == "density"), None)
    if g is None:
        return None
    g = vdb.read(src, "density")
    lo, hi = g.evalActiveVoxelBoundingBox()
    if any(h < l for l, h in zip(lo, hi)):
        return None
    pad = int(3 * P.get("blur", 1.5)) + 2
    lo = tuple(v - pad for v in lo)
    a = np.zeros(tuple(h - l + 1 + pad for l, h in zip(lo, hi)), dtype=np.float32)
    g.copyToArray(a, ijk=lo)
    s = P.get("blur", 1.5)
    r = int(3 * s)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum()
    for ax in range(3):
        b = np.zeros_like(a)
        for i, w in zip(range(-r, r + 1), k):
            b += w * np.roll(a, i, axis=ax)
        a = b
    if P.get("chimney"):
        # a chimney clip: what is still inside the flue is cut away just under the rim (the holdout hides it, but its
        # ink would show through), and the level is set by the smoke that is OUT - the source's own density below
        # would otherwise set it and leave the rising plume under the level, undrawn
        top = P["chimney"]["top"]
        zl = np.array([g.transform.indexToWorld((0, 0, lo[2] + k))[2] for k in range(a.shape[2])]) + P["domain"][0][2]
        a = a * np.clip((zl - (top - .08)) / .06, 0, 1)[None, None, :].astype(np.float32)
    peak = float(a.max())
    if peak < 1e-4:
        return None
    if P.get("lobe"):
        a = lobes(a, g, lo, P)
        peak = float(a.max())
    f0, f1 = P.get("fade", (.6, .95))
    u = min(1.0, max(0.0, (t - f0) / (f1 - f0))); u = u * u * (3 - 2 * u)
    rel = P.get("rel", .3)
    level = peak * (rel + (1.02 - rel) * u)
    if P.get("floor"):
        # a floor under the level (density units): a plume that has spread thin is drawn smaller and breaks up as it
        # really thins out, instead of the per-frame level ballooning it to the same mass until the fade cuts it
        lv = max(P["floor"], peak * rel)
        level = lv + (max(peak * 1.02, lv) - lv) * u
    out = vdb.FloatGrid()
    out.copyFromArray(a / level, ijk=lo, tolerance=.02)
    out.transform = g.transform
    out.name = "density"
    vdb.write(dst, grids=[out])
    return peak, level


def render(name, P, frame=None, out_name=None):
    out_name = out_name or name
    sc = reset()
    cam = camera(sc, P)
    vdir = os.path.join(WORK, name, "cache", "data")
    files = sorted(f for f in os.listdir(vdir) if f.endswith(".vdb"))
    vol = bpy.data.volumes.new("smoke")
    vol.filepath = os.path.join(vdir, files[0])
    vob = link(bpy.data.objects.new("smoke_vol", vol))
    vob.location = P["domain"][0]          # Mantaflow writes the VDB grids in domain space, from its lower corner
    vob.hide_render = True
    me = link(bpy.data.objects.new("smoke_mesh", bpy.data.meshes.new("smoke_mesh")))
    v2m = me.modifiers.new("v2m", "VOLUME_TO_MESH")
    v2m.object = vob
    v2m.grid_name = "density"
    v2m.threshold = 1.0                     # shape_vdb puts the puff's edge at 1.0
    v2m.resolution_mode = "VOXEL_SIZE"      # resampled finer than the sim grid: round billows, not voxel steps
    v2m.voxel_size = P["vox"]
    v2m.adaptivity = 0.0
    v2m.use_smooth_shade = True
    sm = me.modifiers.new("billow", "SMOOTH")
    sm.factor, sm.iterations = .6, P["smooth"]
    me.data.materials.append(toon_material(P["pal"], P["px"], P.get("hatch", 7.0)))
    freestyle(sc, P["line"])
    if P.get("chimney"):
        # the chimney hides the smoke still inside it (a holdout: transparent in the frame, but in front of the smoke),
        # and only the smoke is inked - Freestyle still tests its lines against the chimney, so none show through it
        ch = chimney(P)
        ch.is_holdout = True
        col = bpy.data.collections.new("smoke_ink")
        sc.collection.children.link(col)
        sc.collection.objects.unlink(me)
        col.objects.link(me)
        ls = sc.view_layers[0].freestyle_settings.linesets[0]
        ls.select_by_collection = True
        ls.collection = col
    out = os.path.join(WORK, out_name, "frames")
    os.makedirs(out, exist_ok=True)
    meta = dict(preset=name, fps=FPS, size=list(P["px"]), anchor_px=anchor_px(P), frames=[], palette=P["pal"],
                px_per_m=round(px_per_m(P), 3))
    todo = [f for f in files if frame is None or f.endswith(f"_{frame:04d}.vdb")]
    shaped = os.path.join(WORK, out_name, "shaped")
    os.makedirs(shaped, exist_ok=True)
    for f in todo:
        n = int(f.rsplit("_", 1)[1][:4])
        dst = os.path.join(shaped, f"{n:04d}.vdb")
        stat = shape_vdb(os.path.join(vdir, f), dst, P, (n - 1) / (P["frames"] - 1))
        nv = 0
        if stat:
            vol.filepath = dst
            vol.grids.load()
            bpy.context.view_layer.update()
            ev = me.evaluated_get(bpy.context.evaluated_depsgraph_get())
            nv = len(ev.data.vertices)
        if nv and (n == 1 or n % 15 == 0):
            bb = [ev.matrix_world @ Vector(b) for b in ev.bound_box]
            print(f"  {name} f{n}: {nv} verts, bounds x {min(v.x for v in bb):.2f}..{max(v.x for v in bb):.2f} "
                  f"z {min(v.z for v in bb):.2f}..{max(v.z for v in bb):.2f}", flush=True)
        path = os.path.join(out, f"{n:04d}.png")
        if nv == 0:
            img = bpy.data.images.new("blank", *P["px"], alpha=True)
            img.pixels[:] = [0.0] * (P["px"][0] * P["px"][1] * 4)
            img.filepath_raw = path; img.file_format = "PNG"; img.save()
            bpy.data.images.remove(img)
        else:
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
        meta["frames"].append(dict(n=n, verts=nv, peak=stat and round(stat[0], 4)))
    if frame is None:
        json.dump(meta, open(os.path.join(WORK, out_name, "meta.json"), "w"), indent=1)
    print(f"render {name}: {len(todo)} frames -> {out}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv[0].split(",") if argv else ["wisp_a"]
    if names == ["all"]:
        names = list(PRESETS)
    stages = [a for a in argv[1:] if a in ("bake", "render", "meta")] or ["bake", "render"]
    frame = next((int(a.split("=")[1]) for a in argv if a.startswith("frame=")), None)
    over = {k: float(v) for k, v in (a.split("=") for a in argv[1:] if "=" in a and not a.startswith(("frame=", "tag=", "look=")))}
    look = next((a.split("=")[1] for a in argv if a.startswith("look=")), "")
    tag = next((a.split("=")[1] for a in argv if a.startswith("tag=")), "")
    for base in names:
        P = dict(PRESETS[base])
        for k, v in over.items():          # e.g. heat=4 time=2.5 turb.0=0.5
            if "." in k:
                k, i = k.split("."); t = list(P[k]); t[int(i)] = v; P[k] = tuple(t)
            else:
                P[k] = int(v) if isinstance(P.get(k), int) else v
        name = base + (("_" + tag) if tag else "")
        if "bake" in stages:
            sc, dom, _ = build(name, P)
            bake(sc, dom)
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, name, f"{name}_sim.blend"))
        if "meta" in stages:               # re-anchor an existing render's meta.json without rendering
            mp = os.path.join(WORK, name, "meta.json")
            m = json.load(open(mp)); m["anchor_px"] = anchor_px(P); json.dump(m, open(mp, "w"), indent=1)
            print(name, "anchor", m["anchor_px"])
        if "render" in stages:
            render(name, P, frame, name + "_" + look if look else None)


main()
