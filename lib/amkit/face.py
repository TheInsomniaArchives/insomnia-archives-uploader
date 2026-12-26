"""Heads and faces: expression presets, mouth shapes, blinking, breathing.

draw_head works for any yaw: up to 60 degrees it draws a turned front view, past
that a true profile, and past 125 the back of the head.
"""
import math
from dataclasses import dataclass, replace, fields
from .core import shape, line, lerp, clamp, shade, mix, rot, ease, ellipse_pts, wobble, path, rnd, INK


@dataclass
class Expr:
    brow_in: float = 0      # inner brow up (+, worry) or down (-, anger)
    brow_out: float = 0     # outer brow up or down
    lid: float = 1          # upper lid: 0 shut, 1 normal, 1.35 wide with white above
    low: float = 0          # lower lid raised: squint, tears, a real smile
    pupil: float = 1        # smaller is more frightened
    gaze: tuple = (0, 0)    # -1..1 each way
    open: float = 0         # jaw, 0..1
    wide: float = 0         # -1 pursed .. 1 stretched
    corner: float = 0       # -1 down .. 1 up
    teeth: float = 0
    sweat: float = 0
    tears: float = 0
    shadow: float = 0       # dark sockets, 0..1


PRESETS = {
    "neutral": Expr(),
    "calm": Expr(lid=.86, corner=.12),
    "uneasy": Expr(brow_in=.45, brow_out=-.1, lid=1.05, corner=-.25, wide=-.1),
    "listening": Expr(brow_in=.2, brow_out=.35, lid=1.15, open=.06, wide=-.2),
    "afraid": Expr(brow_in=.85, brow_out=.05, lid=1.25, pupil=.75, open=.22, wide=.25, corner=-.4, sweat=.5),
    "terrified": Expr(brow_in=1, brow_out=.35, lid=1.42, pupil=.5, open=.75, wide=.15, corner=-.5, teeth=.6, sweat=1, shadow=.4),
    "shocked": Expr(brow_in=.8, brow_out=.9, lid=1.4, pupil=.65, open=.5, wide=-.35),
    "sad": Expr(brow_in=.8, brow_out=-.45, lid=.72, low=.2, corner=-.6, tears=.5),
    "angry": Expr(brow_in=-1, brow_out=.3, lid=.82, low=.35, corner=-.45, wide=.2, teeth=.4),
    "suspicious": Expr(brow_in=-.5, brow_out=.35, lid=.62, low=.35, corner=-.15),
    "tired": Expr(brow_in=.15, brow_out=-.3, lid=.58, corner=-.2, shadow=.55),
    "relieved": Expr(brow_in=.5, brow_out=.1, lid=.6, low=.2, open=.15, corner=.4),
    "blank": Expr(lid=1.08, pupil=.6, shadow=.5),               # something is wrong with them
    "wrong_smile": Expr(brow_in=0, brow_out=.1, lid=1.25, pupil=.45, wide=.9, corner=1, open=.22, teeth=1, shadow=.6),
}

VISEMES = {     # open, wide, teeth
    "rest": (0, 0, 0), "M": (0, -.1, 0), "A": (.55, .15, .3), "E": (.28, .55, .7), "I": (.2, .45, .7),
    "O": (.45, -.6, 0), "U": (.22, -.85, 0), "F": (.1, .1, .8), "L": (.3, .1, .5), "S": (.1, .35, 1),
}


def blend(a, b, k):
    """Move between two expressions. Names or Expr objects."""
    a, b = (PRESETS[e] if isinstance(e, str) else e for e in (a, b))
    k = clamp(k, 0, 1.15)
    out = {}
    for f in fields(Expr):
        x, y = getattr(a, f.name), getattr(b, f.name)
        out[f.name] = tuple(lerp(i, j, k) for i, j in zip(x, y)) if isinstance(x, tuple) else lerp(x, y, k)
    return Expr(**out)


