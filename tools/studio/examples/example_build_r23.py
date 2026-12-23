"""R23 «أي ماك بوك تشتري؟» — four MacBooks, one price elevator (Apple store, Saudi Arabia). Look v3, claims: claims.md. 9 shots.
Signature moves: a lift that rides up the price ruler and lights each screen as it arrives, with a rising chord; the whole ladder in one look;
the lift falls back to the cheapest one, which is the first frame of the reel."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX
from motionkit import Reel, hide, tag

m = Reel("R23", n_tokens=40, tail=.55); ws, we = m.ws, m.we
STAGE = os.environ.get("STAGE", ""); A = f"{m.HF}/assets"; ST = f"{m.R}/stock"
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]; ACC = "#b9a2ff"
PR = [3299, 5999, 9499, 13999]; COL = ["#86aaff", "#a6dcff", "#ffd7a0", "#ff93d8"]; NAME = ["MacBook Neo", "MacBook Air", "MacBook Pro M6", "<bdi>MacBook Pro</bdi> بشاشة لمس"]
T_UP = [0.42, ws(3) + .12, ws(5) + .18, ws(8) + .10]                       # leave the first, reach the second, third, fourth


def score():
    """library track r08_m2: opens floor by floor with the lift, thins out under the three answers, holds its breath before the rule"""
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read("/home/claude/reel1/music_lib/r08_m2.wav"); x = np.stack([x, x], 1) if x.ndim == 1 else x
    x = x[: int((m.T + .1) * sr)]; t = np.arange(len(x)) / sr
    def ramp(a, b): return np.clip((t - a) / max(b - a, 1e-3), 0, 1)
    lv = np.interp(t, [0, T_UP[1], T_UP[1] + .1, T_UP[2], T_UP[2] + .1, T_UP[3], T_UP[3] + .1], [.12, .12, .40, .40, .68, .68, 1.0])      # one more floor, one more layer
    lp = sosfiltfilt(butter(3, 380, "low", fs=sr, output="sos"), x, axis=0); op = np.clip(lv - .55 * ramp(ws(11) - .1, ws(11) + .1) + .35 * ramp(ws(13), ws(13) + .1), 0, 1); op = np.clip(op - ramp(ws(25), ws(25) + .3) + ramp(ws(32), ws(32) + .1), 0, 1)
    op *= 1 - .45 * ramp(ws(37) - .02, ws(37)) * (1 - ramp(ws(39) + .2, ws(39) + .3))
    y = x * op[:, None] + lp * 1.2 * (1 - op)[:, None]; g = 1 - ramp(ws(26) + .42, ws(26) + .55) * (1 - ramp(ws(27) - .02, ws(27) + .02)); g *= 1 - ramp(ws(36) + .55, ws(36) + .72) * (1 - ramp(ws(37), ws(37) + .05))
    os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", y * np.maximum(g, .03)[:, None], sr)


if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"): score()
m.music(f"{m.R}/music/score.wav")
m.shots([("sUp", "ladder_up.mp4"), ("sNeo", "student.mp4"), ("sAir", "cafe.mp4"), ("sPro", "editor.mp4"), ("sTouch", "touch.mp4"), ("sRule", "editor2.mp4"), ("sDo", "student2.mp4"), ("sDown", "ladder_down.mp4")], cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(8)])
ZT = ws(8) + .98; DN = (.22, ws(39) + .30 - c[7])                           # the pull-back; the fall
KU = [[T_UP[0], PR[0]], [T_UP[1], PR[1]], [T_UP[1] + .16, PR[1]], [T_UP[2], PR[2]], [T_UP[2] + .16, PR[2]], [T_UP[3], PR[3]]]; KD = [[DN[0], PR[3]], [DN[1], PR[0]]]
if STAGE == "prep":
    cfg = {"zmin": .27, "up": {"dur": L(0) + .35, "keys": KU, "lit": [-1, T_UP[1] - .20, T_UP[2] - .20, T_UP[3] - .20], "zt": ZT, "zd": .50}, "down": {"dur": L(7) + .3, "keys": KD, "off": [-1, DN[1] - .34, DN[0] + (DN[1] - DN[0]) * .62, DN[0] + (DN[1] - DN[0]) * .45]}}
    json.dump(cfg, open(f"{m.R}/ladder_cfg.json", "w")); subprocess.run([sys.executable, f"{m.R}/make_ladder.py", f"{m.R}/ladder_cfg.json"], check=True)
    jobs = [("ladder_up", "ladder_up", 0, L(0) + .3, -1, 1), ("student", "student", 5.2, L(1) + .3, -1, 1), ("cafe", "work", 4.2, L(2) + .3, -1, 1), ("editor", "editor", 1.0, L(3) + .3, -1, 1), ("touch", "touch2", 0, min(4.84, L(4) + .3), -1, 1),
            ("editor2", "editor", 6.2, L(5) + .3, -1, 1), ("student2", "student", 12.0, L(6) + .3, -1, 1), ("ladder_down", "ladder_down", 0, L(7) + .12, -1, 1)]
    mk.prep_clips(jobs, ST, A); H = "/home/claude/reel1/studio_rnd/work/hald_v2.png"
    LV.grade_clips(A, ["student", "cafe", "editor", "touch", "editor2", "student2"], H); LV.grade_clips(A, ["ladder_up", "ladder_down"], H, halation=.16, grain=4, vignette=False)
m.palette("premium, electric, playful"); m.A, m.AS, m.ar = ACC, "#ddd2ff", "185,162,255"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]; m.TOK[14] = "وتصفّح؟"; m.TOK[21] = "الذاكرة"; m.TOK[26] = "اللمس؟"; m.TOK[33] = "بسيطة"; m.TOK[36] = "تفعله"; m.TOK[39] = "تتخيّله"
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig if np.ndim(sig) == 2 else np.stack([sig, sig], 1), g, pan)
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:36px;max-width:900px;white-space:nowrap;line-height:1.3}'
          ' div.v2h .ln{padding-top:.34em} div.v2h{right:116px !important} div.v2c{font-size:74px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums} bdi{unicode-bidi:isolate} div.v2c .k{font-family:"Rubik",sans-serif !important;font-weight:700 !important}'
          ' .rb{position:absolute;direction:rtl;font-family:"Rubik";font-weight:500;color:#f4f1ea;white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.85)}'
          ' .nm{position:absolute;direction:rtl;font-family:"Rubik";font-weight:700;white-space:nowrap;text-shadow:0 3px 14px rgba(0,0,0,.85)}'
          ' .shade{position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;z-index:0} .v2c,.v2h{z-index:5} .kf,.rb,.nm,div.tag{z-index:4}')
DS = 'left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6'
for i, (txt, spans) in enumerate((("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[1], c[7])]), ("نموذج توضيحي ثلاثي الأبعاد", [(-.03, c[1]), (c[7], m.T)]))):
    m.add(f'<div id="ds{i}" class="tag" style="{DS}">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])
shade = lambda i, css, a, b: m.add(f'<div id="sh{i}" class="shade" style="background:{css}"></div>', f'tl.set("#sh{i}",{{opacity:1}},{max(0, a):.3f}); tl.set("#sh{i}",{{opacity:0}},{b:.3f});')
cen = lambda i, x, w, top, size, txt, cls="kf", css="": f'<div id="{i}" class="{cls}" style="left:{x - w / 2:.0f}px;width:{w}px;text-align:center;top:{top}px;font-size:{size}px;{css}">{txt}</div>'
RI = '<span style="font-family:Rubik;font-weight:700;font-size:.42em;margin-right:.28em">ريال</span>'

# ---------------------------------------------------------------- S1 the lift
hh, hj = LV.headline("h0", [([("أربعة", -.4), ("أجهزة", -.4), ("ماك", ws(2)), ("بوك", ws(3) - .1)], 112)], y=372, accent=set(), t_out=None); hj = [q for q in hj.split(chr(10)) if '},-0.400)' not in q]
m.add(html=hh, js=hj, css='#h0{font-family:"Rubik",sans-serif} #h0 *{font-family:"Rubik",sans-serif !important;font-weight:800}'); m.add(js=f'tl.to("#h0",{{opacity:0,duration:0.14}},{ws(4) - .04:.3f});')
FLOOR = "linear-gradient(180deg,rgba(6,5,10,.86) 0%,rgba(6,5,10,.72) 25%,rgba(6,5,10,0) 33%,rgba(6,5,10,0) 58%,rgba(6,5,10,.90) 68%,rgba(6,5,10,.94) 80%,rgba(6,5,10,.98) 100%)"
shade(1, FLOOR, 0, c[1]); m.add(js=f'tl.to("#sh1",{{opacity:0,duration:.3}},{ZT:.3f});'); shade(2, FLOOR, c[7], m.T)
KP = json.dumps([[round(t, 3), p] for t, p in KU]); KPD = json.dumps([[round(t + c[7], 3), p] for t, p in KD])
RIDE = 'const se=x=>x*x*x*(x*(6*x-15)+10),pr=(t,K)=>{if(t<=K[0][0])return K[0][1];for(let i=1;i<K.length;i++)if(t<=K[i][0]){const a=K[i-1],b=K[i];return a[1]+(b[1]-a[1])*se((t-a[0])/Math.max(b[0]-a[0],1e-6))}return K[K.length-1][1]};'
m.add(cen("pc", 540, 1080, 1278, 168, f'<span id="pcv">3,299</span>{RI}', css="direction:rtl;text-shadow:0 8px 40px rgba(0,0,0,.9)"),
      [f'(function(){{{RIDE}const o={{t:0}},e=document.getElementById("pcv"),f=K=>()=>{{e.textContent=Math.round(pr(o.t,K)).toLocaleString("en-US")}};const U={KP},D={KPD};'
       f'tl.fromTo(o,{{t:0}},{{t:{ZT:.3f},duration:{ZT:.3f},ease:"none",onUpdate:f(U)}},0);tl.fromTo(o,{{t:{c[7]:.3f}}},{{t:{m.T:.3f},duration:{m.T - c[7]:.3f},ease:"none",immediateRender:false,onUpdate:f(D)}},{c[7]:.3f});}})();',
       f'tl.to("#pc",{{opacity:0,duration:.12}},{ZT - .02:.3f}); tl.set("#pc",{{opacity:1}},{c[7]:.3f});'] + [f'tl.fromTo("#pc",{{scale:1}},{{scale:1.07,duration:.08,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{t - .04:.3f});' for t in T_UP[1:]])
ST_ = [0] + [t - .16 for t in T_UP[1:]] + [ZT]
for k in range(4):
    m.add(cen(f"n{k}", 540, 1080, 1204, 50, NAME[k], "nm", f"color:{COL[k]};opacity:{1 if k == 0 else 0}"), [f'tl.set("#n{k}",{{opacity:{1 if k == 0 else 0}}},0); tl.set("#n{k}",{{opacity:1}},{(0 if k == 0 else T_UP[k] - .02):.3f}); tl.to("#n{k}",{{opacity:0,duration:.1}},{([T_UP[0], T_UP[1] + .16, T_UP[2] + .16, ZT - .04][k] + .02):.3f});'])
    if k: S(T_UP[k] - .2, SX.glass((523, 659, 784, 1047)[k], 1.0), .42, (-.3, .3)[k % 2]); S(T_UP[k] - .2, SX.light_on(.7, (0, 98, 116, 130)[k]), .35); S(T_UP[k] - .02, LV.sub_hit(), (.35, .4, .5, .8)[k])
m.add(js=f'tl.set("#n0",{{opacity:1}},{c[7] + DN[1] - .02:.3f});')
m.add('<div id="tA" class="tag" style="left:66px;top:1446px">سعر البداية · متجر <bdi>Apple</bdi> السعودية</div>', 'tl.set("#tA",{opacity:1},0);'); m.add(js=f'tl.to("#tA",{{opacity:0,duration:.12}},{ZT - .02:.3f});')
S(0.02, SX.light_on(.9, 98), .4); S(0.02, SX.glass(523, 1.0), .3)
for a, b in zip([T_UP[0], T_UP[1] + .16, T_UP[2] + .16], T_UP[1:]): S(a, LV.whoosh(b - a, .75), .28)
m.add(cen("df", 540, 1080, 380, 130, "10,700" + RI, css=f"color:var(--a);opacity:0;direction:rtl;text-shadow:0 0 60px rgba(185,162,255,.4),0 8px 40px rgba(0,0,0,.9)") + cen("dfl", 540, 1080, 522, 44, "الفرق بين الأرخص والأغلى", "rb", "opacity:0"),
      f'tl.fromTo("#df",{{opacity:0,scale:1.2}},{{opacity:1,scale:1,duration:.2,ease:"power3.in",immediateRender:false}},{ws(8) - .1:.3f}); tl.fromTo("#dfl",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{ws(8) + .1:.3f}); tl.to("#df,#dfl",{{opacity:0,duration:.14}},{ZT - .04:.3f});'); m.use("price_lift")
# ---------------------------------------------------------------- the whole ladder
KPX, ZM = 0.27, .27; MID = (0 + (PR[3] - PR[0]) * KPX) / 2
for k in range(4):
    y = 890 + ZM * (MID - (PR[k] - PR[0]) * KPX + 90)
    m.add(f'<div id="lp{k}" class="kf" style="left:0;width:372px;text-align:right;top:{y - 34:.0f}px;font-size:66px;direction:ltr;color:{COL[k]};opacity:0">{PR[k]:,}</div><div id="ln{k}" class="nm" style="left:706px;top:{y - 25:.0f}px;font-size:40px;direction:rtl;color:var(--ink);opacity:0">{("<bdi>Neo</bdi>", "<bdi>Air</bdi>", "<bdi>Pro M6</bdi>", "<bdi>Pro</bdi> باللمس")[k]}</div>',
          f'tl.fromTo("#lp{k},#ln{k}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:.16,ease:"v2out",immediateRender:false}},{ZT + .42 + .05 * k:.3f});'); S(ZT + .42 + .05 * k, LV.tick(900 + 160 * k, .05), .3)
hide(m, [f"lp{k}" for k in range(4)] + [f"ln{k}" for k in range(4)], c[1] - .16); S(ZT, LV.whoosh(.55, .5), .45); m.use("whole_ladder")
tag(m, "tL", "أسعار البداية · متجر <bdi>Apple</bdi> السعودية", 66, 1452, ZT + .30); hide(m, ["tL"], c[1] - .16)
tag(m, "tZ", "سعر البداية · متجر <bdi>Apple</bdi> السعودية", 66, 1446, c[7] + .01)
# ---------------------------------------------------------------- captions
G = [(4, 7, ""), (11, 12, "hl:12"), (13, 14, "lo"), (16, 18, "lo"), (20, 21, "lo"), (22, 23, ""), (25, 26, "hl:26"), (32, 33, ""), (34, 36, "hl:36;lo"), (37, 39, "hl:39")]
LV.captions_v2(m, y_top=380, y_lo=950, G=G)
for k, g_ in enumerate(G):
    for q in c[1:-1]:
        if ws(g_[1]) + .05 < q < ws(g_[1]) + 2.5: m.add(js=f'tl.set("#v2c{k}",{{visibility:"hidden"}},{q - .015:.3f});'); break
m.add(js=f'tl.set("#v2c0",{{visibility:"hidden"}},{ws(8) - .1:.3f});')
# ---------------------------------------------------------------- S3-S5 three people, three answers
shade(3, "linear-gradient(180deg,rgba(6,5,12,.74) 0%,rgba(6,5,12,.55) 25%,rgba(6,5,12,0) 41%,rgba(6,5,12,0) 52%,rgba(6,5,12,.84) 67%,rgba(6,5,12,.92) 100%)", c[3], c[4])
STU = "linear-gradient(180deg,rgba(6,5,12,.40) 0%,rgba(6,5,12,.10) 24%,rgba(6,5,12,0) 38%,rgba(6,5,12,.62) 50%,rgba(6,5,12,.80) 60%,rgba(6,5,12,.92) 100%)"; shade(6, STU, c[1], c[3]); shade(7, STU, c[6], c[7])
def answer(k, word, t, end, sub=None):
    m.add(cen(f"a{k}", 540, 1080, 1128, 40, f'<span style="font-size:52px">{NAME[k]}</span>', "nm", f"color:var(--ink);opacity:0") + cen(f"w{k}", 540, 1080, 1186, 210, word, css=f"font-family:Rubik;color:{COL[k]};opacity:0;text-shadow:0 10px 50px rgba(0,0,0,.95)"),
          f'tl.fromTo("#w{k}",{{opacity:0,scale:1.35}},{{opacity:1,scale:1,duration:.18,ease:"power3.in",immediateRender:false}},{t - .1:.3f}); tl.fromTo("#a{k}",{{opacity:0}},{{opacity:1,duration:.12,immediateRender:false}},{t + .08:.3f});')
    S(t + .16, LV.sub_hit(), .45); S(t + .30, SX.glass((523, 659, 784, 1047)[k], .9), .26); tag(m, f"tp{k}", f"من <bdi>{PR[k]:,}</bdi> ريال · متجر <bdi>Apple</bdi> السعودية", 66, 1446, c[k + 1] + .12); m.add(js=f'tl.set("#a{k},#w{k},#tp{k}",{{opacity:0}},{end - (.02 if k < 2 else .16):.3f});')
answer(0, "نيو", ws(15), c[2]); answer(1, "إير", ws(19), c[3]); answer(2, "برو", ws(24), c[4])
m.add(cen("mem", 540, 1080, 1120, 50, 'ذاكرة <bdi>16 GB</bdi> بدل <bdi>8</bdi> في نيو', "rb", "font-weight:700;opacity:0"), f'tl.fromTo("#mem",{{opacity:0,y:16}},{{opacity:1,y:0,duration:.16,ease:"v2out",immediateRender:false}},{ws(20) - .02:.3f}); tl.to("#a1",{{opacity:0,duration:.1}},{ws(20) - .1:.3f}); tl.set("#mem",{{opacity:0}},{c[3] - .02:.3f});'); m.use("three_answers")
# ---------------------------------------------------------------- S6 touch
shade(4, "linear-gradient(180deg,rgba(6,5,12,.45) 0%,rgba(6,5,12,.15) 30%,rgba(6,5,12,0) 45%,rgba(6,5,12,0) 52%,rgba(6,5,12,.80) 66%,rgba(6,5,12,.90) 100%)", c[4], c[5])
m.add(cen("tc", 540, 1080, 1150, 176, "4,500+" + RI, css=f"direction:rtl;color:{COL[3]};opacity:0;text-shadow:0 10px 50px rgba(0,0,0,.95)") + cen("tcs", 540, 1080, 1354, 42, "شاشة <bdi>OLED</bdi> باللمس · <bdi>M5 Pro</bdi> · ذاكرة <bdi>24 GB</bdi>", "rb", "opacity:0"),
      f'tl.fromTo("#tc",{{opacity:0,scale:1.3}},{{opacity:1,scale:1,duration:.2,ease:"power3.in",immediateRender:false}},{ws(27) - .08:.3f}); tl.fromTo("#tcs",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{ws(27) - .04:.3f});')
S(ws(27) + .06, LV.sub_hit(), .9); S(c[4] + .52, SX.touch(), .6); S(ws(31), SX.glass(1047, 1.0), .3); tag(m, "tT", "فوق سعر ماك بوك برو <bdi>M6</bdi> · متجر <bdi>Apple</bdi> السعودية", 66, 1446, c[4] + .3); hide(m, ["tc", "tcs", "tT"], c[5] - .16); m.use("touch_price")
# ---------------------------------------------------------------- S7-S8 the rule, then the fall
shade(5, "linear-gradient(180deg,rgba(6,5,12,.78) 0%,rgba(6,5,12,.60) 27%,rgba(6,5,12,.10) 44%,rgba(6,5,12,.25) 100%)", c[5], c[6])
S(c[6] - .05, LV.whoosh(.3, .4), .3); S(ws(36) + .05, LV.sub_hit(), .6)
S(c[7] + DN[0] + .15, LV.whoosh(DN[1] - DN[0] - .15, .8), .10); S(c[7] + DN[1] - .02, LV.sub_hit(), .9); S(c[7] + DN[1], SX.glass(523, .5), .35); m.use("lift_falls")

BR = []
names = ["ladder_up", "student", "cafe", "editor", "touch", "editor2", "student2", "ladder_down"]
for k, name, par, d in ((1, "CrossZoom", {"strength": .30}, .36), (4, "WhipPan", {"direction": [1, 0], "blur": .5}, .36)):
    if os.environ.get("BRIDGES", "1") == "1": LV.gl_bridge(f"{A}/{names[k - 1]}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{names[k]}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
m.punch = {"sNeo": (ws(15) + .06, 1.07), "sAir": (ws(19) + .06, 1.07), "sPro": (ws(24) + .06, 1.07), "sTouch": (ws(27) + .06, 1.08), "sDown": (c[7] + DN[1] - .30, 1.0)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r23")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.42, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
