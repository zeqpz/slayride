"""The win screens' coin: Santa's own coin (assets/sacks/coin.webp: holly on one face, the skull on the other) as a real thick
coin tumbling end over end, lit in three flat steps (coin_parts.py inks its edge), so it can turn any way in the air.

  blender -b --python tools/slayride/blender/coin.py    -> art/work/coin/####.png (24 frames, one full tumble)
  then  <venv python> tools/slayride/fx/coin_parts.py   -> frontend/assets/fx/coin.webp/.json"""
import bpy, bmesh, math, os
from mathutils import Euler
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")); OUT = os.path.join(ROOT, "art", "work", "coin"); os.makedirs(OUT, exist_ok=True)
N, R, D = 24, 1.0, .20
bpy.ops.wm.read_homefile(use_empty=True); sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.render.film_transparent = True; sc.view_settings.view_transform = "Standard"; sc.eevee.taa_render_samples = 24
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"; sc.render.resolution_x = sc.render.resolution_y = 256


def mat(img=None, col=(1, 1, 1)):
    """Its own colour times one of three steps of light."""
    m = bpy.data.materials.new("m"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); A, L = nt.nodes.new, nt.links.new
    out, em, geo, dot, ramp, mul = A("ShaderNodeOutputMaterial"), A("ShaderNodeEmission"), A("ShaderNodeNewGeometry"), A("ShaderNodeVectorMath"), A("ShaderNodeValToRGB"), A("ShaderNodeMix")
    dot.operation = "DOT_PRODUCT"; dot.inputs[1].default_value = (-.42, -.62, .66); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1
    e = ramp.color_ramp.elements; ramp.color_ramp.interpolation = "CONSTANT"; e.new(.5); e[0].position = 0; e[1].position = .22; e[2].position = .62
    for q, c in zip(e, ((.42, .27, .20, 1), (.80, .72, .62, 1), (1.12, 1.08, 1.0, 1))): q.color = c
    L(geo.outputs["Normal"], dot.inputs[0]); L(dot.outputs["Value"], ramp.inputs[0]); L(ramp.outputs[0], mul.inputs["B"])
    if img:
        t = A("ShaderNodeTexImage"); t.image = bpy.data.images.load(img); t.interpolation = "Cubic"; t.extension = "EXTEND"; L(t.outputs["Color"], mul.inputs["A"])
    else: mul.inputs["A"].default_value = (*col, 1)
    L(mul.outputs["Result"], em.inputs["Color"]); L(em.outputs[0], out.inputs[0]); return m


bm = bmesh.new(); uv = bm.loops.layers.uv.new("UV"); n = 72
ring = lambda y, r: [bm.verts.new((r * math.cos(2 * math.pi * i / n), y, r * math.sin(2 * math.pi * i / n))) for i in range(n)]
a, b = ring(-D / 2, R), ring(D / 2, R)
for vs, k, flip in ((a, 0, 1), (b, 1, -1)):
    f = bm.faces.new(vs if k else vs[::-1]); f.material_index = k
    for lp in f.loops: lp[uv].uv = (.5 + flip * lp.vert.co.x / R * .488, .5 + (1 if k == 0 else -1) * lp.vert.co.z / R * .488)      # (turned end over end, its back reads the right way up)
for i in range(n):
    f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])); f.material_index = 2 if i % 2 else 3                              # the milled rim
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("coin"); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new("coin", me); sc.collection.objects.link(ob)
for m in (mat(os.path.join(OUT, "face_a.png")), mat(os.path.join(OUT, "face_b.png")), mat(None, (.78, .36, .05)), mat(None, (.30, .10, .02))): me.materials.append(m)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.5; cam.location = (0, -10, 0); cam.rotation_euler = (math.pi / 2, 0, 0); sc.camera = cam
ob.rotation_mode = "QUATERNION"; lean = Euler((0, math.radians(18), math.radians(12))).to_quaternion()
for i in range(N):
    ob.rotation_quaternion = lean @ Euler((2 * math.pi * i / N, 0, 0)).to_quaternion(); sc.render.filepath = os.path.join(OUT, f"{i:04d}.png"); bpy.ops.render.render(write_still=True)