def acting(t, keys, blinks=True, seed=1, talk=None):
    """Expression at time t from keys [(time, preset or Expr, seconds to get there)].
    Adds blinking, small eye darts and optional speech (talk = words with times)."""
    e = keys[0][1]
    e = PRESETS[e] if isinstance(e, str) else e
    for t0, target, dur in keys[1:]:
        if t < t0:
            break
        e = blend(e, target, ease((t - t0) / max(dur, .01)))
    if blinks:
        dart = (wobble(t, seed + 5, .7) * .10, wobble(t, seed + 8, .5) * .05)
        e = replace(e, lid=e.lid * blink(t, seed, e.lid), gaze=(e.gaze[0] + dart[0], e.gaze[1] + dart[1]))
    if talk:
        o, w, th = mouth_at(talk, t)
        if o is not None:
            e = replace(e, open=max(o, e.open * .3), wide=lerp(e.wide, w, .8), teeth=max(th, e.teeth * .5))
    return e


def blink(t, seed=1, lid=1.0):
    """1 open, 0 shut. Uneven gaps of 2 to 5 s; frightened wide eyes blink less."""
    gap = 5.2 if lid > 1.2 else 3.4
    i = math.floor(t / gap)
    at = i * gap + (.25 + .6 * rnd(i, seed)) * gap
    d = t - at
    if 0 <= d < .07:
        return 1 - d / .07
    if .07 <= d < .20:
        return ease((d - .07) / .13)
    return 1.0


def breathing(t, rate=.27, fear=0):
    """Pass to Pose.breath. fear 0..1 makes it faster and shakier."""
    r = lerp(rate, .85, fear)
    return math.sin(2 * math.pi * r * t) * lerp(.8, 1.3, fear) + wobble(t, 3, 6) * .25 * fear


_V = {"a": "A", "e": "E", "i": "I", "o": "O", "u": "U", "y": "E", "w": "U", "m": "M", "b": "M", "p": "M",
      "f": "F", "v": "F", "l": "L", "r": "U", "s": "S", "z": "S", "c": "S", "t": "L", "d": "L", "n": "L",
      "k": "I", "g": "I", "h": "A", "j": "S", "q": "U", "x": "S"}


def mouth_at(words, t):
    """Mouth shape from [(word, start, end)]. Returns (None, 0, 0) when nobody speaks."""
    for w, a, b in words:
        if a - .04 <= t <= b + .06:
            L = [_V[c] for c in w.lower() if c in _V] or ["rest"]
            L = [v for i, v in enumerate(L) if i == 0 or v != L[i - 1]]
            x = clamp((t - a) / max(b - a, .01)) * len(L)
            i = min(int(x), len(L) - 1)
            cur = VISEMES[L[i]]
            nxt = VISEMES[L[i + 1] if i + 1 < len(L) else "rest"]
            k = ease((x - i - .55) / .45) if x > i + .55 else 0
            env = clamp((t - a + .04) / .06) * clamp((b + .06 - t) / .08)
            return tuple(lerp(p, q, k) * env for p, q in zip(cur, nxt))
    return None, 0, 0


# ---------------------------------------------------------------- drawing
def draw_head(ctx, c, hd, yaw, look, e, lt, ink, roll=0, tilt=0):
    """c is the head centre, hd the head height (chin to crown) in px."""
    ctx.save()
    ctx.translate(*c)
    ctx.rotate(roll)
    if lt:
        from .core import Light
        x, y = rot((lt.x, lt.y), -roll)
        lt = Light(x, y, lt.shadow, lt.rim)
    a = abs(yaw)
    if a > 125:
        _back(ctx, hd, look, lt, ink)
    elif a > 58:
        ctx.scale(1 if yaw > 0 else -1, 1)
        if lt and yaw < 0:
            from .core import Light
            lt = Light(-lt.x, lt.y, lt.shadow, lt.rim)
            e = replace(e, gaze=(-e.gaze[0], e.gaze[1]))
        ctx.rotate(math.radians(tilt))
        _profile(ctx, hd, look, e, lt, ink)
    else:
        _front(ctx, hd, yaw / 58, look, e, lt, ink, tilt / 45)
    ctx.restore()


def _pts(hd, L, sx=1):
    return [(x * hd * sx, y * hd) for x, y in L]


