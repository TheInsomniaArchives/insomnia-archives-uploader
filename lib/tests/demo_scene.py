"""A 9 second scene that uses every part of the kit. Also the worked example to copy from.
Usage: python3 lib/tests/demo_scene.py OUT_FOLDER [stills]      AMKIT_VOICE=/tmp/kk for speech"""
from _common import *
import numpy as np
from amkit import audio as A
from amkit import fx
from amkit.camera import Camera, blur, rack
from amkit.captions import Captions
from amkit.face import PRESETS, acting, breathing
from amkit.gait import Walk, Run, stand, flinch
from amkit.qc import Probe, hand_sheet, video
from amkit.render import Shot, render, stills, mux, starts
from amkit.rig import Arm, Figure, Look, Pose

TESS = Look(skin=(.80, .60, .47), hair=(.32, .16, .09), hair_style="long", top=(.72, .55, .16), top_style="jacket",
            under=(.75, .74, .70), legs=(.20, .24, .33), eyes=(.32, .42, .30))
MOON = Light(-.6, -.8, .50, rim=(.55, .70, .95))
GROUND = 1500


def tree(c, x, base, h, col, seed):
    """Fir silhouette: one jagged outline, uneven on both sides."""
    left, right, n = [], [], 9
    for k in range(n):
        f = k / n
        y, r = base - h * (.03 + .97 * f), h * .21 * (1 - f) ** .8
        jl, jr = .8 + .45 * rnd(k, seed), .8 + .45 * rnd(k + 40, seed)
        left += [(x - r * jl, y + h * .025 * rnd(k, seed + 3)), (x - r * .42, y - h * .045)]
        right += [(x + r * jr, y + h * .025 * rnd(k, seed + 4)), (x + r * .42, y - h * .045)]
    shape(c, [(x - h * .015, base), (x - h * .015, base - h * .03)] + left + [(x, base - h)] + right[::-1] + [(x + h * .015, base - h * .03), (x + h * .015, base)], col, 0, smooth=False)


def tent(c, x, base, w, col, t, breathe=0.0, lit=0.0):
    """breathe swells the canvas: only the wrong tent does it."""
    h = w * .56 * (1 + .035 * breathe)
    b = w * .5 * (1 + .02 * breathe)
    shape(c, [(x - b, base), (x - b * .86, base - h * .55), (x - b * .45, base - h * .93), (x, base - h), (x + b * .45, base - h * .93),
              (x + b * .86, base - h * .55), (x + b, base), (x, base + 8)], mix(col, (1, .75, .4), lit * .5), 5, MOON, w * .06)
    for q in (-.5, .5):
        line(c, [(x + b * q * 1.5, base - 4), (x + b * q, base - h * .62), (x, base - h)], 3, shade(col, .45), .8)
    line(c, [(x, base), (x, base - h * .72)], 5, (.10, .09, .10))
    line(c, [(x, base - h * .72), (x + 7, base - h * .66)], 4, (.7, .7, .7))


def _layer(draw):
    s, c = surface()
    draw(c)
    return s


def _sky(c):
    g = cairo.LinearGradient(0, 0, 0, 1500)
    for k, col in ((0, (.035, .05, .11)), (.6, (.10, .15, .23)), (1, (.20, .26, .33))):
        g.add_color_stop_rgb(k, *col)
    c.set_source(g); c.paint()
    for i in range(110):
        c.set_source_rgba(.9, .93, 1, .2 + .6 * rnd(i, 3))
        c.arc(rnd(i, 1) * W, rnd(i, 2) * 800, .8 + 1.5 * rnd(i, 4), 0, 7); c.fill()


def _far(c):
    c.translate(W * .2, 0)
    for row, (n, dy, col) in enumerate(((22, -30, (.085, .125, .175)), (15, 0, (.05, .08, .115)))):
        for i in range(n):
            tree(c, -520 + i * 2000 / n + 50 * rnd(i, 5 + row), 1245 + dy, 560 + 380 * rnd(i, 6 + row), col, i + 30 * row)


