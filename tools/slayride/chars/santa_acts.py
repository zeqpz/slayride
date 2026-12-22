"""What Santa and Brutus do: every clip of rig v4 (santa_rig.py), keyed pose to pose at 30 fps; char_rig.py bakes the springs
over it and exports it, charrig.js plays it, frontend/santaplay.js decides when.

Acting notes (docs/rework/craft/animation_acting.md): goal - he runs the board, it is his joint; obstacle - it is cold, it is
late, his reindeer hates him; action - he works it from where he stands. Two-word check for every act: BIG and SMUG.
Every act: the head (the thought) leads the body by 3-6 frames, a dip the other way, the move, an overshoot, a settle that
only breathes. No two parts start or stop on the same frame.

A clip: @clip(name, frames, loop, tracks, att, loop_at, contact, release, emit, sm)
  tracks   whose bones it moves: "santa" (his body), "head", "brutus". A track it does not name goes on with what it was doing
  att      {slot: [(frame, drawing)]} - the drawings it shows (santa_rig.SLOTS). A change is a CUT: put it on the fastest frame of
           the move; char_rig.py smears the old drawing into it and the new one out of it. A head has no speed to hide under: every
           change of face gets a turn of its own here (turn(): a dip into the new direction, eyes shut, past it and back)
  loop_at  (a, b): it holds by looping frames a..b until the page lets it go on (a clip with a contact), or for ever
  contact  the frame the board must answer on (counted by the page from b)
  release  the frames a coin leaves his hand;  emit  [(frame, kind)] smoke, coins, ash, snow
  snap     {frame: {frames from it: amount}} a cut between two drawings of the same hand in the same place (the coin off his thumb):
           the first stays sharp up to it, one smear on it
  sm       {slot: [(frame, amount)]} smear added by hand (a whole figure thrown forward; the rest is measured: char_rig.py)
Directions: +x toward the reels, rotations CCW. A head that faces the reels lifts its chin CCW; the "away" head and Brutus face
the other way: CCW drops the nose."""
import math

import santa_rig as SR
from curves import FPS, bump, breath, env1, hold, shake, track, wave

CLIPS = {}
# his foley (frontend/soundworld.js), on the frames it belongs to: a cue whose peak comes late starts that much earlier
SOUNDS = {
    "cigar": [(18, "santa_draw"), (47, "santa_exhale")],
    "watch": [(12, "santa_watch_open"), (92, "santa_watch_shut")],
    "ring": [(20, "santa_knuckles"), (26, "santa_exhale")],
    "tug": [(16, "santa_chain"), (26, "santa_chain"), (33, "brutus_bellow")],
    "scratch": [(56, "santa_belly")],
    "eye": [(10, "brutus_snort")],
    "stare": [(58, "brutus_snort")],
    "b_snow": [(8, "brutus_shake"), (12, "santa_shake")],
    "b_paw": [(10, "brutus_snort"), (24, "brutus_hoof"), (42, "brutus_hoof")],
    "b_bark": [(1, "brutus_bellow")],
    "b_rise": [(2, "brutus_snort"), (6, "santa_chain")],
    "list": [(6, "santa_string")],
    "mug": [(58, "santa_draw"), (88, "santa_exhale")],
    "g_light": [(1, "santa_lighter"), (40, "santa_ember")],
    "g_rope": [(39, "santa_string")],
    "g_smoke": [(2, "santa_draw"), (43, "santa_exhale")],
    "win": [(14, "santa_knuckles")],
    "big_win": [(12, "santa_laugh"), (46, "santa_laugh"), (54, "brutus_snort"), (69, "brutus_bellow"), (126, "santa_belly")],
    "mega": [(6, "santa_rain"), (45, "brutus_shake"), (92, "santa_coin"), (107, "santa_knuckles")],
    "epic": [(4, "brutus_bellow"), (31, "brutus_hoof"), (62, "brutus_hoof"), (60, "santa_laugh"), (93, "brutus_hoof"), (100, "brutus_snort")],
    "bonus": [(8, "santa_whip"), (49, "santa_whip")],
    "anticipation": [(4, "santa_chain"), (8, "brutus_growl")],
    "lose": [(66, "santa_exhale")],
}


def clip(name, n, loop=False, tracks=("santa",), att=None, loop_at=None, contact=None, release=None, emit=(), sm=None, ember=None, cut=8, snap=None):
    def deco(fn):
        CLIPS[name] = dict(fn=fn, n=n, loop=loop, tracks=tracks, att=att or {}, loop_at=loop_at, contact=contact, release=release,
                           emit=sorted(list(emit) + [(f, "~" + c) for f, c in SOUNDS.get(name, [])]), sm=sm or {}, ember=ember, cut=cut, snap=snap or {})
        return fn
    return deco


class X:
    """One frame of one clip being posed: R(bone, turn, x, y, sx, sy) adds up."""

    def __init__(s, f, n):
        s.f, s.n, s.P = f, n, {}

    def R(s, b, r=0.0, x=0.0, y=0.0, sx=1.0, sy=1.0):
        q = s.P.get(b, (0.0, 0.0, 0.0, 1.0, 1.0))
        s.P[b] = (q[0] + r, q[1] + x, q[2] + y, q[3] * sx, q[4] * sy)

    def T(s, *keys, lag=0):
        return track(s.f - lag, list(keys))

    # ---- the body at rest: what every act starts from and comes back to
    def rest(s, br=0.0, bl=None, ws=0.0):
        """br: the breath (-1..1), bl: the belly's, a beat later; ws: which hip his weight is on (-1..1)."""
        bl = br if bl is None else bl
        s.R("hips", 1.3 * ws, 12 * ws, -3.5 * abs(ws))
        s.R("chest", -2.4 * ws, 0, 5.0 * br, 1 + .008 * br, 1 + .018 * br)
        s.R("belly", 0, 0, 2.0 * bl, 1 + .034 * bl, 1 + .018 * bl)
        s.R("shoulder_l", 0, 0, 6.5 * br - 4 * ws)
        s.R("shoulder_r", 0, 0, 6.5 * br + 4 * ws)
        s.R("coat_r", .7 * ws)
        s.R("coat_l", .6 * ws)
        s.R("chain_l1", 15 + 1.2 * ws); s.R("chain_l2", 12); s.R("chain_l3", 9)
        s.R("belly_f", 9 + 1.6 * bl, -6, 0)
        s.R("belly_h", -5 - 1.4 * bl)
        s.R("arm_r", 0, 0, -4 + 2 * br)

    def alive(s, amp=1.0):
        """A one-shot's breathing: on the clip's own clock, nothing at its two ends."""
        e = env1(s.f, s.n, 10) * amp
        s.rest(breath(s.f, 80, 1) * e, breath(s.f - 6, 80, 1) * e)

    def arm(s, a, t0, t1, lift=(0, 0), wrist=0.0, slow=1.0, via=140, extra=0.0):
        """His hand leaves his belly for the drawing `a` at t0 and goes back at t1 (att: hand_att). One arc round the elbow: the
        resting hand swings up, and at `via` (degrees round the elbow, where both drawings point the same way) it is cut for the
        other drawing, which carries the swing on, past its place and back. extra: what the act itself holds that drawing turned by."""
        k = slow
        fb, hb = a + "_f", a + "_h"
        c0, c1, B, X0 = t0 + 5 * k, t1 + 5 * k, via - 196, via - SR.HAND_DIR[a] - extra
        s.R("belly_f", s.T((-99, 0), (t0, 0), (t0 + 2 * k, 7), (c0, B), (c0 + 3 * k, 1.4 * B), (c1 - 3 * k, 1.4 * B), (c1, B), (c1 + 5 * k, 7), (c1 + 10 * k, 0)))
        s.R(fb, s.T((-99, 1.5 * X0), (c0 - 2 * k, 1.5 * X0), (c0, X0), (c0 + 5 * k, -8), (c0 + 9 * k, 2), (c0 + 13 * k, 0), (t1 - 2 * k, 0), (t1 + k, -5), (c1, X0), (c1 + 3 * k, 1.5 * X0)))
        s.R(hb, s.T((-99, 14), (c0, 14), (c0 + 4 * k, -10), (c0 + 9 * k, 4), (c0 + 13 * k, 0), (t1, 0), (c1, -12), (c1 + 4 * k, 0)) + wrist)
        u = s.T((-99, 0), (t0, 0), (t0 + 2 * k, -.18), (c0 + 4 * k, 1.08), (c0 + 9 * k, 1), (t1, 1), (c1 + 3 * k, -.06), (c1 + 8 * k, 0))
        s.R("arm_r", 0, lift[0] * u, lift[1] * u)
        s.R("shoulder_r", 0, 0, .22 * lift[1] * u)
        return u

    def coin_arm(s, fore, hand, which=("hold", "flick")):
        """The coin hands are one arm in one place: what one does the others do, so a change of drawing changes only the fingers."""
        for a in which:
            s.R(a + "_f", fore); s.R(a + "_h", hand)

    def put(s, a, pt, to, w=1.0, top=140):
        """Moves the whole arm so that a point of the drawing `a` (its sheet's px) comes to the art point `to`, as far as w says;
        last in an act: it reads the turns the act has given that arm. The arm is not lifted more than `top` (his coat would
        stretch): he bows his head the rest of the way."""
        if w <= 0:
            return
        g = lambda b: s.P.get(b, (0.0, 0.0, 0.0, 1.0, 1.0))
        x, y = SR.at("a_" + a, *pt)
        for (px, py), t in ((SR.at("a_" + a, *SR.ARMS[a][0]), g(a + "_h")[0]), (SR.ELBOW, g(a + "_f")[0] + SR.LEAN.get(a, 0))):
            c, n = math.cos(math.radians(t)), math.sin(math.radians(t))
            x, y = px + (x - px) * c + (y - py) * n, py - (x - px) * n + (y - py) * c
        x += g("arm_r")[1] + g("shoulder_r")[1]; y -= g("arm_r")[2] + g("shoulder_r")[2]
        now = g("arm_r")[2] + g("shoulder_r")[2]
        dy = -w * (to[1] - y); bow = max(0.0, now + dy - max(top, now))
        s.R("arm_r", 0, w * (to[0] - x), dy - bow)
        s.head(-.05 * bow, .1 * bow, -.8 * bow); s.R("chest", 0, 0, -.2 * bow)

    def head(s, r=0.0, x=0.0, y=0.0, sx=1.0, sy=1.0):
        """A turn shared by the neck and the head."""
        s.R("neck", .38 * r, .45 * x, .45 * y)
        s.R("head", .62 * r, .55 * x, .55 * y, sx, sy)

    def turn(s, k, d, brutus=False):
        """A change of face on frame k: a lean the other way, a dip into the turn (d: +1 toward the reels, -1 away, 0 the same
        way: only the dip), the new face on the way through, past it and back. The hat, the beard and the ears follow on their springs."""
        if not k - 6 < s.f < k + 12:
            return
        dip = s.T((k - 5, 0), (k - 3, .1), (k, 1), (k + 2, .5), (k + 5, -.25), (k + 8, 0))
        x = d * s.T((k - 5, 0), (k - 3, -4), (k, 10), (k + 2, 15), (k + 5, -2), (k + 9, 0))
        r = d * s.T((k - 5, 0), (k - 3, 2), (k, -3.5), (k + 2, -5), (k + 6, 1), (k + 10, 0))
        if brutus:
            s.R("b_neck", .5 * r, .7 * x, -13 * dip); s.R("b_head", r, 0, 0, 1 + .015 * dip, 1 - .03 * dip)
        else:
            s.head(r, x, -15 * dip, 1 + .014 * dip, 1 - .03 * dip)

    def squash(s, b, v):
        """b's squash (v < 0: flat and wide, > 0: tall), the volume kept, from its contact with the snow."""
        s.R(b, 0, 0, 0, 1 / math.sqrt(1 + v), 1 + v)

    def b_breathe(s, bb, k=1.0):
        s.R("b_chest", 0, 0, 2.2 * bb * k, 1 + .014 * bb * k, 1 + .026 * bb * k)
        s.R("b_body", 0, 0, 1.3 * bb * k)
        s.R("b_neck", .8 * bb * k)