def _front(ctx, hd, q, lk, e, lt, ink, tl):
    sk = lk.skin
    P = lambda x, y: (x * hd, y * hd)
    jaw = e.open * .055
    # turned head: near cheek fuller, features slide and the far side narrows
    fx = lambda x, y=0: q * .155 * math.cos(y * 1.6) + x * (1 - .22 * q * (1 if x * q > 0 else -.35) * abs(1))
    dy = tl * .10
    hair_back(ctx, hd, q, lk, lt, ink)
    # ears
    for sg in (-1, 1):
        if sg * q > .55 or lk.hair_style in ("bob", "long", "hood"):
            continue
        ex = sg * .375 - q * .10
        shape(ctx, [P(ex - sg * .02, -.06 - dy * .5), P(ex + sg * .055, -.10 - dy * .5), P(ex + sg * .075, .0 - dy * .5),
                    P(ex + sg * .03, .12 - dy * .5), P(ex - sg * .02, .11 - dy * .5)], shade(sk, .92), ink, lt, hd * .02)
        line(ctx, [P(ex + sg * .015, -.05 - dy * .5), P(ex + sg * .045, .0 - dy * .5), P(ex + sg * .015, .06 - dy * .5)], ink * .5, shade(sk, .5))
    skull = [(-.375, -.16), (-.30, -.42), (0, -.50), (.30, -.42), (.375, -.16), (.365, .06), (.315, .27 + jaw * .5),
             (.165, .455 + jaw), (0, .495 + jaw), (-.165, .455 + jaw), (-.315, .27 + jaw * .5), (-.365, .06)]
    skull = [(x + q * (.05 if y > .2 else 0), y) for x, y in skull]
    shape(ctx, [P(*p) for p in skull], sk, ink, lt, hd * .10)
    if lk.beard:
        b = [(-.368, -.02), (-.325, .12), (-.27, .235), (-.17, .235), (-.08, .200), (0, .212), (.08, .200), (.17, .235), (.27, .235), (.325, .12), (.368, -.02), (.355, .20),
             (.30, .36 + jaw), (.16, .50 + jaw), (0, .54 + jaw), (-.16, .50 + jaw), (-.30, .36 + jaw), (-.355, .20)]
        shape(ctx, [P(x + q * .05, y) for x, y in b], lk.beard, ink * .8, lt, hd * .04)
        for x in (-.2, -.1, 0, .1, .2):
            line(ctx, [P(x + q * .05, .40 + jaw), P(x * .9 + q * .05, .47 + jaw)], ink * .5, shade(lk.beard, .6), .7)
    eye_y = -.02 + dy
    if e.shadow or lk.age > .4:
        for sg in (-1, 1):
            ctx.save()
            ctx.set_source_rgba(*shade(sk, .35), .35 * max(e.shadow, lk.age * .5))
            path(ctx, ellipse_pts(*P(fx(sg * .165), eye_y + .035), hd * .115, hd * .095))
            ctx.fill()
            ctx.restore()
    for sg in (-1, 1):
        far = 1 - .22 * max(0, sg * q)
        _eye(ctx, P(fx(sg * .165), eye_y), hd * .092 * far, hd * .062, sg, lk, e, ink, sk)
        bi, bo = e.brow_in * .066, e.brow_out * .052
        x0, x1 = fx(sg * .065), fx(sg * .165)
        x2 = fx(sg * .275)
        by = -.145 + dy - max(0, e.lid - 1) * .06
        th = .021 * lk.brow_w
        br = [P(x0, by - bi - .014), P(x1, by - .026 - (bi + bo) * .5), P(x2, by - bo + .004),
              P(x1, by - .026 - (bi + bo) * .5 + th * 1.6), P(x0, by - bi - .014 + th * 1.7)]
        shape(ctx, br, shade(lk.hair if lk.hair_style != "bald" else (.3, .25, .22), .8), ink * .35, boil=.5)
    if e.brow_in > .5 or e.brow_in < -.4:                       # brow creases
        for sg in (-1, 1):
            line(ctx, [P(fx(sg * .03), -.17 + dy), P(fx(sg * .022), -.215 + dy)], ink * .5, shade(sk, .5), .7)
    if lk.age > .3:
        for sg in (-1, 1):
            line(ctx, [P(fx(sg * .10), .10 + dy), P(fx(sg * .165), .20 + dy * .6)], ink * .5, shade(sk, .5), lk.age)
        for y in (-.27, -.32):
            line(ctx, [P(fx(-.13), y + dy), P(fx(0), y - .012 + dy), P(fx(.13), y + dy)], ink * .4, shade(sk, .5), lk.age * .8)
    # nose
    nx, ny = q * .215, .135 + dy * 1.4
    side = -1 if q >= 0 else 1
    line(ctx, [P(nx * .75 + side * -.035, .0 + dy), P(nx + side * -.05, ny - .03), P(nx + side * -.045, ny + .012), P(nx, ny + .022), P(nx + side * .035, ny + .008)],
         ink * .8, shade(sk, .38))
    # mouth
    mx, my = q * .19, .285 + dy * .8
    _mouth(ctx, P, mx, my, 1 - .15 * abs(q), e, ink, sk, lk.beard is not None)
    if e.sweat > .3:
        for x, y in ((.27, -.24), (-.30, -.10), (.31, .09)):
            _drop(ctx, P(x - q * .05, y), hd * .022, .75)
    if e.tears > .2:
        for sg in (-1, 1):
            line(ctx, [P(fx(sg * .17), eye_y + .07), P(fx(sg * .175), eye_y + .07 + .15 * e.tears)], hd * .014, (.8, .9, 1), .7)
    if lk.glasses:
        for sg in (-1, 1):
            ctx.save()
            path(ctx, ellipse_pts(*P(fx(sg * .165), eye_y + .01), hd * .125 * (1 - .2 * max(0, sg * q)), hd * .11))
            ctx.set_source_rgba(.8, .9, 1, .08)
            ctx.fill_preserve()
            ctx.set_source_rgb(*lk.glasses)
            ctx.set_line_width(ink * .9)
            ctx.stroke()
            ctx.restore()
        line(ctx, [P(fx(-.045), eye_y - .01), P(fx(0), eye_y - .03), P(fx(.045), eye_y - .01)], ink * .9, lk.glasses)
    hair_front(ctx, hd, q, lk, lt, ink)


