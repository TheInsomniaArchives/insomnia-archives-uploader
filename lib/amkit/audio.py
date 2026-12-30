"""Sound helpers: original synthesised effects, a mixer that keeps the voice clear,
and mastering to the channel's level (-16 LUFS, peaks under -1 dBTP).

    mix = Mix(58.0)
    mix.voice(take.audio)
    mix.bed(drone(58, 45), -4)
    for t in walk.contacts(x_at, 3, 7): mix.fx(footstep("wood"), t, -10)
    mix.silence(41.2, 42.0)                 # everything but the voice drops out
    mix.fx(impact(), 42.0, -3)
    print(mix.master("audio.wav"))
All sounds are mono float32 at 48 kHz, peak about 1. dB values are relative to that.
"""
import subprocess
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt, fftconvolve, resample_poly

SR = 48000
_n = lambda s: max(1, int(s * SR))
db = lambda v: 10 ** (v / 20)
_rng = lambda seed: np.random.default_rng(seed)


def _t(dur):
    return np.arange(_n(dur)) / SR


def norm(a, peak=1.0):
    return (a / (np.max(np.abs(a)) + 1e-9) * peak).astype(np.float32)


def filt(a, lo=None, hi=None, order=2):
    """Band, high (lo only) or low (hi only) pass."""
    if lo and hi:
        s = butter(order, [lo, hi], "band", fs=SR, output="sos")
    elif lo:
        s = butter(order, lo, "high", fs=SR, output="sos")
    else:
        s = butter(order, hi, "low", fs=SR, output="sos")
    return sosfilt(s, a).astype(np.float32)


def resample(a, src, dst):
    from math import gcd
    g = gcd(int(src), int(dst))
    return a if src == dst else resample_poly(a, dst // g, src // g).astype(np.float32)


def fade(a, i=.01, o=.05):
    a = a.copy()
    i, o = min(_n(i), len(a)), min(_n(o), len(a))
    a[:i] *= np.linspace(0, 1, i)
    a[-o:] *= np.linspace(1, 0, o)
    return a


def noise(dur, seed=0, color=0):
    """color 0 white, 1 pink, 2 brown."""
    n = _n(dur)
    x = _rng(seed).standard_normal(n)
    if color:
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(n, 1 / SR)
        X *= 1 / np.maximum(f, 20) ** (color / 2)
        x = np.fft.irfft(X, n)
    return norm(x)


def _slow(dur, rate, seed, lo=0, hi=1):
    """Smooth random curve, for gusts and movement."""
    k = int(dur * rate) + 4
    p = _rng(seed).random(k)
    return (lo + (hi - lo) * np.interp(np.arange(_n(dur)) / SR * rate, np.arange(k), p)).astype(np.float32)


# ---------- processing ----------
def compress(a, thresh=-20, ratio=2.6, makeup=2.5):
    env = np.sqrt(sosfiltfilt(butter(1, 18, "low", fs=SR, output="sos"), a.astype(np.float64) ** 2).clip(1e-9))
    over = np.maximum(20 * np.log10(env) - thresh, 0)
    return (a * db(-over * (1 - 1 / ratio) + makeup)).astype(np.float32)


def room(a, wet=.10, size=.35, seed=1, damp=5200):
    n = _n(size)
    ir = _rng(seed).standard_normal(n) * np.exp(-6.5 * np.arange(n) / n)
    ir = filt(ir, 180, damp)
    ir[:_n(.008)] = 0
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    return (a + wet * fftconvolve(a, ir)[:len(a)]).astype(np.float32)


def phone(a):
    b = filt(a, 320, 3300, 3)
    return (np.tanh(b * 3.2) / 2.4 + noise(len(a) / SR + .01, 4)[:len(a)] * .004).astype(np.float32)


def radio(a):
    return (np.tanh(filt(a, 420, 2600, 3) * 6) / 3 + filt(noise(len(a) / SR + .01, 5)[:len(a)], 700, 4000) * .02).astype(np.float32)


def whisper(a, seed=6):
    """Breath noise that follows the voice, over a thinned copy of it."""
    env = np.sqrt(sosfiltfilt(butter(1, 28, "low", fs=SR, output="sos"), a.astype(np.float64) ** 2).clip(0))
    return (filt(noise(len(a) / SR + .01, seed)[:len(a)], 1400, 9000) * env * 2.2 + filt(a, 700) * .35).astype(np.float32)


def old_recording(a, seed=7):
    """An archive interview or old TV/tape recording: narrow band, soft saturation, hiss and
    sparse crackle. Use for real quoted voices from decades ago (FX key "old")."""
    b = np.tanh(filt(a, 260, 3600, 2) * 2.2) / 1.6
    n = len(a)
    r = _rng(seed)
    hiss = filt(noise(n / SR + .01, seed)[:n], 2000, 7000) * .006
    pops = np.zeros(n, np.float32)
    for i in r.integers(0, n, max(1, int(n / SR * 7))):
        k = min(n - i, 40)
        pops[i:i + k] += (r.random() * .12 + .03) * np.exp(-np.arange(k) / 6) * r.choice([-1, 1])
    wow = 1 + .04 * np.sin(2 * np.pi * .7 * np.arange(n) / SR)
    return room((b * wow + hiss + filt(pops, 400, 6000)).astype(np.float32), .05, .25)


FX = {"phone": phone, "radio": radio, "whisper": whisper, "old": old_recording,
      "far": lambda a: room(filt(a, 250, 2600), .7, 1.6) * .6,
      "door": lambda a: room(filt(a, hi=1100, order=3), .25, .5) * .9}


# ---------- beds ----------
def drone(dur, root=48, seed=1, dark=420):
    """Slow uneasy pad: detuned partials with a minor second rubbing underneath."""
    t, r = _t(dur), _rng(seed)
    out = np.zeros(len(t))
    for m, a in ((1, 1), (1.006, .8), (2.0, .45), (2.119, .22), (3.01, .2), (.5, .7)):
        out += a * np.sin(2 * np.pi * root * m * t + r.random() * 6 + 1.5 * _slow(dur, .2, seed + int(m * 100)))
    out = out * _slow(dur, .25, seed + 7, .55, 1) + filt(noise(dur, seed, 2), hi=dark) * .5
    return fade(norm(out), 1.2, 1.2)


def wind(dur, seed=2, howl=.5):
    b = noise(dur, seed, 1)
    g = _slow(dur, .45, seed, .25, 1)
    out = filt(b, 120, 700) * g + howl * filt(b, 480, 620, 2) * _slow(dur, .6, seed + 1) ** 2 * 3
    return fade(norm(out), .8, .8)


def rain(dur, seed=3, roof=False):
    out = filt(noise(dur, seed), 900, 9000) * .5
    r = _rng(seed)
    for _ in range(int(dur * (45 if roof else 22))):        # single drops keep it from being hiss
        i = r.integers(0, len(out) - 2000)
        d = np.sin(2 * np.pi * r.uniform(500, 1400 if roof else 3200) * np.arange(1200) / SR) * np.exp(-np.arange(1200) / 170)
        out[i:i + 1200] += d * r.uniform(.2, 1.1)
    return fade(norm(out), .6, .6)


def hum(dur, f=60, seed=4):
    t = _t(dur)
    out = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in ((1, .5), (2, 1), (4, .4), (6, .22), (9, .1)))
    return fade(norm(out * _slow(dur, 3, seed, .85, 1)), .1, .1)


