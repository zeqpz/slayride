"""The five scenes, as data. Two coordinate spaces, both 1920 x 1080 units:
  PLATE  the painted scene (FAR + MID + STAGE), x right, y down from the picture's top left
  NEAR   the bottom corners of the window: x from the left edge (group L) or from the right edge (group R, negative),
         y UP from the bottom edge. Each group is held to its own corner, so the framing survives every window shape."""

# ---- the bones of a kit piece: polylines in fractions of its picture (the sheets were drawn from one another, so the
# same plant sits the same way in every world). `main` runs root to tip; each sub starts on it. (jig: how loose, below)
RIGS = {
    'pine_long': dict(main=[(.02, .97), (.2, .68), (.42, .42), (.68, .2), (.97, .05)],
                      subs=[('twig_l', [(.2, .68), (.22, .4), (.33, .1)], 'soft'), ('twig_b', [(.2, .68), (.42, .66), (.6, .74)], 'soft'),
                            ('twig_r', [(.42, .42), (.66, .4), (.9, .42)], 'soft')]),
    'pine_up': dict(main=[(.2, .98), (.38, .68), (.5, .42), (.62, .2), (.75, .02)],
                    subs=[('l', [(.38, .68), (.2, .55), (.08, .44)], 'soft'), ('r1', [(.42, .62), (.7, .6), (.95, .55)], 'soft'),
                          ('r2', [(.5, .42), (.75, .36), (.95, .26)], 'soft'), ('l2', [(.5, .42), (.38, .28), (.32, .1)], 'soft')]),
    'bare': dict(main=[(.03, .97), (.2, .66), (.42, .42), (.68, .25), (.97, .03)],
                 subs=[('l', [(.2, .66), (.13, .42), (.07, .22)], 'whip'), ('u', [(.42, .42), (.45, .2), (.5, .02)], 'whip'),
                       ('r', [(.22, .68), (.55, .68), (.93, .56)], 'whip')]),
    'grass': dict(main=[(.45, .98), (.44, .7), (.5, .4), (.62, .16), (.78, .04)],
                  subs=[('head_r', [(.5, .82), (.66, .5), (.9, .28)], 'whip'), ('l1', [(.42, .84), (.28, .5), (.1, .42)], 'whip'),
                        ('l2', [(.4, .9), (.2, .68), (.05, .74)], 'whip'), ('r1', [(.55, .88), (.74, .64), (.93, .76)], 'whip')]),
    'holly_big': dict(main=[(.42, .98), (.45, .76), (.5, .54), (.52, .3), (.54, .03)],
                      subs=[('ul', [(.48, .5), (.25, .36), (.02, .3)], 'leaf'), ('r', [(.52, .52), (.75, .5), (.98, .55)], 'leaf'),
                            ('ur', [(.52, .48), (.7, .26), (.88, .04)], 'leaf'), ('dl', [(.47, .56), (.3, .72), (.15, .94)], 'leaf'),
                            ('dr', [(.53, .57), (.66, .75), (.78, .97)], 'leaf'), ('berry', [(.5, .53), (.5, .66)], 'berry')]),
    'holly_small': dict(main=[(.14, .98), (.3, .74), (.45, .54), (.62, .3), (.8, .03)],
                        subs=[('l', [(.28, .76), (.16, .5), (.03, .26)], 'leaf'), ('r', [(.45, .54), (.7, .5), (.98, .5)], 'leaf'),
                              ('d', [(.3, .74), (.55, .8), (.8, .95)], 'leaf'), ('berry', [(.42, .5), (.44, .64)], 'berry')]),
    'bramble': dict(main=[(.03, .97), (.17, .6), (.36, .22), (.6, .06), (.86, .16), (.93, .42), (.72, .56)], subs=[]),
    'bramble_l': dict(main=[(.96, .97), (.84, .6), (.66, .2), (.38, .08), (.12, .24), (.12, .52), (.32, .56)], subs=[]),
    'bramble_ice': dict(main=[(.08, .98), (.2, .66), (.36, .32), (.6, .12), (.95, .08)], subs=[]),
    'thornbush': dict(main=[(.48, .98), (.48, .7), (.5, .42), (.52, .2), (.6, .02)],
                      subs=[('l', [(.44, .74), (.25, .5), (.12, .2)], 'whip'), ('l2', [(.4, .7), (.2, .64), (.05, .62)], 'whip'),
                            ('r', [(.52, .72), (.75, .5), (.93, .18)], 'whip'), ('r2', [(.56, .68), (.78, .66), (.96, .62)], 'whip')]),
    'reeds': dict(main=[(.5, .88), (.48, .6), (.46, .3), (.42, .08)],
                  subs=[('l', [(.36, .86), (.24, .55), (.08, .34)], 'whip'), ('r', [(.66, .86), (.74, .5), (.8, .2)], 'whip'), ('r2', [(.78, .88), (.88, .7), (.97, .6)], 'whip')]),
    'thistle': dict(main=[(.48, .98), (.48, .72), (.5, .5), (.46, .3), (.44, .06)],
                    subs=[('l', [(.48, .66), (.28, .54), (.18, .36)], 'whip'), ('r', [(.5, .56), (.68, .42), (.8, .28)], 'whip')]),
    'cattail': dict(main=[(.12, .98), (.3, .72), (.52, .42), (.7, .2), (.95, .02)],
                    subs=[('l', [(.2, .84), (.1, .5), (.06, .2)], 'whip'), ('r', [(.24, .8), (.6, .52), (.9, .56)], 'whip')]),
    'chain': dict(main=[(.55, .02), (.55, .16), (.55, .3), (.54, .43), (.5, .7), (.5, .97)], subs=[], hang=True),
    'tied': dict(main=[(.14, .97), (.3, .72), (.44, .5), (.62, .28), (.86, .04)],
                 subs=[('l', [(.4, .5), (.2, .35), (.03, .22)], 'leaf'), ('u', [(.42, .46), (.36, .22), (.3, .03)], 'soft'), ('r', [(.46, .5), (.75, .5), (.98, .5)], 'soft')]),
}

