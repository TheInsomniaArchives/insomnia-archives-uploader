"""Head turns, front to back, for every hair style. Fails if any 2 degree step jumps."""
from _common import *
import numpy as np
from amkit.face import *
from amkit.rig import Look
from test_rig import CAST

HEADS_ = CAST + [Look(hair_style="bob", hair=(.5, .4, .2), glasses=(.1, .1, .12)), Look(hair_style="buzz", glasses=(.5, .2, .1)),
          Look(hair_style="ponytail", hair=(.24, .15, .10), mole=(.15, .09), lips=(.7, .1, .14), liner=True)]
MOODS = ["neutral", "afraid", "uneasy", "suspicious", "shocked", "wrong_smile", "sad", "terrified", "calm"]


def head(ctx, i, yaw, x, y, hd, ink):
    draw_head(ctx, (x, y), hd, yaw, HEADS_[i], PRESETS[MOODS[i]], Light(-.7, -.7, .6), ink)


if __name__ == "__main__":
    cols = (0, 20, 25, 35, 45, 55, 65, 75, 88, 100, 112, 125, 140, 155, 180)
    s, c = surface(150 * len(cols), 250 * len(HEADS_)); c.set_source_rgb(.2, .22, .28); c.paint()
    for i in range(len(HEADS_)):
        for j, yw in enumerate(cols):
            head(c, i, yw if i % 2 else -yw, 75 + j * 150, 85 + i * 250, 120, 3.2)
    for j, yw in enumerate(cols):
        text(c, f"{yw}", 60 + j * 150, 246, 16)
    save(s, "turn.jpg")
    bad = 0
    for i in range(len(HEADS_)):
        prev, d = None, []
        for yw in range(0, 181, 2):
            sf, c = surface(160, 200); c.set_source_rgb(.2, .22, .28); c.paint()
            Boil.at(0, 0)
            head(c, i, yw, 80, 75, 100, 3)
            f = cv2.GaussianBlur(to_np(sf)[:, :, :3], (0, 0), 1.5).astype(np.int16)
            if prev is not None:
                d.append(np.abs(f - prev).mean())
            prev = f
        d = np.array(d); med = np.median(d); k = int(d.argmax())
        jump = d.max() > 4 * med
        bad += jump
        print(f"{HEADS_[i].hair_style:6} biggest step {d.max():.2f} at {k * 2}-{k * 2 + 2} deg, usual {med:.2f}{'  JUMP' if jump else ''}")
    sys.exit(bool(bad))
