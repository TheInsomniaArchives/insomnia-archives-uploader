"""A small 3D set seen through pinhole cameras, for street- or room-scale stories.

Build the place once in metres (x right, y up, z away), then film every shot from it with a
`Pinhole`. Lamps, beams, pools of light, cast shadows and moving objects then agree across all
angles for free, and a figure's screen size comes from its distance.

    cam = Pinhole(eye=(0, 1.6, -6), target=(0, 1.2, 0), fov=50)
    poly(ctx, cam, [(-4, 0, 3), (4, 0, 3), (4, 6, 3), (-4, 6, 3)], (.2, .2, .25))  # a wall
    x, ground, height = cam.figure((1, 0, 1.5), 1.78)        # then Pose(x=x, ground=ground, height=height)
    beam(ctx, cam, (0, 4.2, 0), (0, 0, 1.5), .9, (1, .75, .4))  # a spotlight cone and its pool
    shade_poly(ctx, cam, cast((0, 4.2, 0), board_corners))   # a shadow on the ground from a point light
    with on_plane(ctx, cam, origin, u, v): draw_sign(ctx)    # 2D drawing (text) on a plane, 1 unit = 1 m

`Pinhole.keys` animates eye, target and fov: `Pinhole.move(t, [(0, eye, target, fov), (2, eye2, ...)])`.
"""
import math
from contextlib import contextmanager
import numpy as np
from .core import W, H, ease, clamp, lerp

NEAR = .12


def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def _unit(a):
    m = math.sqrt(_dot(a, a)) or 1e-9
    return (a[0] / m, a[1] / m, a[2] / m)


class Pinhole:
    """A look-at camera. fov is the vertical field of view in degrees; roll tilts the frame (deg)."""
    def __init__(self, eye, target, fov=50, roll=0.0, cx=W / 2, cy=H / 2):
        self.eye, self.target, self.fov, self.roll = tuple(eye), tuple(target), fov, roll
        self.cx, self.cy = cx, cy
        self.f = (H / 2) / math.tan(math.radians(fov) / 2)
        fwd = _unit(_sub(target, eye))
        right = _unit(_cross((0, 1, 0), fwd))
        up = _cross(fwd, right)
        r = math.radians(roll)
        self.fwd = fwd
        self.right = tuple(math.cos(r) * a + math.sin(r) * b for a, b in zip(right, up))
        self.up = tuple(-math.sin(r) * a + math.cos(r) * b for a, b in zip(right, up))

    @classmethod
    def move(cls, t, keys, handheld=0.0, seed=1):
        """keys: [(time, eye, target, fov)], eased between. handheld adds a slow drift in metres."""
        if t <= keys[0][0]:
            k0 = k1 = keys[0]; u = 0
        elif t >= keys[-1][0]:
            k0 = k1 = keys[-1]; u = 0
        else:
            i = max(j for j in range(len(keys)) if keys[j][0] <= t)
            k0, k1 = keys[i], keys[i + 1]
            u = ease((t - k0[0]) / (k1[0] - k0[0]))
        L = lambda a, b: tuple(lerp(p, q, u) for p, q in zip(a, b))
        eye, tgt = L(k0[1], k1[1]), L(k0[2], k1[2])
        if handheld:
            from .core import wobble
            d = (handheld * .02 * wobble(t, seed, .7), handheld * .015 * wobble(t, seed + 5, .9), 0)
            eye = tuple(a + b for a, b in zip(eye, d)); tgt = tuple(a + b * .6 for a, b in zip(tgt, d))
        return cls(eye, tgt, lerp(k0[3], k1[3], u))

    def cam(self, p):
        d = _sub(p, self.eye)
        return (_dot(d, self.right), _dot(d, self.up), _dot(d, self.fwd))

    def screen(self, c):
        z = max(c[2], 1e-6)
        return (self.cx + self.f * c[0] / z, self.cy - self.f * c[1] / z)

    def project(self, p):
        """(x, y, depth). depth <= 0 means behind the camera."""
        c = self.cam(p)
        x, y = self.screen(c)
        return x, y, c[2]

    def px(self, metres, depth):
        """Screen size of a length at a distance."""
        return metres * self.f / max(depth, NEAR)

    def figure(self, foot, height=1.75):
        """Pose(x, ground, height) for a person standing at foot (metres). Assumes the camera is near level."""
        x, y, d = self.project(foot)
        top = self.project((foot[0], foot[1] + height, foot[2]))
        return x, y, max(1.0, y - top[1])

    def clip(self, pts):
        """Polygon in camera space clipped to the near plane, projected."""
        cs = [self.cam(p) for p in pts]
        out = []
        for i, a in enumerate(cs):
            b = cs[(i + 1) % len(cs)]
            if a[2] >= NEAR:
                out.append(a)
            if (a[2] >= NEAR) != (b[2] >= NEAR):
                k = (NEAR - a[2]) / (b[2] - a[2])
                out.append(tuple(a[j] + (b[j] - a[j]) * k for j in range(3)))
        return [self.screen(c) for c in out]


