"""Heads and faces: expression presets, mouth shapes, blinking, breathing.

draw_head works for any yaw and turns without a jump: a front view up to 22 degrees,
then turn.py blends through three-quarter and profile to the back of the head.
"""
import math
from dataclasses import dataclass, replace, fields
from . import turn
from .core import shape, line, lerp, clamp, shade, mix, rot, ease, ellipse_pts, wobble, path, rnd, Light, INK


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
def draw_head(ctx, c, hd, yaw, look, e, lt, ink, roll=0, tilt=0, sway=(0, 0), fall=0.0):
    """c is the head centre, hd the head height (chin to crown) in px. sway: see Figure.flow.
    fall 0..1: long hair and bobs hang towards the floor instead of turning with the head (a bow, a stoop, lying down)."""
    ctx.save()
    ctx.translate(*c)
    ctx.rotate(roll)
    if lt:
        x, y = rot((lt.x, lt.y), -roll)
        lt = Light(x, y, lt.shadow, lt.rim)
    a = abs(yaw)
    if a > turn.START:
        if yaw < 0:                             # drawn facing right, then mirrored
            ctx.scale(-1, 1)
            if lt:
                lt = Light(-lt.x, lt.y, lt.shadow, lt.rim)
            e = replace(e, gaze=(-e.gaze[0], e.gaze[1]))
            sway = (-sway[0], -sway[1])
        side = clamp((a - turn.START) / (turn.SIDE_AT - turn.START)) * clamp((180 - a) / 90)
        tl_ = math.radians(tilt) * side
        if fall and look.hair_style in ("long", "bob"):
            g = (roll - tl_) if yaw < 0 else -(roll + tl_)
            sway = (sway[0], sway[1], g * fall)
        ctx.rotate(tl_)
        turn.draw_turned(ctx, hd, a, look, e, lt, ink, tilt / 45, sway)
    else:
        if fall and look.hair_style in ("long", "bob"):
            sway = (sway[0], sway[1], -roll * fall)
        _front(ctx, hd, yaw / 58, look, e, lt, ink, tilt / 45, sway)
    ctx.restore()


def _front(ctx, hd, q, lk, e, lt, ink, tl, sway):
    sk = lk.skin
    P = lambda x, y: (x * hd, y * hd)
    jaw = e.open * .055
    # turned head: near cheek fuller, features slide and the far side narrows
    fx = lambda x, y=0: q * .155 * math.cos(y * 1.6) + x * (1 - .22 * q * (1 if x * q > 0 else -.35) * abs(1))
    dy = tl * .10
    hair_back(ctx, hd, q, lk, lt, ink, sway)
    # ears
    for sg in (-1, 1):
        if lk.hair_style in ("bob", "long", "hood"):
            continue
        ex = sg * .375 - q * (.20 if sg * q > 0 else .10)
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
    if lk.liner:
        for sg in (-1, 1):
            far = 1 - .22 * max(0, sg * q)
            ex = fx(sg * .165) + sg * .092 * far
            line(ctx, [P(ex - sg * .01, eye_y + .004), P(ex + sg * .045, eye_y - .035)], ink * 1.0)
    if lk.mole:
        mx_, my_ = lk.mole
        ctx.save()
        ctx.arc(*P(fx(mx_), my_ + dy), hd * .013, 0, 7)
        ctx.set_source_rgb(*shade(sk, .3))
        ctx.fill()
        ctx.restore()
    # nose
    nx, ny = q * .215, .135 + dy * 1.4
    side = -1 if q >= 0 else 1
    line(ctx, [P(nx * .75 + side * -.035, .0 + dy), P(nx + side * -.05, ny - .03), P(nx + side * -.045, ny + .012), P(nx, ny + .022), P(nx + side * .035, ny + .008)],
         ink * .8, shade(sk, .38))
    # mouth
    mx, my = q * .19, .285 + dy * .8
    _mouth(ctx, P, mx, my, 1 - .15 * abs(q), e, ink, sk, lk.beard is not None, lk.lips)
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
    hair_front(ctx, hd, q, lk, lt, ink, sway)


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


def _mouth(ctx, P, mx, my, sq, e, ink, sk, beard, lips=None):
    w = (.115 + .05 * e.wide) * sq
    cy = -e.corner * .06
    lip = shade(mix(sk, (.62, .25, .25), .45), .85)
    if lips:                                                    # painted lips under the mouth line
        o = .035 + e.open * .125 if e.open >= .05 else 0
        shape(ctx, [P(mx - w * 1.02, my + cy), P(mx - w * .5, my - .03 - o * .34), P(mx, my - .02 - o * .3), P(mx + w * .5, my - .03 - o * .34),
                    P(mx + w * 1.02, my + cy), P(mx + w * .55, my + .03 + o * .75), P(mx, my + .035 + o * .95), P(mx - w * .55, my + .03 + o * .75)], lips, 0, boil=.4)
        lip = lips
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


def hair_back(ctx, hd, q, lk, lt, ink, sway):
    P = lambda x, y: (x * hd, y * hd)
    st = lk.hair_style
    if st in ("long", "bob"):
        n = 1.0 if st == "long" else .40
        shape(ctx, [P(x - q * .05, y) for x, y in turn.hang([(-.42, -.20), (-.32, -.50), (0, -.57), (.32, -.50), (.42, -.20), (.45, .15), (.42, n), (.20, n + .02), (0, .2), (-.20, n + .02), (-.42, n), (-.45, .15)], sway)],
              shade(lk.hair, .75), ink, lt, hd * .06)
    elif st == "bun":
        shape(ctx, ellipse_pts(-q * .12 * hd, -.58 * hd, .17 * hd, .14 * hd), lk.hair, ink, lt, hd * .05)


def hair_front(ctx, hd, q, lk, lt, ink, sway):
    st = lk.hair_style
    if st == "bald":
        return
    X = lambda x, y: ((x + q * (.05 if y > -.38 else 0)) * hd, y * hd)
    outer, inner = turn.front_hair(st)
    shape(ctx, [X(*p) for p in turn.hang(outer + inner, sway if st in ("bob", "long") else (0, 0))], lk.top if st == "hood" else lk.hair, ink, lt, hd * {"hood": .06, "cap": .08}.get(st, .07))
    if st == "cap":
        shape(ctx, [X(*p) for p in ((-.29, -.24), (0, -.30), (.29, -.24), (.34, -.16), (0, -.12), (-.34, -.16))], shade(lk.hair, .78), ink, lt, hd * .02)
    if st not in ("buzz", "hood", "cap"):
        for x in (-.24, -.12, .06, .2):
            line(ctx, [X(x * .5, -.50), X(x, -.44), X(x * 1.3, -.34)], ink * .5, shade(lk.hair, 1.25), .6)
    if st == "ponytail":                                        # loose strands framing the face
        for sg in (-1, 1):
            pts = [X(sg * .30, -.36), X(sg * .37, -.18), X(sg * .375, .05), X(sg * .35, .26)]
            pts = [(x + sway[0] * hd * .3 * i / 3, y) for i, (x, y) in enumerate(pts)]
            line(ctx, pts, hd * .035, INK)
            line(ctx, pts, hd * .022, lk.hair)
