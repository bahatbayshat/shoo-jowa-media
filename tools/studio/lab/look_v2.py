#!/usr/bin/env python3
"""look_v2: the "Look v2" stack for reels, kept apart from motionkit (motionkit.py is not changed by this file).

What it adds (each part is optional and works on the clips / HTML that a motionkit build already makes):
  grade      own film grade: a Hald CLUT made here (no third-party LUT), halation, film grain, soft vignette (ffmpeg).
  gl_bridge  a designed transition between two shots, any of the 482 gl-transitions shaders (MIT), rendered headless
             through Chrome WebGL (SwiftShader) by glrun.mjs; the result is a short clip laid over the cut.
  sfx        owned, synthesized sound design: velocity-locked whoosh, sub hit, tick, pen scribble, pop, riser; plus
             CC0 clicks from Kenney's official starter kits; place() and mix_final() build the reel's sound.
  type       Kufam (display) + Rubik (captions), both SIL OFL 1.1, and GSAP 3.15 (SplitText, CustomEase, CustomWiggle,
             DrawSVG, MorphSVG; free for commercial use under the GSAP Standard License since 30 Apr 2025).
  rough      hand-drawn annotation paths from roughjs (MIT), drawn on with DrawSVG.

Rules (Look v2 spec, /home/claude/reel1/studio_rnd/motion_stack_2026-12-19.md): Arabic is animated by words, never letters;
reveals run right to left; no letter-spacing; captions flush right, not centred; no pill markers; a keyword changes face
(Kufam) and colour instead of getting a box; designed transitions are accents (2-3 per reel), the rest are hard cuts.
"""
import json, os, shutil, subprocess, tempfile
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, sosfilt_zi, fftconvolve

LAB = os.path.dirname(os.path.abspath(__file__))
EXT = "/home/claude/ext/motion"
GSAP = f"{EXT}/gsap/package/dist"
GLT = f"{EXT}/gl-transitions/repo/transitions"
OFL = f"{EXT}/gfonts_ar/repo/ofl"
KENNEY = f"{EXT}/kenney_cc0"
FONTS = {"Kufam": f"{OFL}/kufam/Kufam[wght].ttf", "Rubik": f"{OFL}/rubik/Rubik[wght].ttf"}
PLUGINS = ["gsap.min.js", "SplitText.min.js", "CustomEase.min.js", "CustomWiggle.min.js", "DrawSVGPlugin.min.js",
           "MorphSVGPlugin.min.js", "MotionPathPlugin.min.js"]
SR = 48000
W, H, FPS = 1080, 1920, 30


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


# ------------------------------------------------------------------ project assets
def ensure_assets(proj):
    """Copy GSAP + plugins and the type pair (with their OFL texts) into proj/assets."""
    os.makedirs(f"{proj}/assets/fonts", exist_ok=True)
    for p in PLUGINS:
        shutil.copy(f"{GSAP}/{p}", f"{proj}/assets/{p}")
    for name, path in FONTS.items():
        shutil.copy(path, f"{proj}/assets/fonts/{name}.ttf")
        shutil.copy(os.path.join(os.path.dirname(path), "OFL.txt"), f"{proj}/assets/fonts/{name}-OFL.txt")


def head_scripts():
    return "\n".join(f'<script src="assets/{p}"></script>' for p in PLUGINS)