def heartbeat(dur, bpm=72, bpm_end=None):
    out = np.zeros(_n(dur + .5))
    t = .05
    while t < dur:
        for off, a in ((0, 1), (.17, .65)):
            x = _t(.22)
            b = np.sin(2 * np.pi * (52 * x + 26 * (1 - np.exp(-x * 28)) / 28 * 4)) * np.exp(-x * 17) * a
            i = _n(t + off)
            out[i:i + len(b)] += b[:len(out) - i]
        t += 60 / (bpm + ((bpm_end or bpm) - bpm) * t / dur)
    return norm(out[:_n(dur)])


# ---------- single sounds ----------
def footstep(surface="wood", seed=0):
    """wood, stone, gravel, snow, wet, grass, metal, rubber (a running track). Vary seed for every step."""
    r = _rng(seed + 100)
    d = .32
    t = _t(d)
    v = r.uniform(.9, 1.1)
    n = r.standard_normal(len(t))
    thud = np.sin(2 * np.pi * 78 * v * t) * np.exp(-t * 34)
    if surface in ("gravel", "snow", "grass", "wet"):
        grains = np.zeros(len(t))
        for _ in range({"gravel": 26, "snow": 60, "grass": 30, "wet": 18}[surface]):
            i = int(r.beta(1.6, 3.5) * (len(t) - 700))
            grains[i:i + 600] += r.standard_normal(600) * np.exp(-np.arange(600) / r.uniform(30, 170)) * r.uniform(.2, 1)
        band = {"gravel": (900, 6500), "snow": (500, 3000), "grass": (1200, 7000), "wet": (350, 2600)}[surface]
        out = filt(grains, *band) * 1.4 + thud * .45
    else:
        band, dec = {"wood": ((140, 1100), 40), "stone": ((600, 4200), 75), "metal": ((700, 5200), 22),
                     "rubber": ((180, 1400), 70)}[surface]
        out = thud * .9 + filt(n * np.exp(-t * dec), *band)
        if surface == "wood":
            out += np.sin(2 * np.pi * 176 * v * t) * np.exp(-t * 26) * .4
        if surface == "metal":
            out += sum(np.sin(2 * np.pi * f * v * t) * np.exp(-t * 11) * .22 for f in (412, 911, 1530))
        heel = _n(.055)                                     # heel, then toe
        out[heel:] += out[:-heel].copy() * .4
    return fade(norm(out) * r.uniform(.8, 1), .001, .06)


def knock(seed=0, hollow=True):
    t = _t(.35)
    v = _rng(seed).uniform(.95, 1.05)
    out = sum(a * np.sin(2 * np.pi * f * v * t) * np.exp(-t * d) for f, a, d in ((118, 1, 22), (246, .6, 30), (521, .3, 48)))
    out += filt(noise(.35, seed), 300, 2400) * np.exp(-t * 120) * .9
    return room(norm(out), .35 if hollow else .1, .5)


