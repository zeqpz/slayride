"""The cabin without its red neon (owner, 2026-12-22: "remove these red flickering bars"). The painting's own unlit edit
has the wooden beams under the tubes, with only a thin dead tube on them: the tubes' red in the lit and the clean painting is
replaced by those beams, and the dead tube is healed out of the wood. Writes p10_base_{lit,clean,unlit}.png beside the raws
(worlds.py builds the base scene from them).   python tools/slayride/scene/no_neon.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np
RAW = 'art/slayride/raw/'; W, H = 3840, 2160; K = 2
BANDS = [(0, 448, 206, 90), (252, 480, 200, 92), (452, 540, 118, 78), (148, 338, 112, 60)]          # plate units
BULBS = [(18, 537), (48, 538), (78, 524), (104, 509), (126, 493), (138, 512), (164, 513), (192, 525), (260, 538), (286, 530), (314, 522), (341, 545), (372, 550), (402, 560), (428, 565), (482, 591), (505, 594), (536, 600)]
el = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
rd = lambda n: cv2.resize(cv2.imread(RAW + n + '.png')[..., :3], (W, H), interpolation=cv2.INTER_AREA)
lit, clean, unlit = rd('p2_base_a'), rd('p3_base_clean'), rd('p3_base_unlit')
naughty = rd('p6_naughty_b')
band = np.zeros((H, W), np.uint8)
for x, y, w, h in BANDS: band[y * K:(y + h) * K, x * K:(x + w) * K] = 1
hold = np.zeros((H, W), np.uint8)                                    # the string's bulbs stay as they are painted
for x, y in BULBS: cv2.ellipse(hold, (x * K, y * K + 2), (11 * K, 16 * K), 0, 0, 360, 1, -1)


def red(a):
    b, g, r = (a[..., i].astype(int) for i in range(3)); m = ((r - np.maximum(g, b) > 70) & (r > 120)).astype(np.uint8) & band
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, el(23)); n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    return np.isin(lab, [i for i in range(1, n) if st[i, 4] > 500]).astype(np.uint8)


# the dead tube in the unlit painting, traced (painting px at 3840): each run, how wide it is
TUBE = [([(28, 1006), (52, 1012), (70, 1022), (92, 1022), (108, 1013), (118, 1001), (150, 981), (185, 962), (225, 947), (255, 945), (290, 955), (338, 972), (388, 987)], 9),
        ([(84, 1010), (102, 1011)], 6), ([(165, 960), (164, 974), (157, 988)], 6), ([(78, 1009), (74, 1020)], 6),
        ([(640, 1008), (686, 1029), (725, 1037), (748, 1048), (775, 1068), (802, 1075), (836, 1079), (856, 1095), (874, 1099)], 11),
        ([(640, 1018), (662, 1022)], 6), ([(858, 1108), (864, 1096)], 6),
        ([(928, 1125), (953, 1127), (977, 1138), (1000, 1148), (1012, 1146)], 9), ([(1014, 1147), (1033, 1145), (1053, 1150), (1070, 1162), (1095, 1164)], 9),
        ([(952, 1112), (950, 1140)], 9), ([(935, 1114), (934, 1134)], 7), ([(1078, 1138), (1073, 1158)], 7), ([(1015, 1140), (1010, 1150)], 7), ([(1020, 1140), (1032, 1140)], 5),
        ([(335, 725), (403, 722), (418, 713)], 10), ([(418, 710), (427, 723), (450, 745), (473, 758), (494, 764)], 11), ([(380, 715), (416, 712)], 9), ([(345, 713), (362, 713)], 6),
        ([(407, 722), (405, 739)], 7), ([(336, 714), (337, 736)], 8), ([(471, 741), (491, 745)], 7), ([(329, 723), (331, 726)], 6)]
DOTS = [(126, 986), (128, 1000), (158, 998), (156, 966), (214, 957), (80, 1008), (98, 1002), (675, 1012), (788, 1062), (777, 1073), (1005, 1137), (1092, 1153), (449, 725)]
tube = np.zeros((H, W), np.uint8)
for pts, w in TUBE: cv2.polylines(tube, [np.int32(pts)], False, 1, w + 5, cv2.LINE_8)
for q in DOTS: cv2.circle(tube, q, 7, 1, -1)
tube &= 1 - hold
un = cv2.inpaint(unlit, tube, 4, cv2.INPAINT_NS).astype(np.float32)
# NAUGHTY LIST's painting of the same house has the bare planks where the tubes were: they are laid in along the porch
# (its own draped tube left out), warmed to this evening's light
porch = np.zeros((H, W), np.uint8); porch[900:1130, 106:404] = 1; porch[960:1130, 560:872] = 1; porch[1100:1176, 924:1100] = 1
nb, ng, nr = (naughty[..., i].astype(int) for i in range(3)); cable = cv2.dilate(((nb - ng > 26) & (nr - ng > 12) & (nb > 110)).astype(np.uint8), el(15))
snowy = cv2.dilate(((np.minimum(nb, nr) > 120) & (nb >= nr - 40)).astype(np.uint8), el(3))
zone = cv2.dilate(red(lit), el(9)) & porch & (1 - cable) & (1 - snowy) & (1 - cv2.erode(hold, el(9)))
wa, wb = un[(zone == 1) & (un.max(2) > 45)], naughty[(zone == 1) & (naughty.max(2) > 45)]
gain = np.clip(np.median(wa, 0) / np.median(wb, 0), .8, 1.5); print('plank gain', gain.round(2))
zf = cv2.GaussianBlur(zone.astype(np.float32), (0, 0), 1.6)[..., None]
un = un * (1 - zf) + np.clip(naughty * gain, 0, 255) * zf
glass = np.zeros((H, W), np.uint8); cv2.fillPoly(glass, [np.int32([(366, 734), (464, 758), (464, 900), (362, 900)])], 1)     # the attic window stays lit
out = {}
for name, a in (('lit', lit), ('clean', clean)):
    rm = red(a); m = np.maximum(cv2.dilate(rm, el(17)) & band, rm) & (1 - cv2.erode(hold, el(5)))
    m = np.maximum(m, zone); m = m & (1 - glass)              # (the panes keep their own light: the new beam covers their top)
    f = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2)[..., None]; f = np.clip(f * 1.5 - .25, 0, 1)
    warm = np.float32([1.0, 1.05, 1.13])                              # the porch lamps still light this wood
    q = a * (1 - f) + np.clip(un * warm, 0, 255) * f
    q8 = q
    # any red left on the wood round it (a rim of glow) goes down to the wood's own colour
    q8 = q8.astype(np.float32); b, g, r = q8[..., 0], q8[..., 1], q8[..., 2]
    halo = np.clip((r - np.maximum(g, b) * 1.75 - 18) / 40, 0, 1) * band * (1 - hold) * (1 - glass) * cv2.dilate(rm, el(45)); halo = cv2.GaussianBlur(halo.astype(np.float32), (0, 0), 1.2)[..., None]
    wood = np.dstack([r * .36, r * .46, r * .74]); out[name] = q8 * (1 - halo) + wood * halo
out['unlit'] = un
# over the attic window, where the third tube hung: a beam with snow on it - the window's own sill, drawn once more above
SILL, UP = [(326, 862), (331, 851), (366, 850), (400, 860), (436, 870), (468, 873), (488, 886), (502, 901), (500, 912), (498, 921), (450, 905), (395, 897), (334, 889), (327, 884)], 146
sm = np.zeros((H, W), np.uint8); cv2.fillPoly(sm, [np.int32(SILL)], 1); sm = cv2.GaussianBlur(cv2.dilate(sm, el(3)).astype(np.float32), (0, 0), .9)
for n in out:
    f = np.zeros((H, W, 1), np.float32); f[:-UP, :, 0] = sm[UP:]; up = np.zeros_like(out[n]); up[:-UP] = out[n][UP:]
    out[n] = out[n] * (1 - f) + up * f
for n, a in out.items(): cv2.imwrite(f'{RAW}p10_base_{n}.png', np.clip(a, 0, 255).astype(np.uint8))
if len(sys.argv) > 1: cv2.imwrite(sys.argv[1], np.vstack([np.hstack([lit[640:1260, :1180], out['lit'][640:1260, :1180].astype(np.uint8)]), np.hstack([out['unlit'][640:1260, :1180].astype(np.uint8), cv2.merge([np.maximum(tube, zone) * 255] * 3)[640:1260, :1180]])]), [1, 88])