def _eye(ctx, c, rx, ry, sg, lk, e, ink, sk):
    op = clamp(e.lid, 0, 1.5)
    x, y = c
    if op < .12:
        line(ctx, [(x - rx, y + ry * .1), (x, y + ry * .45), (x + rx, y + ry * .1)], ink * 1.1)
        return
    top, bot = -ry * op, ry * .8 * (1 - .6 * e.low)
    pts = [(x - rx, y + ry * .12 * (1 if sg < 0 else 1.6)), (x - rx * .55, y + top * .8), (x, y + top), (x + rx * .55, y + top * .8),
           (x + rx, y + ry * .12 * (1 if sg > 0 else 1.6)), (x + rx * .5, y + bot * .85), (x, y + bot), (x - rx * .5, y + bot * .85)]
    ctx.save()
    path(ctx, pts)
    ctx.set_source_rgb(.93, .92, .88)
    ctx.fill_preserve()
    ctx.clip()
    ix, iy = x + clamp(e.gaze[0], -1, 1) * rx * .5, y + clamp(e.gaze[1], -1, 1) * ry * .55
    r = ry * .84
    for rr, col in ((r, shade(lk.eyes, .55)), (r * .84, lk.eyes), (r * .46 * e.pupil, (.02, .02, .03))):
        ctx.arc(ix, iy, rr, 0, 7)
        ctx.set_source_rgb(*col)
        ctx.fill()
    ctx.set_source_rgba(.1, .08, .14, .30)                      # shadow of the lid
    ctx.rectangle(x - rx, y + top - ry * .1, rx * 2, ry * .42)
    ctx.fill()
    ctx.arc(ix - r * .32, iy - r * .36, r * .2, 0, 7)
    ctx.set_source_rgb(1, 1, 1)
    ctx.fill()
    ctx.restore()
    line(ctx, pts[:5], ink * 1.15)
    line(ctx, [pts[5], pts[6], pts[7]], ink * .45, shade(sk, .45))
    if op > .4:
        line(ctx, [(x - rx * .8, y + top * .95 - ry * .18), (x, y + top - ry * .38), (x + rx * .8, y + top * .95 - ry * .18)], ink * .45, shade(sk, .5), .8)


