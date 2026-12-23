"""In-between frames for sparse Cycles renders. frames may be unevenly spaced (render densely where the move is fast, sparsely
where it is slow). Bidirectional DIS optical flow, warped and blended by time.
from interp import make; make("/dir/f_", src_fps=15, out="clip.mov", out_dur=4.9, reverse=False, skip=0)
warp(t_out, out_dur, span) -> source second: real speed for an action, slower for its tail."""
import glob, re, subprocess, cv2, numpy as np


def _mid(a, b, fab, fba, u, gx, gy):
    wa = cv2.remap(a, gx - fab[..., 0] * u, gy - fab[..., 1] * u, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    wb = cv2.remap(b, gx - fba[..., 0] * (1 - u), gy - fba[..., 1] * (1 - u), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(wa, 1 - u, wb, u, 0)


def make(prefix, src_fps, out, out_dur, reverse=False, skip=0, size=(1080, 1920), fps=30, crf=12, warp=None):
    fs = sorted(glob.glob(prefix + "[0-9]*.jpg")); idx = [int(re.search(r"(\d+)\.jpg$", f).group(1)) for f in fs]
    keep = [(i, f) for i, f in zip(idx, fs) if i >= skip]; idx = [i for i, _ in keep]; fs = [f for _, f in keep]
    t = np.array(idx, float) / src_fps; t -= t[0]; span = t[-1]; n = round(out_dur * fps)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); im = {}; fl = {}
    h, w = cv2.imread(fs[0]).shape[:2]; gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-vf",
                          f"scale={size[0]}:{size[1]}:flags=lanczos,unsharp=5:5:0.5:3:3:0.0", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for k in range(n):
        s = span * k / (n - 1) if warp is None else min(span, max(0.0, float(warp(k / fps, out_dur, span)))); s = span - s if reverse else s
        j = min(int(np.searchsorted(t, s, "right")) - 1, len(t) - 2); u = float((s - t[j]) / (t[j + 1] - t[j]))
        for q in (j, j + 1):
            if q not in im: im[q] = cv2.imread(fs[q])
        for q in [q for q in im if abs(q - j) > 2]: del im[q]
        if u < .02 or u > .98: f = im[j if u < .5 else j + 1]
        else:
            if j not in fl:
                ga, gb = (cv2.cvtColor(im[q], cv2.COLOR_BGR2GRAY) for q in (j, j + 1)); fl = {j: (dis.calc(ga, gb, None), dis.calc(gb, ga, None))}
            f = _mid(im[j], im[j + 1], *fl[j], u, gx, gy)
        p.stdin.write(f.tobytes())
    p.stdin.close(); p.wait(); return n
