"""R25 «IP68 لا تعني ضد الماء» — what the two digits on the box promise. Look v3, claims: claims.md. 7 shots.
A 3D phone hangs in real water: the digits light up, the camera dives with it to 6 m and climbs back to 1.5 m, then three fast «no» in a pool, a shower and a sauna, and the screen goes out."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX
from motionkit import Reel, hide, tag

m = Reel("R25", n_tokens=46, tail=.55); ws, we = m.ws, m.we
STAGE = os.environ.get("STAGE", ""); A = f"{m.HF}/assets"; ST = f"{m.R}/stock"; SR = 48000
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]; ACC = "#66e3ff"; RED = "#ff6b57"; SAND = "#f3c988"
SH = [("sHang", "water_a.mp4"), ("sDive", "dive.mp4"), ("sLab", "lab.mp4"), ("sSwim", "swim.mp4"), ("sShower", "shower.mp4"), ("sSauna", "sauna.mp4"), ("sDead", "dead.mp4")]


def bubbles(dur, n, seed=1, lo=500, hi=1500, g=.5):
    """a cloud of small bubble sounds: each one a short rising sine"""
    r = np.random.default_rng(seed); y = np.zeros((int(dur * SR), 2)); 
    for _ in range(n):
        f = r.uniform(lo, hi); d = r.uniform(.03, .09); t = np.arange(int(d * SR)) / SR; s = np.sin(2 * np.pi * (f * t + f * .9 * t * t / d / 2)) * np.exp(-t / d * 4) * np.minimum(1, t / .003) * r.uniform(.2, 1); i = int(r.uniform(0, max(1, len(y) - len(s)))); p = r.uniform(.2, .8); y[i:i + len(s), 0] += s * (1 - p); y[i:i + len(s), 1] += s * p
    return y * g


os.makedirs(f"{m.R}/music", exist_ok=True); RAW = f"{m.R}/music/raw.wav"                          # the cuts snap to the plain track's grid; the shaped score replaces it below
if not os.path.exists(RAW): x_, sr_ = sf.read("/home/claude/reel1/music_lib/r08_m1.wav"); sf.write(RAW, x_[int(0.0 * sr_):int((0.0 + m.T + .2) * sr_)], sr_)
m.music(RAW)
m.shots(SH, cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(7)])
D0, D6, D6b, D15 = c[1] + .15, ws(20) + .10, ws(22) + .05, ws(27) + .05                          # leave the surface, reach 6 m, start up, reach 1.5 m
DEP = [[D0 - c[1], 0], [D6 - c[1], 6.0], [D6b - c[1], 6.0], [D15 - c[1], 1.5]]


def score():
    """library track r08_m1, heard through the water: the deeper the phone, the darker the music; dry and full in the three rooms; it dies with the screen"""
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read(RAW); x = np.stack([x, x], 1) if x.ndim == 1 else x; x = x[: int((m.T + .1) * sr)]; t = np.arange(len(x)) / sr
    bank = [sosfiltfilt(butter(3, f, "low", fs=sr, output="sos"), x, axis=0) for f in (260, 700, 2000)] + [x]
    lev = np.interp(t, [0, ws(4), ws(4) + .1, c[1], D6, D6b, D15, c[2], c[3] - .05, c[3], c[6] - .02, c[6] + .1, ws(42), ws(42) + .2], [1.2, 1.2, 2, 2, 0, 0, 1.6, 1.6, 1.0, 3, 3, 1.3, 1.0, 0])
    y = sum(b * np.clip(1 - np.abs(lev - i), 0, 1)[:, None] for i, b in enumerate(bank)); g = np.interp(t, [0, D6, D6b, D15, c[3], c[6], ws(42), ws(42) + .25, ws(44), m.T], [1.1, 1.5, 1.5, 1.1, .95, 1.0, 1.0, .12, .5, .7])
    os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", y * g[:, None], sr)


if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"): score()
m.MUSIC = f"{m.R}/music/score.wav"
if STAGE == "prep":
    OUT_ = ws(42) - c[6]
    cfg = [{"name": "water_a", "dur": L(0) + .35, "bg": "rays.mov", "bss": 0, "bspeed": 1.0, "mss": 1, "depth": [[0, 0.25], [L(0), .25]], "scale": .98, "cy": 880, "z": [[0, 1.10], [.9, 1.0], [L(0) + .4, 1.05]], "dy": [[0, -120], [1.2, 0], [99, 0]], "screen": [[0, 1.0], [99, 1.0]], "bub": .75},
           {"name": "dive", "dur": L(1) + .35, "bg": "rays.mov", "bss": 1.5, "bspeed": .9, "mss": 5, "depth": DEP, "scale": .78, "cy": 836, "screen": [[0, 1], [99, 1]], "bub": .8, "ruler": True, "ph0": 40},
           {"name": "dead", "dur": L(6) + .35, "bg": "rays.mov", "bss": 5.5, "bspeed": .8, "mss": 11, "depth": [[0, 2.2], [L(6), 3.2]], "scale": .90, "cy": 850, "z": [[0, 1.12], [L(6) + .4, 1.0]], "screen": [[0, 1], [OUT_, 1], [OUT_ + .08, 0], [99, 0]], "flick": [OUT_ - .75, OUT_], "bub": .7, "ph0": 10, "soft": True}]
    if os.environ.get("WATER", "1") == "1": json.dump([q for q in cfg if q["name"] in os.environ.get("ONLY", "water_a,dive,dead").split(",")], open(f"{m.R}/water_cfg.json", "w")); subprocess.run([sys.executable, f"{m.R}/make_water.py", f"{m.R}/water_cfg.json"], check=True)
    if not os.path.exists(f"{ST}/pool2.mov"): subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "4.15", "-t", "3.0", "-i", f"{ST}/pool.mov", "-vf", "crop=1300:2312:430:430,scale=1080:1920:flags=lanczos", "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", f"{ST}/pool2.mov"], check=True)
    jobs = [("water_a", "water_a", 0, L(0) + .3, -1, 1), ("dive", "dive", 0, L(1) + .3, -1, 1), ("lab", "macro", 14.0, L(2) + .3, -1, 1), ("swim", "pool2", .1, L(3) + .3, -1, 1), ("shower", "shower", 2.9, L(4) + .3, -1, 1), ("sauna", "sauna", 5.0, L(5) + .3, -1, 1), ("dead", "dead", 0, L(6) + .12, -1, 1)]
    mk.prep_clips(jobs, ST, A); H = "/home/claude/reel1/studio_rnd/work/hald_v2.png"
    LV.grade_clips(A, ["lab", "swim", "shower", "sauna"], H); LV.grade_clips(A, ["water_a", "dive", "dead"], H, halation=.18, grain=4, vignette=False)
m.palette("cold, clear, tense"); m.A, m.AS, m.ar = ACC, "#c9f5ff", "102,227,255"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig if np.ndim(sig) == 2 else np.stack([sig, sig], 1), g, pan)
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:36px;max-width:900px;white-space:nowrap;line-height:1.3}'
          ' div.v2h .ln{padding-top:.24em;padding-bottom:.42em;margin-bottom:-.44em;line-height:1.08} div.v2h{right:116px !important} div.v2c{font-size:84px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums} bdi{unicode-bidi:isolate} div.v2c .k{font-family:"Rubik",sans-serif !important;font-weight:700 !important}'
          ' .rb{position:absolute;direction:rtl;font-family:"Rubik";font-weight:500;color:#f4f1ea;white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.85)}'
          ' .rd{position:absolute;right:116px;direction:rtl;font-family:"Rubik";font-weight:800;color:#f4f1ea;white-space:nowrap;line-height:1.2;text-shadow:0 3px 8px rgba(0,0,0,.6),0 6px 40px rgba(0,0,0,.8)}'
          ' .shade{position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;z-index:0} .v2c,.v2h{z-index:5} .kf,.rb,.rd,div.tag{z-index:4}')
DS = 'left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6'
for i, (txt, spans) in enumerate((("ماء حقيقي · الهاتف نموذج ثلاثي الأبعاد", [(-.03, c[2]), (c[6], m.T)]), ("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[2], c[6])]))):
    m.add(f'<div id="ds{i}" class="tag" style="{DS}">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])
shade = lambda i, css, a, b: m.add(f'<div id="sh{i}" class="shade" style="background:{css}"></div>', f'tl.set("#sh{i}",{{opacity:1}},{max(0, a):.3f}); tl.set("#sh{i}",{{opacity:0}},{b:.3f});')
cen = lambda i, x, w, top, size, txt, cls="kf", css="": f'<div id="{i}" class="{cls}" style="left:{x - w / 2:.0f}px;width:{w}px;text-align:center;top:{top}px;font-size:{size}px;{css}">{txt}</div>'
off = lambda ids, t: m.add(js=f'tl.set("{ids}",{{opacity:0}},{t:.3f});')
fin = lambda ids, t, d=.14, y=14: m.add(js=f'tl.fromTo("{ids}",{{opacity:0,y:{y}}},{{opacity:1,y:0,duration:{d},ease:"v2out",immediateRender:false}},{t:.3f});')
punch = lambda ids, t: m.add(js=f'tl.fromTo("{ids}",{{opacity:0,scale:1.32}},{{opacity:1,scale:1,duration:.18,ease:"power3.in",immediateRender:false}},{t - .1:.3f});')
DK = lambda a, b, d, e: f"linear-gradient(180deg,rgba(3,8,14,{a}) 0%,rgba(3,8,14,{b}) 26%,rgba(3,8,14,0) 41%,rgba(3,8,14,0) 46%,rgba(3,8,14,{d}) 60%,rgba(3,8,14,{e}) 100%)"

# ---------------------------------------------------------------- S1 the two digits
shade(1, DK(.55, .30, .55, .80), 0, c[1])
m.add('<div id="ip" class="kf" style="left:0;width:1080px;text-align:center;top:1096px;font-size:300px;direction:ltr;text-shadow:0 10px 70px rgba(0,0,0,.8)">IP<span id="i6" style="display:inline-block;margin:0 .02em">6</span><span id="i8" style="display:inline-block;margin:0 .02em">8</span></div>'); off("#ip", c[1] - .02)
m.add(f'<div id="q00" class="rd" style="top:380px;font-size:104px">ضد الماء؟</div>'); off("#q00", ws(4) + .02)
m.add(f'<div id="q0" class="rd" style="top:380px;font-size:104px;opacity:0">لا تعني <span style="color:{RED}">ضد الماء</span></div>'); punch("#q0", ws(4) + .16); off("#q0", ws(8) - .12); S(ws(4) + .18, LV.sub_hit(), .6)
for i, (el, t, tc, col, lab, xx_) in enumerate((("i6", ws(8), ws(9), SAND, "غبار", 606), ("i8", ws(10), ws(11), ACC, "ماء", 836))):
    m.add(cen(f"l{i}", xx_, 300, 1396, 62, lab, "rb", f"font-weight:700;color:{col};opacity:0"), f'tl.to("#{el}",{{color:"{col}",duration:.12}},{t:.3f}); tl.fromTo("#{el}",{{y:0}},{{y:-26,duration:.13,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{t:.3f});'); fin(f"#l{i}", (tc - .04, t + .10)[i]); S(t, SX.touch(), .45, (-.2, .3)[i]); S(tc, SX.glass((494, 740)[i], .8), .26, (-.2, .3)[i])
m.add(js=f'tl.to("#ip",{{opacity:1,duration:.01}},0);'); off("#l0,#l1", c[1] - .02); tag(m, "t0", "معيار <bdi>IEC 60529</bdi>", 66, 1446, ws(8)); off("#t0", c[1] - .02); m.use("digits_in_water")
S(0.0, bubbles(2.6, 60, 3), .30); S(ws(8) - .3, bubbles(2.4, 34, 4), .20)
# ---------------------------------------------------------------- S2 the dive
shade(2, DK(.50, .22, .55, .80), c[1], c[2])
KD = json.dumps([[round(t + c[1], 3), d] for t, d in DEP])
m.add(cen("dv", 540, 1080, 1180, 230, '<span id="dvv">0.0</span><span style="font-family:Rubik;font-weight:700;font-size:.40em;margin-right:.24em">متر</span>', css="direction:rtl;text-shadow:0 10px 60px rgba(0,0,0,.9);opacity:0"),
      f'(function(){{const se=x=>x*x*x*(x*(6*x-15)+10),K={KD},pr=t=>{{if(t<=K[0][0])return K[0][1];for(let i=1;i<K.length;i++)if(t<=K[i][0]){{const a=K[i-1],b=K[i];return a[1]+(b[1]-a[1])*se((t-a[0])/Math.max(b[0]-a[0],1e-6))}}return K[K.length-1][1]}},o={{t:{c[1]:.3f}}},e=document.getElementById("dvv");'
      f'tl.fromTo(o,{{t:{c[1]:.3f}}},{{t:{c[2]:.3f},duration:{L(1):.3f},ease:"none",immediateRender:false,onUpdate:()=>{{e.textContent=pr(o.t).toFixed(1)}}}},{c[1]:.3f});}})();'); fin("#dv", c[1] + .02); off("#dv", c[2] - .02)
for a, b in ((ws(16) - .04, D6), (D6b, D15)): m.add(js=f'tl.to("#dv",{{opacity:.30,filter:"blur(9px)",duration:.10}},{a:.3f}); tl.to("#dv",{{opacity:1,filter:"blur(0px)",duration:.07}},{b - .09:.3f});')
m.add(f'<div id="q1" class="rd" style="top:380px;font-size:104px;opacity:0">إلى أي عمق؟</div>'); fin("#q1", ws(13) - .04); off("#q1", ws(16) - .10)
for i, (t, nm, tx, e) in enumerate(((ws(16), "آيفون 18 برو", "<bdi>Apple</bdi> · أقصى عمق 6 أمتار، حتى 30 دقيقة", ws(22) - .06), (ws(22), "جالاكسي <bdi>S26</bdi> ألترا", "<bdi>Samsung</bdi> · متر ونصف، ماء عذب، حتى 30 دقيقة", c[2] - .02))):
    m.add(f'<div id="d{i}" class="rd" style="top:380px;font-size:{(104, 92)[i]}px;opacity:0">{nm}</div>'); fin(f"#d{i}", t - .04); off(f"#d{i}", e); tag(m, f"d{i}t", tx, 66, 1446, t + .1); off(f"#d{i}t", e)
m.add(cen("same", 540, 1000, 1112, 50, 'الرقم نفسه: <bdi style="font-weight:800">IP68</bdi>', "rb", f"color:{ACC};opacity:0")); fin("#same", D15 - .5); off("#same", c[2] - .02)
for t in (D6, D15): S(t - .02, LV.sub_hit(), .7); S(t, SX.glass((587, 988)[t == D15], 1.6), .42); m.add(js=f'tl.fromTo("#dv",{{scale:1}},{{scale:1.07,duration:.09,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{t - .03:.3f});')
S(D0, LV.whoosh(D6 - D0, .6, 90, 900), .30); S(D6b, LV.whoosh(D15 - D6b, .55, 200, 2600), .26); S(D0 + .2, bubbles(D6 - D0, 60, 5, 260, 800), .24); S(D6b, bubbles(D15 - D6b, 80, 6, 500, 1700), .24); m.use("depth_dive")
# ---------------------------------------------------------------- S3 the lab clock
shade(3, DK(.60, .35, .62, .85), c[2], c[3])
m.add(cen("lk", 540, 1080, 1150, 250, "30:00", css="direction:ltr;opacity:0;text-shadow:0 10px 60px rgba(0,0,0,.9)"), f'(function(){{const o={{v:1800}},e=document.getElementById("lk");tl.fromTo(o,{{v:1800}},{{v:0,duration:{L(2) - .55:.3f},ease:"power1.in",immediateRender:false,onUpdate:()=>{{const s=Math.max(0,Math.ceil(o.v));e.textContent=String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")}}}},{c[2] + .35:.3f});}})();')
punch("#lk", ws(29) + .12); off("#lk", c[3] - .02); tag(m, "t3", "شروط مختبر · <bdi>Apple</bdi> و<bdi>Samsung</bdi>", 66, 1446, c[2] + .1); off("#t3", c[3] - .02); S(ws(29) + .14, LV.sub_hit(), .5)
for k in range(9): S(c[2] + .4 + k * (L(2) - .7) / 9, LV.tick(1900 + 60 * k, .05), .24, (-.3, .3)[k % 2])
m.use("lab_clock")
# ---------------------------------------------------------------- S4-S6 three times no
for i, (q, tq, tn, a, b) in enumerate((("السباحة؟", ws(34), ws(35), c[3], c[4]), ("الدُّش؟", ws(36), ws(37), c[4], c[5]), ("الساونا؟", ws(38), ws(39), c[5], c[6]))):
    shade(4 + i, DK(.62, .36, .50, .82), a, b)
    m.add(f'<div id="n{i}q" class="rd" style="top:380px;font-size:124px;opacity:0">{q}</div>' + cen(f"n{i}", 540, 1080, 1010, 460, "لا", css=f"font-family:Rubik;color:{RED};opacity:0;text-shadow:0 14px 80px rgba(0,0,0,.85)")); fin(f"#n{i}q", max(a + .01, tq - .06), .10); off(f"#n{i}q,#n{i}", b - .02)
    m.add(js=f'tl.fromTo("#n{i}",{{opacity:0,scale:1.9,rotation:-7}},{{opacity:1,scale:1,rotation:-4,duration:.15,ease:"power4.in",immediateRender:false}},{tn - .06:.3f});')
    S(tn + .10, LV.sub_hit(), (.7, .7, .42)[i]); S(tn + .10, SX.shutter(), (.32, .32, .16)[i]); m.punch[("sSwim", "sShower", "sSauna")[i]] = (tn + .09, 1.08)
tag(m, "t4", "<bdi>Apple</bdi>: تجنّبها لتفادي ضرر السوائل", 66, 1446, c[3] + .06); off("#t4", c[6] - .02); S(c[3] + .02, LV.whoosh(.5, .2), .3); m.use("three_noes")
# ---------------------------------------------------------------- S7 the screen goes out
shade(8, DK(.55, .30, .62, .85), c[6], m.T + .1); W0 = ws(42)
m.add(f'<div id="z0" class="rd" style="top:380px;font-size:96px;opacity:0">وإن دخل الماء؟</div>'); fin("#z0", ws(40) - .04); off("#z0", W0 + .18)
m.add(cen("z1", 540, 1080, 1146, 88, f'ضمان <bdi>Apple</bdi> <span style="color:{RED}">لا يغطّيه</span>', "rb", "font-weight:800;opacity:0;text-shadow:0 8px 50px rgba(0,0,0,.95)")); punch("#z1", W0 + .22)
m.add(cen("z2", 540, 1000, 1322, 42, "وقد يحميك قانون المستهلك في بلدك", "rb", "opacity:0")); fin("#z2", W0 + .55); tag(m, "t6", "ضمان <bdi>Apple</bdi> · صفحة مقاومة الماء", 66, 1446, W0 + .1)
S(we(42) + .02, SX.power_down(.42, 480, 60), .10); S(W0 + .24, LV.sub_hit(), .7); S(c[6] + .1, bubbles(1.0, 34, 9), .12); S(W0 - .7, SX.light_on(.35, 180), .07); m.use("screen_dies")

BR = []; names = [f.replace(".mp4", "") for _, f in SH]
for k, name, par, d in ((3, "CrossZoom", {"strength": .30}, .34), (6, "CrossZoom", {"strength": .28}, .34)):
    if os.environ.get("BRIDGES", "1") == "1": LV.gl_bridge(f"{A}/{names[k - 1]}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{names[k]}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r25")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.42, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
