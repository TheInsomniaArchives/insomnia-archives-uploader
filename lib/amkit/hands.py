"""Hands that are always built the right way round.

A hand is drawn from its wrist, along the direction of the forearm. You choose:
  pose  one of POSES
  side  "L" or "R": whose hand it is
  view  "back" or "palm": which face of the hand the viewer sees
The thumb side follows from side and view, so it cannot be drawn on the wrong edge.

Poses that hold something take prop=function(ctx, u). It is called between the
palm and the fingers, so the fingers really wrap around it. With view="palm" you
see the fingertips and the screen of a phone; with view="back" you see the knuckles. u is the hand length
in px. Inside the function the origin is the grip centre and:
  grip   the prop runs along the y axis, across the palm (rail, rung, handle, rope)
  tool   the prop points along +x, away from the wrist (torch, knife, pen, key);
         -y is the thumb side
  phone  the prop is a slab centred on the origin, long side along x
  plate  the prop sits on the fingers, its near edge at the origin, up is -y
"""
import math
from .core import shape, line, lerp, shade, INK, rot, tube_sides

FLAT = {            # spread (deg) per finger index..pinky, length scale, thumb angle
    "open": ((13, 3, -7, -18), 1.0, 52),
    "flat": ((3, 1, -1, -4), 1.0, 26),          # pressed on glass or a door
    "claw": ((20, 6, -9, -26), .84, 62),
    "relaxed": ((-3, -2, 0, 2), .84, 12),       # hanging, fingers bent a little forward
}
SIDE = {            # joint curls (deg) per finger index..pinky, thumb (angle, bend)
    "cupped": (((14, 20, 14), (20, 26, 16), (26, 32, 18), (32, 36, 20)), (20, 8)),
    "reach": (((-10, 6, 6), (-1, 9, 8), (9, 11, 9), (20, 14, 10)), (44, -12)),
    "point": (((-2, 3, 3), (72, 92, 50), (76, 94, 50), (80, 96, 50)), (16, 18)),
    "pinch": (((16, 46, 26), (30, 50, 28), (42, 54, 30), (52, 56, 30)), (24, -4)),
    "plate": (((-4, 2, 0), (-2, 3, 0), (0, 4, 0), (2, 5, 0)), (0, 0)),
}
HOLD = ("grip", "tool", "phone", "fist")
POSES = tuple(FLAT) + tuple(SIDE) + HOLD
FINGERS = ((.42, .115), (.47, .12), (.43, .115), (.33, .10))      # length, width


def thumb_sign(side, view):
    """Local y side of the thumb. Right hand, back to viewer, fingers up: thumb left."""
    return (-1 if side == "R" else 1) * (1 if view == "back" else -1)


def _finger(ctx, base, angles, length, width, skin, ink, light, u, nail=None):
    """One finger: three bones, knuckles slightly wider, rounded tip."""
    a, p, pts = 0, base, [base]
    for deg, part in zip(angles, (.44, .31, .25)):
        a += math.radians(deg)
        p = (p[0] + math.cos(a) * length * part, p[1] + math.sin(a) * length * part)
        pts.append(p)
    l, r = tube_sides(pts, (width, width * 1.03, width * .95, width * .72), .35, 3)
    tip = (p[0] + math.cos(a) * width * .34, p[1] + math.sin(a) * width * .34)
    S = lambda q: (q[0] * u, q[1] * u)
    shape(ctx, [S(q) for q in l] + [S(tip)] + [S(q) for q in r[::-1]], skin, ink,
          light, u * .03, boil=.6)
    if nail:
        n = nail * width * .5
        c = (p[0] - math.cos(a) * width * .12, p[1] - math.sin(a) * width * .12)
        nx, ny = -math.sin(a), math.cos(a)
        q = [(c[0] + math.cos(a) * dx + nx * dy, c[1] + math.sin(a) * dx + ny * dy)
             for dx, dy in ((-.02, -n * .5), (.04, -n * .5), (.055, 0), (.04, n * .5), (-.02, n * .5))]
        shape(ctx, [S(k) for k in q], shade(skin, 1.28), max(1, ink * .3), boil=0,
              ink_color=shade(skin, .5))


