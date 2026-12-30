"""Prone figures: reaching, arms spread, mittens and bare hands, gripping a rope, facing left."""
from _common import *
from amkit.lying import prone
from amkit.rig import Look
from amkit.face import PRESETS
from amkit import fx

def rope(ctx, u):
    shape(ctx, [(-.06*u, -.5*u), (.06*u, -.5*u), (.06*u, .5*u), (-.06*u, .5*u)], (.8, .16, .12), 3, smooth=False)

if __name__ == "__main__":
    s, c = surface(1400, 1300); c.set_source_rgb(.62, .64, .74); c.paint()
    a = Look(skin=(.74, .54, .42), hair_style="hood", top=(.40, .20, .34), top_style="coat", legs=(.16, .17, .22))
    b = Look(skin=(.92, .76, .66), hair=(.6, .3, .14), top=(.16, .34, .70), top_style="jacket")
    rows = [(a, dict(reach=.8, mitten=((.74, .12, .12), (.96, .94, .9)), far_mitten=((.52, .54, .57), None), grip=rope), "reach, mittens, rope"),
            (b, dict(reach=.7, spread=.3, head_lift=.6), "bare hands, head up"),
            (a, dict(reach=.5, crawl=.25, head_lift=0), "crawl, head down")]
    for i, (lk, kw, lab) in enumerate(rows):
        y = 330 + i * 380
        line(c, [(0, y), (1400, y)], 3, (.4, .42, .5))
        fx.contact_shadow(c, 700, y + 4, 520, .5)
        prone(c, lk, 1000, y, 120, 1.0, PRESETS["afraid"], **kw)
        text(c, lab, 30, y + 60, 22)
    save(s, "lying.jpg")
