"""The turning head: one drawing that runs from three-quarter view through profile to the back.

face.draw_head uses it past START degrees of yaw. Every outline has a front, a side and a back
version with matching points, and the picture is a blend of the two nearest, so a turn has no
jump at any speed. To add a hair style, add its outlines to FRONT, SIDE and BACK_LEN.
"""
import math
from .core import shape, line, lerp, clamp, shade, mix, ease, ellipse_pts, path, rnd, Boil, INK

START, SIDE_AT, BACK_AT = 22, 88, 168       # yaw where the blend leaves the front view, is a profile, is a back view
FALLS = ("bob", "long", "hood")             # styles with a strand on each side of the face


# ---------------------------------------------------------------- outlines
def front_hair(st):
    """(outer, inner) of the hair, hood or cap seen from the front."""
    st = "bun" if st == "ponytail" else st                  # pulled back the same way; the tail is drawn in _back_mass
    if st == "hood":
        return ([(-.38, .66), (-.50, .10), (-.47, -.30), (-.25, -.56), (0, -.63), (.25, -.56), (.47, -.30), (.50, .10), (.38, .66)],
                [(.10, .66), (.33, .30), (.37, -.10), (.28, -.34), (0, -.42), (-.28, -.34), (-.37, -.10), (-.33, .30), (-.10, .66)])
    if st == "cap":
        return [(-.385, -.16), (-.37, -.38), (-.20, -.54), (0, -.57), (.20, -.54), (.37, -.38), (.385, -.16)], [(0, -.25)]
    fr = {"buzz": [(.37, -.07), (.33, -.22), (.22, -.325), (0, -.35), (-.22, -.325), (-.33, -.22), (-.37, -.07)],
          "short": [(.375, .0), (.33, -.20), (.24, -.31), (.10, -.27), (-.05, -.33), (-.22, -.27), (-.33, -.20), (-.375, .0)],
          "bob": [(.40, .36), (.36, .05), (.30, -.18), (.10, -.33), (-.06, -.35), (-.24, -.22), (-.35, .05), (-.40, .36)],
          "long": [(.42, .60), (.36, .10), (.29, -.18), (.08, -.36), (-.02, -.37), (-.24, -.22), (-.35, .10), (-.42, .60)],
          "bun": [(.375, -.02), (.33, -.20), (.18, -.34), (0, -.37), (-.18, -.34), (-.33, -.20), (-.375, -.02)]}[st]
    g = {"buzz": .0, "short": .045, "bun": .02}.get(st, .05)
    outer = [(-.385 - g, -.10), (-.36 - g, -.34), (-.20, -.51 - g), (0, -.535 - g), (.20, -.51 - g), (.36 + g, -.34), (.385 + g, -.10)]
    if st in ("bob", "long"):
        n = .36 if st == "bob" else .60
        outer = [(-.46, n)] + outer + [(.46, n)]
    return outer, fr


def side_hair(st):
    """The same in profile, facing right. outer runs from the nape over the crown to the forehead."""
    st = "bun" if st == "ponytail" else st
    if st == "hood":
        return ([(-.20, .72), (-.46, .50), (-.52, .10), (-.50, -.28), (-.30, -.55), (.02, -.60), (.24, -.46)],
                [(.16, -.33), (.0, -.18), (-.08, .10), (.02, .42), (.14, .68)])
    if st in ("bob", "long"):
        n = .95 if st == "long" else .40
        return ([(-.47, n * .8), (-.48, n * .3), (-.45, -.10), (-.42, -.36), (-.19, -.55), (.12, -.55), (.31, -.38)],
                [(.22, -.29), (.115, -.12), (.085, .12), (.06, n * .7), (-.05, n), (-.32, n + .03)])
    return {"cap": ([(-.41, -.12), (-.40, -.34), (-.18, -.54), (.12, -.53), (.30, -.36), (.33, -.22)], [(-.05, -.19)]),
            "buzz": ([(-.40, .06), (-.42, -.16), (-.37, -.36), (-.14, -.505), (.13, -.485), (.27, -.35)],
                     [(.18, -.30), (.05, -.20), (.02, -.08), (-.07, -.10), (-.12, .06), (-.24, .20)]),
            "short": ([(-.38, .16), (-.45, -.10), (-.42, -.36), (-.20, -.56), (.10, -.58), (.33, -.45)],
                      [(.30, -.32), (.17, -.33), (.06, -.22), (.03, -.05), (-.05, -.10), (-.11, .03), (-.22, .20)]),
            "bun": ([(-.30, .10), (-.44, -.10), (-.41, -.36), (-.18, -.54), (.12, -.54), (.31, -.36)],
                    [(.20, -.33), (.10, -.18), (.03, .02), (-.10, .06), (-.22, .12)])}[st]


