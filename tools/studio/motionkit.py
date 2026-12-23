#!/usr/bin/env python3
"""motionkit v2: the reusable core of a reel build plus a library of parametric moves.

A build script does:
    m = Reel("R10", n_tokens=85)
    m.music(path); m.shots([(id, file), ...], cut_tokens=(...)); m.loop_clips(h0); m.palette(mood); m.captions(G)
    haptic_tick(m, t); press_ring(m, ...); ...          # moves, in drawing order (later = on top)
    m.mix(whisper=(26, 32)); m.write()

Every move adds its CSS/HTML/JS (and its sound) to the reel and records its name in m.moves. write() saves the
names in timeline.json, and recent_moves() reads them back, so the variety rule (a move used in the previous
two reels is not reused) is one assert in the build script.

Colours are CSS variables: var(--a) accent, var(--as) soft, var(--al) alert, var(--ink) text;
rgba(var(--ar),x) and rgba(var(--alr),x) are the accent and alert as transparent tints.
Rules learned from the HyperFrames linter: animate x/y, never left/top; no overlapping tweens on one property;
a fromTo whose from-state would show before its start needs immediateRender:false.

Type system v2 (9 Dec 2026): one family, IBM Plex Sans Arabic (SIL OFL 1.1, files in assets/fonts next to this
file, copied into each project by ensure_fonts()). Captions are Bold 100 px (CAP_PX) with no outline; a soft scrim sits behind
each caption: its strength is measured from the footage under it (bright or busy footage gets more) and its size
follows the caption's line count and width. Lines are balanced (no one-word last line) and write() warns when
a caption needs more than two lines. The low caption zone ("lo") is 88 px, x 110-850 from y 1000, inside the
text-safe box of both apps. A marked
word ("hl" accent, "rd" alert) is swept by a marker of that colour at the moment it is spoken, and its ink turns
dark. Labels and tags are Bold 52 px, the quiet "wh" caption is SemiBold. cover() uses the same family.
"""
import difflib, glob, json, math, os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beats as BT
import palette as PAL

SR = 48000
_rng = np.random.default_rng(10)

FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")
FONTS = {"bold": "IBMPlexSansArabic-Bold.ttf", "semibold": "IBMPlexSansArabic-SemiBold.ttf", "medium": "IBMPlexSansArabic-Medium.ttf"}
# type v3 (13 Dec): display face for the cover hinge word, one-word slams and spec numbers; captions stay Plex.
# Firjar (OFL 1.1, Mestaratype / Yazeed Omar, variable wght 100-800, wdth 75-125). Baha has the final say on the family.
DISPLAY = {"file": "Firjar-VF.ttf", "src": "firjar/Firjar-VF.ttf", "wght": 800, "wdth": 112}
INK, DARK = "#f2f2ee", "#0a0a0c"
CAP_PX = 100                                   # caption size; the line pitch is 1.3 x this
CAP_LH = round(CAP_PX * 1.3)
CAP_W = 900                                    # top caption block: x 90-990, text from y 300
LO_PX, LO_W = 88, 740                          # low caption block: x 110-850, text from y 1000 (clear of the action rail and bottom UI)
LO_LH = round(LO_PX * 1.3)

BASE_CSS = """
@font-face { font-family: "Plex"; src: url("assets/fonts/IBMPlexSansArabic-Medium.ttf"); font-weight: 100 500; }
@font-face { font-family: "Plex"; src: url("assets/fonts/IBMPlexSansArabic-SemiBold.ttf"); font-weight: 600; }
@font-face { font-family: "Plex"; src: url("assets/fonts/IBMPlexSansArabic-Bold.ttf"); font-weight: 700 1000; }
@font-face { font-family: "Display"; src: url("assets/fonts/Firjar-VF.ttf"); font-weight: 100 800; font-stretch: 75% 125%; }
.disp { font-family: "Display", "Plex", sans-serif; font-variation-settings: "wght" 800, "wdth" 112; }
:root { --a: __A__; --as: __AS__; --al: __AL__; --ar: __AR__; --alr: __ALR__; --ink: #f2f2ee; --c: #0a0a0c; }
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: 1080px; height: 1920px; overflow: hidden; background: var(--c); }
#root { position: relative; width: 1080px; height: 1920px; overflow: hidden; font-family: "Plex", sans-serif; }
.full { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; }
video.full { object-fit: cover; }
#grade { background: linear-gradient(180deg, rgba(0,0,0,.55) 0%, rgba(0,0,0,0) 34%, rgba(0,0,0,0) 72%, rgba(0,0,0,.55) 100%); }
#vig { background: radial-gradient(ellipse 82% 66% at 50% 50%, rgba(0,0,0,0) 46%, rgba(0,0,0,.66) 100%); }
#flash { background: #fff; opacity: 0; mix-blend-mode: screen; }
.tag { position: absolute; padding: 12px 28px 16px; border-radius: 20px; background: rgba(10,10,12,.78); border: 3px solid var(--a);
  color: var(--ink); font-size: 52px; font-weight: 700; direction: rtl; white-space: nowrap; opacity: 0; box-shadow: 0 0 30px rgba(var(--ar),.35); }
.tag b { color: var(--a); }
.tag.al { border-color: var(--al); box-shadow: 0 0 30px rgba(var(--alr),.45); }
.tag.al b { color: var(--al); }
svg.g { position: absolute; opacity: 0; overflow: visible; }
.cap { position: absolute; left: 90px; top: 300px; width: 900px; text-align: center; direction: rtl; font-size: __CAP__px; font-weight: 700;
  line-height: 1.3; color: var(--ink); text-shadow: 0 2px 0 rgba(0,0,0,.55), 0 8px 22px rgba(0,0,0,.7); opacity: 0; text-wrap: balance; }
.cap.lo { top: 1000px; left: 110px; width: __LOW__px; font-size: __LO__px; }
.scrim { position: absolute; left: -60px; top: 210px; width: 1200px; height: __SCH__px; opacity: 0; transform-origin: 50% 0;
  background: radial-gradient(ellipse 50% 50% at 50% 50%, rgba(6,6,9,.78) 0%, rgba(6,6,9,.58) 48%, rgba(6,6,9,0) 100%); }
.scrim.lo { top: 910px; left: -120px; }
.cap .w { display: inline-block; opacity: .28; }
.cap .hl, .cap .rd { --p: 0; line-height: 1.16; padding: 0 22px 8px; border-radius: 17px;
  background: linear-gradient(var(--a), var(--a)) no-repeat 100% 50% / calc(var(--p) * 100%) 100%; }
.cap .rd { background-image: linear-gradient(var(--al), var(--al)); }
.cap.wh { font-size: 76px; font-weight: 600; color: var(--as); text-shadow: 0 0 26px rgba(var(--ar),.45), 0 8px 24px rgba(0,0,0,.6); }
.cap.wh .in { background: rgba(10,10,12,.66); padding: 4px 26px 16px; border-radius: 28px; -webkit-box-decoration-break: clone; box-decoration-break: clone; }
"""


# ------------------------------------------------------------------ sound building blocks
def tone(f, d, dec=18.0, f2=None):
    tt = np.arange(int(d * SR)) / SR
    ff = np.full(len(tt), float(f)) if f2 is None else f + (f2 - f) * tt / d
    return np.sin(2 * np.pi * np.cumsum(ff) / SR) * np.exp(-dec * tt)


def noise(d, lo, hi, att=0.02, rel=0.25):
    n = int(d * SR); x = sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), _rng.standard_normal(n))
    e = np.minimum(np.arange(n) / max(1, att * SR), 1) * np.exp(-np.maximum(0, np.arange(n) / SR - (d - rel)) * 12)
    return x / (np.abs(x).max() + 1e-9) * e


def thud():
    return sosfilt(butter(2, 200, "low", fs=SR, output="sos"), tone(70, 0.4, 9))


def click():
    return noise(0.04, 2500, 9000, 0.002, 0.03)


def tock():
    """The haptic 'tock': a dry click on top of a very short low knock."""
    k = tone(165, 0.09, 55); c = click() * 0.55
    out = np.zeros(max(len(k), len(c))); out[:len(k)] += k; out[:len(c)] += c
    return out


def nrm(t):
    t = re.sub(r"[ً-ْٰـ]", "", t.lower())
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ة", "ه").replace("ى", "ي").replace("ؤ", "ا").replace("ئ", "ي")
    return re.sub(r"[^\w]", "", t)


def recent_moves(n=2, root="/home/claude/reel1", before=None):
    """Names of the moves used by the last n reels that have a timeline.json (optionally only reels below `before`)."""
    out = []
    files = sorted(glob.glob(f"{root}/r[0-9][0-9]/timeline.json"))
    if before:
        files = [f for f in files if os.path.basename(os.path.dirname(f)) < before.lower()]
    for f in files[-n:]:
        out += json.load(open(f)).get("moves", [])
    return set(out)


def prep_clips(jobs, stock, assets, workers=6):
    """Cut vertical 1080x1920/30 clips. job = (name, src, ss, dur, fx, k): fx -1 for vertical sources, a crop
    x-fraction 0..1 for landscape ones, or "band" (R11): the whole landscape frame as a full-width band over a
    blurred, darkened copy of itself, for macro shots that a 9:16 crop would cut in half. k slows the clip down
    (1 = real time). A clip whose job did not change since the last run is not cut again."""
    def run(j):
        name, src, ss, dur, fx, k = j
        sig = json.dumps([src, round(float(ss), 3), round(float(dur), 3), fx, k, os.path.getmtime(f"{stock}/{src}.mov")])
        out, mark = f"{assets}/{name}.mp4", f"{assets}/{name}.job"
        if os.path.exists(out) and os.path.exists(mark) and open(mark).read() == sig:
            return name
        tmp = f"{assets}/{name}.tmp.mp4"
        head = ["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", f"{stock}/{src}.mov", "-an"]
        tail = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", tmp]
        if fx == "band":
            flt = (f"[0:v]setpts={k}*(PTS-STARTPTS),fps=30,split[a][b];[a]scale=-2:1920,crop=1080:1920,boxblur=40:4,"
                   f"eq=brightness=-0.28:saturation=0.5[bg];[b]scale=960:-2:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1")
            subprocess.run(head + ["-filter_complex", flt] + tail, check=True)
        else:
            vf = "scale=1080:1920:flags=lanczos" if fx == -1 else f"crop=ih*9/16:ih:(iw-ih*9/16)*{fx}:0,scale=1080:1920:flags=lanczos"
            subprocess.run(head + ["-vf", f"{vf},setpts={k}*(PTS-STARTPTS),fps=30,setsar=1"] + tail, check=True)
        os.replace(tmp, out); open(mark, "w").write(sig)
        return name
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(run, jobs))


