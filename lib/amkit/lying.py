"""Figures lying down: prone (flat on the front, side view). Use for crawling on thin ice, reaching
into a hole or under furniture, sliding on the belly. Draw a contact shadow under it first."""
import math
from .core import shape, line, lerp, clamp, shade, tube_sides, Light, INK
from .rig import ik
from .face import draw_head, breathing
from .hands import draw_mitten, draw_hand


def prone(c, look, hx, iy, hd, t, expr, reach=0.0, spread=0.0, lt=None, ink=None, grip=None, head_lift=0.3,
          far_reach=None, crawl=0.0, mitten=None, far_mitten=None):
    """A person lying flat on their front, seen from the side, head to screen right, chin lifted to look ahead
    (crawling on ice, reaching into a hole, hiding under a bed). Mirror with ctx.scale(-1, 1) to face left.
    iy: ground line, hd: head height in px. reach 0..1 slides the near arm forward along the ground;
    spread 0..1 swings the far arm out wide; crawl animates the legs. mitten / far_mitten: (colour, stripe)
    or None for bare hands; grip: a prop fn curled in the near hand or mitten."""
    lt = lt or Light()
    ink = ink or clamp(hd * .032, 2.2, 8)
    col, dk = look.top, shade(look.top, .7)
    lift = head_lift
    breath = breathing(t, fear=.8)
    shx, shy = hx - .8 * hd, iy - .62 * hd - lift * .1 * hd
    hipx, hipy = hx - 3.1 * hd, iy - .48 * hd
    # far leg and far arm (behind the body)
    kx = hipx - 1.6 * hd
    for side, dx, dk2 in (("far", -.15 * hd, .72), ("near", 0, 1.0)):
        bend = .35 + .2 * math.sin(crawl * 6.28 + (0 if side == "far" else 3.1))
        knee = (kx + dx, iy - .26 * hd - bend * .12 * hd)
        ankle = (hipx - 3.3 * hd + dx, iy - .2 * hd - bend * .5 * hd)
        l, r = tube_sides([(hipx, hipy), knee, ankle], (.62 * hd, .5 * hd, .36 * hd))
        shape(c, l + r[::-1], shade(look.legs, dk2), ink, lt, hd * .06, smooth=False)
        boot = [(ankle[0] + .18 * hd, ankle[1] - .2 * hd), (ankle[0] - .1 * hd, ankle[1] - .24 * hd),
                (ankle[0] - .32 * hd, ankle[1] - .02 * hd), (ankle[0] - .30 * hd, ankle[1] + .18 * hd), (ankle[0] + .16 * hd, ankle[1] + .2 * hd)]
        shape(c, boot, shade(look.shoes, dk2), ink, lt, hd * .04)
        if side == "far":
            # far arm: out wide / forward (foreshortened)
            fr = far_reach if far_reach is not None else spread
            wr = (shx + .4 * hd + fr * 1.1 * hd, iy - .12 * hd)
            el = (lerp(shx - .3 * hd, shx + .25 * hd, fr), iy - .22 * hd)
            l2, r2 = tube_sides([(shx - .1 * hd, shy + .05 * hd), el, wr], (.48 * hd, .42 * hd, .36 * hd))
            shape(c, l2 + r2[::-1], dk, ink, lt, hd * .05, smooth=False)
            if far_mitten:
                draw_mitten(c, wr, 0.05, .78 * hd, "L", "back", shade(far_mitten[0], .8), far_mitten[1], ink, lt)
            else:
                draw_hand(c, wr, 0.05, .78 * hd, "flat", "L", "back", shade(look.skin, .85), ink, lt)
    # parka body
    bx = [(shx + .45 * hd, shy - .05 * hd), (shx - .2 * hd, shy - .42 * hd - breath * .04 * hd), (hipx + .5 * hd, hipy - .48 * hd),
          (hipx - .55 * hd, hipy - .4 * hd), (hipx - .8 * hd, iy - .08 * hd), (hipx, iy + .02 * hd), (shx, iy + .02 * hd),
          (shx + .65 * hd, iy - .1 * hd)]
    shape(c, bx, col, ink, lt, hd * .12)
    for k in range(3):                         # quilting seams
        xx = lerp(hipx, shx, (k + 1) / 4)
        line(c, [(xx, hipy - .38 * hd + k * .02 * hd), (xx + .05 * hd, iy - .05 * hd)], ink * .5, shade(col, .65), .7)
    # head (hood up), chin lifted to look ahead
    hc = (hx, iy - 1.0 * hd - lift * .2 * hd)
    nk = tube_sides([(hx - .55 * hd, iy - .5 * hd), (hx - .12 * hd, hc[1] + .3 * hd)], (.42 * hd, .34 * hd))
    shape(c, nk[0] + nk[1][::-1], shade(look.skin, .85), ink, smooth=False)
    draw_head(c, hc, hd, 90, look, expr, lt, ink, roll=-.1 - .2 * lift)
    # near arm: right sleeve, red mitten, lying along the ice below the chin
    wr = (hx + (.1 + 2.0 * reach) * hd, iy - .13 * hd)
    shp = (shx - .1 * hd, shy + .36 * hd)
    el, wr2, _ = ik(shp, wr, 1.38 * hd, 1.22 * hd, 1)
    el = (el[0], min(el[1], iy - .2 * hd))
    l3, r3 = tube_sides([shp, el, wr2], (.50 * hd, .42 * hd, .36 * hd))
    shape(c, l3 + r3[::-1], col, ink, lt, hd * .08, smooth=False)
    ang = math.atan2(wr2[1] - el[1], wr2[0] - el[0])
    if mitten:
        draw_mitten(c, wr2, ang, .8 * hd, "R", "back", mitten[0], mitten[1], ink, lt, prop=grip, grip=grip is not None)
    else:
        draw_hand(c, wr2, ang, .8 * hd, "grip" if grip else "flat", "R", "back", look.skin, ink, lt, grip)
    return dict(head=hc, wrist=wr2, hd=hd)
