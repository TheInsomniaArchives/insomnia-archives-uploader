"""Rendering: one encoded file per shot, several shots at once, then join.

A shot is a function draw(ctx, t) with t from the start of the shot, plus how to finish it:
    shots = [Shot("hook", 2.4, draw_hook, light=mask), Shot("walk", 3.1, draw_walk)]
    render(shots, "out", captions=caps)           # out/video.mp4
    mux("out/video.mp4", "audio.wav", "After Midnight Ep33 - Title.mp4")
    stills(shots, "sheet.jpg", captions=caps)     # look at this BEFORE rendering
"""
import multiprocessing as mp
import os
import subprocess
from dataclasses import dataclass
import cv2
import numpy as np
from .core import W, H, FPS, Boil, surface, to_np, from_np
from .fx import finish


@dataclass
class Shot:
    name: str
    dur: float
    draw: object                    # draw(ctx, t)
    light: object = None            # light_mask(...)
    gain: object = None             # function of t, such as flicker
    vig: float = .55
    grain: float = 3.6
    post: object = None             # post(bgr, t) -> bgr, for glitches; captions go on after
    boil: float = 1.0


def frame(shot, t, t0=0.0, captions=None, note=None):
    """One finished BGR frame. t0 is when the shot starts in the episode."""
    Boil.at(t, shot.boil)
    s, ctx = surface()
    ctx.set_source_rgb(0, 0, 0)
    ctx.paint()
    shot.draw(ctx, t)
    f = finish(s, t0 + t, shot.light, shot.vig, shot.grain, shot.gain(t) if shot.gain else 1.0)
    if shot.post:
        f = shot.post(f, t)
    if captions or note:
        o, c = surface()
        if captions:
            captions.draw(c, t0 + t)
        if note:
            note(c, t0 + t)
        a = to_np(o)
        rows = np.flatnonzero(a[:, :, 3].any(1))
        if len(rows):
            y0, y1 = rows[0], rows[-1] + 1
            q = a[y0:y1]
            k = 255 - q[:, :, 3:4].astype(np.uint16)
            f[y0:y1] = ((f[y0:y1] * k + 127) // 255 + q[:, :, :3]).clip(0, 255).astype(np.uint8)
    return f


def _encode(args):
    shot, t0, n, path, captions, note, crf = args
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-maxrate", "9M", "-bufsize", "18M",
                          "-pix_fmt", "yuv420p", "-g", "60", "-threads", "1", path], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(shot, i / FPS, t0, captions, note).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"encoding {shot.name} failed")
    return path


def starts(shots):
    """Frame-exact (start, frames) of every shot, so picture and sound cannot drift."""
    out, t = [], 0.0
    for s in shots:
        a, b = round(t * FPS), round((t + s.dur) * FPS)
        out.append((a / FPS, b - a))
        t += s.dur
    return out


_JOB = None


def _run(i):
    return _encode(_JOB[i])


def render(shots, folder, captions=None, note=None, crf=24, workers=None, only=None):
    """only: names of shots to redo after a fix; the others are reused."""
    global _JOB
    os.makedirs(folder, exist_ok=True)
    st = starts(shots)
    paths = [os.path.join(folder, f"{i:02d}_{s.name}.mp4") for i, s in enumerate(shots)]
    jobs = [(s, a, n, p, captions, note, crf) for s, (a, n), p in zip(shots, st, paths)
            if only is None or s.name in only or not os.path.exists(p)]
    jobs.sort(key=lambda j: -j[2])
    _JOB = jobs
    with mp.get_context("fork").Pool(workers or os.cpu_count()) as pool:    # fork: draw functions need no pickling
        for p in pool.imap_unordered(_run, range(len(jobs)), chunksize=1):
            print("done", os.path.basename(p), flush=True)
    lst = os.path.join(folder, "list.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.abspath(p)}'\n" for p in paths)
    out = os.path.join(folder, "video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out], check=True)
    return out


def mux(video, audio, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out], check=True)
    mb = os.path.getsize(out) / 1e6
    if mb >= 100:
        raise RuntimeError(f"{out} is {mb:.0f} MB; GitHub and the upload need it under 100 MB")
    return round(mb, 1)


def stills(shots, path, captions=None, note=None, at=(.12, .5, .88), width=300):
    """Contact sheet: start, middle and end of every shot."""
    cells = []
    for s, (t0, n) in zip(shots, starts(shots)):
        for k in at:
            f = cv2.resize(frame(s, k * s.dur, t0, captions, note), (width, width * H // W), interpolation=cv2.INTER_AREA)
            cv2.putText(f, f"{s.name} {t0 + k * s.dur:.1f}s", (8, 22), 0, .5, (0, 255, 255), 1, cv2.LINE_AA)
            cells.append(f)
    cols = min(len(cells), 6)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    cv2.imwrite(path, np.vstack([np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)]))
    return path
