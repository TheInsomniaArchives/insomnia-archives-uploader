"""CastShadow: long floor shadows from a low light, for a standing and a running figure."""
from _common import *
from amkit.rig import *
from amkit.gait import Run, stand
from amkit.fx import CastShadow
from test_rig import CAST

if __name__ == "__main__":
    s, c = surface(); c.set_source_rgb(.55, .2, .15); c.paint()
    c.set_source_rgb(.12, .12, .16); c.rectangle(0, 0, W, 700); c.fill()
    sh = CastShadow()
    a = stand(Pose(x=330, ground=1150, height=700, yaw=20)); fa = Figure(CAST[0], "stand")
    b = Run(700).apply(Pose(ground=1250, height=700, yaw=90), 760); fb = Figure(CAST[1], "run")
    sh.figure(fa, a, (260, 620)); sh.figure(fb, b, (300, 560))
    sh.shapes(lambda q: (q.set_source_rgb(0, 0, 0), q.rectangle(80, 1700, 300, 30), q.fill()))
    sh.apply(c, .85)
    fa.draw(c, a); fb.draw(c, b)
    assert sh.a.max() > .9, "no shadow drawn"
    # the shadow must start at the feet: dark pixels just below each figure's ground line
    assert sh.a[1160 // 4: 1200 // 4, 300 // 4: 420 // 4].max() > .5, "shadow detached from the feet"
    save(s, "shadow.jpg"); print("shadow ok")
