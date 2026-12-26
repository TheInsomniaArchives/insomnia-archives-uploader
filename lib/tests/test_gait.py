from _common import *
from amkit.rig import *
from amkit.gait import *
from test_rig import CAST

def slip(G, face=1):
    """Largest movement of a planted foot between frames, px, at 30 fps."""
    g, worst, last = G(900), 0, {}
    for i in range(400):
        x = i * 9 * face
        p = g.apply(Pose(x=0, height=900, yaw=90 * face), x, face)
        for k, off in (("R", 0), ("L", .5)):
            c = (g.cycle(x * face) + off) % 1
            fx = getattr(p, "leg" + k).target[0]
            if c < g.stance and k in last: worst = max(worst, abs(fx - last[k]))
            last[k] = fx
            if c >= g.stance: last.pop(k)
    return worst

if __name__ == "__main__":
    s, c = surface(1800, 1700); c.set_source_rgb(.2, .22, .28); c.paint(); lt = Light(-.7, -.7, .6)
    for r, (G, lk, sp) in enumerate(((Walk, CAST[0], 225), (Run, CAST[1], 300), (Sneak, CAST[2], 225), (Shuffle, CAST[3], 225))):
        g = G(370); f = Figure(lk, G.__name__)
        n = 1700 // sp
        for i in range(n):
            x = 110 + i * sp
            p = Pose(ground=400 + r * 420, height=370, yaw=90)
            d = i * 2 * g.L / n
            g.apply(p, d); sh = x - d; p.x += sh
            for q in (p.legL, p.legR): q.target = (q.target[0] + sh, q.target[1])
            f.draw(c, p, lt)
            if f.problems: print(f.problems)
        print(G.__name__, "planted-foot slip px/frame", round(slip(G), 4), round(slip(G, -1), 4), "footfalls", g.contacts(lambda t: t * 300, 0, 2)[:4])
    save(s, "gait.jpg")
    s, c = surface(1800, 1000); c.set_source_rgb(.2, .22, .28); c.paint()
    for i in range(8):
        g = Walk(450); p = Pose(x=120 + 200 * i, ground=480, height=450, yaw=0 if i < 4 else 180)
        g.apply_front(p, (i % 4) * g.L / 2); f = Figure(CAST[i % 2]); f.draw(c, p, lt)
    for i, fn in enumerate((stand, kneel, lambda p: sit(p, 850), crouch, lambda p: flinch(stand(p), .1, 0))):
        p = Pose(x=150 + 350 * i, ground=960, height=450, yaw=90)
        fn(p); f = Figure(CAST[i]); f.draw(c, p, lt); print(f.problems)
    save(s, "poses.jpg")