TYPE_CSS = """
@font-face { font-family: "Kufam"; src: url("assets/fonts/Kufam.ttf"); font-weight: 400 900; }
@font-face { font-family: "Rubik"; src: url("assets/fonts/Rubik.ttf"); font-weight: 300 900; }
.v2h { position: absolute; right: 90px; direction: rtl; text-align: right; font-family: "Kufam"; font-weight: 900;
  color: var(--ink); line-height: 1.0; }
.v2h .ln { display: block; overflow: hidden; white-space: nowrap; padding: 0.1em 0 0.16em; margin-bottom: -0.12em; }
.v2h .wd { display: inline-block; will-change: transform; }
.v2c { position: absolute; right: 110px; width: 760px; direction: rtl; text-align: right; font-family: "Rubik"; font-weight: 500;
  font-size: 70px; line-height: 1.34; color: var(--ink); text-shadow: 0 2px 18px rgba(0,0,0,.55); text-wrap: balance; }
.v2c .k { font-family: "Kufam"; font-weight: 800; color: var(--a); }
.v2kick { position: absolute; right: 96px; direction: rtl; font-family: "Rubik"; font-weight: 500; font-size: 40px; color: rgba(244,241,234,.82);
  padding-top: 14px; }
.v2kick::before { content: ""; position: absolute; right: 0; top: 0; height: 3px; width: var(--kw, 0%); background: var(--a); }
.v2shade { background: linear-gradient(180deg, rgba(8,8,10,.6) 0%, rgba(8,8,10,0) 32%, rgba(8,8,10,0) 50%, rgba(8,8,10,.5) 74%, rgba(8,8,10,.15) 100%); }
"""

EASES_JS = """
gsap.registerPlugin(CustomEase, CustomWiggle, SplitText, DrawSVGPlugin, MorphSVGPlugin, MotionPathPlugin);
CustomEase.create("v2out", "M0,0 C0.16,0.72 0.24,1 1,1");          // fast start, long settle: type reveals
CustomEase.create("v2in", "M0,0 C0.6,0 0.84,0.32 1,1");            // exits accelerate away
CustomEase.create("v2snap", "M0,0 C0.12,0.9 0.2,1.08 0.42,1.02 0.62,0.98 0.8,1 1,1");   // one small overshoot, no bounce
CustomWiggle.create("v2shake", { wiggles: 5, type: "easeOut" });
"""


