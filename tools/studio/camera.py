"""2.5D camera moves from one real photo (depth parallax).

A monocular depth model (Depth Anything V2 Small) splits the photo into near and far, then a
virtual camera moves through it: near things grow and slide more than far things, so a still
photo plays like a dolly, orbit or crane shot.

  python3 camera.py photo.jpg out.mp4 --move dolly|orbit|rise|reveal --seconds 4 [--strength 1.0]
"""
import argparse, subprocess
import cv2, numpy as np
from PIL import Image

_PIPE = None


def depth_map(rgb):
    """Relative depth in 0..1 (1 = nearest), smoothed so edges stretch instead of tearing."""
    global _PIPE
    if _PIPE is None:
        from transformers import pipeline
        _PIPE = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
    d = np.asarray(_PIPE(Image.fromarray(rgb))["depth"], np.float32)
    d = cv2.resize(d, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC)
    d = (d - d.min()) / (np.ptp(d) + 1e-6)
    return cv2.GaussianBlur(d, (0, 0), sigmaX=max(3.0, rgb.shape[1] / 250))


def cover(rgb, W, H, margin):
    """Scale and centre-crop so the image covers W*margin x H*margin."""
    tw, th = int(W * margin), int(H * margin)
    s = max(tw / rgb.shape[1], th / rgb.shape[0])
    r = cv2.resize(rgb, (int(rgb.shape[1] * s + 0.5), int(rgb.shape[0] * s + 0.5)), interpolation=cv2.INTER_LANCZOS4)
    y0, x0 = (r.shape[0] - th) // 2, (r.shape[1] - tw) // 2
    return r[y0:y0 + th, x0:x0 + tw]


def ease(t):
    return t * t * (3 - 2 * t)   # smoothstep: starts and lands softly


MOVES = {  # zoom, x travel, y travel (fractions of the frame), all scaled by depth
    "dolly": (0.10, 0.0, -0.010),
    "orbit": (0.03, 0.050, 0.0),
    "rise": (0.04, 0.0, -0.045),
    "reveal": (-0.08, 0.0, 0.012),   # pull back from a detail to the whole
}


def render(src, out, move="dolly", seconds=4.0, strength=1.0, W=1080, H=1920, fps=30):
    rgb = cv2.cvtColor(cv2.imread(src), cv2.COLOR_BGR2RGB)
    big = cover(rgb, W, H, 1.18)
    D = depth_map(big)
    h, w = big.shape[:2]
    cx, cy, ox, oy = w / 2, h / 2, (w - W) / 2, (h - H) / 2
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    Dd = D[(yy + oy).astype(int), (xx + ox).astype(int)]
    zoom, tx, ty = (v * strength for v in MOVES[move])
    n = int(round(seconds * fps))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for i in range(n):
        t = ease(i / max(1, n - 1))
        if move == "reveal":
            t = 1 - t
        s = 1 + abs(zoom) * t * (0.35 + 0.65 * Dd)            # near grows more than far
        par = 0.3 + 0.7 * Dd                                   # near slides more than far
        mx = cx + (xx + ox - cx) / s - tx * W * par * (2 * t - 1 if move == "orbit" else t)
        my = cy + (yy + oy - cy) / s - ty * H * par * t
        enc.stdin.write(cv2.remap(big, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).tobytes())
    enc.stdin.close()
    enc.wait()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--move", default="dolly", choices=list(MOVES))
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--strength", type=float, default=1.0)
    a = ap.parse_args()
    print(render(a.src, a.out, a.move, a.seconds, a.strength))
