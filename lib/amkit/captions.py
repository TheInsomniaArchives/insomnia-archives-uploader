"""Captions in the channel style: large Anton, white with a black outline, red key words.

    caps = Captions(words, red={"tent", "stood up"})
    caps.draw(ctx, t)             after every effect, last thing on the frame
words is [(word, start, end)], from amkit.voice or any aligner. Words appear as they
are spoken, so a reveal is never spoiled, and the line stays centred on them.
"""
import re
import cairocffi as cairo
from .core import W, clamp, ease, overshoot

WEAK = {"a", "an", "the", "of", "to", "in", "on", "at", "and", "or", "but", "my", "his", "her", "its", "our", "your",
        "their", "is", "was", "for", "with", "from", "that", "as", "if", "i", "by"}
norm = lambda w: re.sub(r"[^\w']", "", w.lower().replace("\u2019", "'"))


def group(words, max_words=5, max_chars=21, gap=.38):
    """Split into 2 to 5 word captions. Always breaks at sentence ends and pauses.
    Inside a sentence it picks the split with the fewest lone words, lines ending on
    a weak word such as "a" or "the", and lopsided lengths."""
    runs, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        if i + 1 == len(words) or re.search(r"[.!?\u2026]$", w[0]) or words[i + 1][1] - w[2] > gap:
            runs.append(cur)
            cur = []
    out = []
    for r in runs:
        n = len(r)
        best = [(0, 0)] + [(1e9, 0)] * n
        for j in range(1, n + 1):
            for i in range(max(0, j - max_words), j):
                g = r[i:j]
                chars = len(" ".join(x[0] for x in g))
                if chars > max_chars and j - i > 1:
                    continue
                cost = 1 + ((chars - 14) / 9) ** 2
                if j - i == 1 and n > 1:
                    cost += 3
                if j < n:
                    cost += 4 * (norm(g[-1][0]) in WEAK) - 1.2 * bool(re.search(r"[,;:\u2014-]$", g[-1][0]))
                if best[i][0] + cost < best[j][0]:
                    best[j] = (best[i][0] + cost, i)
        j, parts = n, []
        while j:
            parts.append(r[best[j][1]:j])
            j = best[j][1]
        out += parts[::-1]
    return out


class Captions:
    def __init__(self, words, red=(), y=1425, size=92, upper=True, max_width=900, groups=None, hold=.35):
        """groups: write your own as a list of word counts, e.g. [3, 2, 4], or leave None."""
        words = [tuple(w) for w in words]
        if groups:
            g, i = [], 0
            for n in groups:
                g.append(words[i:i + n]); i += n
            if i != len(words):
                raise ValueError(f"caption groups cover {i} words, the script has {len(words)}")
        else:
            g = group(words)
        self.y, self.size, self.upper, self.max_width = y, size, upper, max_width
        self.groups = []
        for k, ws in enumerate(g):
            end = ws[-1][2] + hold
            if k + 1 < len(g):
                end = min(end, g[k + 1][0][1])
            toks = [norm(w[0]) for w in ws]
            reds = [False] * len(ws)
            for phrase in red:
                p = [norm(x) for x in phrase.split()]
                for s in range(len(ws) - len(p) + 1):
                    if toks[s:s + len(p)] == p:
                        reds[s:s + len(p)] = [True] * len(p)
            self.groups.append((ws, reds, ws[0][1], end))

    def _font(self, ctx, size):
        ctx.select_font_face("Anton", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(size)

    def draw(self, ctx, t):
        for ws, reds, a, b in self.groups:
            if a <= t < b:
                break
        else:
            return
        txt = [(w[0].upper() if self.upper else w[0]) for w in ws]
        size = self.size
        self._font(ctx, size)
        sp = size * .23
        total = sum(ctx.text_extents(x)[4] for x in txt) + sp * (len(txt) - 1)
        if total > self.max_width:                          # shrink to stay clear of the buttons
            size *= self.max_width / total
            self._font(ctx, size)
            sp = size * .23
            total = sum(ctx.text_extents(x)[4] for x in txt) + sp * (len(txt) - 1)
        adv = [ctx.text_extents(x)[4] for x in txt]
        on = [w[1] - .02 for w in ws]                       # a lone "a" or "and" waits for its first real word
        lead = next((i for i, w in enumerate(ws) if norm(w[0]) not in WEAK), 0)
        on[:lead] = [on[lead]] * lead
        ks = [clamp((t - q) / .13) for q in on]
        # centred on what has been said so far, easing over as each word lands
        shown = sum((a + (sp if i else 0)) * ease(k * 1.6) for i, (a, k) in enumerate(zip(adv, ks)))
        x = W / 2 - shown / 2
        for s, k, a, red in zip(txt, ks, adv, reds):
            if k > 0:
                z = .82 + .18 * overshoot(k)
                ctx.save()
                ctx.translate(x + a / 2, self.y - size * .32)
                ctx.scale(z, z)
                ctx.move_to(-a / 2, size * .32)
                self._font(ctx, size)
                ctx.text_path(s)
                ctx.set_line_join(cairo.LINE_JOIN_ROUND)
                ctx.set_source_rgba(0, 0, 0, min(1, k * 2))
                ctx.set_line_width(size * .19)
                ctx.stroke_preserve()
                ctx.set_source_rgba(*((.93, .11, .12) if red else (1, 1, 1)), min(1, k * 2))
                ctx.fill()
                ctx.restore()
            x += a + sp

    def problems(self):
        out = []
        for ws, _, a, b in self.groups:
            s = " ".join(w[0] for w in ws)
            if b - a < .28:
                out.append(f"caption '{s}' is on screen only {b - a:.2f}s")
            if len(ws) > 1 and norm(ws[-1][0]) in WEAK and not re.search(r"[.!?,]$", ws[-1][0]):
                out.append(f"caption '{s}' ends on a weak word")
        if not 1300 <= self.y <= 1520:
            out.append(f"captions at y={self.y} are outside the safe area 1300 to 1520")
        return out


def corner_note(ctx, s, t, t0, dur=1.5):
    """The small PART 2 TOMORROW line on the last shot of a non-final part."""
    a = clamp((t - t0) / .3) * clamp((t0 + dur - t) / .1)
    if a <= 0:
        return
    ctx.select_font_face("Anton")
    ctx.set_font_size(44)
    s = "\u200a".join(s.upper())
    w = ctx.text_extents(s)[4]
    ctx.move_to(W / 2 - w / 2, 300)
    ctx.text_path(s)
    ctx.set_source_rgba(0, 0, 0, a * .8)
    ctx.set_line_width(9)
    ctx.stroke_preserve()
    ctx.set_source_rgba(.92, .92, .9, a)
    ctx.fill()