BACK_LEN = {"long": 1.0, "bob": .42, "hood": .5, "cap": -.05}       # how far down the back it falls; others .24


def back_hair(st):
    n = BACK_LEN.get(st, .24)
    g = .05 if st in FALLS else .015
    lo = n * .6 if n > 0 else n
    return ([(-.37 - g, lo), (-.38 - g, -.14), (-.31 - g, -.44), (0, -.54 - g), (.31 + g, -.44), (.38 + g, -.14)],
            [(.37 + g, lo), (.26, n), (0, n + .03), (-.26, n)])


# skull outlines with matching points: back of head, crown, brow, nose, lips, chin, jaw
SKULL_F = [(-.376, -.12), (-.325, -.385), (-.12, -.49), (.12, -.49), (.31, -.405), (.365, -.23), (.376, -.12), (.374, -.03), (.367, .05),
           (.358, .10), (.352, .135), (.34, .185), (.334, .21), (.325, .24), (.312, .275), (.285, .32), (.265, .345), (.225, .40),
           (.165, .455), (0, .495), (-.165, .455), (-.25, .365), (-.315, .27), (-.352, .16), (-.367, .04)]
SKULL_S = [(-.40, -.10), (-.36, -.34), (-.14, -.49), (.13, -.47), (.29, -.33), (.325, -.17), (.31, -.075), (.345, .02), (.425, .115),
           (.40, .155), (.325, .165), (.345, .215), (.355, .235), (.325, .262), (.345, .29), (.325, .325), (.31, .345), (.335, .40),
           (.30, .465), (.20, .485), (.05, .42), (-.08, .335), (-.19, .255), (-.31, .17), (-.385, .05)]
SKULL_B = [(-.375, -.12), (-.33, -.36), (-.13, -.495), (.13, -.495), (.30, -.42), (.36, -.25), (.372, -.13), (.368, -.05), (.357, .03),
           (.345, .08), (.335, .115), (.32, .16), (.31, .19), (.29, .235), (.27, .27), (.25, .305), (.235, .33), (.20, .37),
           (.13, .40), (0, .42), (-.13, .40), (-.20, .37), (-.27, .27), (-.32, .16), (-.355, .04)]
JAW = [0] * 14 + [.5, .6, .7, 1, 1, 1, .8, .4, .2, 0, 0]                # how much of the jaw drop each point takes


# ---------------------------------------------------------------- blending
def _dense(pts, per=6):
    """Points along the same smooth curve that core.path draws."""
    n, out = len(pts), []
    for i in range(n):
        p0, p1, p2, p3 = (pts[(i + k - 1) % n] for k in range(4))
        c1 = tuple(b + (c - a) / 6 for a, b, c in zip(p0, p1, p2))
        c2 = tuple(b - (c - a) / 6 for a, b, c in zip(p1, p2, p3))
        for s in range(per):
            t = s / per
            u = 1 - t
            out.append(tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d for a, b, c, d in zip(p1, c1, c2, p2)))
    return out


def _resample(pts, n):
    """n points evenly spaced along an open run, without its last point."""
    L = [0]
    for a, b in zip(pts, pts[1:]):
        L.append(L[-1] + math.dist(a, b))
    out, j = [], 0
    for i in range(n):
        d = L[-1] * i / n
        while j < len(L) - 2 and L[j + 1] < d:
            j += 1
        k = (d - L[j]) / max(L[j + 1] - L[j], 1e-9)
        out.append((lerp(pts[j][0], pts[j + 1][0], k), lerp(pts[j][1], pts[j + 1][1], k)))
    return out


_cache = {}


def _loop(key, pts, anchors, counts, per=6):
    """Closed outline as sum(counts) points; anchors[i] always lands on the same point number."""
    if key not in _cache:
        D = _dense(pts, per)
        out = []
        for i, n in enumerate(counts):
            a, b = anchors[i] * per, anchors[(i + 1) % len(anchors)] * per
            run = D[a:b + 1] if b > a else D[a:] + D[:b + 1]
            out += _resample(run, n)
        _cache[key] = out
    return _cache[key]


def _hair_loop(st, view):
    outer, inner = {"F": front_hair, "S": side_hair, "B": back_hair}[view](st)
    if view == "F" and st in FALLS:                         # the far strand is drawn apart, behind the face
        outer, inner = (outer[:7], inner[2:]) if st == "hood" else (outer[:-1], inner[2:])
    crown = min(range(len(outer)), key=lambda i: outer[i][1])
    return _loop(("hair", st, view), outer + inner, [0, crown, len(outer) - 1], [22, 18, 40])


def _mixed(A, B, k):
    return [(lerp(a[0], b[0], k), lerp(a[1], b[1], k)) for a, b in zip(A, B)]


