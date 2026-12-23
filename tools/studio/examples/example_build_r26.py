"""R26 «مايكروسوفت تدفع لك لتترك الماك» — Surface Laptop Ultra against the MacBook Pro, played like a swipe app. Look v3, claims: claims.md. 5 shots.
Hook: the Mac is thrown off and the other laptop slides in under a burst of notes; a deck of three real-footage cards is stamped yes or no and swiped; then who should take the money, and the Mac comes back."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX
from motionkit import Reel, hide, tag

m = Reel("R26", n_tokens=41, tail=.85); ws, we = m.ws, m.we
STAGE = os.environ.get("STAGE", ""); A = f"{m.HF}/assets"; ST = f"{m.R}/stock"; SR = 48000; BK = "/home/claude/hf/bk/r26"
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]; ACC = "#74e39a"; RED = "#ff6257"; BLU = "#8fb4ff"; SIL = "#f4f1ea"
SH = [("sOffer", "offer.mp4"), ("sAsk", "ask.mp4"), ("sDeck", "deck.mp4"), ("sWho", "who.mp4"), ("sEnd", "end.mp4")]
TS = .34


os.makedirs(f"{m.R}/music", exist_ok=True); RAW = f"{m.R}/music/raw.wav"                          # the cuts snap to the plain track's grid; the shaped score replaces it below
if not os.path.exists(RAW): x_, sr_ = sf.read("/home/claude/reel1/music_lib/r07_m0.wav"); sf.write(RAW, x_[int(8.0 * sr_):int((8.0 + m.T + .2) * sr_)], sr_)
m.music(RAW)
m.shots(SH, cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(5)])
TH, W1, W2, TB = ws(7) - .06, ws(17) - TS - .04, ws(23) - TS - .04, ws(36) - .10                 # the Mac is thrown; first and second swipe; the Mac comes back


def cash(dur=.9, n=26, seed=1):
    """a burst of paper: short band-passed flutters"""
    from scipy.signal import butter, sosfilt
    r = np.random.default_rng(seed); y = np.zeros((int(dur * SR), 2)); so = butter(2, (1400, 7800), "band", fs=SR, output="sos")
    for _ in range(n):
        d = r.uniform(.03, .10); k = int(d * SR); e = np.sin(np.pi * np.linspace(0, 1, k)) ** 1.5 * (1 + .8 * np.sign(np.sin(2 * np.pi * r.uniform(24, 46) * np.arange(k) / SR))); s = sosfilt(so, r.standard_normal(k)) * e * r.uniform(.2, 1); i = int(min(r.exponential(dur * .28), dur - d - .01) * SR); p = r.uniform(.15, .85); y[i:i + k, 0] += s * (1 - p); y[i:i + k, 1] += s * p
    return y / (np.abs(y).max() + 1e-9)


def score():
    """library track r07_m0; it stops dead for the question and comes back with the cards"""
    x, sr = sf.read(RAW); x = np.stack([x, x], 1) if x.ndim == 1 else x; x = x[: int((m.T + .1) * sr)]; t = np.arange(len(x)) / sr
    g = np.interp(t, [0, c[1] - .06, c[1], c[2] - .05, c[2], c[3], ws(36) - .1, ws(36), ws(38) - .1, ws(38), m.T], [1, 1, .12, .12, 1.05, 1.05, 1.05, .25, .25, .9, .8]); os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", x * g[:, None], sr)


if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"): score()
m.MUSIC = f"{m.R}/music/score.wav"
if STAGE == "prep":
    cfg = {"laps": [["mac", f"{BK}/mac_A.exr", f"{BK}/mac_S.exr"], ["dark", f"{BK}/dark_A.exr", f"{BK}/dark_S.exr"]],
           "shots": [{"kind": "lap", "name": "offer", "dur": L(0) + .35, "a": "mac", "b": "dark", "t": TH, "rain": True, "bills": ws(4) - .04, "z": [.86, .92], "colA": [150, 175, 255], "colB": [255, 150, 90]},
                     {"kind": "deck", "name": "deck", "dur": L(2) + .35, "enter": .34, "cards": [{"f": "game.mov", "ss": 1.0, "dir": 1, "t": W1 - c[2], "te": ws(12) - c[2], "edge": [154, 227, 116]}, {"f": "road.mov", "ss": 1.2, "lift": .48, "dir": -1, "t": W2 - c[2], "te": ws(18) - c[2], "edge": [87, 98, 255]}, {"f": "glass.mov", "ss": .3, "dir": -1, "t": 99, "te": ws(24) - c[2], "edge": [87, 98, 255]}]},
                     {"kind": "lap", "name": "end", "dur": L(4) + .35, "a": "dark", "b": "mac", "t": TB - c[4], "bills": ws(35) - .04 - c[4], "z": [.87, .93], "colA": [255, 150, 90], "colB": [150, 175, 255]}]}
    if os.environ.get("DECK", "1") == "1": json.dump(cfg, open(f"{m.R}/deck_cfg.json", "w")); subprocess.run([sys.executable, f"{m.R}/make_deck.py", f"{m.R}/deck_cfg.json"], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "8", "-i", f"{ST}/game.mov", "-ss", "0.6", "-i", f"{ST}/code.mov", "-filter_complex", "[0:v]fps=30,scale=1080:1920,crop=1080:956:0:430,eq=gamma=1.35,format=yuv420p,setsar=1[a];[1:v]fps=30,scale=1080:1920,crop=1080:956:0:760,format=yuv420p,setsar=1[b];color=c=black:s=1080x8:r=30,format=yuv420p,setsar=1[k];[a][k][b]vstack=3", "-t", f"{L(3) + .4:.3f}", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", f"{ST}/who.mov"], check=True)
    jobs = [("offer", "offer", 0, L(0) + .3, -1, 1), ("ask", "dev", .4, L(1) + .3, -1, 1), ("deck", "deck", 0, L(2) + .3, -1, 1), ("who", "who", 0, L(3) + .3, -1, 1), ("end", "end", 0, L(4) + .12, -1, 1)]
    mk.prep_clips(jobs, ST, A); H = "/home/claude/reel1/studio_rnd/work/hald_v2.png"
    LV.grade_clips(A, ["ask", "who"], H); LV.grade_clips(A, ["offer", "deck", "end"], H, halation=.18, grain=4, vignette=False)
m.palette("playful, fast, honest"); m.A, m.AS, m.ar = ACC, "#d3f8df", "116,227,154"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig if np.ndim(sig) == 2 else np.stack([sig, sig], 1), g, pan)
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:36px;max-width:900px;white-space:nowrap;line-height:1.3}'
          ' div.v2h .ln{padding-top:.24em;padding-bottom:.42em;margin-bottom:-.44em;line-height:1.08} div.v2h{right:116px !important} div.v2c{font-size:84px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums} bdi{unicode-bidi:isolate} div.v2c .k{font-family:"Rubik",sans-serif !important;font-weight:700 !important}'
          ' .rb{position:absolute;direction:rtl;font-family:"Rubik";font-weight:500;color:#f4f1ea;white-space:nowrap;text-shadow:0 2px 8px rgba(0,0,0,.95),0 0 26px rgba(0,0,0,.9),0 0 44px rgba(0,0,0,.7)}'
          ' .rd{position:absolute;right:116px;direction:rtl;font-family:"Rubik";font-weight:800;color:#f4f1ea;white-space:nowrap;line-height:1.2;text-shadow:0 3px 8px rgba(0,0,0,.6),0 6px 40px rgba(0,0,0,.8)}'
          ' .shade{position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;z-index:0} .v2c,.v2h{z-index:5} .kf,.rb,.rd,div.tag{z-index:4}')
DS = 'left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6'
for i, (txt, spans) in enumerate((("مراجعة من مصادر موثقة · نموذجان تقريبيان ثلاثيا الأبعاد", [(-.03, c[1]), (c[4], m.T)]), ("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[1], c[2]), (c[3], c[4])]), ("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[2], c[3])]))):
    m.add(f'<div id="ds{i}" class="tag" style="{DS if i < 2 else DS.replace(chr(54) * 2 + "px", "116px", 1)}">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])
shade = lambda i, css, a, b: m.add(f'<div id="sh{i}" class="shade" style="background:{css}"></div>', f'tl.set("#sh{i}",{{opacity:1}},{max(0, a):.3f}); tl.set("#sh{i}",{{opacity:0}},{b:.3f});')
cen = lambda i, x, w, top, size, txt, cls="kf", css="": f'<div id="{i}" class="{cls}" style="left:{x - w / 2:.0f}px;width:{w}px;text-align:center;top:{top}px;font-size:{size}px;{css}">{txt}</div>'
off = lambda ids, t: m.add(js=f'tl.set("{ids}",{{opacity:0}},{t:.3f});')
fin = lambda ids, t, d=.14, y=14: m.add(js=f'tl.fromTo("{ids}",{{opacity:0,y:{y}}},{{opacity:1,y:0,duration:{d},ease:"v2out",immediateRender:false}},{t:.3f});')
punch = lambda ids, t: m.add(js=f'tl.fromTo("{ids}",{{opacity:0,scale:1.32}},{{opacity:1,scale:1,duration:.18,ease:"power3.in",immediateRender:false}},{t - .1:.3f});')
DK = lambda a, b, d, e: f"linear-gradient(180deg,rgba(8,7,10,{a}) 0%,rgba(8,7,10,{b}) 26%,rgba(8,7,10,0) 41%,rgba(8,7,10,0) 46%,rgba(8,7,10,{d}) 60%,rgba(8,7,10,{e}) 100%)"


def stamp(i, yes, x, y, t, size=150, par=None):
    """the verdict, stamped"""
    col = ACC if yes else RED; m.add(f'<div id="{i}" style="position:absolute;left:{x}px;top:{y}px;direction:rtl;font-family:Rubik;font-weight:900;font-size:{size}px;line-height:1.12;color:{col};border:{size * .07:.0f}px solid {col};border-radius:{size * .20:.0f}px;padding:0 {size * .24:.0f}px {size * .06:.0f}px;opacity:0;background:rgba(8,7,10,.42);text-shadow:0 4px 26px rgba(0,0,0,.6)">{"نعم" if yes else "لا"}</div>' if par is None else "",
          f'tl.fromTo("#{i}",{{opacity:0,scale:2.1,rotation:{-26 if yes else 22}}},{{opacity:1,scale:1,rotation:{-11 if yes else 10},duration:.15,ease:"power4.in",immediateRender:false}},{t - .06:.3f});')
    S(t + .08, LV.sub_hit(), .85); S(t + .08, SX.shutter(), .42)


# ---------------------------------------------------------------- S1 the offer
shade(1, "linear-gradient(180deg,rgba(8,7,10,.5) 0%,rgba(8,7,10,.2) 26%,rgba(8,7,10,0) 34%,rgba(8,7,10,0) 58%,rgba(8,7,10,.45) 70%,rgba(8,7,10,.7) 100%)", 0, c[1])
hh, hj = LV.headline("h0", [([("مايكروسوفت", -.4), ("تدفع", ws(1) - .06), ("لك", ws(2) - .06)], 88)], y=358, accent=set(), t_out=None); hj = [q for q in hj.split(chr(10)) if '},-0.400)' not in q]
m.add(html=hh, js=hj, css='#h0{font-family:"Rubik",sans-serif} #h0 *{font-family:"Rubik",sans-serif !important;font-weight:800}'); m.add(js=f'tl.to("#h0",{{opacity:0,duration:.12}},{ws(6) - .16:.3f});')
m.add(cen("nm", 540, 1000, 1196, 48, "ماك بوك برو", "rb", "font-weight:700"), f'tl.to("#nm",{{x:-1300,duration:{TS},ease:"power2.in"}},{TH:.3f}); tl.set("#nm",{{opacity:0}},{TH + TS:.3f});')
m.add(cen("k", 540, 1080, 1262, 168, '<span style="font-family:Rubik;font-weight:700;font-size:.40em;margin-left:.28em">حتى</span><span id="kv">0</span><span style="font-family:Rubik;font-weight:700;font-size:.40em;margin-right:.24em">دولار</span>', css=f"direction:rtl;color:{ACC};opacity:0;text-shadow:0 8px 50px rgba(0,0,0,.95)"),
      f'(function(){{const o={{v:0}},e=document.getElementById("kv");tl.fromTo(o,{{v:0}},{{v:1000,duration:.48,ease:"power2.out",immediateRender:false,onUpdate:()=>{{e.textContent=Math.round(o.v).toLocaleString("en-US")}}}},{ws(3):.3f})}})();'); fin("#k", ws(3)); off("#k", ws(6) - .08)
m.add(f'<div id="h1" class="rd" style="top:380px;font-size:112px;opacity:0">إن تركتَ الماك</div>'); fin("#h1", ws(6) - .04); off("#h1", c[1] - .02)
m.add(cen("nd", 540, 1040, 1206, 60, 'سيرفس لابتوب ألترا', "rb", f"font-weight:700;color:{BLU};opacity:0") + cen("np", 540, 1040, 1300, 50, 'من <bdi>2,599.99$</bdi> في أمريكا', "rb", "opacity:0")); fin("#nd", TH + .20); fin("#np", TH + .24); off("#nd,#np", c[1] - .02)
tag(m, "t0", "خصم استبدال لماك مؤهّل · أمريكا · <bdi>GSMArena</bdi>", 66, 1446, ws(3) + .02); off("#t0", TH); tag(m, "t0b", "سعر الإطلاق في أمريكا · <bdi>Tom's Guide</bdi>", 66, 1446, TH + .02); off("#t0b", c[1] - .02)
S(ws(4) - .06, cash(1.1, 34, 3), .30); S(ws(4) + .02, LV.sub_hit(), .7); S(ws(4) + .24, SX.glass((784), 1.1), .30, .2); S(TH, LV.whoosh(.5, .55), .42); S(TH + .44, SX.touch(), .4, .2); S(TH + .50, SX.light_on(.4, 200), .22); m.use("mac_thrown")
# ---------------------------------------------------------------- S2 the question
shade(2, DK(.55, .25, .60, .85), c[1], c[2])
m.add(f'<div id="q" class="rd" style="top:380px;font-size:150px;opacity:0">توافق؟</div>'); punch("#q", ws(10) - .02); off("#q", c[2] - .02)
ICO = ('<path d="M-34 4 L-10 30 L38 -26" fill="none" stroke-width="17" stroke-linecap="round" stroke-linejoin="round"/>', '<path d="M-28 -28 L28 28 M28 -28 L-28 28" fill="none" stroke-width="17" stroke-linecap="round"/>')
for i, (x, col) in enumerate(((720, ACC), (360, RED))):
    m.add(f'<svg id="b{i}" style="position:absolute;left:{x - 110}px;top:1130px;opacity:0;filter:drop-shadow(0 10px 40px rgba(0,0,0,.6))" width="220" height="220" viewBox="-110 -110 220 220"><circle r="98" fill="rgba(8,7,10,.72)" stroke="{col}" stroke-width="9"/><g stroke="{col}">{ICO[i]}</g></svg>', f'tl.fromTo("#b{i}",{{opacity:0,scale:.4,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:.24,ease:"back.out(2)",immediateRender:false}},{c[1] + .10 + .08 * i:.3f}); tl.fromTo("#b{i}",{{scale:1}},{{scale:1.12,duration:.16,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{ws(10) + .20 + .24 * i:.3f});'); off(f"#b{i}", c[2] - .02); S(c[1] + .12 + .08 * i, LV.pop(), .3, (.3, -.3)[i])
m.use("two_buttons")
# ---------------------------------------------------------------- S3 the deck: the words ride on the cards
def card(k, inner, t0, t1, d):
    m.add(f'<div id="c{k}" style="position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;transform-origin:540px 900px;z-index:4">{inner}</div>', f'tl.set("#c{k}",{{opacity:1}},{t0:.3f});')
    if d: m.add(js=f'tl.to("#c{k}",{{x:{1350 * d},y:-60,rotation:{16.04 * d},duration:{TS},ease:"power2.in"}},{t1:.3f}); tl.set("#c{k}",{{opacity:0}},{t1 + TS:.3f});'); S(t1 + .06, LV.whoosh(.42, .6), .44, .5 * d)


qd = lambda i, tx: f'<div id="{i}" class="rd" style="top:380px;font-size:124px;opacity:0">{tx}</div>'
tg = lambda i, tx: f'<div id="{i}" class="tag" style="left:116px;top:1446px;opacity:0">{tx}</div>'
box = lambda i, yes: f'<div id="{i}" style="position:absolute;left:116px;top:408px;direction:rtl;font-family:Rubik;font-weight:900;font-size:120px;line-height:1.12;color:{ACC if yes else RED};border:10px solid {ACC if yes else RED};border-radius:26px;padding:0 32px {32 if yes else 8}px;opacity:0;background:rgba(8,7,10,.42)">{"نعم" if yes else "لا"}</div>'
card(0, qd("q0", "الألعاب؟") + box("s0", 1) + cen("g0", 540, 900, 1090, 230, '80<span style="font-family:Rubik;font-weight:700;font-size:.26em;margin-right:.35em">إطارًا في الثانية</span>', css=f"direction:rtl;color:{BLU};opacity:0;text-shadow:0 8px 50px rgba(0,0,0,.95)") + cen("g1", 540, 900, 1336, 54, "سيرفس ألترا · سايبربانك <bdi>2077</bdi>", "rb", f"font-weight:700;color:{BLU};opacity:0") + tg("x0", "<bdi>1080p</bdi> مع <bdi>DLSS</bdi> · <bdi>Tom's Guide</bdi>"), c[2], W1, 1)
fin("#q0", ws(11) - .02); stamp("s0", 1, 0, 0, ws(12), par=1); punch("#g0", ws(13) + .10); fin("#g1", ws(16)); fin("#x0", ws(13) + .1); S(ws(13) + .12, SX.touch(), .45)
BAR = lambda i, y, nm, v, w, col: cen(f"b{i}n", 540, 848, y, 46, f'<span>{nm}</span><span style="position:absolute;left:0;font-family:Kufam;font-weight:900">{v}</span>', "rb", f"text-align:right;font-weight:700;color:{col};opacity:0") + f'<div id="b{i}b" style="position:absolute;right:116px;top:{y + 68}px;height:26px;width:{w}px;border-radius:13px;background:{col};transform-origin:100% 50%;transform:scaleX(0)"></div>'
card(1, qd("q1", "السرعة؟") + box("s1", 0) + BAR(3, 1010, "ماك بوك برو <bdi>M5 Pro</bdi>", "2,188", 848, SIL) + BAR(4, 1130, "سيرفس ألترا", "1,553", round(848 * 1553 / 2188), BLU) + cen("g2", 540, 900, 1256, 160, '<span style="font-family:Rubik;font-weight:700;font-size:.36em;margin-left:.3em">الماك أسرع</span><bdi dir="ltr">+40%</bdi>', css="direction:rtl;opacity:0;text-shadow:0 8px 50px rgba(0,0,0,.95)") + tg("x1", "<bdi>Cinebench 2024</bdi> كل الأنوية · <bdi>Engadget</bdi>"), W1 + TS, W2, -1)
fin("#q1", ws(17) - .02); stamp("s1", 0, 0, 0, ws(18), par=1)
for i, d in ((3, .34), (4, .46)): fin(f"#b{i}n", ws(19) - .06); m.add(js=f'tl.fromTo("#b{i}b",{{scaleX:0}},{{scaleX:1,duration:{d},ease:"power2.out",immediateRender:false}},{ws(19):.3f});')
punch("#g2", ws(21) + .14); fin("#x1", ws(19)); S(ws(19), LV.whoosh(.4, .7, 300, 3200), .3); S(ws(21) + .16, LV.sub_hit(), .5)
card(2, qd("q2", "البطارية؟") + box("s2", 0) + cen("n5", 755, 440, 1080, 46, "سيرفس ألترا", "rb", f"font-weight:700;color:{BLU};opacity:0") + cen("n6", 325, 440, 1080, 46, 'ماك بوك <bdi>16"</bdi>', "rb", f"font-weight:700;color:{SIL};opacity:0") + cen("g5", 755, 440, 1150, 128, "10:15", css=f"color:{BLU};opacity:0;text-shadow:0 8px 50px rgba(0,0,0,.95)") + cen("g6", 325, 440, 1150, 128, "21:25", css="opacity:0;text-shadow:0 8px 50px rgba(0,0,0,.95)") + cen("g7", 540, 900, 1326, 50, "ساعات تصفّح متواصل", "rb", "opacity:0") + tg("x2", "تصفّح الويب · اختبار <bdi>Tom's Guide</bdi>"), W2 + TS, 0, 0); off("#c2", c[3] - .02)
fin("#q2", ws(23) - .02); stamp("s2", 0, 0, 0, ws(24), par=1); fin("#n5", ws(25) - .06); punch("#g5", ws(25) + .10); fin("#g7,#x2", ws(26)); fin("#n6", ws(28) - .08); punch("#g6", ws(28) + .10); S(ws(25) + .12, SX.touch(), .45, .3); S(ws(28) + .12, SX.glass(988, 1.0), .34, -.3); m.use("card_swipe")
# ---------------------------------------------------------------- S4 who should take it
shade(4, "linear-gradient(180deg,rgba(8,7,10,.40) 0%,rgba(8,7,10,.30) 26%,rgba(8,7,10,.0) 40%,rgba(8,7,10,.42) 52%,rgba(8,7,10,.10) 72%,rgba(8,7,10,.60) 88%,rgba(8,7,10,.7) 100%)", c[3], c[4])
m.add(f'<div id="w0" class="rd" style="top:400px;font-size:150px;opacity:0">لاعب؟</div><div id="w1" class="rd" style="top:1010px;font-size:104px;opacity:0">مطوّر ذكاء<br>اصطناعي؟</div>'); fin("#w0", c[3] + .02); fin("#w1", ws(31) - .04); off("#w0,#w1", c[4] - .02); tag(m, "t3", "سيرفس: <bdi>CUDA</bdi> وذاكرة حتى <bdi>128GB</bdi> · <bdi>Tom's Guide</bdi>", 66, 1446, c[3] + .08); off("#t3", c[4] - .02); S(c[3] + .03, SX.touch(), .4, -.2); S(ws(31), SX.touch(), .4, .2); m.use("split_who")
# ---------------------------------------------------------------- S5 take it, or stay
shade(5, "linear-gradient(180deg,rgba(8,7,10,.5) 0%,rgba(8,7,10,.2) 26%,rgba(8,7,10,0) 34%,rgba(8,7,10,0) 58%,rgba(8,7,10,.45) 70%,rgba(8,7,10,.7) 100%)", c[4], m.T + .1)
m.add(f'<div id="z0" class="rd" style="top:380px;font-size:150px;color:{ACC};opacity:0">خذ الألف</div>'); punch("#z0", ws(34) + .10); off("#z0", TB); tag(m, "t6", "حتى 1,000 دولار عند الاستبدال · أمريكا · <bdi>GSMArena</bdi>", 66, 1446, c[4] + .04); off("#t6", TB); S(ws(35) - .06, cash(1.0, 34, 7), .30); S(ws(35), LV.sub_hit(), .7)
m.add(f'<div id="z1" class="rd" style="top:380px;font-size:124px;opacity:0">غير ذلك؟</div><div id="z2" class="rd" style="top:380px;font-size:124px;opacity:0">ابقَ مع الماك</div>'); fin("#z1", ws(36)); off("#z1", ws(38) - .10); punch("#z2", ws(38) + .06)
m.add(cen("e0", 540, 1000, 1206, 60, "سيرفس لابتوب ألترا", "rb", f"font-weight:700;color:{BLU}"), f'tl.set("#e0",{{opacity:0}},0); tl.set("#e0",{{opacity:1}},{c[4]:.3f}); tl.to("#e0",{{x:-1300,duration:{TS},ease:"power2.in"}},{TB:.3f}); tl.set("#e0",{{opacity:0}},{TB + TS:.3f});')
m.add(cen("e1", 540, 1000, 1206, 60, "ماك بوك برو", "rb", "font-weight:700;opacity:0") + cen("e2", 540, 1000, 1300, 50, "أسرع في <bdi>Cinebench</bdi>، وبطاريته أطول", "rb", "opacity:0")); fin("#e1", TB + .44); fin("#e2", ws(40)); tag(m, "t5", "<bdi>Engadget</bdi> · <bdi>Tom's Guide</bdi>", 66, 1446, TB + .5)
S(TB, LV.whoosh(.5, .55), .42); S(TB + .44, SX.touch(), .4, .2); S(ws(38) + .10, LV.sub_hit(), .6); S(ws(40), SX.glass(587, 1.6), .34); m.use("mac_returns")

BR = []; names = [f.replace(".mp4", "") for _, f in SH]
for k, name, par, d in ((3, "CrossZoom", {"strength": .28}, .34),):
    if os.environ.get("BRIDGES", "1") == "1": LV.gl_bridge(f"{A}/{names[k - 1]}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{names[k]}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r26")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.42, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