# ------------------------------------------------------------------ the reel
class Reel:
    def __init__(self, rid, n_tokens=None, lead=0.25, tail=0.55, hf=None, rdir=None, vo=None):
        self.rid = rid; low = rid.lower()
        self.HF = hf or f"/home/claude/hf/{low}"; self.R = rdir or f"/home/claude/reel1/{low}"
        self.VO = vo or f"/home/claude/voicelab/{low}/out"; self.V = lead
        self.WORDS = json.load(open(f"{self.VO}/words.json"))
        self.TOK = [t for l in open(f"{self.R}/script_tagged.txt", encoding="utf-8").read().splitlines()
                    for t in re.sub(r"^\s*(\[[^\]]+\]\s*)+", "", l).replace("*", "").split()]
        assert n_tokens is None or len(self.TOK) == n_tokens, len(self.TOK)
        sm = difflib.SequenceMatcher(None, [nrm(t) for t in self.TOK], [nrm(w["w"]) for w in self.WORDS], autojunk=False)
        self.S2W = {a + k: b + k for a, b, n in sm.get_matching_blocks() for k in range(n)}
        self.T = round(self.we(len(self.TOK) - 1) + tail, 2)
        self.css, self.html, self.js, self.moves, self._sfx, self.punch = [], [], [], [], [], {}
        self.CAPS, self.G = [], []

    # -- time
    def s2w(self, i):
        if i in self.S2W:
            return self.S2W[i]
        lo = max([k for k in self.S2W if k < i], default=None); hi = min([k for k in self.S2W if k > i], default=None)
        w = self.S2W[lo] + (i - lo) if lo is not None else self.S2W[hi] - (hi - i)
        return int(np.clip(w, 0 if lo is None else self.S2W[lo], self.S2W[hi] if hi is not None else len(self.WORDS) - 1))

    def ws(self, i):
        return self.WORDS[self.s2w(i)]["s"] + self.V

    def we(self, i):
        return self.WORDS[self.s2w(i)]["e"] + self.V

    def unmatched(self):
        return [(i, self.TOK[i]) for i in range(len(self.TOK)) if i not in self.S2W]

    # -- music, cuts, shots
    def music(self, path):
        self.MUSIC = path; self.GRID = BT.grid(path)

    def cut(self, i, tol=0.10):
        return round(BT.snap([self.ws(i) - 0.04], self.GRID, tol=tol)[0], 3)

    def shots(self, shots, cut_tokens, min_len=0.9):
        self.C = [0.0] + [self.cut(i) for i in cut_tokens] + [self.T]
        self.SHOTS = shots
        assert len(shots) == len(self.C) - 1, (len(shots), len(self.C))
        assert all(b - a > min_len for a, b in zip(self.C[:-1], self.C[1:])), self.C

    def shot_at(self, t):
        for (sid, _), a, b in zip(self.SHOTS, self.C[:-1], self.C[1:]):
            if a <= t < b:
                return sid
        return self.SHOTS[-1][0]

    def loop_clips(self, h0, src="hook.mp4", reverse=False):
        """First shot = hookA.mp4, last shot = hookL.mp4, cut from one source so the last frame meets the first.
        Default: hookL is the footage that leads up to h0. reverse=True (R11): hookL is the footage after h0
        played backwards, so the hook's action is undone on screen and the reel lands on its own first frame."""
        dl = self.C[-1] - self.C[-2]
        assert reverse or h0 >= dl, (h0, dl)
        jobs = [("hookA", h0, self.C[1] + 0.2, "setpts=PTS-STARTPTS,fps=30"),
                ("hookL", h0, dl + 0.05, "setpts=PTS-STARTPTS,fps=30,reverse") if reverse else
                ("hookL", h0 - dl, dl + 0.05, "setpts=PTS-STARTPTS,fps=30")]
        for name, ss, dur, vf in jobs:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", f"{self.HF}/assets/{src}", "-an",
                            "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                            "-pix_fmt", "yuv420p", f"{self.HF}/assets/{name}.mp4"], check=True)

    def palette(self, mood):
        self.PAL = PAL.pick(self.rid, [f"{self.HF}/assets/{f}" for _, f in self.SHOTS[1:-1]], mood=mood)
        self.A, self.AS, self.AL = self.PAL["accent"], self.PAL["soft"], self.PAL["alert"]
        self.ar = ",".join(map(str, PAL.hx2rgb(self.A))); self.alr = ",".join(map(str, PAL.hx2rgb(self.AL)))
        return self.PAL

    # -- captions: G = [(first_token, last_token, "hl:3,4;rd:9;wh;lo")]
    def captions(self, G):
        n = len(self.TOK)
        assert [g[0] for g in G[1:]] == [g[1] + 1 for g in G[:-1]] and G[0][0] == 0 and G[-1][1] == n - 1
        self.G = G; self.CAPS = []
        for k, (a, b, st) in enumerate(G):
            s = self.ws(a); e = self.ws(G[k + 1][0]) if k + 1 < len(G) else self.T - 0.05
            self.CAPS.append((round(s, 3), round(min(e, self.we(b) + 0.35) if k + 1 < len(G) else e, 3), a, b, st))

    @staticmethod
    def _marks(st):
        """Split a caption style string "hl:3,4;rd:9;wh;lo" into ({token: "hl" | "rd"}, ["wh", "lo"])."""
        marks, flags = {}, []
        for part in st.split(";"):
            if ":" in part:
                k, idx = part.split(":"); marks.update({int(j): k for j in idx.split(",")})
            elif part:
                flags.append(part)
        return marks, flags

    def _scrim(self, s, e, lo):
        """Strength 0.35..1 of the scrim behind a caption, measured on the footage under it: the mean brightness and
        the amount of fine detail in the caption zone of the frame on screen at the caption's midpoint."""
        t = (s + e) / 2
        (sid, f), a = next((((sid, f), a) for (sid, f), a, b in zip(self.SHOTS, self.C[:-1], self.C[1:]) if a <= t < b),
                           (self.SHOTS[-1], self.C[-2]))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t - a):.2f}", "-i", f"{self.HF}/assets/{f}", "-frames:v", "1",
                              "-vf", f"crop=1080:460:0:{910 if lo else 210},scale=270:115,format=gray", "-f", "rawvideo", "-"],
                             capture_output=True).stdout
        if len(raw) != 270 * 115:
            return 0.85
        g = np.frombuffer(raw, np.uint8).astype(float).reshape(115, 270) / 255
        if not lo:
            g = g * 0.78                                    # the top zone already sits under the #grade gradient
        busy = np.abs(np.diff(g, axis=1)).mean() + np.abs(np.diff(g, axis=0)).mean()
        return round(float(np.clip(0.35 + 1.1 * g.mean() + 4.0 * busy, 0.35, 1.0)), 2)

    def _layout(self, a, b, marks, size=CAP_PX, width=CAP_W):
        """Estimated (number of lines, widest line in px) of a caption, from the Bold face's own metrics."""
        from PIL import ImageFont
        f = ImageFont.truetype(f"{FONTS_DIR}/{FONTS['bold']}", size)
        sp, rows, cur = f.getlength(" "), [], 0.0
        for j in range(a, b + 1):
            w = f.getlength(self.TOK[j].replace("...", "…"), direction="rtl", language="ar") + (44 if j in marks else 0)
            if cur and cur + sp + w > width:
                rows.append(cur); cur = w
            else:
                cur = cur + sp + w if cur else w
        rows.append(cur)
        return len(rows), max(rows)

    def _cap_html(self, i, a, b, st):
        marks, flags = self._marks(st)
        words = " ".join(f'<span class="w {marks.get(j, "")}" id="w{j}">{self.TOK[j].replace("...", "…")}</span>' for j in range(a, b + 1))
        return f'    <div id="c{i}" class="cap {" ".join(flags)}"><span class="in">{words}</span></div>'

    def _scrim_js(self):
        """Tweens for the two shared scrims (#scT top zone, #scL low zone): each caption sets the scrim's strength
        (measured on the footage) and its size (from the caption's line count and width); the scrim stays up
        between back-to-back captions and fades out when the zone is empty. "wh" captions carry their own plate."""
        zones, js = {"T": [], "L": []}, []
        for i, (s, e, a, b, st) in enumerate(self.CAPS):
            marks, flags = self._marks(st)
            lo = "lo" in flags
            n, wmax = self._layout(a, b, marks, *((LO_PX, LO_W) if lo else (76, CAP_W) if "wh" in flags else (CAP_PX, CAP_W)))
            if n > 2:
                print(f"WARN caption {i} (tokens {a}-{b}) takes {n} lines: split it, two lines at most")
            if "wh" in flags:
                continue
            zones["L" if lo else "T"].append((s, e, self._scrim(s, e, lo), (n * (LO_LH if lo else CAP_LH) + 180) / (CAP_LH + 180), min(1.0, (wmax + 330) / 1200)))
        for z, items in zones.items():
            for k, (s, e, sc, ky, kx) in enumerate(items):
                js.append(f'tl.to("#sc{z}",{{opacity:{sc},scaleX:{kx:.3f},scaleY:{ky:.3f},duration:0.12,ease:"power2.out"}},{s:.3f});')
                if k + 1 == len(items) or items[k + 1][0] - e >= 0.15:
                    js.append(f'tl.to("#sc{z}",{{opacity:0,duration:0.1}},{max(e, s + 0.13):.3f});')
        return js

    def ensure_fonts(self):
        """Copy the type system's font files into the project (assets/fonts) when they are missing."""
        os.makedirs(f"{self.HF}/assets/fonts", exist_ok=True)
        for f in FONTS.values():
            if not os.path.exists(f"{self.HF}/assets/fonts/{f}"):
                shutil.copy(f"{FONTS_DIR}/{f}", f"{self.HF}/assets/fonts/{f}")
        if not os.path.exists(f"{self.HF}/assets/fonts/{DISPLAY['file']}"):
            shutil.copy(f"{FONTS_DIR}/{DISPLAY['src']}", f"{self.HF}/assets/fonts/{DISPLAY['file']}")

    # -- sound
    def sfx(self, at, sig, gain=1.0, pan=0.0):
        self._sfx.append((at, sig, gain, pan))

    def mix(self, whisper=None, whisper_boost=0.19, music_gain=0.40, seed_whoosh=True, fx_duck=0.0):
        T, V = self.T, self.V
        def load(p):
            x, sr = sf.read(p)
            x = np.stack([x, x], 1) if x.ndim == 1 else x
            assert sr == SR, (p, sr)
            return x
        N = int(T * SR) + 1
        voice = np.zeros((N, 2)); v = load(f"{self.VO}/voice_stereo.wav"); o = int(V * SR); voice[o:o + len(v)] = v[: N - o]
        music = load(self.MUSIC)[:N]; music = np.pad(music, ((0, N - len(music)), (0, 0)))
        t = np.arange(N) / SR
        if whisper:
            lp = sosfilt(butter(4, 700, "low", fs=SR, output="sos"), music, axis=0)
            a, b = self.ws(whisper[0]) - 0.15, self.we(whisper[1]) + 0.1
            wg = np.clip(np.minimum((t - a) / 0.2, (b - t) / 0.2), 0, 1)[:, None]
            music = music * (1 - wg) + lp * wg * 0.5
            voice *= (1 + whisper_boost * wg)
        env = np.sqrt(np.convolve(voice.mean(1) ** 2, np.ones(int(0.05 * SR)) / int(0.05 * SR), mode="same"))
        duck = 1 - 0.55 * np.clip(env / 0.05, 0, 1)
        k = int(0.25 * SR); duck = np.convolve(np.pad(duck, (k // 2, k - 1 - k // 2), mode="edge"), np.ones(k) / k, mode="valid")
        music *= (music_gain * duck)[:, None]
        fi, fo = int(0.06 * SR), int(0.30 * SR)
        music[:fi] *= np.linspace(0, 1, fi)[:, None]; music[-fo:] *= np.linspace(1, 0.35, fo)[:, None]
        fx = np.zeros((N, 2))
        ev = list(self._sfx)
        if seed_whoosh:
            ev += [(c - 0.12, noise(0.30, 800, 7000, 0.16, 0.12), 0.05, 0.0) for c in self.C[1:-1]]
            ev.append((T - 0.5, noise(0.5, 1500, 9000, 0.35, 0.1), 0.06, 0.0))
        for at, sig, gain, pan in ev:
            a = int(at * SR)
            if 0 <= a < N:
                s = sig[: N - a] * gain
                fx[a:a + len(s), 0] += s * (1 - max(0, pan)); fx[a:a + len(s), 1] += s * (1 + min(0, pan))
        if fx_duck:                       # the 300-3400 Hz part of the effects steps back while a word is spoken; lows and air stay
            band = sosfilt(butter(2, [300, 3400], "band", fs=SR, output="sos"), fx, axis=0)
            ve = np.clip(env / 0.035, 0, 1); q = int(0.06 * SR)
            ve = np.convolve(np.pad(ve, (q // 2, q - 1 - q // 2), mode="edge"), np.ones(q) / q, mode="valid")
            fx = fx - band * (fx_duck * ve)[:, None]
        pre = f"{self.HF}/assets/mix_pre.wav"
        sf.write(pre, voice + music + fx, SR)
        msg = subprocess.run(["ffmpeg", "-hide_banner", "-i", pre, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        j = json.loads(msg[msg.rfind("{"):msg.rfind("}") + 1])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", pre, "-af",
                        f"loudnorm=I=-14:TP=-1.5:LRA=9:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
                        f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true",
                        "-ar", str(SR), f"{self.HF}/assets/mix.wav"], check=True)

    # -- composition
    def add(self, html="", js=None, css=""):
        if html: self.html.append(html)
        if css: self.css.append(css)
        if js: self.js += js if isinstance(js, list) else [js]

    def use(self, name):
        if name not in self.moves:
            self.moves.append(name)

    def write(self, extra_timeline=None):
        T, C = self.T, self.C
        self.ensure_fonts()
        css = (BASE_CSS.replace("__CAP__", str(CAP_PX)).replace("__SCH__", str(CAP_LH + 180)).replace("__LO__", str(LO_PX)).replace("__LOW__", str(LO_W)).replace("__ALR__", self.alr).replace("__AR__", self.ar).replace("__AS__", self.AS)
               .replace("__AL__", self.AL).replace("__A__", self.A) + "\n".join(self.css))
        vids = "\n".join(f'  <video id="{sid}" class="clip full" data-start="{a}" data-duration="{b - a:.3f}" data-track-index="0" '
                         f'src="assets/{f}" muted playsinline></video>' for (sid, f), a, b in zip(self.SHOTS, C[:-1], C[1:]))
        caps = "\n".join(self._cap_html(i, a, b, st) for i, (s, e, a, b, st) in enumerate(self.CAPS))
        body = "\n".join("    " + h for h in self.html)
        html = f"""<!doctype html>
<html lang="ar"><head><meta charset="UTF-8" /><meta name="viewport" content="width=1080, height=1920" />
<script src="assets/gsap.min.js"></script>
<style>{css}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{T}" data-width="1080" data-height="1920">
{vids}
  <audio id="mix" src="assets/mix.wav" data-start="0" data-duration="{T}"></audio>
  <div id="fx" class="clip full" data-start="0" data-duration="{T}" data-track-index="1" data-track-kind="graphics">
    <div id="grade" class="full"></div>
{body}
    <div id="vig" class="full"></div>
    <div id="flash" class="full"></div>
    <div id="scT" class="scrim"></div>
    <div id="scL" class="scrim lo"></div>
{caps}
  </div>
</div>
"""
        js = ['const tl = gsap.timeline({ paused: true });']
        for (sid, f), a, b in zip(self.SHOTS, C[:-1], C[1:]):
            if sid in self.punch:
                p, sc = self.punch[sid]
                assert a + 0.2 < p < b, (sid, a, p, b)
                js.append(f'tl.fromTo("#{sid}",{{scale:1.0}},{{scale:1.05,duration:{p - a:.3f},ease:"none"}},{a});')
                js.append(f'tl.to("#{sid}",{{scale:{sc},duration:0.35,ease:"power3.out"}},{p:.3f});')
            else:
                js.append(f'tl.fromTo("#{sid}",{{scale:1.0}},{{scale:1.06,duration:{b - a:.3f},ease:"none"}},{a});')
        for c in C[1:-1]:
            js.append(f'tl.set("#flash",{{opacity:0.14}},{c}); tl.to("#flash",{{opacity:0,duration:0.14}},{c + 0.001:.3f});')
        js += self.js
        js += self._scrim_js()
        for i, (s, e, a, b, st) in enumerate(self.CAPS):
            js.append(f'tl.fromTo("#c{i}",{{opacity:0,y:18}},{{opacity:1,y:0,duration:0.12,ease:"power2.out"}},{s:.3f});')
            marks = self._marks(st)[0]
            for w in range(a, b + 1):
                tw = max(s, self.ws(w) - 0.02)
                js.append(f'tl.fromTo("#w{w}",{{opacity:0.28,scale:0.92}},{{opacity:1,scale:1,duration:0.1,ease:"back.out(3)"}},{tw:.3f});')
                if w in marks:                              # marker sweep: the colour runs under the word as it is spoken
                    js.append(f'tl.fromTo("#w{w}",{{"--p":0,color:"{INK}"}},{{"--p":1,color:"{DARK}",duration:0.16,ease:"power2.out",immediateRender:false}},{tw:.3f});')
                    js.append(f'tl.set("#w{w}",{{textShadow:"none"}},{tw:.3f});')
            js.append(f'tl.set("#c{i}",{{opacity:0}},{e:.3f});')
        js += ['window.__timelines = window.__timelines || {};', 'window.__timelines["main"] = tl;', 'tl.seek(0);']
        open(f"{self.HF}/index.html", "w").write(html + "<script>\n" + "\n".join(js) + "\n</script>\n</body></html>\n")
        tlj = {"T": T, "cuts": C, "palette": self.PAL["palette"], "caps": len(self.CAPS), "moves": self.moves, "type": "plex-v2"}
        tlj.update(extra_timeline or {})
        json.dump(tlj, open(f"{self.R}/timeline.json", "w"), ensure_ascii=False)
        return tlj


# ------------------------------------------------------------------ helpers for moves
def _q(*ids):
    return ",".join(f'"#{i}"' for i in ids)


def hide(m, ids, at, d=0.15):
    """Fade a list of element ids out at a time (normally just before a cut)."""
    m.add(js=f'tl.to([{_q(*ids)}],{{opacity:0,duration:{d}}},{at:.3f});')


def tag(m, id, text, x, y, t, alert=False, ltr=False):
    """A small label chip that rises in. text may contain <b>."""
    st = f'left:{x}px;top:{y}px' + (';direction:ltr' if ltr else '')
    m.add(f'<div class="tag{" al" if alert else ""}" id="{id}" style="{st}">{text}</div>',
          f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.3}},{t:.3f});')


# ------------------------------------------------------------------ moves (first used in R10)
def haptic_tick(m, t, amp=9, sound=0.5):
    """The picture itself ticks: a four-step micro-shake of the live shot plus a short 'tock'."""
    sid = m.shot_at(t); tt = t
    for x, d in ((amp, 0.025), (-amp * 0.6, 0.03), (amp * 0.3, 0.03), (0, 0.04)):
        m.add(js=f'tl.to("#{sid}",{{x:{x:.1f},duration:{d},ease:"power1.out"}},{tt:.3f});'); tt += d
    if sound:
        m.sfx(t, tock(), sound)
    m.use("haptic_tick")


def ping(m, id, x, y, times, r0=46, r1=118, n=8, alert=False):
    """Short radial dashes that burst from a point (a tap you can see). times = list of start times."""
    col = "var(--al)" if alert else "var(--a)"
    lines = "".join(f'<line x1="{r0 * math.cos(a):.1f}" y1="{r0 * math.sin(a):.1f}" x2="{r1 * math.cos(a):.1f}" y2="{r1 * math.sin(a):.1f}" '
                    f'stroke="{col}" stroke-width="10" stroke-linecap="round"/>' for a in [2 * math.pi * k / n + 0.39 for k in range(n)])
    js = []
    for t in times:
        js.append(f'tl.fromTo("#{id}",{{opacity:1,scale:0.5,transformOrigin:"50% 50%"}},{{opacity:1,scale:1.08,duration:0.14,ease:"power3.out",immediateRender:false}},{t:.3f});')
        js.append(f'tl.to("#{id}",{{opacity:0,scale:1.26,duration:0.17,ease:"power1.out"}},{t + 0.141:.3f});')
    m.add(f'<svg id="{id}" class="g" style="left:{x - 150}px;top:{y - 150}px;width:300px;height:300px" viewBox="-150 -150 300 300" data-layout-allow-overflow>{lines}</svg>', js)
    m.use("ping")


def press_ring(m, id, x, y, r, t0, t1):
    """A ring that fills clockwise while a finger holds (long press), then pops at t1."""
    c = 2 * math.pi * r; s = r + 24
    m.add(f'<svg id="{id}" class="g" style="left:{x - s}px;top:{y - s}px;width:{2 * s}px;height:{2 * s}px" viewBox="{-s} {-s} {2 * s} {2 * s}" data-layout-allow-overflow>'
          f'<circle r="{r}" fill="none" stroke="rgba(242,242,238,.30)" stroke-width="10"/>'
          f'<circle id="{id}F" r="{r}" fill="none" stroke="var(--a)" stroke-width="16" stroke-linecap="round" stroke-dasharray="{c:.1f}" stroke-dashoffset="{c:.1f}" transform="rotate(-90)"/></svg>',
          [f'tl.fromTo("#{id}",{{opacity:0,scale:0.7,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:0.2,ease:"back.out(2)"}},{t0:.3f});',
           f'tl.to("#{id}F",{{strokeDashoffset:0,duration:{t1 - t0 - 0.22:.3f},ease:"none"}},{t0 + 0.2:.3f});',
           f'tl.to("#{id}",{{scale:1.4,opacity:0,duration:0.24,ease:"power2.out"}},{t1:.3f});'])
    for j in range(6):
        m.sfx(t0 + 0.2 + j * (t1 - t0 - 0.2) / 6, tone(520 + 60 * j, 0.06, 40), 0.035)
    m.use("press_ring")


def slab_xsec(m, id, y, t0, t_push, label="زجاج"):
    """Cross-section of a solid slab: an arrow pushes down on it, bounces, and the slab does not move."""
    m.add(f'<svg id="{id}" class="g" style="left:140px;top:{y}px;width:800px;height:330px" viewBox="0 0 800 330" data-layout-allow-overflow>'
          f'<rect x="20" y="200" width="760" height="56" rx="22" fill="rgba(var(--ar),.18)" stroke="var(--a)" stroke-width="6"/>'
          f'<text x="400" y="318" font-size="44" font-weight="700" fill="var(--as)" text-anchor="middle">{label}</text>'
          f'<line id="{id}Z" x1="290" y1="198" x2="510" y2="198" stroke="#fff" stroke-width="9" stroke-linecap="round" opacity="0"/>'
          f'<g id="{id}A"><path d="M400 10 V150" stroke="var(--al)" stroke-width="16" stroke-linecap="round"/>'
          f'<path d="M356 108 L400 156 L444 108" stroke="var(--al)" stroke-width="16" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g></svg>',
          [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power3.out"}},{t0:.3f});',
           f'tl.fromTo("#{id}A",{{y:-46}},{{y:38,duration:0.16,ease:"power3.in"}},{t_push:.3f});',
           f'tl.to("#{id}A",{{y:-12,duration:0.45,ease:"elastic.out(1,0.35)"}},{t_push + 0.165:.3f});',
           f'tl.fromTo("#{id}Z",{{opacity:1}},{{opacity:0,duration:0.3,immediateRender:false}},{t_push + 0.15:.3f});'])
    m.sfx(t_push + 0.14, thud(), 0.45); m.sfx(t_push + 0.14, tone(900, 0.05, 60), 0.06)
    m.use("slab_xsec")


def ghost_button(m, id, x, y, r, t0, t_x, mode="slash"):
    """A dashed 'button that is not there'. mode slash: an alert stroke crosses it; mode vanish: it evaporates."""
    s = r + 30; L = 2.55 * r
    js = [f'tl.fromTo("#{id}",{{opacity:0,scale:0.8,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:0.25,ease:"back.out(2)"}},{t0:.3f});']
    if mode == "slash":
        js.append(f'tl.to("#{id}S",{{strokeDashoffset:0,duration:0.2,ease:"power2.out"}},{t_x:.3f});')
        m.sfx(t_x, noise(0.25, 1200, 7000, 0.08, 0.15), 0.08); m.sfx(t_x + 0.05, thud(), 0.4)
    else:
        js.append(f'tl.to("#{id}",{{scale:1.7,opacity:0,duration:0.4,ease:"power2.out"}},{t_x:.3f});')
        m.sfx(t_x, noise(0.4, 1500, 9000, 0.2, 0.2), 0.06)
    m.add(f'<svg id="{id}" class="g" style="left:{x - s}px;top:{y - s}px;width:{2 * s}px;height:{2 * s}px" viewBox="{-s} {-s} {2 * s} {2 * s}" data-layout-allow-overflow>'
          f'<circle r="{r}" fill="rgba(10,10,12,.45)" stroke="var(--ink)" stroke-width="8" stroke-dasharray="20 16"/>'
          f'<line id="{id}S" x1="{-0.9 * r:.0f}" y1="{0.9 * r:.0f}" x2="{0.9 * r:.0f}" y2="{-0.9 * r:.0f}" stroke="var(--al)" stroke-width="18" stroke-linecap="round" '
          f'stroke-dasharray="{L:.0f}" stroke-dashoffset="{L:.0f}"/></svg>', js)
    m.use("ghost_button")


def motor_box(m, id, x, y, w, h, t0):
    """An outlined box with a block inside that shivers: 'there is a motor here'."""
    p = 2 * (w + h)
    m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px" viewBox="0 0 {w} {h}" data-layout-allow-overflow>'
          f'<rect id="{id}R" x="6" y="6" width="{w - 12}" height="{h - 12}" rx="24" fill="rgba(var(--ar),.12)" stroke="var(--a)" stroke-width="8" stroke-dasharray="{p}" stroke-dashoffset="{p}"/>'
          f'<rect id="{id}M" x="{w * 0.33:.0f}" y="{h * 0.27:.0f}" width="{w * 0.34:.0f}" height="{h * 0.46:.0f}" rx="12" fill="var(--a)" opacity="0"/></svg>',
          [f'tl.set("#{id}",{{opacity:1}},{t0:.3f}); tl.to("#{id}R",{{strokeDashoffset:0,duration:0.5,ease:"power2.out"}},{t0:.3f});',
           f'tl.to("#{id}M",{{opacity:1,duration:0.15}},{t0 + 0.3:.3f});',
           f'tl.fromTo("#{id}M",{{x:{-w * 0.2:.0f}}},{{x:{w * 0.2:.0f},duration:0.07,ease:"sine.inOut",yoyo:true,repeat:11,immediateRender:false}},{t0 + 0.5:.3f});',
           f'tl.to("#{id}M",{{x:0,duration:0.08}},{t0 + 0.5 + 0.07 * 12 + 0.01:.3f});'])
    for j in range(12):
        m.sfx(t0 + 0.5 + j * 0.07, tone(190, 0.05, 50), 0.07, pan=0.5 if j % 2 else -0.5)
    m.use("motor_box")


def lra(m, id, x, y, t0, t1, period=0.24, mass="مغناطيس", coil="تيار كهربائي", t_coil=None):
    """Animated linear actuator: a magnet block between two springs driven back and forth by a pulsing coil."""
    def spring(x0, x1):
        n = 12; pts = [(x0, 145)] + [(x0 + (x1 - x0) * (k + 0.5) / n, 112 if k % 2 else 178) for k in range(n)] + [(x1, 145)]
        return " ".join(f"{px:.0f},{py}" for px, py in pts)
    amp = 74; lo, hi = (220 - amp) / 220, (220 + amp) / 220
    t_osc = t0 + 0.45; n = max(1, int((t1 - t_osc) / period) - 1)
    t_coil = t0 + 0.1 if t_coil is None else t_coil
    coils = "".join(f'<line x1="{290 + 22.5 * k:.0f}" y1="206" x2="{290 + 22.5 * k:.0f}" y2="232" stroke="var(--as)" stroke-width="9" stroke-linecap="round"/>' for k in range(9))
    com = f'duration:{period},ease:"sine.inOut",yoyo:true,repeat:{n},immediateRender:false'
    m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:760px;height:310px" viewBox="0 0 760 310" data-layout-allow-overflow>'
          f'<rect x="10" y="60" width="740" height="180" rx="32" fill="rgba(10,10,12,.66)" stroke="var(--a)" stroke-width="7"/>'
          f'<polyline id="{id}SL" points="{spring(30, 250)}" fill="none" stroke="var(--ink)" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>'
          f'<polyline id="{id}SR" points="{spring(510, 730)}" fill="none" stroke="var(--ink)" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>'
          f'<g id="{id}C" opacity="0.35">{coils}</g>'
          f'<g id="{id}M"><rect x="250" y="92" width="260" height="106" rx="16" fill="var(--a)"/>'
          f'<text x="380" y="162" font-size="46" font-weight="800" fill="#0a0a0c" text-anchor="middle">{mass}</text></g>'
          f'<text id="{id}CL" x="380" y="298" font-size="42" font-weight="700" fill="var(--as)" text-anchor="middle" opacity="0">{coil}</text></svg>',
          [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.3,ease:"power3.out"}},{t0:.3f});',
           f'tl.to("#{id}CL",{{opacity:1,duration:0.2}},{t_coil:.3f});',
           f'tl.to("#{id}M",{{x:{-amp},duration:0.2,ease:"sine.inOut"}},{t_osc - 0.21:.3f});',
           f'tl.to("#{id}SL",{{scaleX:{lo:.3f},svgOrigin:"30 145",duration:0.2,ease:"sine.inOut"}},{t_osc - 0.21:.3f});',
           f'tl.to("#{id}SR",{{scaleX:{hi:.3f},svgOrigin:"730 145",duration:0.2,ease:"sine.inOut"}},{t_osc - 0.21:.3f});',
           f'tl.fromTo("#{id}M",{{x:{-amp}}},{{x:{amp},{com}}},{t_osc:.3f});',
           f'tl.fromTo("#{id}SL",{{scaleX:{lo:.3f},svgOrigin:"30 145"}},{{scaleX:{hi:.3f},svgOrigin:"30 145",{com}}},{t_osc:.3f});',
           f'tl.fromTo("#{id}SR",{{scaleX:{hi:.3f},svgOrigin:"730 145"}},{{scaleX:{lo:.3f},svgOrigin:"730 145",{com}}},{t_osc:.3f});',
           f'tl.fromTo("#{id}C",{{opacity:0.35}},{{opacity:1,{com}}},{t_osc:.3f});'])
    for j in range(n + 1):
        m.sfx(t_osc + j * period, tone(118, 0.11, 26), 0.05, pan=0.6 if j % 2 else -0.6)
    m.use("lra_diagram")