def _blob(ctx, pts, fill, ink, lt, depth, boil=1.2):
    """shape() for closely spaced points: the line boil moves them in smooth waves."""
    Boil.n += 1
    s, amp = Boil.n * 1.37 + Boil.step * 7.77, boil * Boil.amount if ink else 0
    m, out = max(4, len(pts) // 7), []
    for i, (x, y) in enumerate(pts):
        u = i / len(pts) * m
        j, k = int(u), ease(u - int(u))
        out.append((x + amp * (lerp(rnd(j % m, s), rnd((j + 1) % m, s), k) - .5), y + amp * (lerp(rnd(j % m + 99, s), rnd((j + 1) % m + 99, s), k) - .5)))
    shape(ctx, out, fill, ink, lt, depth, boil=0)


def _fade(ctx, a, fn):
    """Run fn's drawing at opacity a. Skips it at 0."""
    if a <= .01:
        return
    if a >= .99:
        return fn()
    ctx.push_group()
    fn()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(a)


# ---------------------------------------------------------------- drawing
def hang(pts, sway):
    """Swing hair outlines (head units): still at the scalp, most at the tips."""
    a, b = sway[0], sway[1]
    g = sway[2] if len(sway) > 2 else 0                    # gravity: radians that turn the lengths to hang straight down
    if not a and not b and not g:
        return pts
    out = []
    cg, sg_ = math.cos(g), math.sin(g)
    for x, y in pts:
        w = max(0, y + .05)
        d = a * w + b * w * w
        x, y = x + d, y - .30 * abs(d) * w
        if g and y > -.30:                                  # swing about the crown's pivot, more towards the tips
            k = ease(clamp((y + .30) / .55))
            px, py = 0, -.30
            rx, ry = x - px, y - py
            x2, y2 = px + rx * cg - ry * sg_, py + rx * sg_ + ry * cg
            x, y = lerp(x, x2, k), lerp(y, y2, k)
        out.append((x, y))
    return out


def draw_turned(ctx, hd, yaw, lk, e, lt, ink, tl, sway=(0, 0)):
    """Head turned to the right by yaw degrees, START to 180. tl is the front view's nod, in head units."""
    k = clamp((yaw - START) / (SIDE_AT - START))            # front to side
    m = ease((yaw - SIDE_AT) / (BACK_AT - SIDE_AT))          # side to back
    q = START / 58 + .12 * k
    sk, st = lk.skin, lk.hair_style
    P = lambda x, y: (x * hd, y * hd)
    S = lambda pts: [P(*p) for p in pts]
    dy = tl * .10 * (1 - k)
    col = lk.top if st == "hood" else lk.hair
    fx = lambda x: q * .155 + x * (1 - .22 * q * (1 if x > 0 else -.35))
    off = .34 * clamp(m * 2.1)                              # the face slides round the far edge
    j = e.open * lerp(.055, .05, k)

    # ----- behind the head -----
    _back_mass(ctx, S, hd, k, m, q, lk, lt, ink, sway)
    if st == "hood":
        sway = (0, 0)
    if st in FALLS and k < .8:
        far = _far_strand(st)
        sq = lerp(1, .35, k)
        up = lerp(1, .6, clamp(k * 2.4))                    # and is gone behind the jaw before it could show under the chin
        _blob(ctx, S(hang([(x * sq + q * .05 - .55 * k * k, y * up if y > 0 else y) for x, y in far], sway)), shade(col, .88), ink, lt, hd * .05)
    ears = st not in FALLS
    if ears and m > .3:                                     # the other ear comes into view
        x = -lerp(.24, .37, ease((m - .3) / .6))
        shape(ctx, S([(x, -.08), (x - .06, -.10), (x - .07, .0), (x - .02, .11), (x, .08)]), shade(sk, .9), ink, lt, hd * .02)
    ear = lambda: _ear(ctx, S, hd, k, m, q, dy, sk, ink, lt)
    if ears and k < .04 or ears and m > .75:
        ear()

    # ----- skull -----
    late = lerp(k, k ** 5, .85)                             # the outline grows its nose last; until then the nose is its own shape
    lips = lerp(k, k ** 5, .95)
    out = []
    for i, (a, b, w) in enumerate(zip(SKULL_F, SKULL_S, JAW)):
        kx = late if 7 <= i <= 10 else lips if 11 <= i <= 17 else k
        out.append((lerp(a[0] + q * .05 * clamp((a[1] + .05) / .35), b[0], kx), lerp(a[1], b[1], kx) + j * w))
    if m:
        out = _mixed(out, SKULL_B, m)
    hairy = st not in ("bald", "buzz")
    _blob(ctx, S(_dense(out, 3)), mix(sk, shade(sk, .85), m) if hairy else sk, ink, lt, hd * lerp(.10, .09, k))

    if off < .33:
        ctx.save()
        path(ctx, S(out))
        ctx.clip()
        ctx.translate(off * hd, 0)
        _face(ctx, P, S, hd, k, q, dy, j, fx, lk, e, lt, ink)
        ctx.restore()
        if m < .05:
            _nose(ctx, P, S, hd, k, q, dy, sk, ink)
        if lk.beard:
            _fade(ctx, (.42 - m) * 10, lambda: _beard(ctx, S, hd, k, q, j, m, lk, lt, ink))
        ctx.save()
        path(ctx, S(out))                                  # the mouth stays inside the face
        ctx.clip()
        ctx.translate(off * hd, 0)
        _mouth_turned(ctx, S, k, q, dy, j, e, ink, sk, lk.lips)
        ctx.restore()

    # ----- hair and what sits on top -----
    if st != "bald":
        A, B = _hair_loop(st, "F"), _hair_loop(st, "S")
        A = [(x + q * (.05 if y > -.38 else 0), y) for x, y in A]
        h = _mixed(A, B, k)
        if m:
            sweep = ease(m * 1.6)                           # the front edge of the hair runs ahead to cover the face
            h = [(lerp(a[0], b[0], sweep if i >= 40 else m), lerp(a[1], b[1], sweep if i >= 40 else m))
                 for i, (a, b) in enumerate(zip(h, _hair_loop(st, "B")))]
        _blob(ctx, S(hang(h, sway)), col, ink, lt, hd * lerp(.07, .10, m))
        if st in FALLS and k < .04:                         # hand over from the front view, whose strand lies over the cheek
            o, i = front_hair(st)
            _fade(ctx, 1 - k / .04, lambda: shape(ctx, S(hang([(x + q * (.05 if y > -.38 else 0), y) for x, y in o + i], sway)), col, ink, lt, hd * .07))
        if st not in ("buzz", "hood", "cap"):
            _strands(ctx, P, k, m, q, ink, lk, BACK_LEN.get(st, .24), sway)
        if st == "cap":
            _brim(ctx, S, hd, k, m, q, lk, ink, lt)
        if st == "bun" and m > 0:
            _fade(ctx, m / .35, lambda: shape(ctx, ellipse_pts(lerp(-.45, 0, m) * hd, lerp(-.20, -.36, m) * hd, .17 * hd, .15 * hd), lk.hair, ink, lt, hd * .05))
    if ears:
        _fade(ctx, min(k / .04, (1 - m) / .25), ear)
    if lk.glasses and off < .33:
        _fade(ctx, (.2 - m) * 9, lambda: _glasses(ctx, P, hd, k, q, dy, fx, off * .35, lk, ink))


def _far_strand(st):
    o, i = front_hair(st)
    pts = o[5:] + i[:4] if st == "hood" else o[6:] + i[:3]
    return _loop(("far", st), pts, [0], [40])


def _back_mass(ctx, S, hd, k, m, q, lk, lt, ink, sway):
    st = lk.hair_style
    if st in ("long", "bob"):
        n = 1.0 if st == "long" else .40
        A = _loop(("massF", st), [(-.42, -.20), (-.32, -.50), (0, -.57), (.32, -.50), (.42, -.20), (.45, .15), (.42, n), (.20, n + .02), (0, .2),
                                  (-.20, n + .02), (-.42, n), (-.45, .15)], [2, 6, 8, 10], [30, 24, 24, 30])
        ns = 1.0 if st == "long" else .36
        B = _loop(("massS", st), [(.04, 0), (-.02, ns * .6), (-.14, ns + .02), (-.36, ns), (-.46, ns * .7), (-.47, .0), (-.44, -.34), (-.20, -.55), (.10, -.50)],
                  [7, 0, 1, 3], [30, 24, 24, 30])
        pts = [(lerp(x - .05 * q * (1 - k), (x + .21) * .85, m), y * (1 - .06 * m)) for x, y in _mixed(A, B, k)]
        _blob(ctx, S(hang(pts, sway)), shade(lk.hair, lerp(.75, .8, k)), ink, lt, hd * .06)
    elif st == "ponytail" and k > .4:                         # a low tail from the nape: behind the neck in front view
        def tail():
            x0 = lerp(lerp(-.30, -.40, k), 0, m)
            dx = lerp(-.06, 0, m)
            pts = [(x0 - .07, -.02), (x0 + .07, -.02), (x0 + .08 + dx * .5, .30), (x0 + .05 + dx, .62), (x0 + dx, .80), (x0 - .06 + dx, .60), (x0 - .09 + dx * .5, .28)]
            _blob(ctx, S(hang(pts, sway)), shade(lk.hair, .85), ink, lt, hd * .04)
            shape(ctx, S(hang([(x0 - .075, .0), (x0 + .075, .0), (x0 + .07, .06), (x0 - .07, .06)], sway)), (.12, .10, .12), ink * .6)
        _fade(ctx, (k - .4) / .15, tail)
    elif st == "bun" and m < .4:
        a0, a1 = math.atan2(-.58, -q * .12), math.atan2(-.20, -.45)     # round the skull, not through it
        a, r = lerp(a0, a1, k), lerp(.58, .49, k)
        shape(ctx, ellipse_pts(math.cos(a) * r * hd + .3 * m * hd, math.sin(a) * r * hd, lerp(.17, .15, k) * hd, lerp(.14, .16, k) * hd), lk.hair, ink, lt, hd * .05)


def _ear(ctx, S, hd, k, m, q, dy, sk, ink, lt):
    ex, ey = -.375 - q * .10 + .03 * k, -dy * .5
    A = [(ex + .02, -.06 + ey), (ex - .02, -.095 + ey), (ex - .055, -.10 + ey), (ex - .075, ey), (ex - .03, .12 + ey), (ex + .02, .11 + ey)]
    B = [(.02, -.04), (-.02, -.10), (-.085, -.08), (-.09, .05), (-.05, .11), (-.01, .06)]
    C = [(.44, -.04), (.41, -.10), (.35, -.10), (.34, .0), (.36, .10), (.42, .07)]
    shape(ctx, S(_mixed(_mixed(A, B, k), C, m)), shade(sk, lerp(.92, .94, k)), ink * .95, lt, hd * .02)
    if m < .4:
        a = [(ex - .015, -.05 + ey), (ex - .045, ey), (ex - .03, .03 + ey), (ex - .015, .06 + ey)]
        line(ctx, S(_mixed(_mixed(a, [(-.02, -.05), (-.06, -.045), (-.06, .02), (-.04, .05)], k), [(.42, -.05), (.39, -.04), (.39, .02), (.40, .05)], m)), ink * .5, shade(sk, .5), 1 - m * 2)


def _face(ctx, P, S, hd, k, q, dy, j, fx, lk, e, lt, ink):
    """Eyes, brows and lines. The far side narrows and runs off the edge, which clips it."""
    sk = lk.skin
    eye_y = lerp(-.02 + dy, -.035, k)
    nx, fxx = lerp(fx(-.165), .225, k), lerp(fx(.165), .47, clamp(k * 1.2))
    fw = lerp(1 - .22 * q, .45, k)                          # width of the far eye
    ds = max(e.shadow, lk.age * .5 if lk.age > .4 else 0)
    if ds:
        for x, w in ((fxx, fw), (nx, 1)):
            ctx.save()
            ctx.set_source_rgba(*shade(sk, .35), .35 * ds)
            path(ctx, ellipse_pts(*P(x, eye_y + .032), hd * lerp(.115, .085, k) * w, hd * .09))
            ctx.fill()
            ctx.restore()
    if k < .97:
        _eye_turned(ctx, P, S, hd, fxx, eye_y, fw, k * .5, lk, e, ink, sk, 1)
    _eye_turned(ctx, P, S, hd, nx, eye_y, 1, k, lk, e, ink, sk, -1)
    bi, bo, th = e.brow_in * .066, e.brow_out * .052, .021 * lk.brow_w
    by = -.145 + dy - max(0, e.lid - 1) * .06
    hc = shade(lk.hair if lk.hair_style != "bald" else (.3, .25, .22), .8)
    front = lambda x0, x1, x2: [(x0, by - bi - .014), (x1, by - .026 - (bi + bo) * .5), (x2, by - bo + .004),
                                (x1, by - .026 - (bi + bo) * .5 + th * 1.6), (x0, by - bi - .014 + th * 1.7)]
    if k < .97:
        c = fxx
        shape(ctx, S(front(c - .1 * fw, c, c + .11 * fw)), hc, ink * .35, boil=.5)
    bs = -.15 - max(0, e.lid - 1) * .05
    ci, co, tt = e.brow_in * .05, e.brow_out * .045, .036 * lk.brow_w
    side = [(.315, bs - ci - .012), (.23, bs - .024 - (ci + co) * .5), (.115, bs - co + .012), (.23, bs - .024 - (ci + co) * .5 + tt), (.31, bs - ci - .012 + tt)]
    shape(ctx, S(_mixed(front(fx(-.065), fx(-.165), fx(-.275)), side, k)), hc, ink * .35, boil=.5)
    if e.brow_in > .5 or e.brow_in < -.4:
        for sg in (-1, 1):
            x = lerp(fx(sg * .03), .33, k)
            line(ctx, [P(x, -.17 + dy), P(x - sg * .008, -.215 + dy)], ink * .5, shade(sk, .5), .7 * (1 - k))
    if lk.age > .3:
        line(ctx, S(_mixed([(fx(-.10), .10 + dy), (fx(-.165), .20 + dy * .6)], [(.30, .13), (.23, .22)], k)), ink * .5, shade(sk, .5), lk.age)
        for y in (-.27, -.32):
            c = lerp(fx(0), .26, k)
            line(ctx, [P(c - .13, y + dy), P(c, y - .012 + dy), P(c + .13, y + dy)], ink * .4, shade(sk, .5), lk.age * .8)
    if e.sweat > .3:
        from .face import _drop
        for a, b in (((.27, -.24), (.40, -.24)), ((-.30, -.10), (.12, -.12)), ((.31, .09), (.42, .09))):
            _drop(ctx, P(lerp(a[0] - q * .05, b[0], k), lerp(a[1], b[1], k)), hd * .022, .75)
    if lk.mole and k < .6:
        mxx = lerp(fx(lk.mole[0]), .30 if lk.mole[0] < 0 else .5, k)
        ctx.save()
        ctx.arc(*P(mxx, lk.mole[1] + dy), hd * .013, 0, 7)
        ctx.set_source_rgba(*shade(sk, .3), clamp(1 - k / .6))
        ctx.fill()
        ctx.restore()
    if e.tears > .2:
        for x in (nx, fxx):
            line(ctx, [P(x, eye_y + .07), P(x + .005, eye_y + .07 + .15 * e.tears)], hd * .014, (.8, .9, 1), .7)


def _eye_turned(ctx, P, S, hd, x, y, w, k, lk, e, ink, sk, sg):
    """Front almond at k 0, profile wedge at k 1. w squeezes the far eye."""
    op = clamp(e.lid, 0, 1.5)
    rx, ry = .092, .062
    at = lambda pts: S([(x + a * w, y + b) for a, b in pts])
    if op < .12:
        line(ctx, at(_mixed([(-rx, ry * .1), (0, ry * .45), (rx, ry * .1)], [(-.06, .012), (0, .03), (.055, .02)], k)), ink * 1.1)
        return
    t, b = -ry * op, ry * .8 * (1 - .6 * e.low)
    u, v = -.056 * op, .046 * (1 - .6 * e.low)
    F = [(-rx, ry * .12 * (1 if sg < 0 else 1.6)), (-rx * .55, t * .8), (0, t), (rx * .55, t * .8), (rx, ry * .12 * (1 if sg > 0 else 1.6)),
         (rx * .5, b * .85), (0, b), (-rx * .5, b * .85)]
    R = [(-.065, .012), (-.035, u * .72), (0, u), (.055, u * .75), (.06, 0), (.045, v), (-.01, v * .9), (-.042, v * .55)]
    pts = at(_mixed(F, R, k))
    ctx.save()
    path(ctx, pts)
    ctx.set_source_rgb(.93, .92, .88)
    ctx.fill_preserve()
    ctx.clip()
    gx = lerp(clamp(e.gaze[0], -1, 1) * rx * .5, .035 + e.gaze[0] * .02, k) * w
    gy = lerp(clamp(e.gaze[1], -1, 1) * ry * .55, e.gaze[1] * .03, k)
    r = ry * .84
    c = P(x + gx, y + gy)
    for a, col in ((1, shade(lk.eyes, .57)), (.84, lk.eyes), (.46 * e.pupil, (.02, .02, .03))):
        path(ctx, ellipse_pts(*c, r * a * lerp(1, .62, k) * lerp(1, w, .5) * hd, r * a * lerp(1, 1.07, k) * hd))
        ctx.set_source_rgb(*col)
        ctx.fill()
    ctx.set_source_rgba(.1, .08, .14, .30)
    ctx.rectangle(*P(x - rx, y + t - ry * .1), rx * 2 * hd, ry * .42 * hd)
    ctx.fill()
    ctx.arc(c[0] - r * .32 * hd * lerp(1, .5, k), c[1] - r * .36 * hd, r * .2 * hd * lerp(1, .8, k), 0, 7)
    ctx.set_source_rgb(1, 1, 1)
    ctx.fill()
    ctx.restore()
    line(ctx, pts[:5], ink * 1.13)
    line(ctx, pts[5:], ink * .45, shade(sk, .45), 1 - k * .6)
    if op > .4:
        line(ctx, at(_mixed([(-rx * .8, t * .95 - ry * .18), (0, t - ry * .38), (rx * .8, t * .95 - ry * .18)],
                            [(-.06, u - .015), (-.02, u - .026), (.02, u - .03)], k)), ink * .45, shade(sk, .5), .8)


def _nose(ctx, P, S, hd, k, q, dy, sk, ink):
    """A wedge that crosses the far cheek and becomes the profile's nose."""
    nx, ny = q * .215, .135 + dy * 1.4
    near = [(nx * .75 - .035, dy), (nx - .05, ny - .03), (nx - .045, ny + .012), (nx, ny + .022), (nx + .035, ny + .008)]
    side = [(.30, .02), (.325, .118), (.335, .135), (.352, .130), (.375, .13)]
    a = _mixed(near, side, k)
    far = _mixed([(nx * .75, dy - .03), (nx + .02, .05 + dy), (nx + .048, ny - .02), (nx + .035, ny + .012), (nx, ny + .022)],
                 [(.312, -.06), (.345, .02), (.425, .115), (.40, .155), (.325, .165)], k)
    if k > .33:
        ctx.save()
        path(ctx, S(far + [(lerp(nx - .02, .30, k), ny), (lerp(nx * .75 - .01, .29, k), dy)]))
        ctx.set_source_rgb(*sk)
        ctx.fill()
        ctx.restore()
        line(ctx, S(a[2:]), ink * .65, shade(sk, .4), clamp((k - .33) * 4))
    # one line all the way: it crosses from the near side of the nose to the far side as the nose narrows
    line(ctx, S(_mixed(a, far, ease((k - .05) / .28))), ink * lerp(.8, 1, k), mix(shade(sk, .38), INK, ease(k * 1.4)))


def _mouth_turned(ctx, S, k, q, dy, j, e, ink, sk, lips=None):
    mx, my = q * .19, .285 + dy * .8
    w, mw = (.115 + .05 * e.wide) * (1 - .15 * q), .10 + .03 * e.wide
    cy = -e.corner * .06
    if lips:                                                # painted lips, front and side outlines blended
        o = .035 + e.open * .125 if e.open >= .05 else 0
        F = [(mx - w, my + cy), (mx - w * .5, my - .035 - o * .34), (mx, my - .022 - o * .3), (mx + w * .5, my - .035 - o * .34), (mx + w, my + cy), (mx + w * .55, my + .045 + o * .8), (mx, my + .055 + o), (mx - w * .55, my + .045 + o * .8)]
        R = [(.335 - mw, .265), (.335 - mw * .6, .245), (.32, .235), (.35, .245), (.36, .262), (.355, .29 + o * .5), (.33, .30 + o * .6), (.335 - mw * .7, .285)]
        shape(ctx, S(_mixed(F, R, k)), lips, 0, boil=.4)
    if e.open < .05:
        F = [(mx - w, my + cy), (mx - w * .45, my + .004), (mx, my + .008), (mx + w * .45, my + .004), (mx + w, my + cy)]
        R = [(.335 - mw, .268 - e.corner * .03), (.335 - mw * .75, .270), (.335 - mw * .5, .268), (.335 - mw * .2, .264), (.335, .262)]
        line(ctx, S(_mixed(F, R, k)), ink, shade(sk, .21))
        line(ctx, S(_mixed([(mx - w * .4, my + .045), (mx + w * .4, my + .045)], [(.27, .325), (.32, .325)], k)), ink * .5, shade(sk, .5), .7 * (1 - k * .6))
        return
    o, s = .035 + e.open * .125, .02 + e.open * .06
    F = [(mx - w, my + cy), (mx - w * .5, my - o * .34), (mx, my - o * .30), (mx + w * .5, my - o * .34), (mx + w, my + cy),
         (mx + w * .62, my + o * .75), (mx, my + o), (mx - w * .62, my + o * .75)]
    R = [(.335 - mw, .262 - e.corner * .02), (.335 - mw * .6, .255), (.335 - mw * .25, .250), (.342, .246 - s * .2), (.352, .262),
         (.340, .285 + s), (.335 - mw * .4, .277 + s), (.335 - mw * .8, .270 + s * .5)]
    pts = S(_mixed(F, R, k))
    ctx.save()
    path(ctx, pts)
    ctx.set_source_rgb(.13, .04, .06)
    ctx.fill_preserve()
    ctx.clip()
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    path(ctx, ellipse_pts((x0 + x1) / 2, y1, (x1 - x0) * .35, (y1 - y0) * .32))
    ctx.set_source_rgb(.55, .22, .24)
    ctx.fill()
    if e.teeth > .1:
        ctx.set_source_rgb(.90, .88, .80)
        ctx.rectangle(x0, y0 - 1, x1 - x0, (y1 - y0) * (.20 + .24 * e.teeth))
        ctx.fill()
    ctx.restore()
    line(ctx, pts + [pts[0]], ink * lerp(.9, .6, k), mix(INK, shade(mix(sk, (.62, .25, .25), .45), .85), .25))


def _beard(ctx, S, hd, k, q, j, m, lk, lt, ink):
    go = clamp(m * 2.2)                                     # folds up against the far edge
    X = lambda x: lerp(x, .26 + x * .12, go)
    A = [(-.368, -.02), (-.325, .12), (-.27, .235), (-.17, .235), (-.08, .200), (0, .212), (.08, .200), (.17, .235), (.27, .235), (.325, .12), (.368, -.02), (.355, .20),
         (.30, .36), (.16, .50), (0, .54), (-.16, .50), (-.30, .36), (-.355, .20)]
    B = [(-.09, .02), (.0, .14), (.13, .20), (.28, .195), (.35, .215), (.335, .262), (.345, .33), (.35, .41), (.31, .50), (.18, .53), (.02, .43), (-.10, .28)]
    a = _loop("beardF", A, [0, 10, 14], [30, 14, 16])
    b = _loop("beardS", B, [0, 4, 9], [30, 14, 16])
    pts = [(X(x), lerp(y, .27 + (y - .27) * .6, go) + j * clamp((y - .25) / .1)) for x, y in _mixed([(x + q * .05, y) for x, y in a], b, k)]
    _blob(ctx, S(pts), lk.beard, ink * .8, lt, hd * .04)
    for x in (-.2, -.1, 0, .1, .2):
        c = X(lerp(x + q * .05, .19 + x * .55, k))
        line(ctx, S([(c, .40 + j), (c - x * .1, .47 + j)]), ink * .5, shade(lk.beard, .6), .7 * (1 - go))


def _glasses(ctx, P, hd, k, q, dy, fx, off, lk, ink):
    y = lerp(-.01 + dy, -.02, k)
    nx, rx = lerp(fx(-.165), .25, k) + off, lerp(.125, .06, k)
    far, fr = lerp(fx(.165), .37, k) + off, .125 * (1 - .2 * q) * (1 - k)
    for x, r in ((far, fr), (nx, rx)):
        if r < .012:
            continue
        ctx.save()
        path(ctx, ellipse_pts(*P(x, y), hd * r, hd * lerp(.11, .10, k)))
        ctx.set_source_rgba(.8, .9, 1, .08)
        ctx.fill_preserve()
        ctx.set_source_rgb(*lk.glasses)
        ctx.set_line_width(ink * .9)
        ctx.stroke()
        ctx.restore()
    line(ctx, [P(nx + rx, y), P((nx + rx + far - fr) / 2, y - .02), P(far - fr, y)], ink * .9, lk.glasses)
    line(ctx, [P(nx - rx, y - .02), P(max(nx - rx - .05, lerp(-.375, -.02, k)) if lk.hair_style in FALLS else lerp(-.375, -.02, k) + off * .8, -.05)], ink * .9, lk.glasses, clamp(k * 4))


def _strands(ctx, P, k, m, q, ink, lk, n, sway):
    """Highlights: one set each for front, side and back, fading into each other."""
    hl = shade(lk.hair, 1.25)
    if k < .4:
        for x in (-.24, -.12, .06, .2):
            s = lambda v: v + q * .02 + .06 * k
            line(ctx, [P(s(x * .5), -.50), P(s(x), -.44), P(s(x * 1.3), -.34)], ink * .5, hl, .6 * clamp(1 - k / .4))
    if k > .4 and m < 1:
        for d in (0, .10, .20):
            line(ctx, [P(.20 - d * 1.2, -.47 + d * .15), P(-.05 - d, -.42 + d * .3), P(-.26 - d * .5, -.18 + d)], ink * .5, hl, .55 * clamp((k - .4) / .4) * (1 - m))
    if m > 0:
        for x in (-.2, -.07, .08, .21):
            line(ctx, [P(*p) for p in hang([(x * .6, -.45), (x, -.1), (x * .97, n * .5), (x * .95, n - .05)], sway)], ink * .5, hl, .5 * m * m)


def _brim(ctx, S, hd, k, m, q, lk, ink, lt):
    A = [(-.29, -.24), (0, -.30), (.29, -.24), (.34, -.16), (0, -.12), (-.34, -.16)]
    B = [(.22, -.27), (.32, -.265), (.44, -.235), (.60, -.16), (.42, -.145), (.22, -.19)]
    C = [(.28, -.24), (.32, -.24), (.35, -.22), (.37, -.18), (.34, -.16), (.29, -.17)]
    pts = _mixed(_mixed([(x + q * .05, y) for x, y in A], B, k), C, clamp(m * 1.8))
    _fade(ctx, (1 - m * 1.6) * 4, lambda: shape(ctx, S(pts), shade(lk.hair, lerp(.78, .8, k)), ink, lt, hd * .02))
