"""A jointed character whose limbs cannot come apart.

You place the hips and say where hands and feet should go. Two-bone IK finds the
elbows and knees. The hand is drawn from the wrist the solver returns, never from
the target, so it is always on the end of the arm. If a target is out of reach the
arm straightens towards it and the frame is reported by Figure.problems.

yaw turns the body: 0 faces the viewer, 90 faces screen right, -90 screen left,
180 faces away. Sizes are in head heights (hd); a figure is about 7.3 heads tall.
"""
import math
from dataclasses import dataclass, field, replace
from .core import (FPS, wobble, shape, line, lerp, clamp, shade, mix, rot, tube_sides, ellipse_pts, Light, INK,
                   path, hexc)
from .hands import draw_hand, draw_mitten, SIDE
from .face import draw_head, Expr

HEADS = 7.3


@dataclass
class Look:
    """Everything that must stay the same for a character from shot to shot."""
    skin: tuple = (.86, .66, .52)
    hair: tuple = (.16, .11, .09)
    hair_style: str = "short"       # short, bob, long, bun, buzz, bald, hood, cap
    beard: tuple = None             # colour, or None
    glasses: tuple = None
    eyes: tuple = (.30, .42, .45)
    brow_w: float = 1.0
    top: tuple = (.24, .35, .30)
    top_style: str = "shirt"        # shirt, jacket, hoodie, coat, dress, tutu (short bell skirt, legs in tights)
    under: tuple = (.82, .80, .74)  # collar or tee under an open jacket
    sleeves: str = "long"           # long, short, none (bare arms and a strapless top)
    legs: tuple = (.17, .20, .28)
    shoes: tuple = (.16, .12, .11)
    build: float = 1.0              # shoulder and torso width
    age: float = 0.0                # 0 to 1: face lines, slight stoop
    mole: tuple = None              # (x, y) in head units on the front view, + x is the character's left (screen right)
    lips: tuple = None              # lipstick colour, or None for the skin's own
    liner: bool = False             # winged eyeliner (stage makeup)


@dataclass
class Arm:
    """target: wrist goal in screen px. Leave it None to swing by angles instead:
    swing (deg, + is forward) at the shoulder and bend (deg) at the elbow."""
    target: tuple = None
    swing: float = 4
    bend: float = 14
    out: float = 6                  # deg away from the body, front and back views
    pose: str = "relaxed"
    view: str = None                # "back" or "palm"; None picks what the body angle shows
    wrist: float = 0                # deg, + bends the hand up when the arm points forward
    prop: object = None
    prop_r: float = .10
    hand_k: float = 1               # 0..1, how far the hand has turned to hand_angle
    elbow: int = 0                  # +1/-1 forces the elbow side; 0 is anatomical
    hand_angle: float = None        # deg on screen, overrides wrist
    curl: int = None                # +1/-1 turns the palm over in side-on hand poses
    front: bool = None              # draw over the torso; None decides from yaw
    mitten: object = None           # a mitten colour, or (colour, stripe colour): drawn instead of the hand
    torn: bool = False              # with mitten: a hole at the tip, a fingertip showing


@dataclass
class Leg:
    target: tuple = None            # ankle goal in screen px
    foot: float = 0                 # deg, + lifts the toe
    knee: int = 0
    lift: float = 0                 # front view: knee raised towards the viewer, 0 to 1


@dataclass
class Pose:
    x: float = 540
    ground: float = 1500
    height: float = 900             # standing height in px
    hip: float = 0                  # px the hips drop below standing height
    yaw: float = 0
    lean: float = 0                 # deg, + tips the body the way it faces
    hunch: float = 0                # deg extra at the chest
    head_yaw: float = None          # defaults to yaw
    head_tilt: float = 0            # deg, + chin down
    head_roll: float = 0
    breath: float = 0               # -1..1
    shrug: float = 0                # 0..1 shoulders up
    L: Arm = field(default_factory=Arm)
    R: Arm = field(default_factory=Arm)
    legL: Leg = field(default_factory=Leg)
    legR: Leg = field(default_factory=Leg)
    expr: Expr = field(default_factory=Expr)
    draw_legs: bool = True
    hem: tuple = (0, 0)             # swing of a coat or dress and of the hair; Figure.flow sets them
    hair: tuple = (0, 0)
    hair_fall: float = 0            # 0..1: long hair hangs to the floor when the head pitches (bows, stoops); 0 keeps it on the head


