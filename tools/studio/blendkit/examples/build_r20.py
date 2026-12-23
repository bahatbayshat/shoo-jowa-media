"""R20 «قلب هذا الماك... من آيفون» — MacBook Neo review (Look v3). Claims: claims.md. 12 shots, ~75% real licensed footage,
self-made citrus laptop in 3D (labelled). Signature moves: the exploded chip cuts to a real phone board; the price fills the laptop's
own screen; the keyboard light dies as the voice says so and the music goes under water with it; the edit timeline hangs on «لا»."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX
from motionkit import Reel, hide, tag

m = Reel("R20", n_tokens=52); ws = m.ws
STAGE = os.environ.get("STAGE", "")
A = f"{m.HF}/assets"; BK = "/home/claude/hf/bk"; ST = f"{m.R}/stock"
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]
ACC = "#ffd23f"


def score():
    """library track r08_m0: muffled exactly while the keyboard light is off, opens on «أسرع», stutters and stops on «لا»"""
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read("/home/claude/reel1/music_lib/r08_m0.wav"); x = np.stack([x, x], 1) if x.ndim == 1 else x
    x = x[int(0.06 * sr):][: int((m.T + .1) * sr)]
    t = np.arange(len(x)) / sr; lp = sosfiltfilt(butter(3, 380, "low", fs=sr, output="sos"), x, axis=0)
    def ramp(a, b): return np.clip((t - a) / max(b - a, 1e-3), 0, 1)
    op = np.clip(1 - ramp(ws(11), ws(11) + .4) + ramp(ws(21) - .06, ws(21) + .05), 0, 1)
    y = x * op[:, None] + lp * 1.25 * (1 - op)[:, None]
    a = int(ws(47) * sr); s = int(.1 * sr); sl = y[a - s:a].copy() * np.hanning(s)[:, None] ** .15   # the stutter
    for k in range(4): y[a + k * s:a + (k + 1) * s] = sl * (1 - .18 * k)
    b = int(ws(50) * sr); y[a + 4 * s:b] = lp[a + 4 * s:b] * .55 * np.clip((t[a + 4 * s:b] - ws(48)) / .3, 0, 1)[:, None]
    g = 1 - ramp(ws(49) + .45, ws(49) + .62) * (1 - ramp(ws(50) - .02, ws(50)))          # the breath before the last line
    os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", y * g[:, None], sr)


if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"):
    score()
m.music(f"{m.R}/music/score.wav")
m.shots([("sChip", "chip3d.mp4"), ("sPhone", "phone.mp4"), ("sPrice", "price.mp4"), ("sKeys", "keys.mp4"), ("sRam", "board.mp4"), ("sFast", "open3d.mp4"),
         ("sFixA", "fixa.mp4"), ("sFixB", "fixb.mp4"), ("sYears", "back3d.mp4"), ("sTake", "study.mp4"), ("sNo", "edit.mp4"), ("sEnd", "phone2.mp4")],
        cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(12)])


def from_frames(name, folder, skip, src_fps, out_dur, rev=False):
    import glob, interp
    if len(glob.glob(f"{BK}/{folder}/f_*.jpg")) < 18:                 # frames still rendering: a stand-in so the other shots can be checked
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x101014:s=1080x1920:r=30:d={out_dur:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"{ST}/{name}.mov"], check=True); return
    interp.make(f"{BK}/{folder}/f_", src_fps, f"{ST}/{name}.mov", out_dur, reverse=rev, skip=skip)


if STAGE == "prep":
    from_frames("chip3d", "r20_inside", 4, 15, L(0) + .35); from_frames("back3d", "r20_inside", 0, 15, L(8) + .35, rev=True); from_frames("open3d", "r20_open2", 4, 10, L(5) + .35)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2.7", "-t", "3", "-i", f"{ST}/repair.mov", "-vf", "crop=1080:1920:2110:120", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-an", f"{ST}/repairb.mov"], check=True)
    jobs = [("chip3d", "chip3d", 0, L(0) + .3, -1, 1), ("phone", "phone", 1.2, L(1) + .3, .35, 1), ("price", "price", 0, L(2) + .3, -1, 1), ("keys", "keys_off", 0, L(3) + .3, -1, 1),
            ("board", "board", 2.0, L(4) + .3, .30, 1), ("open3d", "open3d", 0, L(5) + .3, -1, 1), ("fixa", "repair", .3, L(6) + .3, .61, 1), ("fixb", "repairb", 0, L(7) + .3, -1, 1),
            ("back3d", "back3d", 0, L(8) + .3, -1, 1), ("study", "study", .6, L(9) + .3, -1, 1), ("edit", "edit_lag", 0, L(10) + .3, -1, 1), ("phone2", "phone", 3.0, L(11) + .15, .35, 1)]
    mk.prep_clips(jobs, ST, A)
    H = "/home/claude/reel1/studio_rnd/work/hald_v2.png"
    LV.grade_clips(A, ["phone", "price", "keys", "board", "fixa", "fixb", "study", "edit", "phone2"], H)
    LV.grade_clips(A, ["chip3d", "open3d", "back3d"], H, halation=.22, grain=5, vignette=False)
m.palette("warm, energetic, premium")
m.A, m.AS, m.ar = ACC, "#ffe58f", "255,210,63"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]; m.TOK[37] = 'إصلاحًا'; m.TOK[43] = m.TOK[43].replace('\u0651', '')
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig, g, pan)
INK = "rgba(244,241,234,.95)"
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:40px;max-width:900px;white-space:normal;line-height:1.3}'
          ' div.v2h .ln{padding-top:.34em} div.v2h{right:116px !important} div.v2c{font-size:74px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap}'
          ' bdi{unicode-bidi:isolate} .rb{direction:rtl;position:absolute;font-family:"Rubik";font-weight:500;color:rgba(244,241,234,.92);white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.8)}'
          ' .shade{position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;z-index:0} .v2c,.v2h{z-index:5} .kf,.rb,div.tag{z-index:4}')

# one disclosure slot at the top: the review tag, replaced by the 3D or footage label where that applies
DS = 'left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6'
for i, (txt, spans) in enumerate((("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[1], c[5]), (c[6], c[8]), (c[9], m.T)]), ("نموذج توضيحي ثلاثي الأبعاد", [(-.03, c[1]), (c[5], c[6]), (c[8], c[9])]))):
    m.add(f'<div id="ds{i}" class="tag" style="{DS}">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])

# ---------------------------------------------------------------- S1-S2 the chip of the laptop IS a phone's
hh, hj = LV.headline("h0", [([("قلب", 0.0), ("هذا", ws(1)), ("الماك", ws(2))], 118), ([("من", ws(3)), ("آيفون", ws(4) - .04)], 214)], y=372, accent={"آيفون"}, t_out=None)
m.add(html=hh, js=hj, css='#h0w3,#h0w4{font-family:"Rubik",sans-serif !important;font-weight:900}'); m.add(js=f'tl.to("#h0",{{opacity:0,duration:0.12}},{c[2] - .16:.3f});')
S(0.0, LV.whoosh(.9, .3), .55); S(0.0, SX.light_on(1.7, 82), .45); S(.35, SX.glass(990, 1.0), .22, -.3); S(.62, SX.glass(1320, 1.0), .18, .3)
S(ws(3) - .12, LV.riser(.35, 500, 2400), .2); S(ws(4) - .02, LV.sub_hit(), .85); S(ws(4), LV.tick(3000), .3)
m.use("exploded_chip"); m.use("chip_match_cut")

# ---------------------------------------------------------------- captions
LV.captions_v2(m, y_top=380, y_lo=1085, G=[(5, 9, "hl:6;lo"), (10, 13, "hl:11"), (14, 15, ""), (19, 20, ""), (21, 27, "hl:21"), (28, 32, "hl:31,32"), (33, 37, "hl:34"), (38, 38, ""),
                                (42, 43, ""), (45, 46, "hl:46"), (48, 49, ""), (50, 51, "hl:51")])

# ---------------------------------------------------------------- S3 the price fills the laptop's own screen (Saudi), Emirates below
m.add('<div id="sh3" class="shade" style="background:linear-gradient(180deg,rgba(4,4,5,0) 51%,rgba(4,4,5,.88) 57%,rgba(4,4,5,.90) 100%)"></div>'
      '<div id="uae" class="kf" style="left:0;width:1080px;text-align:center;top:1338px;font-size:64px;opacity:0;direction:rtl">الإمارات <span style="color:var(--a)">2,999</span> درهم</div>',
      [f'tl.set("#sh3",{{opacity:1}},{c[2]:.3f}); tl.set("#sh3",{{opacity:0}},{c[3]:.3f});', f'tl.fromTo("#uae",{{opacity:0,y:26}},{{opacity:1,y:0,duration:.3,ease:"v2out",immediateRender:false}},{ws(8):.3f});'])
S(c[2] + .36, LV.whoosh(.35, .3), .5, .4); S(c[2] + .55, LV.sub_hit(), .9); S(c[2] + .55, SX.light_on(.8, 98), .3); S(ws(8), LV.pop(), .3)
tag(m, "tPr", "أسعار متجر Apple قبل العروض · اللابتوب للتوضيح", 66, 1440, c[2] + .8)
hide(m, ["uae", "tPr"], c[3] - .1); m.use("diegetic_price")

# ---------------------------------------------------------------- S4 the light dies (in the footage), sound and music die with it
S(c[3] + .30, LV.tick(900), .5); S(c[3] + .46, SX.power_down(1.0, 250, 45), .8); S(c[3] + .36, SX.shutter(), .18)
m.use("lights_out")

# ---------------------------------------------------------------- S5 memory options drop away, 8 stays locked
xs = (760, 540, 320, 100)
for i, (v, x) in enumerate(zip((8, 16, 24, 32), xs)):
    t0 = c[4] + .06 + .06 * i
    m.add(f'<div id="rm{i}" class="kf" style="left:{x}px;top:760px;width:200px;height:200px;border-radius:40px;border:5px solid {"var(--a)" if i == 0 else "rgba(244,241,234,.7)"};background:rgba(8,8,10,.62);text-align:center;font-size:104px;line-height:190px;opacity:0;{"color:var(--a)" if i == 0 else ""}">{v}</div>',
          [f'tl.fromTo("#rm{i}",{{opacity:0,y:40}},{{opacity:1,y:0,duration:.22,ease:"v2snap",immediateRender:false}},{t0:.3f});']
          + ([f'tl.to("#rm{i}",{{y:900,rotation:{(-1) ** i * 24},opacity:0,duration:.6,ease:"power2.in"}},{ws(15) - .1 + (3 - i) * .12:.3f});'] if i else
             [f'tl.to("#rm0",{{x:-320,y:40,scale:2.3,duration:.4,ease:"v2snap"}},{ws(17) - .05:.3f});']))
    S(t0, LV.tick(1500 + 200 * i), .22)
    if i: S(ws(15) - .1 + (3 - i) * .12, SX.glass((700, 830, 990)[i - 1], .7), .3, (.3, 0, -.3)[i - 1])
# self-drawn padlock: the shackle closes on «جيجا»
m.add('<svg id="lock" width="190" height="220" viewBox="0 0 190 220" style="position:absolute;left:445px;top:1130px;opacity:0;overflow:visible"><path id="shk" d="M45 100 V62 a50 50 0 0 1 100 0 V100" fill="none" stroke="#f4f1ea" stroke-width="20" stroke-linecap="round"/><rect x="18" y="98" width="154" height="112" rx="26" fill="#ffd23f"/><circle cx="95" cy="146" r="14" fill="#15100c"/><rect x="88" y="150" width="14" height="32" rx="6" fill="#15100c"/></svg>'
      '<div id="gb" class="rb" style="left:0;width:1080px;text-align:center;top:1378px;font-size:44px;opacity:0">جيجابايت · لا يمكن زيادتها · حسب <bdi>iFixit</bdi></div>',
      [f'tl.fromTo("#lock",{{opacity:0,y:-30}},{{opacity:1,y:0,duration:.18,ease:"v2out",immediateRender:false}},{ws(17) + .28:.3f}); tl.fromTo("#shk",{{y:-34}},{{y:0,duration:.1,ease:"power3.in",immediateRender:false}},{ws(18):.3f});',
       f'tl.fromTo("#gb",{{opacity:0}},{{opacity:1,duration:.2,immediateRender:false}},{ws(17) - .05:.3f});'])
S(ws(17) - .05, LV.whoosh(.35, .5), .4); S(ws(18) + .1, SX.shutter(), 1.0); S(ws(18) + .1, LV.sub_hit(), .5)
hide(m, ["rm0", "lock", "gb"], c[5] - .1); m.use("options_fall_lock")

# ---------------------------------------------------------------- S6 the race
S(c[5], SX.light_on(1.5, 110), .4); S(ws(21) - .5, LV.riser(.5, 300, 2000), .22); S(ws(21), LV.sub_hit(), .8)
m.add('<div id="sh6" class="shade" style="background:linear-gradient(180deg,rgba(0,0,0,0) 50%,rgba(0,0,0,.80) 64%,rgba(0,0,0,.88) 100%)"></div>', f'tl.fromTo("#sh6",{{opacity:0}},{{opacity:1,duration:.3,immediateRender:false}},{ws(21) - .2:.3f}); tl.set("#sh6",{{opacity:0}},{c[6]:.3f});')
for i, (nm, v, vmax, col, tx) in enumerate((("نيو", 3535, 3535, "var(--a)", "#15100c"), ("إير M1", 2347, 3535, "rgba(244,241,234,.85)", "#15100c"))):
    y = 1130 + i * 132; w = int(860 * v / vmax)
    m.add(f'<div id="br{i}" style="position:absolute;right:110px;top:{y}px;width:{w}px;height:108px;border-radius:26px;background:{col};transform-origin:100% 50%;opacity:0"></div>'
          f'<div id="bn{i}" class="kf" style="right:140px;top:{y + 27}px;font-size:54px;color:{tx};opacity:0;direction:rtl">{nm}</div><div id="bv{i}" class="kf" style="left:{970 - w + 30}px;top:{y + 25}px;font-size:58px;color:{tx};direction:ltr;opacity:0">{v:,}</div>',
          [f'tl.fromTo("#br{i}",{{scaleX:.05,opacity:1}},{{scaleX:1,opacity:1,duration:{.75 if i == 0 else 1.0},ease:"power3.out",immediateRender:false}},{ws(21) - .02 + .06 * i:.3f});',
           f'tl.fromTo("#bn{i}",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{ws(21) + .12 + .06 * i:.3f}); tl.fromTo("#bv{i}",{{opacity:0,x:-16}},{{opacity:1,x:0,duration:.25,ease:"v2out",immediateRender:false}},{ws(21) + .55 + .2 * i:.3f});'])
    S(ws(21) + .55 + .2 * i, LV.tick(2400 - 700 * i), .35)
tag(m, "tGb", "نواة واحدة · <bdi dir=ltr>Geekbench 6 · Tom's Guide</bdi>", 66, 1424, ws(21) + .6)
hide(m, ["br0", "br1", "bn0", "bn1", "bv0", "bv1", "tGb"], c[6] - .1); m.use("bar_race")

# ---------------------------------------------------------------- S7-S8 iFixit opens it: the score
m.add('<div id="sh7" class="shade" style="background:linear-gradient(180deg,rgba(5,5,6,.90) 0%,rgba(5,5,6,.78) 26%,rgba(5,5,6,0) 40%)"></div>', f'tl.set("#sh7",{{opacity:1}},{c[6]:.3f}); tl.set("#sh7",{{opacity:0}},{c[8]:.3f});')
S(c[6] + .1, SX.shutter(), .3); S(c[6] + .45, LV.tick(1300), .25); S(c[6] + .8, LV.tick(1500), .25); S(c[6] + 1.15, LV.tick(1700), .25)
m.add('<div id="sc" class="kf" style="left:0;width:1080px;text-align:center;top:1020px;font-size:330px;direction:ltr;opacity:0;text-shadow:0 10px 60px rgba(0,0,0,.9),0 0 26px rgba(0,0,0,.7)"><span style="color:var(--a)">6</span><span style="font-size:150px">/10</span></div>',
      [f'tl.fromTo("#sc",{{opacity:0,scale:1.35}},{{opacity:1,scale:1,duration:.24,ease:"power3.in",immediateRender:false}},{ws(34) - .1:.3f});', 
       f'tl.set("#sh3",{{opacity:.9}},{c[7]:.3f}); tl.set("#sh3",{{opacity:0}},{c[8]:.3f});'])
S(ws(34) + .12, LV.sub_hit(), .9); 
tag(m, "tFx", "سهولة الإصلاح · <bdi dir=ltr>iFixit 3/2026</bdi>", 66, 1440, c[7] + .3)
hide(m, ["sc", "tFx"], c[8] - .08); m.use("score_slam")

# ---------------------------------------------------------------- S9 it assembles itself back while the years run
t9, t14 = ws(38) - .02, ws(41) - .06; nY = 14
m.add('<div id="yr" class="kf" style="left:0;width:1080px;text-align:center;top:1180px;font-size:200px;direction:ltr;opacity:0;color:rgba(244,241,234,.95)"><span id="yrv">2012</span></div>'
      '<div id="y14" class="kf" style="left:0;width:1080px;text-align:center;top:1155px;font-size:232px;direction:rtl;color:var(--a);opacity:0;text-shadow:0 0 70px rgba(255,210,63,.45),0 10px 40px rgba(0,0,0,.7)">14 سنة</div>',
      [f'tl.set("#yr",{{opacity:1}},{t9:.3f}); tl.set("#yr",{{opacity:0}},{t14:.3f});',
       f'(function(){{const o={{v:2012}},e=document.getElementById("yrv");tl.to(o,{{v:2026,duration:{t14 - t9 - .05:.3f},ease:"power1.in",onUpdate:()=>{{e.textContent=Math.round(o.v)}}}},{t9:.3f});}})();',
       f'tl.fromTo("#y14",{{opacity:0,scale:1.4}},{{opacity:1,scale:1,duration:.2,ease:"power3.in",immediateRender:false}},{t14 - .12:.3f});'])
for k in range(nY): S(t9 + (t14 - t9 - .05) * ((k + 1) / nY) ** .5, LV.tick(1200 + 90 * k), .16)
S(t14 + .06, LV.sub_hit(), .9); S(c[8], LV.whoosh(1.2, .7), .4)
tag(m, "t14", "أسهل ماك بوك إصلاحًا · حسب <bdi>iFixit</bdi>", 66, 1440, c[8] + .3); hide(m, ["y14", "t14"], c[9] - .08); m.use("years_run")

# ---------------------------------------------------------------- S10 yes
m.add('<div id="take" class="kf" style="left:0;width:1080px;text-align:center;top:640px;font-size:330px;color:var(--a);opacity:0;text-shadow:0 10px 60px rgba(0,0,0,.9),0 0 80px rgba(255,210,63,.4)">خذه</div>',
      f'tl.fromTo("#take",{{opacity:0,scale:1.5}},{{opacity:1,scale:1,duration:.2,ease:"power3.in",immediateRender:false}},{ws(44) - .15:.3f}); tl.to("#take",{{scale:1.05,duration:.6,ease:"none"}},{ws(44) + .06:.3f});')
S(ws(43) + .3, SX.shutter(), .3); S(ws(44) - .01, LV.sub_hit(), 1.0); hide(m, ["take"], c[10] - .1); m.use("verdict_slam_yes")
# ---------------------------------------------------------------- S11 no: the timeline hangs
m.add('<div id="sh11" class="shade" style="background:linear-gradient(180deg,rgba(4,5,8,.96) 0%,rgba(4,5,8,.93) 25%,rgba(4,5,8,0) 34%)"></div>', f'tl.set("#sh11",{{opacity:1}},{c[10]:.3f}); tl.set("#sh11",{{opacity:0}},{c[11]:.3f});')
for k in range(4): S(ws(47) + .1 * k, LV.tick(260 - 30 * k, .07), .7 - .12 * k)
m.add('<div id="no" class="kf" style="left:0;width:1080px;text-align:center;top:1000px;font-size:430px;font-family:Rubik;opacity:0;text-shadow:0 10px 60px rgba(0,0,0,1),0 0 40px rgba(0,0,0,.9)">لا</div>'
      '<div id="spin" style="position:absolute;left:480px;top:640px;width:120px;height:120px;border-radius:50%;border:14px solid rgba(244,241,234,.25);border-top-color:#ffd23f;opacity:0"></div>',
      [f'tl.set("#no",{{opacity:1,x:26}},{ws(47):.3f}); tl.set("#no",{{x:-22}},{ws(47) + .1:.3f}); tl.set("#no",{{x:12}},{ws(47) + .2:.3f}); tl.set("#no",{{x:0}},{ws(47) + .3:.3f});',
       f'tl.set("#spin",{{opacity:1}},{ws(47) + .3:.3f}); tl.fromTo("#spin",{{rotation:0}},{{rotation:300,duration:{c[11] - ws(47) - .3:.3f},ease:"none",immediateRender:false}},{ws(47) + .3:.3f});'])
tag(m, "tHv", "<bdi>Tom's Guide</bdi> لا ينصح به للمونتاج الثقيل", 66, 1450, c[10] + .15)
hide(m, ["no", "spin", "tHv"], c[11] - .06); m.use("timeline_hang")
# ---------------------------------------------------------------- S12 the loop back to the chip
S(c[11], LV.whoosh(.6, .4), .3); S(ws(50), LV.sub_hit(), .7); S(ws(50), SX.light_on(1.0, 82), .45)
S(m.T - .4, LV.riser(.4, 400, 1800), .18)

BR = []
for k, a, b, name, par, d in ((1, "chip3d", "phone", "CrossZoom", {"strength": .32}, .4), (6, "open3d", "fixa", "WhipPan", {"direction": [0, 1], "blur": .55}, .44), (9, "back3d", "study", "CrossZoom", {"strength": .35}, .44)):
    if os.environ.get("BRIDGES", "1") == "1":
        LV.gl_bridge(f"{A}/{a}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{b}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    S(c[k] - d / 2 - .16, LV.whoosh(.5, .45), .30 if k == 1 else .5); BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
m.punch = {"sPrice": (c[2] + .55, 1.05), "sTake": (ws(44), 1.10), "sRam": (ws(18) + .1, 1.06), "sEnd": (ws(50), 1.10)}
mv = [x for x in m.moves if x != "diegetic_price"]                       # the price inside the device's own screen is the review series' signature
clash = sorted(set(mv) & mk.recent_moves(2, before="r20")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.44, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
