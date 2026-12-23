"""R21 «طووا هذا الآيفون أكثر من مليون مرة» — iPhone Duo durability (Look v3). Claims: claims.md. 10 shots.
Signature moves: a fold test that runs away (counter, ticks fusing into a tone); 32 years as one Dubai sunset; one handful of sand;
the self-made foldable closes and stops short on the word «علق»; the last word is written in falling sand."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX
from motionkit import Reel, hide, tag

m = Reel("R21", n_tokens=44, tail=.95); ws = m.ws
STAGE = os.environ.get("STAGE", "")
A = f"{m.HF}/assets"; BK = "/home/claude/hf/bk"; ST = f"{m.R}/stock"
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]
ACC = "#ffa24a"


def score():
    """library track r09_m0: rises with the folds, drops out on the question, returns dark under the sand, opens on the Gulf line"""
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read("/home/claude/reel1/music_lib/r09_m0.wav"); x = np.stack([x, x], 1) if x.ndim == 1 else x
    x = x[: int((m.T + .1) * sr)]; t = np.arange(len(x)) / sr; lp = sosfiltfilt(butter(3, 420, "low", fs=sr, output="sos"), x, axis=0)
    def ramp(a, b): return np.clip((t - a) / max(b - a, 1e-3), 0, 1)
    op = np.clip(ramp(.2, ws(6)) * .9 + .1 - ramp(ws(20) - .3, ws(20) - .1) + ramp(ws(33) - .05, ws(33) + .1), 0, 1)
    y = x * op[:, None] + lp * 1.2 * (1 - op)[:, None]
    g = 1 - ramp(ws(20) - .12, ws(20)) * (1 - ramp(ws(27) - .02, ws(27) + .02))          # near silence for the question and the setup
    g *= 1 - .65 * ramp(ws(19) - .15, ws(19)) * (1 - ramp(ws(27), ws(27) + .02))
    g *= 1 - .75 * ramp(ws(28) + .30, ws(28) + .42) * (1 - ramp(ws(30), ws(30) + .3))      # the hinge jams: the music chokes
    g *= 1 - ramp(ws(42) + .45, ws(42) + .60) * (1 - ramp(ws(43) + .62, ws(43) + .90))
    os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", y * np.maximum(g, .04)[:, None], sr)


if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"): score()
m.music(f"{m.R}/music/score.wav")
m.shots([("sFlap", "flap3d.mp4"), ("sShow", "show3d.mp4"), ("sCity", "dubai.mp4"), ("sSun", "sunset.mp4"), ("sFall", "fall.mp4"), ("sHand", "hand.mp4"),
         ("sJam", "jam3d.mp4"), ("sWind", "wind.mp4"), ("sDune", "dune.mp4"), ("sEnd", "end.mp4")], cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(10)])


def from_frames(name, folder, skip, src_fps, out_dur, rev=False, warp=None):
    import glob, interp
    if len(glob.glob(f"{BK}/{folder}/f_*.jpg")) < 14:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x101014:s=1080x1920:r=30:d={out_dur:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"{ST}/{name}.mov"], check=True); return
    interp.make(f"{BK}/{folder}/f_", src_fps, f"{ST}/{name}.mov", out_dur, reverse=rev, skip=skip, warp=warp)


def fade_top(name, y0, y1):
    """hide the lamp at the horizon: black above y0, full picture below y1"""
    import cv2
    g = np.clip((np.arange(1920) - y0) / (y1 - y0), 0, 1); g = (g * g * (3 - 2 * g) * 255).astype(np.uint8); cv2.imwrite(f"{ST}/fade.png", np.repeat(np.repeat(g[:, None, None], 1080, 1), 3, 2))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{ST}/{name}.mov", "-loop", "1", "-i", f"{ST}/fade.png", "-filter_complex", "[0:v]format=gbrp[a];[1:v]format=gbrp[b];[a][b]blend=all_mode=multiply:shortest=1,format=yuv420p", "-c:v", "libx264", "-crf", "12", "-preset", "medium", f"{ST}/{name}_f.mov"], check=True); os.replace(f"{ST}/{name}_f.mov", f"{ST}/{name}.mov")


if STAGE == "prep":
    if os.path.exists(f"{BK}/r21_flap60/f_0032.jpg"): subprocess.run([sys.executable, f"{m.R}/make_flap.py", f"{L(0) + .35:.3f}", f"{c[1] - .12:.3f}"], check=True)
    else: from_frames("flap3d", "r21_none", 0, 15, L(0) + .35)
    from_frames("show3d", "r21_show30", 0, 30, L(1) + .27, warp=lambda t, d, sp: t); fade_top("show3d", 330, 760); from_frames("jam3d", "r21_jam30", 8, 30, L(6) + .35, warp=lambda t, d, sp: t if t < .75 else .75 + (sp - .75) * (t - .75) / (d - .75))
    jobs = [("flap3d", "flap3d", 0, L(0) + .3, -1, 1), ("show3d", "show3d", 0, L(1) + .3, -1, 1), ("dubai", "dubai", .4, (L(2) + .3) / .55, .5, .55), ("sunset", "sunset", .15, 12.1, .52, (L(3) + .3) / 12.1),
            ("fall", "sand", 0.0, L(4) + .3, .0, 1), ("hand", "sand", 2.2, L(5) + .3, .33, 1), ("jam3d", "jam3d", 0, L(6) + .3, -1, 1), ("wind", "wind", 3.0, L(7) + .3, .45, 1),
            ("dune", "grains", 1.0, L(8) + .3, .45, 1), ("end", "sand", 33.0, L(9) + .15, .36, 1)]
    mk.prep_clips(jobs, ST, A)
    H = "/home/claude/reel1/studio_rnd/work/hald_v2.png"
    LV.grade_clips(A, ["dubai", "sunset", "fall", "hand", "wind", "dune", "end"], H)
    LV.grade_clips(A, ["flap3d", "show3d", "jam3d"], H, halation=.22, grain=5, vignette=False)
m.palette("warm desert, premium, tense")
m.A, m.AS, m.ar = ACC, "#ffd0a0", "255,162,74"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]; m.TOK[0] = "طوَوا"; m.TOK[28] = "علِق"; m.TOK[37] = "فعدوّ"; m.TOK[42] = "عدوّه..."
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig if np.ndim(sig) == 2 else np.stack([sig, sig], 1), g, pan)
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:40px;max-width:900px;white-space:normal;line-height:1.3}'
          ' div.v2h .ln{padding-top:.34em} div.v2h{right:116px !important} div.v2c{font-size:74px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap} bdi{unicode-bidi:isolate} div.v2c .k{font-family:"Rubik",sans-serif !important;font-weight:900 !important}'
          ' .rb{position:absolute;direction:rtl;font-family:"Rubik";font-weight:500;color:#f4f1ea;white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.85)}'
          ' .shade{position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;z-index:0} .v2c,.v2h{z-index:5} .kf,.rb,div.tag{z-index:4}')
DS = 'left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6'
for i, (txt, spans) in enumerate((("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[2], c[6]), (c[7], m.T)]), ("نموذج توضيحي ثلاثي الأبعاد", [(-.03, c[2]), (c[6], c[7])]))):
    m.add(f'<div id="ds{i}" class="tag" style="{DS}">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])
shade = lambda i, css, a, b: m.add(f'<div id="sh{i}" class="shade" style="background:{css}"></div>', f'tl.set("#sh{i}",{{opacity:1}},{a:.3f}); tl.set("#sh{i}",{{opacity:0}},{b:.3f});')

# ---------------------------------------------------------------- S1 the fold test runs away
hh, hj = LV.headline("h0", [([("طوَوا", -.4), ("هذا", ws(1)), ("الآيفون", ws(2))], 128)], y=372, accent=set(), t_out=None)
hj = [q for q in hj.split(chr(10)) if '},-0.400)' not in q]                 # the first word is already there at frame 0
m.add(html=hh, js=hj, css='#h0{font-family:"Rubik",sans-serif} #h0 *{font-family:"Rubik",sans-serif !important;font-weight:800}')
m.add(js=f'tl.to("#h0",{{opacity:0,duration:0.14}},{c[1] - .16:.3f});')
fl = json.load(open(f"{m.R}/flap.json")) if os.path.exists(f"{m.R}/flap.json") else {"folds": [.6, 1.4, 2.0, 2.4, 2.7], "n": 5}
tm = ws(5) + .30                                                          # the counter reaches a million as he says it
m.add('<div id="cnt" class="kf" style="left:0;width:1080px;text-align:center;top:1226px;font-size:158px;direction:ltr;font-variant-numeric:tabular-nums;text-shadow:0 0 60px rgba(255,162,74,.35),0 10px 40px rgba(0,0,0,.8)"><span id="cntv">1</span></div>'
      '<div id="cntl" class="rb" style="left:0;width:1080px;text-align:center;top:1370px;font-size:50px">طيّة</div>',
      [f'(function(){{const o={{v:0}},e=document.getElementById("cntv");const f=()=>{{const n=Math.round(Math.pow(10,o.v));e.textContent=(n>999?Math.round(n/(n>99999?1000:1))*(n>99999?1000:1):n).toLocaleString("en-US")}};'
       f'tl.to(o,{{v:6,duration:{tm - .1:.3f},ease:"power1.in",onUpdate:f}},0.1);tl.to(o,{{v:Math.log10(1200000),duration:.22,ease:"power2.out",onUpdate:f}},{tm:.3f});}})();',
       f'tl.to("#cntv",{{color:"{ACC}",duration:.12}},{tm - .04:.3f}); tl.fromTo("#cnt",{{scale:1}},{{scale:1.08,duration:.10,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{tm - .02:.3f});'])
tag(m, "tCn", "اختبار <bdi>CNET</bdi> على جهاز واحد · <bdi dir=ltr>21/12/2026</bdi>", 66, 1440, .35)
hide(m, ["cnt", "cntl", "tCn"], c[1] - .20)
last = -1
for k, t in enumerate(fl["folds"]):
    if t - last < .045 or t > c[1]: continue
    sp = 1 / max(.05, t - last if last > 0 else .6); last = t
    S(t, LV.tick(min(1500, 640 + 60 * sp), .05), min(.55, .62 - .02 * sp) if sp < 12 else .24, (-.25, .25)[k % 2])
S(.15, LV.riser(max(.6, tm - .15), 160, 1900), .20); S(tm, LV.sub_hit(), .9); S(c[1] - .14, SX.shutter(), .8); m.use("runaway_folds")

# ---------------------------------------------------------------- captions
LV.captions_v2(m, y_top=380, y_lo=1150, G=[(7, 10, "hl:10"), (11, 14, ""), (15, 18, ""), (20, 22, "hl:22"), (23, 25, ""), (28, 29, ""), (30, 32, "hl:32"), (33, 36, "hl:36"), (37, 41, "hl:41"), (42, 42, "")])
GR = [(7, 10), (11, 14), (15, 18), (20, 22), (23, 25), (28, 29), (30, 32), (33, 36), (37, 41), (42, 42)]
for k, (a, b) in enumerate(GR):                                            # no caption outlives its shot
    for q in c[1:-1]:
        if ws(b) + .05 < q < ws(b) + 2.5: m.add(js=f'tl.set("#v2c{k}",{{visibility:"hidden"}},{q - .015:.3f});'); break
# ---------------------------------------------------------------- S2 the screen still works
S(c[1], SX.light_on(1.4, 98), .55); S(ws(10), LV.pop(), .3)
tag(m, "tSc", "بلا ضرر في الشاشة · <bdi>CNET</bdi>", 66, 1440, c[1] + .25); hide(m, ["tSc"], c[2] - .16); m.use("screen_alive")
# ---------------------------------------------------------------- S3 a hundred a day
shade(3, "linear-gradient(180deg,rgba(5,6,12,.55) 0%,rgba(5,6,12,.25) 40%,rgba(5,6,12,0) 60%)", c[2], c[3])
m.add('<div id="d100" class="kf" style="left:0;width:1080px;text-align:center;top:640px;font-size:330px;opacity:0;direction:ltr;text-shadow:0 10px 60px rgba(0,0,0,.9)">100</div>',
      [f'tl.fromTo("#d100",{{opacity:0,scale:1.3}},{{opacity:1,scale:1,duration:.22,ease:"power3.in",immediateRender:false}},{ws(12) - .15:.3f});'])
m.add(f'<div id="sgn" class="shade" style="left:560px;top:978px;width:112px;height:28px;background:#1c1916;filter:blur(5px)"></div>', f'tl.set("#sgn",{{opacity:1}},{c[2]:.3f}); tl.set("#sgn",{{opacity:0}},{c[3]:.3f});')   # a bank's sign
S(ws(12) + .06, LV.sub_hit(), .6); hide(m, ["d100"], c[3] - .16); S(c[2] - .1, LV.whoosh(.5, .45), .35)
# ---------------------------------------------------------------- S4 thirty-two years in one sunset
shade(4, "linear-gradient(180deg,rgba(40,16,0,.62) 0%,rgba(40,16,0,.50) 30%,rgba(40,16,0,.42) 56%,rgba(40,16,0,0) 72%)", c[3], c[4])
yv = ws(18) + .1
m.add('<div id="y32" class="kf" style="left:0;width:1080px;text-align:center;top:600px;font-size:400px;opacity:0;direction:ltr;text-shadow:0 10px 70px rgba(60,20,0,.85)"><span id="y32v">1</span></div><div id="y32l" class="rb" style="left:0;width:1080px;text-align:center;top:1010px;font-size:76px;font-weight:700;opacity:0">سنة وأكثر</div>',
      [f'tl.set("#y32",{{opacity:1}},{ws(16) - .05:.3f}); (function(){{const o={{v:1}},e=document.getElementById("y32v");tl.to(o,{{v:32,duration:{yv - ws(16):.3f},ease:"power2.in",onUpdate:()=>{{e.textContent=Math.round(o.v)}}}},{ws(16):.3f});}})();',
       f'tl.fromTo("#y32",{{scale:1}},{{scale:1.1,duration:.1,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{yv:.3f}); tl.fromTo("#y32l",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.25,ease:"v2out",immediateRender:false}},{ws(19) - .05:.3f});'])
for k in range(31): S(ws(16) + (yv - ws(16)) * ((k + 1) / 31) ** (1 / 3), LV.tick(1100 + 18 * k, .04), .11)
S(yv, LV.sub_hit(), .5); tag(m, "t32", "حساب <bdi>CNET</bdi> بمعدل 100 طيّة يوميًا", 66, 1440, ws(11) + .25); hide(m, ["y32", "y32l", "t32"], c[4] - .16); m.use("years_in_a_sunset")
# ---------------------------------------------------------------- S5 the question, in a curtain of sand
rnd = np.random.default_rng(4)
def hiss(d, lo=1800, hi=7500, a=.25, r=.5):
    from scipy.signal import butter, sosfilt
    n = int(d * 48000); x = sosfilt(butter(2, [lo, hi], "band", fs=48000, output="sos"), rnd.normal(0, 1, n)); e = np.minimum(1, np.arange(n) / (a * 48000)) * np.minimum(1, np.arange(n)[::-1] / (r * 48000)); x = x * e; return x / max(1e-9, np.abs(x).max()) * .5
S(c[4] + .1, hiss(c[6] - c[4] - .1, a=.6, r=.3), .24); S(c[4] + .12, SX.power_down(.7, 170, 40), .30); m.use("sand_curtain")
# ---------------------------------------------------------------- S6 the handful
m.add('<div id="dirt" class="kf" style="left:0;width:1080px;text-align:center;top:1080px;font-size:330px;color:var(--a);opacity:0;text-shadow:0 10px 60px rgba(0,0,0,.95),0 0 80px rgba(255,162,74,.35)">تراب</div><div id="dirt0" class="rb" style="right:120px;top:950px;font-size:88px;font-weight:800;opacity:0">حفنة</div>',
      [f'tl.fromTo("#dirt0",{{opacity:0}},{{opacity:1,duration:.16,immediateRender:false}},{ws(26):.3f}); tl.fromTo("#dirt",{{opacity:0,scale:1.45}},{{opacity:1,scale:1,duration:.2,ease:"power3.in",immediateRender:false}},{ws(27) - .14:.3f});'])
S(ws(27) + .04, LV.sub_hit(), 1.0); tag(m, "tJr", "اختبار <bdi>JerryRigEverything</bdi> · <bdi dir=ltr>10/2026</bdi>", 66, 1440, c[5] + .3); hide(m, ["dirt", "dirt0"], c[6] - .16); hide(m, ["tJr"], c[7] - .16); m.use("handful_slam")
# ---------------------------------------------------------------- S7 it stops short
tj = c[6] + .49                                                          # frame where the model stops
S(c[6], LV.whoosh(.45, .4), .35); S(tj, SX.shutter(), .8); S(tj, LV.sub_hit(), .5)
for k in range(5): S(tj + .05 + .09 * k, LV.tick(230 + 20 * k, .05), .20 - .03 * k)
m.add('<div id="gap" class="kf" style="left:0;width:1080px;text-align:center;top:1190px;font-size:180px;opacity:0;font-family:Rubik;text-shadow:0 10px 50px rgba(0,0,0,.9)">لا يُغلق</div>',
      f'tl.fromTo("#gap",{{opacity:0,x:30}},{{opacity:1,x:0,duration:.18,ease:"v2snap",immediateRender:false}},{ws(31) - .05:.3f});')
hide(m, ["gap"], c[7] - .16); m.use("hinge_jam")
# ---------------------------------------------------------------- S8-S9 the Gulf
shade(8, "linear-gradient(180deg,rgba(20,10,2,.82) 0%,rgba(20,10,2,.70) 28%,rgba(20,10,2,0) 44%)", c[7], c[8])
shade(9, "linear-gradient(180deg,rgba(18,6,0,.86) 0%,rgba(18,6,0,.74) 28%,rgba(18,6,0,0) 46%)", c[8], c[9])
S(c[7], hiss(c[9] - c[7], 300, 2400, .3, .5), .20); S(ws(33), LV.sub_hit(), .45)
S(ws(41), LV.tick(700), .12); tag(m, "tIf", "الغبار يصل إلى المفصل · اختبار <bdi>iFixit</bdi>", 66, 1440, c[8] + .3); hide(m, ["tIf"], c[9] - .16); m.use("backlit_grains")
# ---------------------------------------------------------------- S10 written in sand
m.add('<svg width="0" height="0" style="position:absolute"><filter id="grit" x="-20%" y="-20%" width="140%" height="160%"><feTurbulence id="gt" type="fractalNoise" baseFrequency="1.1" numOctaves="2" seed="3" result="n"/><feDisplacementMap id="gd" in="SourceGraphic" in2="n" scale="0" xChannelSelector="R" yChannelSelector="G"/></filter></svg>'
      '<div id="rml" class="kf" style="left:0;width:1080px;text-align:center;top:1080px;font-size:300px;font-family:Rubik;color:var(--a);opacity:0;filter:url(#grit);text-shadow:0 10px 60px rgba(0,0,0,.95)">الرمل</div>',
      [f'tl.fromTo("#rml",{{opacity:0,y:-60}},{{opacity:1,y:0,duration:.22,ease:"power3.in",immediateRender:false}},{ws(43) - .12:.3f}); tl.fromTo("#gd",{{attr:{{scale:90}}}},{{attr:{{scale:0}},duration:.42,ease:"power2.out",immediateRender:false}},{ws(43) - .12:.3f});',
       f'tl.to("#gd",{{attr:{{scale:150}},duration:.5,ease:"power2.in"}},{m.T - .55:.3f}); tl.to("#rml",{{y:90,opacity:0,duration:.5,ease:"power2.in"}},{m.T - .5:.3f});'])
S(ws(43) + .02, LV.sub_hit(), 1.0); S(c[9], hiss(m.T - c[9], a=.2, r=.2), .15); S(m.T - .3, LV.riser(.3, 200, 900), .10); m.use("word_of_sand")

BR = []
for k, a, b, name, par, d in ((2, "show3d", "dubai", "CrossZoom", {"strength": .32}, .4), (6, "hand", "jam3d", "WhipPan", {"direction": [0, 1], "blur": .55}, .4), (9, "dune", "end", "CrossZoom", {"strength": .3}, .4)):
    if os.environ.get("BRIDGES", "1") == "1": LV.gl_bridge(f"{A}/{a}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{b}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
S(c[2] - .3, LV.whoosh(.5, .45), .3); S(c[9] - .3, LV.whoosh(.5, .45), .18)
m.punch = {"sHand": (ws(27) + .04, 1.12), "sJam": (tj, 1.08), "sEnd": (ws(43) + .02, 1.10)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r21")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.46, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