def creak(dur=1.1, seed=1):
    """Door or floorboard: stick-slip clicks through a wooden resonance."""
    out, t, r = np.zeros(_n(dur) + 3000), 0, _rng(seed)
    f = _slow(dur + 1, 5, seed, 55, 190)
    while t < dur - .02:
        i = _n(t)
        out[i:i + 500] += r.standard_normal(500) * np.exp(-np.arange(500) / 40) * r.uniform(.5, 1)
        t += 1 / f[i] * r.uniform(.9, 1.1)
    out = out[:_n(dur)]
    y = filt(out, 380, 560) * 2 + filt(out, 980, 1300) * 1.3 + filt(out, 2100, 2700) * .6
    return fade(norm(y * np.sin(np.pi * np.linspace(0, 1, len(y))) ** .6), .02, .1)


def impact(dur=2.2, seed=2):
    """Low hit for a reveal. Weight, not volume."""
    t = _t(dur)
    out = np.sin(2 * np.pi * (38 * t + 9 * (1 - np.exp(-t * 14)))) * np.exp(-t * 2.4)
    out += filt(noise(dur, seed, 1), 60, 900) * np.exp(-t * 9) * .8
    return room(fade(norm(np.tanh(out * 1.6)), .001, .4), .4, 1.4)


def riser(dur=2.0, seed=3):
    t = _t(dur)
    k = t / dur
    out = filt(noise(dur, seed, 1), 300, 5000) * k ** 3 + .5 * np.sin(2 * np.pi * (90 * t + 120 * t ** 2 / dur)) * k ** 2
    return fade(norm(out), .05, .01)


def sting(dur=1.6, seed=4):
    """Bowed-metal cluster for a wrong detail."""
    t, r = _t(dur), _rng(seed)
    out = sum(np.sin(2 * np.pi * f * t + 3 * np.sin(2 * np.pi * r.uniform(3, 6) * t)) for f in (587, 622, 659, 1244, 1319))
    return room(fade(norm(out * np.exp(-t * 1.7) * np.minimum(t / .04, 1)), .005, .3), .5, 1.5)


def breath(dur=1.3, inhale=True, seed=5):
    k = np.linspace(0, 1, _n(dur))
    env = np.sin(np.pi * (k ** (.8 if inhale else 1.5))) ** 1.5
    return norm(filt(noise(dur, seed), 700 if inhale else 350, 5200 if inhale else 2600) * env)


def latch(seed=6):
    out = np.zeros(_n(.3))
    for at, f, a in ((0, 2100, .6), (.055, 1300, 1)):
        t = _t(.12)
        i = _n(at)
        c = (np.sin(2 * np.pi * f * t) + .6 * np.sin(2 * np.pi * f * 1.51 * t)) * np.exp(-t * 95) + noise(.12, seed) * np.exp(-t * 260)
        out[i:i + len(c)] += c * a
    return norm(out)


def slam(seed=7):
    t = _t(.9)
    out = np.sin(2 * np.pi * 64 * t) * np.exp(-t * 11) + filt(noise(.9, seed), 90, 1800) * np.exp(-t * 26) * 1.3
    return room(norm(out), .5, .9)


def static(dur, seed=8):
    return fade(norm(filt(noise(dur, seed), 500, 8000) * _slow(dur, 11, seed, .3, 1)), .01, .03)


def ding(f=2093):
    t = _t(1.4)
    return norm(sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * d) for m, a, d in ((1, 1, 3.5), (2.76, .5, 6), (5.4, .25, 10))))


def ice_crack(dur=1.5, rate=9.0, seed=9, ring=1.0):
    """Thin ice popping and cracking: clicks, a falling 'pew' ring, a soft thump.
    rate: pops a second. Use for frozen ponds, lake ice, cracking glass sheets."""
    r = _rng(seed)
    out = np.zeros(_n(dur) + _n(.6))
    t = 0.0
    while t < dur:
        i = _n(t)
        tt = _t(.35)
        a = r.uniform(.3, 1)
        f0, f1 = r.uniform(2600, 4200), r.uniform(500, 900)
        ph = 2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-tt * r.uniform(14, 30))) / SR
        pew = np.sin(ph) * np.exp(-tt * r.uniform(9, 16)) * ring * .5
        click = noise(.35, int(r.integers(1_000_000)))[:len(tt)] * np.exp(-tt * 380)
        thump = np.sin(2 * np.pi * r.uniform(60, 110) * tt) * np.exp(-tt * 30) * .5
        out[i:i + len(tt)] += (pew + click + thump) * a
        t += r.exponential(1 / rate)
    out = out[:_n(dur)]
    return room(fade(norm(filt(out, 40, 9000)), .002, .1), .25, .9)


def scrape(dur=2.0, seed=10, grit=1.0):
    """Stone dragged over mud or gravel: low grinding noise with stick-slip judder."""
    r = _rng(seed)
    judder = _slow(dur, 18, seed, .3, 1) * (1 + .5 * np.sign(np.sin(2 * np.pi * r.uniform(9, 14) * _t(dur))))
    out = filt(noise(dur, seed, 1), 70, 900) * judder + filt(noise(dur, seed + 1), 1500, 5000) * _slow(dur, 25, seed + 2, 0, .25) * grit
    return fade(norm(out), .15, .3)