def pulse_trace(m, id, x, y, w, t0, t_spike, spike=True):
    """A scope line drawn left to right with exactly one sharp spike at t_spike (spike=False: a flat alert line
    and a dashed ghost of the missing spike)."""
    a = w * 0.58; sp = "l16 -78 l22 150 l16 -72"
    if spike:
        L = (w - 54) + 305; f = (a + 80) / L; dur = (t_spike - t0) / f
        m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:{w}px;height:180px;filter:drop-shadow(0 0 16px rgba(var(--ar),.8))" viewBox="0 0 {w} 180" data-layout-allow-overflow>'
              f'<path id="{id}P" d="M0 90 H{a:.0f} {sp} H{w}" fill="none" stroke="var(--a)" stroke-width="9" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="{L:.0f}" stroke-dashoffset="{L:.0f}"/></svg>',
              [f'tl.set("#{id}",{{opacity:1}},{t0:.3f}); tl.to("#{id}P",{{strokeDashoffset:0,duration:{dur:.3f},ease:"none"}},{t0:.3f});'])
    else:
        m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:{w}px;height:180px" viewBox="0 0 {w} 180" data-layout-allow-overflow>'
              f'<path id="{id}G" d="M{a:.0f} 90 {sp}" fill="none" stroke="rgba(242,242,238,.55)" stroke-width="7" stroke-dasharray="12 12" stroke-linejoin="round"/>'
              f'<path id="{id}P" d="M0 90 H{w}" fill="none" stroke="var(--al)" stroke-width="9" stroke-linecap="round" stroke-dasharray="{w}" stroke-dashoffset="{w}"/></svg>',
              [f'tl.set("#{id}",{{opacity:1}},{t0:.3f}); tl.to("#{id}P",{{strokeDashoffset:0,duration:{max(0.3, t_spike - t0 + 0.25):.3f},ease:"none"}},{t0:.3f});',
               f'tl.to("#{id}G",{{opacity:0,y:-20,duration:0.3}},{t_spike:.3f});'])
    m.use("pulse_trace")


def fixed_button(m, id, cx, cy, t0, t_rivet, t_push):
    """Outline of a phone's bottom with a round button that gets riveted in place; an arrow pushes and bounces."""
    riv = "".join(f'<circle class="{id}v" cx="{320 + 47 * dx}" cy="{380 + 47 * dy}" r="12" fill="var(--a)"/>' for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
    js = [f'tl.set("#{id}",{{opacity:1}},{t0:.3f}); tl.to("#{id}O",{{strokeDashoffset:0,duration:0.55,ease:"power2.out"}},{t0:.3f});',
          f'tl.fromTo("#{id}B",{{opacity:0,scale:0.5,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:0.3,ease:"back.out(2.4)"}},{t0 + 0.25:.3f});',
          f'tl.fromTo(".{id}v",{{opacity:0,scale:0,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:0.16,ease:"back.out(4)",stagger:0.11}},{t_rivet:.3f});',
          f'tl.fromTo("#{id}A",{{opacity:0,y:-60}},{{opacity:1,y:-30,duration:0.2}},{t_push - 0.3:.3f});',
          f'tl.to("#{id}A",{{y:24,duration:0.14,ease:"power3.in"}},{t_push:.3f});',
          f'tl.to("#{id}A",{{y:-14,duration:0.45,ease:"elastic.out(1,0.35)"}},{t_push + 0.145:.3f});']
    m.add(f'<svg id="{id}" class="g" style="left:{cx - 320}px;top:{cy - 380}px;width:640px;height:520px" viewBox="0 0 640 520" data-layout-allow-overflow>'
          f'<path id="{id}O" d="M60 10 V400 a90 90 0 0 0 90 90 H490 a90 90 0 0 0 90 -90 V10" fill="rgba(10,10,12,.62)" stroke="var(--ink)" stroke-width="8" stroke-dasharray="1500" stroke-dashoffset="1500"/>'
          f'<line x1="96" y1="250" x2="544" y2="250" stroke="rgba(242,242,238,.3)" stroke-width="5"/>'
          f'<circle id="{id}B" cx="320" cy="380" r="66" fill="rgba(var(--ar),.14)" stroke="var(--a)" stroke-width="9"/>{riv}'
          f'<g id="{id}A" opacity="0"><path d="M320 150 V282" stroke="var(--al)" stroke-width="16" stroke-linecap="round"/>'
          f'<path d="M280 244 L320 288 L360 244" stroke="var(--al)" stroke-width="16" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g></svg>', js)
    for j in range(4):
        m.sfx(t_rivet + j * 0.11, click(), 0.5); m.sfx(t_rivet + j * 0.11, tone(1500 + 120 * j, 0.05, 50), 0.05)
    m.sfx(t_push + 0.13, thud(), 0.5)
    m.use("fixed_button")


def power_cut(m, id, t, t_back):
    """The power goes: the picture dims hard and a bright scan line collapses to a point."""
    m.add(f'<div id="{id}" class="full" style="background:#04050a;opacity:0"></div>'
          f'<div id="{id}L" style="position:absolute;left:0;top:957px;width:1080px;height:6px;background:#fff;opacity:0;box-shadow:0 0 30px 8px rgba(255,255,255,.7)"></div>',
          [f'tl.to("#{id}",{{opacity:0.74,duration:0.1,ease:"power4.in"}},{t:.3f});',
           f'tl.fromTo("#{id}L",{{opacity:1,scaleX:1}},{{opacity:1,scaleX:0,duration:0.3,ease:"power3.in",immediateRender:false}},{t:.3f});',
           f'tl.set("#{id}L",{{opacity:0}},{t + 0.31:.3f});',
           f'tl.to("#{id}",{{opacity:0,duration:0.1}},{t_back:.3f});'])
    m.sfx(t, tone(520, 0.5, 6, f2=60), 0.12); m.sfx(t, click(), 0.5)
    m.use("power_cut")


def bolt(m, id, x, y, h, t, flip=False):
    """A lightning zigzag drawn top to bottom that flickers and dies."""
    pts = [(60, 0), (18, 0.34 * h), (72, 0.40 * h), (8, 0.74 * h), (58, 0.80 * h), (30, h)]
    if flip:
        pts = [(80 - px, py) for px, py in pts]
    L = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
    m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:80px;height:{h}px;filter:drop-shadow(0 0 18px rgba(var(--ar),.95))" viewBox="0 0 80 {h}" data-layout-allow-overflow>'
          f'<polyline id="{id}P" points="{" ".join(f"{px:.0f},{py:.0f}" for px, py in pts)}" fill="none" stroke="var(--as)" stroke-width="13" stroke-linejoin="round" stroke-linecap="round" '
          f'stroke-dasharray="{L:.0f}" stroke-dashoffset="{L:.0f}"/></svg>',
          [f'tl.set("#{id}",{{opacity:1}},{t:.3f}); tl.to("#{id}P",{{strokeDashoffset:0,duration:0.13,ease:"power1.in"}},{t:.3f});',
           f'tl.to("#{id}",{{opacity:0.25,duration:0.05,yoyo:true,repeat:5}},{t + 0.14:.3f});',
           f'tl.to("#{id}",{{opacity:0,duration:0.18}},{t + 0.46:.3f});'])
    m.sfx(t, noise(0.35, 1800, 11000, 0.003, 0.3), 0.10, pan=-0.5 if flip else 0.5); m.sfx(t, tone(95, 0.3, 12), 0.10)
    m.use("bolt")


def key_row(m, id, x, y, labels, t0, pops, tick=True):
    """A row of key caps (first label on the right); each key presses at its time, stays lit, and ticks the frame."""
    m.add(css=f"""
#{id} {{ position: absolute; left: {x}px; top: {y}px; display: flex; flex-direction: row-reverse; gap: 24px; opacity: 0; }}
#{id} div {{ width: 170px; height: 190px; border-radius: 30px; background: rgba(10,10,12,.74); border: 5px solid rgba(242,242,238,.85);
  color: var(--ink); font-size: 108px; font-weight: 800; line-height: 164px; text-align: center; }}""")
    js = [f'tl.fromTo("#{id}",{{opacity:0,y:40}},{{opacity:1,y:0,duration:0.3,ease:"power3.out"}},{t0:.3f});']
    for k, t in enumerate(pops):
        js.append(f'tl.to("#{id}k{k}",{{scale:0.84,backgroundColor:"{m.A}",color:"#0a0a0c",borderColor:"{m.A}",duration:0.06,ease:"power2.in"}},{t:.3f});')
        js.append(f'tl.to("#{id}k{k}",{{scale:1,duration:0.16,ease:"back.out(3)"}},{t + 0.065:.3f});')
    m.add(f'<div id="{id}">' + "".join(f'<div id="{id}k{k}">{c}</div>' for k, c in enumerate(labels)) + '</div>', js)
    if tick:
        for t in pops:
            haptic_tick(m, t, amp=6, sound=0.38)
    m.use("key_row")