def hand_att(a, t0, t1, slow=1.0, back="belly"):
    return [(0, "belly"), (round(t0 + 5 * slow), a), (round(t1 + 5 * slow), back)]


# =================================================================== the quiet base
@clip("idle", 240, True, att={"fig": [(0, "main")], "hand": [(0, "belly")], "arml": [(0, "hang")]})
def idle(s):
    """Three slow breaths of a heavy man, his weight rolled from one hip to the other once and a half; the hand resting on his
    gut rides it and pats it once; the fist takes up the chain and lets it out."""
    f, n = s.f, s.n
    ws = .85 * wave(f, n, 1, .1) + .4 * wave(f, n, 2, .32)
    s.rest(breath(f, n, 3), breath(f - 7, n, 3), ws)
    pat = bump(f, 128, 137) + .8 * bump(f, 140, 149)
    s.R("belly_h", -9 * pat); s.R("belly_f", -3.5 * pat); s.R("belly", 0, 0, 0, 1 - .014 * pat, 1)
    s.R("fore_l", 2.4 * wave(f, n, 1, .3) + 1.0 * wave(f, n, 3, .1)); s.R("arm_l", .8 * wave(f, n, 1, .24))
    g = hold(f, 40, 50, 74, 90)
    s.R("fore_l", 5 * g); s.R("hand_l", 3 * g + 2 * wave(f, n, 2, .45)); s.R("grip_l", -3 * g, 0, 0, 1 - .03 * g, 1 - .03 * g)


@clip("b_idle", 180, True, tracks=("brutus",), att={"bhead": [(0, "scowl")]})
def b_idle(s):
    f, n = s.f, s.n
    s.b_breathe(wave(f, n, 4))
    s.R("b_body", .5 * wave(f, n, 1, .1), 1.6 * wave(f, n, 1, .3))
    s.R("b_head", 2.2 * wave(f, n, 1, .15) + 1.0 * wave(f, n, 2, .4), 1.5 * wave(f, n, 1, .2))
    s.R("b_ear_n", 20 * bump(f, 58, 65) - 7 * bump(f, 64, 71)); s.R("b_ear_f", 17 * bump(f, 132, 139) - 6 * bump(f, 138, 145))
    s.R("b_tail1", 18 * shake(f, 3.6, hold(f, 84, 88, 104, 112)) + 3 * wave(f, n, 2)); s.R("b_tail2", 9 * shake(f, 3.6, hold(f, 84, 88, 104, 112), .2))


# =================================================================== where he looks: his head's own track
def look_clip(name, drawing, r=0.0, x=0.0, y=0.0, from_dx=8, sway=1.0):
    """He turns his head: a dip with the eyes shut, the new drawing on the way up, past it, and a hold that breathes."""
    @clip(name, 132, tracks=("head",), att={"head": [(4, drawing)]}, loop_at=(72, 132), cut=5)
    def turn(s):
        f = s.f
        go = s.T((0, 0), (4, .7), (8, 1.1), (13, .97), (18, 1), (131, 1))
        lo = f - 12
        s.turn(4, 1 if from_dx < 0 else -1)
        s.head(r * go + sway * (.9 * wave(lo, 60, 1) + .5 * wave(lo, 60, 2, .3)), x * go + sway * 1.4 * wave(lo, 60, 1, .2), y * go + sway * 1.2 * wave(lo, 60, 1, .35))
    turn.__doc__ = name
    return turn


look_clip("g_look", "look", -1.5, 4, 0, -16)
look_clip("g_front", "front", 0, 0, -2, 12)
look_clip("g_down", "away", 17, -10, -12, 16)
look_clip("g_peer", "peer", -7, 30, -8, -22, .7)


# =================================================================== short acts, one at a time (santaplay.js picks them)
@clip("cigar", 150, tracks=("santa", "head"), emit=[(48, "exhale"), (66, "exhale1")], ember=[(0, .4), (20, .5), (24, 1), (34, .8), (60, .4), (149, .4)],
      att={"hand": [(0, "belly"), (6, "fist"), (18, "cigar"), (118, "fist"), (127, "belly")], "head": [(0, "look"), (18, "blow"), (118, "look")]})
def cigar(s):
    """Takes the stub out of his teeth, holds it - cheeks full, not in a hurry - and lets the smoke roll out at the board."""
    s.alive(.5)
    for a, t0, t1 in (("fist", 1, 122),):
        u = s.arm(a, t0, t1, (-18, 18))
    fr = [(0, 0), (6, 6), (14, 40), (18, 37), (22, 39), (33, 4), (38, 7), (44, 5), (100, 5), (104, 9), (114, 40), (118, 37), (123, 30), (128, 0), (149, 0)]
    s.R("fist_f", s.T(*fr)); s.R("cigar_f", s.T((0, 37), (18, 37), (22, 39), (33, 4), (38, 7), (44, 5), (100, 5), (104, 9), (114, 40), (118, 37), (149, 37)))
    s.R("cigar_h", s.T((0, 0), (18, 0), (26, -14), (36, 5), (44, 0), (70, -6), (92, 3), (114, 0), (149, 0)))
    s.put("fist" if s.f < 18 or s.f >= 118 else "cigar", (1240, 600) if s.f < 18 or s.f >= 118 else (290, 600), (716, 296), max(hold(s.f, 6, 13, 19, 27), hold(s.f, 108, 114, 121, 127)))
    full = s.T((0, 0), (12, -.2), (26, 1), (44, 1.06), (56, .2), (84, -.5), (104, 0), (149, 0))
    s.R("chest", 2.2 * full - 4.6 * hold(s.f, 42, 52, 76, 96), 0, 7 * full, 1 + .012 * full, 1 + .03 * full)
    s.R("shoulder_l", 0, 0, 9 * full); s.R("shoulder_r", 0, 0, 7 * full); s.R("belly", 0, 0, 3 * full, 1 - .02 * full, 1)
    s.R("hips", 0, 10 * hold(s.f, 42, 54, 78, 100))
    s.head(s.T((0, 0), (10, -4), (18, 2), (32, 8), (42, 10), (50, -9), (58, -7), (76, -8), (96, 0), (112, -3), (124, 4), (134, -2), (149, 0)),
           s.T((0, 0), (18, 2), (42, -8), (52, 20), (76, 17), (100, 0), (149, 0)), 4 * full)


@clip("watch", 112, tracks=("santa", "head"), att={"hand": hand_att("watch", 4, 92), "head": [(0, "look"), (8, "front"), (100, "look")]})
def watch(s):
    """Checks the gold watch, then you, then the watch: he is billing you for this."""
    s.alive(.7)
    s.arm("watch", 4, 92, (-26, -18), via=172, extra=34)
    s.R("watch_f", s.T((0, 34), (16, 34), (111, 34)))
    look = s.T((0, 0), (14, 1), (40, 1), (47, -.35), (52, -.2), (72, -.25), (78, 1), (90, .9), (100, 0), (111, 0))
    s.head(-4 * look, 0, -16 * look, 1 + .01 * look, 1 - .02 * look)
    tap = bump(s.f, 54, 60) + bump(s.f, 62, 68)
    s.R("watch_h", 9 * tap); s.R("watch_f", -5 * tap)
    s.R("chest", s.T((0, 0), (14, -1.6), (42, -1.6), (50, 1.6), (72, 1.4), (92, 0), (111, 0)))
    s.R("shoulder_l", 0, 0, 7 * hold(s.f, 46, 52, 70, 80))


@clip("ring", 124, tracks=("santa", "head"), emit=[(23, "huff")], att={"hand": hand_att("fist", 3, 104), "head": [(0, "look"), (62, "front"), (84, "look")]})
def ring(s):
    """Huffs on the ruby, buffs it on his fur, holds it up to the light, and approves."""
    s.alive(.6)
    s.arm("fist", 3, 104, (-14, 6))
    s.R("fist_f", s.T((0, 0), (12, 0), (18, 26), (28, 28), (34, 66), (58, 62), (66, 4), (72, 9), (96, 7), (104, 0), (123, 0)))
    rub = hold(s.f, 34, 38, 54, 60)
    s.R("fist_f", 6 * math.sin(2 * math.pi * 2.6 * s.f / FPS) * rub); s.R("arm_r", 0, 0, 7 * math.sin(2 * math.pi * 2.6 * (s.f - 2) / FPS) * rub)
    s.R("fist_h", s.T((0, 0), (30, 0), (38, -18), (58, -16), (66, 8), (76, -8), (86, 9), (96, 0), (123, 0)))
    s.R("chest", s.T((0, 0), (18, -1), (24, -2.4), (32, 1), (60, 1.4), (72, -1), (123, 0)) + .8 * math.sin(2 * math.pi * 2.6 * (s.f - 1) / FPS) * rub)
    s.head(s.T((0, 0), (16, -7), (22, -10), (28, -4), (40, -12), (58, -10), (68, 6), (84, 5), (96, -4), (104, 3), (123, 0)), s.T((0, 0), (20, 12), (30, 2), (123, 0)))


@clip("tug", 128, tracks=("santa", "head", "brutus"), att={"arml": [(0, "hang"), (14, "pull"), (100, "hang")], "hand": [(0, "belly")],
      "head": [(0, "look"), (6, "away"), (62, "front"), (110, "look")], "bhead": [(0, "scowl"), (40, "bellow"), (76, "glance"), (112, "scowl")]},
      emit=[(44, "spit")])