def printer(dur=1.6, seed=11, lines=6):
    """Thermal receipt printer: a motor whine with a dot-line chatter, then the paper tear-off rasp.
    lines: print bursts across dur. Use for tickets, receipts, fax and label printers."""
    r = _rng(seed)
    t = _t(dur)
    motor = filt(noise(dur, seed), 900, 3200) * .25 + .2 * np.sin(2 * np.pi * (410 + 30 * np.sin(2 * np.pi * 3 * t)) * t)
    gate = np.zeros(len(t))
    for k in range(lines):
        a, b = k / lines * dur, (k + .72) / lines * dur
        gate[_n(a):_n(b)] = 1
    chatter = np.sign(np.sin(2 * np.pi * r.uniform(170, 210) * t)) * .5 + .5
    dots = filt(noise(dur, seed + 1), 2500, 9000) * chatter
    out = (motor * .6 + dots) * sosfiltfilt(butter(1, 60, "low", fs=SR, output="sos"), gate)
    return fade(norm(out), .01, .06)


def marker_squeak(dur=.3, seed=12, dry=0.0):
    """A felt marker on a whiteboard. dry 0..1 turns the squeak into a scratchy hiss as the ink runs out."""
    r = _rng(seed)
    t = _t(dur)
    f = r.uniform(1900, 2600) * (1 + .12 * np.sin(2 * np.pi * r.uniform(5, 9) * t))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 - dry)
    hiss = filt(noise(dur, seed), 2500, 9000) * (.25 + .9 * dry)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** .5
    return fade(norm((tone * .6 + hiss) * env), .01, .03)


def paper_slide(dur=1.0, seed=13):
    """Paper slid across a floor or table: a soft, bright shuffle."""
    return fade(norm(filt(noise(dur, seed, 1), 1200, 7000) * _slow(dur, 14, seed, .4, 1)), .06, .2)

def applause(dur, rate=14.0, seed=14, muffled=0.0):
    """A crowd clapping: many short claps at random. muffled 0..1 puts it behind a curtain or wall."""
    r = _rng(seed)
    out = np.zeros(_n(dur) + 2000, np.float32)
    for _ in range(int(dur * rate * 12)):
        i = r.integers(0, _n(dur))
        L = int(r.integers(300, 900))
        out[i:i + L] += r.standard_normal(L) * np.exp(-np.arange(L) / r.uniform(60, 160)) * r.uniform(.3, 1)
    out = filt(out[:_n(dur)], 500, 7000) + filt(noise(dur, seed + 1, 1), 300, 3000) * .25
    if muffled:
        out = filt(out, hi=6000 + (700 - 6000) * muffled, order=3) * (1 - .3 * muffled)
    return fade(norm(out), .3, .6)


def clap(seed=0, people=1, spread=.018, room_wet=.18):
    """One hand clap, or a crowd clapping in unison (people > 1, each a few ms off the beat):
    a slow clap you can count, unlike applause. Each palm-on-palm is a short body thump plus a bright crack."""
    r = _rng(seed + 400)
    d = .45
    out = np.zeros(_n(d), np.float32)
    for k in range(max(1, people)):
        off = 0 if k == 0 else int(abs(r.normal(0, spread)) * SR)
        L = int(r.integers(900, 1500))
        tt = np.arange(L) / SR
        crack = r.standard_normal(L) * np.exp(-tt * r.uniform(110, 170))
        body = np.sin(2 * np.pi * r.uniform(170, 260) * tt) * np.exp(-tt * 60) * .6
        c = filt(crack, r.uniform(700, 1100), r.uniform(3500, 6000)) + body
        out[off:off + L] += c[:max(0, min(L, len(out) - off))] * r.uniform(.7, 1.0)
    out = room(norm(out), room_wet, .5)
    return fade(norm(out)[:_n(d)], .0005, .15)


def twang(f=180, dur=1.2, seed=15):
    """A taut string plucked or yanked: a bright pitched ring that bends down a little."""
    t = _t(dur)
    ph = 2 * np.pi * np.cumsum(f * (1 + .06 * np.exp(-t * 9))) / SR
    out = sum(a * np.sin(ph * m) * np.exp(-t * (3 + m)) for m, a in ((1, 1), (2, .5), (3, .3), (5, .15)))
    out += filt(noise(dur, seed), 2000, 8000) * np.exp(-t * 60) * .5
    return fade(norm(out), .001, .2)


def snip(seed=16):
    """Scissors closing through a cord: a metal scrape and a sharp click."""
    t = _t(.25)
    sc = filt(noise(.25, seed), 2500, 9000) * np.exp(-((t - .05) / .04) ** 2) * .6
    k = np.zeros(len(t))
    i, tt = _n(.09), _t(.08)
    k[i:i + len(tt)] = (np.sin(2 * np.pi * 3100 * tt) + .7 * np.sin(2 * np.pi * 4700 * tt)) * np.exp(-tt * 70)
    return fade(norm(sc + k), .001, .05)


def whoosh(dur=.6, seed=17, lo=200, hi=2500):
    """Something fast through the air: a filtered noise swell."""
    k = np.linspace(0, 1, _n(dur))
    return fade(norm(filt(noise(dur, seed, 1), lo, hi) * np.sin(np.pi * k ** .7) ** 2), .01, .05)