# ------------------------------------------------------------------ grade
def make_hald(path, level=8):
    """Own film-style Hald CLUT: soft toe and shoulder, cool shadows / warm highlights, greens toward olive,
    saturation 0.9 with skin tones protected. level 8 -> 512x512 PNG (64^3 entries)."""
    n = level * level
    r, g, b = np.meshgrid(np.arange(n), np.arange(n), np.arange(n), indexing="xy")
    rgb = np.stack([r.ravel(), g.ravel(), b.ravel()], -1).astype(np.float64)
    # Hald order: r fastest, then g, then b
    idx = np.arange(n ** 3)
    rgb = np.stack([idx % n, (idx // n) % n, idx // (n * n)], -1).astype(np.float64) / (n - 1)
    y = rgb @ np.array([0.2126, 0.7152, 0.0722])
    # tone: filmic S (toe lifts blacks to ~0.03, shoulder rolls highlights)
    def tone(x):
        x = np.clip(x, 0, 1)
        s = x * x * (3 - 2 * x)
        return np.clip(0.03 + 0.95 * (0.55 * x + 0.45 * s), 0, 1)
    out = tone(rgb)
    y2 = out @ np.array([0.2126, 0.7152, 0.0722])
    # split tone
    sh_w = np.clip(1 - y2 / 0.45, 0, 1)[:, None]; hi_w = np.clip((y2 - 0.55) / 0.45, 0, 1)[:, None]
    out = out + sh_w * np.array([-0.012, 0.004, 0.026]) + hi_w * np.array([0.03, 0.012, -0.022])
    # saturation 0.9, skin (r > g > b, hue ~ 15-45 deg) kept at 1.0, greens desaturated and pulled to olive
    mx, mn = rgb.max(1), rgb.min(1)
    sat = mx - mn
    hue = np.degrees(np.arctan2(np.sqrt(3) * (rgb[:, 1] - rgb[:, 2]), 2 * rgb[:, 0] - rgb[:, 1] - rgb[:, 2])) % 360
    skin = np.exp(-((hue - 28) / 18) ** 2) * (sat > 0.06)
    green = np.exp(-((hue - 120) / 35) ** 2)
    k = (0.9 + 0.1 * skin - 0.15 * green)[:, None]
    yy = (out @ np.array([0.2126, 0.7152, 0.0722]))[:, None]
    out = yy + (out - yy) * k
    out[:, 0] += 0.02 * green; out[:, 2] -= 0.02 * green
    img = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8).reshape(n * level, n * level, 3)
    from PIL import Image
    Image.fromarray(img).save(path)
    return path


def grade_filter(halation=0.32, grain=7, vignette=True, ca=0):
    """ffmpeg filter graph (input [0:v] footage, [1:v] hald) -> [out]. Cheap on 2 cores (~25 fps at 1080x1920)."""
    f = "[0:v][1:v]haldclut=interp=tetrahedral,format=gbrp,split[base][h];"
    f += ("[h]curves=all='0/0 0.72/0 1/1',gblur=sigma=22,colorchannelmixer=rr=1:gg=0.38:bb=0.16[hb];"
          f"[base][hb]blend=all_mode=screen:all_opacity={halation}")
    if ca:
        f += f",rgbashift=rh=-{ca}:bh={ca}"
    if vignette:
        f += ",vignette=angle=PI/7:mode=forward"
    f += f",format=yuv420p,noise=c0s={grain}:c0f=t+u:c1s=0:c2s=0[out]"
    return f


def grade(src, dst, hald, ss=None, dur=None, **kw):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if ss is not None:
        cmd += ["-ss", f"{ss:.3f}"]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-i", src, "-i", hald, "-filter_complex", grade_filter(**kw), "-map", "[out]", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-r", str(FPS), dst]
    sh(cmd)
    return dst


# ------------------------------------------------------------------ gl transitions
def gl_bridge(a, a_t0, b, b_t0, dur, name, dst, params=None, easing="linear", b_span=None):
    """Transition clip of `dur` s: frames of clip a from local time a_t0 and of clip b from b_t0, mixed by the
    gl-transitions shader `name` (file name without .glsl). Lay it on a higher track over [cut - dur/2, cut + dur/2].
    Production use with unchanged shot timing (shot b starts at the cut, local time 0): b_t0=0, b_span=dur/2, so the
    bridge's last frame is b's local dur/2, exactly what b's own video shows when the bridge ends (b plays at half
    speed inside the bridge, hidden by the motion blur). Shot a needs dur/2 of handle after the cut (prep_clips cuts +0.3 s)."""
    n = max(2, round(dur * FPS))
    tmp = tempfile.mkdtemp(prefix="glb_")
    for tag, src, t0, span in (("A", a, a_t0, dur), ("B", b, b_t0, b_span or dur)):
        os.makedirs(f"{tmp}/{tag}")
        sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", src, "-vf", f"fps={n / span:.4f}", "-frames:v", str(n), "-q:v", "2",
            f"{tmp}/{tag}/f%04d.jpg"])
    r = sh(["node", f"{LAB}/glrun.mjs", f"{GLT}/{name}.glsl", f"{tmp}/A", f"{tmp}/B", f"{tmp}/out", str(n),
            json.dumps(params or {}), easing])
    sh(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{tmp}/out/t%04d.png", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "16", "-pix_fmt", "yuv420p", dst])
    shutil.rmtree(tmp, ignore_errors=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


# ------------------------------------------------------------------ sound design (owned, synthesized)
_rng = np.random.default_rng(19)


def _tv_bandpass(x, fc, q=1.2, block=256):
    """Time-varying band-pass: centre frequency fc[i] per sample, processed in blocks with carried state."""
    y = np.zeros_like(x); zi = None
    for i in range(0, len(x), block):
        f = float(np.clip(fc[min(i + block // 2, len(fc) - 1)], 60, SR * 0.45))
        bw = f / q
        sos = butter(2, [max(30, f - bw / 2), min(SR * 0.49, f + bw / 2)], "band", fs=SR, output="sos")
        if zi is None or zi.shape != (sos.shape[0], 2):
            zi = sosfilt_zi(sos) * 0
        y[i:i + block], zi = sosfilt(sos, x[i:i + block], zi=zi)
    return y


def _verb(x, t60=0.6, mix=0.18):
    n = int(t60 * SR)
    ir = _rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / n)
    ir = sosfilt(butter(1, 5000, "low", fs=SR, output="sos"), ir)
    w = fftconvolve(x, ir)[:len(x)]
    return x + mix * w / (np.abs(w).max() + 1e-9) * np.abs(x).max()


def whoosh(dur=0.6, peak=0.5, lo=350, hi=4200, pan=(-0.7, 0.7)):
    """Air whoosh locked to a velocity curve that peaks at `peak` (0-1 of dur): loudness ~ v^1.6, the band-pass centre
    rides lo->hi->lo with v, stereo position sweeps (a doppler-like pass). Returns stereo (n, 2)."""
    n = int(dur * SR); t = np.linspace(0, 1, n)
    v = np.where(t < peak, (t / peak) ** 2.2, ((1 - t) / (1 - peak)) ** 1.4)
    x = _rng.standard_normal(n)
    y = _tv_bandpass(x, lo + (hi - lo) * v, q=1.4) * v ** 1.6
    body = _tv_bandpass(_rng.standard_normal(n), 120 + 260 * v, q=0.9) * v ** 2 * 0.6
    y = _verb(y + body, 0.5, 0.15)
    y /= np.abs(y).max() + 1e-9
    p = pan[0] + (pan[1] - pan[0]) * t
    return np.stack([y * np.sqrt((1 - p) / 2), y * np.sqrt((1 + p) / 2)], 1)


def sub_hit(dur=0.7, f0=62, f1=36):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-tt * 9)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 5.5)
    click = sosfilt(butter(2, [1500, 7000], "band", fs=SR, output="sos"), _rng.standard_normal(n)) * np.exp(-tt * 160) * 0.35
    y = y + click
    y /= np.abs(y).max() + 1e-9
    return np.stack([y, y], 1)


def tick(f=2600, dur=0.06, gain=1.0):
    n = int(dur * SR); tt = np.arange(n) / SR
    y = (np.sin(2 * np.pi * f * tt) * 0.6 + sosfilt(butter(2, [f * 0.8, f * 2.2], "band", fs=SR, output="sos"),
                                                    _rng.standard_normal(n)) * 0.4) * np.exp(-tt * 70)
    y = y / (np.abs(y).max() + 1e-9) * gain
    return np.stack([y, y], 1)


def scribble(dur=0.5, speed=None):
    """Pen on paper for a draw-on: band-passed noise 1.8-6 kHz with grain crackle, loudness follows stroke speed."""
    n = int(dur * SR); t = np.linspace(0, 1, n)
    sp = np.sin(np.pi * t) ** 0.6 if speed is None else np.interp(t, np.linspace(0, 1, len(speed)), speed)
    sp = sp * (0.75 + 0.25 * np.sin(2 * np.pi * t * dur * 7.0))          # hand rhythm
    x = sosfilt(butter(2, [1800, 6000], "band", fs=SR, output="sos"), _rng.standard_normal(n))
    crack = (_rng.random(n) > 0.9985) * _rng.standard_normal(n) * 3
    y = (x + sosfilt(butter(2, 2500, "high", fs=SR, output="sos"), crack)) * sp
    y /= np.abs(y).max() + 1e-9
    return np.stack([y * 0.9, y], 1)


def pop(f0=420, f1=900, dur=0.12):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = f0 + (f1 - f0) * (1 - np.exp(-tt * 40))
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 38)
    y /= np.abs(y).max() + 1e-9
    return np.stack([y, y], 1)


def riser(dur=1.2, f0=180, f1=1400):
    n = int(dur * SR); t = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** t
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3
    air = _tv_bandpass(_rng.standard_normal(n), 400 + 5000 * t ** 2, q=1.6)
    y = (tone + air) * t ** 2.4
    y /= np.abs(y).max() + 1e-9
    return np.stack([y, y], 1)


def load(path):
    """Any audio file -> stereo float at 48 kHz (ffmpeg decode; Kenney files are .ogg)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], check=True, capture_output=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)


def kenney(name):
    """CC0 sound from Kenney's official starter kits, e.g. kenney('placement-a'), kenney('tile-land')."""
    for kit in os.listdir(KENNEY):
        p = f"{KENNEY}/{kit}/sounds/{name}.ogg"
        if os.path.exists(p):
            return load(p)
    raise FileNotFoundError(name)


def place(events, total):
    """events: [(t_seconds, stereo_array, gain_db)] -> stereo track of `total` seconds."""
    out = np.zeros((int(total * SR) + 1, 2))
    for t, sig, gdb in events:
        i = int(max(0, t) * SR); seg = sig[: max(0, len(out) - i)] * 10 ** (gdb / 20)
        out[i:i + len(seg)] += seg
    return out


def mix_final(dst, total, voice=None, voice_at=0.0, music=None, music_at=0.0, music_db=-17, sfx=None, sfx_db=-10, duck_db=7):
    """Voice + music (ducked under the voice) + SFX bus, loudness-normalized to -14 LUFS with ffmpeg loudnorm."""
    n = int(total * SR)
    v = np.zeros((n, 2)); m = np.zeros((n, 2))
    if voice is not None:
        a = load(voice); i = int(round(voice_at * SR))
        if i < 0:                                   # window starts after the voice began: skip into the file
            a, i = a[-i:], 0
        a = a[: n - i]; v[i:i + len(a)] = a
    if music is not None:
        a = load(music)[int(music_at * SR):][:n]; m[:len(a)] = a * 10 ** (music_db / 20)
    env = np.abs(v).max(1)
    k = int(0.08 * SR); env = np.convolve(env, np.ones(k) / k, "same")
    duck = 10 ** (-duck_db * np.clip(env / (env.max() + 1e-9) * 4, 0, 1) / 20)
    out = v + m * duck[:, None]
    if sfx is not None:
        out[: len(sfx[:n])] += sfx[:n] * 10 ** (sfx_db / 20)
    tmp = dst + ".pre.wav"
    sf.write(tmp, out / max(1.0, np.abs(out).max() * 1.05), SR)
    sh(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), dst])
    os.remove(tmp)
    return dst


