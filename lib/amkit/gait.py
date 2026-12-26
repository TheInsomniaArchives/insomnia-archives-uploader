"""Walking and running with planted feet.

The stride comes from how far the body has travelled, not from the clock, so feet
never slide: change speed, stop or start and the legs follow. Heights are in px.

    g = Walk(height=900)
    g.apply(pose, x)              side view: puts a Pose at x mid-stride
    g.apply_front(pose, dist)     walking towards (or away from) the viewer
    g.contacts(x_at, t0, t1)      footfall times for the sound track
"""
import math
from .core import lerp, clamp, ease, wobble
from .rig import HEADS, Leg

ANK = .27


def sole(pitch):
    """How far (heads) the ankle must rise so a tilted shoe rests on the floor."""
    a = math.radians(pitch)
    low = max(y * math.cos(a) - x * math.sin(a) for x, y in ((.66, .22), (.60, .27), (-.20, .27), (-.24, .15)))
    return max(0, low - ANK)


class Gait:
    stance = .60        # share of the cycle each foot is on the ground
    step = 2.05         # step length in heads
    lift = .42          # foot lift in heads
    drop = .10          # how far the hips sit below standing height, in heads
    bob = .07
    lean = 4
    swing = 26          # arm swing, degrees each way
    elbow = 16
    head_steady = 1.0

    def __init__(self, height=900, step=1.0, energy=1.0, phase=0.0):
        """step scales stride length, energy scales arm swing, bob and lift."""
        self.hd = height / HEADS
        self.L = self.step * step * self.hd         # one step
        self.e, self.p0 = energy, phase

    def cycle(self, dist):
        return dist / (2 * self.L) + self.p0

    def _foot(self, ph):
        """Foot offset from the hip along the travel direction, lift, and pitch."""
        ph %= 1.0
        s = self.stance
        reach = 2 * self.L * s / 2                  # planted foot travels with the ground
        if ph < s:
            k = ph / s
            x = reach - 2 * reach * k
            # heel strike, flat, heel off (rolling onto the toe)
            pitch = lerp(16, 0, ease(k / .16)) - 38 * ease((k - .62) / .38)
            y = sole(pitch) * self.hd
            return x, y, pitch
        k = (ph - s) / (1 - s)
        x = lerp(-reach, reach, k - math.sin(2 * math.pi * k) / (2 * math.pi) * .55)
        y = self.lift * self.hd * self.e * math.sin(math.pi * k) ** 1.2 * (1.25 - .5 * k) + (1 - ease(k / .4)) * sole(-38) * self.hd + ease((k - .7) / .3) * sole(16) * self.hd
        pitch = lerp(-38, 16, ease(k * 1.15))
        return x, y, pitch

    def apply(self, pose, x, face=1, amount=1.0, arms="LR"):
        """Set hips, legs, arms and lean for body position x (px, screen).
        amount 0..1 fades in and out of a standing pose at a start or stop."""
        hd = self.hd
        c = self.cycle(x * face)
        pose.x, pose.yaw = x, 90 * face if abs(math.sin(math.radians(pose.yaw))) < .5 or \
            (math.sin(math.radians(pose.yaw)) > 0) != (face > 0) else pose.yaw
        up = math.cos(4 * math.pi * (c - self.stance / 2 + .5))     # highest when a leg passes under
        pose.hip = max(pose.hip, 0) + amount * hd * (self.drop - self.bob * self.e * up * self.up_sign)
        pose.lean += self.lean * amount
        for k, off in (("R", 0), ("L", .5)):
            fx, fy, pitch = self._foot(c + off)
            setattr(pose, "leg" + k, Leg((x + face * fx * amount, pose.ground - ANK * hd - fy * amount), pitch * amount))
        if self.fists:
            for k in arms:
                getattr(pose, k).pose = "fist"
        a = math.cos(2 * math.pi * (c + .03))       # right foot forward at 0: left arm forward
        for k, sg in (("R", -1), ("L", 1)):
            if k in arms:
                arm = getattr(pose, k)
                arm.target = None
                f = sg * a
                arm.swing = lerp(4, self.arm0 + self.swing * self.e * f, amount)
                arm.bend = lerp(14, self.elbow + self.pump * f, amount)
        pose.breath += .2 * math.sin(4 * math.pi * c)
        return pose

    up_sign, arm0, pump, fists = 1, 2, 9, False

    def apply_front(self, pose, dist, amount=1.0, arms="LR"):
        """Towards the viewer. Grow pose.height and pose.ground yourself for approach."""
        hd = pose.height / HEADS
        c = self.cycle(dist * self.hd / hd)
        toward = math.cos(math.radians(pose.yaw)) >= 0
        sway = math.sin(2 * math.pi * (c - .05))
        pose.x += sway * .10 * hd * amount * (-1 if toward else 1)
        pose.hip += amount * hd * (.08 + .05 * math.cos(4 * math.pi * c))
        pose.head_roll += sway * 1.5 * amount
        for k, off in (("R", 0), ("L", .5)):
            fx, fy, _ = self._foot(c + off)
            sg = (1 if k == "L" else -1) * (1 if toward else -1)
            near = fx / self.L * .16 * hd * (1 if toward else -1)       # a forward foot sits lower
            lift = clamp(fy / (self.lift * hd))
            pose_leg = Leg((pose.x + sg * .26 * hd - sway * .06 * hd, pose.ground - ANK * hd + (near - fy * .8) * amount),
                           lift=lift * amount * (1 if toward else .3))
            setattr(pose, "leg" + k, pose_leg)
        a = math.cos(2 * math.pi * c)
        for k, sg in (("R", -1), ("L", 1)):
            if k in arms:
                arm = getattr(pose, k)
                arm.target, arm.out, arm.bend = None, 7, 14 + 26 * max(0, sg * a) * amount * self.e
        return pose

    def contacts(self, x_at, t0, t1, face=1, dt=1 / 120):
        """Times when a foot lands, for amkit.audio.footstep."""
        out, t = [], t0
        prev = math.floor(self.cycle(x_at(t0) * face) * 2)
        while t < t1:
            t += dt
            n = math.floor(self.cycle(x_at(t) * face) * 2)
            if n != prev:
                out.append(round(t, 3))
                prev = n
        return out


