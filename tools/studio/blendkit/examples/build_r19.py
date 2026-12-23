"""R19 «أول ماك باللمس... ست لمسات في اليوم» — first MacBook review (Look v3 = Look v2 + blendkit hero shots, diegetic numbers,
event-locked sound). Claims: claims.md. 9 shots, 74% real licensed footage, 2 self-made 3D shots (labelled «نموذج توضيحي»).
Honesty: no hands-on wording; reviewers and labs are named in the voice; every number carries its source tag."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX
from motionkit import Reel, hide, tag

m = Reel("R19", n_tokens=52); ws = m.ws
STAGE = os.environ.get("STAGE", "")
A = f"{m.HF}/assets"; BK = "/home/claude/hf/bk"; ST = f"{m.R}/stock"
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]


def score():
    """library track shaped to the story: closed (low-passed) before the reveal, open on the layers, silence before the verdict"""
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read("/home/claude/reel1/music_lib/r11_m0.wav"); x = x[int(0.20 * sr):][: int((m.T + .1) * sr)]
    t = np.arange(len(x)) / sr; lp = sosfiltfilt(butter(3, 420, "low", fs=sr, output="sos"), x, axis=0)
    def ramp(a, b): return np.clip((t - a) / max(b - a, 1e-3), 0, 1)
    op = np.clip(ramp(0, .02) - ramp(2.35, 2.6) + ramp(ws(18) - .1, ws(18) + .1) - ramp(ws(28) - .1, ws(28) + .1) + ramp(ws(44) - .02, ws(44) + .02), 0, 1)
    g = 1 - ramp(ws(43) + .42, ws(43) + .55) * (1 - ramp(ws(44) - .02, ws(44)))          # the breath before «خذها»
    g *= 1 - ramp(ws(49) + .45, ws(49) + .6) * (1 - ramp(ws(51) + .05, ws(51) + .3))          # and before the last line
    y = (x * op[:, None] + lp * 1.25 * (1 - op)[:, None]) * g[:, None]
    os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", y, sr)


if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"):
    score()
m.music(f"{m.R}/music/score.wav")
m.shots([("sOpen", "open3d.mp4"), ("sPad", "pad.mp4"), ("sPrice", "price.mp4"), ("sLay", "layers3d.mp4"), ("sFace", "face.mp4"),
         ("sNight", "night.mp4"), ("sPlug", "plug.mp4"), ("sColor", "color.mp4"), ("sPad2", "pad2.mp4")], cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(9)])


def from_frames(name, folder, skip, src_fps, out_dur, rev=False):
    import glob, interp
    if len(glob.glob(f"{BK}/{folder}/f_*.jpg")) < 18:                 # frames still rendering: a stand-in so the other shots can be checked
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x101014:s=1080x1920:r=30:d={out_dur:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"{ST}/{name}.mov"], check=True); return
    interp.make(f"{BK}/{folder}/f_", src_fps, f"{ST}/{name}.mov", out_dur, reverse=rev, skip=skip)


if STAGE == "prep":
    from_frames("open3d", "r19_open2", 7, 15, L(0) + .35); from_frames("layers3d", "r19_display2", 0, 15, L(3) + .35)
    jobs = [("open3d", "open3d", 0, L(0) + .3, -1, 1), ("pad", "touch1", 0, L(1) + .3, -1, 1), ("price", "price", .55, L(2) + .3, -1, 1),
            ("layers3d", "layers3d", 0, L(3) + .3, -1, 1), ("face", "face", 9.0, L(4) + .3, .52, 1), ("night", "night", 1.0, L(5) + .3, .30, 1),
            ("plug", "plug", 4.6, L(6) + .3, -1, 1), ("color", "color", 3.0, L(7) + .3, -1, 1), ("pad2", "touch2", 0, L(8) + .15, -1, 1)]
    mk.prep_clips(jobs, ST, A)
    LV.grade_clips(A, ["pad", "price", "face", "night", "plug", "color", "pad2"], "/home/claude/reel1/studio_rnd/work/hald_v2.png")
    LV.grade_clips(A, ["open3d", "layers3d"], "/home/claude/reel1/studio_rnd/work/hald_v2.png", halation=.22, grain=5, vignette=False)
m.palette("warm, energetic, premium"); print("palette", m.PAL["palette"], m.A, m.AL)
m.A, m.AS, m.ar = "#ff8a4a", "#ffc3a0", "255,138,74"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]; m.TOK[31] = m.TOK[31].replace('...', '').replace('…', ''); tok = lambda i: re.sub("[\u064B-\u0652]", "", m.TOK[i]).rstrip(".،…؟")
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig, g, pan)

# ---------------------------------------------------------------- S1 hook: the lid opens, the first touch Mac
hh, hj = LV.headline("h0", [([("أول", 0.12), ("ماك", ws(1))], 112), ([("باللمس", ws(3))], 230)], y=372, accent={"باللمس"}, t_out=c[1] - .42)
m.add(html=hh, js=hj, css='#h0w2{font-family:"Rubik",sans-serif !important;font-weight:900}'); m.add(js=f'tl.to("#h0",{{opacity:0,duration:0.12}},{c[1] - .2:.3f});')
S(0.0, SX.light_on(1.6, 98), .42); S(0.0, LV.whoosh(.9, .35), .42); S(ws(3), LV.sub_hit(), .55); S(ws(3), SX.touch(), .5)
# ripple of light where a finger would land
m.add('<div id="rp1" class="rp" style="left:640px;top:900px"></div><div id="rp2" class="rp" style="left:640px;top:900px"></div>',
      [f'tl.fromTo("#rp{k}",{{scale:.2,opacity:.95}},{{scale:{s},opacity:0,duration:.85,ease:"power2.out",immediateRender:false}},{ws(3) + d:.3f});' for k, s, d in ((1, 3.2, 0), (2, 2.1, .12))],
      '.rp{position:absolute;width:150px;height:150px;margin:-75px;border-radius:50%;border:5px solid var(--a);box-shadow:0 0 40px rgba(255,138,74,.8),inset 0 0 30px rgba(255,138,74,.5);opacity:0}')

# ---------------------------------------------------------------- captions: short, never repeating a number that is already on screen
LV.captions_v2(m, y_top=380, y_lo=1130, G=[(4, 7, "hl:7"), (8, 12, "hl:9,10"), (13, 14, ""), (18, 20, "hl:20"), (21, 27, ""), (28, 31, "hl:31"), (32, 37, "hl:33"),
                                (41, 43, "lo"), (45, 48, "hl:48"), (49, 49, ""), (50, 51, "hl:51")])
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:40px;max-width:900px;white-space:normal;line-height:1.3}'
          ' div.v2h .ln{padding-top:.34em} div.v2h{right:116px !important} div.v2c{font-size:74px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap}'
          ' bdi{unicode-bidi:isolate} .rb{direction:rtl;position:absolute;font-family:"Rubik";font-weight:500;color:rgba(244,241,234,.92);white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.8)}')
for i, (txt, spans) in enumerate((("لقطة توضيحية", [(c[1] + .05, c[2])]), ("لقطة توضيحية · مراجعة من مصادر موثّقة", [(c[8], m.T)]), ("مراجعة من مصادر موثّقة", [(c[2], c[3]), (c[4], c[8])]), ("نموذج توضيحي ثلاثي الأبعاد", [(.35, c[1]), (c[3], c[4])]))):   # one disclosure slot
    m.add(f'<div id="ds{i}" class="tag" style="left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])

# ---------------------------------------------------------------- S2 six touches, one tick each
TIP = json.load(open(f"{m.R}/tips.json"))
t6 = [ws(8) - .05 + i * .235 for i in range(6)]
m.add('<div id="six" class="kf" style="left:96px;top:520px;font-size:400px;opacity:0;text-shadow:0 0 70px rgba(255,138,74,.55),0 10px 40px rgba(0,0,0,.6)">'
      + "".join(f'<span id="n{i}" style="position:absolute;left:0;top:0;opacity:0;{"color:var(--a)" if i == 6 else ""}">{i}</span>' for i in range(1, 7)) + "</div>"
      '<div id="tr" class="rp" style="left:0;top:0;width:150px;height:60px;margin:-30px -75px"></div>', ['tl.set("#six",{opacity:1},%.3f);' % (t6[0] - .01)])
for i, t in enumerate(t6, 1):
    m.add(js=[f'tl.set("#n{i}",{{opacity:1}},{t:.3f});', f'tl.fromTo("#n{i}",{{y:46,scale:.9}},{{y:0,scale:1,duration:.16,ease:"v2snap",immediateRender:false}},{t:.3f});']
             + ([f'tl.set("#n{i - 1}",{{opacity:0}},{t:.3f});'] if i > 1 else [])
             + [f'tl.fromTo("#tr",{{x:{TIP[i - 1][0]},y:{TIP[i - 1][1]},scale:.35,opacity:1}},{{scale:1.9,opacity:0,duration:.23,ease:"power2.out",immediateRender:false}},{t:.3f});'])
    S(t, SX.touch(), .85 if i < 6 else 1.1); S(t, LV.tick(1700 + 160 * i), .16)
tag(m, "tVerge", "David Pierce · The Verge · 5/11/2026", 66, 1440, ws(5), ltr=True)
hide(m, ["six", "tVerge"], c[2] - .12); m.use("count_ticks")

# ---------------------------------------------------------------- S3 the price lives in the laptop's own screen
S(c[2] - .05, SX.light_on(1.1, 82), .4); S(c[2] + 1.0, LV.sub_hit(), .8); S(c[2] + 1.0, LV.whoosh(.35, .2), .25)
tag(m, "tPr", "Apple US قبل الضريبة · اللابتوب للتوضيح", 66, 1424, c[2] + 1.15)
hide(m, ["tPr"], c[3] - .12); m.use("diegetic_price")

# ---------------------------------------------------------------- S4 the layers
k0 = c[3]
lay = [["زجاج", 905, 735], ["شبكة اللمس", 925, 890], ["OLED", 940, 1029], ["الهيكل", 950, 1168]]      # left corner of each layer, closed -> open (measured on the frames)
for i, (nm, y0, y1) in enumerate(lay):
    t = k0 + 1.25 + i * .24; col = "var(--a)" if i == 1 else "rgba(244,241,234,.95)"
    m.add(f'<div id="ly{i}" class="rb" style="left:66px;top:{y1}px;font-size:36px;line-height:1;padding:11px 18px 11px 16px;border-radius:30px;background:rgba(10,9,11,.78);border:2px solid {col};color:{col};opacity:0;direction:rtl">{nm}</div>',
          f'tl.fromTo("#ly{i}",{{y:{y0 - y1}}},{{y:0,duration:3.0,ease:"sine.inOut",immediateRender:false}},{k0:.3f}); tl.fromTo("#ly{i}",{{opacity:0}},{{opacity:1,duration:.25,immediateRender:false}},{t:.3f});')
    S(t - .1, SX.glass((880, 1108, 1318, 1480)[i], 1.2), .24, (-.3, .3, -.2, .2)[i])
S(k0 - .1, LV.whoosh(.9, .5), .5); S(k0, SX.light_on(2.2, 73), .4)
m.add('<div id="nit" class="kf" style="left:0;width:1080px;text-align:center;top:1240px;font-size:210px;direction:ltr;opacity:0;text-shadow:0 0 80px rgba(255,255,255,.65),0 0 24px rgba(255,255,255,.5)"><span id="nitv">1,980</span></div>',
      [f'tl.fromTo("#nit",{{opacity:0,scale:.86}},{{opacity:1,scale:1,duration:.4,ease:"v2snap",immediateRender:false}},{ws(21):.3f});',
       f'(function(){{const o={{v:560}},e=document.getElementById("nitv");tl.to(o,{{v:1980,duration:.9,ease:"power3.out",onUpdate:()=>{{e.textContent=Math.round(o.v).toLocaleString("en-US")}}}},{ws(21):.3f});}})();'])
S(ws(21), LV.riser(.9, 300, 1800), .22); S(ws(21) + .85, LV.sub_hit(), .6)
tag(m, "tNit", "قياس Tom's Guide · nits · HDR", 66, 1440, ws(21) + .3)
hide(m, [f"ly{i}" for i in range(4)] + ["nit", "tNit"], c[4] - .12); m.use("layer_pins")
# ---------------------------------------------------------------- S6 same everyday brightness: two lamps that light up equally
S(c[4] - .02, LV.sub_hit(), .3)
for i, (x, nm, pr, v, t) in enumerate(((590, "باللمس", "2,899$", "558", ws(32)), (110, "ماك M6", "1,999$", "571", ws(34)))):
    m.add(f'<div id="lamp{i}" class="lamp" style="left:{x}px"><b>{v}</b><i>nits</i></div><div id="lt{i}" class="rb" style="left:{x}px;width:380px;text-align:center;top:1282px;font-size:44px;opacity:0;line-height:1.35">{nm}<br><span style="font-family:Kufam;font-weight:900;font-size:54px;direction:ltr;display:inline-block">{pr}</span></div>',
          [f'tl.fromTo("#lamp{i}",{{opacity:0}},{{opacity:1,duration:.05,immediateRender:false}},{t:.3f}); tl.to("#lamp{i}",{{opacity:.35,duration:.05}},{t + .07:.3f}); tl.to("#lamp{i}",{{opacity:1,duration:.12}},{t + .14:.3f});',
           f'tl.fromTo("#lt{i}",{{opacity:0,y:18}},{{opacity:1,y:0,duration:.25,ease:"v2out",immediateRender:false}},{t + .15:.3f});'])
    S(t, SX.light_on(.9, 118 if i else 110), .55, .4 if not i else -.4); S(t + .07, LV.tick(3200), .2)
m.add('<div id="eq" class="kf" style="left:480px;width:120px;text-align:center;top:1010px;font-size:150px;color:var(--a);opacity:0">≈</div>', f'tl.fromTo("#eq",{{opacity:0,scale:.4}},{{opacity:1,scale:1,duration:.3,ease:"v2snap",immediateRender:false}},{ws(35):.3f});',
      '.lamp{position:absolute;top:890px;width:380px;height:370px;border-radius:44px;background:radial-gradient(circle at 50% 45%,#fff 0%,#fff4e6 55%,#ffd9b0 100%);box-shadow:0 0 120px 26px rgba(255,226,190,.55);opacity:0;color:#15100c;text-align:center;font-family:Kufam;font-weight:900}'
      '.lamp b{display:block;font-size:150px;line-height:1;margin-top:92px}.lamp i{font:500 40px Rubik;font-style:normal}')
S(ws(35), LV.pop(), .4)
tag(m, "tSdr", "سطوع الاستخدام اليومي <bdi>SDR</bdi> · <bdi dir=ltr>Tom's Guide</bdi>", 66, 1424, ws(32) + .3)
hide(m, ["lamp0", "lamp1", "lt0", "lt1", "eq", "tSdr", "v2c6"], c[6] - .12); m.use("twin_lamps")

# ---------------------------------------------------------------- S7 battery: two hours missing
bx, bw = 100, 860
m.add(f'<div id="shb" style="position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;background:linear-gradient(180deg,rgba(6,5,6,.88) 0%,rgba(6,5,6,.80) 44%,rgba(6,5,6,0) 62%)"></div>', f'tl.set("#shb",{{opacity:1}},{c[6]:.3f}); tl.set("#shb",{{opacity:0}},{c[7]:.3f});')
for i, (nm, tt, fr, col) in enumerate((("ماك M6", "19:05", 1.0, "rgba(244,241,234,.92)"), ("ماك اللمس", "16:56", 1016 / 1145, "var(--a)"))):
    y = 400 + i * 150
    m.add(f'<div id="bt{i}" style="position:absolute;left:{bx}px;top:{y}px;width:{bw}px;height:118px;border-radius:30px;border:4px solid rgba(244,241,234,.55);background:rgba(8,8,10,.55);opacity:0;overflow:hidden">'
          f'<div id="bf{i}" style="position:absolute;right:0;top:0;height:100%;width:100%;transform-origin:100% 50%;background:{col}"></div>'
          f'<div class="kf" style="left:134px;top:26px;font-size:66px;color:#15100c;direction:ltr">{tt}</div><div class="kf" style="right:34px;top:34px;font-size:50px;color:#15100c;direction:rtl">{nm}</div></div>',
          [f'tl.fromTo("#bt{i}",{{opacity:0,y:24}},{{opacity:1,y:0,duration:.25,ease:"v2out",immediateRender:false}},{c[6] + .05 + .12 * i:.3f});',
           f'tl.fromTo("#bf{i}",{{scaleX:1}},{{scaleX:{fr:.4f},duration:.7,ease:"power2.inOut",immediateRender:false}},{ws(39) - .1:.3f});'])
m.add('<div id="two" class="kf" style="left:0;width:1080px;text-align:center;top:720px;font-size:118px;color:var(--a);opacity:0;text-shadow:0 8px 40px rgba(0,0,0,.85)">أقصر بساعتين</div>',
      f'tl.fromTo("#two",{{opacity:0,yPercent:40}},{{opacity:1,yPercent:0,duration:.35,ease:"v2snap",immediateRender:false}},{ws(39):.3f});')
S(ws(39) - .1, SX.power_down(.9, 240, 48), .6); S(ws(40), LV.sub_hit(), .5)
tag(m, "tBat", "تصفّح Wi-Fi عند <bdi dir=ltr>150 nits</bdi> · <bdi dir=ltr>Tom's Guide</bdi>", 66, 1424, c[6] + .2)
hide(m, ["bt0", "bt1", "two", "tBat"], c[7] - .12); m.use("battery_pair")

# ---------------------------------------------------------------- S8 verdict 1
m.add('<div id="take" class="kf" style="left:0;width:1080px;text-align:center;top:1070px;font-size:272px;color:var(--a);opacity:0;text-shadow:0 10px 60px rgba(0,0,0,.9),0 0 80px rgba(255,138,74,.5)">خذها</div>',
      f'tl.fromTo("#take",{{opacity:0,scale:1.5}},{{opacity:1,scale:1,duration:.22,ease:"power3.in",immediateRender:false}},{ws(44) - .16:.3f}); tl.to("#take",{{scale:1.05,duration:.6,ease:"none"}},{ws(44) + .08:.3f});')
S(ws(42), SX.shutter(), .35); S(ws(44) - .02, LV.sub_hit(), 1.0); hide(m, ["v2c7"], ws(44) - .3); hide(m, ["take"], c[8] - .1); m.use("verdict_slam")
# ---------------------------------------------------------------- S9 verdict 2, loops into the opening lid
m.add('<div id="save" class="kf" style="left:96px;top:540px;font-size:240px;direction:ltr;opacity:0;text-shadow:0 0 60px rgba(255,138,74,.5),0 10px 40px rgba(0,0,0,.7)">900$</div>'
      '<div id="save2" class="rb" style="left:104px;top:795px;font-size:44px;opacity:0">عن ماك <bdi>M6</bdi>: الشاشة ومعالج <bdi>M5 Pro</bdi></div>',
      [f'tl.fromTo("#save",{{opacity:0,x:-40}},{{opacity:1,x:0,duration:.3,ease:"v2out",immediateRender:false}},{ws(47):.3f});', f'tl.fromTo("#save2",{{opacity:0}},{{opacity:1,duration:.3,immediateRender:false}},{ws(48):.3f});'])
S(ws(47), LV.pop(300, 700), .4); S(ws(51) + .30, SX.power_down(1.0, 230, 45), .38); tag(m, "t900", "أسعار <bdi dir=ltr>Apple US</bdi> قبل الضريبة", 66, 1440, ws(47) + .3); hide(m, ["save", "save2", "t900"], ws(49) - .05)

BR = []; d = .5
for k, a, b, name, par in ((4, "layers3d", "face", "CrossZoom", {"strength": .35}), (6, "night", "plug", "WhipPan", {"direction": [1, 0], "blur": .55})):
    if os.environ.get("BRIDGES", "1") == "1":
        LV.gl_bridge(f"{A}/{a}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{b}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    S(c[k] - d / 2 - .22, LV.whoosh(.6, .45), .3); BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
m.punch = {"sColor": (ws(44), 1.12), "sPlug": (ws(39), 1.08)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r19")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.46, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