# ------------------------------------------------------------------ kinetic type (GSAP code generators)
def text_width(text, size, face="Kufam", wght=900):
    """Shaped width in px (Pillow + raqm, the variable font at `wght`): used to fit headline lines, never guess."""
    from PIL import ImageFont
    f = ImageFont.truetype(FONTS[face], size, layout_engine=ImageFont.Layout.RAQM)
    try:
        f.set_variation_by_axes([wght])
    except Exception:
        pass
    return f.getlength(text, direction="rtl")


def headline(id, lines, x_right=90, y=330, size=150, accent=(), t_out=None, max_w=900):
    """Display headline in Kufam, one masked line per row (no wrapping inside a line), words rise into their mask on
    their own time. lines = [[(word, t), ...], ...] or [([(word, t), ...], size_px), ...] for a size per line (editorial
    contrast: a small setup line over a big hinge word). accent = words drawn in the accent colour (they also get the
    v2snap scale and a CustomWiggle shake of the block). The exit (t_out) takes 0.3 s + 35 ms per word: before a
    designed transition use t_out = cut - dur/2 - 0.3 - 0.035 * n_words so the type is gone when the bridge starts.
    Returns (html, js)."""
    html = [f'<div id="{id}" class="v2h" style="top:{y}px;right:{x_right}px;font-size:{size}px">']
    js = []
    k = 0
    for li, ln in enumerate(lines):
        lsz = size
        if isinstance(ln, tuple):
            ln, lsz = ln
        wpx = text_width(" ".join(w for w, _ in ln), lsz) * 1.04
        if wpx > max_w:                                  # shrink the line to fit; Kufam Black is wide
            lsz = int(lsz * max_w / wpx)
        html.append(f'<span class="ln" style="font-size:{lsz}px">')
        for w, t in ln:
            wid = f"{id}w{k}"; k += 1
            col = ' style="color:var(--a)"' if w in accent else ""
            html.append(f'<span class="wd" id="{wid}"{col}>{w}</span> ')
            if w in accent:
                js.append(f'tl.fromTo("#{wid}",{{yPercent:150,opacity:0,scale:1.18,transformOrigin:"100% 100%"}},{{yPercent:0,opacity:1,scale:1,duration:0.42,ease:"v2snap",immediateRender:true}},{t:.3f});')
                js.append(f'tl.to("#{id}",{{rotation:0.9,duration:0.4,ease:"v2shake",transformOrigin:"100% 0%"}},{t + 0.05:.3f});')
            else:
                js.append(f'tl.fromTo("#{wid}",{{yPercent:125,opacity:0}},{{yPercent:0,opacity:1,duration:0.38,ease:"v2out",immediateRender:true}},{t:.3f});')
        html.append("</span>")
    html.append("</div>")
    if t_out is not None:
        js.append(f'tl.to("#{id} .wd",{{yPercent:-125,duration:0.3,ease:"v2in",stagger:{{each:0.035,from:"start"}}}},{t_out:.3f});')
    return "".join(html), "\n".join(js)