def rough_profile(m, id, x, y, w, t0, t1, n=26, seed=3):
    """A smooth glowing line that grows a row of little bars: smooth turns into texture."""
    rnd = random.Random(seed); bw = w / n
    bars = "".join(f'<i style="left:{k * bw + 3:.1f}px;width:{bw - 6:.1f}px;height:{rnd.randint(22, 104)}px"></i>' for k in range(n))
    m.add(css=f"""
#{id} {{ position: absolute; left: {x}px; top: {y}px; width: {w}px; height: 120px; opacity: 0; }}
#{id} b {{ position: absolute; left: 0; bottom: 0; width: {w}px; height: 7px; border-radius: 4px; background: var(--a); box-shadow: 0 0 22px rgba(var(--ar),.8); }}
#{id} i {{ position: absolute; bottom: 7px; border-radius: 5px 5px 0 0; background: var(--a); transform-origin: 50% 100%; }}""")
    m.add(f'<div id="{id}"><b></b>{bars}</div>',
          [f'tl.set("#{id}",{{opacity:1}},{t0:.3f}); tl.fromTo("#{id} b",{{scaleX:0,transformOrigin:"100% 50%"}},{{scaleX:1,duration:0.5,ease:"power2.out"}},{t0:.3f});',
           f'tl.fromTo("#{id} i",{{scaleY:0}},{{scaleY:1,duration:0.3,ease:"back.out(2.2)",stagger:{{each:0.018,from:"center"}}}},{t1:.3f});'])
    for j in range(10):
        m.sfx(t1 + j * 0.03, tone(700 + 90 * j, 0.04, 50), 0.035)
    m.use("rough_profile")


# ------------------------------------------------------------------ moves (first used in R11)
def energy_dash(m, id, x0, x1, y, t0, t_slow, t_end, speed=900):
    """Glowing dashes that stream along a line from x0 to x1 (current flowing into a device), then brake smoothly
    to a stop between t_slow and t_end. One dashed stroke whose offset is animated, so the stream never jumps."""
    sg = 1 if x1 < x0 else -1
    d1 = speed * (t_slow - t0); d2 = speed * (t_end - t_slow) / 3          # power3.out starts at 3x its mean speed
    m.add(f'<svg id="{id}" class="g" style="left:0;top:{y - 50}px;width:1080px;height:100px;filter:drop-shadow(0 0 14px rgba(var(--ar),.9))" viewBox="0 0 1080 100" data-layout-allow-overflow>'
          f'<path id="{id}P" d="M{x0} 50 L{x1 + 30 * sg} 50" fill="none" stroke="var(--a)" stroke-width="16" stroke-linecap="round" stroke-dasharray="54 96" stroke-dashoffset="0"/>'
          f'<path d="M{x1 + 26 * sg} 14 L{x1 - 14 * sg} 50 L{x1 + 26 * sg} 86" fill="none" stroke="var(--a)" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/></svg>',
          [f'tl.fromTo("#{id}",{{opacity:0}},{{opacity:1,duration:0.12}},{t0:.3f});',
           f'tl.to("#{id}P",{{strokeDashoffset:{-d1:.0f},duration:{t_slow - t0:.3f},ease:"none"}},{t0:.3f});',
           f'tl.to("#{id}P",{{strokeDashoffset:{-(d1 + d2):.0f},duration:{t_end - t_slow:.3f},ease:"power3.out"}},{t_slow + 0.001:.3f});'])
    m.sfx(t0, tone(170, t_slow - t0, 2.2, f2=430), 0.05)
    m.sfx(t_slow, tone(430, min(1.0, t_end - t_slow), 3.5, f2=110), 0.075)
    m.use("energy_dash")


def battery_bar(m, id, x, y, w, h, t0, pre=0.0, fast=None, cells=None, mark="80%", pause=None, limit=None, full=False):
    """The reel's battery: an outline whose fill races to 80 % over fast=(start, end), then four 5 % cells crawl in
    at the times in `cells`. pre = share already filled when it appears (0..0.8); full=True shows it at 100 %.
    pause=(t, t_end) pulses a pause glyph in the empty part. limit=(t_show, [(t, pct), ...]) adds a knob at 100 %
    that is dragged down in steps and switches off the cells it passes. x, y = top-left corner of the outline."""
    p = 14; iw, ih = w - 2 * p, h - 2 * p; x80 = p + 0.8 * iw; x100 = p + iw; g = 6; cw = (0.2 * iw - 4 * g) / 4
    s0 = 1.0 if full else min(pre, 0.8) / 0.8
    cl = "".join(f'<rect id="{id}c{k}" x="{x80 + g / 2 + k * (cw + g):.1f}" y="{p}" width="{cw:.1f}" height="{ih}" rx="9" fill="var(--as)" opacity="{1 if full else 0}"/>' for k in range(4))
    cx = x80 + 0.1 * iw; cy = h / 2
    extra, js = "", [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power3.out"}},{t0:.3f});',
                     f'tl.set("#{id}F",{{scaleX:{s0:.3f},svgOrigin:"{p} {cy}"}},0);']
    if mark:
        extra += (f'<line x1="{x80:.1f}" y1="-24" x2="{x80:.1f}" y2="{h + 24}" stroke="var(--ink)" stroke-width="5" stroke-dasharray="10 10"/>'
                  f'<text x="{x80:.1f}" y="-40" font-size="54" font-weight="800" fill="var(--ink)" stroke="#0a0a0c" stroke-width="10" paint-order="stroke" text-anchor="middle" direction="ltr">{mark}</text>')
    if fast:
        js.append(f'tl.to("#{id}F",{{scaleX:1,duration:{fast[1] - fast[0]:.3f},ease:"power2.in"}},{fast[0]:.3f});')
        m.sfx(fast[0], tone(250, fast[1] - fast[0], 2.5, f2=980), 0.05)
    for k, t in enumerate(cells or []):
        js.append(f'tl.fromTo("#{id}c{k}",{{opacity:0}},{{opacity:1,duration:0.16}},{t:.3f});')
        m.sfx(t, tone(1150 + 90 * k, 0.07, 42), 0.05)
    if pause:
        t, te = pause; n = max(1, int((te - t - 0.3) / 0.32) - 1); n += n % 2          # even repeat: the pulse ends dim
        extra += (f'<g id="{id}P" opacity="0"><rect x="{cx - 26:.1f}" y="{cy - 34}" width="18" height="68" rx="7" fill="var(--ink)"/>'
                  f'<rect x="{cx + 8:.1f}" y="{cy - 34}" width="18" height="68" rx="7" fill="var(--ink)"/></g>')
        js += [f'tl.fromTo("#{id}P",{{opacity:0}},{{opacity:1,duration:0.18}},{t:.3f});',
               f'tl.to("#{id}P",{{opacity:0.3,duration:0.32,ease:"sine.inOut",yoyo:true,repeat:{n}}},{t + 0.25:.3f});']
        m.sfx(t, tone(330, 0.14, 18), 0.06)
        m.use("pause_glyph")
    if limit:
        ts, steps = limit
        extra += (f'<g id="{id}K" opacity="0"><line x1="{x100}" y1="-30" x2="{x100}" y2="{h + 30}" stroke="var(--a)" stroke-width="12" stroke-linecap="round"/>'
                  f'<circle cx="{x100}" cy="{h + 36}" r="24" fill="var(--a)" stroke="#0a0a0c" stroke-width="6"/></g>')
        js.append(f'tl.fromTo("#{id}K",{{opacity:0}},{{opacity:1,duration:0.2}},{ts:.3f});')
        for t, pct in steps:
            js.append(f'tl.to("#{id}K",{{x:{-(100 - pct) / 100 * iw:.1f},duration:0.16,ease:"power2.out"}},{t:.3f});')
            k = round((pct - 80) / 5)
            if 0 <= k <= 3:
                js.append(f'tl.to("#{id}c{k}",{{opacity:0.14,duration:0.12}},{t:.3f});')
            m.sfx(t, click(), 0.4); m.sfx(t, tone(900 - 4 * (100 - pct), 0.05, 50), 0.05)
        m.use("limit_knob")
    m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y - 110}px;width:{w + 40}px;height:{h + 170}px" viewBox="0 -110 {w + 40} {h + 170}" data-layout-allow-overflow>'
          f'<rect x="0" y="0" width="{w}" height="{h}" rx="34" fill="rgba(10,10,12,.66)" stroke="var(--ink)" stroke-width="8"/>'
          f'<rect x="{w + 6}" y="{h * 0.3:.0f}" width="18" height="{h * 0.4:.0f}" rx="8" fill="var(--ink)"/>'
          f'<rect id="{id}F" x="{p}" y="{p}" width="{0.8 * iw - g / 2:.1f}" height="{ih}" rx="20" fill="var(--a)"/>{cl}{extra}</svg>', js)
    m.use("battery_bar")


def cross_out(m, id, x, y, s, t):
    """An alert X struck over something in two fast strokes ('not this one')."""
    L = 2.83 * s; b = s + 24
    ln = lambda i, x1, x2: (f'<line id="{id}{i}" x1="{x1}" y1="{-s}" x2="{x2}" y2="{s}" stroke="var(--al)" stroke-width="30" '
                            f'stroke-linecap="round" stroke-dasharray="{L:.0f}" stroke-dashoffset="{L:.0f}"/>')
    m.add(f'<svg id="{id}" class="g" style="left:{x - b}px;top:{y - b}px;width:{2 * b}px;height:{2 * b}px;filter:drop-shadow(0 6px 14px rgba(0,0,0,.65))" viewBox="{-b} {-b} {2 * b} {2 * b}" data-layout-allow-overflow>'
          f'{ln("A", -s, s)}{ln("B", s, -s)}</svg>',
          [f'tl.set("#{id}",{{opacity:1}},{t:.3f});',
           f'tl.to("#{id}A",{{strokeDashoffset:0,duration:0.09,ease:"power2.in"}},{t:.3f});',
           f'tl.to("#{id}B",{{strokeDashoffset:0,duration:0.09,ease:"power2.in"}},{t + 0.1:.3f});'])
    for dt in (0, 0.1):
        m.sfx(t + dt, noise(0.12, 1500, 8000, 0.01, 0.1), 0.10)
    m.sfx(t + 0.17, thud(), 0.4)
    m.use("cross_out")


def slow_chevrons(m, id, x, y, t0, t_brake, n=6, gap=90):
    """A stream of chevrons rushing left that brakes to a stop and turns alert-coloured at t_brake."""
    w = n * gap; t_run = t0 + 0.2; r = max(1, round((t_brake - t_run) / 0.16)); cyc = round((t_brake - t_run) / r, 4); t_b = t_run + r * cyc
    ch = "".join(f'<path class="{id}c" d="M{k * gap + 56} 14 L{k * gap + 18} 60 L{k * gap + 56} 106" fill="none" stroke="var(--a)" '
                 f'stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>' for k in range(0, n + 2))
    m.add(f'<div id="{id}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:120px;overflow:hidden;opacity:0;'
          f'-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 17%,#000 83%,transparent 100%);mask-image:linear-gradient(90deg,transparent 0,#000 17%,#000 83%,transparent 100%)">'
          f'<svg id="{id}G" width="{w + 2 * gap}" height="120" viewBox="0 0 {w + 2 * gap} 120">{ch}</svg></div>',
          [f'tl.fromTo("#{id}",{{opacity:0}},{{opacity:1,duration:0.2}},{t0:.3f});',
           f'tl.fromTo("#{id}G",{{x:0}},{{x:{-gap},duration:{cyc},ease:"none",repeat:{r - 1},immediateRender:false}},{t_run:.3f});',
           f'tl.fromTo("#{id}G",{{x:0}},{{x:{-gap * 0.45:.0f},duration:0.6,ease:"power3.out",immediateRender:false}},{t_b + 0.001:.3f});',
           f'tl.to(".{id}c",{{stroke:"{m.AL}",duration:0.2}},{t_b:.3f});'])
    m.sfx(t_b, noise(0.5, 300, 2600, 0.02, 0.42), 0.07); m.sfx(t_b + 0.02, thud(), 0.5)
    m.use("slow_chevrons")
    return t_b


def current_bars(m, id, x, y, t0, steps, n=10, label="التيار", bw=46, bh=150, gap=12):
    """A row of level bars under a label (first bar on the right): all lit at t0, then steps=[(t, lit), ...]
    switches bars off from the far end as the level falls."""
    w = n * bw + (n - 1) * gap
    m.add(css=f"""
#{id} {{ position: absolute; left: {x}px; top: {y}px; width: {w + 56}px; padding: 20px 28px 26px; border-radius: 34px; background: rgba(10,10,12,.72); opacity: 0; }}
#{id} p {{ color: var(--as); font-size: 44px; font-weight: 800; direction: rtl; text-align: right; line-height: 1.2; margin-bottom: 14px; }}
#{id} div {{ display: flex; flex-direction: row-reverse; gap: {gap}px; }}
#{id} i {{ display: block; width: {bw}px; height: {bh}px; border-radius: 12px; background: var(--a); transform-origin: 50% 100%; }}""")
    js = [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power3.out"}},{t0:.3f});',
          f'tl.fromTo("#{id} i",{{scaleY:0}},{{scaleY:1,duration:0.22,ease:"back.out(2)",stagger:0.03}},{t0 + 0.05:.3f});']
    lit = n
    for t, k in steps:
        assert t > t0 + 0.65 and k < lit, (t, k)
        for j in range(k, lit):
            js.append(f'tl.to("#{id}b{j}",{{backgroundColor:"rgba(242,242,238,0.16)",scaleY:0.45,duration:0.18,ease:"power2.out"}},{t + 0.03 * (lit - 1 - j):.3f});')
        m.sfx(t, tone(300 + 40 * k, 0.09, 30), 0.055)
        lit = k
    for j in range(n):
        m.sfx(t0 + 0.05 + 0.03 * j, tone(500 + 60 * j, 0.04, 55), 0.03)
    m.add(f'<div id="{id}"><p>{label}</p><div>' + "".join(f'<i id="{id}b{j}"></i>' for j in range(n)) + '</div></div>', js)
    m.use("current_bars")


def life_bar(m, id, x, y, w, t0, t_age, label="عمر البطارية", frac=0.36):
    """A labelled lifespan bar: full at t0, then it shrinks towards the right and turns alert-coloured at t_age."""
    m.add(css=f"""
#{id} {{ position: absolute; left: {x}px; top: {y}px; width: {w}px; opacity: 0; }}
#{id} p {{ color: var(--ink); font-size: 50px; font-weight: 800; direction: rtl; text-align: center; line-height: 1.2; margin-bottom: 16px; text-shadow: 0 4px 18px rgba(0,0,0,.8); }}
#{id} div {{ height: 76px; border-radius: 38px; border: 7px solid var(--ink); background: rgba(10,10,12,.7); padding: 9px; }}
#{id}F {{ display: block; height: 100%; border-radius: 22px; background: var(--a); transform-origin: 100% 50%; }}""")
    m.add(f'<div id="{id}"><p>{label}</p><div><b id="{id}F"></b></div></div>',
          [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power3.out"}},{t0:.3f});',
           f'tl.to("#{id}F",{{scaleX:{frac},backgroundColor:"{m.AL}",duration:0.75,ease:"power2.in"}},{t_age:.3f});'])
    m.sfx(t_age, tone(620, 0.75, 3, f2=190), 0.06)
    m.use("life_bar")