def _mouth(ctx, P, mx, my, sq, e, ink, sk, beard):
    w = (.115 + .05 * e.wide) * sq
    cy = -e.corner * .06
    lip = shade(mix(sk, (.62, .25, .25), .45), .85)
    if e.open < .05:
        line(ctx, [P(mx - w, my + cy), P(mx - w * .45, my + .004), P(mx, my + .008), P(mx + w * .45, my + .004), P(mx + w, my + cy)], ink, shade(sk, .22))
        line(ctx, [P(mx - w * .4, my + .045), P(mx + w * .4, my + .045)], ink * .5, shade(sk, .5), .7)
        return
    o = .035 + e.open * .125
    pts = [P(mx - w, my + cy), P(mx - w * .5, my - o * .34), P(mx, my - o * .30), P(mx + w * .5, my - o * .34), P(mx + w, my + cy),
           P(mx + w * .62, my + o * .75), P(mx, my + o), P(mx - w * .62, my + o * .75)]
    ctx.save()
    path(ctx, pts)
    ctx.set_source_rgb(.13, .04, .06)
    ctx.fill_preserve()
    ctx.clip()
    ctx.set_source_rgb(.55, .22, .24)
    path(ctx, ellipse_pts(*P(mx, my + o * 1.05), P(w * .7, 0)[0], P(o * .42, 0)[0]))
    ctx.fill()
    if e.teeth > .1:
        ctx.set_source_rgb(.90, .88, .80)
        x0, y0 = P(mx - w, my - o * .5)
        ctx.rectangle(x0, y0, P(w * 2, 0)[0], P(o * (.28 + .32 * e.teeth), 0)[0])
        ctx.fill()
        if e.teeth > .8:
            ctx.set_source_rgba(.2, .15, .15, .5)
            ctx.set_line_width(ink * .35)
            for i in range(1, 8):
                x = P(mx - w + w * 2 * i / 8, 0)[0]
                ctx.move_to(x, y0); ctx.line_to(x, y0 + P(o * .6, 0)[0])
            ctx.stroke()
    ctx.restore()
    line(ctx, pts + [pts[0]], ink * .9, mix(INK, lip, .25))
    line(ctx, [P(mx - w * .4, my + o + .03), P(mx + w * .4, my + o + .03)], ink * .5, shade(sk, .5), .6)


def _drop(ctx, c, r, a):
    ctx.save()
    path(ctx, [(c[0], c[1] - r * 1.8), (c[0] + r * .8, c[1]), (c[0], c[1] + r), (c[0] - r * .8, c[1])])
    ctx.set_source_rgba(.78, .88, .95, a)
    ctx.fill()
    ctx.restore()