# ---- NEAR: (piece, rig or None for what only stands there, x, y, size = the piece's height in units, turn deg, flip, sway)
# back to front. sway scales the wind on it. perch: where a clump of snow may be knocked off (fractions of the piece).
A, B, SN, NA, ST, NO, DR = 'near_base_a_', 'near_base_b_', 'near_snowed_', 'near_naughty_', 'near_stash_', 'near_nog_', 'drift_'
NEAR = {
    'base': dict(tone=(.86, .84, .96),
        L=[(B + '02', 'bare', -24, 262, 250, -10, 0, 1.0), (A + '00', 'pine_long', -46, 150, 236, -8, 0, .8),
           (A + '01', 'pine_up', 40, 168, 214, -22, 0, .9), (B + '00', 'pine_long', 168, 44, 196, 14, 0, .85),
           (B + '01', 'pine_up', 330, 4, 172, 22, 0, .95), (A + '03', 'grass', 512, 34, 176, 2, 0, 1.15),
           (B + '04', 'holly_big', 214, 26, 196, -8, 0, .8), (A + '07', 'holly_small', 404, 22, 142, 6, 0, .9),
           (DR + '00', None, -30, -22, 128, 0, 0, 0)],
        R=[(B + '00', 'pine_long', -196, 26, 138, -6, 1, .9),
           (B + '03', 'grass', -520, 30, 150, -4, 1, 1.1), (A + '00', 'pine_long', 40, 46, 158, -4, 1, .85),
           (A + '01', 'pine_up', -262, 2, 128, 8, 1, .95), (B + '05', 'holly_small', -388, 18, 128, -6, 1, .9),
           (A + '06', 'holly_big', -92, 26, 184, 14, 0, .8),
           (DR + '01', None, 30, -22, 122, 0, 0, 0)]),
    'snowed': dict(tone=(.84, .92, 1.0), snow=(DR + '00', DR + '01', DR + '02'),
        L=[(SN + '02', 'bare', -20, 250, 262, -12, 0, 1.0), (SN + '00', 'pine_long', -60, 170, 238, -6, 0, .8),
           (SN + '06', 'bramble_ice', 470, 40, 190, 6, 0, 1.0), (SN + '01', 'pine_up', 54, 178, 206, -18, 0, .9),
           (SN + '00', 'pine_long', 150, 74, 190, 16, 0, .85), (SN + '01', 'pine_up', 318, 30, 166, 26, 0, .95), (SN + '03', 'grass', 520, 50, 170, 4, 0, 1.0),
           (SN + '04', 'holly_big', 208, 56, 178, -8, 0, .8), (SN + '05', 'holly_small', 398, 40, 136, 8, 0, .9),
           (DR + '00', None, -40, -18, 172, 0, 0, 0)],
        R=[(SN + '06', 'bramble_ice', -470, 34, 170, -4, 1, 1.0), (SN + '00', 'pine_long', -190, 40, 140, -6, 1, .9),
           (SN + '03', 'grass', -560, 40, 150, -2, 1, 1.0), (SN + '00', 'pine_long', 44, 62, 160, -4, 1, .85), (SN + '01', 'pine_up', -270, 20, 128, 10, 1, .95),
           (SN + '05', 'holly_small', -392, 34, 122, -6, 1, .9), (SN + '04', 'holly_big', -92, 50, 172, 12, 1, .8),
           (DR + '01', None, 40, -18, 166, 0, 0, 0)]),
    'naughty': dict(tone=(.9, .86, 1.0), snow=(DR + '00', DR + '01'),
        L=[(NA + '02', 'bare', -30, 270, 280, -16, 0, 1.0), (NA + '01', 'thornbush', 30, 150, 250, -10, 0, .9), (NA + '00', 'bramble', 96, 60, 262, 10, 0, .8),
           (NA + '03', 'grass', 500, 34, 178, 4, 0, 1.0), (NA + '05', 'bramble_l', 440, 20, 170, -6, 0, .9), (NA + '01', 'thornbush', 330, 16, 168, 14, 0, .9),
           (NA + '04', 'holly_big', 214, 30, 178, -10, 0, .8), (NA + '08', None, 402, 20, 52, 0, 0, 0), (NA + '09', None, 474, 26, 30, 0, 0, 0),
           (DR + '00', None, -30, -22, 124, 0, 0, 0)],
        R=[(NA + '00', 'bramble', -330, 26, 150, 4, 1, .8), (NA + '03', 'grass', -540, 30, 150, -2, 1, 1.0), (NA + '01', 'thornbush', 6, 66, 172, 10, 1, .9),
           (NA + '02', 'bare', -196, 14, 136, -10, 1, .95), (NA + '05', 'bramble_l', 20, 30, 176, -4, 0, .85),
           (NA + '04', 'holly_big', -96, 28, 158, 12, 1, .8), (NA + '07', None, -300, 14, 74, 0, 0, 0), (NA + '09', None, -330, 16, 30, 0, 0, 0),
           (DR + '01', None, 30, -22, 118, 0, 0, 0)]),
    'stash': dict(tone=(.92, .86, .78), soft=.6,
        L=[(ST + '06', None, 356, 18, 168, 0, 0, 0), (ST + '04', None, 208, 34, 214, 0, 0, 0), (ST + '08', 'tied', 470, 40, 150, 8, 0, .8),
           (ST + '05', None, 26, 120, 236, 0, 0, 0), (ST + '00', None, -90, -40, 250, 0, 0, 0), (ST + '03', None, 230, -50, 190, 0, 0, 0)],
        R=[(ST + '07', None, -330, 14, 132, 0, 0, 0), (ST + '08', 'tied', -440, 30, 126, -6, 1, .8), (ST + '04', None, -58, 34, 176, 0, 0, 0), (ST + '06', None, -184, 22, 142, 0, 0, 0),
           (ST + '03', None, 90, -44, 214, 0, 0, 0), (ST + '00', None, -260, -58, 168, 0, 0, 0)]),
    'nog': dict(tone=(.98, .86, .82), snow=(DR + '00', DR + '01'),
        L=[(NO + '02', 'pine_long', -50, 210, 240, -10, 0, .8), (NO + '03', 'thistle', 60, 176, 236, -8, 0, 1.0), (NO + '05', 'cattail', 150, 90, 230, 2, 0, 1.0),
           (NO + '01', 'reeds', 470, 24, 176, 0, 0, 1.0), (NO + '00', 'grass', 318, 40, 200, 2, 0, 1.0), (NO + '04', 'holly_big', 214, 30, 176, -10, 0, .8),
           (NO + '01', 'reeds', 40, 84, 150, 0, 1, 1.0), (NO + '07', None, 330, 8, 84, 0, 0, 0), (DR + '00', None, -30, -22, 124, 0, 0, 0)],
        R=[(NO + '00', 'grass', -500, 30, 160, -2, 1, 1.0), (NO + '03', 'thistle', 4, 62, 186, 6, 1, 1.0), (NO + '01', 'reeds', -330, 20, 134, 0, 1, 1.0),
           (NO + '02', 'pine_long', 40, 40, 152, -4, 1, .85), (NO + '05', 'cattail', -196, 24, 146, -4, 1, 1.0), (NO + '06', None, -104, 10, 138, 0, 0, 0),
           (DR + '01', None, 30, -22, 118, 0, 0, 0)]),
}