def _capsule(ctx, a, b, w, skin, ink, light, u, taper=.88, nail=False, ang=None):
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    r0, r1 = w / 2, w / 2 * taper
    loc = [(-r0 * .8, -r0 * .6), (0, -r0), (ln * .5, -(r0 + r1) / 2), (ln, -r1), (ln + r1 * .8, -r1 * .6),
           (ln + r1, 0), (ln + r1 * .8, r1 * .6), (ln, r1), (ln * .5, (r0 + r1) / 2), (0, r0),
           (-r0 * .8, r0 * .6), (-r0, 0)]
    P = lambda q: tuple(u * (o + v) for o, v in zip(a, rot(q, ang)))
    shape(ctx, [P(q) for q in loc], skin, ink, light, u * .028, boil=.5)
    if nail:
        q = [(ln - r1 * .5, -r1 * .52), (ln + r1 * .35, -r1 * .5), (ln + r1 * .72, 0),
             (ln + r1 * .35, r1 * .5), (ln - r1 * .5, r1 * .52)]
        shape(ctx, [P(k) for k in q], shade(skin, 1.28), max(1, ink * .3), boil=0,
              ink_color=shade(skin, .5))


def _palm(ctx, pts, skin, ink, light, u):
    """Palm left open at the wrist so it flows into the forearm."""
    P = [(x * u, y * u) for x, y in pts]
    shape(ctx, P, skin, 0, light, u * .05)
    line(ctx, P, ink)