def caption(id, words, t_end, y=1040, key=()):
    """Caption in Rubik 500, flush right, words appear on their spoken time (rise 22 px + fade, 0.22 s);
    words not yet spoken are invisible (no karaoke dimming); a key word switches to Kufam 800 in the accent colour.
    words = [(word, t)]. Uses GSAP SplitText? No: spans are written here so the timing is exact; SplitText is used
    for lines only when a caption has no word timing (see caption_split)."""
    html = [f'<div id="{id}" class="v2c" style="top:{y}px">']
    js = [f'tl.set("#{id}",{{opacity:1}},{words[0][1] - 0.01:.3f});']
    for i, (w, t) in enumerate(words):
        cls = ' class="k"' if w in key else ""
        html.append(f'<span id="{id}w{i}"{cls} style="display:inline-block;opacity:0">{w}</span> ')
        js.append(f'tl.fromTo("#{id}w{i}",{{opacity:0,y:22}},{{opacity:1,y:0,duration:0.22,ease:"v2out",immediateRender:false}},{t:.3f});')
    html.append("</div>")
    js.append(f'tl.to("#{id}",{{opacity:0,y:-14,duration:0.16,ease:"v2in",immediateRender:false}},{t_end:.3f});')
    return "".join(html), "\n".join(js)