def slot_grid(m, id, x, y, t0, fast, hunts, cols=5, rows=2, sw=96, sh=120, gap=14):
    """A small car park of cols x rows bays (first bay top right). All bays but the last len(hunts) fill in a quick
    stagger over fast=(start, end); each hunt=(t_start, t_park) sends one car cruising back and forth in the
    lane above the bays until it finally parks in the next free bay."""
    N = cols * rows; nf = N - len(hunts); W = cols * sw + (cols - 1) * gap; lane = 104; cwid, chei = sw - 26, sh - 28
    m.add(css=f"""
#{id} {{ position: absolute; left: {x}px; top: {y}px; width: {W + 48}px; height: {lane + rows * sh + (rows - 1) * gap + 44}px; padding: 22px 24px; border-radius: 34px; background: rgba(10,10,12,.74); opacity: 0; }}
#{id} .bays {{ position: absolute; left: 24px; top: {22 + lane}px; display: grid; grid-template-columns: repeat({cols}, {sw}px); gap: {gap}px; direction: rtl; }}
#{id} .bays div {{ width: {sw}px; height: {sh}px; border-radius: 16px; border: 5px dashed rgba(242,242,238,.5); display: flex; align-items: center; justify-content: center; }}
#{id} .bays i {{ display: block; width: {cwid}px; height: {chei}px; border-radius: 16px; background: var(--a); }}
#{id} u {{ position: absolute; left: {24 + W - sw + 13}px; top: {22 + (lane - chei) // 2}px; width: {cwid}px; height: {chei}px; border-radius: 16px; background: var(--as); opacity: 0; }}""")
    js = [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power3.out"}},{t0:.3f});',
          f'tl.set("#{id} .bays i",{{scale:0}},0);']
    each = (fast[1] - fast[0]) / nf
    for k in range(nf):
        js.append(f'tl.to("#{id}c{k}",{{scale:1,duration:0.16,ease:"back.out(2.4)"}},{fast[0] + k * each:.3f});')
        m.sfx(fast[0] + k * each, tone(620 + 45 * k, 0.05, 55), 0.04)
    for j, (ts, tp) in enumerate(hunts):
        k = nf + j; ci, ri = k % cols, k // cols; leg = min(0.36, (tp - 0.32 - ts) / 2)
        r = max(1, int((tp - 0.3 - ts) / leg) - 1); r -= (r + 1) % 2                     # odd repeat: the cruise ends where it began
        r = max(1, r)
        dy = lane - (lane - chei) // 2 + ri * (sh + gap) + (sh - chei) // 2
        js += [f'tl.fromTo("#{id}u{j}",{{opacity:0}},{{opacity:1,duration:0.1}},{ts - 0.1:.3f});',
               f'tl.fromTo("#{id}u{j}",{{x:0}},{{x:{-(W - sw)},duration:{leg},ease:"sine.inOut",yoyo:true,repeat:{r},immediateRender:false}},{ts:.3f});',
               f'tl.to("#{id}u{j}",{{x:{-ci * (sw + gap)},y:{dy},backgroundColor:"{m.A}",duration:0.26,ease:"power2.inOut"}},{tp - 0.27:.3f});']
        assert ts + leg * (r + 1) < tp - 0.27, (ts, tp, r)
        m.sfx(tp - 0.02, thud(), 0.3); m.sfx(tp - 0.02, tone(980, 0.06, 45), 0.05)
    bays = "".join(f'<div><i id="{id}c{k}"></i></div>' if k < nf else '<div></div>' for k in range(N))
    cars = "".join(f'<u id="{id}u{j}"></u>' for j in range(len(hunts)))
    m.add(f'<div id="{id}"><div class="bays">{bays}</div>{cars}</div>', js)
    m.use("slot_grid")


def thermo_rise(m, id, x, y, t0, t_hot, h=430):
    """A thermometer whose column climbs and turns alert-coloured, then shivers at t_hot. x, y = top-left."""
    ticks = "".join(f'<line x1="128" y1="{40 + k * (h - 60) / 4:.0f}" x2="152" y2="{40 + k * (h - 60) / 4:.0f}" stroke="var(--ink)" stroke-width="6" stroke-linecap="round"/>' for k in range(5))
    m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:170px;height:{h + 150}px;filter:drop-shadow(0 8px 20px rgba(0,0,0,.6))" viewBox="0 0 170 {h + 150}" data-layout-allow-overflow>'
          f'<rect x="45" y="8" width="70" height="{h + 40}" rx="35" fill="rgba(10,10,12,.72)" stroke="var(--ink)" stroke-width="8"/>'
          f'<circle cx="80" cy="{h + 76}" r="66" fill="rgba(10,10,12,.72)" stroke="var(--ink)" stroke-width="8"/>'
          f'<rect id="{id}C" x="63" y="28" width="34" height="{h + 20}" rx="17" fill="var(--a)"/>'
          f'<circle id="{id}B" cx="80" cy="{h + 76}" r="46" fill="var(--a)"/>{ticks}</svg>',
          [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power3.out"}},{t0:.3f});',
           f'tl.fromTo("#{id}C",{{scaleY:0.2,svgOrigin:"80 {h + 48}"}},{{scaleY:1,svgOrigin:"80 {h + 48}",duration:{t_hot - t0 - 0.25:.3f},ease:"power1.in"}},{t0 + 0.25:.3f});',
           f'tl.to(["#{id}C","#{id}B"],{{fill:"{m.AL}",duration:0.3}},{t_hot - 0.3:.3f});',
           f'tl.fromTo("#{id}",{{x:-7}},{{x:7,duration:0.05,ease:"sine.inOut",yoyo:true,repeat:7,immediateRender:false}},{t_hot:.3f});',
           f'tl.set("#{id}",{{x:0}},{t_hot + 0.41:.3f});'])
    m.sfx(t0 + 0.25, tone(240, t_hot - t0 - 0.25, 2.2, f2=880), 0.05); m.sfx(t_hot, noise(0.4, 2000, 9000, 0.01, 0.35), 0.05)
    m.use("thermo_rise")


def week_dots(m, id, x, y, t0, t1, labels=("س", "ح", "ن", "ث", "ر", "خ", "ج"), r=44, gap=28):
    """Day dots (first on the right) that light up one after another, then a line threads under them:
    a routine being learned."""
    n = len(labels); W = n * 2 * r + (n - 1) * gap; H = 2 * r + 56; step = (t1 - 0.45 - (t0 + 0.25)) / (n - 1)
    dots, js = "", [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power3.out"}},{t0:.3f});']
    for k, lab in enumerate(labels):
        cx = W - r - k * (2 * r + gap); tk = t0 + 0.25 + k * step
        dots += (f'<circle id="{id}d{k}" cx="{cx}" cy="{r + 6}" r="{r}" fill="rgba(10,10,12,.72)" stroke="var(--ink)" stroke-width="6"/>'
                 f'<text id="{id}t{k}" x="{cx}" y="{r + 24}" font-size="50" font-weight="800" fill="var(--ink)" text-anchor="middle">{lab}</text>')
        js += [f'tl.to("#{id}d{k}",{{fill:"{m.A}",stroke:"{m.A}",duration:0.12}},{tk:.3f});',
               f'tl.to("#{id}t{k}",{{fill:"#0a0a0c",duration:0.12}},{tk:.3f});']
        m.sfx(tk, tone(520 + 55 * k, 0.07, 40), 0.045)
    js.append(f'tl.to("#{id}L",{{strokeDashoffset:0,duration:0.35,ease:"power2.out"}},{t1 - 0.4:.3f});')
    m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:{W}px;height:{H}px" viewBox="0 0 {W} {H}" data-layout-allow-overflow>'
          f'<rect x="-26" y="-20" width="{W + 52}" height="{H + 36}" rx="40" fill="rgba(10,10,12,.5)"/>{dots}'
          f'<path id="{id}L" d="M{W - 8} {H - 8} H8" fill="none" stroke="var(--as)" stroke-width="10" stroke-linecap="round" pathLength="1" stroke-dasharray="1 1.2" stroke-dashoffset="1.1"/></svg>', js)
    m.use("week_dots")


def shield_draw(m, id, x, y, s, t, check=True):
    """A shield outline that draws itself around a point (x, y), optionally with a check mark inside: protected.
    s scales the 156 x 192 shield."""
    ck = (f'<path id="{id}K" d="M-34 6 L-8 34 L40 -26" fill="none" stroke="var(--a)" stroke-width="13" stroke-linecap="round" stroke-linejoin="round" '
          f'pathLength="1" stroke-dasharray="1 1.2" stroke-dashoffset="1.1"/>') if check else ""
    js = [f'tl.set("#{id}",{{opacity:1}},{t:.3f});',
          f'tl.to("#{id}P",{{strokeDashoffset:0,duration:0.55,ease:"power2.inOut"}},{t:.3f});',
          f'tl.fromTo("#{id}",{{scale:1,transformOrigin:"50% 50%"}},{{scale:1.05,duration:0.18,ease:"sine.inOut",yoyo:true,repeat:1,immediateRender:false}},{t + 0.6:.3f});']
    if check:
        js.append(f'tl.to("#{id}K",{{strokeDashoffset:0,duration:0.22,ease:"power2.out"}},{t + 0.5:.3f});')
    m.add(f'<svg id="{id}" class="g" style="left:{x - 110 * s:.0f}px;top:{y - 110 * s:.0f}px;width:{220 * s:.0f}px;height:{230 * s:.0f}px;filter:drop-shadow(0 0 22px rgba(var(--ar),.75))" viewBox="-110 -110 220 230" data-layout-allow-overflow>'
          f'<path id="{id}P" d="M0 -92 L78 -62 V0 C78 52 40 84 0 100 C-40 84 -78 52 -78 0 V-62 Z" fill="rgba(var(--ar),.10)" stroke="var(--a)" stroke-width="7" stroke-linejoin="round" '
          f'pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>{ck}</svg>', js)
    m.sfx(t, tone(520, 0.6, 5, f2=1040), 0.06); m.sfx(t + 0.55, tone(1320, 0.3, 9), 0.05)
    m.use("shield_draw")


# ------------------------------------------------------------------ moves (first used in R12, format B "صح أم خطأ؟")
def phone_sink(m, id, x, y, t0, t1, w=230, drop=300):
    """An outlined phone that tilts and sinks out of sight between t0 and t1: buried."""
    h = int(w * 2.05)
    m.add(f'<svg id="{id}" class="g" style="left:{x - w // 2}px;top:{y - h // 2}px;width:{w}px;height:{h}px;filter:drop-shadow(0 8px 18px rgba(0,0,0,.6))" viewBox="0 0 {w} {h}" data-layout-allow-overflow>'
          f'<rect x="8" y="8" width="{w - 16}" height="{h - 16}" rx="{w * 0.16:.0f}" fill="rgba(10,10,12,.55)" stroke="var(--ink)" stroke-width="10"/>'
          f'<rect x="{w * 0.34:.0f}" y="26" width="{w * 0.32:.0f}" height="16" rx="8" fill="var(--ink)"/>'
          f'<rect x="{w * 0.40:.0f}" y="{h - 32}" width="{w * 0.20:.0f}" height="10" rx="5" fill="var(--al)"/></svg>',
          [f'tl.fromTo("#{id}",{{opacity:0,y:-60,rotation:-8}},{{opacity:1,y:0,rotation:-8,duration:0.2,ease:"power2.out"}},{t0:.3f});',
           f'tl.to("#{id}",{{y:{drop},rotation:-20,duration:{t1 - t0 - 0.21:.3f},ease:"power1.in"}},{t0 + 0.201:.3f});',
           f'tl.to("#{id}",{{opacity:0,duration:0.28}},{t1 - 0.3:.3f});'])
    m.sfx(t0 + 0.2, noise(max(0.3, t1 - t0 - 0.2), 900, 5000, 0.1, 0.3), 0.05)
    m.use("phone_sink")


def drops_pull(m, id, x, y, t0, t1, n=4, spread=260, color="var(--a)", size=1.0):
    """Water drops that fall to one point (x, y) and shrink away one after another: 'it pulls the water in'
    (use it for a belief being shown, then answer it)."""
    drop = "M0 -34 C18 -8 26 6 26 18 A26 26 0 1 1 -26 18 C-26 6 -18 -8 0 -34 Z"
    step = (t1 - t0) / n; els, js = "", [f'tl.set("#{id}",{{opacity:1}},{t0:.3f});']
    for k in range(n):
        dx = int((k - (n - 1) / 2) * spread / max(1, n - 1)); tk = t0 + k * step
        els += f'<path id="{id}d{k}" d="{drop}" fill="{color}" stroke="rgba(10,10,12,.55)" stroke-width="3" opacity="0"/>'
        js += [f'tl.set("#{id}d{k}",{{opacity:1}},{tk:.3f});',
               f'tl.fromTo("#{id}d{k}",{{x:{dx},y:-230,scale:{size}}},{{x:{dx * 0.25:.0f},y:0,scale:{size},duration:{step * 0.7:.3f},ease:"power2.in",immediateRender:false}},{tk:.3f});',
               f'tl.to("#{id}d{k}",{{scale:0,opacity:0,duration:{step * 0.25:.3f},ease:"power2.in",transformOrigin:"50% 50%"}},{tk + step * 0.7 + 0.001:.3f});']
        m.sfx(tk + step * 0.7, tone(1300, 0.08, 45, f2=700), 0.05)
    m.add(f'<svg id="{id}" class="g" style="left:{x - 200}px;top:{y - 280}px;width:400px;height:340px;filter:drop-shadow(0 6px 12px rgba(0,0,0,.6))" viewBox="-200 -280 400 340" data-layout-allow-overflow>{els}</svg>', js)
    m.use("drops_pull")


def verdict_stamp(m, id, x, y, t, text="خطأ", ok=False, s=1.0, hold=None, fs=None):
    """A rubber-stamp verdict that slams onto the picture: alert colour for wrong, accent for right. hold = the
    time it leaves again (None: it stays)."""
    col = "var(--a)" if ok else "var(--al)"; w, h, b = int(430 * s), int(210 * s), int(12 * s)
    m.add(f'<div id="{id}" style="position:absolute;left:{x - w // 2}px;top:{y - h // 2}px;width:{w}px;height:{h}px;opacity:0;border:{b}px solid {col};border-radius:{int(34 * s)}px;'
          f'background:rgba(10,10,12,.66);color:{col};font-size:{fs or int(124 * s)}px;white-space:nowrap;font-weight:700;line-height:{int((h - 2 * b) * 0.93)}px;text-align:center;direction:rtl;'
          f'box-shadow:0 14px 40px rgba(0,0,0,.55)">{text}</div>',
          [f'tl.fromTo("#{id}",{{opacity:0,scale:2.3,rotation:-16}},{{opacity:1,scale:1,rotation:-7,duration:0.16,ease:"power3.in"}},{t:.3f});',
           f'tl.fromTo("#{id}",{{y:0}},{{y:10,duration:0.05,yoyo:true,repeat:1,ease:"sine.inOut",immediateRender:false}},{t + 0.17:.3f});'])
    if hold:
        m.add(js=f'tl.to("#{id}",{{opacity:0,duration:0.15}},{hold:.3f});')
    m.sfx(t + 0.14, thud(), 0.75 * min(1, s)); m.sfx(t + 0.14, click(), 0.5 * min(1, s))
    m.sfx(t + 0.2, tone(880, 0.35, 8, f2=1320) if ok else tone(220, 0.3, 9, f2=150), 0.08 * min(1, s))
    m.use("verdict_stamp")


def particle_stream(m, id, x1, y1, t0, t1, n=26, seed=7, reach=420):
    """Small pale particles that drift in from above and vanish into one point (x1, y1), which pulses in the alert
    colour: fine grit getting into an opening."""
    rnd = random.Random(seed); els, js = "", [f'tl.set("#{id}",{{opacity:1}},{t0:.3f});']
    span = t1 - t0 - 0.6
    for k in range(n):
        a = rnd.uniform(-2.6, -0.5); r = rnd.uniform(0.55, 1.0) * reach
        sx, sy = r * math.cos(a), r * math.sin(a); tk = round(t0 + span * k / n, 3); d = round(rnd.uniform(0.45, 0.6), 2); rr = rnd.uniform(10, 17)
        els += f'<ellipse id="{id}p{k}" cx="0" cy="0" rx="{rr:.1f}" ry="{rr * 0.55:.1f}" fill="#f6f1e4" stroke="rgba(10,10,12,.5)" stroke-width="2" transform="rotate({rnd.uniform(-40, 40):.0f})" opacity="0"/>'
        js += [f'tl.set("#{id}p{k}",{{opacity:1}},{tk:.3f});',
               f'tl.fromTo("#{id}p{k}",{{x:{sx:.0f},y:{sy:.0f}}},{{x:0,y:0,duration:{d:.2f},ease:"power1.in",immediateRender:false}},{tk:.3f});',
               f'tl.set("#{id}p{k}",{{opacity:0}},{tk + d + 0.012:.3f});']
    els += f'<circle id="{id}R" cx="0" cy="0" r="70" fill="rgba(var(--alr),.16)" stroke="var(--al)" stroke-width="14" opacity="0"/>'
    js += [f'tl.fromTo("#{id}R",{{opacity:0}},{{opacity:1,duration:0.2}},{t0 + 0.45:.3f});',
           f'tl.fromTo("#{id}R",{{scale:0.8,transformOrigin:"50% 50%"}},{{scale:1.35,duration:0.4,ease:"sine.inOut",yoyo:true,repeat:{max(1, int(span / 0.4))},immediateRender:false}},{t0 + 0.45:.3f});']
    m.add(f'<svg id="{id}" class="g" style="left:{x1 - reach}px;top:{y1 - reach}px;width:{2 * reach}px;height:{2 * reach}px;filter:drop-shadow(0 4px 8px rgba(0,0,0,.6))" viewBox="{-reach} {-reach} {2 * reach} {2 * reach}" data-layout-allow-overflow>{els}</svg>', js)
    for k in range(0, n, 3):
        m.sfx(t0 + span * k / n + 0.45, noise(0.05, 3000, 9000, 0.002, 0.04), 0.05)
    m.use("particle_stream")


