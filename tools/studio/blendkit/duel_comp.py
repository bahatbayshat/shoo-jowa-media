"""Composite the light passes of duel.py: any battery level per phone, any light, frame-exact, 30 fps, with in-betweens by optical flow.
from duel_comp import Duel; d = Duel("/dir/"); d.write("clip.mov", dur, cam=lambda t: 0..1, left=lambda t: level, right=..., studio=lambda t: gain, zoom=lambda t: z)"""
import glob, subprocess, cv2, OpenEXR, numpy as np


def exr(path):
    """linear float image, BGR like cv2"""
    with OpenEXR.File(path) as f: ch = f.channels(); a = (ch.get("RGBA") or ch.get("RGB")).pixels
    return a[..., 2::-1].astype(np.float32)


def tone(x, exp=1.0):
    x = x * exp; y = (x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14)        # filmic curve, then display gamma
    return np.clip(y, 0, 1) ** (1 / 2.2)


def orbit_cam(u):
    """the camera of duel.py shot "orbit": azimuth, elevation, distance, target height, lens"""
    u = u * u * (3 - 2 * u) * .5 + u * .5; return -17 + 30 * u, 7 - 2 * u, 6.3 - .7 * u, .80, 55


def project(p3, cam, w, h):
    az, el, r, tz, lens = cam; a, e = np.radians(az), np.radians(el); c = np.array([r * np.cos(e) * np.sin(a), -r * np.cos(e) * np.cos(a), tz + r * np.sin(e)]); f = np.array([0, 0, tz]) - c; f /= np.linalg.norm(f)
    x = np.cross(f, [0, 0, 1]); x /= np.linalg.norm(x); y = np.cross(x, f); d = np.asarray(p3, float) - c; F = lens / 36 * h
    return np.stack([w / 2 + F * (d @ x) / (d @ f), h / 2 - F * (d @ y) / (d @ f)], 1).astype(np.float32)


def plug_cam(u):
    u = u * u * (3 - 2 * u) * .5 + u * .5; return 16 - 20 * u, 4 + 3 * u, 5.5 - .5 * u, .80, 50


def spot(s, x, y, z0=.05, D=1.63, zf=.06):
    """a point of a phone's front plane in the world: x, y in phone units, (0, 0) = its middle; the battery's middle is (0, -.20)"""
    b = np.radians(-13 * s); return (x * np.cos(b) + zf * np.sin(b) + s * .5, x * np.sin(b) - zf * np.cos(b), y + D / 2 + z0)


def plane(s, mirror=False, W=.78, D=1.63, z0=.05, zf=.06):
    """corners of a phone's front plane in the world (s = -1 left, 1 right), or of its image in the floor"""
    b = np.radians(-13 * s); q = []
    for x, y in ((-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2)):
        X, Y, Z = x, -zf, y; q.append((X * np.cos(b) - Y * np.sin(b) + s * .5, X * np.sin(b) + Y * np.cos(b), (Z + D / 2 + z0) * (-1 if mirror else 1)))
    return q