def tug(s):
    """Two short tugs on the chain - heel. Brutus roars in his face. Santa turns to you: you see what I work with."""
    s.alive(.6)
    s.R("fore_l", s.T((0, 0), (8, -6), (14, 20), (16, 24), (98, 24), (104, -4), (112, 0), (127, 0)))
    pull = s.T((0, 0), (14, -.3), (19, 1), (23, .45), (28, 1.15), (33, .8), (42, .3), (62, .35), (96, .3), (104, 0), (127, 0))
    s.R("arm_l", -7 * pull, -6 * pull, 16 * pull); s.R("shoulder_l", 0, 0, 16 * pull)
    s.R("pull_f", 13 * pull - 4); s.R("pull_h", 10 * pull); s.R("pull_c1", -14 - 6 * pull); s.R("pull_c2", 2); s.R("pull_c3", 3)
    s.R("chest", 3.4 * pull + s.T((0, 0), (40, 0), (45, -6), (52, -4.6), (62, -1), (127, 0))); s.R("hips", 0, 8 * pull)
    jolt = s.T((0, 0), (40, 0), (44, 1), (52, .8), (62, .1), (127, 0))
    s.R("hips", 0, 16 * jolt); s.R("shoulder_r", 0, 0, 12 * jolt)
    s.head(s.T((0, 0), (8, 10), (14, 15), (38, 15), (43, -9), (50, -6), (60, 2), (70, 0), (127, 0)), s.T((0, 0), (12, -8), (40, -8), (45, 14), (60, 4), (127, 0)),
           s.T((0, 0), (12, -8), (40, -8), (46, 6), (62, 0), (127, 0)))
    # Brutus: yanked twice, plants himself, blows
    j = bump(s.f, 16, 24) + bump(s.f, 25, 34)
    s.b_breathe(breath(s.f, 44, 1) * env1(s.f, s.n))
    s.R("b_body", 2 * j, 10 * j, 4 * j); s.R("b_neck", -8 * j, 12 * j); s.R("b_head", -6 * j)
    roar = s.T((0, 0), (36, 0), (39, -.35), (43, 1.08), (48, .95), (64, 1), (74, .1), (80, 0), (127, 0))
    s.R("b_rear", -4.5 * roar); s.R("b_neck", -9 * roar, -6 * roar, 10 * roar); s.R("b_head", -7 * roar + 1.6 * shake(s.f, 11, max(0, roar)), 0, 0, 1 + .03 * roar, 1 + .03 * roar)
    s.R("b_ear_n", -12 * roar); s.R("b_ear_f", -12 * roar)
    s.R("b_tail1", 16 * shake(s.f, 4, hold(s.f, 40, 46, 66, 74)))


@clip("scratch", 96, att={"hand": [(0, "belly")]})
def scratch(s):
    """A long satisfied scratch of the gut, two slaps on it, and it goes on wobbling after he has stopped."""
    s.alive(.7)
    d = hold(s.f, 8, 14, 46, 52)
    s.R("belly_f", 11 * d); s.R("arm_r", 0, -6 * d, -10 * d)
    s.R("belly_h", 9 * shake(s.f, 3.3, d)); s.R("belly_f", 3.4 * shake(s.f, 3.3, d, -.08)); s.R("belly", 0, 2 * shake(s.f, 3.3, d, -.12), 2.4 * shake(s.f, 3.3, d, -.2))
    up = bump(s.f, 53, 61) + bump(s.f, 64, 72)
    hit = bump(s.f, 59, 66) + bump(s.f, 70, 78)
    s.R("belly_f", -13 * up + 4 * hit); s.R("belly_h", 14 * up - 6 * hit)
    s.R("belly", 0, 0, -7 * hit, 1 + .035 * hit, 1 - .03 * hit)
    s.R("chest", s.T((0, 0), (14, 1.8), (46, 2.4), (56, 1), (72, 1.6), (86, 0), (95, 0)))
    s.R("shoulder_l", 0, 0, 6 * d)


@clip("eye", 118, tracks=("santa", "head"), att={"hand": hand_att("point", 46, 88), "head": [(0, "look"), (6, "peer"), (44, "look")]})
def eye(s):
    """Leans over to eye the board above his glasses, does not like it, and tells it so with one finger."""
    s.alive(.5)
    lean = s.T((0, 0), (5, -.18), (15, 1.06), (22, 1), (44, 1.02), (52, .8), (84, .75), (100, -.05), (110, 0), (117, 0))
    s.R("chest", -7.5 * lean, 10 * lean, -6 * lean); s.R("hips", -1.5 * lean, 22 * lean, -7 * lean); s.R("shoulder_l", 0, 0, 10 * lean)
    s.arm("point", 46, 88, (4, 26), extra=32)
    s.R("point_f", 32); s.R("arm_r", 0, -124 * hold(s.f, 48, 56, 86, 96))
    jab = bump(s.f, 60, 67) + bump(s.f, 69, 76)
    s.R("arm_r", 0, 16 * jab, 2 * jab); s.R("point_f", 7 * jab); s.R("chest", -1.6 * jab)
    s.head(s.T((0, 0), (5, 3), (14, -9), (20, -7), (32, -9), (44, -5), (60, -3), (84, -3), (98, 2), (117, 0)) - 3.5 * jab, 26 * lean, -6 * lean)
    s.R("fore_l", -7 * lean)


@clip("beckon", 100, tracks=("santa", "head"), att={"hand": [(0, "belly"), (8, "open"), (27, "fist"), (42, "open"), (51, "fist"), (83, "belly")], "head": [(0, "look")]})
def beckon(s):
    """Hand it over: the open hand comes up to the board, snaps shut and is pulled in, twice. The fingers never bend - the open hand
    and the fist are two drawings, cut on the fastest frame of the grab (owner: "his fingers get messed up a lot and twist")."""
    s.alive(.6)
    f, T = s.f, s.T
    s.arm("open", 3, 78, (6, 4)); s.arm("fist", 3, 78, (0, 0), extra=0.0)
    # out to the reels / shut and in to his chest: one drive for both drawings, so the arm goes on through the cut
    out = T((0, 0), (17, 0), (22, -.15), (26, 1), (28, .5), (32, -.85), (36, -.7), (41, .4), (45, .85), (49, 1), (52, .3), (56, -1.05), (61, -.85), (72, -.8), (79, 0), (99, 0))
    for a in ("open", "fist"):
        s.R(a + "_f", -16 * out)
        s.R(a + "_h", T((0, 0), (17, 0), (22, 10), (26, -16), (28, 6), (32, 13), (38, 8), (42, -12), (46, 5), (49, -14), (52, 6), (56, 15), (62, 8), (74, 4), (80, 0), (99, 0)))
    s.R("arm_r", 0, 30 * out, 12 * abs(out) + 8 * out)
    s.R("shoulder_r", 0, 0, 5 * out)
    s.R("chest", T((0, 0), (12, 2.0), (26, -1.8), (33, 2.4), (44, -1.6), (49, -2.0), (57, 3.0), (74, 1.4), (90, 0), (99, 0)))
    s.R("hips", 0, T((0, 0), (20, 0), (27, 7), (34, -6), (48, 7), (57, -8), (76, 0), (99, 0)))
    s.R("shoulder_l", 0, 0, 7 * bump(f, 18, 62))
    s.head(T((0, 0), (14, 2), (26, -4), (33, 5), (47, -4), (56, 7), (66, 5), (80, 0), (99, 0)), T((0, 0), (26, 8), (34, -4), (48, 8), (57, -6), (76, 0), (99, 0)))


@clip("stare", 118, tracks=("head", "brutus"), att={"head": [(0, "look"), (15, "away"), (76, "front")], "bhead": [(0, "scowl"), (6, "glance"), (58, "smug"), (100, "scowl")]})
def stare(s):
    """Brutus looks up at him. He looks down at Brutus. Too long. Brutus grins first; Santa gives it to you."""
    g = s.T((0, 0), (12, -.2), (21, 1.08), (27, 1), (72, 1), (80, 0), (117, 0))
    s.head(17 * g + s.T((0, 0), (76, 0), (82, -4), (90, 1), (104, 0), (117, 0)) + 1.2 * wave(s.f, 60, 1) * env1(s.f, s.n), -8 * g, -12 * g)
    s.b_breathe(breath(s.f, 50, 1) * env1(s.f, s.n))
    up = s.T((0, 0), (4, .3), (12, -1.1), (17, -1), (56, -1), (62, -.3), (96, -.35), (106, 0), (117, 0))
    s.R("b_neck", 8 * up, 0, -6 * up); s.R("b_head", 5 * up)
    s.R("b_head", 3 * shake(s.f, 2.4, hold(s.f, 60, 64, 84, 92)))
    s.R("b_tail1", 18 * shake(s.f, 3.4, hold(s.f, 60, 66, 88, 98))); s.R("b_tail2", 9 * shake(s.f, 3.4, hold(s.f, 60, 66, 88, 98), .2))


@clip("list", 176, tracks=("santa", "head"), att={"hand": hand_att("list", 2, 156), "head": [(0, "look"), (128, "front"), (158, "look")]}, emit=[(70, "wisp")])
def listing(s):
    """NAUGHTY LIST: the parchment comes up and drops open; he reads down it, checks a name against the board, and finds yours."""
    f = s.f
    s.alive(.6)
    s.arm("list", 2, 156, (-20, 30))                                  # (it hangs in before him: the frame's post hides what he holds out)
    s.R("list1", s.T((0, 0), (8, 9), (14, -7), (20, 3), (28, 0), (175, 0))); s.R("list2", s.T((0, 0), (9, 12), (16, -9), (23, 4), (32, 0), (175, 0)))
    s.R("list3", s.T((0, 20), (10, 26), (18, -10), (26, 5), (36, 0), (175, 0)))
    read = s.T((0, 0), (20, 1), (62, 1), (68, 0), (88, 0), (94, 1), (122, 1), (130, 0), (175, 0))
    line = s.T((0, 0), (22, 0), (34, 3), (36, 2.4), (48, 6), (50, 5.4), (62, 9), (68, 0), (94, 7), (108, 10), (124, 11), (130, 0), (175, 0))
    s.head(-10 * read - 1.1 * line, 12 * read + 1.2 * math.sin(2 * math.pi * f / 13) * read, -6 * read)
    s.R("list_f", s.T((0, 0), (100, 0), (106, 7), (112, 5), (124, 6), (132, 0), (175, 0))); s.R("list_h", 5 * bump(f, 100, 110) + 6 * bump(f, 132, 142) + 6 * bump(f, 143, 153))
    s.R("chest", -2.6 * read + s.T((0, 0), (126, 0), (134, 2.4), (150, 1.6), (166, 0), (175, 0))); s.R("shoulder_l", 0, 0, 8 * hold(f, 128, 134, 146, 158))