def big_mark(m, id, x, y, t, glyph="؟", size=420, alert=False):
    """One huge glyph that pops in and breathes once: a question mark for a second hook."""
    col = "var(--al)" if alert else "var(--a)"
    m.add(f'<div id="{id}" style="position:absolute;left:{x - size // 2}px;top:{y - size // 2}px;width:{size}px;height:{size}px;opacity:0;color:{col};font-size:{size}px;font-weight:700;'
          f'line-height:{size}px;text-align:center;text-shadow:0 10px 40px rgba(0,0,0,.75)">{glyph}</div>',
          [f'tl.fromTo("#{id}",{{opacity:0,scale:0.3,rotation:-25}},{{opacity:1,scale:1,rotation:0,duration:0.28,ease:"back.out(2.4)"}},{t:.3f});',
           f'tl.fromTo("#{id}",{{y:0}},{{y:-18,duration:0.4,ease:"sine.inOut",yoyo:true,repeat:1,immediateRender:false}},{t + 0.3:.3f});'])
    m.sfx(t, tone(660, 0.25, 10, f2=990), 0.07)
    m.use("big_mark")


def drip_fall(m, id, x, y, times, fall=330, color="var(--a)", size=1.0):
    """Drops that leave one point (x, y) and fall, each at its own time, beside an arrow that draws itself downward."""
    drop = "M0 -30 C16 -6 22 6 22 16 A22 22 0 1 1 -22 16 C-22 6 -16 -6 0 -30 Z"
    els, js = "", [f'tl.set("#{id}",{{opacity:1}},{times[0] - 0.1:.3f});']
    for k, tk in enumerate(times):
        els += f'<path id="{id}d{k}" d="{drop}" fill="{color}" stroke="rgba(10,10,12,.55)" stroke-width="3" opacity="0"/>'
        js += [f'tl.fromTo("#{id}d{k}",{{opacity:0,y:0,scale:{0.4 * size:.2f},transformOrigin:"50% 0%"}},{{opacity:1,y:26,scale:{size},duration:0.12,ease:"power1.out"}},{tk:.3f});',
               f'tl.to("#{id}d{k}",{{y:{fall},duration:0.42,ease:"power2.in"}},{tk + 0.121:.3f});',
               f'tl.to("#{id}d{k}",{{opacity:0,duration:0.1}},{tk + 0.45:.3f});']
        m.sfx(tk + 0.5, tone(1400, 0.08, 45, f2=800), 0.06)
    els += (f'<path id="{id}A" d="M84 40 V{fall - 60} M58 {fall - 96} L84 {fall - 60} L110 {fall - 96}" fill="none" stroke="var(--ink)" stroke-width="18" '
            f'stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>')
    js.append(f'tl.to("#{id}A",{{strokeDashoffset:0,duration:0.35,ease:"power2.out"}},{times[0]:.3f});')
    m.add(f'<svg id="{id}" class="g" style="left:{x - 60}px;top:{y - 40}px;width:220px;height:{fall + 80}px;filter:drop-shadow(0 6px 12px rgba(0,0,0,.6))" viewBox="-60 -40 220 {fall + 80}" data-layout-allow-overflow>{els}</svg>', js)
    m.use("drip_fall")


def air_lines(m, id, x, y, w, t0, t1, n=4, gap=92):
    """Wavy lines of moving air that travel across a zone, right to left, from t0 to t1."""
    els, js = "", [f'tl.fromTo("#{id}",{{opacity:0}},{{opacity:1,duration:0.25}},{t0:.3f});']
    seg = w / 4
    for k in range(n):
        yy = k * gap + 40
        d = f"M{w} {yy} " + " ".join(f"q{-seg / 2:.0f} {-22 if j % 2 == 0 else 22} {-seg:.0f} 0" for j in range(4))
        els += (f'<path id="{id}l{k}" d="{d}" fill="none" stroke="var(--a)" stroke-width="12" opacity="{0.95 - 0.15 * k:.2f}" '
                f'pathLength="1" stroke-dasharray="0.45 0.55" stroke-dashoffset="0.45"/>')
        js.append(f'tl.fromTo("#{id}l{k}",{{strokeDashoffset:0.45}},{{strokeDashoffset:{-(2 + k % 2) - 0.55:.2f},duration:{t1 - t0:.3f},ease:"none",immediateRender:false}},{t0 + 0.05 * k:.3f});')
    m.add(f'<svg id="{id}" class="g" style="left:{x}px;top:{y}px;width:{w}px;height:{n * gap + 40}px;filter:drop-shadow(0 4px 10px rgba(0,0,0,.55))" viewBox="0 0 {w} {n * gap + 40}" data-layout-allow-overflow>{els}</svg>', js)
    m.sfx(t0, noise(max(0.6, t1 - t0), 300, 2200, 0.4, 0.5), 0.05)
    m.use("air_lines")


def timer_ring(m, id, x, y, r, t0, t1, minutes=30, unit="دقيقة", steps=6):
    """A ring that closes from t0 to t1 while the number inside counts up to `minutes`: a wait, compressed."""
    js = [f'tl.fromTo("#{id}",{{opacity:0,scale:0.7,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:0.25,ease:"back.out(2)"}},{t0 - 0.25:.3f});',
          f'tl.to("#{id}P",{{strokeDashoffset:0,duration:{t1 - t0:.3f},ease:"none"}},{t0:.3f});']
    for k in range(1, steps + 1):
        tk = t0 + (t1 - t0) * k / steps
        js.append(f'tl.set("#{id}N",{{textContent:"{round(minutes * k / steps)}"}},{tk:.3f});')
        m.sfx(tk, tone(1500, 0.3, 9) if k == steps else tone(1000, 0.06, 40), 0.05)
    m.add(f'<svg id="{id}" class="g" style="left:{x - r - 30}px;top:{y - r - 30}px;width:{2 * r + 60}px;height:{2 * r + 60}px;filter:drop-shadow(0 8px 20px rgba(0,0,0,.6))" viewBox="{-r - 30} {-r - 30} {2 * r + 60} {2 * r + 60}" data-layout-allow-overflow>'
          f'<circle r="{r}" fill="rgba(10,10,12,.74)" stroke="rgba(242,242,238,.25)" stroke-width="16"/>'
          f'<circle id="{id}P" r="{r}" fill="none" stroke="var(--a)" stroke-width="16" transform="rotate(-90)" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>'
          f'<text id="{id}N" y="{r * 0.16:.0f}" font-size="{r * 0.95:.0f}" font-weight="700" fill="var(--ink)" text-anchor="middle" direction="ltr">0</text>'
          f'<text y="{r * 0.62:.0f}" font-size="{r * 0.30:.0f}" font-weight="600" fill="var(--as)" text-anchor="middle">{unit}</text></svg>', js)
    m.use("timer_ring")


def ban_ring(m, id, x, y, r, t):
    """A 'not allowed' sign drawn over something: the ring closes, then the bar strikes through it."""
    k = r * 0.707
    m.add(f'<svg id="{id}" class="g" style="left:{x - r - 24}px;top:{y - r - 24}px;width:{2 * r + 48}px;height:{2 * r + 48}px;filter:drop-shadow(0 8px 18px rgba(0,0,0,.65))" viewBox="{-r - 24} {-r - 24} {2 * r + 48} {2 * r + 48}" data-layout-allow-overflow>'
          f'<circle id="{id}C" r="{r}" fill="rgba(var(--alr),.12)" stroke="var(--al)" stroke-width="26" transform="rotate(-135)" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>'
          f'<line id="{id}B" x1="{-k:.0f}" y1="{-k:.0f}" x2="{k:.0f}" y2="{k:.0f}" stroke="var(--al)" stroke-width="26" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></svg>',
          [f'tl.set("#{id}",{{opacity:1}},{t:.3f});',
           f'tl.to("#{id}C",{{strokeDashoffset:0,duration:0.2,ease:"power2.inOut"}},{t:.3f});',
           f'tl.to("#{id}B",{{strokeDashoffset:0,duration:0.1,ease:"power2.in"}},{t + 0.2:.3f});'])
    m.sfx(t, noise(0.22, 1200, 7000, 0.02, 0.15), 0.08); m.sfx(t + 0.28, thud(), 0.6)
    m.use("ban_ring")


# ------------------------------------------------------------------ moves (first used in R13, format F "guess")
def spot_ring(m, id, x, y, r, t0, t1, alert=False):
    """A thin ring that draws itself around a small detail and keeps sending out a halo until t1: 'look here'."""
    col = "var(--al)" if alert else "var(--a)"; s = 2 * r + 30; n = max(1, int((t1 - t0 - 0.3) / 0.9))
    m.add(f'<svg id="{id}" class="g" style="left:{x - s}px;top:{y - s}px;width:{2 * s}px;height:{2 * s}px;filter:drop-shadow(0 4px 12px rgba(0,0,0,.7))" viewBox="{-s} {-s} {2 * s} {2 * s}" data-layout-allow-overflow>'
          f'<circle id="{id}C" r="{r}" fill="none" stroke="{col}" stroke-width="9" transform="rotate(-90)" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>'
          f'<circle id="{id}H" r="{r}" fill="none" stroke="{col}" stroke-width="5" opacity="0"/></svg>',
          [f'tl.set("#{id}",{{opacity:1}},{t0:.3f});',
           f'tl.to("#{id}C",{{strokeDashoffset:0,duration:0.28,ease:"power2.out"}},{t0:.3f});',
           f'tl.fromTo("#{id}H",{{opacity:0.9,scale:1,svgOrigin:"0 0"}},{{opacity:0,scale:1.9,duration:0.8,ease:"power1.out",repeat:{n - 1},repeatDelay:0.1,immediateRender:false}},{t0 + 0.3:.3f});',
           f'tl.to("#{id}",{{opacity:0,duration:0.15}},{t1:.3f});'])
    m.sfx(t0 + 0.05, tone(1320, 0.12, 22), 0.05)
    m.use("spot_ring")


_ICONS = {"reset": '<path d="M78 50a28 28 0 1 1-9-20.6"/><path d="M70 12v19H51"/>',
          "vent": '<path d="M18 32q16-12 32 0t32 0"/><path d="M18 52q16-12 32 0t32 0"/><path d="M18 72q16-12 32 0t32 0"/>',
          "mic": '<rect x="38" y="10" width="24" height="46" rx="12"/><path d="M26 42v4a24 24 0 0 0 48 0v-4"/><path d="M50 70v18M36 88h28"/>',
          "bolt": '<path d="M56 8L24 56h24l-6 36 34-50H52z"/>',
          "bell": '<path d="M28 68V46a22 22 0 0 1 44 0v22l8 8H20z"/><path d="M42 84a8 8 0 0 0 16 0"/>',
          "camera": '<rect x="10" y="28" width="80" height="56" rx="10"/><path d="M34 28l6-12h20l6 12"/><circle cx="50" cy="56" r="15"/>'}


def option_tiles(m, id, x, y, opts, times, t_pick, pick, w=250, h=236, gap=20):
    """A guess with a countdown: icon tiles appear one by one from the right (Arabic reading order), each carrying a
    countdown digit while a bar drains under them; at t_pick the right tile fills with the accent and the others sink
    back. opts = [(icon, label)], icon in reset / vent / mic; times = when each tile appears; pick = the right index."""
    n = len(opts); W = n * w + (n - 1) * gap; ids = [f"{id}T{k}" for k in range(n)]
    tiles = ""; js = [f'tl.set("#{id}",{{opacity:1}},{times[0] - 0.01:.3f});']
    for k, (icon, label) in enumerate(opts):
        lx = W - (k + 1) * w - k * gap
        tiles += (f'<div id="{id}T{k}" style="position:absolute;left:{lx}px;top:0;width:{w}px;height:{h}px;opacity:0;border-radius:30px;background:rgba(10,10,12,.76);'
                  f'border:4px solid rgba(242,242,238,.5);color:var(--ink);box-shadow:0 12px 30px rgba(0,0,0,.5);box-sizing:border-box">'
                  f'<svg viewBox="0 0 100 100" style="position:absolute;left:{(w - 118) // 2 - 4}px;top:22px;width:118px;height:118px;overflow:visible" fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round" stroke-linejoin="round">{_ICONS[icon]}</svg>'
                  f'<div style="position:absolute;left:-4px;top:{h - 84}px;width:{w}px;font-size:44px;font-weight:700;line-height:56px;text-align:center;direction:rtl;white-space:nowrap">{label}</div>'
                  f'<div id="{id}D{k}" style="position:absolute;left:-18px;top:-24px;width:62px;height:62px;border-radius:50%;background:var(--a);color:#0a0a0c;font-size:40px;font-weight:700;line-height:62px;text-align:center;direction:ltr">{n - k}</div></div>')
        js.append(f'tl.fromTo("#{id}T{k}",{{opacity:0,y:40,scale:0.85}},{{opacity:1,y:0,scale:1,duration:0.26,ease:"back.out(2)"}},{times[k]:.3f});')
        m.sfx(times[k], tock(), 0.55); m.sfx(times[k] + 0.02, tone(700 + 90 * k, 0.08, 30), 0.04)
    others = ",".join(f'"#{i}"' for j, i in enumerate(ids) if j != pick)
    js += [f'tl.fromTo("#{id}B",{{opacity:0}},{{opacity:1,duration:0.2}},{times[0]:.3f});',
           f'tl.fromTo("#{id}BF",{{scaleX:1}},{{scaleX:0,duration:{t_pick - times[0] - 0.05:.3f},ease:"none",immediateRender:false}},{times[0]:.3f});',
           f'tl.to([{",".join(f"""\"#{id}D{k}\"""" for k in range(n))}],{{opacity:0,duration:0.12}},{t_pick - 0.02:.3f});',
           f'tl.to("#{id}B",{{opacity:0,duration:0.15}},{t_pick:.3f});',
           f'tl.to("#{ids[pick]}",{{backgroundColor:"{m.A}",borderColor:"{m.A}",color:"#0a0a0c",scale:1.1,duration:0.22,ease:"back.out(3)"}},{t_pick:.3f});',
           f'tl.to([{others}],{{opacity:0.3,scale:0.9,duration:0.25}},{t_pick:.3f});']
    m.add(f'<div id="{id}" style="position:absolute;left:{x}px;top:{y}px;width:{W}px;height:{h + 40}px;opacity:0">{tiles}'
          f'<div id="{id}B" style="position:absolute;left:0;top:{h + 22}px;width:{W}px;height:10px;border-radius:5px;background:rgba(242,242,238,.28);opacity:0">'
          f'<div id="{id}BF" style="width:100%;height:100%;border-radius:5px;background:var(--a);transform-origin:100% 50%"></div></div></div>', js)
    m.sfx(t_pick, click(), 0.6); m.sfx(t_pick + 0.03, tone(880, 0.4, 8, f2=1320), 0.08)
    m.use("option_tiles")


def sound_arcs(m, id, x, y, t0, t1, n=3, r0=440, r1=215, period=1.1):
    """Arcs of sound that close in on a point from the left, the right and above, again and again: something there
    is listening."""
    R = r0 + 24; c40, s40 = r0 * math.cos(math.radians(40)), r0 * math.sin(math.radians(40))
    shapes = [f'M{c40:.1f} {-s40:.1f}A{r0} {r0} 0 0 1 {c40:.1f} {s40:.1f}', f'M{-c40:.1f} {-s40:.1f}A{r0} {r0} 0 0 0 {-c40:.1f} {s40:.1f}',
              f'M{-s40:.1f} {-c40:.1f}A{r0} {r0} 0 0 1 {s40:.1f} {-c40:.1f}']
    reps = max(1, int((t1 - t0) / period)); paths = ""; js = [f'tl.set("#{id}",{{opacity:1}},{t0:.3f});']
    for k in range(n):
        paths += "".join(f'<path class="{id}A{k}" d="{d}" fill="none" stroke="var(--a)" stroke-width="10" stroke-linecap="round" opacity="0"/>' for d in shapes)
        js.append(f'tl.fromTo(".{id}A{k}",{{scale:1,opacity:0,svgOrigin:"0 0"}},{{scale:{r1 / r0:.3f},opacity:1,duration:{period * 0.72:.3f},ease:"power1.in",'
                  f'repeat:{reps - 1},repeatDelay:{period * 0.28:.3f},immediateRender:false}},{t0 + k * period / n:.3f});')
    js.append(f'tl.to("#{id}",{{opacity:0,duration:0.15}},{t1:.3f});')
    m.add(f'<svg id="{id}" class="g" style="left:{x - R}px;top:{y - R}px;width:{2 * R}px;height:{2 * R}px;filter:drop-shadow(0 4px 10px rgba(0,0,0,.6))" viewBox="{-R} {-R} {2 * R} {2 * R}" data-layout-allow-overflow>{paths}</svg>', js)
    m.use("sound_arcs")