def poly(ctx, cam, pts, fill, alpha=1.0, ink=None, width=3):
    """A flat polygon in the set (wall, floor, sign board). ink: outline colour."""
    q = cam.clip(pts)
    if len(q) < 3:
        return q
    ctx.new_path()
    ctx.move_to(*q[0])
    for p in q[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    if fill is not None:
        ctx.set_source_rgba(*fill, alpha)
        ctx.fill_preserve() if ink else ctx.fill()
    if ink:
        ctx.set_source_rgb(*ink); ctx.set_line_width(min(width, 120)); ctx.stroke()
    return q


def seg(ctx, cam, a, b, width_m, color, alpha=1.0, min_px=1.0):
    """A line in the set whose width shrinks with distance (poles, rails, wires, brick courses)."""
    ca, cb = cam.cam(a), cam.cam(b)
    if ca[2] < NEAR and cb[2] < NEAR:
        return
    if ca[2] < NEAR or cb[2] < NEAR:
        k = (NEAR - ca[2]) / (cb[2] - ca[2])
        m = tuple(ca[j] + (cb[j] - ca[j]) * k for j in range(3))
        ca, cb = (m, cb) if ca[2] < NEAR else (ca, m)
    pa, pb = cam.screen(ca), cam.screen(cb)
    w = min(400, max(min_px, cam.px(width_m, (ca[2] + cb[2]) / 2)))
    ctx.set_source_rgba(*color, alpha); ctx.set_line_width(w)
    ctx.move_to(*pa); ctx.line_to(*pb); ctx.stroke()


def box(ctx, cam, lo, hi, faces, light_dir=(-.5, .8, -.4)):
    """An axis-aligned box. faces: base colour; sides are shaded by light_dir. Back faces are skipped."""
    x0, y0, z0 = lo; x1, y1, z1 = hi
    F = [((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (0, 0, -1)),
         ((x1, y0, z1), (x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (0, 0, 1)),
         ((x0, y0, z1), (x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (-1, 0, 0)),
         ((x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0), (1, 0, 0)),
         ((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1), (0, 1, 0))]
    L = _unit(light_dir)
    for *pts, n in F:
        c = (sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4, sum(p[2] for p in pts) / 4)
        if _dot(n, _sub(cam.eye, c)) <= 0:
            continue
        k = .55 + .45 * max(0, _dot(n, L))
        poly(ctx, cam, pts, tuple(v * k for v in faces))


def cast(light, pts, ground=0.0):
    """Where points land on the ground plane (y=ground) seen from a point light: a shadow polygon."""
    out = []
    for p in pts:
        dy = light[1] - p[1]
        k = (light[1] - ground) / dy if dy > 1e-6 else 60
        k = min(k, 60)
        out.append((light[0] + (p[0] - light[0]) * k, ground, light[2] + (p[2] - light[2]) * k))
    return out


def hull(pts):
    """Convex hull of 3D ground points (by x, z), so a cast shadow of several points stays one shape."""
    P = sorted(set((round(p[0], 4), round(p[2], 4)) for p in pts))
    if len(P) < 3:
        return [(x, 0.0, z) for x, z in P]
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    y = pts[0][1]
    return [(x, y, z) for x, z in lo[:-1] + up[:-1]]


def shade_poly(ctx, cam, pts, alpha=.6, color=(0, 0, .02)):
    poly(ctx, cam, pts, color, alpha)


def disc(center, r, normal=(0, 1, 0), n=28):
    """Circle of radius r around center on the plane with this normal (3D points)."""
    nn = _unit(normal)
    a = _unit(_cross(nn, (0, 0, 1) if abs(nn[2]) < .9 else (1, 0, 0)))
    b = _cross(nn, a)
    return [tuple(center[j] + r * (math.cos(2 * math.pi * i / n) * a[j] + math.sin(2 * math.pi * i / n) * b[j]) for j in range(3)) for i in range(n)]


def beam(ctx, cam, apex, end, radius, color, alpha=.32, end_normal=(0, 1, 0), pool=True, steps=7):
    """A lamp's cone of light from apex to a circle at end, added onto what is drawn (rain shows in it if drawn after).
    end_normal: the surface the cone ends on (the ground, or a board that blocks it); pool draws the lit spot."""
    import cairocffi as cairo
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ring = disc(end, radius, end_normal)
    for s in range(steps):                                 # nested cones: bright core, soft edge
        k = 1 - s / steps
        pts = [tuple(apex[j] + (p[j] - apex[j]) for j in range(3)) for p in disc(end, radius * (.35 + .65 * k), end_normal)]
        a = cam.project(apex)
        q = [cam.project(p) for p in pts]
        if a[2] < NEAR or min(p[2] for p in q) < NEAR:
            continue
        hpts = _hull2([(a[0], a[1])] + [(p[0], p[1]) for p in q])
        ctx.new_path(); ctx.move_to(*hpts[0])
        for p in hpts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ex, ey = sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)
        g = cairo.LinearGradient(a[0], a[1], ex, ey)
        g.add_color_stop_rgba(0, *color, alpha / steps * 2.2)
        g.add_color_stop_rgba(1, *color, alpha / steps * .9)
        ctx.set_source(g); ctx.fill()
    if pool:
        for s in range(6):
            k = 1 - s / 6
            poly(ctx, cam, disc(end, radius * (.3 + .75 * k), end_normal), color, alpha * .22)
    ctx.restore()
    return ring


def _hull2(P):
    P = sorted(set((round(x, 2), round(y, 2)) for x, y in P))
    if len(P) < 3:
        return P
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def ray_plane(o, d, p0, n):
    """Where the ray o + s*d meets the plane through p0 with normal n (None if parallel or behind)."""
    den = _dot(d, n)
    if abs(den) < 1e-9:
        return None
    s = _dot(_sub(p0, o), n) / den
    return None if s < 0 else (tuple(o[j] + d[j] * s for j in range(3)), s)


@contextmanager
def on_plane(ctx, cam, origin, u, v, extent=1.0):
    """Draw in 2D on a small plane: 1 unit = 1 metre along u (right) and v (down the plane).
    Uses the best affine fit at the plane's origin, which is exact enough for signs and posters.
    extent (m along u): yields False instead when the plane is seen too obliquely for the fit."""
    o = cam.project(origin)
    pu = cam.project(tuple(origin[j] + u[j] * .5 for j in range(3)))
    pv = cam.project(tuple(origin[j] + v[j] * .5 for j in range(3)))
    import cairocffi as cairo
    ctx.save()
    ok = o[2] > NEAR and pu[2] > NEAR and pv[2] > NEAR
    if ok:                                     # skip planes seen so obliquely that the affine fit breaks down
        far = cam.project(tuple(origin[j] + u[j] * extent for j in range(3)))
        guess = (o[0] + (pu[0] - o[0]) * 2 * extent, o[1] + (pu[1] - o[1]) * 2 * extent)
        size = math.hypot(guess[0] - o[0], guess[1] - o[1]) + 1
        ok = far[2] > NEAR and math.hypot(far[0] - guess[0], far[1] - guess[1]) < .2 * size
    if ok:
        m = cairo.Matrix((pu[0] - o[0]) * 2, (pu[1] - o[1]) * 2, (pv[0] - o[0]) * 2, (pv[1] - o[1]) * 2, o[0], o[1])
        ctx.transform(m)
    try:
        yield ok
    finally:
        ctx.restore()
