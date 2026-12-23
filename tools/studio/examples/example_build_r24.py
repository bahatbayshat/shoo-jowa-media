"""R24 «فولد 8 أم آيفون ديو؟» — four rounds on one balance, two points each. Look v3, claims: claims.md. 8 shots.
Left pan and cyan = Galaxy Z Fold8, right pan and coral = iPhone Duo, everywhere. Signature moves: a balance with real motion (heavier phone sinks), a sky that runs from
sunset to night while two clocks count the browsing hours, the first digit of the IP rating, points that fall into the pans and level the beam."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX
from motionkit import Reel, hide, tag

m = Reel("R24", n_tokens=42, tail=.55); ws, we = m.ws, m.we
STAGE = os.environ.get("STAGE", ""); A = f"{m.HF}/assets"; ST = f"{m.R}/stock"
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]; ACC = "#f2cd92"; CY, CO = "#6fc8ff", "#ff8a6a"; XL, XR = 275, 805


def score():
    """library track r07_m3: half closed until the balance settles, steps back under every verdict, stops before the tie, opens for the choice"""
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read("/home/claude/reel1/music_lib/r07_m3.wav"); x = np.stack([x, x], 1) if x.ndim == 1 else x
    x = x[: int((m.T + .1) * sr)]; t = np.arange(len(x)) / sr
    def ramp(a, b): return np.clip((t - a) / max(b - a, 1e-3), 0, 1)
    lp = sosfiltfilt(butter(3, 420, "low", fs=sr, output="sos"), x, axis=0); op = .25 + .75 * ramp(ws(9) - .1, ws(9))
    for a in (9, 15, 22, 27): op -= .55 * ramp(ws(a) - .06, ws(a)) * (1 - ramp(ws(a + 2), ws(a + 2) + .12))                                      # each question closes the music, each verdict opens it
    op = np.clip(op - ramp(ws(33) - .05, ws(33)) + ramp(ws(36) - .02, ws(36) + .05), 0, 1); y = x * op[:, None] + lp * 1.2 * (1 - op)[:, None]
    g = 1 - .97 * ramp(ws(33) - .10, ws(33) - .02) * (1 - ramp(ws(36) - .06, ws(36)))
    os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", y * g[:, None], sr)


if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"): score()
m.music(f"{m.R}/music/score.wav")
SH = [("sBal", "bal_a.mp4"), ("sEgg", "egg.mp4"), ("sSky", "sky.mp4"), ("sSand", "sand.mp4"), ("sPay", "pay.mp4"), ("sTie", "bal_b.mp4"), ("sWalk", "walk.mp4"), ("sNight", "night.mp4")]
m.shots(SH, cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(8)])
TIP = ws(10) - .12; PT = [ws(33) - .02, ws(33) + .28, ws(34) - .02, ws(34) + .28]                 # the weighing; four points land .24 s after these times
if STAGE == "prep":
    a = {"name": "bal_a", "dur": L(0) + .35, "start": 9.5, "vel": -30, "w": 4.4, "zeta": .16, "target": [[0, 0], [ws(6) - .1, -3.2], [ws(8) - .05, 0], [TIP, 10.5]], "push": .0, "cam": [[0, 1.30, 430, 850], [.95, 1.62, 296, 838], [ws(3) - .10, 1.74, 284, 838], [ws(3) + .20, 1.74, 796, 842], [ws(6) - .22, 1.62, 790, 838], [ws(6) + .30, 1.0, 540, 880], [9, 1.0, 540, 880]],
         "gl": [[0, 1.12], [ws(3) - .05, 1.12], [ws(3) + .15, .45], [ws(6) - .1, .45], [ws(6) + .1, 1], [9, 1]], "gr": [[0, .85], [.75, .45], [ws(3) - .05, .45], [ws(3) + .15, 1.15], [ws(6) - .1, 1.15], [ws(6) + .1, 1], [9, 1]]}
    b = {"name": "bal_b", "dur": L(5) + .35, "start": 0, "vel": 0, "w": 7.4, "zeta": .42, "target": [[0, 0], [PT[0] + .24 - c[5], -5], [PT[1] + .24 - c[5], -10], [PT[2] + .24 - c[5], -5], [PT[3] + .24 - c[5], 0]], "kick": 26, "push": .04,
         "pts": [[PT[0] - c[5], -1, -.34], [PT[1] - c[5], -1, .34], [PT[2] - c[5], 1, -.34], [PT[3] - c[5], 1, .34]], "gl": [[0, .8], [9, .8]], "gr": [[0, .8], [9, .8]]}
    json.dump([a, b], open(f"{m.R}/bal_cfg.json", "w")); subprocess.run([sys.executable, f"{m.R}/make_balance.py", f"{m.R}/bal_cfg.json"], check=True)
    if not os.path.exists(f"{ST}/egg2.mov"): subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "4.3", "-t", "3.2", "-i", f"{ST}/egg.mov", "-vf", "crop=1215:2160:0:1500,scale=1080:1920:flags=lanczos", "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", f"{ST}/egg2.mov"], check=True)
    if not os.path.exists(f"{ST}/pay2.mov"): subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.75", "-t", "4.4", "-i", f"{ST}/pay3.mov", "-vf", "crop=1012:1800:1230:330,scale=1080:1920:flags=lanczos", "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", f"{ST}/pay2.mov"], check=True)
    jobs = [("bal_a", "bal_a", 0, L(0) + .3, -1, 1), ("egg", "egg2", .1, L(1) + .3, -1, 1), ("sky", "daynight", 1.0, 15.5, -1, (L(2) + .3) / 15.5), ("sand", "sand", 2.0, L(3) + .3, .5, 1), ("pay", "pay2", .1, L(4) + .3, -1, 1),
            ("bal_b", "bal_b", 0, L(5) + .3, -1, 1), ("walk", "walk", 2.7, L(6) + .3, -1, 1), ("night", "nightcity", .4, L(7) + .12, .40, 1)]
    mk.prep_clips(jobs, ST, A); H = "/home/claude/reel1/studio_rnd/work/hald_v2.png"
    LV.grade_clips(A, ["egg", "sky", "sand", "pay", "walk", "night"], H); LV.grade_clips(A, ["bal_a", "bal_b"], H, halation=.14, grain=4, vignette=False)
m.palette("premium, warm, playful"); m.A, m.AS, m.ar = ACC, "#fae6c4", "242,205,146"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]
for i, w in {8: "الميزان", 36: "جيب", 37: "خفيف؟", 39: "يوم", 40: "طويل؟"}.items(): m.TOK[i] = w
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig if np.ndim(sig) == 2 else np.stack([sig, sig], 1), g, pan)
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:36px;max-width:900px;white-space:nowrap;line-height:1.3}'
          ' div.v2h .ln{padding-top:.24em;padding-bottom:.42em;margin-bottom:-.44em;line-height:1.08} div.v2h{right:116px !important} div.v2c{font-size:84px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums} bdi{unicode-bidi:isolate} div.v2c .k{font-family:"Rubik",sans-serif !important;font-weight:700 !important}'
          ' .rb{position:absolute;direction:rtl;font-family:"Rubik";font-weight:500;color:#f4f1ea;white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.85)}'
          ' .rd{position:absolute;right:116px;direction:rtl;font-family:"Rubik";font-weight:800;color:#f4f1ea;white-space:nowrap;line-height:1.2;text-shadow:0 3px 8px rgba(0,0,0,.6),0 6px 40px rgba(0,0,0,.8)}'
          ' .shade{position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;z-index:0} .v2c,.v2h{z-index:5} .kf,.rb,.rd,div.tag,#sc{z-index:4}')
DS = 'left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6'
for i, (txt, spans) in enumerate((("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[1], c[5]), (c[6], m.T)]), ("نموذج توضيحي ثلاثي الأبعاد", [(-.03, c[1]), (c[5], c[6])]))):
    m.add(f'<div id="ds{i}" class="tag" style="{DS}">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])
shade = lambda i, css, a, b: m.add(f'<div id="sh{i}" class="shade" style="background:{css}"></div>', f'tl.set("#sh{i}",{{opacity:1}},{max(0, a):.3f}); tl.set("#sh{i}",{{opacity:0}},{b:.3f});')
cen = lambda i, x, w, top, size, txt, cls="kf", css="": f'<div id="{i}" class="{cls}" style="left:{x - w / 2:.0f}px;width:{w}px;text-align:center;top:{top}px;font-size:{size}px;{css}">{txt}</div>'
off = lambda ids, t: m.add(js=f'tl.set("{ids}",{{opacity:0}},{t:.3f});')
fin = lambda ids, t, d=.14, y=14: m.add(js=f'tl.fromTo("{ids}",{{opacity:0,y:{y}}},{{opacity:1,y:0,duration:{d},ease:"v2out",immediateRender:false}},{t:.3f});')
punch = lambda ids, t: m.add(js=f'tl.fromTo("{ids}",{{opacity:0,scale:1.32}},{{opacity:1,scale:1,duration:.18,ease:"power3.in",immediateRender:false}},{t - .1:.3f});')
DK = lambda a, b, d, e: f"linear-gradient(180deg,rgba(7,6,10,{a}) 0%,rgba(7,6,10,{b}) 26%,rgba(7,6,10,0) 41%,rgba(7,6,10,0) 46%,rgba(7,6,10,{d}) 59%,rgba(7,6,10,{e}) 100%)"

# ---------------------------------------------------------------- the score: four rings, one per round, filled with the winner's colour
m.add('<svg id="sc" style="position:absolute;left:744px;top:304px;opacity:0" width="222" height="48" viewBox="0 0 222 48" overflow="visible">' + ''.join(f'<circle cx="{198 - 58 * k}" cy="24" r="15" fill="rgba(8,7,12,.55)" stroke="#f4f1ea" stroke-opacity=".75" stroke-width="3"/><circle id="p{k}" cx="{198 - 58 * k}" cy="24" r="15" fill="{(CY, CO, CO, CY)[k]}" opacity="0"/>' for k in range(4)) + '</svg>',
      f'tl.set("#sc",{{opacity:1}},{ws(9) - .05:.3f}); tl.set("#sc",{{opacity:0}},{c[5]:.3f});')


def round_(k, q, verdict, t_q, t_v, t_end, col, size=104):
    """the question, then the verdict in the winner's colour at the same place, and one ring of the score"""
    m.add(f'<div id="q{k}" class="rd" style="top:380px;font-size:112px;opacity:0">{q}</div><div id="v{k}" class="rd" style="top:384px;font-size:{size}px;color:{col};opacity:0">{verdict}</div>')
    m.add(js=f'tl.fromTo("#q{k}",{{opacity:0,x:46}},{{opacity:1,x:0,duration:.16,ease:"v2out",immediateRender:false}},{t_q - .04:.3f}); tl.set("#q{k}",{{opacity:0}},{t_v - .06:.3f});'); punch(f"#v{k}", t_v + .04); off(f"#v{k}", t_end)
    m.add(js=f'tl.fromTo("#p{k}",{{opacity:0,attr:{{r:30}}}},{{opacity:1,attr:{{r:15}},duration:.22,ease:"power3.in",immediateRender:false}},{t_v + .22:.3f});')
    S(t_q - .03, SX.glass((392, 440, 494, 587)[k], .8), .24, -.2); S(t_v + .10, LV.sub_hit(), .55); S(t_v + .42, SX.glass((784, 880, 988, 1175)[k], .7), .30, .35)