def piano(notes, dur, seed=18):
    """Soft studio piano. notes: [(time, midi note, velocity)]."""
    out = np.zeros(_n(dur) + _n(4), np.float32)
    t = _t(4)
    for at, m, v in notes:
        f = 440 * 2 ** ((m - 69) / 12)
        x = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * (1.2 + h * .8)) for h, a in ((1, 1), (2, .45), (3, .2), (4, .1)))
        i = _n(at)
        out[i:i + len(x)] += x * np.minimum(t / .004, 1) * v
    return room(fade(norm(out[:_n(dur)]), .01, .5), .25, .8)


# ---------- mixing ----------

def surf(dur, seed=19, rate=.11, calm=0.0):
    """Waves on a shore or rocks: slow swells that break into a hiss and drain back.
    rate: waves per second (about .08 to .15). calm 0..1 softens it to lapping water."""
    r = _rng(seed)
    t = _t(dur)
    env = np.zeros(len(t))
    k = -r.uniform(1, 4)            # a wave is already breaking at the start
    while k < dur + 2:
        s = (t - k) * rate
        s = np.maximum(s, 0)
        env += s ** .35 * np.exp(-s * 3.2) * r.uniform(.6, 1)
        k += r.uniform(.7, 1.3) / rate
    body = filt(noise(dur, seed, 1), 90, 1400) * env
    hiss = filt(noise(dur, seed + 1), 1800, 9000) * np.clip(env - .25, 0, None) * (1.4 - calm)
    lap = filt(noise(dur, seed + 2, 1), 200, 900) * _slow(dur, 1.6, seed + 3, .1, 1) ** 3 * calm
    return norm(fade(body + hiss + lap * 2, .8, .8))


def foghorn(dur=3.2, f=92, seed=20):
    """Distant diaphone fog signal: a low reedy blast with a falling grunt at the end. Use at -12 dB or lower."""
    t = _t(dur)
    pitch = f * (1 - .18 * np.clip((t - dur * .82) / (dur * .18), 0, 1))
    ph = 2 * np.pi * np.cumsum(pitch) / SR
    tone = sum(np.sin(ph * k) / k ** .7 for k in range(1, 9))
    env = np.clip(t / .25, 0, 1) * np.clip((dur - t) / .4, 0, 1)
    out = filt(tone * env, 50, 900)
    return norm(room(norm(out), .9, 2.2, seed), .9)


def gull(seed=21, calls=3):
    """A herring gull's falling cry, repeated: shores, harbours, dawn over water."""
    r = _rng(seed)
    parts = []
    for i in range(calls):
        d = r.uniform(.28, .45)
        t = _t(d)
        f = r.uniform(1500, 1800) * (1 - .35 * t / d) + 120 * np.sin(2 * np.pi * 28 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        v = (np.sin(ph) + .5 * np.sin(2 * ph) + .25 * np.sin(3 * ph)) * np.sin(np.pi * t / d) ** .6
        parts += [v, np.zeros(_n(r.uniform(.08, .2)))]
    out = np.concatenate(parts)
    return norm(room(norm(filt(out, 600, 7000)), .35, .9, seed), .9)


def typewriter(seed=22, bell=False):
    """One typewriter key strike (sharp clack plus the type bar's ring); bell=True adds the end-of-line ding."""
    r = _rng(seed)
    n = _n(.12)
    clack = filt(noise(.12, seed), 1200, 7000) * np.exp(-np.arange(n) / (SR * .006))
    thud = np.sin(2 * np.pi * r.uniform(170, 220) * np.arange(n) / SR) * np.exp(-np.arange(n) / (SR * .02))
    out = clack + .6 * thud
    if bell:
        out = np.concatenate([out, ding(2600)[:_n(.9)] * .5])
    return norm(out).astype(np.float32)

def clink(seed=23, hollow=1.0):
    """A hollow aluminium tube (relay baton, pipe) hitting a hard floor: a click and an inharmonic ring."""
    r = _rng(seed)
    t = _t(.9)
    v = r.uniform(.96, 1.04)
    ring = sum(a * np.sin(2 * np.pi * f * v * t + r.uniform(0, 6)) * np.exp(-t * d)
               for f, a, d in ((1180, 1, 9), (3240, .55, 14), (5950, .3, 22), (8300, .15, 30)))
    click = filt(r.standard_normal(len(t)) * np.exp(-t * 300), 1500, 9000)
    return fade(norm(ring * hollow * .6 + click), .0005, .2)


def slap(seed=24):
    """Two palms meeting, a relay handoff or a clap: a dry broadband crack with a little body."""
    r = _rng(seed)
    t = _t(.25)
    crack = filt(r.standard_normal(len(t)) * np.exp(-t * 160), 700, 7000)
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 45) * .5
    return fade(norm(crack + body), .0003, .08)


