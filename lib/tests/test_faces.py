from _common import *
from amkit.rig import *
from amkit.face import *
from test_rig import CAST

if __name__ == "__main__":
    s, c = surface(2000, 1700); c.set_source_rgb(.2, .22, .28); c.paint()
    lt = Light(-.7, -.7, .6, rim=None)
    for i, (n, e) in enumerate(PRESETS.items()):
        x, y = 145 + (i % 7) * 285, 40 + (i // 7) * 420
        c.save(); c.rectangle(x - 138, y, 276, 390); c.clip()
        Figure(CAST[i % 6]).draw(c, Pose(x=x, ground=y + 1600, height=1560, yaw=(0, 25, -35, 90)[i % 4] if i % 5 else 0, expr=e), lt)
        c.restore(); text(c, n, x - 130, y + 412, 24)
    for i, (n, (o, w, t)) in enumerate(VISEMES.items()):
        x, y = 100 + (i % 10) * 200, 880
        c.save(); c.rectangle(x - 95, y, 190, 300); c.clip()
        Figure(CAST[1]).draw(c, Pose(x=x, ground=y + 1330, height=1290, expr=Expr(open=o, wide=w, teeth=t)), lt); c.restore(); text(c, n, x - 20, y + 325)
    for i, yw in enumerate((-90, -50, -25, 0, 25, 50, 90, 150)):
        x, y = 125 + i * 245, 1240
        c.save(); c.rectangle(x - 118, y, 236, 420); c.clip()
        Figure(CAST[(0, 4)[i % 2]]).draw(c, Pose(x=x, ground=y + 1600, height=1560, yaw=yw), lt); c.restore(); text(c, f"yaw {yw}", x - 40, y + 445)
    save(s, "faces.jpg")