def caption_split(id, text, t0, t_end, y=1040):
    """Caption without word timing: GSAP SplitText (type words, mask lines) reveals line by line from the right."""
    html = f'<div id="{id}" class="v2c" style="top:{y}px;opacity:0">{text}</div>'
    js = (f'(function(){{ const s = SplitText.create("#{id}", {{type:"lines,words", mask:"lines"}});'
          f' tl.set("#{id}",{{opacity:1}},{t0:.3f});'
          f' tl.from(s.lines,{{yPercent:110,duration:0.4,ease:"v2out",stagger:0.08}},{t0:.3f});'
          f' tl.to("#{id}",{{opacity:0,duration:0.16}},{t_end:.3f}); }})();')
    return html, js


# ------------------------------------------------------------------ rough annotation
def rough(shapes, seed=7):
    """shapes = [{"kind": "circle", "args": [x, y, d], "opts": {...}}] -> list of lists of SVG path d strings."""
    r = sh(["node", f"{LAB}/rough_svg.mjs", json.dumps({"seed": seed, "shapes": shapes})])
    return json.loads(r.stdout)


def draw_on(paths_ids, t0, dur, stagger=0.0):
    """GSAP lines: DrawSVG from 0% to 100% (pen order), each stroke after the previous by `stagger`."""
    return "\n".join(f'tl.fromTo("#{p}",{{drawSVG:"0%"}},{{drawSVG:"100%",duration:{dur:.2f},ease:"power1.inOut",immediateRender:true}},{t0 + i * stagger:.3f});'
                     for i, p in enumerate(paths_ids))


# ------------------------------------------------------------------ helpers
def words_window(words_json, t0, t1, lead=0.25):
    """Words of a voicelab words.json that start inside [t0, t1) of reel time (voice lead added)."""
    ws = json.load(open(words_json))
    return [(w["w"], round(w["s"] + lead, 3), round(w["e"] + lead, 3)) for w in ws if t0 <= w["s"] + lead < t1]