def breaker(seed=25):
    """A heavy electrical lever thrown: a metal clunk, a click, a short relay buzz."""
    r = _rng(seed)
    t = _t(.7)
    clunk = np.sin(2 * np.pi * 95 * t) * np.exp(-t * 18) + filt(r.standard_normal(len(t)) * np.exp(-t * 60), 300, 3000) * .6
    clunk += sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 25) * .2 for f in (640, 1330))
    buzz = np.sign(np.sin(2 * np.pi * 120 * t)) * np.exp(-((t - .08) / .05) ** 2) * .25
    return fade(norm(clunk + filt(buzz, 200, 4000)), .0005, .2)


def whistle(dur=.7, seed=26, f=3050):
    """A coach's pea whistle: a bright tone with a fast trill and breath."""
    r = _rng(seed)
    t = _t(dur)
    trill = .5 + .5 * np.sin(2 * np.pi * 26 * t)
    ph = 2 * np.pi * np.cumsum(f * (1 + .03 * trill)) / SR
    tone = np.sin(ph) * (.55 + .45 * trill) + .2 * np.sin(2 * ph)
    breath_ = filt(r.standard_normal(len(t)), 2000, 8000) * .15
    env = np.clip(t / .03, 0, 1) * np.clip((dur - t) / .08, 0, 1)
    return norm((tone + breath_) * env)


def skitter(dur=2.0, rate=14.0, seed=27, speedup=1.0):
    """Many soft fingertips pattering across a floor; rate in taps a second, speedup multiplies it by the end."""
    r = _rng(seed)
    out = np.zeros(_n(dur))
    t = 0.0
    while t < dur - .05:
        i = _n(t)
        n = _n(.03)
        tap = filt(r.standard_normal(n) * np.exp(-np.arange(n) / r.uniform(40, 120)), 400, 3500) * r.uniform(.3, 1)
        out[i:i + n] += tap[:len(out) - i]
        t += 1 / (rate * (1 + (speedup - 1) * t / dur)) * r.uniform(.6, 1.4)
    return norm(out)


def ratchet(dur=1.0, rate=9.0, seed=28, speedup=1.0):
    """A roll-up door's pawl clicking (or any ratchet): hard short ticks; speedup > 1 makes them run faster,
    for a door creeping shut on its own."""
    r = np.random.default_rng(seed)
    out, t = np.zeros(_n(dur), np.float32), 0.0
    while t < dur - .03:
        i, k = _n(t), _n(.012)
        tick = filt(r.standard_normal(k) * np.exp(-np.arange(k) / 60), 1800, 7000) * r.uniform(.6, 1)
        body = np.sin(2 * np.pi * r.uniform(900, 1300) * np.arange(k) / SR) * np.exp(-np.arange(k) / 90) * .5
        out[i:i + k] += (tick + body)[:len(out) - i]
        t += 1 / (rate * (1 + (speedup - 1) * t / dur)) * r.uniform(.85, 1.15)
    return norm(out)


def rollup(dur=1.2, seed=29):
    """A roll-up (truck or garage) door moving: slat clatter over a low metal rumble. Follow it with slam()."""
    rum = filt(noise(dur, seed, 1), 40, 260) * .7
    clat = ratchet(dur, 16, seed) * .5
    n = _n(dur)
    env = np.minimum(1, np.arange(n) / _n(.05)) * np.minimum(1, (n - np.arange(n)) / _n(.08))
    return norm((norm(rum) + clat) * env)



def tear(dur=.7, seed=30):
    """Cloth ripping: dense crackle over a hiss. Short (.2 s) for tugs, long (.9 s) for a coat torn away."""
    r = _rng(seed)
    n = _n(dur)
    clicks = np.zeros(n)
    for _ in range(int(dur * 260)):
        k = int(r.beta(1.2, 2.5) * max(1, n - 400))
        clicks[k:k + 300] += r.standard_normal(300)[:len(clicks[k:k + 300])] * np.exp(-np.arange(len(clicks[k:k + 300])) / 40) * r.uniform(.3, 1)
    body = filt(r.standard_normal(n), 1500, 7000) * np.exp(-np.arange(n) / (SR * dur * .5)) * .5
    return fade(norm(filt(clicks, 900, 9000) + body), .002, .1).astype(np.float32)


def bell(dur=5.0, f=196, seed=31):
    """One toll of a church bell (inharmonic partials, long decay, a little room)."""
    t = _t(dur)
    parts = [(.5, 1, 1.2), (1, .8, 2.2), (1.19, .5, 2.6), (1.5, .4, 3), (2, .35, 3.4), (2.74, .2, 4), (3.0, .15, 4.4)]
    a = sum(g * np.sin(2 * np.pi * f * m * t) * np.exp(-t * d / 2.2) for m, g, d in parts) * np.minimum(1, t / .004)
    return room(norm(a).astype(np.float32), .35)


