"""Plays every shot of the demo through the motion checks, small and fast."""
from _common import *
import demo_scene as d

if __name__ == "__main__":
    bad = []
    for s in d.SHOTS:
        sf, c = surface(108, 192); c.scale(.1, .1)
        d.probes[s.name].rows.clear(); d.probes[s.name].flags.clear()
        for i in range(int(s.dur * FPS)):
            s.draw(c, i / FPS)
        bad += d.probes[s.name].report()
    print(bad or "motion clean")
    sys.exit(bool(bad))
