"""Automatic checks for the mistakes flagged on past episodes.

    probe = Probe()                     wrap each figure: probe(fig, joints, t)
    print(probe.report())
    hand_sheet(shots, probes, "hands.jpg")   every hand at full size, to look at
The checks find mechanical faults. They do not replace watching the video.
"""
import math
import cv2
import numpy as np
from .core import W, H, FPS
from .rig import HEADS


class Probe:
    """Collects a figure's joints on every frame and looks for motion faults."""
    def __init__(self, name="shot"):
        self.name, self.rows, self.flags = name, [], []

    def __call__(self, fig, t):
        self.rows.append((t, dict(fig.joints), fig.name))
        self.flags += [(round(t, 2), p) for p in fig.problems]

    def report(self):
        out = []
        seen = {}
        for t, p in self.flags:
            key = p.split(" is ")[0].split(" bent ")[0]
            seen.setdefault(key, [t, t, p])[1] = t
        out += [f"{self.name} {a:.2f}-{b:.2f}s: {p}" for a, b, p in seen.values()]
        by = {}
        for t, J, n in self.rows:
            by.setdefault(n, []).append((t, J))
        for n, R in by.items():
            hd = R[0][1]["hd"]
            thigh, shin, up, fore = R[0][1]["bones"]
            for k in "LR":
                gaps = [abs(math.dist(J["el" + k], J["wr" + k])) for _, J in R]
                if max(gaps) > fore * 1.02 * max(J["hd"] for _, J in R) / hd:
                    out.append(f"{self.name}: {n} {k} forearm stretches")
                w = np.array([J["wr" + k] for _, J in R])
                ts = np.array([t for t, _ in R])
                if len(w) > 2:
                    d = np.linalg.norm(np.diff(w, axis=0), axis=1)
                    ok = np.diff(ts) < 1.5 / FPS
                    jump = np.where(ok & (d > .9 * hd))[0]
                    if len(jump):
                        out.append(f"{self.name}: {n} {k} hand jumps {d[jump[0]]:.0f}px in one frame at {ts[jump[0]]:.2f}s")
            pts = np.array([[*J["head"], *J["wrL"], *J["wrR"], *J["hip"]] for _, J in R])
            if len(R) > FPS and np.ptp(pts, axis=0).max() < .015 * hd:
                out.append(f"{self.name}: {n} hardly moves for {R[-1][0] - R[0][0]:.1f}s, add breathing or a gesture")
        return out


def hand_sheet(shots, probes, path, size=300, per_shot=2, camera=None):
    """Crops around each hand. probes: {shot name: Probe}. camera: {shot name: Camera}."""
    from .render import frame
    cells = []
    for s in shots:
        pr = probes.get(s.name)
        if not pr or not pr.rows:
            continue
        rows = [pr.rows[int(len(pr.rows) * k)] for k in np.linspace(.15, .85, per_shot)]
        for t, J, n in rows:
            f = None
            for k in "LR":
                c = tuple((a + b) / 2 for a, b in zip(J["wr" + k], J["tip" + k]))
                if camera and s.name in camera:
                    c = camera[s.name].to_screen(c, t)
                if not (0 < c[0] < W and 0 < c[1] < H):
                    continue
                f = frame(s, t) if f is None else f
                r = int(max(120, J["hd"] * 1.1))
                p = cv2.copyMakeBorder(f, r, r, r, r, cv2.BORDER_CONSTANT)
                x, y = int(c[0]), int(c[1])
                q = cv2.resize(p[y:y + 2 * r, x:x + 2 * r], (size, size), interpolation=cv2.INTER_AREA)
                cv2.putText(q, f"{s.name} {n} {k} {t:.1f}s", (8, 20), 0, .5, (0, 255, 255), 1, cv2.LINE_AA)
                cells.append(q)
    if not cells:
        return None
    cols = min(6, len(cells))
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    cv2.imwrite(path, np.vstack([np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)]))
    return path


def video(path, words=None):
    """Checks on the finished file: size, sound level, black or frozen stretches."""
    import json, re, subprocess
    from .audio import loudness
    out = []
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=width,height,r_frame_rate,codec_type",
                                   "-of", "json", path], capture_output=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    dur, mb = float(j["format"]["duration"]), int(j["format"]["size"]) / 1e6
    if (v["width"], v["height"], v["r_frame_rate"]) != (W, H, f"{FPS}/1"):
        out.append(f"wrong format {v['width']}x{v['height']} at {v['r_frame_rate']}")
    if mb >= 100:
        out.append(f"{mb:.0f} MB is too big")
    L = loudness(path)
    if not -17.5 <= L["lufs"] <= -14:
        out.append(f"loudness {L['lufs']} LUFS is outside -17.5 to -14")
    if L["peak"] > -.8:
        out.append(f"true peak {L['peak']} dB is above -0.8")
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vf", "scale=270:-2,blackdetect=d=0.7:pix_th=0.06,freezedetect=n=0.0008:d=1.2",
                          "-an", "-f", "null", "-"], capture_output=True).stderr.decode(errors="ignore")
    out += [f"black screen from {m}s" for m in re.findall(r"black_start:([\d.]+)", log)]
    out += [f"picture frozen from {m}s" for m in re.findall(r"freeze_start: ([\d.]+)", log)]
    if words and words[-1][2] > dur:
        out.append("the last words are cut off")
    return dict(duration=round(dur, 2), mb=round(mb, 1), **L, problems=out)