@clip("mug", 150, tracks=("santa", "head"), att={"hand": hand_att("mug", 2, 124), "head": [(0, "look"), (54, "blow"), (84, "front"), (130, "look")]}, emit=[(92, "huff")])
def mug(s):
    """NOG BOMB: swills it round twice, tips the mug back - all of it - and breathes out fire."""
    f = s.f
    s.alive(.6)
    s.arm("mug", 2, 124, (-6, 12))
    sw, dr = hold(f, 18, 24, 38, 44), s.T((0, 0), (46, 0), (57, 1), (79, 1), (88, 0), (149, 0))
    s.R("mug_f", 6 * hold(f, 8, 16, 118, 126) + 5 * math.sin(2 * math.pi * f / 15) * sw + s.T((0, 0), (44, 0), (48, -8), (58, 16), (64, 23), (78, 32), (88, 3), (94, -4), (102, 0), (149, 0)))      # (tipped with the forearm, not the wrist)
    s.R("mug_h", 9 * math.sin(2 * math.pi * (f - 3) / 15) * sw + s.T((0, 0), (46, 0), (58, 10), (64, 13), (78, 15), (88, 3), (94, -3), (102, 0), (149, 0)))
    gulp = bump(f, 60, 67) + bump(f, 67, 74) + bump(f, 74, 80)
    s.head(s.T((0, 0), (46, -2), (58, 10), (78, 18), (88, -4), (96, 2), (108, 0), (149, 0)) + 2 * gulp, s.T((0, 0), (58, -4), (78, -10), (90, 0), (149, 0)), 4 * gulp)
    s.R("chest", s.T((0, 0), (48, -1), (60, 3), (78, 5.4), (88, -2), (98, 0), (149, 0)), 0, 3 * gulp); s.R("belly", 0, 0, 3 * gulp, 1 + .02 * gulp, 1)
    s.R("shoulder_l", 0, 0, 10 * hold(f, 84, 90, 100, 112))
    s.put("mug", (1476, 92), (664, 262), dr, 120)                 # (the rim at his lip)


# =================================================================== Brutus on his own
@clip("b_snow", 78, tracks=("brutus",), att={"bhead": [(0, "scowl"), (9, "shake"), (48, "scowl")]},
      emit=[(k, "snow") for k in (13, 16, 19, 22, 26, 30, 35)])
def b_snow(s):
    """Shakes the snow off, nose to tail: the wave runs down him, and the ears arrive last."""
    f = s.f
    s.b_breathe(breath(f, 40, 1) * env1(f, s.n))
    dip = s.T((0, 0), (8, 1), (13, .2), (50, .15), (58, -.5), (66, 0), (77, 0))
    s.R("b_neck", 7 * dip, 0, -9 * dip); s.R("b_body", 0, 0, -5 * dip)
    e = hold(f, 9, 13, 40, 52)
    for b, a, lag in (("b_head", 17, 0), ("b_neck", 8, 1.2), ("b_chest", 5, 2.4), ("b_body", 3.2, 3.6)):
        s.R(b, a * shake(f - lag, 5.4, hold(f - lag, 9, 13, 40, 52)))
    s.R("b_head", 0, 9 * shake(f, 5.4, e, .25)); s.R("b_body", 0, 4 * shake(f - 3, 5.4, e, .2))
    s.R("b_tail1", 30 * shake(f - 6, 5.4, hold(f, 16, 20, 48, 58))); s.R("b_tail2", 20 * shake(f - 7.5, 5.4, hold(f, 16, 20, 48, 58)))


@clip("b_paw", 84, tracks=("brutus",), att={"bhead": [(0, "scowl")]}, emit=[(24, "kick"), (42, "kick")])
def b_paw(s):
    """Paws the snow twice, head down: he would like to leave through somebody."""
    f = s.f
    s.b_breathe(breath(f, 30, 1) * env1(f, s.n))
    d = hold(f, 2, 12, 56, 72)
    s.R("b_neck", 15 * d, -6 * d, -18 * d); s.R("b_head", 7 * d + 1.2 * shake(f, 9, d)); s.R("b_body", 1.6 * d, -5 * d)
    lift = bump(f, 12, 26) + bump(f, 30, 44)
    x = s.T((0, 0), (12, 0), (18, -78), (25, 40), (30, 16), (36, -80), (43, 42), (54, 0), (83, 0))
    s.R("b_f1", -.4 * x, x, 74 * lift)
    s.R("b_ear_n", -14 * d); s.R("b_ear_f", -12 * d); s.R("b_tail1", 10 * d)


@clip("b_bark", 60, tracks=("brutus",), att={"bhead": [(0, "scowl"), (4, "bellow"), (40, "scowl")]}, emit=[(9, "spit"), (26, "spit")])
def b_bark(s):
    f = s.f
    bk = track(f, [(0, 0), (4, -.4), (8, 1.1), (14, .55), (20, .1), (24, 1.1), (32, .6), (42, 0), (59, 0)])
    s.b_breathe(breath(f, 30, 1) * env1(f, s.n))
    s.R("b_rear", -3.4 * bk); s.R("b_neck", -8 * bk, -8 * bk, 8 * bk); s.R("b_head", -6 * bk, 0, 0, 1 + .035 * bk, 1 + .035 * bk); s.R("b_body", 0, -6 * bk, 3 * bk)
    s.R("b_ear_n", -10 * bk); s.R("b_ear_f", -10 * bk); s.R("b_tail1", 24 * shake(f, 4, hold(f, 4, 8, 34, 46)))


@clip("b_smug", 90, tracks=("brutus",), att={"bhead": [(0, "scowl"), (6, "smug"), (72, "scowl")]})
def b_smug(s):
    f = s.f
    s.b_breathe(breath(f, 45, 1) * env1(f, s.n))
    u = s.T((0, 0), (5, .3), (12, -1.1), (18, -1), (64, -1), (76, 0), (89, 0))
    s.R("b_neck", 5 * u, 0, -5 * u); s.R("b_head", 3 * u)
    c = bump(f, 22, 30) + bump(f, 31, 39) + bump(f, 40, 48)
    s.R("b_body", 0, 0, 5 * c); s.R("b_head", 3.5 * c, 0, -3 * c); s.R("b_chest", 0, 0, 0, 1 + .02 * c, 1 - .02 * c)
    s.R("b_tail1", 22 * shake(f, 3.6, hold(f, 12, 18, 56, 68))); s.R("b_tail2", 12 * shake(f, 3.6, hold(f, 12, 18, 56, 68), .2))


@clip("b_rise", 74, tracks=("brutus",), att={"bhead": [(0, "scowl"), (3, "glance")]}, loop_at=(44, 74), cut=6)
def b_rise(s):
    """Up on his haunches, eyes on the reels, one hoof hanging: he smells it too."""
    f = s.f
    up = s.T((0, 0), (4, -.25), (11, 1.12), (16, .96), (21, 1.02), (26, 1), (73, 1))
    lo = f - 14
    s.R("b_rear", -13.5 * up + .7 * wave(lo, 30, 1), 0, 0); s.R("b_body", 0, 0, 1.4 * wave(lo, 30, 1, .3))
    s.R("b_neck", -5 * up, 8 * up, 0); s.R("b_head", 9 * up + .6 * wave(lo, 30, 2))
    s.R("b_f1", 26 * up + 3 * wave(lo, 30, 1, .2), 34 * up, 118 * up); s.R("b_f2", 18 * up + 3 * wave(lo, 30, 1, .6), 20 * up, 66 * up)
    s.b_breathe(wave(lo, 30, 2) * min(1, max(0, (f - 12) / 6)), .9)
    s.R("b_tail1", -8 * up + 3 * wave(lo, 30, 2)); s.R("b_ear_n", 10 * up); s.R("b_ear_f", 10 * up)


# =================================================================== the board's features come from him
@clip("g_light", 78, tracks=("santa", "head"), loop_at=(12, 36), contact=40, cut=5, emit=[(8, "strike"), (40, "spark")],
      att={"hand": hand_att("light", 0, 58, .8), "head": [(0, "look")]})
def g_light(s):
    """The Lighter: the brass is already out and lit; a flick of the wrist throws the flame at its cell."""
    f = s.f
    s.alive(.4)
    s.arm("light", 0, 58, (0, 26), slow=.8)
    lo = f - 12
    h = hold(f, 10, 14, 36, 38)
    s.R("light_f", 2 * wave(lo, 24, 1) * h + s.T((0, 0), (12, 11), (36, 11), (37.5, 20), (40, -25), (42, -34), (46, -20), (54, -8), (60, 0), (77, 0)))
    s.R("light_h", s.T((0, 0), (12, 0), (36, 0), (37.5, 17), (40, -14), (42, -24), (48, 5), (54, 0), (77, 0)))
    s.R("arm_r", 0, s.T((0, 0), (36, 0), (38, -18), (40, 14), (43, 8), (54, 2), (62, 0), (77, 0)), s.T((0, 0), (36, 0), (38, -10), (42, 16), (54, 0), (77, 0)))
    fl = s.T((0, 0), (7, 0), (9, 1.5), (12, .9), (15, 1.05), (36, 1.05), (37, 1.4), (39, 1.25), (41, .02), (77, .02))
    k = fl * (1 + .13 * wave(lo, 24, 3) + .09 * wave(lo, 24, 5, .3))
    s.R("flame", 7 * wave(lo, 24, 2) + s.T((0, 0), (36, 0), (37, -22), (40, 34), (77, 0)), 0, 0, max(.02, .6 * fl + .4 * k), max(.02, k))
    s.R("chest", s.T((0, 0), (5, 1.2), (12, -1), (36, -1), (38, 3.4), (42, -4.6), (50, -2), (62, 0), (77, 0)))
    s.R("hips", 0, s.T((0, 0), (36, 0), (38, -8), (42, 14), (56, 0), (77, 0)))
    s.head(s.T((0, 0), (4, -3), (12, 1), (36, 1), (38, 6), (42, -9), (48, -5), (62, 0), (77, 0)), s.T((0, 0), (36, 2), (42, 14), (56, 4), (77, 0)))


@clip("g_rope", 84, tracks=("santa", "head"), loop_at=(12, 36), contact=40, cut=5,
      att={"hand": hand_att("rope", 0, 62, .8), "head": [(0, "look"), (37, "roar"), (56, "look")]})
