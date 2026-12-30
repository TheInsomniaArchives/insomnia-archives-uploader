"""insert_arm: sleeved forearms entering from the frame edge, and Voice trim_silence."""
from _common import *
import numpy as np
from amkit.hands import insert_arm
from amkit.voice import trim_silence


def pencil(c, u):
    shape(c, [(-.55 * u, -.05 * u), (.55 * u, -.05 * u), (.70 * u, 0), (.55 * u, .05 * u), (-.55 * u, .05 * u)], (.8, .15, .1), 3, smooth=False)


if __name__ == "__main__":
    s, c = surface(1200, 700); c.set_source_rgb(.2, .22, .28); c.paint()
    lt = Light()
    insert_arm(c, (150, 820), (220, 330), 200, "flat", "back", light=lt, hand_angle=math.radians(-98))
    insert_arm(c, (900, 820), (640, 380), 200, "pinch", "back", light=lt, prop=pencil, hand_angle=math.radians(-125))
    insert_arm(c, (1300, 300), (980, 380), 180, "point", "back", light=lt)
    text(c, "flat slap", 150, 660); text(c, "pinch + pencil", 560, 660); text(c, "point from the side", 900, 660)
    save(s, "insert.jpg")
    sr = 48000
    a = np.concatenate([np.zeros(sr // 4), np.sin(np.arange(sr // 2) * .1) * .3, np.zeros(sr // 2)]).astype(np.float32)
    b, w = trim_silence(a, [("x", .25, 1.2)])
    assert abs(len(b) / sr - .58) < .03 and abs(w[0][1]) < .05 and w[0][2] <= len(b) / sr, (len(b) / sr, w)
    print("insert ok")
