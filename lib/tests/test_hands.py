from _common import *
from amkit.hands import *

def bar(ctx, u):
    shape(ctx, [(-.09*u, -.75*u), (.09*u, -.75*u), (.09*u, .75*u), (-.09*u, .75*u)], (.55, .42, .3), 4, smooth=False)
def torch(ctx, u):
    shape(ctx, [(-.3*u, -.09*u), (.55*u, -.09*u), (.62*u, -.16*u), (.85*u, -.16*u), (.85*u, .16*u), (.62*u, .16*u), (.55*u, .09*u), (-.3*u, .09*u)], (.3, .32, .38), 4, smooth=False)
def phone(ctx, u):
    shape(ctx, [(-.5*u, -.27*u), (.6*u, -.27*u), (.6*u, .27*u), (-.5*u, .27*u)], (.1, .11, .16), 4, smooth=False)
def plate(ctx, u):
    shape(ctx, [(-.12*u, -.06*u), (1.1*u, -.06*u), (.9*u, .03*u), (.1*u, .03*u)], (.85, .85, .82), 4, smooth=False)
def pin(ctx, u):
    line(ctx, [(-.05*u, -.1*u), (.45*u, .3*u)], 5, (.8, .8, .85))

if __name__ == "__main__":
    PR = dict(grip=bar, tool=torch, phone=phone, plate=plate, pinch=pin)
    s, c = surface(1760, 1500); c.set_source_rgb(.2, .22, .28); c.paint()
    items = [(p, "R", v) for p in POSES for v in ("back", "palm")]
    lt = Light()
    for i, (p, sd, v) in enumerate(items):
        x, y = 110 + (i % 8) * 220, 260 + (i // 8) * 360
        arm = [(x, y + 110), (x, y - 2)]
        l, r = tube_sides([arm[0], arm[1]], (62, 46))
        shape(c, l + r[::-1], (.86, .66, .52), 0, lt, 8, smooth=False); line(c, l, 4); line(c, r, 4)
        draw_hand(c, (x, y), -math.pi/2, 185, p, sd, v, light=lt, prop=PR.get(p), prop_r=.27 if p == "phone" else .09)
        text(c, sheet_label(p, sd, v), x - 90, y + 140, 20)
    save(s, "hands.jpg")