def g_rope(s):
    """The Cracker: its cord is in his fist, tight; he hauls it with his whole back."""
    f = s.f
    s.alive(.4)
    s.arm("rope", 0, 62, (12, 18), slow=.8)
    lo = f - 12
    h = hold(f, 10, 14, 36, 38)
    s.R("rope_f", s.T((0, 0), (12, -9), (36, -9), (38, -15), (40, 26), (42, 63), (45, 53), (52, 57), (62, 0), (83, 0)) + .8 * wave(lo, 24, 6) * h)
    s.R("rope_h", s.T((0, 0), (12, 4), (36, 4), (38, 10), (41, -16), (45, 6), (54, 0), (83, 0)))
    s.R("arm_r", 0, s.T((0, 0), (12, 14), (36, 14), (38, 26), (42, -52), (46, -40), (54, -44), (66, 0), (83, 0)), s.T((0, 0), (36, 0), (38, 8), (42, -112), (46, -96), (54, -100), (66, 0), (83, 0)))
    s.R("rope_e", s.T((0, 12), (12, 14), (36, 14), (40, 10), (44, -30), (56, -16), (83, 0)))
    s.R("chest", s.T((0, 0), (12, -3.4), (36, -3.4), (38, -5.4), (42, 9), (46, 7.4), (54, 7.6), (68, -.6), (76, 0), (83, 0)) + .4 * wave(lo, 24, 6, .2) * h)
    s.R("hips", s.T((0, 0), (36, 0), (42, 1.8), (54, 1.6), (68, 0), (83, 0)), s.T((0, 0), (12, 10), (36, 10), (38, 16), (42, -26), (54, -24), (68, 2), (76, 0), (83, 0)), s.T((0, 0), (12, -4), (36, -4), (38, -9), (42, -3), (54, -5), (70, 0), (83, 0)))
    s.R("shoulder_l", 0, 0, s.T((0, 0), (12, 5), (36, 5), (42, 16), (54, 13), (68, 0), (83, 0))); s.R("fore_l", s.T((0, 0), (36, 0), (42, -13), (52, -8), (70, 0), (83, 0)))
    s.R("coat_r", s.T((0, 0), (38, 0), (42, -2.4), (50, 1), (60, 0), (83, 0)))
    s.head(s.T((0, 0), (12, -4), (36, -4), (38, -9), (42, 11), (47, 6), (56, 7), (68, -1), (83, 0)), s.T((0, 0), (12, 12), (36, 12), (42, -14), (56, -10), (70, 0), (83, 0)))


@clip("g_smoke", 112, tracks=("santa", "head"), loop_at=(16, 40), contact=45, cut=5, ember=[(0, .5), (5, 1), (12, 1), (40, .7), (111, .4)],
      att={"hand": [(0, "belly"), (3, "fist"), (7, "cigar"), (92, "fist"), (101, "belly")], "head": [(0, "look"), (7, "blow"), (92, "look")]})
def g_smoke(s):
    """The bong's column: he takes the draw - all of it, chest up round his ears - and rolls the smoke in there himself."""
    f = s.f
    s.alive(.3)
    s.arm("cigar", -2, 200, (-10, 14), slow=.7)
    s.R("fist_f", s.T((0, 37), (92, 37), (97, 48), (111, 54))); s.R("belly_f", s.T((0, 0), (90, 0), (92, 14), (101, 52), (106, 66), (111, 60)))
    s.R("arm_r", 0, s.T((0, 0), (92, 0), (106, 10), (111, 10)), s.T((0, 0), (92, 0), (106, -14), (111, -14)))
    s.R("cigar_f", s.T((0, 66), (3, 50), (6, 37), (8, 38), (16, 6), (40, 8), (44, 16), (52, 4), (80, 6), (90, 37), (111, 37)))
    s.R("cigar_h", s.T((0, 0), (8, 0), (16, -8), (40, -6), (52, 8), (80, 0), (111, 0)))
    s.put("cigar" if 7 <= f < 92 else "fist", (290, 600) if 7 <= f < 92 else (1240, 600), (716, 296), max(hold(f, 0, 4, 8, 15), hold(f, 84, 90, 93, 100)))
    lo = f - 16
    full = s.T((0, 0), (5, -.2), (15, 1.05), (20, 1), (40, 1.08), (44, 1.16), (50, .35), (74, -.6), (92, 0), (111, 0)) + .05 * wave(lo, 24, 3) * hold(f, 14, 18, 38, 42)
    s.R("chest", 3.4 * full + s.T((0, 0), (40, 0), (43, 2), (49, -8.5), (56, -7), (74, -7.4), (92, 0), (111, 0)), 0, 11 * full, 1 + .02 * full, 1 + .05 * full)
    s.R("shoulder_l", 0, 0, 17 * full); s.R("shoulder_r", 0, 0, 13 * full); s.R("belly", 0, 0, 6 * full, 1 - .035 * full, 1 + .01 * full)
    s.R("hips", 0, s.T((0, 0), (40, -8), (49, 22), (74, 18), (92, 0), (111, 0)))
    s.head(s.T((0, 0), (6, 4), (16, 9), (40, 11), (44, 15), (49, -10), (56, -7), (74, -9), (90, -2), (111, 0)), s.T((0, 0), (16, -6), (40, -10), (49, 34), (74, 28), (92, 0), (111, 0)), 7 * full,
           1 + .035 * max(0, full) * hold(f, 8, 16, 42, 47), 1 + .02 * max(0, full) * hold(f, 8, 16, 42, 47))


# =================================================================== coins into his sacks: three ways to throw
def flick(name, R, hold_at, hop, n, doc):
    """The coin off his thumb (the act of 2026-12-14, back and refined; owner: "u could see him flick the coin in his hand").
    R: the frame it leaves; hold_at: from where the hand stands still, clear of his beard; hop: [(frame, height)] of the coin's
    little bounces on the thumb. Then his fist drops to load it, the snap is one frame - the thumb tucked, the thumb up: two
    drawings, nothing in the hand bends - and his chin follows it up."""
    @clip(name, n, tracks=("santa", "head"), release=[R], cut=4, snap={R: {0: .72, 1: .15}},
          att={"hand": [(0, "belly"), (4, "hold"), (R, "flick"), (R + 23, "belly")], "head": [(0, "look")]})
    def act(s):
        f, T, z = s.f, s.T, n - 1
        s.alive(.3)
        c = R - 5                                                     # his fist drops to load it
        s.R("belly_f", T((0, 0), (2, 7), (4, -56), (7, -78), (R + 20, -78), (R + 23, -56), (R + 28, 7), (R + 33, 0), (z, 0)))
        s.coin_arm(T((0, 72), (4, 54), (7, 9), (hold_at, -7), (hold_at + 2, -4), (c, -4), (R - 1, 0), (R, -8), (R + 2, -13), (R + 5, -7), (R + 16, -7), (R + 23, 52), (R + 26, 76), (z, 76)),
                   T((0, 12), (4, 12), (hold_at, -4), (hold_at + 3, 0), (c, 0), (R - 1, 9), (R, -7), (R + 1, -12), (R + 5, -4), (R + 14, -3), (R + 21, 8), (z, 0)))
        s.R("arm_r", 0, T((0, 0), (4, 0), (hold_at, 40), (c, 40), (R - 1, 40), (R + 2, 48), (R + 14, 40), (R + 26, 0), (z, 0)),
            T((0, -6), (2, -10), (4, 6), (hold_at - 1, 58), (hold_at + 2, 50), (c, 50), (R - 1, 24), (R, 74), (R + 2, 96), (R + 6, 84), (R + 14, 66), (R + 23, 8), (R + 28, -6), (z, 0)))
        s.R("shoulder_r", 0, 0, T((0, 0), (hold_at, 11), (c, 9), (R - 1, 2), (R + 2, 19), (R + 12, 10), (R + 26, 0), (z, 0)))
        # the coin: up off the thumb and down on it again, the hand giving under it as it lands
        up = max(0.0, max([h * (1 - ((f - t) / w) ** 2) for t, h, w in hop if abs(f - t) < w] or [0.0]))
        give = sum(bump(f, t + w - 1, t + w + 4) for t, h, w in hop) - .7 * sum(bump(f, t - w - 3, t - w + 1) for t, h, w in hop)
        s.R("tcoin", sum(9 * math.sin(math.pi * (f - t) / w) * (abs(f - t) < w) for t, h, w in hop), 0, up); s.R("arm_r", 0, 0, -5 * give)
        k = T((0, .02), (R - 1, .02), (R, .75), (R + 1, 1.12), (R + 3, 1), (R + 4, .02), (z, .02))
        s.R("ting", 0, 0, 0, k, k)
        # the rest of him: a look at the coin, down into his heels, up with it
        s.R("hips", 0, 0, T((0, 0), (hold_at, 1), (c, 0), (R - 1, -13), (R + 1, 6), (R + 5, 1), (R + 15, 0), (z, 0)))
        s.R("chest", T((0, 0), (hold_at, -1), (c, -.6), (R - 1, 3.2), (R + 1, -3.4), (R + 6, -3.6), (R + 18, -1), (R + 28, 0), (z, 0)), 0, T((0, 0), (hold_at, 2), (R - 1, -6), (R + 1, 7), (R + 8, 2), (R + 22, 0), (z, 0)))
        s.R("shoulder_l", 0, 0, T((0, 0), (R - 1, -5), (R + 1, 10), (R + 12, 4), (R + 26, 0), (z, 0)))
        s.head(T((0, 0), (hold_at - 2, -3), (hold_at + 2, -9), (c, -9), (R - 1, -6), (R + 1, 4), (R + 5, 18), (R + 15, 17), (R + 22, 6), (R + 30, -1), (z, 0)),
               T((0, 0), (hold_at, 6), (R - 1, 6), (R + 5, 0), (z, 0)), T((0, 0), (hold_at, -4), (R - 1, -8), (R + 3, 6), (R + 20, 0), (z, 0)))
    act.__doc__ = doc
    return act


# takes (2026-12-22): A one low hop, out on frame 17 - over before it is seen; C two hops, out on 23 - the second reads as a shake;
# B, this one: one hop high enough to see sky under the coin, a beat on it, the snap
flick("toss", 21, 8, [(12.5, 42, 3.6)], 60, "The single coin.")


@clip("flip", 118, tracks=("santa", "head"), emit=[(17, "coinup"), (17, "~santa_coin")], snap={17: {0: .72, 1: .15}},
      att={"hand": [(0, "belly"), (4, "hold"), (17, "flick"), (40, "fist"), (84, "belly")], "head": [(0, "look"), (56, "front"), (92, "look")]})