def murmur(dur, voices=7, seed=32):
    """A crowd praying or whispering under its breath, no words. As a bed it can cut dead for a reveal."""
    r = _rng(seed)
    n = _n(dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for v in range(voices):
        x = filt(r.standard_normal(n), 250 + 60 * v, 900 + 80 * v)
        env = (.5 + .5 * np.sin(2 * np.pi * (3.2 + r.uniform(-.6, .8)) * t + r.uniform(0, 6))) ** 2
        phrase = (.5 + .5 * np.sin(2 * np.pi * r.uniform(.12, .25) * t + r.uniform(0, 6))) ** 1.5
        out += x * env * phrase
    return norm(filt(out, 180, 1600)).astype(np.float32)

def china_tap(seed=0, f=3150, hard=1.0):
    """A spoon or fingernail tapping a china cup or mug: a tiny click and a bright, fast-dying ring.
    Lower f (about 2400) and hard for a thick mug tapped with a finger."""
    r = _rng(seed)
    t = _t(.8)
    v = r.uniform(.98, 1.02)
    ring = sum(a * np.sin(2 * np.pi * f * m * v * t + r.uniform(0, 6)) * np.exp(-t * d) for m, a, d in ((1, 1, 11), (2.32, .45, 18), (4.1, .2, 30)))
    click = filt(r.standard_normal(len(t)) * np.exp(-t * 900), 2500, 12000)
    return fade(norm(ring * .7 * hard + click * .5), .0003, .15).astype(np.float32)


def engine(dur, seed=0, f=38, rise=.35):
    """A truck or van engine pulling away: a low firing pulse and rumble whose pitch climbs by `rise`."""
    t = _t(dur)
    ph = 2 * np.pi * np.cumsum(f * (1 + rise * np.clip(t / dur, 0, 1))) / SR
    pulse = np.sign(np.sin(ph)) * .3 + np.sin(ph * 2) * .4
    rum = filt(noise(dur, seed, 1), 30, 220)
    return fade(norm(filt(pulse, 30, 400) + norm(rum) * .6), .05, .3).astype(np.float32)


def shutter(seed=33, slow=1.0):
    """A mechanical camera shutter: a dry spring clack, the blades, a softer return click.
    slow > 1 stretches the gap, like an old plate camera on a long exposure."""
    r = _rng(seed)
    out = np.zeros(_n(.35 * slow + .12), np.float32)

    def click(at, gain, lo, hi, dec):
        d = _n(.05)
        c = filt(r.standard_normal(d).astype(np.float32), lo, hi) * np.exp(-np.arange(d) / (SR * dec))
        i = _n(at)
        out[i:i + d] += c[:len(out) - i] * gain

    click(0, 1.0, 1200, 9000, .004)
    click(.012, .35, 3000, 11000, .008)                    # the blades
    click(.10 * slow, .55, 900, 6500, .005)                # the return
    return fade(norm(out, .9), .001, .02)


def brook(dur, seed=34, size=1.0):
    """A small stream over stones: steady wash plus random bubbling plinks. size < 1 is a trickle,
    > 1 a beck with a little waterfall."""
    r = _rng(seed)
    wash = filt(noise(dur, seed, 1), 250, 2500 + 1500 * size) * (.55 + .25 * _slow(dur, 1.3, seed + 1))
    out = norm(wash) * .5
    t = _t(dur)
    for _ in range(int(dur * 22 * size)):
        i = r.integers(0, len(out) - _n(.06))
        f0 = r.uniform(500, 1600)
        d = _n(r.uniform(.02, .05))
        tt = np.arange(d) / SR
        out[i:i + d] += (np.sin(2 * np.pi * (f0 + 2500 * tt / tt[-1]) * tt) * np.exp(-tt * 70) * r.uniform(.05, .18)).astype(np.float32)
    if size > 1:
        out += norm(filt(noise(dur, seed + 2, 0), 1500, 8000)) * .12 * (size - 1)
    return fade(norm(out, .8), .3, .3).astype(np.float32)



def splash(dur=1.6, seed=35, size=1.0):
    """Something breaking up through water (or falling in): a broadband slap, a spray hiss and
    falling droplet plinks. size scales weight and length. Use for holes in ice, pools, rivers."""
    r = _rng(seed)
    n = _n(dur)
    t = _t(dur)
    slap = filt(noise(dur, seed, 1), 120, 3000) * np.exp(-t * 18 / size) * 1.2
    body = np.sin(2 * np.pi * (70 + 40 * np.exp(-t * 8)) * t) * np.exp(-t * 10 / size) * .6 * size
    hiss = filt(noise(dur, seed + 1), 1500, 9000) * np.exp(-t * 4 / size) * np.minimum(t / .02, 1) * .45
    out = slap + body + hiss
    for _ in range(int(26 * size)):                     # droplets coming back down
        at = r.uniform(.12, dur * .85)
        i, f = _n(at), r.uniform(900, 2600)
        tt = _t(.06)
        drop = np.sin(2 * np.pi * np.cumsum(f * (1 + 1.2 * tt / .06)) / SR) * np.exp(-tt * 70) * r.uniform(.05, .2)
        out[i:i + len(drop)] += drop[:max(0, n - i)]
    return room(fade(norm(out), .001, .3), .2, .7)


def slosh(dur, seed=36, busy=1.0):
    """Water moving round someone treading water: low churning noise with lapping swells."""
    t = _t(dur)
    w = filt(noise(dur, seed, 1), 150, 1800) * _slow(dur, 1.6 * busy, seed, .15, 1)
    w += filt(noise(dur, seed + 1), 1800, 6000) * _slow(dur, 3.5 * busy, seed + 2, 0, .35)
    return fade(norm(w), .2, .3)


def ice_sing(dur=2.5, seed=37, f0=2400, f1=180):
    """A frozen lake 'singing': a long descending laser-like 'pew' with a boom under it, the sound
    big ice sheets make as they shift. Eerie and real; use sparsely in a bed."""
    t = _t(dur)
    f = f1 + (f0 - f1) * np.exp(-t * 2.2)
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) * np.exp(-t * 1.6) * np.minimum(t / .01, 1)
    tone += .35 * np.sin(ph * 1.98 + 1) * np.exp(-t * 2.4)
    boom = np.sin(2 * np.pi * 42 * t) * np.exp(-t * 3) * .7
    return room(fade(norm(tone * .6 + boom + filt(noise(dur, seed), 50, 400) * np.exp(-t * 4) * .4), .002, .6), .55, 2.2)