def contact_sheet(video, dst, n=10, cols=5, scale=0.25, label=None):
    """n evenly spaced frames tiled into one JPG (for looking at our own work)."""
    d = float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video]).stdout)
    fps = n / d
    vf = f"fps={fps:.4f},scale={int(W * scale)}:-2,tile={cols}x{(n + cols - 1) // cols}:padding=4:color=black"
    sh(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", vf, "-frames:v", "1", "-q:v", "3", dst])
    return dst


# ------------------------------------------------------------------ production glue (motionkit Reel unchanged)
def captions_v2(m, G, y_top=300, y_lo=1040):
    """Look v2 captions for a motionkit Reel, instead of m.captions(G). Same G format: [(first_tok, last_tok, "hl:3,4;lo")];
    "hl"/"rd" marks become key words (Kufam, accent colour), "lo" puts the caption in the low zone. Call before m.write()."""
    for k, (a, b, st) in enumerate(G):
        marks = set()
        for part in st.split(";"):
            if part.startswith(("hl:", "rd:")):
                marks |= {int(x) for x in part[3:].split(",") if x}
        words = [(m.TOK[i].replace("*", ""), round(max(0.0, m.ws(i) - 0.02), 3)) for i in range(a, b + 1)]
        end = m.ws(G[k + 1][0]) - 0.2 if k + 1 < len(G) else m.T - 0.05      # gone (0.16 s fade) before the next one starts
        key = {m.TOK[i].replace("*", "") for i in marks}
        html, js = caption(f"v2c{k}", words, end, y=y_lo if "lo" in st.split(";") else y_top, key=key)
        m.add(html=html, js=js)


def sfx_to_reel(m, t, sig, gain=1.0, pan=0.0):
    """Hand a Look v2 sound (stereo array) to motionkit's mixer (m.sfx takes mono). Use m.mix(seed_whoosh=False)."""
    m.sfx(t, sig.mean(1), gain, pan)


def grade_clips(assets, names, hald, **kw):
    """Grade prepared clips in place (assets/<name>.mp4), after mk.prep_clips. ~3.3 s of CPU per second of footage."""
    for n in names:
        src = f"{assets}/{n}.mp4"; tmp = f"{assets}/{n}.v2tmp.mp4"; mark = f"{assets}/{n}.v2graded"
        if os.path.exists(mark) and open(mark).read() == f"{os.path.getsize(src)}":
            continue                                  # already graded and not re-cut since (a re-run never grades twice)
        grade(src, tmp, hald, **kw); os.replace(tmp, src)
        open(mark, "w").write(f"{os.path.getsize(src)}")


def upgrade(hf, extra_videos=(), drop_flash=True, accent=None):
    """Patch a motionkit index.html into Look v2: GSAP plugins + Kufam/Rubik + custom eases, bridge clips on track 2,
    and (default) no white flash on every cut. extra_videos = [(id, file, start, dur), ...]."""
    ensure_assets(hf)
    p = f"{hf}/index.html"; s = open(p, encoding="utf-8").read()
    s = s.replace('<script src="assets/gsap.min.js"></script>', head_scripts(), 1)
    s = s.replace("</style></head>", TYPE_CSS + "</style></head>", 1)
    if accent:
        s = s.replace("</style></head>", f":root {{ --a: {accent}; }}</style></head>", 1)
    s = s.replace("const tl = gsap.timeline({ paused: true });", EASES_JS + "\nconst tl = gsap.timeline({ paused: true });", 1)
    if drop_flash:
        s = "\n".join(l for l in s.split("\n") if not l.startswith('tl.set("#flash"'))
    if extra_videos:
        vid = "\n".join(f'  <video id="{i}" class="clip full" data-start="{a:.3f}" data-duration="{d:.3f}" data-track-index="2" '
                        f'src="assets/{f}" muted playsinline></video>' for i, f, a, d in extra_videos)
        s = s.replace('  <audio id="mix"', vid + '\n  <audio id="mix"', 1)
        s = s.replace('data-track-index="1" data-track-kind="graphics"', 'data-track-index="3" data-track-kind="graphics"', 1)  # graphics stay above bridges
    open(p, "w", encoding="utf-8").write(s)
    return p