def flip(s):
    """Nothing to do: he flicks one up, watches it go and come, snatches it out of the air without moving his feet, and it is his:
    into the coat with it, and a pat on the pocket."""
    f, T = s.f, s.T
    s.alive(.4)
    s.R("belly_f", T((0, 0), (2, 7), (4, -56), (7, -78), (74, -78), (84, -34), (90, 10), (96, -2), (100, 6), (106, 0), (117, 0)))
    s.coin_arm(T((0, 72), (4, 54), (7, 9), (9, -7), (11, -4), (16, 0), (17, -8), (19, -13), (22, -7), (40, -5), (117, -5)),
               T((0, 12), (4, 12), (9, -4), (12, 0), (16, 9), (17, -7), (18, -12), (22, -4), (36, -2), (40, 6), (117, 0)))
    s.R("arm_r", 0, T((0, 0), (4, 0), (8, 40), (36, 40), (40, 34), (50, 20), (64, -6), (84, -4), (96, 0), (117, 0)),
        T((0, -6), (4, 6), (7, 58), (10, 50), (13, 50), (16, 24), (17, 74), (19, 92), (24, 74), (34, 70), (38, 96), (40, 104), (42, 40), (46, 54), (54, 50), (66, 12), (84, -8), (96, 0), (117, 0)))
    k = T((0, .02), (16, .02), (17, .75), (18, 1.12), (20, 1), (21, .02), (117, .02)); s.R("ting", 0, 0, 0, k, k)
    # caught: the fist closes on it, comes down with it, turns over, goes in under the lapel
    s.R("fist_f", T((0, -5), (40, -5), (42, 6), (46, 2), (54, 8), (64, 62), (70, 96), (74, 100), (84, 74), (117, 74)))
    s.R("fist_h", T((0, 0), (40, -12), (43, 9), (48, 0), (56, 6), (64, -16), (74, -22), (84, 0), (117, 0)))
    s.R("belly", 0, 0, -5 * (bump(f, 92, 98) + bump(f, 99, 105))); s.R("belly_h", 7 * (bump(f, 91, 95) + bump(f, 98, 102)))
    s.R("hips", 0, 0, T((0, 0), (12, 0), (16, -11), (18, 5), (22, 0), (36, 3), (42, -8), (48, 0), (117, 0)))
    s.R("chest", T((0, 0), (16, 2.6), (18, -3), (30, -3.4), (42, 1.6), (56, .6), (70, 2.4), (90, 0), (117, 0)))
    s.R("shoulder_r", 0, 0, T((0, 0), (8, 10), (16, 2), (19, 18), (40, 20), (46, 8), (70, 6), (90, 0), (117, 0)))
    s.head(T((0, 0), (6, -3), (10, -9), (16, -6), (19, 6), (26, 19), (32, 17), (38, 5), (42, -4), (52, 1), (66, -2), (80, 2), (96, 0), (117, 0)),
           T((0, 0), (10, 6), (26, 0), (42, 6), (56, 0), (117, 0)), T((0, 0), (16, -8), (22, 6), (42, -6), (56, 0), (117, 0)))


@clip("toss_many", 56, tracks=("santa", "head"), release=[21], emit=[(36, "laugh")], cut=4,
      att={"hand": [(0, "belly"), (3, "many"), (21, "open"), (42, "belly")], "head": [(0, "look"), (24, "laugh"), (46, "look")]})
def toss_many(s):
    """A fistful: weighed twice, wound up from the knees, lobbed underhand."""
    s.alive(.2)
    s.R("belly_f", s.T((0, 0), (1, 6), (3, -56), (6, -78), (39, -78), (42, -56), (47, 7), (52, 0), (55, 0)))
    s.coin_arm(s.T((0, 72), (3, 53), (5, 10), (7, 15), (9, 5), (12, 14), (15, 40), (17, 47), (19, 20), (21, -10), (24, -24), (55, -24)),
               s.T((0, 0), (6, 4), (11, 3), (14, 14), (17, 24), (19, 8), (21, -14), (24, -24), (55, -24)), ("many",))
    s.R("open_f", s.T((0, 10), (19, 14), (21, -4), (24, -24), (29, -15), (36, -13), (42, 59), (45, 84), (55, 84))); s.R("open_h", s.T((0, 0), (20, 14), (24, -18), (30, 5), (38, 0), (55, 0)))
    s.R("arm_r", 0, s.T((0, 0), (11, 0), (15, -22), (17, -30), (21, 36), (24, 50), (32, 20), (44, 0), (55, 0)),
        s.T((0, -20), (4, 4), (7, -10), (9, 8), (12, -8), (15, -48), (17, -60), (19, -20), (21, 36), (24, 62), (30, 40), (42, -8), (50, 0), (55, 0)))
    s.R("shoulder_r", 0, 0, s.T((0, 0), (17, -10), (23, 17), (32, 6), (46, 0), (55, 0)))
    s.R("hips", 0, s.T((0, 0), (11, 0), (17, -14), (22, 18), (34, 5), (55, 0)), s.T((0, 0), (5, -5), (8, 0), (11, -5), (16, -20), (20, 6), (24, 3), (34, 0), (55, 0)))
    s.R("chest", s.T((0, 0), (6, 1), (14, 4), (17, 5.4), (21, -5.8), (26, -6.4), (36, -1), (46, 0), (55, 0)), 0, s.T((0, 0), (16, -8), (21, 7), (30, 3), (42, 0), (55, 0)))
    s.R("shoulder_l", 0, 0, s.T((0, 0), (16, -6), (23, 13), (36, 4), (50, 0), (55, 0)))
    s.head(s.T((0, 0), (5, -3), (8, 0), (11, -3), (16, -9), (21, 5), (26, 15), (36, 13), (48, 0), (55, 0)))


# =================================================================== wins
@clip("win", 66, tracks=("santa", "head"), att={"hand": hand_att("fist", 0, 44, .8), "head": [(0, "look")]}, cut=5)
def win(s):
    """That's right: the fist comes up, closes on it, and he pulls it down into his pocket."""
    s.alive(.4)
    s.arm("fist", 0, 44, (4, 22), slow=.8)
    p = s.T((0, 0), (9, -.15), (12, -.3), (16, 1.12), (20, .9), (26, 1), (40, .96), (48, 0), (65, 0))
    s.R("arm_r", 0, 4 * p, -128 * p); s.R("fist_f", -7 * p); s.R("fist_h", -9 * p)
    s.R("chest", 3 * p, 0, -7 * p); s.R("hips", 0, 0, -9 * p); s.R("shoulder_l", 0, 0, 10 * p)
    s.head(s.T((0, 0), (8, 5), (12, 8), (16, -10), (21, -6), (28, -8), (34, -4), (42, -7), (52, 0), (65, 0)), 6 * p, -5 * p)


@clip("win2", 76, tracks=("santa", "head"), att={"hand": hand_att("point", 0, 54, .8), "head": [(0, "look"), (26, "front"), (60, "look")]}, cut=5)
def win2(s):
    """Told you: a finger at the cluster, his face at you."""
    s.alive(.4)
    s.arm("point", 0, 54, (6, 30), slow=.8, extra=34)
    j = bump(s.f, 12, 19) + bump(s.f, 34, 41) + bump(s.f, 42, 49)
    s.R("arm_r", 0, 18 * j - 104 * hold(s.f, 2, 9, 54, 62), 3 * j); s.R("point_f", 7 * j + 34); s.R("point_h", -5 * j - 8)
    s.R("chest", s.T((0, 0), (5, 2), (12, -4), (24, -2.6), (32, .6), (54, 1), (66, 0), (75, 0))); s.R("hips", 0, s.T((0, 0), (5, -5), (12, 12), (28, 6), (60, 0), (75, 0)))
    s.head(s.T((0, 0), (4, 4), (12, -7), (22, -4), (32, 3), (38, -3), (44, 3), (54, 0), (75, 0)), s.T((0, 0), (12, 14), (24, 8), (32, -4), (60, 0), (75, 0)))


def fig_swap(s, p, t0, t1, stretch=.09, lean=0.0, back=True):
    """The change into a whole-body drawing: he drops (squash, away from where he is going), and on the fastest frame he IS the
    new shape, past it and back; and the same way out at t1."""
    f = s.f
    s.squash("root", s.T((0, 0), (t0 - 2, -.15), (t0, -.10), (t0 + 2, .04), (t1 - 1, .04), (t1, -.12), (t1 + 3, .035), (t1 + 7, -.012), (t1 + 11, 0)))
    s.R("chest", s.T((0, 0), (t0 - 2, -5 if lean >= 0 else 5), (t0, 0), (t1 + 1, 2), (t1 + 6, 0)))
    s.squash(p + "_root", s.T((0, -.16), (t0 - 1, -.16), (t0, -.13), (t0 + 3, stretch), (t0 + 6, -.035), (t0 + 10, .012), (t0 + 14, 0), (t1 - 6, 0), (t1 - 2, -.13), (t1 + 2, -.16)))
    s.R(p + "_root", s.T((0, -lean), (t0, -lean), (t0 + 3, lean * .4), (t0 + 7, 0), (t1 + 2, 0)))


def fig_att(p, t0, t1, head="look"):
    return {"fig": [(0, "main"), (t0, p, 1), (t1, "main", 1)], "hand": [(0, "belly")], "arml": [(0, "hang")], "head": [(0, head, 2)]}


@clip("big_win", 158, tracks=("santa", "head", "brutus"), cut=4, emit=[(20, "laugh"), (50, "laugh"), (78, "laugh")],
      att={"fig": [(0, "main"), (6, "laugh"), (68, "main")], "hand": [(0, "belly"), (60, "watch"), (107, "belly")], "head": [(0, "look"), (60, "laugh"), (124, "look")],
           "bhead": [(0, "scowl"), (20, "glance"), (50, "smug"), (74, "bellow"), (106, "smug"), (146, "scowl")]})
