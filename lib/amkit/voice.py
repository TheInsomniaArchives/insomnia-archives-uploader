"""Kokoro narration with real word times, following the log's voice lessons:
full-quality model, misaki phonemes (never espeak), light compression, a little room.

    V = Voice("/tmp/kk")                    # folder with the model; setup.sh fills it
    take = V.speak([
        Line("Tess", "There were three tents.", voice="af_bella", speed=.95, gap=.4),
        Line("Dad",  "Who set up the third one?", voice="am_michael", fx="phone"),
    ], say={"Fenwick": "fˈɛnwɪk"})
    take.audio (48 kHz mono), take.words [(word, start, end)], take.lines [(who, start, end)]
"""
import os
from dataclasses import dataclass
import numpy as np
from .audio import SR, compress, room, FX, resample

_PUNCT = ".,!?;:\u2026\""     # kept after a word given in say=, so its pause survives
BLEND_HELP = 'voice can be a name or a blend such as {"am_onyx": .65, "am_michael": .35}'


@dataclass
class Line:
    who: str
    text: str
    voice: object = "am_onyx"
    speed: float = .93
    gap: float = .32            # silence after the line, seconds
    fx: str = None              # phone, radio, whisper, far, door
    semitones: float = 0        # pitch shift, for children and creatures
    pause: float = .25          # Kokoro's pause at a full stop inside the line; .12 tightens a two-sentence line


@dataclass
class Take:
    audio: np.ndarray
    words: list
    lines: list


def timed_model(folder):
    """Copy of the model that also outputs phoneme durations (made once)."""
    src, dst = os.path.join(folder, "kokoro-v1.0.onnx"), os.path.join(folder, "kokoro-dur.onnx")
    if not os.path.exists(dst):
        import onnx
        m = onnx.load(src)
        m.graph.node.append(onnx.helper.make_node("Cast", ["/encoder/Clip_output_0"], ["duration"], to=1))
        m.graph.output.append(onnx.helper.make_tensor_value_info("duration", onnx.TensorProto.FLOAT, None))
        onnx.save(m, dst + ".tmp")
        os.replace(dst + ".tmp", dst)
    return dst


class Voice:
    def __init__(self, folder):
        from kokoro_onnx import Kokoro
        from misaki import en
        self.k = Kokoro(timed_model(folder), os.path.join(folder, "voices-v1.0.bin"))
        self.us, self.gb = en.G2P(trf=False, british=False, fallback=None), None

    def style(self, v):
        if isinstance(v, str):
            return self.k.get_voice_style(v)
        tot = sum(v.values())
        return sum(self.k.get_voice_style(n) * (w / tot) for n, w in v.items())

    def phonemes(self, text, say=None, british=False):
        """Phonemes per written word. Unknown names raise, so nothing is mispronounced
        by guesswork: add them to say={"Name": "phonemes"}."""
        if british and self.gb is None:
            from misaki import en
            self.gb = en.G2P(trf=False, british=True, fallback=None)
        g = self.gb if british else self.us
        say = {k.lower(): v for k, v in (say or {}).items()}
        src = " ".join(f"[{w.rstrip(_PUNCT)}](/{say[_bare(w)]}/)" + w[len(w.rstrip(_PUNCT)):] if _bare(w) in say else w for w in text.split())
        try:
            g.fallback = None
            _, toks = g(src)
        except TypeError:
            bad = []
            for w in text.split():
                if _bare(w) in say:
                    continue
                try:
                    g(w)
                except TypeError:
                    bad.append(_bare(w))
            raise ValueError(f"no pronunciation for {bad or text!r}; add it to say={{...}} in Kokoro phonemes") from None
        return "".join((t.phonemes or "") + t.whitespace for t in toks).strip()

    def line(self, ln, say=None):
        """One line: (audio at 48 kHz, word times from 0)."""
        first = ln.voice if isinstance(ln.voice, str) else max(ln.voice, key=ln.voice.get)
        ph = self.phonemes(ln.text, say, first.startswith("b"))
        a, sr, tm = self.k.create_timed(ph, self.style(ln.voice), ln.speed, is_phonemes=True, sentence_pause=ln.pause)
        words = _words(ln.text.split(), tm, len(a) / sr)
        a = resample(np.asarray(a, np.float32), sr, SR)
        if ln.semitones:
            import librosa
            a = librosa.effects.pitch_shift(a, sr=SR, n_steps=ln.semitones).astype(np.float32)
        a = a / (np.sqrt(np.mean(a[np.abs(a) > .01] ** 2)) + 1e-6) * .12     # same loudness for everyone
        a = compress(a)
        a = FX[ln.fx](a) if ln.fx else room(a, .06)
        return a, words

    def speak(self, lines, say=None, start=.0, trim=False):
        """trim=True cuts the silence Kokoro leaves before and after each line (up to about .5 s
        at the end), so each Line.gap is the real pause and word times stay matched."""
        out, words, spans, t = [np.zeros(int(start * SR), np.float32)], [], [], start
        for ln in lines:
            a, w = self.line(ln, say)
            if trim:
                a, w = trim_silence(a, w)
            words += [(x, s + t, e + t) for x, s, e in w]
            spans.append((ln.who, round(t, 3), round(t + len(a) / SR, 3)))
            out += [a, np.zeros(int(ln.gap * SR), np.float32)]
            t += len(a) / SR + int(ln.gap * SR) / SR
        return Take(np.concatenate(out), words, spans)


def trim_silence(a, words, floor_db=-42, keep=.04):
    """Cut leading and trailing silence from one line, shifting its word times to match.
    The last word's end is clipped to the real end of the sound."""
    env = np.abs(a)
    k = max(1, int(.01 * SR))
    env = np.convolve(env, np.ones(k) / k, "same")
    on = np.flatnonzero(env > np.abs(a).max() * 10 ** (floor_db / 20))
    if not len(on):
        return a, words
    i0 = max(0, on[0] - int(keep * SR)); i1 = min(len(a), on[-1] + int(keep * SR))
    a = a[i0:i1].copy()
    a[:int(.005 * SR)] *= np.linspace(0, 1, int(.005 * SR))
    a[-int(.02 * SR):] *= np.linspace(1, 0, int(.02 * SR))
    d, end = i0 / SR, len(a) / SR
    words = [(x, max(0, s - d), min(end, e - d)) for x, s, e in words]
    return a, words


def _bare(w):
    return w.strip(".,!?;:\u2026\"'\u201c\u201d()").lower()


def _words(texts, timing, dur):
    """Match written words to spoken phoneme groups; spaces separate the words."""
    groups, cur = [], []
    for p in timing or []:
        s = getattr(p, "phoneme", getattr(p, "text", ""))
        if s == " ":
            if cur:
                groups.append(cur); cur = []
        elif s not in ".,!?;:\u2014\u2026\"()\u201c\u201d":
            cur.append(p)
    if cur:
        groups.append(cur)
    texts = [t for t in texts if _bare(t)] if any(not _bare(t) for t in texts) else texts
    if len(groups) == len(texts):
        return [(w, g[0].start, g[-1].end) for w, g in zip(texts, groups)]
    a, b = (groups[0][0].start, groups[-1][-1].end) if groups else (.03, dur - .05)
    n = [len(w) + 1.5 for w in texts]                       # fallback: share time by length
    out, t = [], a
    for w, k in zip(texts, n):
        d = (b - a) * k / sum(n)
        out.append((w, t, t + d * .95))
        t += d
    return out