class Mix:
    def __init__(self, dur):
        self.n, self.dur = _n(dur), dur
        self.v, self.b, self.f = (np.zeros(self.n, np.float32) for _ in range(3))
        self.quiet = []

    def _add(self, bus, a, at, gain):
        i = _n(at) if at > 0 else 0
        if i >= self.n:
            return
        a = a[:self.n - i]
        bus[i:i + len(a)] += a * db(gain)

    def voice(self, a, at=0.0, gain=0.0):
        self._add(self.v, a, at, gain)

    def bed(self, a, gain=-6.0, at=0.0):
        """Ambience and music. It ducks under the voice."""
        self._add(self.b, a, at, gain)

    def fx(self, a, at, gain=-6.0):
        """Sounds tied to the picture. They duck a little."""
        self._add(self.f, a, at, gain)

    def silence(self, t0, t1, f=.05, keep_fx=False):
        """Cut the bed (and the fx unless keep_fx) between t0 and t1. keep_fx lets one sound
        play alone in the hush, such as paper scraping in a silent room."""
        self.quiet.append((t0, t1, f, keep_fx))

    def render(self, voice_over_bed=11.0):
        """Mix with the voice held voice_over_bed dB above the bed while it speaks."""
        env = np.sqrt(sosfiltfilt(butter(1, 5, "low", fs=SR, output="sos"), self.v.astype(np.float64) ** 2).clip(0))
        talk = np.clip(env / .03, 0, 1).astype(np.float32)
        on = talk > .5
        rms = lambda a, m: 20 * np.log10(np.sqrt(np.mean(a[m] ** 2)) + 1e-9) if m.any() else -90.0
        bed = self.b * (1 - .45 * talk)
        if on.any() and np.abs(self.b).max() > 0:
            bed *= db(rms(self.v, on) - voice_over_bed - rms(bed, on))
        fx = self.f * (1 - .25 * talk)
        g = np.ones(self.n, np.float32)
        gf = np.ones(self.n, np.float32)
        t = np.arange(self.n) / SR
        for q in self.quiet:
            t0, t1, f = q[:3]
            cut = 1 - np.clip((t - t0) / f, 0, 1) * np.clip((t1 - t) / .02, 0, 1)
            g *= cut
            if not (len(q) > 3 and q[3]):
                gf *= cut
        self.stats = dict(voice_over_bed=round(float(rms(self.v, on) - rms(bed * g, on)), 1),
                          voice_over_all=round(float(rms(self.v, on) - rms(bed * g + fx * gf, on)), 1))
        return (self.v + bed * g + fx * gf).astype(np.float32)

    def master(self, path, lufs=-16.0, peak=-1.2, **kw):
        a = self.render(**kw)
        a = filt(a, 28)
        for _ in range(3):                                  # loudness, then peaks, then check
            a = limit(a * db(np.clip(lufs - loudness(a)["lufs"], -40, 40)), peak)
        stereo = np.stack([a, a], 1)
        w = filt(self.b, 300)                               # slight width on the bed only
        d = _n(.011)
        side = np.concatenate([np.zeros(d, np.float32), w[:-d]]) * .03
        stereo[:, 0] += side
        stereo[:, 1] -= side
        sf.write(path, np.clip(stereo, -1, 1), SR, subtype="PCM_24")
        return {**loudness(path), **self.stats}


def limit(a, ceiling=-1.2):
    """Look-ahead limiter. The ceiling is set for true peak with a small margin."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    c = db(ceiling - .3)
    up = np.abs(resample_poly(a, 4, 1))[:len(a) * 4].reshape(-1, 4).max(1)
    need = np.minimum(1, c / np.maximum(up, 1e-9))
    w = _n(.004)
    g = -maximum_filter1d(-need, 2 * w + 1)
    return (a * uniform_filter1d(g, w)).astype(np.float32)


def loudness(x):
    """Integrated loudness and true peak of an array or any audio or video file."""
    tail = ["-af", "ebur128=peak=true", "-f", "null", "-"]
    if isinstance(x, np.ndarray):
        p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-"] + tail,
                           input=np.repeat(x.astype("<f4"), 2).tobytes(), capture_output=True)
    else:
        p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(x), "-vn"] + tail, capture_output=True)
    s = p.stderr.decode(errors="ignore").split("Summary:")[-1]
    get = lambda k: float(s.split(k)[1].split()[0])
    return dict(lufs=get("I:"), lra=get("LRA:"), peak=get("Peak:"))
