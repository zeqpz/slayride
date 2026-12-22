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
        R=[(A + '02', 'bare', 26, 214, 226, 4, 1, 1.0), (B + '00', 'pine_long', -196, 26, 138, -6, 1, .9),
           (B + '03', 'grass', -520, 30, 150, -4, 1, 1.1), (A + '00', 'pine_long', 24, 82, 176, -2, 1, .85),
           (A + '01', 'pine_up', -262, 2, 128, 8, 1, .95), (B + '05', 'holly_small', -388, 18, 128, -6, 1, .9),
           (A + '06', 'holly_big', -92, 26, 184, 14, 0, .8),
           (DR + '01', None, 30, -22, 122, 0, 0, 0)]),
}