# ---------------------------------------------------------------- S1 the balance
hh, hj = LV.headline("h0", [([("جالاكسي", -.4), ("فولد", ws(1) - .06), ("8", ws(2) - .06)], 90), ([("أم", ws(3) - .06), ("آيفون", ws(4) - .06), ("ديو؟", ws(5) - .06)], 90)], y=352, accent=set(), t_out=None); hj = [q for q in hj.split(chr(10)) if '},-0.400)' not in q]
m.add(html=hh, js=hj, css=f'#h0{{font-family:"Rubik",sans-serif}} #h0 *{{font-family:"Rubik",sans-serif !important;font-weight:800}} #h0w0,#h0w1,#h0w2{{color:{CY}}} #h0w4,#h0w5{{color:{CO}}}'); m.add(js=f'tl.to("#h0",{{opacity:0,duration:.12}},{ws(6) - .10:.3f});')
shade(1, "linear-gradient(180deg,rgba(7,6,10,.5) 0%,rgba(7,6,10,.2) 24%,rgba(7,6,10,0) 32%,rgba(7,6,10,0) 60%,rgba(7,6,10,.5) 70%,rgba(7,6,10,.7) 100%)", 0, c[1])
m.add(js=f'tl.set("#nL,#nR",{{opacity:0}},0); tl.to("#nL,#nR",{{opacity:1,duration:.16}},{ws(6) + .28:.3f});'); m.add(cen("nL", XL, 500, 1256, 46, '<bdi>فولد 8</bdi>', "rb", f"font-weight:700;color:{CY}") + cen("nR", XR, 500, 1256, 46, "آيفون ديو", "rb", f"font-weight:700;color:{CO}")); off("#nL,#nR", c[1] - .02)
for i, (x, v0, col) in enumerate(((XL, 201, CY), (XR, 254, CO))):
    m.add(cen(f"g{i}", x, 500, 1316, 106, f'<span id="gv{i}">{v0}</span><span style="font-family:Rubik;font-weight:700;font-size:.42em;margin-left:.2em">g</span>', css="direction:ltr;opacity:0;text-shadow:0 8px 40px rgba(0,0,0,.9)"),
          f'(function(){{const o={{v:0}},e=document.getElementById("gv{i}");tl.fromTo(o,{{v:0}},{{v:{v0},duration:.28,ease:"power2.out",immediateRender:false,onUpdate:()=>{{e.textContent=Math.round(o.v)}}}},{TIP + .02:.3f})}})();'); fin(f"#g{i}", TIP); off(f"#g{i}", c[1] - .02)
