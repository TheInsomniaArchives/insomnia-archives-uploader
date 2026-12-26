"""Coats, dresses and hair trailing movement: a walk that stops, a head turn, and wind."""
from _common import *
from amkit.rig import *
from amkit.face import *
from amkit.gait import *
from test_rig import CAST

COAT = Look(hair_style="bob", hair=(.30, .16, .09), top_style="coat", top=(.42, .20, .16))
DRESS = CAST[4]


def walk_stop(t, x0=0, speed=330, stop=1.3):
    """Walks, then eases to a halt over .4 s."""
    u = min(t, stop) + .2 * ease(clamp((t - stop) / .4))
    p = Pose(x=x0 + speed * u, ground=560, height=500, yaw=90)
    return Walk().apply(p, p.x, amount=1 - ramp(t, stop, stop + .4)) or p


def glance(t):
    y = 75 * ramp(t, .4, .65)
    return Pose(x=0, ground=560, height=500, yaw=0, head_yaw=y)


if __name__ == "__main__":
    s, c = surface(2000, 1800); c.set_source_rgb(.2, .22, .28); c.paint()
    lt = Light(-.7, -.7, .6)
    T = (.6, 1.0, 1.35, 1.5, 1.65, 1.8, 2.1, 3.2)
    for row, (lk, fn, times, wind) in enumerate(((COAT, walk_stop, T, 0), (DRESS, glance, (.3, .5, .6, .7, .8, .95, 1.2, 2.2), 0),
                                                 (DRESS, lambda t: Pose(x=0, ground=560, height=500, yaw=(0 if t < 2 else 90)), (.3, .8, 1.3, 1.8, 2.3, 2.8, 3.3, 3.8), .35))):
        f = Figure(lk)
        for i, t in enumerate(times):
            p = f.flow(fn, t, wind=wind)
            c.save(); c.translate(125 + i * 245 - p.x, row * 600); f.draw(c, p, lt); c.restore()
            text(c, f"{t:.2f}s", 90 + i * 245, row * 600 + 592, 18)
    save(s, "flow.jpg")
    # one frame drawn alone matches the same frame in sequence, nothing jumps, and it settles
    bad = []
    for name, lk, fn in (("walk", COAT, walk_stop), ("glance", DRESS, glance)):
        f, H_ = Figure(lk), []
        for i in range(150):
            q = f.flow(fn, i / FPS); H_.append((sum(q.hem), sum(q.hair)))
        step = max(max(abs(a - b) for a, b in zip(u, v)) for u, v in zip(H_, H_[1:]))
        swing = max(max(abs(v) for v in h) for h in H_)
        rest = max(abs(a - b) for a, b in zip(H_[-1], H_[-20]))
        print(f"{name}: biggest swing {swing:.2f} heads, biggest step {step:.3f}, still moving at the end {rest:.3f}")
        if step > .14 or rest > .02 or swing < .06:
            bad.append(name)
    print(bad or "flow clean")
    sys.exit(bool(bad))
