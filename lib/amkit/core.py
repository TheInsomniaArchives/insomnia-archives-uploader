"""Drawing basics in the house style: ink outline, cel shading, slight line boil.

Everything takes a cairocffi Context and works in pixels, y pointing down.
Colours are (r, g, b) tuples from 0 to 1; hexc("#aabbcc") makes one.
"""
import math
import cairocffi as cairo
import cv2
import numpy as np

cv2.setNumThreads(1)     # OpenCV threads hang after a fork; shots run in parallel processes instead
W, H, FPS = 1080, 1920, 30
INK = (0.055, 0.05, 0.07)


# ---------- maths ----------
def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, k):
    return a + (b - a) * k


def ease(k):
    """Smooth start and stop, clamped to 0..1."""
    k = clamp(k)
    return k * k * (3 - 2 * k)


def ramp(t, t0, t1):
    """0 before t0, 1 after t1, eased between."""
    return ease((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t0)


def overshoot(k, s=1.6):
    """Ease-out that goes slightly past 1 and settles. Good for reactions."""
    k = clamp(k) - 1
    return 1 + (s + 1) * k ** 3 + s * k ** 2


def rnd(i, seed=0):
    """Repeatable 0..1 random number for item i."""
    v = math.sin(i * 127.1 + seed * 311.7) * 43758.5453
    return v - math.floor(v)


def wobble(t, seed=0, freq=1.0):
    """Smooth repeatable noise in -1..1 (handheld drift, sway, tremble)."""
    x = t * freq
    i = math.floor(x)
    return lerp(rnd(i, seed), rnd(i + 1, seed), ease(x - i)) * 2 - 1


def rot(p, a):
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


# ---------- colour ----------
def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def mix(a, b, k):
    return tuple(lerp(x, y, k) for x, y in zip(a, b))


def shade(c, k):
    """k < 1 darkens towards cold blue, k > 1 lightens towards warm."""
    return mix((0.03, 0.035, 0.08), c, k) if k <= 1 else mix(c, (1, 0.93, 0.8), min(1, k - 1))


# ---------- line boil ----------
class Boil:
    """Redraws outlines with a tiny offset 8 times a second. Call at(t) each frame."""
    amount = 1.0
    step = 0
    n = 0

    @classmethod
    def at(cls, t, amount=1.0):
        cls.step, cls.n, cls.amount = int(t * 8), 0, amount


def _boiled(pts, amp):
    Boil.n += 1
    amp *= Boil.amount
    if amp <= 0:
        return pts
    s = Boil.n * 1.37 + Boil.step * 7.77
    return [(x + amp * (rnd(i, s) - .5), y + amp * (rnd(i + 99, s) - .5))
            for i, (x, y) in enumerate(pts)]


# ---------- paths ----------
def path(ctx, pts, closed=True, tension=1.0):
    """Smooth curve through the points."""
    n = len(pts)
    ctx.move_to(*pts[0])
    for i in range(n if closed else n - 1):
        if closed:
            p0, p1, p2, p3 = (pts[(i + k - 1) % n] for k in range(4))
        else:
            p0, p1, p2, p3 = (pts[min(max(i + k - 1, 0), n - 1)] for k in range(4))
        k = tension / 6
        ctx.curve_to(p1[0] + (p2[0] - p0[0]) * k, p1[1] + (p2[1] - p0[1]) * k,
                     p2[0] - (p3[0] - p1[0]) * k, p2[1] - (p3[1] - p1[1]) * k, *p2)
    if closed:
        ctx.close_path()


def poly(ctx, pts, closed=True):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    if closed:
        ctx.close_path()


class Light:
    """Where the key light comes from: a unit vector pointing AT the light."""
    def __init__(self, x=-0.6, y=-0.8, shadow=0.62, rim=None):
        m = math.hypot(x, y) or 1
        self.x, self.y, self.shadow, self.rim = x / m, y / m, shadow, rim


def shape(ctx, pts, fill, ink=4, light=None, depth=0, closed=True, smooth=True, boil=1.2,
          ink_color=INK):
    """Filled, cel-shaded, inked shape. depth = shadow band width in px.
    ink=0 leaves out the outline."""
    pts = _boiled(pts, boil if ink else 0)
    draw = path if smooth else poly
    ctx.save()
    ctx.new_path()
    draw(ctx, pts, closed)
    outline = ctx.copy_path()
    if light and depth:
        ctx.set_source_rgb(*shade(fill, light.shadow))
        ctx.fill_preserve()
        ctx.clip()
        for k, a in ((1.0, .55), (.55, .45), (.2, .35)):       # soft-edged band
            ctx.new_path()
            draw(ctx, [(x + light.x * depth * k, y + light.y * depth * k) for x, y in pts], closed)
            ctx.set_source_rgba(*fill, a if k < 1 else .8)
            ctx.fill()
        if light.rim:
            ctx.new_path()
            ctx.append_path(outline)
            ctx.set_source_rgba(*light.rim, .55)
            ctx.set_line_width(depth * .42)
            # shifted off the outline, so it only shows on the lit side
            ctx.translate(-light.x * depth * .28, -light.y * depth * .28)
            ctx.stroke()
        ctx.restore()
        ctx.save()
    else:
        ctx.set_source_rgb(*fill)
        ctx.fill()
    if ink:
        ctx.new_path()
        ctx.append_path(outline)
        ctx.set_source_rgb(*ink_color)
        ctx.set_line_width(ink)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()
    ctx.restore()


def line(ctx, pts, width, color=INK, alpha=1, smooth=True):
    ctx.save()
    ctx.new_path()
    (path if smooth else poly)(ctx, pts, False)
    ctx.set_source_rgba(*color, alpha)
    ctx.set_line_width(width)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()
    ctx.restore()


def ellipse_pts(cx, cy, rx, ry, a=0, n=14):
    out = []
    for i in range(n):
        th = 2 * math.pi * i / n
        x, y = rot((rx * math.cos(th), ry * math.sin(th)), a)
        out.append((cx + x, cy + y))
    return out


def tube_sides(joints, widths, bend=.42, steps=7):
    """Left and right edges of a limb that runs through the joints, with each
    joint rounded so an elbow or knee is a bend, never a hinge line."""
    J = [np.array(j, float) for j in joints]
    if len(J) == 2:                             # straight piece: sample along it
        J = [J[0] + (J[1] - J[0]) * k for k in (0, .25, .5, .75, 1)]
        widths = [lerp(widths[0], widths[1], k) for k in (0, .25, .5, .75, 1)]
    cl, ws = [J[0]], [widths[0]]
    for i in range(1, len(J) - 1):
        a, b, c = J[i - 1], J[i], J[i + 1]
        p, q = b + (a - b) * bend, b + (c - b) * bend
        wp, wq = lerp(widths[i], widths[i - 1], bend), lerp(widths[i], widths[i + 1], bend)
        for s in range(steps + 1):
            k = s / steps
            cl.append((1 - k) ** 2 * p + 2 * k * (1 - k) * (b * .8 + (p + q) * .1) + k * k * q)
            ws.append((1 - k) ** 2 * wp + 2 * k * (1 - k) * widths[i] + k * k * wq)
    cl.append(J[-1])
    ws.append(widths[-1])
    cl = np.array(cl)
    tan = np.gradient(cl, axis=0)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-6)
    nrm = np.stack([-tan[:, 1], tan[:, 0]], 1) * (np.array(ws)[:, None] / 2)
    half = np.array(ws) / 2

    def side(q):                                # drop points a sharp bend folds back over itself
        d = np.linalg.norm(q[:, None] - cl[None], axis=2).min(1)
        keep = d > half * .90
        keep[[0, -1]] = True
        if keep.sum() < 3:                      # a very tight fold: keep every point rather than break the outline
            keep[:] = True
        return [tuple(p) for p, k in zip(q, keep) if k]
    return side(cl + nrm), side(cl - nrm)


# ---------- surfaces ----------
def surface(w=W, h=H):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    return s, cairo.Context(s)


def to_np(surf):
    """BGRA premultiplied uint8 view of a surface (shares its memory)."""
    surf.flush()
    return np.frombuffer(surf.get_data(), np.uint8).reshape(
        surf.get_height(), surf.get_stride() // 4, 4)[:, :surf.get_width()]


def from_np(bgra):
    h, w = bgra.shape[:2]
    buf = bytearray(np.ascontiguousarray(bgra).tobytes())
    return cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h, buf, w * 4)


def glow(ctx, x, y, r, color, alpha=.6):
    """Additive soft light, for lamps, eyes and screens."""
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    for k in (0, .25, .5, .75, 1):
        g.add_color_stop_rgba(k, *color, alpha * (1 - k) ** 2)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