round_(0, "الوزن؟", "سامسونج أخفّ", ws(9), ws(10), c[1] - .02, CY)
tag(m, "t0", "الوزن بالجرام · <bdi>Tom's Guide</bdi>", 66, 1446, ws(9) + .02); off("#t0", c[1] - .02)
S(.02, LV.whoosh(.9, .3), .22); S(TIP, LV.whoosh(.5, .7), .26); S(TIP + .30, SX.glass(262, 1.2), .30, .4); S(TIP + .02, SX.shutter(), .25); S(ws(8) + .02, LV.sub_hit(), .5); m.use("balance_tip")
# ---------------------------------------------------------------- S2 the egg
shade(2, DK(.72, .40, .84, .94), c[1], c[2])
m.add(f'<div id="v0b" class="rd" style="top:384px;font-size:104px;color:{CY};opacity:0">سامسونج أخفّ</div>', f'tl.set("#v0b",{{opacity:1}},{c[1]:.3f});'); off("#v0b", c[2] - .02)
m.add(cen("e1", 540, 1000, 1110, 190, '53<span style="font-family:Rubik;font-weight:700;font-size:.42em;margin-right:.28em"> جرامًا</span>', css="direction:rtl;opacity:0;text-shadow:0 8px 50px rgba(0,0,0,.95)") + cen("e2", 540, 1000, 1330, 54, "تقريبًا وزن بيضة", "rb", "font-weight:700;opacity:0")); punch("#e1", ws(12) + .14); fin("#e2", ws(13) + .1)
tag(m, "t1", "201 مقابل 254 جرامًا · <bdi>Tom's Guide</bdi>", 66, 1446, c[1] + .12); off("#t1,#e1,#e2", c[2] - .02); S(ws(12) + .16, LV.sub_hit(), .5); S(ws(13) + .1, LV.pop(), .25); m.use("egg_weight")
# ---------------------------------------------------------------- S3 the sky clock
shade(3, DK(.62, .34, .82, .92), c[2], c[3]); T0, TS, TE = c[2] + .12, ws(17) + .02, ws(20) + .12; HR = (606, 800)                          # minutes: 10:06 and 13:20
m.add(cen("k0", XL, 500, 1096, 46, '<bdi>فولد 8</bdi>', "rb", f"font-weight:700;color:{CY};opacity:0") + cen("k1", 765, 500, 1096, 46, "آيفون ديو", "rb", f"font-weight:700;color:{CO};opacity:0") + cen("c0", XL, 500, 1160, 140, "0:00", css="opacity:0;text-shadow:0 8px 40px rgba(0,0,0,.95)") + cen("c1", 765, 500, 1160, 140, "0:00", css="opacity:0;text-shadow:0 8px 40px rgba(0,0,0,.95)") + cen("ck", 540, 1000, 1338, 48, "ساعات تصفّح متواصل", "rb", "opacity:0"),
      f'(function(){{const o={{v:0}},f=v=>Math.floor(v/60)+":"+String(Math.floor(v%60)).padStart(2,"0"),a=document.getElementById("c0"),b=document.getElementById("c1"),u=()=>{{a.textContent=f(Math.min(o.v,{HR[0]}));b.textContent=f(o.v)}};'
      f'tl.fromTo(o,{{v:0}},{{v:{HR[0]},duration:{TS - T0:.3f},ease:"power1.inOut",immediateRender:false,onUpdate:u}},{T0:.3f}); tl.to(o,{{v:{HR[1]},duration:{TE - TS:.3f},ease:"power1.inOut",onUpdate:u}},{TS:.3f});}})();')