class Duel:
    """rig: the camera function of the shot; in-betweens are then exact plane warps (one per phone and per reflection), not optical flow"""
    def __init__(s, pre, size=None, rig=None):
        s.rig = rig
        s.f = {k: sorted(glob.glob(f"{pre}{k}_*.exr")) for k in "ALRU"}; s.n = len(s.f["A"]); s.c = {}; s.size = size; s.fl = {}
        s.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)

    def load(s, i):
        if i not in s.c:
            r = {k: exr(s.f[k][i]) for k in "ALRU"}; h, w = (s.size or r["A"].shape[:2])
            r = {k: v if v.shape[:2] == (h, w) else cv2.resize(v, (w, h), interpolation=cv2.INTER_CUBIC if k != "U" else cv2.INTER_LINEAR) for k, v in r.items()}
            s.c = {k: v for k, v in s.c.items() if abs(k - i) < 2}; s.c[i] = r
        return s.c[i]

    def at(s, u):
        q = np.clip(u, 0, 1) * (s.n - 1); j = min(int(q), max(0, s.n - 2)); k = float(q - j); a = s.load(j)
        if s.n == 1 or k < .01: return a
        b = s.load(j + 1); h, w = a["A"].shape[:2]
        if s.rig:
            cams = [s.rig(x / (s.n - 1)) for x in (j, j + 1, q)]; cen = project([(0, 0, 0)], cams[2], w, h)[0]; X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)); o = {p: 0 for p in "ALRU"}
            lf = np.clip((cen[0] - X) / 6 + .5, 0, 1)
            for sd in (-1, 1):
                g = project([(sd * .5 - .4, 0, 0), (sd * .5 + .4, 0, 0)], cams[2], w, h); yl = g[0, 1] + (X - g[0, 0]) * (g[1, 1] - g[0, 1]) / (g[1, 0] - g[0, 0]); up = np.clip((yl - Y) / 6 + .5, 0, 1); side = lf if sd < 0 else 1 - lf
                for mir in (False, True):
                    m = side * (1 - up if mir else up); r = cv2.boundingRect((m > 0).astype(np.uint8)); y0, y1, x0, x1 = r[1], r[1] + r[3], r[0], r[0] + r[2]; dst = project(plane(sd, mir), cams[2], w, h) - np.float32([x0, y0])
                    for fr, cm, wt in ((a, cams[0], 1 - k), (b, cams[1], k)):
                        Hm = cv2.getPerspectiveTransform(project(plane(sd, mir), cm, w, h), dst)
                        for p in "ALRU":
                            if isinstance(o[p], int): o[p] = np.zeros((h, w, 3), np.float32)
                            o[p][y0:y1, x0:x1] += cv2.warpPerspective(fr[p], Hm, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) * (m[y0:y1, x0:x1, None] * wt)
            return o
        if j not in s.fl:
            g = [(tone(f["A"] + .35 * f["L"] + .35 * f["R"]).mean(2) * 255).astype(np.uint8) for f in (a, b)]; s.fl = {j: (s.dis.calc(g[0], g[1], None), s.dis.calc(g[1], g[0], None))}
            s.gx, s.gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        ab, ba = s.fl[j]; o = {}
        for p in "ALRU":
            x = cv2.remap(a[p], s.gx - ab[..., 0] * k, s.gy - ab[..., 1] * k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); y = cv2.remap(b[p], s.gx - ba[..., 0] * (1 - k), s.gy - ba[..., 1] * (1 - k), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); o[p] = x * (1 - k) + y * k
        return o

    def frame(s, t, u, l, r, st=1.0, exp=1.0, gain=(1., 1.)):
        f = s.at(u); U = f["U"]; out = f["A"] * st
        for p, lv, ch, g in (("L", l, 1, gain[0]), ("R", r, 0, gain[1])):                  # cv2 is BGR: red = height, green = left phone, blue = right phone
            m = np.clip(U[..., ch], 0, 1); v = np.divide(U[..., 2], np.maximum(m, 1e-3)); wv = .006 * np.sin(38 * v[...] * 0 + 7 * t + np.linspace(0, 14, v.shape[1])[None]) * (0 < lv < 1)
            edge = lv + wv; fill = np.clip((edge - v) / .008 + .5, 0, 1); men = np.exp(-((v - edge) / .012) ** 2) * (0.01 < lv < .995)
            deep = .42 + .80 * np.clip(v / max(lv, .05), 0, 1) ** 2.2                       # brighter towards the surface
            xx = np.linspace(0, 1, v.shape[1], dtype=np.float32)[None]; deep = deep * (1 + .16 * np.sin(31 * xx + 9 * v - 1.7 * t + 2.2 * np.sin(5 * v + .9 * t)) * np.sin(17 * v - 2.6 * t + 6 * xx))   # slow currents of light
            k = (1 - m) * lv + m * (.012 + fill * deep + 1.6 * men); out = out + f[p] * (k * g)[..., None]
        return out

    def write(s, path, dur, cam, left, right, studio=lambda t: 1.0, zoom=lambda t: 1.0, exp=1.0, gain=lambda t: (1., 1.), fps=30, crf=12, size=(1080, 1920), cy=.5, dy=0.0):
        n = round(dur * fps); p = None
        for i in range(n):
            t = i / fps; x = s.frame(t, cam(t), left(t), right(t), studio(t), exp, gain(t)); g = cv2.GaussianBlur(cv2.resize(np.maximum(x - .8, 0), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), (0, 0), 9); x = x + .55 * cv2.resize(g, (x.shape[1], x.shape[0]))
            y = (tone(x) * 255).astype(np.uint8); h, w = y.shape[:2]; z = zoom(t)
            if z < 1:                                                              # the frame is wider than the picture: its soft border colours run on to the edge
                for ax in (0, 1):
                    for sd in (0, 1):
                        st = (y[:20] if sd == 0 else y[-20:]) if ax == 0 else (y[:, :20] if sd == 0 else y[:, -20:]); ln = st.mean(ax, keepdims=True).astype(np.float32); ln = cv2.GaussianBlur(ln, (0, 0), 6)
                        for r_ in range(20):                                     # blend the outer 20 lines into that colour, so the seam cannot be seen
                            k_ = 1 - r_ / 20; q = r_ if sd == 0 else -1 - r_
                            if ax == 0: y[q] = np.clip(y[q] * (1 - k_) + ln[0] * k_, 0, 255)
                            else: y[:, q] = np.clip(y[:, q] * (1 - k_) + ln[:, 0] * k_, 0, 255)
            if z != 1 or dy: y = cv2.warpAffine(y, np.float32([[z, 0, w * (1 - z) / 2], [0, z, h * cy * (1 - z) + dy * h]]), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            if p is None: p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-vf", f"scale={size[0]}:{size[1]}:flags=lanczos,unsharp=5:5:0.4:3:3:0.0", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
            p.stdin.write(y.tobytes())
        p.stdin.close(); p.wait(); return n