def edge_diagram(m, id, x, y, t_in, t_pin, t_labels, t_hurt, t_big, t_notch, t_ok, labels=("ميكروفون", "الشريحة")):
    """A drawn phone edge on a panel, with two holes side by side: the small microphone hole and the larger SIM hole
    in its tray. t_pin: a pin dives at the microphone hole and is refused (alert flash, the panel shakes);
    t_labels: both holes are named; t_hurt: the microphone hole pulses in the alert colour; t_big: the SIM hole
    swells; t_notch: the recess around it is drawn; t_ok: the pin goes into the right hole and the tray pops out."""
    ink = "var(--ink)"; mx, sx, cy = 540, 424, 215
    svg = (f'<svg viewBox="0 0 810 310" style="position:absolute;left:0;top:0;width:810px;height:310px;overflow:visible" data-layout-allow-overflow>'
           f'<rect x="36" y="176" width="738" height="78" rx="39" fill="#262a31" stroke="{ink}" stroke-width="4"/>'
           f'<g id="{id}TR"><rect x="150" y="188" width="310" height="54" rx="12" fill="#3a404a" stroke="{ink}" stroke-width="3"/>'
           f'<circle id="{id}S" cx="{sx}" cy="{cy}" r="14" fill="#0a0a0c" stroke="{ink}" stroke-width="3"/>'
           f'<circle id="{id}N" cx="{sx}" cy="{cy}" r="25" fill="none" stroke="var(--a)" stroke-width="6" transform="rotate(-90 {sx} {cy})" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></g>'
           f'<circle id="{id}M" cx="{mx}" cy="{cy}" r="9" fill="#0a0a0c" stroke="{ink}" stroke-width="3"/>'
           f'<circle id="{id}MB" cx="{mx}" cy="{cy}" r="12" fill="none" stroke="var(--al)" stroke-width="6" opacity="0"/>'
           f'<g id="{id}LM" opacity="0"><text x="650" y="118" font-size="48" font-weight="700" fill="var(--al)" text-anchor="middle" direction="rtl">{labels[0]}</text>'
           f'<path d="M620 136L550 200" stroke="var(--al)" stroke-width="5" stroke-linecap="round" fill="none"/></g>'
           f'<g id="{id}LS" opacity="0"><text x="290" y="118" font-size="48" font-weight="700" fill="var(--a)" text-anchor="middle" direction="rtl">{labels[1]}</text>'
           f'<path d="M322 136L410 198" stroke="var(--a)" stroke-width="5" stroke-linecap="round" fill="none"/></g>'
           f'<g id="{id}P" opacity="0"><line x1="0" y1="-96" x2="0" y2="-8" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>'
           f'<circle cx="0" cy="-120" r="22" fill="none" stroke="{ink}" stroke-width="7"/></g></svg>')
    th = t_pin + 0.13
    js = [f'tl.fromTo("#{id}",{{opacity:0,y:40}},{{opacity:1,y:0,duration:0.3,ease:"power2.out"}},{t_in:.3f});',
          f'tl.set("#{id}P",{{x:{mx},y:150}},{t_in:.3f});',
          f'tl.to("#{id}P",{{opacity:1,duration:0.15}},{t_pin - 0.32:.3f});',
          f'tl.to("#{id}P",{{y:212,duration:0.13,ease:"power2.in"}},{t_pin:.3f});',
          f'tl.to("#{id}P",{{y:162,duration:0.22,ease:"power2.out"}},{th:.3f});',
          f'tl.fromTo("#{id}",{{x:0}},{{x:9,duration:0.045,yoyo:true,repeat:5,ease:"sine.inOut",immediateRender:false}},{th:.3f});',
          f'tl.set("#{id}M",{{fill:"{m.AL}"}},{th:.3f});', f'tl.set("#{id}M",{{fill:"#0a0a0c"}},{th + 0.6:.3f});',
          f'tl.fromTo("#{id}MB",{{opacity:1,scale:1,svgOrigin:"{mx} {cy}"}},{{opacity:0,scale:5,duration:0.5,ease:"power1.out",immediateRender:false}},{th:.3f});',
          f'tl.to("#{id}P",{{opacity:0,duration:0.2}},{t_pin + 0.9:.3f});',
          f'tl.to("#{id}LM",{{opacity:1,duration:0.22}},{t_labels:.3f});', f'tl.to("#{id}LS",{{opacity:1,duration:0.22}},{t_labels + 0.35:.3f});',
          f'tl.set("#{id}M",{{fill:"{m.AL}"}},{t_hurt:.3f});',
          f'tl.fromTo("#{id}MB",{{opacity:1,scale:1,svgOrigin:"{mx} {cy}"}},{{opacity:0,scale:6,duration:0.55,ease:"power1.out",repeat:1,immediateRender:false}},{t_hurt:.3f});',
          f'tl.fromTo("#{id}S",{{scale:1,svgOrigin:"{sx} {cy}"}},{{scale:1.6,duration:0.2,yoyo:true,repeat:1,ease:"sine.inOut",immediateRender:false}},{t_big:.3f});',
          f'tl.to("#{id}N",{{strokeDashoffset:0,duration:0.35,ease:"power2.out"}},{t_notch:.3f});',
          f'tl.set("#{id}P",{{x:{sx},y:150}},{t_ok - 0.5:.3f});',
          f'tl.to("#{id}P",{{opacity:1,duration:0.15}},{t_ok - 0.45:.3f});',
          f'tl.to("#{id}P",{{y:214,duration:0.14,ease:"power2.in"}},{t_ok:.3f});',
          f'tl.to("#{id}TR",{{y:-30,duration:0.3,ease:"back.out(2.5)"}},{t_ok + 0.14:.3f});',
          f'tl.to("#{id}P",{{y:184,duration:0.3,ease:"back.out(2.5)"}},{t_ok + 0.141:.3f});']
    m.add(f'<div id="{id}" style="position:absolute;left:{x}px;top:{y}px;width:810px;height:310px;opacity:0;border-radius:34px;background:rgba(10,10,12,.8);'
          f'border:3px solid rgba(242,242,238,.22);box-shadow:0 14px 40px rgba(0,0,0,.55);box-sizing:border-box">{svg}</div>', js)
    m.sfx(th, tone(170, 0.35, 7, f2=120), 0.14); m.sfx(th, noise(0.2, 300, 2500, 0.01, 0.12), 0.08); m.sfx(th, thud(), 0.5)
    m.sfx(t_hurt, tone(200, 0.3, 9, f2=150), 0.07)
    m.sfx(t_notch, tone(1100, 0.1, 25), 0.04)
    m.sfx(t_ok + 0.14, click(), 0.7); m.sfx(t_ok + 0.17, tone(880, 0.45, 7, f2=1320), 0.08)
    m.use("edge_diagram")


def status_dot(m, id, x, y, t, color="#34c759", r=22):
    """A small status light that switches on and keeps sending out a halo: an indicator worth asking about."""
    m.add(f'<div id="{id}" style="position:absolute;left:{x - r}px;top:{y - r}px;width:{2 * r}px;height:{2 * r}px;opacity:0">'
          f'<div id="{id}H" style="position:absolute;left:0;top:0;width:100%;height:100%;border-radius:50%;border:5px solid {color};box-sizing:border-box;opacity:0"></div>'
          f'<div style="position:absolute;left:0;top:0;width:100%;height:100%;border-radius:50%;background:{color};box-shadow:0 0 26px {color},0 0 4px rgba(0,0,0,.6)"></div></div>',
          [f'tl.fromTo("#{id}",{{opacity:0,scale:0.2}},{{opacity:1,scale:1,duration:0.22,ease:"back.out(3)"}},{t:.3f});',
           f'tl.fromTo("#{id}H",{{opacity:0.9,scale:1}},{{opacity:0,scale:4.2,duration:0.7,ease:"power1.out",repeat:2,repeatDelay:0.05,immediateRender:false}},{t + 0.2:.3f});'])
    m.sfx(t, tone(1568, 0.35, 9, f2=2093), 0.07)
    m.use("status_dot")


# ------------------------------------------------------------------ moves (first used in R14, format E "numbers")
def _steps(id, t0, t1, texts):
    """innerText sets that step through texts evenly between t0 and t1 (a counter that seeks cleanly)."""
    n = len(texts)
    return [f'tl.set("#{id}",{{innerText:"{x}"}},{t0 + (t1 - t0) * k / max(1, n - 1):.3f});' for k, x in enumerate(texts)]


def number_roll(m, id, x, y, t0, t_groups, lead="35", groups=4, label="عملية في الثانية", size=300):
    """A huge number that counts up to `lead`, then its zero groups drop in one by one (left to right, as digits
    read) on the times in t_groups: the size of the number is shown, not only said."""
    roll = [str(round(int(lead) * k / 12)) for k in range(13)]
    zs = "".join(f'<span id="{id}Z{k}" style="display:inline-block;opacity:0;margin:0 10px">000</span>' for k in range(groups))
    js = [f'tl.fromTo("#{id}",{{opacity:0,scale:0.7}},{{opacity:1,scale:1,duration:0.25,ease:"back.out(2)"}},{t0:.3f});']
    js += _steps(f"{id}N", t0, t0 + 0.55, roll)
    for k in range(groups):
        t = t_groups[k]
        js.append(f'tl.fromTo("#{id}Z{k}",{{opacity:0,y:-60}},{{opacity:1,y:0,duration:0.18,ease:"back.out(3)"}},{t:.3f});')
        m.sfx(t, tock(), 0.5)
    js.append(f'tl.fromTo("#{id}L",{{opacity:0,y:20}},{{opacity:1,y:0,duration:0.25}},{t_groups[-1] + 0.15:.3f});')
    m.add(f'<div id="{id}" style="position:absolute;left:{x - 480}px;top:{y}px;width:960px;opacity:0;text-align:center;color:var(--ink);'
          f'text-shadow:0 6px 30px rgba(0,0,0,.75)">'
          f'<div id="{id}N" style="font-size:{size}px;font-weight:700;line-height:1;direction:ltr;color:var(--a)">0</div>'
          f'<div style="font-size:92px;font-weight:700;line-height:1.1;direction:ltr;white-space:nowrap">{zs}</div>'
          f'<div id="{id}L" style="font-size:56px;font-weight:600;margin-top:18px;opacity:0;direction:rtl">{label}</div></div>', js)
    m.sfx(t0, tone(220, 0.5, 6, f2=660), 0.08)
    m.use("number_roll")


def crowd_count(m, id, x, y, t0, t1, to=8.3, unit="مليار إنسان", n=24):
    """A counter on a plate that runs 0.0 -> `to` while dots for people fill a strip under it."""
    vals = [f"{to * k / 20:.1f}" for k in range(21)]
    dots = "".join(f'<i id="{id}D{k}" style="display:inline-block;width:22px;height:22px;margin:4px;border-radius:50%;background:var(--a);opacity:0"></i>' for k in range(n))
    js = [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power2.out"}},{t0:.3f});']
    js += _steps(f"{id}N", t0, t0 + 1.0, vals)
    js += [f'tl.to("#{id}D{k}",{{opacity:1,duration:0.08}},{t0 + 1.0 * k / n:.3f});' for k in range(n)]
    js.append(f'tl.to("#{id}",{{opacity:0,duration:0.15}},{t1:.3f});')
    m.add(f'<div id="{id}" style="position:absolute;left:{x - 330}px;top:{y}px;width:660px;opacity:0;text-align:center;border-radius:34px;padding:26px 0 20px;'
          f'background:rgba(10,10,12,.78);box-shadow:0 14px 40px rgba(0,0,0,.5);color:var(--ink)">'
          f'<span id="{id}N" style="font-size:150px;font-weight:700;line-height:1;direction:ltr;display:inline-block;color:var(--a)">0.0</span>'
          f'<div style="font-size:58px;font-weight:700;line-height:1.3">{unit}</div><div style="direction:ltr;margin-top:8px">{dots}</div></div>', js)
    m.sfx(t0, noise(0.9, 400, 3000, 0.3, 0.4), 0.05)
    m.use("crowd_count")


def _hms(sec):
    sec = int(round(sec)); return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def race_clock(m, id, x, y, t_a, t_b, t_c, t_d, total=4217, note_a="1.4٪", label="وقت البشرية كلها"):
    """A stopwatch for the whole of humanity with a progress bar: it runs to 00:01:00 between t_a and t_b and stops at
    1.4% (a minute is nothing); between t_c and t_d it runs on to the full time and the bar fills."""
    a = [_hms(60 * k / 15) for k in range(16)]
    b = [_hms(60 + (total - 60) * (k / 30) ** 1.6) for k in range(31)]
    js = [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:0.25,ease:"power2.out"}},{t_a - 0.25:.3f});']
    js += _steps(f"{id}T", t_a, t_b, a) + _steps(f"{id}T", t_c, t_d, b)
    js += [f'tl.fromTo("#{id}F",{{scaleX:0}},{{scaleX:{60 / total:.4f},duration:{t_b - t_a:.3f},ease:"none",immediateRender:false}},{t_a:.3f});',
           f'tl.fromTo("#{id}P",{{opacity:0}},{{opacity:1,duration:0.2}},{t_b:.3f});',
           f'tl.to("#{id}P",{{opacity:0,duration:0.15}},{t_c - 0.1:.3f});',
           f'tl.fromTo("#{id}F",{{scaleX:{60 / total:.4f}}},{{scaleX:1,duration:{t_d - t_c:.3f},ease:"power1.in",immediateRender:false}},{t_c:.3f});',
           f'tl.to("#{id}T",{{color:"{m.A}",duration:0.2}},{t_d:.3f});']
    m.add(f'<div id="{id}" style="position:absolute;left:{x - 400}px;top:{y}px;width:800px;opacity:0;border-radius:34px;padding:24px 36px 30px;box-sizing:border-box;'
          f'background:rgba(10,10,12,.8);box-shadow:0 14px 40px rgba(0,0,0,.5);color:var(--ink);text-align:center">'
          f'<div style="font-size:50px;font-weight:600;line-height:1.3">{label}</div>'
          f'<div id="{id}T" style="font-size:132px;font-weight:700;line-height:1.1;direction:ltr;font-variant-numeric:tabular-nums">00:00:00</div>'
          f'<div style="position:relative;height:26px;border-radius:13px;background:rgba(242,242,238,.2);margin-top:14px;direction:ltr">'
          f'<div id="{id}F" style="position:absolute;left:0;top:0;width:100%;height:100%;border-radius:13px;background:var(--a);transform-origin:0 50%;transform:scaleX(0)"></div>'
          f'<div id="{id}P" style="position:absolute;left:14px;top:34px;font-size:46px;font-weight:700;color:var(--a);opacity:0">{note_a}</div></div></div>', js)
    m.sfx(t_a, tone(1200, 0.05, 40), 0.04); m.sfx(t_c, tone(1200, 0.05, 40), 0.04)
    m.sfx(t_d, tone(523, 0.6, 5, f2=1046), 0.08)
    m.use("race_clock")


def compare_bars(m, id, x, y, rows, times, w=820):
    """The last rung: one bar per row, labelled, drawn to scale (row = (label, value text, fraction of full width));
    a tiny fraction still shows as a dot that pulses, so the gap is seen."""
    html = ""; js = [f'tl.set("#{id}",{{opacity:1}},{times[0] - 0.01:.3f});']
    for k, (lab, val, frac) in enumerate(rows):
        bw = max(18, w * frac)
        html += (f'<div id="{id}R{k}" style="position:relative;height:150px;opacity:0">'
                 f'<div style="font-size:52px;font-weight:700;line-height:64px;color:var(--ink);direction:rtl;text-align:right">{lab} '
                 f'<span style="direction:ltr;display:inline-block;color:var(--a)">{val}</span></div>'
                 f'<div style="position:absolute;right:0;top:78px;width:{w}px;height:40px;border-radius:20px;background:rgba(242,242,238,.15)">'
                 f'<div id="{id}B{k}" style="position:absolute;right:0;top:0;width:{bw:.1f}px;height:40px;border-radius:20px;background:var(--a);transform-origin:100% 50%"></div></div></div>')
        js += [f'tl.fromTo("#{id}R{k}",{{opacity:0,y:24}},{{opacity:1,y:0,duration:0.22}},{times[k]:.3f});',
               f'tl.fromTo("#{id}B{k}",{{scaleX:0}},{{scaleX:1,duration:{0.9 if frac > 0.1 else 0.15},ease:"power2.out"}},{times[k] + 0.1:.3f});']
        if frac <= 0.1:
            js.append(f'tl.fromTo("#{id}B{k}",{{scale:1}},{{scale:1.6,duration:0.3,yoyo:true,repeat:3,ease:"sine.inOut",immediateRender:false}},{times[k] + 0.3:.3f});')
        m.sfx(times[k] + 0.1, tone(660 + 220 * k, 0.25, 12), 0.06)
    m.add(f'<div id="{id}" style="position:absolute;left:{x - w // 2}px;top:{y}px;width:{w}px;opacity:0;padding:24px 0;'
          f'filter:drop-shadow(0 8px 24px rgba(0,0,0,.7))">{html}</div>', js)
    m.use("compare_bars")