def draw_hand(ctx, wrist, angle, size, pose="relaxed", side="R", view=None,
              skin=(.86, .66, .52), ink=4, light=None, prop=None, curl=None, prop_r=.10):
    """Draw a hand. angle: direction the fingers point, in radians. size: wrist to
    middle fingertip in px (about 0.75 of the head height). curl: +1 or -1 picks the
    way the palm faces for side-on poses; by default it follows side and view.
    prop_r: half thickness of the held prop, as a share of the hand length."""
    if pose not in POSES:
        raise ValueError(f"unknown hand pose {pose!r}; use one of {POSES}")
    view = view or "back"
    s = thumb_sign(side, view)
    c = curl if curl is not None else s
    u = size
    if light:                                   # turn the light into the hand's frame
        from .core import Light
        lx, ly = rot((light.x, light.y), -angle)
        light = Light(lx, ly, light.shadow)     # no rim: it would draw across the knuckles
    ctx.save()
    ctx.translate(*wrist)
    ctx.rotate(angle)
    kw = dict(skin=skin, ink=ink, light=light, u=u)
    crease = shade(skin, .55)
    nails = 1 if view == "back" else None

    def put_prop(ox, oy, flip=1):
        if prop:
            ctx.save()
            ctx.translate(ox * u, oy * u)
            ctx.scale(1, flip)
            prop(ctx, u)
            ctx.restore()

    if pose in FLAT:
        spread, scale, th = FLAT[pose]
        ys = (.165, .056, -.056, -.16)
        for i in (3, 2, 1, 0):
            L, w = FINGERS[i]
            bow = {"claw": (0, 14 * (1 if i < 2 else -1) * s, 0),
                   "relaxed": (0, s * (9 + 2 * i), s * 12)}.get(pose, (0, 0, 0))
            _finger(ctx, (.47 - abs(i - 1) * .012, s * ys[i]), (s * spread[i], *bow[1:]),
                    L * scale, w, nail=nails, **kw)
        _finger(ctx, (.13, s * .15), (s * th, -s * 14, -s * 6), .40 * scale, .125, nail=nails, **kw)
        _palm(ctx, [(-.06, s * .125), (.05, s * .145), (.18, s * .215), (.34, s * .225), (.47, s * .215),
                    (.505, s * .10), (.505, -s * .06), (.45, -s * .20), (.25, -s * .205), (.05, -s * .135),
                    (-.06, -s * .125)], skin, 0, light, u)
        for sg, pts in ((1, ((-.06, .125), (.04, .14), (.10, .165))),
                        (1, ((.31, .235), (.40, .228), (.47, .225))),
                        (-1, ((-.06, .125), (.05, .135), (.25, .205), (.44, .21)))):
            line(ctx, [(x * u, sg * s * y * u) for x, y in pts], ink)
        if view == "back":
            for y in ys:
                line(ctx, [(.30 * u, s * y * .8 * u), (.43 * u, s * y * .98 * u)], ink * .45, crease, .5)
        else:
            line(ctx, [(.42 * u, s * .2 * u), (.33 * u, s * .02 * u), (.38 * u, -s * .19 * u)], ink * .5, crease, .7)
            line(ctx, [(.40 * u, s * .2 * u), (.22 * u, s * .06 * u), (.05 * u, s * .05 * u)], ink * .5, crease, .7)

    elif pose in SIDE:
        curls, (ta, tb) = SIDE[pose]
        order = (3, 2, 1, 0)                    # index finger nearest the viewer
        for i in order:
            L, w = FINGERS[i]
            _finger(ctx, (.46 - .012 * i, c * (.035 * i - .06)), tuple(c * a for a in curls[i]),
                    L, w, **kw)
        _palm(ctx, [(-.06, -c * .115), (.10, -c * .13), (.30, -c * .15), (.45, -c * .135), (.50, -c * .06),
                    (.49, c * .05), (.42, c * .135), (.24, c * .155), (.08, c * .125), (-.06, c * .115)],
              skin, 0, light, u)
        line(ctx, [(x * u, -c * y * u) for x, y in ((-.06, .115), (.10, .13), (.30, .15), (.45, .125))], ink)
        line(ctx, [(x * u, c * y * u) for x, y in ((-.06, .115), (.08, .125), (.24, .155), (.40, .14))], ink)
        if pose == "plate":
            put_prop(.44, -c * .10, c)
            _finger(ctx, (.16, -c * .04), (-c * 20, c * 10, c * 8), .40, .125, **kw)
        else:
            _finger(ctx, (.12, c * .03), (c * ta, c * tb, c * tb * .5), .40, .13, **kw)
            line(ctx, [(.10 * u, -c * .02 * u), (.17 * u, -c * .035 * u)], ink * .5, crease, .6)
        if pose == "pinch":
            put_prop(.60, c * .27, c)

    elif pose in ("grip", "fist"):
        r = prop_r if pose == "grip" else .07
        bx = .40
        if view == "palm":                      # fingertips towards the viewer
            _palm(ctx, [(-.06, s * .12), (.08, s * .15), (.26, s * .235), (bx + r + .06, s * .22),
                        (bx + r + .10, 0), (bx + r + .05, -s * .21), (.24, -s * .225), (.06, -s * .14),
                        (-.06, -s * .12)], skin, ink, light, u)
            if pose == "grip":
                put_prop(bx, 0)
            for i in (3, 2, 1, 0):              # knuckles on the far side, tips tucked back
                y = s * (.165 - .112 * i)
                _capsule(ctx, (bx + r + .055, y), (bx - r - .01 + .012 * i, y * .98),
                         FINGERS[i][1] * 1.08, nail=pose == "grip", **kw)
            _capsule(ctx, (.10, s * .15), (bx - r * .1, s * .245 if pose == "grip" else s * .10), .13,
                     nail=pose == "grip", **kw)
        else:                                   # back of the hand towards the viewer
            _capsule(ctx, (.12, s * .13), (bx - .05, s * .27), .125, **kw)
            if pose == "grip":
                put_prop(bx, 0)
            for i in (3, 2, 1, 0):
                y = s * (.165 - .112 * i)
                _capsule(ctx, (bx - .10, y * .96), (bx + r + .075 - .012 * abs(i - 1), y),
                         FINGERS[i][1] * 1.08, taper=1, **kw)
            _palm(ctx, [(-.06, s * .125), (.08, s * .15), (.24, s * .22), (bx - .05, s * .215),
                        (bx - .03, 0), (bx - .05, -s * .215), (.22, -s * .20), (.06, -s * .135),
                        (-.06, -s * .125)], skin, 0, light, u)
            line(ctx, [(x * u, s * y * u) for x, y in ((-.06, .125), (.06, .145), (.13, .18))], ink)
            line(ctx, [(x * u, -s * y * u) for x, y in ((-.06, .125), (.06, .135), (.22, .20), (.33, .22))], ink)
            for i in range(4):
                y = s * (.165 - .112 * i)
                line(ctx, [(.335 * u, (y - .03) * u), (.352 * u, y * u), (.335 * u, (y + .03) * u)],
                     ink * .5, crease, .7)

    elif pose == "tool":
        r = prop_r
        pts = [(-.06, s * .12), (.10, s * .15), (.36, s * (r + .09)), (.58, s * (r + .05)),
               (.64, 0), (.58, -s * (r + .10)), (.30, -s * (r + .13)), (.08, -s * .15), (-.06, -s * .12)]
        if view == "palm":
            _palm(ctx, pts, skin, ink, light, u)
            put_prop(.34, 0, -s)
            for i in (3, 2, 1, 0):
                x = .545 - .108 * i
                _capsule(ctx, (x, -s * (r + .065)), (x - .012, s * (r * .35)), FINGERS[i][1] * 1.06, nail=True, **kw)
            _capsule(ctx, (.10, s * .11), (.47, s * (r + .055)), .125, nail=True, **kw)
        else:                                   # prop passes behind the back of the hand
            _capsule(ctx, (.10, s * .10), (.56, s * (r + .045)), .125, **kw)
            put_prop(.34, 0, -s)
            _palm(ctx, [(-.06, s * .12), (.10, s * .14), (.30, s * (r + .045)), (.52, s * (r + .02)),
                        (.60, -s * .02), (.56, -s * r), (.30, -s * (r + .08)), (.08, -s * .14),
                        (-.06, -s * .12)], skin, ink, light, u)
            for i in (3, 2, 1, 0):
                x = .545 - .108 * i
                _capsule(ctx, (x - .01, -s * .015), (x + .01, -s * (r + .07)), FINGERS[i][1] * 1.06, taper=1, **kw)

    elif pose == "phone":
        r = prop_r if prop_r > .15 else .27
        pts = [(-.06, s * .125), (.08, s * .17), (.22, s * (r + .05)), (.45, s * (r + .02)), (.62, 0),
               (.50, -s * (r - .02)), (.22, -s * (r - .04)), (.05, -s * .14), (-.06, -s * .125)]
        if view == "palm":                      # screen towards the viewer
            _palm(ctx, pts, skin, ink, light, u)
            put_prop(.52, 0)
            for i in (3, 2, 1, 0):              # fingertips come round the far edge
                x = .60 - .125 * i
                _capsule(ctx, (x, -s * (r + .035)), (x + .008, -s * (r - .075)), FINGERS[i][1], nail=True, **kw)
            _capsule(ctx, (.13, s * (r + .02)), (.46, s * (r - .10)), .135, nail=True, **kw)
        else:                                   # back of the phone towards the viewer
            _capsule(ctx, (.13, s * r), (.46, s * (r + .03)), .135, **kw)
            put_prop(.52, 0)
            for i in (3, 2, 1, 0):
                x = .60 - .125 * i
                _capsule(ctx, (x - .06, s * .06), (x + .03, -s * (r - .02)), FINGERS[i][1] * 1.05, **kw)
            _palm(ctx, [(-.06, s * .125), (.08, s * .16), (.24, s * (r - .02)), (.46, s * (r - .06)),
                        (.60, s * .10), (.56, 0), (.34, -s * .03), (.16, -s * .10), (.06, -s * .13),
                        (-.06, -s * .125)], skin, ink, light, u)
    ctx.restore()


