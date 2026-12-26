from _common import *
from amkit.rig import *
from amkit.face import *
from amkit.gait import *

CAST = [Look(), Look(skin=(.55,.38,.28), hair_style="bun", hair=(.08,.06,.06), top=(.75,.75,.72), top_style="jacket", under=(.3,.1,.1)),
        Look(hair_style="hood", top=(.45,.12,.16), top_style="hoodie"), Look(hair_style="bald", beard=(.5,.5,.5), age=.8, top=(.3,.3,.4), sleeves="short", build=1.1),
        Look(hair_style="long", hair=(.45,.22,.12), top=(.35,.3,.45), top_style="dress"), Look(hair_style="cap", hair=(.2,.25,.3), top_style="coat", top=(.3,.26,.2))]

if __name__ == "__main__":
    s, c = surface(1800, 1250); c.set_source_rgb(.2, .22, .28); c.paint()
    lt = Light(-.7, -.7, .6)
    for i, lk in enumerate(CAST):
        for j, yaw in enumerate((0, 35, 90, 180)[:2] if i % 2 else (90, 180)):
            Figure(lk).draw(c, Pose(x=130 + i * 300 + j * 145, ground=590, height=540, yaw=yaw, expr=PRESETS[list(PRESETS)[i * 2 + j]]), lt)
    bar = lambda x, u: shape(x, [(-.08*u, -.6*u), (.08*u, -.6*u), (.08*u, 1.6*u), (-.08*u, 1.6*u)], (.55, .42, .3), 3, smooth=False)
    torch = lambda x, u: shape(x, [(-.3*u, -.09*u), (.55*u, -.09*u), (.62*u, -.16*u), (.85*u, -.16*u), (.85*u, .16*u), (.62*u, .16*u), (.55*u, .09*u), (-.3*u, .09*u)], (.3, .32, .38), 3, smooth=False)
    P = lambda k, **kw: Pose(x=140 + k * 300, ground=1200, height=540, **kw)
    ps = [P(0, yaw=90, R=Arm(target=(270, 880), pose="tool", prop=torch), expr=PRESETS["afraid"]),
          P(1, yaw=0, L=Arm(target=(560, 800), pose="open", view="palm", hand_angle=-90), R=Arm(target=(400, 900), pose="flat"), expr=PRESETS["terrified"]),
          P(2, yaw=-90, L=Arm(target=(610, 900), pose="point"), expr=PRESETS["angry"]),
          P(3, yaw=90, hip=230, lean=12, legR=Leg(target=(1140, 1180)), legL=Leg(target=(1000, 1180), foot=-50), R=Arm(target=(1210, 1000), pose="reach"), expr=PRESETS["sad"]),
          P(4, yaw=30, L=Arm(target=(1440, 850), pose="grip", prop=bar, hand_angle=0), expr=PRESETS["uneasy"]),
          P(5, yaw=90, R=Arm(target=(1780, 850), pose="reach"), L=Arm(target=(1770, 900), pose="reach"), lean=8, expr=PRESETS["shocked"])]
    for q, lk in zip(ps, CAST):
        f = Figure(lk); f.draw(c, q, lt)
        for m in f.problems: print(m)
    # a hand pulled in right against its own shoulder folds the sleeve tight; it must still draw
    s2, c2 = surface(400, 600)
    tight = Pose(x=200, ground=580, height=540, yaw=62, draw_legs=False)
    J = Figure(CAST[0]).solve(tight)
    tight.R = Arm(target=(J["shR"][0] + 30, J["shR"][1] + 40), pose="flat", hand_angle=10)
    Figure(CAST[0]).draw(c2, tight, lt)
    save(s, "rig.jpg")