# ------------------------------------------------------------------ cover
def cover(m, clip, t, lines, out=None, dim=0.5, cy=920):
    """Cover image 1080x1920: one darkened frame of a clip plus the topic question, nothing else.
    lines = [(text, font_size, "ink" | "accent" | "display"), ...] stacked and centred. An "ink" line is light text with a
    soft shadow; an "accent" line is dark text on a marker of the reel's accent colour (type system v2, no outlines);
    a "display" line is the hinge word in the display face (Firjar 800/112) on the accent marker (rubric v1.1:
    question in Plex, only the hinge word in the display face, about 200 px).
    cy = the vertical centre of the text block (920 = middle; move it away from the subject of the frame)."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
    m.ensure_fonts()
    out = out or f"{m.R}/cover.jpg"; tmp = f"{m.HF}/assets/_cover.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", f"{m.HF}/assets/{clip}", "-frames:v", "1", tmp], check=True)
    im = ImageEnhance.Brightness(Image.open(tmp).convert("RGB").resize((1080, 1920))).enhance(dim)
    shade = Image.new("L", (1, 1920)); shade.putdata([int(150 * max(0, 1 - abs(y - cy - 40) / 760)) for y in range(1920)])
    im.paste(Image.new("RGB", (1080, 1920), (6, 6, 10)), (0, 0), shade.resize((1080, 1920)))
    def font(size, kind="ink"):
        if kind == "display":
            f = ImageFont.truetype(f"{m.HF}/assets/fonts/{DISPLAY['file']}", size)
            axes = {a["name"] if isinstance(a.get("name"), str) else a["name"].decode(): a for a in f.get_variation_axes()}
            vals = [DISPLAY["wdth"] if "idth" in n else DISPLAY["wght"] for n in axes]
            f.set_variation_by_axes(vals)
            return f
        return ImageFont.truetype(f"{m.HF}/assets/fonts/{FONTS['bold']}", size)
    kw = dict(direction="rtl", language="ar")
    adv = lambda size, kind: int(size * (1.72 if kind in ("accent", "display") else 1.36))
    total = sum(adv(s, k) for _, s, k in lines); y0 = cy - total // 2
    d = ImageDraw.Draw(im)
    rows, y = [], y0
    for text, size, kind in lines:
        f = font(size, kind); w = d.textlength(text, font=f, **kw)
        while w + 2 * int(size * 0.26) > 880 and size > 60:   # keep every line inside x 100-980 (grid and app safe zone)
            size = int(size * 0.94); f = font(size, kind); w = d.textlength(text, font=f, **kw)
        rows.append((text, f, size, kind, (1080 - w) / 2, y, w)); y += adv(size, kind)
    soft = Image.new("RGBA", im.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(soft)
    for text, f, size, kind, x, y, w in rows:
        if kind not in ("accent", "display"):
            ds.text((x, y + 8), text, font=f, fill=(0, 0, 0, 215), **kw)
    im.paste(soft.filter(ImageFilter.GaussianBlur(16)), (0, 0), soft.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(im)
    for text, f, size, kind, x, y, w in rows:
        if kind in ("accent", "display"):
            l, t0, r, b0 = d.textbbox((x, y), text, font=f, **kw)
            px, py = int(size * 0.26), int(size * 0.20)
            d.rounded_rectangle([l - px, t0 - py, r + px, b0 + py], radius=int(size * 0.2), fill=m.A)
            d.text((x, y), text, font=f, fill=DARK, **kw)
        else:
            d.text((x, y), text, font=f, fill=INK, **kw)
    im.save(out, quality=92)
    return out


# ------------------------------------------------------------------ R15 moves (13 Dec: dark mode / brightness)
def pixel_grid(m, id, x, y, t_in, t_off, cols=9, rows=6, cell=44, off=None):
    """A macro grid of glowing pixels (each cell three thin R/G/B stripes) that lights up at t_in; at t_off the cells
    in `off` (a set of (col,row)) go dark one after another, as black OLED pixels switch off."""
    off = off or {(c, r) for c in range(cols) for r in range(rows) if (c - cols / 2 + .5) ** 2 / 9 + (r - rows / 2 + .5) ** 2 / 4 < 1.1}
    w, h = cols * cell, rows * cell
    cells = []
    for r in range(rows):
        for c in range(cols):
            cid = f"{id}c{c}_{r}"
            stripes = "".join(f'<i style="left:{k * cell // 3 + 3}px;width:{cell // 3 - 6}px;background:{col}"></i>'
                              for k, col in enumerate(("#ff3b4a", "#33f07a", "#3d7bff")))
            cells.append(f'<b id="{cid}" class="{id}c" style="left:{c * cell}px;top:{r * cell}px">{stripes}</b>')
    m.add(f'<div id="{id}" style="position:absolute;left:{x - w // 2}px;top:{y - h // 2}px;width:{w}px;height:{h}px;opacity:0;'
          f'border-radius:18px;overflow:hidden;background:#050506;box-shadow:0 18px 40px rgba(0,0,0,.6)">{"".join(cells)}</div>',
          css=f'.{id}c{{position:absolute;width:{cell}px;height:{cell}px}} .{id}c i{{position:absolute;top:4px;bottom:4px;border-radius:3px;opacity:.9;box-shadow:0 0 10px currentColor}}')
    js = [f'tl.fromTo("#{id}",{{opacity:0,scale:.92}},{{opacity:1,scale:1,duration:.35,ease:"power3.out"}},{t_in:.3f});']
    order = sorted(off, key=lambda p: (abs(p[0] - cols / 2) + abs(p[1] - rows / 2)))
    for k, (c, r) in enumerate(order):
        js.append(f'tl.to("#{id}c{c}_{r}",{{opacity:.04,duration:.12}},{t_off + 0.025 * k:.3f});')
    m.add(js=js)
    m.sfx(t_off, tone(420, 0.25, 12), 0.05)
    m.use("pixel_grid")


def brightness_dial(m, id, x, y, t0, t1, frm=100, to=35, label="السطوع"):
    """A system-style brightness slider (sun icon, track, fill, % readout) that glides from `frm` to `to`."""
    W = 620
    m.add(f'<div id="{id}" style="position:absolute;left:{x - W // 2}px;top:{y}px;width:{W}px;height:150px;opacity:0;border-radius:40px;'
          f'background:rgba(16,16,20,.78);backdrop-filter:blur(6px);box-shadow:0 14px 36px rgba(0,0,0,.55)">'
          f'<div style="position:absolute;right:34px;top:22px;font-size:40px;font-weight:700;color:var(--ink)">{label}</div>'
          f'<div id="{id}V" style="position:absolute;left:34px;top:18px;font-size:46px;font-weight:700;color:var(--a);direction:ltr">{frm}%</div>'
          f'<div style="position:absolute;left:34px;right:34px;top:96px;height:30px;border-radius:15px;background:rgba(242,242,238,.18);overflow:hidden">'
          f'<div id="{id}F" style="position:absolute;right:0;top:0;bottom:0;width:{frm}%;background:var(--a);border-radius:15px"></div></div></div>')
    js = [f'tl.fromTo("#{id}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:.3,ease:"power3.out"}},{t0 - 0.3:.3f});',
          f'tl.to("#{id}F",{{width:"{to}%",duration:{t1 - t0:.3f},ease:"power2.inOut"}},{t0:.3f});']
    steps = 8
    for k in range(1, steps + 1):
        js.append(f'tl.set("#{id}V",{{textContent:"{round(frm + (to - frm) * k / steps)}%"}},{t0 + (t1 - t0) * k / steps:.3f});')
    m.add(js=js)
    m.use("brightness_dial")


def drop_counter(m, id, x, y, t0, t1, a="39–47%", b="3–9%", note="التوفير"):
    """A big number in the display face that is crushed down to a smaller one: a promise shrinking to its real size."""
    m.add(f'<div id="{id}" class="disp" style="position:absolute;left:{x - 420}px;top:{y}px;width:840px;text-align:center;opacity:0;color:var(--ink);'
          f'font-size:210px;line-height:1;direction:ltr;text-shadow:0 10px 30px rgba(0,0,0,.6)"><span id="{id}A">{a}</span>'
          f'<span id="{id}B" style="position:absolute;left:0;right:0;top:0;opacity:0;color:var(--al)">{b}</span>'
          f'<div style="font-family:Plex;font-size:52px;font-weight:700;color:var(--as);direction:rtl;margin-top:10px">{note}</div></div>')
    m.add(js=[f'tl.fromTo("#{id}",{{opacity:0,scale:1.15}},{{opacity:1,scale:1,duration:.3,ease:"power3.out"}},{t0 - 0.3:.3f});',
              f'tl.to("#{id}A",{{scaleY:.05,opacity:0,transformOrigin:"50% 100%",duration:.28,ease:"power4.in"}},{t1 - 0.28:.3f});',
              f'tl.fromTo("#{id}B",{{opacity:0,y:-60}},{{opacity:1,y:0,duration:.35,ease:"bounce.out",immediateRender:false}},{t1:.3f});'])
    m.sfx(t1, tone(160, 0.35, 8), 0.08)
    m.use("drop_counter")


def power_meter(m, id, x, y, t0, t1, factor=10, label="استهلاك الشاشة"):
    """A tall energy bar that drains to 1/factor of its height while a "÷factor" badge stamps in beside it."""
    H = 520
    m.add(f'<div id="{id}" style="position:absolute;left:{x - 70}px;top:{y}px;width:140px;height:{H + 90}px;opacity:0">'
          f'<div style="position:absolute;left:30px;top:0;width:80px;height:{H}px;border-radius:22px;background:rgba(16,16,20,.72);'
          f'box-shadow:inset 0 0 0 4px rgba(242,242,238,.25)"><div id="{id}F" style="position:absolute;left:8px;right:8px;bottom:8px;'
          f'height:{H - 16}px;border-radius:16px;background:linear-gradient(0deg,var(--a),#fff)"></div></div>'
          f'<div style="position:absolute;left:-60px;right:-60px;top:{H + 16}px;text-align:center;font-size:40px;font-weight:700;color:var(--ink)">{label}</div>'
          f'<div id="{id}X" class="disp" style="position:absolute;left:-230px;top:{H - 170}px;font-size:120px;color:var(--a);opacity:0;direction:ltr">÷{factor}</div></div>')
    m.add(js=[f'tl.fromTo("#{id}",{{opacity:0,x:40}},{{opacity:1,x:0,duration:.3,ease:"power3.out"}},{t0 - 0.3:.3f});',
              f'tl.to("#{id}F",{{height:{(H - 16) / factor:.0f},duration:{t1 - t0:.3f},ease:"power2.inOut"}},{t0:.3f});',
              f'tl.fromTo("#{id}X",{{opacity:0,scale:1.6}},{{opacity:1,scale:1,duration:.3,ease:"back.out(2.5)"}},{t1 - 0.1:.3f});'])
    m.sfx(t1, tone(900, 0.2, 14), 0.06)
    m.use("power_meter")


# ------------------------------------------------------------------ R16 moves (13 Dec: GPS journey)
def signal_beam(m, id, x0, y0, x1, y1, t0, dur, ms_to=67, unit="ms"):
    """A pulse that falls from a source point to a receiver along a thin line, with a millisecond readout that counts
    up to `ms_to` in step with the pulse and a ring burst on arrival (one signal's trip, made visible)."""
    import math
    L = math.hypot(x1 - x0, y1 - y0); ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
    m.add(f'<div style="position:absolute;left:{x0}px;top:{y0 - 3.5:.1f}px;width:{L:.0f}px;height:7px;transform-origin:0 50%;'
          f'transform:rotate({ang:.2f}deg)"><div id="{id}L" style="position:absolute;left:0;top:0;width:100%;height:100%;'
          f'transform-origin:0 50%;transform:scaleX(0);background:linear-gradient(90deg,rgba(255,255,255,0),var(--a));'
          f'opacity:.9;box-shadow:0 0 14px var(--a)"></div></div>'
          f'<div id="{id}P" style="position:absolute;left:{x0 - 22}px;top:{y0 - 22}px;width:44px;height:44px;border-radius:50%;'
          f'background:radial-gradient(circle,#fff 0 30%,var(--a) 55%,rgba(0,0,0,0) 72%);opacity:0"></div>'
          f'<div id="{id}R" style="position:absolute;left:{x1 - 90}px;top:{y1 - 90}px;width:180px;height:180px;border-radius:50%;'
          f'border:6px solid var(--a);opacity:0"></div>'
          f'<div id="{id}T" class="disp" style="position:absolute;left:{x1 + 40}px;top:{y1 - 150}px;font-size:96px;color:var(--ink);'
          f'direction:ltr;opacity:0;text-shadow:0 6px 20px rgba(0,0,0,.6)">0 {unit}</div>')
    js = [f'tl.fromTo("#{id}L",{{scaleX:0}},{{scaleX:1,duration:{dur:.3f},ease:"none"}},{t0:.3f});',
          f'tl.fromTo("#{id}P",{{opacity:1,x:0,y:0}},{{opacity:1,x:{x1 - x0},y:{y1 - y0},duration:{dur:.3f},ease:"none",immediateRender:false}},{t0:.3f});',
          f'tl.to("#{id}P",{{opacity:0,duration:.1}},{t0 + dur:.3f});',
          f'tl.fromTo("#{id}R",{{opacity:1,scale:.2}},{{opacity:0,scale:1.6,duration:.6,ease:"power2.out",immediateRender:false}},{t0 + dur:.3f});',
          f'tl.to("#{id}T",{{opacity:1,duration:.15}},{t0:.3f});']
    steps = 10
    for k in range(1, steps + 1):
        js.append(f'tl.set("#{id}T",{{textContent:"{round(ms_to * k / steps)} {unit}"}},{t0 + dur * k / steps:.3f});')
    m.add(js=js)
    m.sfx(t0 + dur, tone(1200, 0.18, 16), 0.05)
    m.use("signal_beam")


def range_rings(m, id, sats, target, t0, stagger=0.45, grow=0.8):
    """Satellite dots, each growing a range circle whose radius is its distance to `target`; the circles meet in one
    point, where a pin drops (trilateration, drawn)."""
    import math
    tx, ty = target
    parts = []
    for k, (sx, sy) in enumerate(sats):
        r = math.hypot(tx - sx, ty - sy)
        parts.append(f'<circle id="{id}c{k}" cx="{sx}" cy="{sy}" r="{r:.0f}" fill="none" stroke="var(--a)" stroke-width="5" '
                     f'stroke-dasharray="14 12" opacity="0"/>'
                     f'<circle id="{id}d{k}" cx="{sx}" cy="{sy}" r="16" fill="#fff" opacity="0"/>')
    m.add(f'<svg id="{id}" class="g" style="left:0;top:0" width="1080" height="1920" viewBox="0 0 1080 1920">{"".join(parts)}'
          f'<g id="{id}pin" opacity="0"><circle cx="{tx}" cy="{ty}" r="22" fill="var(--a)"/>'
          f'<circle cx="{tx}" cy="{ty}" r="44" fill="none" stroke="#fff" stroke-width="5"/></g></svg>')
    js = [f'tl.set("#{id}",{{opacity:1}},{t0:.3f});']
    for k in range(len(sats)):
        t = t0 + k * stagger
        js += [f'tl.fromTo("#{id}d{k}",{{opacity:0,scale:.2,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:.2,immediateRender:false}},{t:.3f});',
               f'tl.fromTo("#{id}c{k}",{{opacity:.95,scale:0,svgOrigin:"{sats[k][0]} {sats[k][1]}"}},'
               f'{{opacity:.95,scale:1,duration:{grow:.2f},ease:"power2.out",immediateRender:false}},{t + 0.05:.3f});']
    tp = t0 + (len(sats) - 1) * stagger + grow + 0.05
    js += [f'tl.fromTo("#{id}pin",{{opacity:0,y:-60}},{{opacity:1,y:0,duration:.35,ease:"bounce.out",immediateRender:false}},{tp:.3f});']
    m.add(js=js)
    m.sfx(tp + 0.2, tone(700, 0.25, 10), 0.06)
    m.use("range_rings")