def sheet_label(pose, side, view):
    return f"{pose} {side} {view}"


def draw_mitten(ctx, wrist, angle, size, side="R", view=None, color=(.70, .12, .12), stripe=None,
                ink=4, light=None, prop=None, grip=False, torn=False, skin=(.86, .66, .52), prop_r=.10):
    """A knitted mitten instead of a hand (winter scenes). Same frame as draw_hand: angle is the way
    the fingers point, size the wrist-to-fingertip length. stripe: colour of a band across the back.
    grip: the mitten curls round prop (drawn between the palm and the curled flap, as in draw_hand).
    torn: a hole at the tip with a bare fingertip poking out."""
    view = view or "back"
    s = thumb_sign(side, view)
    u = size
    if light:
        from .core import Light
        lx, ly = rot((light.x, light.y), -angle)
        light = Light(lx, ly, light.shadow)
    ctx.save()
    ctx.translate(*wrist)
    ctx.rotate(angle)
    P = lambda pts: [(x * u, s * y * u) for x, y in pts]
    rib = shade(color, .72)
    thumb = lambda: _capsule(ctx, (.18, s * .15), (.44 if not grip else .36, s * (.33 if not grip else .27)), .16,
                             color, ink, light, u, taper=.95)
    if view == "palm" or grip:
        thumb()
    if grip:
        shape(ctx, P([(.08, -.21), (.30, -.23), (.46, -.20), (.50, 0), (.46, .20), (.30, .22), (.08, .21)]), color, ink, light, u * .05)
        if prop:
            ctx.save(); ctx.translate(.40 * u, 0); prop(ctx, u); ctx.restore()
        flap = P([(.30, -.24), (.50, -.25), (.62, -.16), (.65, 0), (.62, .15), (.50, .23), (.32, .22), (.36, 0)])
        shape(ctx, flap, color, ink, light, u * .05)
        line(ctx, P([(.52, -.20), (.57, 0), (.52, .18)]), ink * .5, rib, .8)
    else:
        body = P([(.08, -.21), (.40, -.235), (.70, -.215), (.87, -.14), (.93, 0), (.87, .13), (.70, .20), (.40, .215), (.10, .20)])
        shape(ctx, body, color, ink, light, u * .05)
        if stripe:
            shape(ctx, P([(.24, -.232), (.33, -.235), (.33, .214), (.24, .21)]), stripe, 0, smooth=False)
        for k in range(6):                       # knit texture: soft vertical rows
            y = -.15 + .06 * k
            line(ctx, P([(.38, y), (.62, y * 1.03), (.80, y * .9)]), ink * .3, shade(color, .82), .55)
        if torn:
            shape(ctx, P([(.80, -.11), (.90, -.12), (.94, -.03), (.90, .04), (.80, .03), (.78, -.04)]), shade(color, .45), ink * .6, boil=.4)
            _capsule(ctx, (.80, -.04 * s), (.99, -.05 * s), .10, skin, ink * .8, light, u, nail=True)
            for q in (-.12, .04):
                line(ctx, P([(.79, q), (.75, q + .03 * (1 if q > 0 else -1))]), ink * .5, shade(color, .5), .9)
        if view != "palm":
            thumb()
    cuff = P([(-.07, -.225), (.14, -.23), (.14, .23), (-.07, .225)])
    shape(ctx, cuff, rib, ink, light, u * .04, smooth=False)
    for k in range(5):
        y = -.17 + .085 * k
        line(ctx, P([(-.05, y), (.12, y)]), ink * .4, shade(rib, .7), .7)
    ctx.restore()


