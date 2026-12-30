"""Mastering, captions grouping and effects. Voice is tested when AMKIT_VOICE points at the model."""
from _common import *
import time
import numpy as np
from amkit import audio as A
from amkit.captions import Captions, group

if __name__ == "__main__":
    for n, f in dict(drone=lambda: A.drone(4), wind=lambda: A.wind(4), rain=lambda: A.rain(4), hum=lambda: A.hum(2), heart=lambda: A.heartbeat(4, 70, 120),
                     creak=A.creak, knock=A.knock, impact=A.impact, riser=A.riser, sting=A.sting, breath=A.breath, latch=A.latch, slam=A.slam,
                     static=lambda: A.static(1), ding=A.ding, ice_crack=lambda: A.ice_crack(1.2), scrape=lambda: A.scrape(1.5),
                     printer=lambda: A.printer(1.6), marker=lambda: A.marker_squeak(.3), marker_dry=lambda: A.marker_squeak(.3, dry=1), paper=lambda: A.paper_slide(1.0), surf=lambda: A.surf(4), surf_calm=lambda: A.surf(4, calm=1), foghorn=A.foghorn, gull=A.gull, typewriter=A.typewriter, typewriter_bell=lambda: A.typewriter(bell=True), clink=A.clink, slap=A.slap, breaker=A.breaker, whistle=A.whistle, skitter=lambda: A.skitter(2, 12, speedup=2), ratchet=lambda: A.ratchet(1.5, 6, speedup=2.2), rollup=A.rollup, tear=A.tear, tear_short=lambda: A.tear(.2), bell=A.bell, murmur=lambda: A.murmur(3), china_tap=A.china_tap, mug_tap=lambda: A.china_tap(2, 2450, .7), engine=lambda: A.engine(2.5), shutter=A.shutter, shutter_slow=lambda: A.shutter(slow=1.8), brook=lambda: A.brook(3), beck=lambda: A.brook(3, size=1.5), splash=A.splash, splash_small=lambda: A.splash(.9, size=.5), slosh=lambda: A.slosh(3), ice_sing=A.ice_sing, clap=A.clap, slow_clap=lambda: A.clap(people=8), old=lambda: A.FX["old"](A.filt(A.noise(2, 1), 200, 3000)), **{"step_" + s: (lambda s=s: A.footstep(s)) for s in ("wood", "stone", "gravel", "snow", "wet", "grass", "metal", "rubber")}).items():
        a = f()
        assert np.isfinite(a).all() and .3 < np.abs(a).max() < 2.5, (n, np.abs(a).max())
    w = [("There", 0, .2), ("were", .2, .4), ("three", .4, .7), ("tents", .7, 1.1), ("in", 1.1, 1.2), ("the", 1.2, 1.3), ("clearing.", 1.3, 1.9), ("We", 2.6, 2.8), ("brought", 2.8, 3.1), ("two.", 3.1, 3.6)]
    print([" ".join(x[0] for x in g) for g in group(w)])
    c = Captions(w, red={"two"}); assert not c.problems(), c.problems()
    folder = os.environ.get("AMKIT_VOICE")
    if folder:
        from amkit.voice import Voice, Line
        V = Voice(folder)
        t0 = time.time()
        k = V.speak([Line("N", "There were three tents in the clearing. We brought two.", {"am_onyx": .7, "am_michael": .3}, .92),
                     Line("Dad", "Who set up the third one, near Fenwick?", "am_michael", .95, fx="phone")], say={"Fenwick": "fˈɛnwɪk"})
        assert V.phonemes("By Fenwick. Then home.", {"Fenwick": "fˈɛnwɪk"}).count(".") == 2, "punctuation after a say= word must survive"
        print(f"{len(k.audio)/A.SR:.1f}s speech in {time.time()-t0:.1f}s", [(a, round(b, 2), round(c, 2)) for a, b, c in k.words], k.lines)
        try: V.phonemes("Zorblax arrived."); raise SystemExit("unknown names must raise")
        except ValueError as e: print("ok:", e)
        voice = k.audio
    else:
        voice = A.filt(A.noise(6, 1), 200, 3000) * .2
    m = A.Mix(len(voice) / A.SR + 1)
    m.voice(voice, .3); m.bed(A.drone(m.dur), -4); m.bed(A.wind(m.dur), -14); m.fx(A.impact(), 2.4, -4); m.silence(1.9, 2.4)
    m.fx(A.paper_slide(.8), 3.0, -6); m.silence(2.9, 3.9, keep_fx=True)       # the bed drops out, the paper stays
    r = m.master("/tmp/mix.wav"); print(r)
    assert -17 < r["lufs"] < -15 and r["peak"] <= -.8 and r["voice_over_bed"] >= 9