# ---- PLATE: what is cut out of each scene's painting. All rects x, y, w, h in PLATE units (1920 x 1080).
#   lit / clean / unlit   the approved painting, and its two edits: the moving things taken out, every light put out
#   out      rects where the clean edit replaces the painting (what is drawn live, or stands somewhere else now)
#   move     (rect of the thing, its new middle x and foot y, scale)
#   clouds   (rect, end that is free to ripple: 1 right, -1 left); cloud_not: sky drawn anew in the clean edit that is no part of one
#   swing    things that hang: (name, rect, pivot x, y, swing in degrees, light id or None)
#   lights   (id, kind, [rects], resolution, red only) in order: a rect takes what the ones before it left.
#            kind: fire | lamp | haunt | neon | far     resolution 1 = drawn detail, .125 = only the soft spill
#   bulbs    middles of the string's bulbs
#   chimney  middle of the flue's mouth and its width
_CAB = [(0, 0), (30, 60), (60, 200), (95, 165), (165, 200), (230, 262), (300, 285), (398, 285), (440, 425), (497, 370), (530, 470), (565, 452), (640, 515), (668, 640), (0, 720)]
_POST = [(1512, 182), (1600, 196), (1645, 165), (1690, 225), (1690, 400), (1740, 330), (1790, 195), (1860, 40), (1880, 0), (1920, 0), (1920, 720), (1380, 676), (1430, 590), (1510, 520), (1585, 560), (1622, 420), (1622, 310), (1600, 252), (1512, 226)]
# the sleigh's own outline in its painting (3840 px): the same drawing in every world, so one cut fits
_SLEIGH = [(570 + (x - 88) / .82, 1590 + (y - 170) / .82) for x, y in
           [(76, 190), (108, 164), (262, 156), (392, 212), (396, 258), (520, 236), (545, 258), (534, 306), (560, 280), (610, 312), (610, 362), (594, 384), (628, 402), (600, 422), (484, 440), (472, 470), (398, 466), (300, 440),
            (130, 424), (56, 406), (74, 384), (126, 384), (106, 330), (80, 240)]]
