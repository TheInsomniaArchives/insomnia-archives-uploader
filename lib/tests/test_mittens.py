"""Mittens instead of hands: open, gripping a rope ring, striped, torn; on a figure via Arm(mitten=...)."""
from _common import *
from amkit.hands import draw_mitten, sheet_label
from amkit.rig import Figure, Look, Pose, Arm
from amkit.gait import stand

def rope(ctx, u):
    shape(ctx, [(-.08*u, -.8*u), (.08*u, -.8*u), (.08*u, .8*u), (-.08*u, .8*u)], (.85, .2, .15), 4, smooth=False)

if __name__ == "__main__":
    s, c = surface(1760, 1200); c.set_source_rgb(.2, .22, .28); c.paint()
    lt = Light()
    red, grey = ((.72, .12, .12), (.95, .93, .9)), (.55, .56, .58)
    items = [(v, g, t, col, sd) for (v, g, t, col) in (("back", False, False, red), ("palm", False, False, red), ("back", True, False, red),
             ("palm", True, False, red), ("back", False, True, grey), ("palm", False, True, grey)) for sd in ("R",)]
    items += [("back", False, False, red, "L"), ("back", True, False, grey, "L")]
    for i, (v, g, t, col, sd) in enumerate(items):
        x, y = 110 + i * 210, 300
        l, r = tube_sides([(x, y + 110), (x, y - 2)], (70, 56))
        shape(c, l + r[::-1], (.2, .3, .45), 0, lt, 8, smooth=False); line(c, l, 4); line(c, r, 4)
        cc, st = col if isinstance(col[0], tuple) else (col, None)
        draw_mitten(c, (x, y), -math.pi / 2, 185, sd, v, cc, st, light=lt, prop=rope if g else None, grip=g, torn=t)
        text(c, f"{sd} {v}{' grip' if g else ''}{' torn' if t else ''}", x - 80, y + 150, 18)
    kid = Look(skin=(.92, .76, .66), hair=(.62, .30, .14), top=(.16, .22, .40), top_style="coat", build=.85)
    for j, (x, yaw) in enumerate(((300, 0), (800, 60), (1300, -90))):
        p = stand(Pose(x=x, ground=1150, height=560, yaw=yaw))
        p.R = Arm(target=(x + 120, 800), pose="relaxed", mitten=red)
        p.L = Arm(mitten=grey, torn=True)
        Figure(kid).draw(c, p, lt)
    save(s, "mittens.jpg")