def _profile(ctx, hd, lk, e, lt, ink):
    """Facing right."""
    P = lambda x, y: (x * hd, y * hd)
    sk = lk.skin
    j = e.open * .05
    hair_back(ctx, hd, 1, lk, lt, ink, profile=True)
    out = [(-.40, -.10), (-.36, -.34), (-.14, -.49), (.13, -.47), (.29, -.33), (.325, -.17), (.31, -.075), (.345, .02), (.425, .115),
           (.40, .155), (.325, .165), (.345, .215), (.355, .235), (.325, .262), (.345, .29 + j), (.325, .325 + j), (.31, .345 + j), (.335, .40 + j),
           (.30, .465 + j), (.20, .485 + j), (.05, .42 + j * .6), (-.08, .335), (-.19, .255), (-.31, .17), (-.385, .05)]
    shape(ctx, [P(*p) for p in out], sk, ink, lt, hd * .09)
    if lk.beard:
        b = [(-.09, .02), (.0, .14), (.13, .20), (.28, .195), (.35, .215), (.335, .262), (.345, .33 + j), (.35, .41 + j), (.31, .50 + j),
             (.18, .53 + j), (.02, .43 + j), (-.10, .28)]
        shape(ctx, [P(*p) for p in b], lk.beard, ink * .8, lt, hd * .04)
    # mouth
    mw = .10 + .03 * e.wide
    if e.open < .06:
        line(ctx, [P(.335, .262), P(.335 - mw * .6, .268), P(.335 - mw, .268 - e.corner * .03)], ink * .9, shade(sk, .2))
    else:
        o = .02 + e.open * .06
        pts = [P(.345, .245 - o * .2), P(.335 - mw, .262 - e.corner * .02), P(.335 - mw * .5, .275 + o), P(.338, .285 + o)]
        shape(ctx, pts, (.13, .04, .06), ink * .55, boil=.4)
        if e.teeth > .3:
            line(ctx, [P(.335, .25), P(.335 - mw * .6, .256)], hd * .018, (.9, .88, .8))
    # nostril, eye, brow
    line(ctx, [P(.335, .135), P(.352, .118), P(.375, .13)], ink * .6, shade(sk, .4))
    op = clamp(e.lid, 0, 1.5)
    ex, ey = .225, -.035
    if e.shadow:
        ctx.save(); ctx.set_source_rgba(*shade(sk, .35), .35 * e.shadow)
        path(ctx, ellipse_pts(*P(ex, ey + .03), hd * .085, hd * .085)); ctx.fill(); ctx.restore()
    if op < .12:
        line(ctx, [P(ex - .06, ey + .012), P(ex, ey + .03), P(ex + .055, ey + .02)], ink * 1.1)
    else:
        top, bot = -.056 * op, .046 * (1 - .6 * e.low)
        pts = [P(ex - .065, ey + .012), P(ex, ey + top), P(ex + .055, ey + top * .75), P(ex + .06, ey), P(ex + .045, ey + bot), P(ex - .01, ey + bot * .9)]
        ctx.save()
        path(ctx, pts); ctx.set_source_rgb(.93, .92, .88); ctx.fill_preserve(); ctx.clip()
        gx, gy = ex + .035 + e.gaze[0] * .02, ey + e.gaze[1] * .03
        for rx, ry, col in ((.034, .056, shade(lk.eyes, .6)), (.017 * e.pupil + .004, .03 * e.pupil, (.02, .02, .03))):
            path(ctx, ellipse_pts(*P(gx, gy), rx * hd, ry * hd)); ctx.set_source_rgb(*col); ctx.fill()
        ctx.restore()
        line(ctx, pts[:4], ink * 1.1)
        line(ctx, [P(ex - .06, ey + top - .015), P(ex + .02, ey + top - .03)], ink * .45, shade(sk, .5), .8)
    by = -.15 - max(0, e.lid - 1) * .05
    bi, bo = e.brow_in * .05, e.brow_out * .045
    th = .036 * lk.brow_w
    shape(ctx, [P(.315, by - bi - .012), P(.23, by - .024 - (bi + bo) * .5), P(.115, by - bo + .012), P(.23, by - .024 - (bi + bo) * .5 + th),
                P(.31, by - bi - .012 + th)], shade(lk.hair if lk.hair_style != "bald" else (.3, .25, .22), .8), ink * .35, boil=.5)
    if e.sweat > .3:
        _drop(ctx, P(.12, -.12), hd * .022, .75)
    if e.tears > .2:
        line(ctx, [P(.23, .03), P(.235, .03 + .14 * e.tears)], hd * .014, (.8, .9, 1), .7)
    if lk.age > .3:
        line(ctx, [P(.30, .13), P(.23, .22)], ink * .5, shade(sk, .5), lk.age)
    # ear sits behind the middle of the head
    ear = [(-.085, -.08), (-.02, -.10), (.02, -.04), (-.01, .06), (-.05, .11), (-.09, .05)]
    hair_front(ctx, hd, 1, lk, lt, ink, profile=True)
    if lk.hair_style not in ("bob", "long", "hood"):
        shape(ctx, [P(*p) for p in ear], shade(sk, .94), ink * .9, lt, hd * .02)
        line(ctx, [P(-.06, -.045), P(-.02, -.05), P(-.02, .01), P(-.05, .05)], ink * .5, shade(sk, .5))
    if lk.glasses:
        ctx.save()
        path(ctx, ellipse_pts(*P(.25, -.02), hd * .06, hd * .10)); ctx.set_source_rgb(*lk.glasses); ctx.set_line_width(ink * .9); ctx.stroke()
        ctx.restore()
        line(ctx, [P(.19, -.04), P(-.02, -.05)], ink * .9, lk.glasses)