PLATE = {
    'base': dict(lit='p10_base_lit', clean='p10_base_clean', unlit='p10_base_unlit', ground=672,      # (p2/p3 with the cabin's red neon taken out: no_neon.py)
        out=[(0, 0, 590, 200), (1330, 0, 580, 190), (1500, 236, 95, 110), (1330, 120, 385, 330), (200, 780, 480, 210), (1335, 545, 50, 90)],
        move=[((250, 790, 400, 180), 366, 884, .8)],
        heal=[(1346, 556, 22, 58)],
        clouds=[((0, 0, 585, 196), 1), ((1332, 0, 562, 188), -1)],
        swing=[('lantern', (1508, 238, 80, 104), 1547, 238, 3.2, 'lamp')],
        lights=[('win', 'fire', [(72, 525, 140, 112), (0, 530, 26, 105)], 1, 0), ('gable', 'fire', [(160, 352, 96, 104)], 1, 0),
                ('lamp_l', 'lamp', [(212, 505, 76, 216)], 1, 0), ('lamp_r', 'lamp', [(288, 520, 150, 200)], 1, 0),
                ('village', 'far', [(1236, 600, 170, 70)], 1, 0), ('post', 'lamp', [(1500, 190, 215, 600)], .5, 0),
                ('yard', 'fire', [(0, 610, 760, 260)], .125, 0), ('pool', 'lamp', [(1270, 690, 450, 200)], .125, 0)],
        bulbs=[(18, 537), (48, 538), (78, 524), (104, 509), (126, 493), (138, 512), (164, 513), (192, 525), (260, 538), (286, 530), (314, 522), (341, 545), (372, 550), (402, 560), (428, 565), (482, 591), (505, 594), (536, 600)],
        chimney=(348, 291, 84), far=(_CAB, _POST)),
    'snowed': dict(lit='p6_snowed_b', clean='p7_snowed_clean', unlit='p7_snowed_unlit', ground=672, shadow=(.2, .28, .5), dim=(.04, .13),
        out=[(0, 0, 600, 190), (440, 0, 1470, 460), (150, 775, 710, 220)],      # (the whole sky: a box's edge ran through a painted cloud, in sight on the title)
        move=[((255, 780, 360, 205), 366, 886, .82, _SLEIGH)], heal=[(1346, 556, 22, 58)],
        clouds=[((0, 0, 590, 184), 1), ((1332, 0, 565, 184), -1)], cloud_not=[(405, 155), (440, 142), (472, 142), (505, 145), (545, 141), (592, 134), (592, 190), (405, 190)],   # (hatched sky under the tail)
        swing=[('lantern', (1506, 236, 82, 106), 1546, 238, 5, 'lamp')],
        lights=[('gable', 'fire', [(150, 355, 118, 112)], 1, 0), ('lamp_r', 'lamp', [(318, 548, 170, 160)], 1, 0), ('village', 'far', [(1236, 600, 170, 70)], 1, 0),
                ('post', 'lamp', [(1500, 190, 215, 600)], .5, 0), ('yard', 'fire', [(60, 560, 560, 300)], .125, 0), ('pool', 'lamp', [(1270, 690, 450, 200)], .125, 0)],
        chimney=(348, 286, 84), far=(_CAB, _POST)),
    'naughty': dict(lit='p6_naughty_b', clean='p7_naughty_clean', unlit='p7_naughty_unlit', ground=672, shadow=(.16, .1, .34), dim=(.02, .12),
        out=[(200, 765, 700, 225)], move=[((262, 772, 380, 215), 366, 886, .82, _SLEIGH)],
        lights=[('win', 'haunt', [(110, 515, 196, 172), (68, 535, 60, 52), (0, 535, 32, 104)], 1, 0), ('gable', 'haunt', [(164, 352, 92, 104)], 1, 0),
                ('lamp_l', 'lamp', [(206, 526, 88, 160)], 1, 0), ('lamp_r', 'lamp', [(294, 526, 170, 170)], 1, 0), ('village', 'far', [(1236, 600, 170, 70)], 1, 0),
                ('yard', 'lamp', [(0, 590, 890, 330)], .125, 0)],
        kit=[('bucket', NA + '06', 1604, 207, 130, 3.6)],
        chimney=(348, 296, 74), far=([(0, 0), (560, 0), (540, 220), (440, 330), (497, 370), (530, 470), (565, 452), (640, 515), (700, 640), (0, 720)], [(1700, 0), (1560, 120), (1470, 190), (1480, 250), (1700, 300), (1560, 420), (1390, 560), (1380, 676), (1920, 720), (1920, 0)])),
    'stash': dict(lit='p6_stash_b', clean='p7_stash_clean', unlit='p7_stash_unlit', ground=0, shadow=(.12, .08, .06), dim=(.0, .1),
        out=[(1480, 0, 270, 330), (70, 205, 250, 235), (225, 98, 62, 86), (352, 8, 62, 108)],
        swing=[('lantern', (1590, 0, 112, 244), 1648, 0, 2.2, 'lamp'), ('ball0', (1522, 0, 52, 94), 1547, -6, 4, None), ('ball1', (1684, 84, 50, 72), 1709, 84, 5, None),
               ('ball2', (356, 10, 56, 104), 383, 12, 4, None), ('ball3', (228, 100, 58, 82), 257, 102, 5, None), ('lamp2', (136, 254, 92, 130), 182, 260, 2.2, 'lamp2')],
        lights=[('lampR', 'lamp', [(1000, 0, 920, 1080)], .125, 0), ('lampL', 'lamp2', [(0, 0, 1000, 1080)], .125, 0)]),
    'nog': dict(lit='p6_nog_b', clean='p7_nog_clean', unlit='p7_nog_unlit', ground=672, shadow=(.34, .14, .24), dim=(.0, .12),
        out=[(0, 0, 600, 200), (1330, 0, 580, 190), (1500, 236, 95, 110), (1330, 150, 385, 290)], heal=[(1346, 556, 22, 58)],
        patch=[{'from': 'p6_nog_a', 'x': 352, 'foot': 884, 'scale': .86, 'poly': [(400 + x, 1450 + y) for x, y in     # the leaking barrels, 3840 px
            [(272, 230), (270, 150), (320, 82), (440, 85), (530, 108), (567, 165), (562, 245), (628, 262), (648, 330), (640, 385), (705, 432), (764, 458), (752, 484), (690, 492), (630, 478), (555, 470),
             (535, 498), (470, 496), (420, 472), (330, 462), (225, 432), (180, 400), (173, 330), (200, 268), (250, 248)]]}],
        clouds=[((0, 0, 585, 196), 1), ((1332, 0, 562, 188), -1)],
        swing=[('lantern', (1508, 240, 80, 104), 1547, 241, 3.2, 'lamp')],
        lights=[('win', 'fire', [(14, 515, 214, 140)], 1, 0), ('gable', 'fire', [(126, 380, 120, 100)], 1, 0), ('lamp_l', 'lamp', [(228, 500, 80, 200)], 1, 0), ('lamp_r', 'lamp', [(308, 500, 170, 200)], 1, 0),
                ('village', 'far', [(1236, 600, 170, 70)], 1, 0), ('post', 'lamp', [(1500, 190, 215, 600)], .5, 0), ('yard', 'fire', [(0, 610, 760, 260)], .125, 0), ('pool', 'lamp', [(1270, 690, 450, 200)], .125, 0)],
        chimney=(357, 213, 62), sun=(1532, 555, 150), far=(_CAB, _POST)),
}

