#!/usr/bin/env python3
"""motionkit v1: the reusable core of a reel build plus a library of parametric moves.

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
"""
import difflib, glob, json, math, os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beats as BT
import palette as PAL

SR = 48000
_rng = np.random.default_rng(10)

BASE_CSS = """
@font-face { font-family: "Alexandria"; src: url("assets/fonts/Alexandria.ttf"); font-weight: 100 900; }
:root { --a: __A__; --as: __AS__; --al: __AL__; --ar: __AR__; --alr: __ALR__; --ink: #f2f2ee; --c: #0a0a0c; }
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: 1080px; height: 1920px; overflow: hidden; background: var(--c); }
#root { position: relative; width: 1080px; height: 1920px; overflow: hidden; font-family: "Alexandria", sans-serif; }
.full { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; }
video.full { object-fit: cover; }
#grade { background: linear-gradient(180deg, rgba(0,0,0,.55) 0%, rgba(0,0,0,0) 34%, rgba(0,0,0,0) 72%, rgba(0,0,0,.55) 100%); }
#vig { background: radial-gradient(ellipse 82% 66% at 50% 50%, rgba(0,0,0,0) 46%, rgba(0,0,0,.66) 100%); }
#flash { background: #fff; opacity: 0; mix-blend-mode: screen; }
.tag { position: absolute; padding: 14px 30px 20px; border-radius: 22px; background: rgba(10,10,12,.74); border: 3px solid var(--a);
  color: var(--ink); font-size: 56px; font-weight: 800; direction: rtl; white-space: nowrap; opacity: 0; box-shadow: 0 0 30px rgba(var(--ar),.35); }
.tag b { color: var(--a); }
.tag.al { border-color: var(--al); box-shadow: 0 0 30px rgba(var(--alr),.45); }
.tag.al b { color: var(--al); }
svg.g { position: absolute; opacity: 0; overflow: visible; }
.cap { position: absolute; left: 90px; top: 300px; width: 900px; text-align: center; direction: rtl; font-size: 94px; font-weight: 800;
  line-height: 1.16; color: var(--ink); -webkit-text-stroke: 12px #0a0a0c; paint-order: stroke fill; text-shadow: 0 10px 30px rgba(0,0,0,.55); opacity: 0; }
.cap.lo { top: 1180px; }
.cap .w { display: inline-block; opacity: .28; }
.cap .hl { color: var(--a); font-weight: 900; }
.cap .rd { color: var(--al); font-weight: 900; }
.cap.wh { font-size: 78px; font-weight: 600; color: var(--as); -webkit-text-stroke: 0px #0a0a0c; text-shadow: 0 0 26px rgba(var(--ar),.45), 0 8px 24px rgba(0,0,0,.6); }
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
    """Cut vertical 1080x1920/30 clips. job = (name, src, ss, dur, fx, k): fx -1 for vertical sources, else the
    crop x-fraction 0..1; k slows the clip down (1 = real time)."""
    def run(j):
        name, src, ss, dur, fx, k = j
        vf = "scale=1080:1920:flags=lanczos" if fx == -1 else f"crop=ih*9/16:ih:(iw-ih*9/16)*{fx}:0,scale=1080:1920:flags=lanczos"
        tmp = f"{assets}/{name}.tmp.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", str(dur), "-i", f"{stock}/{src}.mov", "-an", "-vf",
                        f"{vf},setpts={k}*(PTS-STARTPTS),fps=30,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                        "-pix_fmt", "yuv420p", tmp], check=True)
        os.replace(tmp, f"{assets}/{name}.mp4")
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

    def shots(self, shots, cut_tokens):
        self.C = [0.0] + [self.cut(i) for i in cut_tokens] + [self.T]
        self.SHOTS = shots
        assert len(shots) == len(self.C) - 1, (len(shots), len(self.C))
        assert all(b - a > 0.9 for a, b in zip(self.C[:-1], self.C[1:])), self.C

    def shot_at(self, t):
        for (sid, _), a, b in zip(self.SHOTS, self.C[:-1], self.C[1:]):
            if a <= t < b:
                return sid
        return self.SHOTS[-1][0]

    def loop_clips(self, h0, src="hook.mp4"):
        """First shot = hookA.mp4, last shot = hookL.mp4, cut from one source so the last frame meets the first."""
        dl = self.C[-1] - self.C[-2]
        assert h0 >= dl, (h0, dl)
        for name, ss, dur in [("hookA", h0, self.C[1] + 0.2), ("hookL", h0 - dl, dl + 0.05)]:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", f"{self.HF}/assets/{src}", "-an",
                            "-vf", "setpts=PTS-STARTPTS,fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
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

    def _cap_html(self, i, a, b, st):
        marks, flags = {}, []
        for part in st.split(";"):
            if ":" in part:
                k, idx = part.split(":"); marks.update({int(j): k for j in idx.split(",")})
            elif part:
                flags.append(part)
        words = " ".join(f'<span class="w {marks.get(j, "")}" id="w{j}">{self.TOK[j].replace("...", "…")}</span>' for j in range(a, b + 1))
        return f'    <div id="c{i}" class="cap {" ".join(flags)}"><span class="in">{words}</span></div>'

    # -- sound
    def sfx(self, at, sig, gain=1.0, pan=0.0):
        self._sfx.append((at, sig, gain, pan))

    def mix(self, whisper=None, whisper_boost=0.19, music_gain=0.40, seed_whoosh=True):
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
        css = (BASE_CSS.replace("__ALR__", self.alr).replace("__AR__", self.ar).replace("__AS__", self.AS)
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
        for i, (s, e, a, b, st) in enumerate(self.CAPS):
            js.append(f'tl.fromTo("#c{i}",{{opacity:0,y:18}},{{opacity:1,y:0,duration:0.12,ease:"power2.out"}},{s:.3f});')
            for w in range(a, b + 1):
                js.append(f'tl.fromTo("#w{w}",{{opacity:0.28,scale:0.92}},{{opacity:1,scale:1,duration:0.1,ease:"back.out(3)"}},{max(s, self.ws(w) - 0.02):.3f});')
            js.append(f'tl.set("#c{i}",{{opacity:0}},{e:.3f});')
        js += ['window.__timelines = window.__timelines || {};', 'window.__timelines["main"] = tl;', 'tl.seek(0);']
        open(f"{self.HF}/index.html", "w").write(html + "<script>\n" + "\n".join(js) + "\n</script>\n</body></html>\n")
        tlj = {"T": T, "cuts": C, "palette": self.PAL["palette"], "caps": len(self.CAPS), "moves": self.moves}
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


# ------------------------------------------------------------------ cover
def cover(m, clip, t, lines, out=None, dim=0.5):
    """Cover image 1080x1920: one darkened frame of a clip plus the topic question, nothing else.
    lines = [(text, font_size, "ink" | "accent"), ...] stacked and centred; an accent rule closes the block."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont
    out = out or f"{m.R}/cover.jpg"; tmp = f"{m.HF}/assets/_cover.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", f"{m.HF}/assets/{clip}", "-frames:v", "1", tmp], check=True)
    im = ImageEnhance.Brightness(Image.open(tmp).convert("RGB").resize((1080, 1920))).enhance(dim)
    shade = Image.new("L", (1, 1920)); shade.putdata([int(150 * max(0, 1 - abs(y - 960) / 760)) for y in range(1920)])
    im.paste(Image.new("RGB", (1080, 1920), (6, 6, 10)), (0, 0), shade.resize((1080, 1920)))
    d = ImageDraw.Draw(im)
    def font(size, weight=800):
        f = ImageFont.truetype(f"{m.HF}/assets/fonts/Alexandria.ttf", size)
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        return f
    adv = lambda size, kind: int(size * (1.52 if kind == "accent" else 1.34))
    total = sum(adv(s, k) for _, s, k in lines); y = 960 - total // 2 - 40
    for text, size, kind in lines:
        f = font(size, 900 if kind == "accent" else 700)
        w = d.textlength(text, font=f, direction="rtl", language="ar")
        d.text(((1080 - w) / 2, y), text, font=f, fill=m.A if kind == "accent" else "#f2f2ee", direction="rtl", language="ar",
               stroke_width=6, stroke_fill="#0a0a0c")
        y += adv(size, kind)
    d.rounded_rectangle([190, y + 36, 890, y + 44], radius=4, fill=m.A)
    im.save(out, quality=92)
    return out