fin("#k0,#k1,#c0,#c1,#ck", c[2] + .04); m.add(js=f'tl.to("#k0,#c0",{{opacity:.5,duration:.12}},{TS:.3f}); tl.fromTo("#c1",{{scale:1}},{{scale:1.04,duration:.14,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{TE - .06:.3f});'); off("#k0,#k1,#c0,#c1,#ck", c[3] - .02)
round_(1, "البطارية؟", "آيفون أطول", ws(15), ws(16), c[3] - .02, CO); tag(m, "t2", "تصفّح الويب عبر <bdi>5G</bdi> · اختبار <bdi>Tom's Guide</bdi>", 66, 1446, c[2] + .2); off("#t2", c[3] - .02)
S(TS - .02, SX.power_down(.5, 420, 70), .22, -.4); S(TE - .02, SX.glass(1175, .8), .26, .4); m.use("sky_clock")
# ---------------------------------------------------------------- S4 the first digit
shade(4, DK(.80, .58, .86, .95), c[3], c[4])
for i, (x, d, col, nm, cap) in enumerate(((XL, "4", CY, "<bdi>فولد 8</bdi>", "يمنع ما فوق 1 مم"), (XR, "6", CO, "آيفون ديو", "محكم ضد الغبار"))):
    m.add(cen(f"d{i}n", x, 500, 1096, 46, nm, "rb", f"font-weight:700;color:{col};opacity:0") + cen(f"d{i}", x, 520, 1164, 138, f'IP<span id="dg{i}" style="display:inline-block;margin:0 .045em">{d}</span><span style="opacity:.42">8</span>', css="direction:ltr;opacity:0;text-shadow:0 8px 40px rgba(0,0,0,.95)") + cen(f"d{i}c", x, 520, 1338, 46, cap, "rb", "font-weight:700;opacity:0"))
