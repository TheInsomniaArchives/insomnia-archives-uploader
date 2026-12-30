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
    # stage looks: a low ponytail with face-framing strands and a mole; a dancer in a strapless tutu with lipstick and liner
    LOOKS = [Look(hair_style="ponytail", hair=(.24, .15, .10), top=(.22, .22, .24), top_style="hoodie", mole=(.15, .09)),
             Look(hair_style="bun", hair=(.24, .15, .10), top=(.94, .93, .90), top_style="tutu", sleeves="none", legs=(.93, .74, .72),
                  shoes=(.95, .72, .70), lips=(.72, .10, .14), liner=True, mole=(.15, .09))]
    s3, c3 = surface(1800, 1300); c3.set_source_rgb(.2, .22, .28); c3.paint()
    for i, lk in enumerate(LOOKS):
        for j, yaw in enumerate((0, 40, 90, 180)):
            f = Figure(lk); f.draw(c3, Pose(x=120 + i * 880 + j * 215, ground=1250, height=1100, yaw=yaw, expr=PRESETS["uneasy"]), lt)
            for m in f.problems: print(m)
    save(s3, "looks.jpg")
    # bows: long hair and a bob fall to the floor with hair_fall=1 (left: hair_fall=0 keeps the old look)
    s4, c4 = surface(2900, 800); c4.set_source_rgb(.2, .22, .28); c4.paint()
    BOW = [(Look(hair_style="long", hair=(.10, .08, .08), top=(.06, .40, .42), top_style="jacket"), 90, 70, 0),
           (Look(hair_style="long", hair=(.10, .08, .08), top=(.06, .40, .42), top_style="jacket"), 90, 70, 1),
           (Look(hair_style="long", hair=(.80, .80, .82), top=(.06, .40, .42), top_style="jacket", age=.8), -70, 80, 1),
           (Look(hair_style="bob", hair=(.45, .22, .12), top=(.55, .16, .18), top_style="coat"), 60, 45, 1),
           (Look(hair_style="long", hair=(.45, .22, .12), top=(.35, .3, .45), top_style="dress"), 0, 30, 1)]
    for i, (lk, yaw, lean, fall) in enumerate(BOW):
        q = Pose(x=220 + i * 520 + (260 if i >= 2 else 0), ground=760, height=640, yaw=yaw, lean=lean, head_tilt=lean * .25, hair_fall=fall, expr=PRESETS["uneasy"])
        f = Figure(lk); J = f.solve(q)
        for k in "LR":                                     # arms hang straight down
            sh = J["sh" + k]; getattr(q, k).target = (sh[0] + J["face"] * 20, sh[1] + sum(J["bones"][2:]) * .9)
        f.draw(c4, q, lt)
        for m in f.problems: print(m)
    save(s4, "bows.jpg")
