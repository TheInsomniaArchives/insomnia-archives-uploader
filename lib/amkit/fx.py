"""Atmosphere and finishing: fog, rain, dust, light pools, shadows, grade, grain."""
import math
import cairocffi as cairo
import cv2
import numpy as np
from .core import W, H, clamp, wobble, from_np, to_np, rnd

_cache = {}


def fog_tile(seed=1, w=1536, h=1024, beta=1.9):
    """Seamless 1/f fog density, 0..1. It wraps, so there is never a hard edge."""
    key = (seed, w, h, beta)
    if key not in _cache:
        r = np.random.default_rng(seed)
        fy, fx = np.fft.fftfreq(h)[:, None] * h, np.fft.rfftfreq(w)[None] * w
        f = np.hypot(fx * .55, fy)                          # stretched sideways like real mist
        f[0, 0] = 1
        spec = np.fft.rfft2(r.standard_normal((h, w))) / f ** (beta / 2 + .5)
        spec[0, 0] = 0
        n = np.fft.irfft2(spec, (h, w))
        n = (n - n.mean()) / n.std()
        _cache[key] = np.clip(n * .22 + .42, 0, 1).astype(np.float32)
    return _cache[key]


def fog(ctx, t, color=(.62, .68, .74), density=.5, top=700, bottom=1920, speed=26, seed=1, scale=1.6):
    """Drifting fog bank. It fades out towards top and bottom, so no band is visible.
    Layer two calls at different speeds, one behind and one in front of the character."""
    tile = fog_tile(seed)
    h4, w4 = H // 4, W // 4
    ys = (np.arange(h4) * 4 / scale + t * speed * .12) % tile.shape[0]
    xs = (np.arange(w4) * 4 / scale + t * speed) % tile.shape[1]
    mx, my = np.meshgrid(xs.astype(np.float32), ys.astype(np.float32))
    a = cv2.remap(tile, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    y = np.arange(h4) * 4
    span = max(bottom - top, 1)
    up = np.clip((y - top) / (span * .45), 0, 1)
    dn = np.clip((bottom - y) / (span * .30), 0, 1) if bottom < H else np.ones(h4)
    m = (up * up * (3 - 2 * up)) * (dn * dn * (3 - 2 * dn))
    a = np.clip((a - .18) * 1.25, 0, 1) * m[:, None] * density
    px = np.stack([a * color[2], a * color[1], a * color[0], a], -1)
    s = from_np((px * 255).astype(np.uint8))
    p = cairo.SurfacePattern(s)
    p.set_filter(cairo.FILTER_BILINEAR)
    p.set_extend(cairo.EXTEND_PAD)
    p.set_matrix(cairo.Matrix(w4 / W, 0, 0, h4 / H, 0, 0))
    ctx.set_source(p)
    ctx.paint()


def rain(ctx, t, n=220, color=(.75, .82, .95), alpha=.32, slant=.10, speed=2300, length=70, seed=3):
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for layer, (k, w) in enumerate(((1, 2.4), (.65, 1.5))):
        ctx.set_source_rgba(*color, alpha * k)
        ctx.set_line_width(w)
        for i in range(n // 2):
            x0, ph = rnd(i, seed + layer) * (W + 300) - 150, rnd(i, seed + 9 + layer)
            v = speed * k * (.85 + .3 * rnd(i, seed + 5))
            y = (ph * (H + 200) + t * v) % (H + 200) - 100
            x = x0 - y * slant
            ctx.move_to(x, y)
            ctx.line_to(x - length * k * slant, y + length * k)
        ctx.stroke()
    ctx.restore()


def dust(ctx, t, n=40, color=(1, .9, .7), alpha=.5, area=(0, 0, W, H), seed=7):
    x0, y0, w, h = area
    for i in range(n):
        x = x0 + (rnd(i, seed) * w + t * 14 * (rnd(i, seed + 1) - .4) + 26 * wobble(t, i, .3)) % w
        y = y0 + (rnd(i, seed + 2) * h - t * 9 * rnd(i, seed + 3)) % h
        a = alpha * (.35 + .65 * abs(wobble(t, i + 50, .6)))
        ctx.set_source_rgba(*color, a)
        ctx.arc(x, y, 1.2 + 2.2 * rnd(i, seed + 4), 0, 7)
        ctx.fill()


def flicker(t, seed=2, calm=.9):
    """Failing bulb brightness: mostly steady with sudden short dips."""
    i = math.floor(t * 14)
    return (.25 + .4 * rnd(i, seed + 1)) if rnd(i, seed) > calm else .94 + .06 * wobble(t, seed, 5)


def contact_shadow(ctx, x, y, w, alpha=.45):
    """Soft shadow under a figure so it stands on the ground, not over it."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(1, .16)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, w)
    for k in (0, .4, .7, 1):
        g.add_color_stop_rgba(k, 0, 0, .02, alpha * (1 - k) ** 1.4)
    ctx.set_source(g)
    ctx.arc(0, 0, w, 0, 7)
    ctx.fill()
    ctx.restore()


def light_mask(lights, ambient=.28, tint=(.55, .65, 1.0)):
    """Multiply layer for a dark scene. lights: [(x, y, radius, (r,g,b), strength)].
    Compute it once per shot if the lights do not move."""
    h, w = H // 4, W // 4
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) * 4
    m = np.ones((h, w, 3), np.float32) * (np.array(tint[::-1], np.float32) * ambient)
    for x, y, r, col, s in lights:
        d = np.clip(1 - np.hypot(xx - x, yy - y) / r, 0, 1)
        m += (d * d * (3 - 2 * d))[..., None] * np.array(col[::-1], np.float32) * s
    return cv2.resize(np.clip(m, 0, 1.25), (W, H), interpolation=cv2.INTER_LINEAR)


def vignette(strength=.55):
    key = ("v", strength)
    if key not in _cache:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.hypot((xx - W / 2) / (W * .72), (yy - H * .47) / (H * .66))
        _cache[key] = (1 - strength * np.clip(d - .35, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return _cache[key]


def _grain(amount):
    key = ("g", amount)
    if key not in _cache:
        r = np.random.default_rng(5)
        out = []
        for _ in range(8):
            g = cv2.GaussianBlur(r.standard_normal((H // 2 + 32, W // 2 + 32)).astype(np.float32), (0, 0), .7)
            g = cv2.resize(g / g.std(), (W + 64, H + 64), interpolation=cv2.INTER_LINEAR)
            out.append(np.clip(128 + g * amount, 0, 255).astype(np.uint8))
        _cache[key] = out
    return _cache[key]


def finish(surf, t, light=None, vig=.55, grain=3.6, gain=1.0):
    """Last step for the picture, before captions. light: a light_mask, gain: flicker().
    Returns a BGR uint8 frame."""
    bgr = to_np(surf)[:, :, :3]
    key = ("m", id(light), vig, round(gain, 2))
    if key not in _cache:
        for k in [k for k in _cache if k[0] == "m"][:-6]:
            del _cache[k]
        m = vignette(vig) * gain
        m = m * light if light is not None else np.repeat(m, 3, 2)
        _cache[key] = (np.clip(m, 0, 1.99) * 128).astype(np.uint8), light
    out = cv2.multiply(bgr, _cache[key][0], scale=1 / 128)
    if grain:
        i = int(t * 24)
        g = _grain(grain)[i % 8]
        ox, oy = int(rnd(i, 1) * 63), int(rnd(i, 2) * 63)
        g3 = cv2.merge([g[oy:oy + H, ox:ox + W]] * 3)
        out = cv2.addWeighted(out, 1, g3, 1, -128)
    return out


class CastShadow:
    """Long shadows from a low light: each figure's silhouette is sheared onto the floor.
    Works at quarter size, so it is cheap enough for every frame.

        sh = CastShadow()
        sh.figure(fig, pose, (dx, dy))     # screen offset of the head's shadow from the feet
        sh.figure_quad(fig, pose, src, dst)  # or a perspective mapping, for shadows toward the camera
        sh.shapes(lambda c: ...)           # extra black shapes already on the floor (a dropped prop's shadow)
        sh.apply(ctx, strength=.85)        # darkens what is drawn so far; draw the figures after it
    Use it inside the same camera view() as the floor so the shadow moves with it."""
    def __init__(self):
        self.a = np.zeros((H // 4, W // 4), np.float32)

    def _alpha(self, draw):
        import cairocffi as cairo
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W // 4, H // 4)
        q = cairo.Context(s); q.scale(.25, .25)
        draw(q)
        return np.ndarray((H // 4, W // 4, 4), np.uint8, s.get_data())[:, :, 3].astype(np.float32) / 255

    def figure(self, fig, pose, offset):
        """offset: (dx, dy) px from the feet to where the head's shadow lands (dy > 0 is toward the viewer)."""
        al = self._alpha(lambda q: fig.draw(q, pose))
        gy, h = pose.ground, pose.height
        ax, ay = offset[0] / h, offset[1] / h
        M = np.float32([[1, -ax, gy * ax * .25], [0, -ay, (gy + gy * ay) * .25]])
        M[0, 2], M[1, 2] = gy * ax * .25, (gy + gy * ay) * .25
        self.a = np.maximum(self.a, cv2.warpAffine(al, M, (W // 4, H // 4), flags=cv2.INTER_LINEAR))

    def figure_quad(self, fig, pose, src, dst):
        """Perspective version of figure(): src is four screen points around the figure (feet left, feet right,
        head right, head left) and dst where they land on the floor. Use it when the shadow runs toward or away
        from the camera, so it widens with perspective instead of thinning into a line."""
        import cairocffi as cairo
        pad = H // 4                                   # the figure may be cut off by the frame: draw it whole
        w, h = W // 4 + 2 * pad, H // 4 + 2 * pad
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        q = cairo.Context(s); q.translate(pad, pad); q.scale(.25, .25)
        fig.draw(q, pose)
        al = np.ndarray((h, w, 4), np.uint8, s.get_data())[:, :, 3].astype(np.float32) / 255
        M = cv2.getPerspectiveTransform(np.float32(src) * .25 + pad, np.float32(dst) * .25)
        self.a = np.maximum(self.a, cv2.warpPerspective(al, M, (W // 4, H // 4), flags=cv2.INTER_LINEAR))

    def shapes(self, draw):
        self.a = np.maximum(self.a, self._alpha(draw))

    def apply(self, ctx, strength=.85, soft=1.0, color=(.01, 0, .01)):
        a = cv2.resize(cv2.GaussianBlur(self.a, (0, 0), soft) * strength, (W, H), interpolation=cv2.INTER_LINEAR)
        m = np.zeros((H, W, 4), np.uint8)
        m[:, :, 3] = (np.clip(a, 0, 1) * 255).astype(np.uint8)
        ctx.save(); ctx.identity_matrix()
        ctx.set_source_rgb(*color)
        ctx.mask_surface(from_np(m), 0, 0)
        ctx.restore()