fin("#d0n,#d1n,#d0,#d1", c[3] + .06)
for i, t in ((1, ws(24)), (0, ws(25) + .12)): m.add(js=f'tl.to("#dg{i}",{{color:"{(CY, CO)[i]}",scale:1.14,duration:.16,ease:"power3.out"}},{t:.3f});'); fin(f"#d{i}c", t + .02); S(t, SX.touch(), .4, (-.4, .4)[i])
off("#d0n,#d1n,#d0,#d1,#d0c,#d1c", c[4] - .02); round_(2, "الغبار؟", "آيفون محكم", ws(22), ws(23), c[4] - .02, CO); tag(m, "t3", "أول رقم في <bdi>IP</bdi> للغبار · <bdi>Apple</bdi> و<bdi>Samsung</bdi>", 66, 1446, c[3] + .2); off("#t3", c[4] - .02); m.use("dust_digits")
# ---------------------------------------------------------------- S5 the price gap
shade(5, DK(.70, .46, .84, .94), c[4], c[5])
for i, (x, v, col, nm) in enumerate(((XL, "7,199", CY, "<bdi>فولد 8</bdi>"), (XR, "8,499", CO, "آيفون ديو"))): m.add(cen(f"r{i}n", x, 500, 1096, 46, nm, "rb", f"font-weight:700;color:{col};opacity:0") + cen(f"r{i}", x, 520, 1156, 118, v, css="opacity:0;text-shadow:0 8px 40px rgba(0,0,0,.95)"))
fin("#r0n,#r1n,#r0,#r1", c[4] + .06); m.add(cen("rd", 540, 1000, 1296, 128, '<span style="font-family:Rubik;font-weight:700;font-size:.44em;margin-left:.3em">أقل بـ</span>1,300<span style="font-family:Rubik;font-weight:700;font-size:.44em;margin-right:.3em">درهم</span>', css=f"direction:rtl;color:{CY};opacity:0;text-shadow:0 8px 40px rgba(0,0,0,.95)")); punch("#rd", ws(30) + .12)
off("#r0n,#r1n,#r0,#r1,#rd", c[5] - .16); round_(3, "السعر؟", "سامسونج أرخص", ws(27), ws(28), c[5] - .16, CY); tag(m, "t4", "سعر الإطلاق في الإمارات · <bdi>256GB</bdi> · <bdi>Khaleej Times</bdi>", 66, 1446, c[4] + .2); off("#t4", c[5] - .16); S(ws(30) + .16, LV.sub_hit(), .5); m.use("price_gap")
# ---------------------------------------------------------------- S6 the tie
shade(6, "linear-gradient(180deg,rgba(7,6,10,.4) 0%,rgba(7,6,10,.1) 28%,rgba(7,6,10,0) 34%,rgba(7,6,10,0) 60%,rgba(7,6,10,.5) 72%,rgba(7,6,10,.7) 100%)", c[5], c[6])
m.add(cen("z", 540, 1000, 396, 170, f'<span id="z0" style="color:{CY};opacity:0;display:inline-block">2</span><span id="zc" style="opacity:0;margin:0 .22em">:</span><span id="z1" style="color:{CO};opacity:0;display:inline-block">2</span>', css="direction:ltr;text-shadow:0 8px 50px rgba(0,0,0,.9)") + cen("zL", XL, 500, 1256, 46, '<bdi>فولد 8</bdi>', "rb", f"font-weight:700;color:{CY};opacity:0") + cen("zR", XR, 500, 1256, 46, "آيفون ديو", "rb", f"font-weight:700;color:{CO};opacity:0"), f'tl.set("#zL,#zR",{{opacity:1}},{c[5]:.3f});')
punch("#z0", PT[1] + .32); fin("#zc", ws(34) + .1); punch("#z1", PT[3] + .32); off("#z0,#zc,#z1,#zL,#zR", c[6] - .16)
for k, t in enumerate(PT): S(t + .235, SX.glass((587, 784, 587, 784)[k], 1.0), .24, (-.5, .5)[k // 2]); S(t + .235, LV.sub_hit(), .28)
m.use("points_level")
# ---------------------------------------------------------------- S7-S8 the choice
shade(7, DK(.55, .25, .66, .86), c[6], c[7]); shade(8, DK(.55, .25, .70, .90), c[7], m.T + .1)
for i, (t, w, col, end, tx) in enumerate(((ws(38), "سامسونج", CY, c[7] - .02, "<bdi>فولد 8</bdi>: <bdi>201</bdi> جرام · <bdi>Tom's Guide</bdi>"), (ws(41), "آيفون", CO, m.T + .2, "ديو: <bdi>13:20</bdi> ساعة · <bdi>Tom's Guide</bdi>"))):
    m.add(cen(f"f{i}", 530, 1000, 1156, 190, w, css=f"font-family:Rubik;color:{col};opacity:0;text-shadow:0 10px 60px rgba(0,0,0,.95)")); punch(f"#f{i}", t + .06); off(f"#f{i}", end); tag(m, f"f{i}t", tx, 66, 1446, c[6 + i] + .15); off(f"#f{i}t", end); S(t + .12, LV.sub_hit(), .5); S(t + .25, SX.glass((784, 880)[i], .8), .28)
G = [(6, 8, "hl:8"), (36, 37, ""), (39, 40, "")]; LV.captions_v2(m, y_top=384, G=G)
m.add(js=f'tl.set("#v2c0",{{visibility:"hidden"}},{ws(9) - .08:.3f}); tl.set("#v2c1",{{visibility:"hidden"}},{c[7] - .015:.3f});')
BR = []; names = [f.replace(".mp4", "") for _, f in SH]
for k, name, par, d in ((5, "WhipPan", {"direction": [1, 0], "blur": .5}, .36), (6, "CrossZoom", {"strength": .30}, .36)):
    if os.environ.get("BRIDGES", "1") == "1": LV.gl_bridge(f"{A}/{names[k - 1]}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{names[k]}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
m.punch = {"sEgg": (ws(12) + .24, 1.07), "sPay": (ws(30) + .16, 1.07)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r24")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.42, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