def _ground(c):
    shape(c, [(-400, 1215), (100, 1195), (600, 1210), (1500, 1190), (1500, 2100), (-400, 2100)], (.115, .155, .15), 0)
    for i in range(420):
        x, y = -300 + rnd(i, 7) * 1700, 1215 + rnd(i, 8) ** 1.4 * 800
        k = 8 + (y - 1200) * .035
        line(c, [(x, y), (x + k * (rnd(i, 9) - .5), y - k)], 2 + k * .05, mix((.09, .13, .12), (.23, .30, .27), rnd(i, 10)), .8)


PAD = 420
def _wide(draw):
    """Static layer drawn once, wider than the frame so the camera can move over it."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W + 2 * PAD, H + 2 * PAD)
    c = cairo.Context(s); c.translate(PAD, PAD); draw(c)
    return s


SKY, FAR, GRASS = _layer(_sky), _wide(_far), _wide(_ground)
put = lambda c, s, pad=PAD: (c.set_source_surface(s, -pad, -pad), c.paint())
probes = {n: Probe(n) for n in ("walk", "stop", "face", "run")}


def world(c, cam, t, T, swell=0):
    put(c, SKY, 0)
    with cam.view(c, t, .35): put(c, FAR)
    fx.fog(c, T, density=.42, top=760, bottom=1420, speed=18, seed=1)
    with cam.view(c, t, .8):
        put(c, GRASS)
        for x, col in ((90, (.55, .27, .13)), (480, (.20, .38, .30))):
            tent(c, x, 1330, 330, col, T)
        fx.contact_shadow(c, 900, 1335, 230, .5)
        tent(c, 900, 1330, 350, (.55, .27, .13), T, breathe=swell * math.sin(T * 2.1))


walk = Walk(820)
torch_beam = lambda c, u: glow(c, .9 * u, 0, 190, (1, .85, .55), .75)


def torch(c, u):
    shape(c, [(-.30 * u, -.085 * u), (.50 * u, -.085 * u), (.58 * u, -.15 * u), (.80 * u, -.15 * u), (.80 * u, .15 * u), (.58 * u, .15 * u),
              (.50 * u, .085 * u), (-.30 * u, .085 * u)], (.24, .26, .31), 4, MOON, 6, smooth=False)
    torch_beam(c, u)


WALK_X = lambda t: 60 + 200 * t - (0 if t < 2.0 else 55 * (t - 2.0) ** 2)
CAM1 = Camera([(0, 540, 960, 1.05), (3.0, 640, 1010, 1.22)], handheld=1)


def s_walk(c, t):
    world(c, CAM1, t, t, swell=1)
    with CAM1.view(c, t):
        p = Pose(ground=GROUND, height=820, yaw=90, breath=breathing(t, fear=.2), R=Arm(target=(0, 0), pose="tool", prop=torch),
                 expr=acting(t, [(0, "uneasy")]))
        x = WALK_X(t)
        walk.apply(p, x, arms="L")
        p.R.target = (x + 215 + 8 * wobble(t, 3, 1.1), GROUND - 470 + 10 * math.sin(t * 6))
        fx.contact_shadow(c, x, GROUND, 170)
        f = Figure(TESS, "Tess"); f.draw(c, p, MOON); probes["walk"](f, t)
    fx.fog(c, t, density=.30, top=1250, bottom=1920, speed=44, seed=2)


CAM2 = Camera([(0, 560, 900, 1.3), (2.2, 610, 880, 1.42)], handheld=.8)


def s_stop(c, t):
    T = 3.0 + t
    near, far = rack(t, 1.0, .5, 0, 8)
    bg = _layer(lambda q: world(q, CAM2, t, T, swell=2.2))
    c.set_source_surface(blur(bg, far)); c.paint()
    fg, q = surface()
    with CAM2.view(q, t):
        p = stand(Pose(x=330, ground=GROUND + 330, height=1220, yaw=150, head_yaw=140 - 25 * ramp(t, .7, 1.1), breath=breathing(T, fear=.6), shrug=.35 * ramp(t, .9, 1.1)))
        p.R.bend = p.L.bend = 20
        f = Figure(TESS, "Tess"); f.draw(q, p, MOON); probes["stop"](f, t)
    c.set_source_surface(blur(fg, near)); c.paint()


CAM3 = Camera.push(1.9, 540, 800, 1.0, 1.14, handheld=.9).shake(.95, 16)


def s_face(c, t):
    T = 5.2 + t
    bg = _layer(lambda q: world(q, CAM3, t, T))
    c.set_source_surface(blur(bg, 10)); c.paint()
    with CAM3.view(c, t):
        up = ramp(t, .95, 1.15)
        p = Pose(x=540, ground=3250, height=2700, yaw=14 - 10 * up, breath=breathing(T, fear=.3 + .7 * up), shrug=.7 * up, draw_legs=False,
                 expr=acting(t, [(0, "uneasy"), (.25, "listening", .3), (.95, "terrified", .14)], seed=4))
        f = Figure(TESS, "Tess")
        p.L = Arm(pose="open", hand_angle=-112)
        flinch(p, t, .95)
        f.reach(p, "L", (735, 1440), up)
        f.draw(c, p, MOON); probes["face"](f, t)


run = Run(820)
CAM4 = Camera([(0, 540, 960, 1.08), (1.9, 540, 960, 1.0)], handheld=2.4)
RUN_X = lambda t: 900 - 520 * t


def s_run(c, t):
    T = 7.1 + t
    world(c, CAM4, t, T, swell=3)
    with CAM4.view(c, t):
        def at(u):                              # the pose as a function of time, so the hair can trail it
            return run.apply(Pose(ground=GROUND + 40, height=820, yaw=-90, expr=PRESETS["terrified"], head_yaw=-90), RUN_X(u), face=-1)
        fx.contact_shadow(c, RUN_X(t), GROUND + 40, 150, .35)
        f = Figure(TESS, "Tess")
        p = f.flow(at, t)
        f.draw(c, p, MOON); probes["run"](f, t)
    fx.fog(c, T, density=.34, top=1250, bottom=1920, speed=60, seed=2)


NIGHT = fx.light_mask([(760, 1050, 900, (1, .9, .75), .55), (300, 500, 1300, (.6, .75, 1), .45)], ambient=.88)
SHOTS = [Shot("walk", 3.0, s_walk, light=NIGHT), Shot("stop", 2.2, s_stop, light=NIGHT), Shot("face", 1.9, s_face, light=NIGHT, vig=.7),
         Shot("run", 1.6, s_run, light=NIGHT)]


def sound(path):
    total = sum(s.dur for s in SHOTS)
    words, m = [], A.Mix(total)
    if os.environ.get("AMKIT_VOICE"):
        from amkit.voice import Voice, Line
        k = Voice(os.environ["AMKIT_VOICE"]).speak([
            Line("Tess", "We brought two tents.", {"af_bella": .6, "af_aoede": .4}, .92, .55),
            Line("Tess", "I counted three.", {"af_bella": .6, "af_aoede": .4}, .88, .75),
            Line("Tess", "And one of them was breathing.", {"af_bella": .6, "af_aoede": .4}, .86)], start=.35)
        m.voice(k.audio); words = k.words
    m.bed(A.drone(total), -5); m.bed(A.wind(total), -12)
    for i, t in enumerate(walk.contacts(WALK_X, 0, 3.0)): m.fx(A.footstep("grass", i), t, -13)
    m.silence(5.75, 6.15); m.fx(A.impact(), 6.15, -7); m.fx(A.breath(.5), 6.2, -16)
    for i, t in enumerate(run.contacts(RUN_X, 0, 1.6, face=-1)): m.fx(A.footstep("grass", 20 + i), 7.1 + t, -9)
    return words, m.master(path)


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    words, level = sound(os.path.join(out, "audio.wav")); print(level)
    caps = Captions(words, red={"three", "breathing"}) if words else None
    if caps: print([" ".join(w[0] for w in g[0]) for g in caps.groups], caps.problems())
    stills(SHOTS, os.path.join(out, "sheet.jpg"), caps)
    hand_sheet(SHOTS, probes, os.path.join(out, "hands.jpg"), camera=dict(walk=CAM1, stop=CAM2, face=CAM3, run=CAM4))
    if "stills" in sys.argv: sys.exit()
    v = render(SHOTS, out, caps)
    print("MB", mux(v, os.path.join(out, "audio.wav"), os.path.join(out, "demo.mp4")))
    print(video(os.path.join(out, "demo.mp4"), words))