def big_win(s):
    """BIG: he laughs himself off his heels, twice; then he is done for - bent, wiping his eye with a knuckle - and Brutus, who has
    been watching him, goes off too. He slaps his gut on it."""
    f = s.f
    s.alive(0)
    fig_swap(s, "laugh", 6, 68, .08, -5)
    e = hold(f, 12, 18, 62, 70)
    gust = track(f, [(0, 0), (9, 0), (15, 1.15), (24, .85), (32, .6), (39, -1.0), (43, -.9), (50, 1.1), (58, .8), (66, -.3), (157, -.3)])
    ho, bl = (math.sin(2 * math.pi * 4.6 * (f - d) / FPS) for d in (0, 2.2))
    a = e * (.55 + .45 * max(0, gust))
    s.R("laugh_hips", 2.2 * gust, -14 * gust, 6 * ho * a - 12 * abs(gust))
    s.R("laugh_chest", 7.5 * gust + 1.6 * ho * a, 0, 5 * ho * a)
    s.R("laugh_belly", 1.6 * bl * a, 0, 11 * bl * a, 1 + .035 * bl * a, 1 - .03 * bl * a)
    s.R("laugh_head", 12 * track(f - 2, [(0, 0), (15, 1), (32, .6), (39, -1.1), (50, 1), (58, .7), (66, -.4), (157, 0)]) - 2 + 3.4 * math.sin(2 * math.pi * 4.6 * (f - 1.2) / FPS) * a, 0, 5 * ho * a)
    s.R("laugh_al_u", 2 * bl * a); s.R("laugh_al_h", 5 * bl * a, 0, 6 * bl * a); s.R("laugh_ar_h", -5 * bl * a, 0, 6 * bl * a)
    # done for: bowed over it, a knuckle to the corner of his eye - in, out, in - what is left of the laugh shaking his shoulders
    b = hold(f, 64, 70, 100, 116)
    c = hold(f, 70, 74, 104, 122)
    s.arm("watch", 30, 102, (24, 134), extra=-6)
    w = track(f, [(0, 0), (72, 0), (77, 1), (82, -.7), (87, 1), (92, -.7), (97, .8), (102, 0), (157, 0)])       # in to the eye / away from it
    s.R("arm_r", 0, -34 * w, -6 * w); s.R("watch_f", -6 + 5 * w); s.R("watch_h", -4 + 9 * w)
    s.put("watch", (622, 78), (606 - 20 * w, 196 - 4 * w), hold(f, 64, 72, 98, 106), 150)
    s.R("chest", -5 * b + 1.5 * ho * c, 0, -10 * b + 6 * ho * c); s.R("hips", 0, 6 * b, -8 * b); s.R("shoulder_l", 0, 0, 13 * b + 8 * ho * c)
    s.R("belly", 0, 0, 8 * bl * c, 1 + .022 * bl * c, 1); s.R("shoulder_r", 0, 0, 5 * ho * c)
    s.head(-7 * b + 2.8 * math.sin(2 * math.pi * 4.6 * (f - 1.2) / FPS) * c - 2.5 * w * b, -4 * b, -22 * b + 6 * ho * c)
    # two great slaps on the gut, his weight in them, and it goes on wobbling after the hand has stopped
    up, hit = bump(f, 116, 127) + bump(f, 130, 141), bump(f, 125, 132) + bump(f, 139, 146)
    s.R("belly_f", -40 * up + 7 * hit); s.R("belly_h", 26 * up - 8 * hit); s.R("arm_r", 0, 14 * up, 34 * up - 10 * hit)
    wob = track(f, [(0, 0), (125, 0), (128, 1), (131, -.8), (134, .5), (137, -.2), (139, 0), (142, 1.2), (145, -.9), (148, .6), (151, -.35), (154, .1), (157, 0)])
    s.R("belly", 3 * wob, 0, -11 * wob, 1 + .05 * wob, 1 - .045 * wob); s.R("chest", 3 * up - 2.4 * hit); s.R("hips", 0, 0, -6 * hit)
    s.head(4 * up - 4 * hit)

    # Brutus: a look up at him, a snigger, then he roars with it
    s.b_breathe(breath(f, 40, 1) * env1(f, s.n), .8)
    look = hold(f, 18, 25, 44, 52)
    s.R("b_neck", -6 * look, 0, 5 * look)
    sn = math.sin(2 * math.pi * 4 * f / FPS)
    j, big = hold(f, 50, 56, 140, 150), hold(f, 71, 77, 98, 108)
    s.R("b_body", 0, 0, (4 + 5 * big) * max(0, sn) * j); s.R("b_head", (2.5 + 3 * big) * sn * j - 9 * big, 0, 0, 1 + .02 * big, 1 + .02 * big)
    s.R("b_neck", -9 * big, -4 * big, 8 * big + 3 * sn * j); s.R("b_rear", -2.5 * big); s.R("b_ear_n", -9 * big); s.R("b_ear_f", -9 * big)
    t = hold(f, 50, 56, 138, 150)
    s.R("b_tail1", 20 * shake(f, 4, t)); s.R("b_tail2", 11 * shake(f, 4, t, .2))


@clip("mega", 166, tracks=("santa", "head", "brutus"), cut=4, emit=[(9, "coins"), (12, "coins"), (42, "coins"), (50, "laugh"), (85, "coinfall"), (108, "bite"), (114, "bite")],
      att={"fig": [(0, "main"), (7, "rain"), (72, "main")], "hand": [(0, "belly"), (62, "open"), (93, "coin"), (141, "belly")],
           "head": [(0, "look"), (104, "roar"), (119, "look"), (128, "front"), (152, "look")], "bhead": [(0, "scowl"), (45, "shake"), (60, "glance"), (98, "scowl")]})
def mega(s):
    """MEGA: everything he has goes straight up in the air, coat and all, and once more. One comes down on Brutus. The last one he
    picks out of the air, bites - twice, he trusts nobody - and shows you: real."""
    f = s.f
    s.alive(0)
    fig_swap(s, "rain", 7, 72, .13, 0)
    s.R("hips", 0, 0, -26 * hold(f, 0, 5, 7, 10))
    th = s.T((0, 0), (7, -.6), (10, 1.2), (14, .85), (20, 1), (32, -.7), (36, -.8), (42, 1.2), (47, .9), (60, .6), (70, -.4), (165, 0))   # more! more!
    s.squash("rain_root", -.075 * max(0, -th) * hold(f, 14, 20, 60, 66) + .03 * max(0, th) * hold(f, 14, 20, 60, 70))
    sw = math.sin(2 * math.pi * (f - 10) / 46) * hold(f, 18, 30, 60, 72)
    wv = hold(f, 22, 30, 60, 72)
    s.R("rain_hips", 1.6 * sw, 12 * sw, -7 * abs(sw)); s.R("rain_chest", -3.4 * sw, 0, 10 * th, 1, 1 + .015 * th)
    s.R("rain_al_u", -14 * th + 4 * sw, 0, 8 * th); s.R("rain_ar_u", 14 * th + 4 * sw, 0, 8 * th)
    s.R("rain_al_f", -12 * th - 7 * math.sin(2 * math.pi * (f - 14) / 23) * wv); s.R("rain_ar_f", 12 * th - 7 * math.sin(2 * math.pi * (f - 17) / 23) * wv)
    s.R("rain_al_h", 10 * math.sin(2 * math.pi * (f - 17) / 23) * wv); s.R("rain_ar_h", 10 * math.sin(2 * math.pi * (f - 20) / 23) * wv)
    s.R("rain_head", 4 * sw - 5 * bump(f, 7, 26), 0, 7 * th)
    s.R("rain_cl1", -13 * th - 4 * math.sin(2 * math.pi * (f - 12) / 28) * wv); s.R("rain_cr1", 13 * th - 4 * math.sin(2 * math.pi * (f - 16) / 28) * wv)
    # the coin: his hand up for it, plucked down out of the air, to his teeth, a jerk of the head on each bite, held out
    s.R("belly_f", s.T((0, 0), (136, -78), (141, -56), (146, 7), (151, 0), (165, 0)))
    up = s.T((0, 1), (72, .7), (78, 1.1), (83, 1), (91, 1.06), (94, .2), (97, -.1), (165, 0))
    s.R("arm_r", 0, s.T((0, -20), (91, -20), (96, 12), (104, 26), (117, 26), (123, -30), (134, -30), (143, 0), (165, 0)), 74 * up + s.T((0, 0), (96, 0), (104, -34), (117, -34), (123, 14), (134, 14), (143, 0), (165, 0)))
    s.R("shoulder_r", 0, 0, 20 * up)
    s.R("open_f", s.T((0, -4), (72, -10), (80, 3), (91, 0), (93, 12), (165, 12))); s.R("open_h", s.T((0, 0), (80, -8), (90, 4), (165, 4)))
    s.R("coin_f", s.T((0, 12), (92, 10), (95, 30), (98, 24), (104, 59), (117, 59), (123, 22), (127, 27), (134, 25), (137, 20), (141, 64), (144, 90), (165, 90)))
    s.R("coin_h", s.T((0, 0), (92, 10), (96, -12), (104, 4), (117, 4), (123, -8), (134, 0), (165, 0)))
    bite = bump(f, 105, 111) + bump(f, 111, 117)
    s.put("coin", (1410, 500), (684, 268), hold(f, 97, 104, 116, 122)); s.R("arm_r", 0, 78 * hold(f, 117, 124, 134, 141), 26 * hold(f, 117, 124, 134, 141))
    s.head(s.T((0, 0), (72, 6), (78, 17), (91, 18), (97, 3), (104, 1), (117, 1), (124, -4), (134, 2), (140, -3), (146, 0), (165, 0)) + 9 * bite, 16 * hold(f, 100, 105, 114, 120) - 10 * bite, 5 * bite)
    s.R("chest", s.T((0, 0), (74, 2), (90, 2.6), (95, -3), (102, -1), (117, -1), (126, 1.6), (150, 0), (165, 0)) + 1.6 * bite); s.R("shoulder_l", 0, 0, s.T((0, 0), (90, 9), (96, -3), (110, 4), (128, 9), (146, 0), (165, 0)))
    s.R("hips", 0, s.T((0, 0), (72, 0), (90, 6), (96, -5), (104, 0), (165, 0)))
    # Brutus takes one on the head
    s.b_breathe(breath(f, 40, 1) * env1(f, s.n), .8)
    d = s.T((0, 0), (42, 0), (45, 1.1), (49, .2), (58, 0), (165, 0))
    s.R("b_neck", 9 * d, 0, -16 * d); s.R("b_body", 0, 0, -8 * d); s.R("b_head", 14 * shake(f, 5.4, hold(f, 46, 49, 54, 61)))
    g = hold(f, 60, 67, 88, 98)
    s.R("b_neck", -7 * g, 0, 6 * g); s.R("b_head", -4 * g)


@clip("epic", 166, tracks=("santa", "head", "brutus"), att=dict(fig_att("rodeo", 9, 150), bhead=[(0, "scowl"), (3, "bellow"), (152, "scowl")]), cut=4,
      emit=[(22, "laugh"), (31, "kick"), (62, "kick"), (93, "kick"), (54, "laugh"), (118, "laugh")])