# ---- AIR: what blows through each scene. tone: the drawn snow's dark and light in this world's light.
#   air (read by scenery.js): gust = [min gap s, max gap s, weakest, strongest]; wind = the steady breeze, units/s;
#   flakes = [far, mid, near] counts; fall = speed; flake = kind (snow | dust | ember)
AIR = {
    'base': dict(tone=((.16, .15, .30), (.97, .95, 1.0)), smoke=((.13, .12, .2), (.86, .84, .9)), elf=1,
                 clumps=['near_base_b_08', 'near_base_b_09'],
                 air=dict(gust=[4.5, 10, .5, 1], wind=14, flakes=[230, 90, 12], fall=1, flake='snow', drift=1, smoke=[.92, 1])),
    'snowed': dict(tone=((.1, .17, .34), (.94, .98, 1.0)), smoke=((.1, .14, .24), (.84, .9, .98)), clumps=['near_snowed_08', 'near_snowed_09'],
                   air=dict(gust=[1.6, 4, .75, 1.3], wind=270, push=430, flakes=[1100, 640, 90], fall=2.2, smear=1.7, flake='snow', drift=2, calm=1.7, swing=.5, draught=.5,
                            size=[[3.6, 6.5], [7, 14], [18, 32]], smoke=[.92, 1, 170], farTone=[.8, .88, 1, .95])),
    'naughty': dict(tone=((.14, .09, .25), (.74, .72, .86)), smoke=((.1, .07, .18), (.5, .42, .66)), elf=1,
                    air=dict(gust=[4.5, 10, .5, 1], wind=10, flakes=[110, 34, 6], fall=.7, flake='snow', drift=1.6, smoke=[.85, 1], calm=.8, extra=['moon'], ink=[.05, .03, .1])),
    'stash': dict(tone=((.55, .32, .08), (1.0, .9, .56)), wisps=0, near=[('coin0', 'near_stash_09', .2, (1, 1, 1)), ('coin1', 'near_stash_10', .2, (1, 1, 1)), ('coin2', 'near_stash_11', .2, (1, 1, 1))],
                  air=dict(gust=[6, 13, .1, .3], wind=5, push=60, flakes=[0, 70, 8], fall=.16, flake='dust', drift=0, calm=.35, draught=.55, swing=.34, add=.75, size=[[2, 4], [3, 7], [9, 16]],
                           midTone=[1, .9, .62, .6], nearTone=[1, .88, .6, .4], extraNear=['coins'])),
    'nog': dict(tone=((.42, .2, .2), (1.0, .9, .8)), smoke=((.07, .04, .05), (.42, .3, .28)), ember=1, clumps=['near_nog_09', 'near_nog_09'],
                air=dict(gust=[3.5, 8, .5, 1], wind=26, flakes=[60, 54, 9], fall=-1.5, flake='ember', drift=.8, smoke=[.96, 1, 300], add=.7, size=[[3, 5], [5, 9], [10, 17]],
                         farTone=[1, .56, .2, 1], midTone=[1, .6, .22, 1], nearTone=[1, .64, .26, .95], extra=['sun'], ink=[.04, .02, .03], drip=[4, 8.5, .56, 430])),
}


# ---- DRIPS: icicle tips that melt - (tip x, tip y, where the drop lands), PLATE units. Warm windows under them: base and
# NAUGHTY LIST drip water, NOG BOMB's eaves drip cream. SNOWED IN is frozen hard
DRIPS = {
    'base': [(134, 383, 432), (219.4, 567.4, 634), (240.5, 542, 634), (487.5, 527.5, 549), (455.5, 601.5, 655), (555, 613, 668)],
    'naughty': [(134, 384, 432), (219.5, 567.5, 634), (240.5, 542, 634), (259, 534.3, 634), (455.5, 602, 655)],
    'nog': [(169, 395, 465), (230, 423.5, 481), (124, 527.5, 622), (251.5, 564.5, 690), (305, 471, 512), (455.5, 603.5, 655), (555, 616, 668)],
}