def _back(ctx, hd, lk, lt, ink):
    P = lambda x, y: (x * hd, y * hd)
    bald = lk.hair_style in ("bald", "buzz")
    for sg in (-1, 1):
        if lk.hair_style not in ("bob", "long", "hood"):
            shape(ctx, [P(sg * .35, -.08), P(sg * .43, -.10), P(sg * .44, .0), P(sg * .39, .11), P(sg * .35, .08)], shade(lk.skin, .9), ink, lt, hd * .02)
    shape(ctx, [P(*p) for p in ((-.37, -.16), (-.30, -.42), (0, -.51), (.30, -.42), (.37, -.16), (.34, .10), (.22, .36), (0, .42), (-.22, .36), (-.34, .10))],
          lk.skin if bald else shade(lk.skin, .85), ink, lt, hd * .1)
    if lk.hair_style == "bald":
        return
    n = {"long": 1.0, "bob": .42, "hood": .5}.get(lk.hair_style, .24)
    col = lk.top if lk.hair_style == "hood" else lk.hair
    g = .05 if lk.hair_style in ("bob", "long", "hood") else .015
    shape(ctx, [P(*p) for p in ((-.38 - g, -.14), (-.31 - g, -.44), (0, -.54 - g), (.31 + g, -.44), (.38 + g, -.14), (.37 + g, n * .6), (.26, n), (0, n + .03), (-.26, n), (-.37 - g, n * .6))],
          col, ink, lt, hd * .1)
    if lk.hair_style == "bun":
        shape(ctx, ellipse_pts(0, -.36 * hd, .17 * hd, .15 * hd), lk.hair, ink, lt, hd * .05)
    if lk.hair_style != "hood":
        for x in (-.2, -.07, .08, .21):
            line(ctx, [P(x * .6, -.45), P(x, -.1), P(x * .95, n - .05)], ink * .5, shade(lk.hair, 1.25), .5)


def hair_back(ctx, hd, q, lk, lt, ink, profile=False):
    P = lambda x, y: (x * hd, y * hd)
    st = lk.hair_style
    if profile:
        if st in ("long", "bob"):
            n = 1.0 if st == "long" else .36
            shape(ctx, [P(*p) for p in ((.10, -.50), (-.20, -.55), (-.44, -.34), (-.47, .0), (-.46, n * .7), (-.36, n), (-.14, n + .02), (-.02, n * .6), (.04, 0))],
                  shade(lk.hair, .8), ink, lt, hd * .06)
        elif st == "bun":
            shape(ctx, ellipse_pts(-.45 * hd, -.20 * hd, .15 * hd, .16 * hd), lk.hair, ink, lt, hd * .05)
        return
    if st in ("long", "bob"):
        n = 1.0 if st == "long" else .40
        shape(ctx, [P(x - q * .05, y) for x, y in ((-.42, -.20), (-.32, -.50), (0, -.57), (.32, -.50), (.42, -.20), (.45, .15), (.42, n), (.20, n + .02), (0, .2), (-.20, n + .02), (-.42, n), (-.45, .15))],
              shade(lk.hair, .75), ink, lt, hd * .06)
    elif st == "bun":
        shape(ctx, ellipse_pts(-q * .12 * hd, -.58 * hd, .17 * hd, .14 * hd), lk.hair, ink, lt, hd * .05)