def ik(a, target, l1, l2, side):
    """Two-bone IK. Returns (middle joint, end, over): over > 0 means the target
    was that many px out of reach. side picks which way the joint points."""
    dx, dy = target[0] - a[0], target[1] - a[1]
    d = math.hypot(dx, dy) or 1e-6
    far, near = (l1 + l2) * .999, abs(l1 - l2) * 1.05 + 1e-3
    dd = clamp(d, near, far)
    ang = math.atan2(dy, dx)
    k = clamp((l1 * l1 + dd * dd - l2 * l2) / (2 * l1 * dd), -1, 1)
    b = ang + side * math.acos(k)
    mid = (a[0] + l1 * math.cos(b), a[1] + l1 * math.sin(b))
    end = (a[0] + dd * math.cos(ang), a[1] + dd * math.sin(ang))
    return mid, end, max(0, d - far)


def _down(deg_fwd, face):
    """Unit vector: 0 deg hangs down, + swings towards the facing side."""
    a = math.radians(deg_fwd)
    return (math.sin(a) * face, math.cos(a))


class Figure:
    def __init__(self, look=None, name="figure"):
        self.look, self.name = look or Look(), name
        self.joints, self.problems = {}, []

    # ----- skeleton -----
    def solve(self, p):
        """Work out every joint for a Pose without drawing."""
        lk = self.look
        hd = p.height / HEADS
        yaw = (p.yaw + 180) % 360 - 180
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        face = 1 if s >= 0 else -1
        side_on = abs(s)                                    # 1 in profile, 0 head on
        slim = 1 - abs(c)                                  # how far widths have narrowed
        J = dict(hd=hd, slim=slim, yaw=yaw, face=face, side_on=side_on, back=c < -.35)
        thigh, shin, ankle = 1.78 * hd, 1.72 * hd, .27 * hd
        up, fore = 1.38 * hd, 1.22 * hd
        J["bones"] = (thigh, shin, up, fore)
        hip = (p.x, p.ground - ankle - (thigh + shin) * .985 + p.hip)
        lean = math.radians(p.lean + lk.age * 5) * side_on * face
        hun = math.radians(p.hunch + lk.age * 7) * side_on * face
        chest = tuple(h + v for h, v in zip(hip, rot((0, -1.55 * hd), lean)))
        neck = tuple(h + v for h, v in zip(chest, rot((0, -.95 * hd), lean + hun)))
        neck = (neck[0], neck[1] - p.breath * .02 * hd + (0 if side_on > .5 else (abs(p.hunch) * .004 * hd)))
        hr = math.radians(p.head_roll) + (lean + hun) * .45
        fwd = .20 * hd * s
        head = (neck[0] + fwd + math.sin(hr) * .66 * hd, neck[1] - .66 * hd * math.cos(hr))
        J.update(hip=hip, chest=chest, neck=neck, head=head, head_roll=hr, lean=lean, hun=lean + hun)
        shw = lerp(.76, .10, slim) * hd * lk.build
        hpw = lerp(.33, .06, slim) * hd
        # screen side of the character's left: on our right when facing us
        lsign = 1 if c >= 0 else -1
        if side_on > .9:
            lsign = 1 if (c > 0) == (face > 0) else -1
        ax = rot((1, 0), (lean + hun))
        for k, sg in (("L", lsign), ("R", -lsign)):
            depth = 0
            sh = (neck[0] + ax[0] * sg * shw, neck[1] + ax[1] * sg * shw + (.30 - .14 * p.shrug) * hd
                  - p.breath * .025 * hd)
            hp = (hip[0] + sg * hpw, hip[1])
            J["sh" + k], J["hp" + k] = sh, hp
        # near side in profile: facing right we see the character's right side
        J["near"] = "R" if face > 0 else "L"
        self._side = {"L": lsign, "R": -lsign}
        self.problems = []
        for k in "LR":
            a, sg = getattr(p, k), self._side[k]
            sh = J["sh" + k]
            elbow_side = a.elbow or (face if side_on > .45 else -sg)
            if a.target:
                el, wr, over = ik(sh, a.target, up, fore, elbow_side)
                if side_on <= .45 and not a.elbow:          # facing us: elbow hangs down and out
                    e2 = ik(sh, a.target, up, fore, -elbow_side)[0]
                    if e2[1] + .8 * sg * e2[0] > el[1] + .8 * sg * el[0]:
                        el = e2
                if over > .03 * hd:
                    self.problems.append(f"{self.name}: {k} hand target is {over:.0f}px out of reach")
            else:
                f1 = _down(a.swing, face)
                f2 = _down(a.swing + a.bend, face)
                o1, o2 = math.radians(a.out), math.radians(a.out - a.bend * .35)
                d1 = (lerp(sg * math.sin(o1), f1[0], side_on), lerp(math.cos(o1), f1[1], side_on))
                d2 = (lerp(sg * math.sin(o2), f2[0], side_on), lerp(math.cos(o2), f2[1], side_on))
                k2 = 1 - .18 * (1 - side_on) * clamp(a.bend / 90)
                el = (sh[0] + d1[0] * up, sh[1] + d1[1] * up)
                wr = (el[0] + d2[0] * fore * k2, el[1] + d2[1] * fore * k2)
            J["el" + k], J["wr" + k] = el, wr
            fa = math.atan2(wr[1] - el[1], wr[0] - el[0])
            if a.hand_angle is not None:
                want = math.radians(a.hand_angle)
                d = (want - fa + math.pi) % (2 * math.pi) - math.pi
                if abs(d) > math.radians(95):
                    if a.hand_k > .8 and abs(d) > math.radians(108):
                        self.problems.append(f"{self.name}: {k} wrist bent {math.degrees(d):.0f} deg")
                    d = math.copysign(math.radians(95), d)
                fa += d * a.hand_k
            else:
                fa -= math.radians(a.wrist) * (face if side_on > .45 else sg)
            J["ha" + k] = fa
            hs = self.hand_size(hd)
            J["tip" + k] = (wr[0] + math.cos(fa) * hs, wr[1] + math.sin(fa) * hs)
            g = getattr(p, "leg" + k)
            hp = J["hp" + k]
            tgt = g.target or (hp[0] + sg * .10 * hd * (1 - side_on), p.ground - ankle)
            if side_on > .45:
                kn, an, over = ik(hp, tgt, thigh, shin, -(g.knee or 1) * face)
            else:                                           # head on: knees come at the viewer
                kn, an, over = ik(hp, tgt, thigh, shin, -(g.knee or sg))
                kx = lerp(hp[0], an[0], .5) + sg * .06 * hd
                kn = (lerp(kn[0], kx, .8), lerp(kn[1], hp[1] + thigh * (1 - .55 * g.lift), .8 if g.lift else .2))
            if over > .05 * hd:
                self.problems.append(f"{self.name}: {k} foot target is {over:.0f}px out of reach")
            J["kn" + k], J["an" + k] = kn, an
        if side_on > .6 and p.hip < .5 * hd and p.lean >= 0:
            if (head[0] - hip[0]) * face < -.05 * hd:
                self.problems.append(f"{self.name}: head is behind the hips, the body leans backward")
        self.joints = J
        return J

    def hand_size(self, hd):
        return .80 * hd

    def reach(self, pose, hand, target, k, arc=.35):
        """Move a hand from where it hangs to target as k goes 0 to 1, along a curve,
        turning the wrist on the way. Call after the gait or stance is applied."""
        a = getattr(pose, hand)
        rest = replace(a, target=None)
        J = self.solve(replace(pose, **{hand: rest}))
        p0, sh, hd = J["wr" + hand], J["sh" + hand], J["hd"]
        k = clamp(k, 0, 1.1)
        out = 1 if p0[0] >= J["neck"][0] else -1            # swing out round the body
        if J["side_on"] > .45:
            out = J["face"]
        b = arc * hd * 4 * k * (1 - k)
        a.target = (lerp(p0[0], target[0], k) + out * b, lerp(p0[1], target[1], k))
        a.hand_k = clamp((k - .35) / .6)
        if k <= .3:
            a.pose = "relaxed"
        return a

    def flow(self, pose_at, t, wind=0, gust=.5, back=1.6):
        """The pose at t with coat, dress and long hair trailing its movement.

        pose_at(t) returns the Pose. The last `back` seconds are replayed each time, so any
        frame can be drawn on its own. wind is in head heights, + blows to screen right."""
        dt, n = 1 / FPS, int(back * FPS)
        rows = {}

        def at(u):
            i = round(u * FPS)
            if i not in rows:
                q = pose_at(i / FPS)
                J = self.solve(q)
                hy = q.yaw if q.head_yaw is None else q.head_yaw
                rows[i] = (J["hip"][0] / J["hd"], J["head"][0] / J["hd"], math.radians(hy), J["head_roll"])
            return rows[i]

        now = pose_at(t)
        a, b = at(0), at(dt)
        path_ = []
        for i in range(n + 1):
            u = t - (n - i) * dt
            path_.append(at(u) if u > 0 else tuple(x + (y - x) * u / dt for x, y in zip(a, b))[:2] + a[2:])   # already moving at the cut

        def spring(track, w, drag, damp=.32):
            v0 = (track[1] - track[0]) / dt
            x, v = track[0] - drag * v0, v0
            for i in range(1, len(track)):
                va = (track[i] - track[i - 1]) / dt
                blow = wind * (1 + gust * wobble(t - (n - i) * dt, 41, 1.3))
                for _ in range(2):
                    acc = w * w * (track[i] - drag * va + blow - x) - 2 * damp * w * (v - va)
                    v += acc * dt / 2
                    x += v * dt / 2
            return clamp(x - track[-1], -.7, .7)

        hip = [r[0] for r in path_]
        turned = [r[1] + .22 * math.sin(r[2]) for r in path_]       # hair is flung by a head turn too
        soft = lambda s: .55 * math.tanh(s / .55)
        now.hem = (soft(spring(hip, 8.5, .035)) * .5, soft(spring(hip, 5.5, .05)) * .6)
        fall = clamp(math.sin(path_[-1][3]), -.5, .5)               # and hangs straight down when the head leans
        now.hair = (soft(spring(turned, 9, .03)) * .5 + fall * .8, soft(spring(turned, 6, .045)) * .5)
        return now

    def grip_x(self, pose, hand, prop_xy):
        """Hip x that puts a hand exactly on a prop, for a pose built around it."""
        J = self.solve(replace(pose))
        return pose.x + prop_xy[0] - J["tip" + hand][0]

    # ----- drawing -----
    def draw(self, ctx, p, light=None, ink=None):
        lk, J = self.look, self.solve(p)
        hd = J["hd"]
        lt = light or Light()
        ink = ink or clamp(hd * .032, 2.2, 8)
        near, far = J["near"], "L" if J["near"] == "R" else "R"
        so = J["side_on"]
        depth = hd * .09
        if so > .45:
            order_far, order_near = [far], [near]
        else:
            order_far, order_near = [], ["L", "R"]
        front = {}
        for k in "LR":
            a = getattr(p, k)
            front[k] = a.front if a.front is not None else (k in order_near and not (J["back"] and a.target))
        for k in "LR":
            if not front[k]:
                self._arm(ctx, p, J, k, lt, ink, depth, dim=.80 if so > .45 else .92)
        if p.draw_legs:
            for k in order_far + ([near] if so > .45 else sorted("LR", key=lambda q: J["an" + q][1])):
                self._leg(ctx, p, J, k, lt, ink, depth, dim=.80 if k in order_far else 1)
        if J["back"]:
            self._neck(ctx, J, lt, ink)
            self._torso(ctx, p, J, lt, ink, depth)
            self._head(ctx, p, J, lt, ink)
        else:
            if lk.top_style == "hoodie" and lk.hair_style != "hood":
                self._hood_down(ctx, J, lt, ink)
            self._neck(ctx, J, lt, ink)
            self._torso(ctx, p, J, lt, ink, depth)
            # hair and collar fall over the shoulders unless a hand is up at the face
            low = [k for k in "LR" if front[k] and min(J["wr" + k][1], J["tip" + k][1]) > J["neck"][1] + .35 * hd]
            for k in low:
                self._arm(ctx, p, J, k, lt, ink, depth)
                front[k] = False
            self._collar(ctx, p, J, lt, ink, depth)
            self._head(ctx, p, J, lt, ink)
        for k in ("L", "R"):
            if front[k]:
                self._arm(ctx, p, J, k, lt, ink, depth)
        return J

    def _neck(self, ctx, J, lt, ink):
        hd, n, h = J["hd"], J["neck"], J["head"]
        w = .20 * hd
        shape(ctx, [(n[0] - w * 1.25, n[1] + .28 * hd), (n[0] - w, n[1] - .02 * hd), (h[0] - w * .9 - J["face"] * J["side_on"] * .12 * hd, h[1] + .22 * hd),
                    (h[0] + w * .9 - J["face"] * J["side_on"] * .12 * hd, h[1] + .22 * hd), (n[0] + w, n[1] - .02 * hd), (n[0] + w * 1.25, n[1] + .28 * hd)],
              shade(self.look.skin, .80), ink, lt, hd * .05)

    def _hood_down(self, ctx, J, lt, ink):
        hd, n = J["hd"], J["neck"]
        bx = -J["face"] * J["side_on"] * .26 * hd
        shape(ctx, ellipse_pts(n[0] + bx, n[1] + .02 * hd, hd * lerp(.56, .36, J["side_on"]), hd * .27),
              shade(self.look.top, .82), ink, lt, hd * .06)

    def _torso(self, ctx, p, J, lt, ink, depth):
        lk, hd, so, f = self.look, J["hd"], J["side_on"], J["face"]
        A = lambda base, a, x, y: tuple(b + v for b, v in zip(base, rot((x * hd, y * hd), a)))
        slim = J["slim"]
        nk, ch, hp, la, hu = J["neck"], J["chest"], J["hip"], J["lean"], J["hun"]
        b = lk.build
        br = p.breath * .018
        long = lk.top_style in ("coat", "dress", "tutu")
        w_sh = lerp(.90, .44, slim) * b
        w_ch = lerp(.76, .50, slim) * b + br
        w_wa = lerp(.63, .40, slim) * b
        w_hp = lerp(.70, .46, slim) * b
        sr = -.14 * p.shrug
        fr, bk = (1.10, .92) if f > 0 else (.92, 1.10)      # chest forward, back flatter
        if so < .45:
            fr = bk = 1
        hem = .30
        R = [A(nk, hu, .22, .02), A(nk, hu, w_sh * .58, .07 + sr), A(nk, hu, w_sh * (.97 if so < .45 else fr), .32 + sr),
             A(ch, la, w_ch * fr, -.18), A(ch, la, w_wa * fr, .72), A(hp, la * .5, w_hp * (fr if so > .45 else 1), hem - .12)]
        L = [A(nk, hu, -.22, .02), A(nk, hu, -w_sh * .58, .07 + sr), A(nk, hu, -w_sh * (.97 if so < .45 else bk), .32 + sr),
             A(ch, la, -w_ch * bk, -.18), A(ch, la, -w_wa * bk, .72), A(hp, la * .5, -w_hp * (bk if so > .45 else 1), hem - .12)]
        if long:
            ln = {"coat": 1.75, "tutu": 1.15}.get(lk.top_style, 2.0)
            kx = (J["knL"][0] + J["knR"][0]) / 2 - hp[0]
            kx = math.copysign(max(0, abs(kx) - .22 * hd), kx)   # a standing knee does not push the skirt
            sp = abs(J["knL"][0] - J["knR"][0]) / hd * .42
            flare = lerp(.86, .62, slim) + sp
            if lk.top_style == "tutu":
                flare = lerp(1.45, 1.05, slim) + sp * .5
            bot = [(hp[0] + kx * .6 + flare * hd, hp[1] + ln * hd), (hp[0] + kx * .6, hp[1] + (ln + .05) * hd),
                   (hp[0] + kx * .6 - flare * hd, hp[1] + ln * hd)]
            if any(p.hem):                                  # let the skirt trail: a little at the thigh, most at the hem
                s1, s2 = p.hem[0] * hd, p.hem[1] * hd
                mid = lambda sg: (hp[0] + kx * .3 + sg * lerp(w_hp, flare, .55) * hd + s1 * .55, hp[1] + ln * .55 * hd)
                up = min(.3 * hd, abs(s1 + s2) * .22)
                bot = [mid(1)] + [(x + s1 + s2, y - up * (1.3 if (x - hp[0]) * (s1 + s2) > 0 else .5)) for x, y in bot] + [mid(-1)]
        else:
            bot = [A(hp, 0, w_hp * .9, hem), A(hp, 0, 0, hem + .04), A(hp, 0, -w_hp * .9, hem)]
        pts = R + bot + L[::-1]
        if lk.sleeves == "none":                            # strapless: skin above the bodice line
            shape(ctx, pts, lk.skin, ink, lt, depth * 1.7)
            a, b = A(ch, la, -1.6, -.40), A(ch, la, 1.6, -.40)
            dn = rot((0, 4 * hd), la)
            ctx.save()
            ctx.move_to(*a); ctx.curve_to(*A(ch, la, -.5, -.30), *A(ch, la, .5, -.30), *b)
            ctx.line_to(b[0] + dn[0], b[1] + dn[1]); ctx.line_to(a[0] + dn[0], a[1] + dn[1]); ctx.close_path()
            ctx.clip()
            shape(ctx, pts, lk.top, ink, lt, depth * 1.7)
            ctx.restore()
            if not J["back"]:
                w = w_ch * (.98 if so < .45 else 1)
                line(ctx, [A(ch, la, -w, -.36), A(ch, la, -w * .5, -.33), A(ch, la, 0, -.28), A(ch, la, w * .5, -.33), A(ch, la, w, -.36)], ink * .8)
        else:
            shape(ctx, pts, lk.top, ink, lt, depth * 1.7)
        if lk.top_style == "tutu":                          # net layers: a scalloped hem under the outer one
            hy = hp[1] + ln * hd
            for row, (dy, sc) in enumerate(((.02, 1.0), (-.10, .92))):
                n = 9
                for i in range(n):
                    x0 = hp[0] - flare * hd * sc + 2 * flare * hd * sc * i / n
                    x1 = x0 + 2 * flare * hd * sc / n
                    line(ctx, [(x0, hy + dy * hd), ((x0 + x1) / 2, hy + (dy + .07) * hd), (x1, hy + dy * hd)], ink * .5, shade(lk.top, .72), .8)
        fold, th = shade(lk.top, .55), ink * .6
        if long:                                            # skirt folds follow the swing
            e = (p.hem[0] + p.hem[1]) * hd
            for x in (-.45, .05, .5):
                line(ctx, [(hp[0] + x * w_hp * hd, hp[1] + .45 * hd), (hp[0] + kx * .3 + x * flare * .85 * hd + e * .3, hp[1] + ln * .62 * hd),
                           (hp[0] + kx * .6 + x * flare * hd + e * .92, hp[1] + (ln - .12) * hd - abs(e) * .2)], th, fold, .7)
        if J["back"]:
            line(ctx, [A(nk, hu, 0, .3), A(hp, 0, 0, .1)], th, fold, .4)
            return
        cx = lerp(0, .34 * f, so) if so < .95 else .40 * f
        if lk.top_style in ("jacket", "coat") and so < .9:
            o = lerp(.17, .08, so)
            shape(ctx, [A(nk, hu, cx - .24, .02), A(nk, hu, cx + .24, .02), A(ch, la, cx + o, .1),
                        A(hp, 0, cx + o * .7, hem - .02), A(hp, 0, cx - o * .7, hem - .02), A(ch, la, cx - o, .1)],
                  lk.under, ink * .8, lt, depth * .6, smooth=False)
        if lk.top_style == "shirt" and so < .8:
            line(ctx, [A(nk, hu, cx, .30), A(ch, la, cx, .1), A(hp, 0, cx, hem)], th, fold, .7)
            for i in range(4):
                q = A(ch, la, cx, -.45 + i * .42)
                shape(ctx, ellipse_pts(q[0], q[1], hd * .028, hd * .028, n=8), shade(lk.top, 1.35), ink * .4, boil=0)
        if lk.top_style == "hoodie":
            if so < .8:
                line(ctx, [A(nk, hu, cx - .22, .05), A(nk, hu, cx, .24), A(nk, hu, cx + .22, .05)], ink * .9, INK, .9)
                for sg in (-1, 1):
                    line(ctx, [A(nk, hu, cx + sg * .09, .22), A(ch, la, cx + sg * .11, -.10)], ink * .9, shade(lk.top, 1.5))
                w = lerp(.42, .2, so)
                line(ctx, [A(ch, la, cx - w, .80), A(ch, la, cx - w * .75, .45), A(ch, la, cx + w * .75, .45), A(ch, la, cx + w, .80)], th, fold, .9)
        for sg, y in ((1, .55), (-1, .65)):                 # waist folds
            line(ctx, [A(ch, la, sg * w_wa * .92, y), A(ch, la, sg * w_wa * .55, y + .10)], th, fold, .8)

    def _collar(self, ctx, p, J, lt, ink, depth):
        lk, hd, so, f, nk, hu = self.look, J["hd"], J["side_on"], J["face"], J["neck"], J["hun"]
        A = lambda base, a, x, y: tuple(b + v for b, v in zip(base, rot((x * hd, y * hd), a)))
        cx = lerp(0, .34 * f, so) if so < .95 else .40 * f
        if lk.top_style in ("shirt", "jacket", "coat"):
            for sg in (-1, 1):
                if so > .6 and sg != f:
                    continue
                shape(ctx, [A(nk, hu, sg * .10 * (1 - so) + cx * .5, .0), A(nk, hu, sg * .30 + cx * .2, -.06),
                            A(nk, hu, sg * .40 * (1 - so * .4) + cx * .3, .16), A(nk, hu, sg * .10 + cx * .6, .34)],
                      shade(lk.top, 1.10), ink * .8, lt, depth * .4, smooth=False)

    def _head(self, ctx, p, J, lt, ink):
        hy = p.yaw if p.head_yaw is None else p.head_yaw
        draw_head(ctx, J["head"], J["hd"], (hy + 180) % 360 - 180, self.look, p.expr, lt, ink,
                  roll=J["head_roll"], tilt=p.head_tilt, sway=p.hair, fall=p.hair_fall)

    def _arm(self, ctx, p, J, k, lt, ink, depth, dim=1):
        lk, hd, a = self.look, J["hd"], getattr(p, k)
        so = J["side_on"]
        lt = Light(lt.x, lt.y, lt.shadow)       # no rim: it would show the seam at the shoulder
        sh, el, wr = J["sh" + k], J["el" + k], J["wr" + k]
        skin, top = shade(lk.skin, dim) if dim < 1 else lk.skin, shade(lk.top, dim) if dim < 1 else lk.top
        hs = self.hand_size(hd)
        view = a.view
        if view is None:            # near hand shows its back, far hand its palm
            view = "back" if (so < .45 and not J["back"]) or k == J["near"] else "palm"
        # curl for side-on poses: fingers curl to the front of the body when hanging
        curl = a.curl
        if curl is None and a.pose in SIDE:     # palm down when the arm points forward
            curl = J["face"] if so > .45 else -self._side[k]
        fa = J["ha" + k]
        d = (math.cos(fa), math.sin(fa))
        e = (math.cos(math.atan2(wr[1] - el[1], wr[0] - el[0])), math.sin(math.atan2(wr[1] - el[1], wr[0] - el[0])))
        w0, w1, w2 = .46 * hd * lk.build ** .5, .335 * hd, .20 * hd
        short = lk.sleeves == "short"
        if lk.sleeves == "none":                            # bare arm from the shoulder
            l, r = tube_sides([sh, el, (wr[0] + e[0] * .03 * hd, wr[1] + e[1] * .03 * hd)], (w0 * .74, .27 * hd, w2 * .98))
            shape(ctx, l + r[::-1], skin, 0, lt, depth * .55, smooth=False)
            body = J["chest"]
            outer, inner = (l, r) if abs(l[2][0] - body[0]) > abs(r[2][0] - body[0]) else (r, l)
            line(ctx, outer, ink)
            line(ctx, [lerp2(inner[0], inner[1], .6)] + inner[1:], ink)
            self._hand(ctx, a, wr, fa, hs, k, view, skin, ink, lt, curl)
            return
        # bare forearm runs a little into the palm so skin joins skin
        if short:
            l, r = tube_sides([lerp2(sh, el, .5), el, (wr[0] + e[0] * .03 * hd, wr[1] + e[1] * .03 * hd)],
                              (.28 * hd, .27 * hd, w2 * .98))
            shape(ctx, l + r[::-1], skin, 0, lt, depth * .55, smooth=False)
            line(ctx, l, ink); line(ctx, r, ink)
        self._hand(ctx, a, wr, fa, hs, k, view, skin, ink, lt, curl)
        end = lerp2(sh, el, .62) if short else (wr[0] - e[0] * .02 * hd, wr[1] - e[1] * .02 * hd)
        if short:
            l, r = tube_sides([sh, end], (w0, w1 * 1.18))
        else:
            l, r = tube_sides([sh, el, end], (w0, w1, w2 * 1.35))
        # the sleeve grows out of the shoulder: fill it whole, ink only below the joint
        up = math.atan2(el[1] - sh[1], el[0] - sh[0])
        cap = [(sh[0] - math.cos(up + q) * w0 * .5, sh[1] - math.sin(up + q) * w0 * .5) for q in (-1.1, -.5, 0, .5, 1.1)]
        shape(ctx, cap + (l if _nearer(cap[-1], l[0], r[0]) else r) + (r if _nearer(cap[-1], l[0], r[0]) else l)[::-1],
              top, 0, lt, depth, smooth=False)
        body = J["chest"]
        outer, inner = (l, r) if abs(l[2][0] - body[0]) > abs(r[2][0] - body[0]) else (r, l)
        arc = cap if _nearer(cap[-1], outer[0], inner[0]) else cap[::-1]
        start = arc[2:]
        if so < .45 and el[1] > sh[1] - .3 * hd:          # carry the shoulder line on towards the neck
            sg, n = self._side[k], J["neck"]
            if sg * (outer[1][0] - inner[1][0]) > 0:
                top_i = min(range(len(arc)), key=lambda i: arc[i][1])   # highest point of the shoulder
                start = arc[top_i:]
                qx = clamp(abs(start[0][0] - n[0]) / hd - .10, .22, lerp(.50, .30, J["slim"]) * lk.build)
                q = (n[0] + sg * qx * hd, min(n[1] + (.068 - .14 * p.shrug) * hd, start[0][1] + .05 * hd))
                shape(ctx, [q, start[0], sh, (q[0], sh[1])], top, 0, smooth=False)
                start = [q] + start
        elif so > .15 and dim < 1:
            start = arc[3:]
        line(ctx, start + outer, ink)           # shoulder curve runs into the outer edge
        s0 = lerp2(inner[0], inner[1], .55 if not short else .4)
        line(ctx, [s0] + inner[1:], ink)
        # cuff closes the wrist
        c0, c1 = l[-1], r[-1]
        if short:
            line(ctx, [c0, c1], ink)
        else:
            m = .10 * hd
            cuff = [c0, c1, (c1[0] - e[0] * m, c1[1] - e[1] * m), (c0[0] - e[0] * m, c0[1] - e[1] * m)]
            shape(ctx, cuff, shade(top, .86), ink * .9, smooth=False)
            f = shade(top, .52)                             # folds on the inside of the bend
            bend = abs((math.atan2(el[1] - sh[1], el[0] - sh[0]) - math.atan2(wr[1] - el[1], wr[0] - el[0]) + math.pi) % (2 * math.pi) - math.pi)
            if bend > .5:
                v = (sh[0] + wr[0] - 2 * el[0], sh[1] + wr[1] - 2 * el[1])
                m = math.hypot(*v) or 1
                v = (v[0] / m, v[1] / m)
                for q in (-.35, .3):
                    o = rot(v, q)
                    line(ctx, [(el[0] + o[0] * .27 * hd, el[1] + o[1] * .27 * hd), (el[0] + o[0] * .13 * hd, el[1] + o[1] * .13 * hd)], ink * .6, f, .9)

    def _hand(self, ctx, a, wr, fa, hs, k, view, skin, ink, lt, curl):
        if a.mitten is None:
            return draw_hand(ctx, wr, fa, hs, a.pose, k, view, skin, ink * .85, lt, a.prop, curl, a.prop_r)
        col, stripe = (a.mitten if isinstance(a.mitten[0], (tuple, list)) else (a.mitten, None))
        draw_mitten(ctx, wr, fa, hs, k, view, col, stripe, ink * .85, lt, a.prop, a.pose in ("grip", "fist", "tool"), a.torn, skin, a.prop_r)

    def _leg(self, ctx, p, J, k, lt, ink, depth, dim=1):
        lk, hd, so, f = self.look, J["hd"], J["side_on"], J["face"]
        hp, kn, an = J["hp" + k], J["kn" + k], J["an" + k]
        g = getattr(p, "leg" + k)
        col = shade(lk.legs, dim) if dim < 1 else lk.legs
        shoe = shade(lk.shoes, dim) if dim < 1 else lk.shoes
        bare = lk.top_style == "dress"                       # a tutu keeps lk.legs: tights
        if bare:
            col = shade(lk.skin, .9 * dim)
        # shoe first, so the trouser hem sits over the ankle
        if so > .45:
            a = -math.radians(g.foot) * f
            q = lambda x, y: tuple(b + v for b, v in zip(an, rot((x * f * hd, y * hd), a)))
            shape(ctx, [q(-.17, -.10), q(.15, -.10), q(.32, .03), q(.60, .10), q(.68, .20), q(.62, .27), q(.1, .27),
                        q(-.20, .27), q(-.24, .12)], shoe, ink, lt, depth * .5)
            line(ctx, [q(-.22, .215), q(.2, .22), q(.66, .215)], ink * .7, shade(shoe, 1.35))
        else:
            sg = self._side[k]
            t = .30 if not J["back"] else .24
            q = lambda x, y: (an[0] + x * sg * hd, an[1] + y * hd)
            shape(ctx, [q(-.16, -.10), q(.17, -.10), q(.25, .12), q(.27, t), q(.10, t + .06), q(-.10, t + .05), q(-.17, t - .02), q(-.18, .1)],
                  shoe, ink, lt, depth * .5)
            if not J["back"]:
                line(ctx, [q(-.13, .11), q(.03, .06), q(.20, .11)], ink * .6, shade(shoe, 1.35))
        ws = (.60, .43, .33) if not bare else (.44, .32, .20)
        l, r = tube_sides([(hp[0], hp[1] - .1 * hd), kn, (an[0], an[1] + .03 * hd)], [w * hd for w in ws])
        shape(ctx, l + r[::-1], col, ink, lt, depth, smooth=False)
        fold = shade(col, .5)
        v = (hp[0] + an[0] - 2 * kn[0], hp[1] + an[1] - 2 * kn[1])
        m = math.hypot(*v)
        if so > .45 and m > .5 * hd:            # creases on the inside of a bent knee
            for w in (-.4, .3):
                o = rot((v[0] / m, v[1] / m), w)
                line(ctx, [(kn[0] + o[0] * .33 * hd, kn[1] + o[1] * .33 * hd), (kn[0] + o[0] * .18 * hd, kn[1] + o[1] * .18 * hd)], ink * .6, fold, .9)
        if not bare:
            line(ctx, [(an[0] - .13 * hd, an[1] - .16 * hd), (an[0] + .08 * hd, an[1] - .10 * hd)], ink * .6, fold, .9)


def lerp2(a, b, k):
    return (lerp(a[0], b[0], k), lerp(a[1], b[1], k))


def _nearer(p, a, b):
    return math.dist(p, a) <= math.dist(p, b)
