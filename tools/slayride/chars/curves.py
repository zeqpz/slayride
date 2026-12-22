"""The curves every act is keyed with (char_rig.py, santa_acts.py)."""
import math

FPS = 30


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def bump(t, a, b):             # 0 -> 1 -> 0 over [a, b], eased
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    return math.sin(math.pi * u) ** 2


def hold(t, a, b, c, d):       # 0 up over [a, b], 1 until c, down to 0 by d
    if t <= a or t >= d:
        return 0.0
    if t < b:
        return ease((t - a) / (b - a))
    if t <= c:
        return 1.0
    return 1 - ease((t - c) / (d - c))


def wave(f, n, cycles, phase=0.0):
    return math.sin(2 * math.pi * (cycles * f / n + phase))


def breath(f, n, cycles, phase=0.0):
    """One breath -1 (out) .. 1 (in), repeating `cycles` times over n frames: the in-breath takes 40% of it and the
    long out-breath the rest, each half eased (C1 everywhere, so it loops without a hitch)."""
    u = (cycles * f / n + phase) % 1.0
    return -math.cos(math.pi * u / .4) if u < .4 else math.cos(math.pi * (u - .4) / .6)


def env1(f, n, edge=8):        # one-shots: everything fades in and out of the rest pose
    return ease(f / edge) * ease((n - 1 - f) / edge)


def track(f, keys, loop=0):
    """An animator's track: values keyed at frames, eased through on a Catmull-Rom (Hermite) curve - velocity carries
    through a key unless its neighbours hold (equal values make a hold), so a pose overshoots and settles the way it is
    keyed. keys: [(frame, value)] sorted; before the first / after the last the end value holds. loop=n wraps."""
    if loop:
        f = f % loop
        ks = [(k[0] - loop, k[1]) for k in keys[-2:]] + list(keys) + [(k[0] + loop, k[1]) for k in keys[:2]]
    else:
        ks = [(keys[0][0] - 1, keys[0][1])] + list(keys) + [(keys[-1][0] + 1, keys[-1][1])]
        if f <= keys[0][0]:
            return keys[0][1]
        if f >= keys[-1][0]:
            return keys[-1][1]
    for i in range(1, len(ks) - 2):
        t0, v0 = ks[i]
        t1, v1 = ks[i + 1]
        if t0 <= f <= t1:
            tp, vp = ks[i - 1]
            tn, vn = ks[i + 2]
            m0 = (v1 - vp) / (t1 - tp) * (t1 - t0) if (loop or i > 1) else 0.0
            m1 = (vn - v0) / (tn - t0) * (t1 - t0) if (loop or i + 2 < len(ks) - 1) else 0.0
            u = (f - t0) / (t1 - t0)
            h00, h10, h01, h11 = 2 * u ** 3 - 3 * u * u + 1, u ** 3 - 2 * u * u + u, -2 * u ** 3 + 3 * u * u, u ** 3 - u * u
            return h00 * v0 + h10 * m0 + h01 * v1 + h11 * m1
    return ks[-2][1]


def shake(f, hz, env, phase=0.0):   # a shake at hz (30 fps frames), scaled by env
    return math.sin(2 * math.pi * (hz * f / FPS + phase)) * env


def lagged(fn, f, lag):        # the same curve a few frames later (overlap: the next part arrives after the last)
    return fn(f - lag)
