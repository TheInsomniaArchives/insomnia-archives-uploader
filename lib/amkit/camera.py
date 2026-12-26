"""Camera: pushes, pans, handheld drift, shake, parallax, rack focus and cuts.

    cam = Camera([(0, 540, 960, 1.0), (3, 540, 800, 1.25)], handheld=1)
    with cam.view(ctx, t, depth=.3): draw_background(ctx)
    with cam.view(ctx, t):           draw_character(ctx)
Keys are (time, look-at x, look-at y, zoom[, roll degrees]).
depth: 1 is the subject plane, 0 is infinitely far, above 1 is foreground.
"""
import math
from contextlib import contextmanager
import cv2
import numpy as np
from .core import W, H, lerp, ease, wobble, clamp, from_np, to_np


class Camera:
    def __init__(self, keys, handheld=0.0, easing=ease, seed=1):
        self.keys = [tuple(k) + (0,) * (5 - len(k)) for k in keys]
        self.handheld, self.easing, self.seed, self.hits = handheld, easing, seed, []

    # ready-made moves
    @classmethod
    def push(cls, dur, x, y, z0=1.0, z1=1.18, **kw):
        """Slow move in: rising dread. Swap z0 and z1 to pull out and isolate."""
        return cls([(0, W / 2, H / 2, z0), (dur, x, y, z1)], **kw)

    @classmethod
    def pan(cls, dur, p0, p1, z=1.15, **kw):
        return cls([(0, *p0, z), (dur, *p1, z)], **kw)

    @classmethod
    def crash(cls, t0, x, y, z1=1.9, dur=.22, **kw):
        """Holds, then snaps in at t0. Use at most once an episode."""
        return cls([(0, W / 2, H / 2, 1), (t0, W / 2, H / 2, 1.03), (t0 + dur, x, y, z1), (t0 + 9, x, y, z1 * 1.06)], **kw)

    def shake(self, t0, amp=22, decay=7):
        """Impact shake in px, on a slam or knock."""
        self.hits.append((t0, amp, decay))
        return self

    def at(self, t):
        K = self.keys
        if t <= K[0][0]:
            s = list(K[0][1:])
        elif t >= K[-1][0]:
            s = list(K[-1][1:])
        else:
            i = next(i for i in range(len(K) - 1) if K[i + 1][0] > t)
            k = self.easing((t - K[i][0]) / (K[i + 1][0] - K[i][0]))
            s = [lerp(a, b, k) for a, b in zip(K[i][1:], K[i + 1][1:])]
        h = self.handheld
        if h:       # slow sway plus a fine tremor, never a loop
            s[0] += h * (9 * wobble(t, self.seed, .45) + 2.2 * wobble(t, self.seed + 1, 2.3))
            s[1] += h * (8 * wobble(t, self.seed + 2, .38) + 2.2 * wobble(t, self.seed + 3, 2.1))
            s[3] += h * .35 * wobble(t, self.seed + 4, .3)
        for t0, amp, dec in self.hits:
            if t >= t0:
                a = amp * math.exp(-dec * (t - t0))
                s[0] += a * wobble(t, 31, 17)
                s[1] += a * wobble(t, 37, 19)
        return s

    @contextmanager
    def view(self, ctx, t, depth=1.0):
        x, y, z, r = self.at(t)
        cx, cy = W / 2, H / 2
        zz = 1 + (z - 1) * lerp(.35, 1, depth) if depth <= 1 else 1 + (z - 1) * depth
        ctx.save()
        ctx.translate(cx, cy)
        ctx.rotate(math.radians(r))
        ctx.scale(zz, zz)
        ctx.translate(-cx - (x - cx) * depth, -cy - (y - cy) * depth)
        try:
            yield ctx
        finally:
            ctx.restore()

    def to_screen(self, p, t, depth=1.0):
        """Where a point on a plane lands on screen, for captions, glows and checks."""
        x, y, z, r = self.at(t)
        zz = 1 + (z - 1) * lerp(.35, 1, depth) if depth <= 1 else 1 + (z - 1) * depth
        q = ((p[0] - W / 2 - (x - W / 2) * depth) * zz, (p[1] - H / 2 - (y - H / 2) * depth) * zz)
        a = math.radians(r)
        return W / 2 + q[0] * math.cos(a) - q[1] * math.sin(a), H / 2 + q[0] * math.sin(a) + q[1] * math.cos(a)


def blur(surf, radius):
    """Soft copy of a layer (done at quarter size, so it is cheap)."""
    if radius < .7:
        return surf
    a = to_np(surf)
    h, w = a.shape[:2]
    if radius < 5:
        return from_np(cv2.GaussianBlur(a, (0, 0), radius))
    s = cv2.resize(a, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    return from_np(cv2.resize(cv2.GaussianBlur(s, (0, 0), radius / 4), (w, h), interpolation=cv2.INTER_LINEAR))


def rack(t, t0, dur=.45, near=0, far=9, reverse=False):
    """Rack focus. Returns (near blur, far blur): focus moves from the near plane
    to the far one at t0, to point the viewer at what is behind the character."""
    k = ease((t - t0) / dur)
    if reverse:
        k = 1 - k
    return lerp(near, far, k), lerp(far, near, k)


def cut(t, times):
    """Which shot is on at time t, and the time inside it: cut(t, [0, 2.1, 4.8])."""
    i = max(k for k, s in enumerate(times) if t >= s - 1e-9)
    return i, t - times[i]


def whip(frame_a, frame_b, k):
    """Whip-pan join between two BGRA frames, k 0..1 over about 6 frames."""
    f = frame_a if k < .5 else frame_b
    n = int(260 * math.sin(math.pi * clamp(k))) | 1
    out = cv2.blur(f, (n, 1)) if n > 2 else f
    return np.roll(out, int((k if k < .5 else k - 1) * -W * .7), axis=1)