class Walk(Gait):
    pass


class Sneak(Gait):
    step, lift, drop, bob, lean, swing, elbow = 1.35, .55, .42, .03, 13, 9, 48


class Shuffle(Gait):
    """Old, hurt or not quite alive."""
    stance, step, lift, drop, bob, lean, swing, elbow = .72, .85, .10, .16, .03, 10, 7, 20


class Run(Gait):
    stance, step, lift, drop, bob, lean, swing, elbow = .36, 3.3, .95, .30, .14, 13, 48, 88
    up_sign, arm0, pump, fists = -1, -8, 14, True


# ---------- held poses, to combine with acting and breathing ----------
def stand(pose, weight=.4):
    """Weight on one leg instead of a stiff symmetrical stance."""
    hd = pose.height / HEADS
    f = 1 if math.sin(math.radians(pose.yaw)) >= 0 else -1
    so = abs(math.sin(math.radians(pose.yaw)))
    pose.hip += .05 * hd * abs(weight)
    y = pose.ground - ANK * hd
    if so > .45:
        pose.legR = Leg((pose.x + f * .30 * hd, y))
        pose.legL = Leg((pose.x - f * .18 * hd, y))
    else:
        toward = 1 if math.cos(math.radians(pose.yaw)) >= 0 else -1
        pose.legL = Leg((pose.x + toward * (.40 + .18 * max(0, -weight)) * hd, y))
        pose.legR = Leg((pose.x - toward * (.40 + .18 * max(0, weight)) * hd, y))
        pose.x += toward * weight * .10 * hd
    return pose


def kneel(pose, k=1.0):
    """Side view, one knee down. k eases from standing."""
    hd = pose.height / HEADS
    f = 1 if math.sin(math.radians(pose.yaw)) >= 0 else -1
    pose.hip += 1.70 * hd * k
    near, far = ("legR", "legL") if f > 0 else ("legL", "legR")
    y = pose.ground - ANK * hd
    setattr(pose, far, Leg((pose.x + f * lerp(.2, 1.45, k) * hd, y)))
    setattr(pose, near, Leg((pose.x - f * lerp(.1, 1.42, k) * hd, y - sole(-62 * k) * hd), foot=-62 * k))
    pose.lean += 6 * k
    return pose


def sit(pose, seat_y, k=1.0):
    """Side view on a chair whose seat is at screen y seat_y."""
    hd = pose.height / HEADS
    f = 1 if math.sin(math.radians(pose.yaw)) >= 0 else -1
    stand_hip = pose.ground - ANK * hd - 3.5 * .985 * hd
    pose.hip += (seat_y - .28 * hd - stand_hip) * k
    y = pose.ground - ANK * hd
    pose.legR = Leg((pose.x + f * lerp(.1, 1.75, k) * hd, y))
    pose.legL = Leg((pose.x + f * lerp(-.1, 1.50, k) * hd, y))
    pose.lean += 18 * math.sin(math.pi * k)     # lean in to get up or down
    for arm, d in ((pose.R, 1.15), (pose.L, 1.0)):
        if arm.target is None and k > .5:       # hands rest on the thighs
            arm.target = (pose.x + f * d * hd, seat_y - .64 * hd)
            arm.hand_angle = 14 if f > 0 else 166
            arm.elbow = f
    return pose


def crouch(pose, k=1.0):
    hd = pose.height / HEADS
    f = 1 if math.sin(math.radians(pose.yaw)) >= 0 else -1
    pose.hip += 1.75 * hd * k
    y = pose.ground - ANK * hd
    pose.legR = Leg((pose.x + f * .55 * hd * k, y))
    pose.legL = Leg((pose.x + f * .05 * hd * k, y - sole(-24 * k) * hd), foot=-24 * k)
    pose.lean += 26 * k
    pose.hunch += 12 * k
    return pose


def flinch(pose, t, t0, strength=1.0):
    """Startle: a fast jerk back and up, then a shaky hold."""
    d = t - t0
    if d < 0:
        return pose
    k = strength * (ease(d / .09) * (1 - .45 * ease((d - .12) / .5)))
    pose.lean -= 0 * k
    pose.shrug = max(pose.shrug, k)
    pose.hunch += 5 * k
    pose.head_tilt -= 6 * k
    pose.x -= (1 if math.sin(math.radians(pose.yaw)) >= 0 else -1) * .22 * k * pose.height / HEADS
    pose.x += wobble(t, 4, 13) * .012 * k * pose.height / HEADS
    return pose