def insert_arm(ctx, root, wrist, size, pose="flat", view="back", sleeve=(.60, .45, .28), skin=(.86, .66, .52), light=None,
               prop=None, hand_angle=None, width=None, curl=None, prop_r=.10, ink=4):
    """Close insert: a sleeved forearm entering from off-frame (root, put it past the frame edge) to the
    wrist, with a cuff and a real hand. For a hand slapping down on a desk or writing in a margin,
    where drawing the whole figure is wasted. hand_angle: finger direction in radians (default: along the arm)."""
    ang = math.atan2(wrist[1] - root[1], wrist[0] - root[0])
    ha = ang if hand_angle is None else hand_angle
    wd = width or size * .62
    e = (math.cos(ang), math.sin(ang))
    n = (-e[1], e[0])
    w0, w1 = wd * 1.25, wd * .92
    end = (wrist[0] - e[0] * size * .06, wrist[1] - e[1] * size * .06)
    draw_hand(ctx, wrist, ha, size, pose, "R", view, skin, ink, light, prop, curl, prop_r)
    pts = [(root[0] + n[0] * w0 / 2, root[1] + n[1] * w0 / 2), (end[0] + n[0] * w1 / 2, end[1] + n[1] * w1 / 2),
           (end[0] - n[0] * w1 / 2, end[1] - n[1] * w1 / 2), (root[0] - n[0] * w0 / 2, root[1] - n[1] * w0 / 2)]
    shape(ctx, pts, sleeve, ink, light, wd * .18, smooth=False)
    m = size * .16
    cuff = [pts[1], pts[2], (pts[2][0] - e[0] * m, pts[2][1] - e[1] * m), (pts[1][0] - e[0] * m, pts[1][1] - e[1] * m)]
    shape(ctx, cuff, shade(sleeve, .8), ink * .9, smooth=False)