def epic(s):
    """EPIC: he is on the reindeer. Three bucks, the hat going round, and nobody is steering."""
    f = s.f
    s.alive(0)
    fig_swap(s, "rodeo", 9, 150, .1, 7)
    s.R("hips", 0, -18 * hold(f, 0, 7, 9, 12), -26 * hold(f, 0, 6, 9, 12))
    s.R("b_body", 0, 0, -16 * hold(f, 0, 6, 9, 14)); s.R("b_rear", -9 * bump(f, 4, 16)); s.R("b_neck", -8 * bump(f, 3, 16))
    b = track(f, [(0, 0), (9, .2), (15, 1.1), (22, .9), (31, -.9), (36, -.5), (46, 1.05), (53, .85), (62, -.9), (67, -.5), (77, 1), (84, .8), (93, -.9), (98, -.4),
                  (108, .7), (122, .55), (138, .3), (150, 0), (165, 0)])        # up on the hind legs / down on the front
    s.R("rodeo_hips", 12 * b, 0, 20 * b); s.R("rodeo_bch", 8 * b + 1.5 * shake(f, 7, hold(f, 10, 16, 130, 146)))
    s.R("rodeo_bnk", 7 * track(f - 2, [(0, 0), (15, 1), (31, -1), (46, 1), (62, -1), (77, 1), (93, -1), (110, .5), (150, 0)]))
    s.R("rodeo_bhd", 9 * track(f - 4, [(0, 0), (15, 1), (31, -.8), (46, 1), (62, -.8), (77, 1), (93, -.8), (110, .5), (150, 0)]))
    kick = lambda d: math.sin(2 * math.pi * (f - d) / 15) * hold(f, 12, 18, 128, 146)
    s.R("rodeo_fl_a", -10 * b + 12 * kick(0)); s.R("rodeo_fl_b", 16 * kick(3)); s.R("rodeo_fn_a", -8 * b + 11 * kick(7)); s.R("rodeo_fn_b", 16 * kick(10))
    s.R("rodeo_hn", -3 * b); s.R("rodeo_hf", -3 * b)
    lag = track(f - 4, [(0, 0), (15, 1), (31, -1.1), (46, 1), (62, -1.1), (77, 1), (93, -1.1), (110, .6), (150, 0)])
    s.R("rodeo_sh", 6 * lag, 0, -14 * b + 10 * lag); s.R("rodeo_sc", 8 * lag - 3 * b); s.R("rodeo_head", -9 * lag)
    whirl = 2 * math.pi * (f - 10) / 17
    w = hold(f, 12, 20, 132, 148)
    s.R("rodeo_ha_u", 10 * math.sin(whirl) * w + 6 * lag); s.R("rodeo_ha_f", 20 * math.sin(whirl - .7) * w); s.R("rodeo_hat", 28 * math.sin(whirl - 1.5) * w)
    s.R("rodeo_leg", -9 * b); s.R("rodeo_boot", -10 * lag); s.R("rodeo_coat", 10 * lag); s.R("rodeo_rein", 5 * b)


@clip("bonus", 122, tracks=("santa", "head"), att=fig_att("whip", 9, 106), contact=20, cut=4, emit=[(20, "crack"), (62, "crack")],
      sm={"fig": [(0, 0), (17, 0), (19, .7), (21, .5), (23, 0), (58, 0), (61, .6), (64, 0)]})
def bonus(s):
    """The trigger: he takes the chain off his fist and cracks it over the board. Twice. The board had better move."""
    f = s.f
    s.alive(0)
    fig_swap(s, "whip", 9, 106, .06, 8)
    s.R("hips", 0, -34 * hold(f, 0, 7, 9, 12), -20 * hold(f, 0, 6, 9, 12)); s.R("chest", 8 * hold(f, 0, 7, 9, 12))
    k = [(0, -1), (9, -1), (14, -1.1), (20, 1.1), (25, .8), (34, .9), (46, .2), (54, -1), (61, 1.1), (66, .8), (78, .9), (100, .3), (106, 0), (121, 0)]
    c = track(f, k)                                                       # drawn back / thrown forward
    s.R("whip_hips", -2.5 * c, 26 * c, -8 * max(0, c)); s.R("whip_chest", -7 * c); s.R("whip_head", 5 * track(f - 2, k))
    s.R("whip_ar_u", -19 * track(f - 1, k)); s.R("whip_ar_f", -24 * track(f - 2, k)); s.R("whip_ar_h", -26 * track(f - 3, k)); s.R("whip_lk", -14 * track(f - 4, k))
    s.R("whip_al_u", 12 * track(f - 2, k)); s.R("whip_al_f", 10 * track(f - 4, k)); s.R("whip_al_h", 14 * track(f - 5, k)); s.R("whip_coat", -7 * track(f - 5, k))
    for i in range(8):                                                    # the throw runs out along the links and bites at the end
        v = track(f - 4 - 1.15 * i, k)
        s.R(f"wc{i + 1}", (62 if i == 0 else 13) * -min(0, v) * 1.6 - (13 + 1.2 * i) * max(0, v) * (1 if i else .4)
            + 10 * math.sin(2 * math.pi * (f - 2.2 * i) / 26) * hold(f, 26, 32, 48, 54))


@clip("anticipation", 98, tracks=("santa", "head"), loop_at=(58, 98), cut=4,
      att={"fig": [(0, "main"), (6, "lean")], "hand": [(0, "belly")], "arml": [(0, "hang")], "head": [(0, "look"), (3, "peer")]})
def anticipation(s):
    """Two scatters down: he goes in over the board, chain wound tight round his fist, and does not breathe out."""
    f = s.f
    s.alive(0)
    fig_swap(s, "lean", 6, 200, .05, 9)
    s.R("chest", 5 * hold(f, 0, 4, 5, 8)); s.head(6 * hold(f, 0, 4, 6, 9), 10 * hold(f, 0, 4, 6, 9))
    lo = f - 18
    q = min(1, max(0, (f - 14) / 8))
    c = .5 + .5 * wave(lo, 40, 1)                                         # creeping in and catching himself
    s.R("lean_hips", -1.2 * c * q, 10 * c * q, -5 * c * q); s.R("lean_chest", -1.6 * c * q, 0, 3 * wave(lo, 40, 2, .1) * q)
    s.R("lean_head", (-2.4 * c + .8 * wave(lo, 40, 4)) * q, 14 * c * q, -3 * c * q); s.R("lean_belly", 0, 0, 2.4 * wave(lo, 40, 2) * q, 1 + .012 * wave(lo, 40, 2) * q, 1)
    s.R("lean_al_f", 2.4 * wave(lo, 40, 4, .2) * q); s.R("lean_al_u", -3 * c * q); s.R("lean_ar_f", 0, 0, 2 * wave(lo, 40, 2, .2) * q)


@clip("antic_out", 26, tracks=("santa", "head"), att={"fig": [(0, "lean"), (6, "main")], "hand": [(0, "belly")], "head": [(0, "look")]}, cut=3)
def antic_out(s):
    s.alive(0)
    s.squash("lean_root", s.T((0, 0), (3, .02), (6, -.12), (25, -.12)))
    s.squash("root", s.T((0, -.12), (6, -.1), (10, .04), (15, -.012), (20, 0), (25, 0)))
    s.R("chest", s.T((0, -6), (6, -5), (12, 2), (18, 0), (25, 0))); s.head(s.T((0, -8), (6, -8), (13, 3), (20, 0), (25, 0)))


@clip("lose", 138, tracks=("santa", "head"), att={"hand": hand_att("open", 62, 100), "head": [(0, "look"), (24, "front"), (120, "look")]}, emit=[(54, "ash"), (92, "wisp")], cut=6)
def lose(s):
    """The bonus that never came. He looks at the board. He looks at you. The ash falls off his cigar. Well?"""
    s.alive(.5)
    sag = s.T((0, 0), (4, .3), (16, 1.05), (22, 1), (60, 1), (72, .2), (98, .3), (112, 0), (137, 0))
    s.R("chest", 1.2 * sag, 0, -9 * sag, 1, 1 - .014 * sag); s.R("shoulder_l", 0, 0, -9 * sag); s.R("shoulder_r", 0, 0, -9 * sag); s.R("belly", 0, 0, -3 * sag, 1 + .02 * sag, 1)
    s.arm("open", 62, 100, (10, 24))
    sh = hold(s.f, 70, 77, 90, 100)
    s.R("shoulder_l", 0, 0, 20 * sh); s.R("shoulder_r", 0, 0, 14 * sh); s.R("open_f", -13 * sh); s.R("open_h", -8 * sh)
    s.R("fore_l", -9 * sh); s.R("hips", 0, -6 * sh)
    s.head(s.T((0, 0), (8, -5), (20, -6), (30, 1), (68, 0), (76, 8), (90, 7), (104, 0), (124, -3), (137, 0)), s.T((0, 0), (10, 6), (22, 6), (32, 0), (137, 0)), -7 * sag + 3 * sh)


# ------------------------------------------------------------------ the rig as char_rig.py wants it
FACING = {"away": -1, "front": 0, "scowl": -1, "bellow": -1, "shake": -1, "smug": -1, "glance": 1}


def pose(name, f, n):
    s = X(f, n)
    C = CLIPS[name]
    C["fn"](s)
    for a, d in SR.LEAN.items():                                    # (drawings turned over since the acts were written: santa_rig.py)
        s.R(a + "_f", d)
    for slot in ("head", "bhead"):                                  # every change of face, wherever an act makes one
        K = C["att"].get(slot, [])
        fig = C["att"].get("fig", [])
        for (_, was), (k, now) in zip(K, K[1:]):
            hidden = slot == "head" and any(a[1] != "main" and a[0] <= k and (i + 1 == len(fig) or fig[i + 1][0] > k) for i, a in enumerate(fig))
            if was != now and not hidden:
                d = FACING.get(now, 1) - FACING.get(was, 1)
                s.turn(k, (d > 0) - (d < 0), slot == "bhead")
    return s.P


def face_curves(name, f, n):
    """The two faces with moving parts ("away", Brutus's scowl): what they do on each clip."""
    w = {}
    if name == "g_down":
        w["s_squint"] = .25
    if name == "g_down":
        w["s_scowl"] = .5
    if name == "tug":
        w["s_scowl"] = .8 * hold(f, 6, 14, 38, 44)
        w["b_growl"] = hold(f, 16, 22, 36, 42) + .5 * hold(f, 112, 116, 120, 127)
    if name == "stare":
        w["s_squint"] = .7 * hold(f, 20, 30, 60, 70)
    if name == "b_paw":
        w["b_growl"] = hold(f, 6, 14, 56, 72); w["b_jaw"] = .3 * hold(f, 6, 14, 56, 72)
    if name == "b_idle":
        w["b_growl"] = .8 * hold(f, 96, 106, 122, 134); w["b_alert"] = .5 * hold(f, 30, 36, 52, 62)
    if name == "b_snow":
        w["b_happy"] = .7 * hold(f, 50, 56, 66, 76)
    return w


def ember(name, f, n):
    k = CLIPS[name]["ember"]
    if k:
        return round(track(f, k) + .04 * math.sin(2 * math.pi * f / 24), 3)
    return round(.42 + .06 * math.sin(2 * math.pi * f / (n if CLIPS[name]["loop"] else 40)), 3)


RIG = dict(art=(1260, 1536), ground=1525, top=4, bones=SR.BONES, face_bones=SR.FACE_BONES,
           ik={}, parts=SR.parts() if SR.ACT else [], face_pieces=SR.FACE_PIECES,
           springs=SR.SPRINGS, points={}, slots=SR.SLOTS, live_fx={"ember": 46, "halo": 96, "ash": 26, "snowa": 44, "snowb": 44, **{f"coin{i}": 74 for i in range(8)}},
           clips={k: (c["n"], c["loop"]) for k, c in CLIPS.items()}, contact=SR.contact(), smoke=SR.SMOKE)