def hair_front(ctx, hd, q, lk, lt, ink, profile=False):
    P = lambda x, y: (x * hd, y * hd)
    st = lk.hair_style
    if st == "bald":
        return
    hl = shade(lk.hair, 1.25)
    if profile:
        if st == "hood":
            o = [(.24, -.46), (.02, -.60), (-.30, -.55), (-.50, -.28), (-.52, .10), (-.46, .50), (-.20, .72), (.14, .68), (.02, .42), (-.08, .10), (.0, -.18), (.16, -.33)]
            shape(ctx, [P(*p) for p in o], lk.top, ink, lt, hd * .08)
            return
        if st == "cap":
            shape(ctx, [P(*p) for p in ((-.41, -.12), (-.40, -.34), (-.18, -.54), (.12, -.53), (.30, -.36), (.33, -.22), (-.05, -.19))], lk.hair, ink, lt, hd * .07)
            shape(ctx, [P(*p) for p in ((.22, -.27), (.42, -.24), (.60, -.17), (.55, -.145), (.30, -.18))], shade(lk.hair, .8), ink, lt, hd * .02)
            return
        o = {"buzz": [(-.40, .06), (-.42, -.16), (-.37, -.36), (-.14, -.505), (.13, -.485), (.27, -.35), (.18, -.30), (.05, -.20), (.02, -.08), (-.07, -.10), (-.12, .06), (-.24, .20)],
             "short": [(-.38, .16), (-.45, -.10), (-.42, -.36), (-.20, -.56), (.10, -.58), (.33, -.45), (.30, -.32), (.17, -.33), (.06, -.22), (.03, -.05), (-.05, -.10), (-.11, .03), (-.22, .20)],
             "bun": [(-.30, .10), (-.44, -.10), (-.41, -.36), (-.18, -.54), (.12, -.54), (.31, -.36), (.20, -.33), (.10, -.18), (.03, .02), (-.10, .06), (-.22, .12)],
             }.get(st)
        if o is None:                           # bob and long: one fall of hair, over the ear
            n = .95 if st == "long" else .40
            o = [(-.45, -.10), (-.42, -.36), (-.19, -.55), (.12, -.55), (.31, -.38), (.22, -.29), (.115, -.12), (.085, .12), (.06, n * .7),
                 (-.05, n), (-.32, n + .03), (-.47, n * .8), (-.48, n * .3)]
        shape(ctx, [P(*p) for p in o], lk.hair, ink, lt, hd * .07)
        if st != "buzz":
            for k in (0, .10, .20):
                line(ctx, [P(.20 - k * 1.2, -.47 - k * .15 + k * .3), P(-.05 - k, -.42 + k * .3), P(-.26 - k * .5, -.18 + k)], ink * .5, hl, .55)
        return
    X = lambda x, y: P(x + q * (.05 if y > -.38 else 0), y)
    if st == "hood":
        outer = [(-.38, .66), (-.50, .10), (-.47, -.30), (-.25, -.56), (0, -.63), (.25, -.56), (.47, -.30), (.50, .10), (.38, .66)]
        inner = [(.10, .66), (.33, .30), (.37, -.10), (.28, -.34), (0, -.42), (-.28, -.34), (-.37, -.10), (-.33, .30), (-.10, .66)]
        shape(ctx, [X(*p) for p in outer + inner], lk.top, ink, lt, hd * .06)
        return
    if st == "cap":
        shape(ctx, [X(*p) for p in ((-.385, -.16), (-.37, -.38), (-.20, -.54), (0, -.57), (.20, -.54), (.37, -.38), (.385, -.16), (0, -.25))], lk.hair, ink, lt, hd * .08)
        shape(ctx, [X(*p) for p in ((-.29, -.24), (0, -.30), (.29, -.24), (.34, -.16), (0, -.12), (-.34, -.16))], shade(lk.hair, .78), ink, lt, hd * .02)
        return
    fr = {"buzz": [(.37, -.07), (.33, -.22), (.22, -.325), (0, -.35), (-.22, -.325), (-.33, -.22), (-.37, -.07)],
          "short": [(.375, .0), (.33, -.20), (.24, -.31), (.10, -.27), (-.05, -.33), (-.22, -.27), (-.33, -.20), (-.375, .0)],
          "bob": [(.40, .36), (.36, .05), (.30, -.18), (.10, -.33), (-.06, -.35), (-.24, -.22), (-.35, .05), (-.40, .36)],
          "long": [(.42, .60), (.36, .10), (.29, -.18), (.08, -.36), (-.02, -.37), (-.24, -.22), (-.35, .10), (-.42, .60)],
          "bun": [(.375, -.02), (.33, -.20), (.18, -.34), (0, -.37), (-.18, -.34), (-.33, -.20), (-.375, -.02)]}.get(st)
    g = {"buzz": .0, "short": .045, "bun": .02}.get(st, .05)
    outer = [(-.385 - g, -.10), (-.36 - g, -.34), (-.20, -.51 - g), (0, -.535 - g), (.20, -.51 - g), (.36 + g, -.34), (.385 + g, -.10)]
    if st in ("bob", "long"):
        n = .36 if st == "bob" else .60
        outer = [(-.46, n)] + outer + [(.46, n)]
    shape(ctx, [X(*p) for p in outer + fr], lk.hair, ink, lt, hd * .07)
    if st != "buzz":
        for x in (-.24, -.12, .06, .2):
            line(ctx, [X(x * .5, -.50), X(x, -.44), X(x * 1.3, -.34)], ink * .5, hl, .6)
