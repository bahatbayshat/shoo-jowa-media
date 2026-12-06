"""Pin graphics to real footage: track a region and export its motion.

Optical-flow features inside a box are followed frame to frame; a robust similarity transform
(position, scale, rotation) is accumulated, smoothed, and written as JSON plus ready-to-paste
GSAP lines, so a label, ring or X-ray window moves with the real object.

  python3 track.py clip.mp4 X Y W H out.json [--selector "#pin"] [--start 3.2] [--every 2]
Coordinates are in the clip's pixels; keep the graphic inside the same wrapper as the video
so any camera move applied to the wrapper also applies to the graphic.
"""
import argparse, json, math
import cv2, numpy as np


def _seed(gray, poly):
    mask = np.zeros_like(gray)
    cv2.fillConvexPoly(mask, poly.astype(np.int32), 255)
    return cv2.goodFeaturesToTrack(gray, maxCorners=250, qualityLevel=0.01, minDistance=6, mask=mask)


def track(video, box, smooth=5):
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    ok, f = cap.read()
    if not ok:
        raise SystemExit(f"cannot read {video}")
    x, y, w, h = box
    corners = np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])
    cx, cy = x + w / 2, y + h / 2
    prev = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    pts = _seed(prev, corners)
    A = np.eye(3, dtype=np.float64)
    rows = [(0.0, cx, cy, 1.0, 0.0, 1.0)]
    i = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        i += 1
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        conf = 0.0
        if pts is not None and len(pts) >= 6:
            nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(21, 21), maxLevel=3)
            a, b = pts[st == 1], nxt[st == 1]
            if len(a) >= 6:
                M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=3.0)
                if M is not None:
                    A = np.vstack([M, [0, 0, 1]]) @ A
                    conf = float(inl.mean())
                pts = b.reshape(-1, 1, 2)
        if pts is None or len(pts) < 40:   # re-seed inside the moved box
            moved = (A @ np.c_[corners, np.ones(4)].T).T[:, :2]
            pts = _seed(g, moved)
        c = A @ np.array([cx, cy, 1.0])
        rows.append((i / fps, c[0], c[1], math.hypot(A[0, 0], A[1, 0]), math.degrees(math.atan2(A[1, 0], A[0, 0])), conf))
        prev = g
    arr = np.array(rows)
    k = max(1, smooth)
    for col in (1, 2, 3, 4):   # moving average removes sub-pixel jitter
        pad = np.pad(arr[:, col], (k // 2, k - 1 - k // 2), mode="edge")
        arr[:, col] = np.convolve(pad, np.ones(k) / k, mode="valid")
    frames = [{"t": round(r[0], 4), "x": round(r[1], 2), "y": round(r[2], 2), "s": round(r[3], 4),
               "r": round(r[4], 3), "conf": round(r[5], 2)} for r in arr]
    return {"video": video, "fps": fps, "box": box, "origin": [cx, cy], "frames": frames}


def gsap(data, selector="#pin", start=0.0, every=2):
    """GSAP lines that move `selector` (centred on the tracked point) along the track."""
    fr = data["frames"][::every]
    ox, oy = data["origin"]
    lines = [f'tl.set("{selector}", {{x: 0, y: 0, scale: 1, rotation: 0}}, {start:.3f});']
    for a, b in zip(fr, fr[1:]):
        lines.append(f'tl.to("{selector}", {{x: {b["x"] - ox:.1f}, y: {b["y"] - oy:.1f}, scale: {b["s"]:.4f}, '
                     f'rotation: {b["r"]:.2f}, duration: {b["t"] - a["t"]:.4f}, ease: "none", immediateRender: false}}, '
                     f'{start + a["t"]:.4f});')
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("x", type=int); ap.add_argument("y", type=int)
    ap.add_argument("w", type=int); ap.add_argument("h", type=int); ap.add_argument("out")
    ap.add_argument("--selector", default="#pin"); ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--every", type=int, default=2)
    a = ap.parse_args()
    d = track(a.video, (a.x, a.y, a.w, a.h))
    json.dump(d, open(a.out, "w"))
    open(a.out.rsplit(".", 1)[0] + ".gsap.js", "w").write(gsap(d, a.selector, a.start, a.every))
    c = [f["conf"] for f in d["frames"][1:]]
    print(f"{len(d['frames'])} frames, mean RANSAC inlier ratio {np.mean(c):.2f}, low-confidence frames {sum(v < 0.5 for v in c)}")
