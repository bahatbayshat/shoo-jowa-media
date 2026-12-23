"""R22 «هاتفان، اختبار واحد» — iPhone 18 Pro Max vs Galaxy S26 Ultra, battery and charging, one lab (GSMArena). Look v3, claims: claims.md. 10 shots.
Signature moves: two unnamed phones in X-ray drain on one clock until one goes dark; the hours grow as two bars across two real shots;
the charging race in X-ray, each cell with its own rising tone; both stop at the half."""
import os, sys, json, re, subprocess
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab"); sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit")
import numpy as np, soundfile as sf
import motionkit as mk, look_v2 as LV, sfx_v3 as SX, duel_comp as DC
from motionkit import Reel, hide, tag

m = Reel("R22", n_tokens=50, tail=.85); ws, we = m.ws, m.we
STAGE = os.environ.get("STAGE", "")
A = f"{m.HF}/assets"; ST = f"{m.R}/stock"
CUT = json.load(open(f"{m.R}/plan.json"))["cut_tokens"]
ACC = "#4fe3b8"; BLU = "#6ea8ff"
S_H, I_H = 16 + 23 / 60, 19 + 20 / 60


def score():
    """library track r07_m2: opens with the drain, chokes when the first phone dies, pumps in the charging race, stops at the half"""
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read("/home/claude/reel1/music_lib/r07_m2.wav"); x = np.stack([x, x], 1) if x.ndim == 1 else x
    x = x[int(.46 * sr):][: int((m.T + .1) * sr)]; t = np.arange(len(x)) / sr; lp = sosfiltfilt(butter(3, 400, "low", fs=sr, output="sos"), x, axis=0)
    def ramp(a, b): return np.clip((t - a) / max(b - a, 1e-3), 0, 1)
    op = np.clip(1 - ramp(DEAD, DEAD + .15) + ramp(ws(9) - .05, ws(9) + .1) - ramp(ws(26), ws(26) + .3) + ramp(ws(30) - .1, ws(30) + .05) - ramp(ws(36), ws(36) + .1) + ramp(ws(43) - .05, ws(43) + .1), 0, 1)
    y = x * op[:, None] + lp * 1.2 * (1 - op)[:, None]
    g = 1 - .9 * ramp(DEAD, DEAD + .08) * (1 - ramp(DEAD + .55, DEAD + .8)); g *= 1 - ramp(ws(39) + .42, ws(39) + .55) * (1 - ramp(ws(40) - .02, ws(40) + .02))
    g *= 1 - ramp(ws(47) + .55, ws(47) + .7) * (1 - ramp(ws(48) - .02, ws(48) + .02))
    os.makedirs(f"{m.R}/music", exist_ok=True); sf.write(f"{m.R}/music/score.wav", y * np.maximum(g, .03)[:, None], sr)


DEAD = ws(3) - .02; GAP0 = ws(4); GAP1 = ws(5) + .30                       # the first phone goes dark on «وفرق»; the other lives through «ثلاث ساعات»
FS = ws(32) + .22; FI = ws(35) + .10                                    # full: left (43 min), right (55 min)
if STAGE == "prep" or not os.path.exists(f"{m.R}/music/score.wav"): score()
m.music(f"{m.R}/music/score.wav")
m.shots([("sHook", "hook3d.mp4"), ("sWho", "couple.mp4"), ("sGame", "game.mp4"), ("sMetro", "metro.mp4"), ("sPlug", "plug.mp4"), ("sRace", "charge3d.mp4"),
         ("sCafe", "cafe.mp4"), ("sHalf", "half3d.mp4"), ("sTrip", "drive.mp4"), ("sRun", "run.mp4")], cut_tokens=tuple(CUT), min_len=0.8)
c = m.C; L = lambda i: c[i + 1] - c[i]
print("T", m.T, "cuts", c, [round(L(i), 2) for i in range(10)])
ZG = {"zh": [.84, .85], "dh": -20 / 1920, "zc": [.80, .83], "dc": 40 / 1920, "zq": [.84, .86], "dq": -30 / 1920}      # size and height of the phones in the three 3D shots


def on_phone(shot, side, y):
    """where a point of a phone (y in phone units) sits on screen at the start and the end of a 3D shot"""
    if shot == "race": cams, z, d, z0 = (DC.plug_cam(.4),) * 2, ZG["zc"], ZG["dc"], .14
    else: cams, z, d, z0 = (DC.orbit_cam(1), DC.orbit_cam(.7)), ZG["zq"], ZG["dq"], .05
    o = []
    for cm, zz in zip(cams, z): q = DC.project([DC.spot(side, 0, y, z0)], cm, 1080, 1920)[0]; o.append((zz * (q[0] - 540) + 540, zz * (q[1] - 960) + 960 + d * 1920))
    return o


def ride(i, shot, side, y, t0, t1, size, inner, css=""):
    """text that sits on a phone and moves with it"""
    (x0, y0), (x1, y1) = on_phone(shot, side, y)
    m.add(f'<div id="{i}" class="kf" style="left:0;top:0;font-size:{size}px;text-align:center;opacity:0;text-shadow:0 2px 8px rgba(0,0,0,.75),0 6px 34px rgba(0,0,0,.8);{css}"><div id="{i}s">{inner}</div></div>',
          f'tl.set("#{i}",{{opacity:1}},{t0 + .03:.3f}); tl.fromTo("#{i}",{{xPercent:-50,yPercent:-50,x:{x0:.1f},y:{y0:.1f}}},{{xPercent:-50,yPercent:-50,x:{x1:.1f},y:{y1:.1f},duration:{t1 - t0 + .35:.3f},ease:"none",immediateRender:true}},{t0:.3f});')


if STAGE == "prep":
    cfg = {"dead": DEAD, "gap": GAP0, "gap1": GAP1, "hook": L(0) + .35, "charge": L(5) + .35, "half": L(7) + .35, "full_s": FS - c[5], "full_i": FI - c[5], **ZG}
    have = [n for n, f in (("hook", "r22_orbit/U_0008.exr"), ("charge", "r22_plug/U_0002.exr"), ("half", "r22_orbit/U_0008.exr")) if os.path.exists(f"/home/claude/hf/bk/{f}")]
    old = f"{m.R}/duel_cfg.json"; same = os.path.exists(old) and json.load(open(old)) == {"c": cfg, "h": have}
    prev = json.load(open(old)) if os.path.exists(old) else {}; todo = [h for h in have if not (prev.get("c") == cfg and h in prev.get("h", []))] if prev else have
    if have and not same: subprocess.run([sys.executable, f"{m.R}/make_duel.py", json.dumps(cfg)] + todo, check=True); json.dump({"c": cfg, "h": have}, open(old, "w"))
    for n, d in (("hook3d", L(0)), ("charge3d", L(5)), ("half3d", L(7))):
        if not os.path.exists(f"{ST}/{n}.mov"): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x101014:s=1080x1920:r=30:d={d + .35:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"{ST}/{n}.mov"], check=True)
    click = ws(29) - c[4] + .12                                            # the plug lands on «الشاحن»
    jobs = [("hook3d", "hook3d", 0, L(0) + .3, -1, 1), ("couple", "couple", 2.0, L(1) + .3, .60, 1), ("game", "game", 1.2, L(2) + .3, -1, 1), ("metro", "metro", .3, L(3) + .3, .37, 1),
            ("plug", "plug", 5.72 - click, L(4) + .3, .42, 1), ("charge3d", "charge3d", 0, L(5) + .3, -1, 1), ("cafe", "cafe", 2.2, L(6) + .3, .62, 1), ("half3d", "half3d", 0, L(7) + .3, -1, 1),
            ("drive", "drive", 1.0, L(8) + .3, .64, 1), ("run", "run", 5.0, L(9) + .15, -1, 1)]
    mk.prep_clips(jobs, ST, A); H = "/home/claude/reel1/studio_rnd/work/hald_v2.png"
    LV.grade_clips(A, ["couple", "game", "metro", "plug", "cafe", "drive", "run"], H); LV.grade_clips(A, ["hook3d", "charge3d", "half3d"], H, halation=.18, grain=5, vignette=False)
m.palette("cool, electric, precise")
m.A, m.AS, m.ar = ACC, "#b9f5e3", "79,227,184"
if STAGE == "prep": sys.exit(0)

plain = lambda s: re.sub("[\u064B-\u0650\u0652]", "", s)
m.TOK = [plain(t) for t in m.TOK]; m.TOK[47] = "دائمًا؟..."
S = lambda t, sig, g=1.0, pan=0.0: LV.sfx_to_reel(m, t, sig if np.ndim(sig) == 2 else np.stack([sig, sig], 1), g, pan)
m.add(css='div.tag{font-family:"Rubik",sans-serif;font-weight:500;font-size:40px;max-width:900px;white-space:normal;line-height:1.3}'
          ' div.v2h .ln{padding-top:.34em} div.v2h{right:116px !important} div.v2c{font-size:74px;text-shadow:0 2px 6px rgba(0,0,0,.65),0 4px 30px rgba(0,0,0,.75)}'
          ' .kf{position:absolute;font-family:"Kufam";font-weight:900;color:var(--ink);line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums} bdi{unicode-bidi:isolate} div.v2c .k{font-family:"Rubik",sans-serif !important;font-weight:900 !important}'
          ' .rb{position:absolute;direction:rtl;font-family:"Rubik";font-weight:500;color:#f4f1ea;white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.85)}'
          ' .nm{position:absolute;direction:ltr;font-family:"Rubik";font-weight:700;white-space:nowrap;text-shadow:0 3px 14px rgba(0,0,0,.85)}'
          '' '.pl span{background:rgba(5,8,13,.80);border-radius:12px;padding:3px 16px}'
          ' .shade{position:absolute;left:0;top:0;width:1080px;height:1920px;opacity:0;z-index:0} .v2c,.v2h{z-index:5} .kf,.rb,.nm,div.tag{z-index:4}')
DS = 'left:66px;top:298px;font-size:34px;padding:7px 16px;opacity:0;z-index:6'
for i, (txt, spans) in enumerate((("لقطات توضيحية · مراجعة من مصادر موثقة", [(c[1], c[5]), (c[6], c[7]), (c[8], m.T)]), ("نموذج توضيحي ثلاثي الأبعاد", [(-.03, c[1]), (c[5], c[6]), (c[7], c[8])]))):
    m.add(f'<div id="ds{i}" class="tag" style="{DS}">{txt}</div>', [f'tl.set("#ds{i}",{{opacity:.92}},{a + .03:.3f}); tl.set("#ds{i}",{{opacity:0}},{b - .02:.3f});' for a, b in spans])
shade = lambda i, css, a, b: m.add(f'<div id="sh{i}" class="shade" style="background:{css}"></div>', f'tl.set("#sh{i}",{{opacity:1}},{a:.3f}); tl.set("#sh{i}",{{opacity:0}},{b:.3f});')
cen = lambda i, x, w, top, size, txt, cls="kf", css="": f'<div id="{i}" class="{cls}" style="left:{x - w / 2:.0f}px;width:{w}px;text-align:center;top:{top}px;font-size:{size}px;{css}">{txt}</div>'
XL, XR = 300, 780                                                          # centres of the two phones on screen


def tones(levels, f0, f1, dur, trem=0.0):
    """a tone whose pitch is the battery level (levels: function of time, 0..1)"""
    n = int(dur * 48000); t = np.arange(n) / 48000; q = np.array([levels(x) for x in t[::480]]); v = np.interp(t, t[::480], q); f = f0 * (f1 / f0) ** v; p = 2 * np.pi * np.cumsum(f) / 48000
    y = np.sin(p) + .35 * np.sin(2 * p) + .12 * np.sin(3 * p); y *= 1 - trem * (.5 + .5 * np.sin(2 * np.pi * 11 * t)); e = np.minimum(1, t / .03) * np.minimum(1, (dur - t) / .06); return y * e * .4


# ---------------------------------------------------------------- S1 two unnamed phones on one clock
hh, hj = LV.headline("h0", [([("هاتفان...", -.4), ("اختبار", ws(1)), ("واحد", ws(2))], 116)], y=372, accent=set(), t_out=None)
hj = [q for q in hj.split(chr(10)) if '},-0.400)' not in q]
m.add(html=hh, js=hj, css='#h0{font-family:"Rubik",sans-serif} #h0 *{font-family:"Rubik",sans-serif !important;font-weight:800}'); m.add(js=f'tl.to("#h0",{{opacity:0,duration:0.14}},{ws(3) - .02:.3f});')
m.add(cen("clk", 540, 1080, 1312, 128, '<span id="clkv">0:00</span>', css="direction:ltr;text-shadow:0 8px 40px rgba(0,0,0,.9)") + cen("clkl", 540, 1080, 1452, 40, "ساعات الاستخدام النشط · اختبار <bdi>GSMArena</bdi>", "rb"),
      [f'(function(){{const o={{v:0}},e=document.getElementById("clkv");const f=()=>{{const k=Math.round(o.v*60);e.textContent=Math.floor(k/60)+":"+String(k%60).padStart(2,"0")}};'
       f'tl.to(o,{{v:{S_H:.4f},duration:{DEAD - .30:.3f},ease:"none",onUpdate:f}},0.30);tl.to(o,{{v:{I_H:.4f},duration:{GAP1 - GAP0:.3f},ease:"none",onUpdate:f}},{GAP0:.3f});}})();',
       f'tl.set("#clkv",{{color:"{BLU}"}},{DEAD:.3f}); tl.set("#clkv",{{color:"{ACC}"}},{GAP0:.3f}); tl.fromTo("#clk",{{scale:1}},{{scale:1.09,duration:.09,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{DEAD:.3f});'])
hide(m, ["clk", "clkl"], c[1] - .16)
m.add(cen("gp", 540, 1080, 384, 132, "فرق 3 ساعات", css="color:var(--a);font-family:Rubik;direction:rtl;opacity:0;text-shadow:0 0 60px rgba(79,227,184,.35),0 8px 40px rgba(0,0,0,.9)"), f'tl.fromTo("#gp",{{opacity:0,scale:1.15}},{{opacity:1,scale:1,duration:.2,ease:"power3.in",immediateRender:false}},{ws(3) + .10:.3f});'); hide(m, ["gp"], c[1] - .16)
for k in range(1, 17): S(.30 + (DEAD - .30) * k / 16.38, LV.tick(760, .04), .16, (-.2, .2)[k % 2])
for k in (17, 18, 19): S(GAP0 + (GAP1 - GAP0) * (k - S_H) / (I_H - S_H), LV.tick(1240, .05), .20)
S(.02, SX.light_on(1.0, 98), .4); S(DEAD, SX.power_down(.75, 220, 40), .5, -.3); S(DEAD, LV.sub_hit(), .4); S(ws(4) + .02, LV.sub_hit(), .8); S(GAP1 + .05, SX.power_down(.55, 240, 50), .35, .3)
m.use("xray_drain_duel")
# ---------------------------------------------------------------- captions
LV.captions_v2(m, y_top=380, y_lo=1085, G=[(6, 8, "hl:8"), (14, 17, ""), (23, 25, ""), (26, 29, "hl:29"), (30, 32, "hl:31"), (33, 35, ""), (36, 39, ""), (40, 42, "hl:42"), (43, 44, ""), (46, 47, ""), (48, 49, "hl:49")])
GR = [(6, 8), (14, 17), (23, 25), (26, 29), (30, 32), (33, 35), (36, 39), (40, 42), (43, 44), (46, 47), (48, 49)]
for k, (a, b) in enumerate(GR):                                            # no caption outlives its shot
    for q in c[1:-1]:
        if ws(b) + .05 < q < ws(b) + 2.5: m.add(js=f'tl.set("#v2c{k}",{{visibility:"hidden"}},{q - .015:.3f});'); break
# ---------------------------------------------------------------- S3-S4 the hours as two bars across two shots
shade(3, "linear-gradient(180deg,rgba(4,8,14,.72) 0%,rgba(4,8,14,.45) 26%,rgba(4,8,14,0) 40%,rgba(4,8,14,0) 54%,rgba(4,8,14,.86) 66%,rgba(4,8,14,.92) 100%)", c[2], c[4])
BX, BWD = 954, 860                                                         # bars grow from the right edge to the left
def bar(i, y, name, hrs, txt, col, t0, t1, end):
    w = BWD * hrs / I_H
    m.add(f'<div id="b{i}" style="position:absolute;right:{1080 - BX}px;top:{y}px;width:{w:.0f}px;height:74px;border-radius:12px;background:{col};transform-origin:100% 50%;opacity:0;z-index:4"></div>'
          f'<div id="bn{i}" class="nm" style="right:{1080 - BX}px;top:{y - 62}px;font-size:46px;color:var(--ink);opacity:0">{name}</div>'
          f'<div id="bv{i}" class="nm" style="right:{1080 - BX + 22}px;top:{y + 6}px;font-size:52px;font-weight:800;color:#07131a;text-shadow:none;opacity:0;font-variant-numeric:tabular-nums"><span id="bs{i}">0:00</span></div>',
          [f'tl.set("#b{i},#bn{i}",{{opacity:1}},{t0:.3f}); tl.fromTo("#bn{i}",{{x:-30}},{{x:0,duration:.25,ease:"v2out",immediateRender:false}},{t0:.3f}); tl.fromTo("#b{i}",{{scaleX:0.02}},{{scaleX:1,duration:{t1 - t0:.3f},ease:"power2.inOut",immediateRender:false}},{t0:.3f}); tl.set("#bv{i}",{{opacity:1}},{t0 + .45 * (t1 - t0):.3f});',
           f'(function(){{const o={{v:0}},e=document.getElementById("bs{i}");tl.to(o,{{v:{hrs:.4f},duration:{t1 - t0:.3f},ease:"power2.inOut",onUpdate:()=>{{const k=Math.round(o.v*60);e.textContent=Math.floor(k/60)+":"+String(k%60).padStart(2,"0")}}}},{t0:.3f});}})();'])
    hide(m, [f"b{i}", f"bn{i}", f"bv{i}"], end)
bar(0, 1206, "Galaxy S26 Ultra", S_H, "16:23", BLU, c[2] + .05, ws(16), c[4] - .06)
bar(1, 1346, "iPhone 18 Pro Max", I_H, "19:20", ACC, c[3] + .05, ws(24) + .1, c[4] - .06)
S(c[2] + .05, tones(lambda t: min(1, t / (ws(16) - c[2])), 150, 330, ws(16) - c[2] - .1), .11); S(ws(16), LV.sub_hit(), .7); S(c[3] + .05, tones(lambda t: min(1, t / (ws(24) - c[3])), 150, 392, ws(24) - .1 - c[3]), .11); S(ws(24) + .1, LV.sub_hit(), .9); S(ws(24) + .1, SX.glass(1180, .8), .3)
tag(m, "tGs", "ساعات الاستخدام النشط · اختبار <bdi>GSMArena</bdi>", 66, 1446, c[2] + .4); m.add(css="#tGs{font-size:34px;padding:4px 14px}"); hide(m, ["tGs"], c[3] - .16)
tag(m, "tGi", "استخدام نشط · <bdi>GSMArena</bdi> · آيفون بنسخة <bdi>nano-SIM</bdi>", 66, 1446, c[3] + .05); m.add(css="#tGi{font-size:34px;padding:4px 14px}"); hide(m, ["tGi"], c[4] - .16)
m.use("hours_as_bars")
EDGE = "linear-gradient(90deg,rgba(6,7,11,.96) 0%,rgba(6,7,11,0) 13%,rgba(6,7,11,0) 87%,rgba(6,7,11,.96) 100%),linear-gradient(180deg,rgba(6,7,11,0) 74%,rgba(6,7,11,.97) 93%)"
for i_, k_ in ((21, 0), (22, 5), (23, 7)): shade(i_, EDGE, max(0, c[k_]), c[k_ + 1])
# ---------------------------------------------------------------- S5 the plug
S(ws(29) + .12, SX.shutter(), .9); S(ws(29) + .12, LV.sub_hit(), .7); S(ws(29) + .16, SX.light_on(.7, 120), .4)
shade(5, "linear-gradient(180deg,rgba(4,8,14,.55) 0%,rgba(4,8,14,.25) 30%,rgba(4,8,14,0) 45%)", c[4], c[5])
# ---------------------------------------------------------------- S6 the charging race
mn = lambda t: float(np.interp(t, [.18, FS - c[5], FS - c[5] + .18, FI - c[5]], [0, 43, 43, 55]))
sam = lambda q: float(np.interp(q, [0, 15, 30, 43], [0, .51, .84, 1.0])); iph = lambda q: float(np.interp(q, [0, 15, 30, 55], [0, .50, .81, 1.0]))
m.add(cen("n0", XL + 10, 440, 1318, 44, "<span>Galaxy S26 Ultra</span>", "nm pl", f"color:{BLU};opacity:0") + cen("n1", XR - 26, 460, 1318, 44, "<span>iPhone 18 Pro Max</span>", "nm pl", "color:var(--a);opacity:0"), f'tl.set("#n0,#n1",{{opacity:1}},{c[5] + .04:.3f});')
MIN = '<div style="font-family:Rubik;font-weight:700;font-size:40px;direction:rtl;margin-top:6px">دقيقة</div>'
ride("m0", "race", -1, -.20, c[5], c[6], 150, f'<span id="m0v">0</span>{MIN}'); ride("m1", "race", 1, -.20, c[5], c[6], 150, f'<span id="m1v">0</span>{MIN}')
m.add(js=[f'(function(){{const o={{v:0}},a=document.getElementById("m0v"),b=document.getElementById("m1v");const f=()=>{{const k=Math.round(o.v);a.textContent=Math.min(43,k);b.textContent=k}};'
       f'tl.to(o,{{v:43,duration:{FS - c[5] - .18:.3f},ease:"none",onUpdate:f}},{c[5] + .18:.3f});tl.to(o,{{v:55,duration:{FI - FS - .18:.3f},ease:"none",onUpdate:f}},{FS + .18:.3f});}})();',
       f'tl.fromTo("#m0s",{{scale:1}},{{scale:1.2,duration:.1,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{FS:.3f}); tl.fromTo("#m1s",{{scale:1}},{{scale:1.2,duration:.1,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{FI:.3f});'])
hide(m, ["n0", "n1", "m0", "m1"], c[6] - .16)
tag(m, "tCh", "<bdi>GSMArena</bdi> · شاحن <bdi>60W</bdi> لسامسونج (أفضل جولة) و<bdi>67W</bdi> للآيفون", 66, 1444, c[5] + .15); m.add(css="#tCh{font-size:32px;padding:4px 14px;max-width:910px}"); hide(m, ["tCh"], c[6] - .16)
S(c[5] + .18, tones(lambda t: sam(mn(t + .18)), 164, 494, FS - c[5] - .18, .5), .13, -.5); S(c[5] + .18, tones(lambda t: iph(mn(t + .18)), 123, 370, FI - c[5] - .18, .5), .13, .5)
S(FS, SX.glass(988, 1.1), .38, -.3); S(FS, LV.sub_hit(), .5); S(FI, SX.glass(740, 1.1), .5, .3); m.use("xray_charge_race")
# ---------------------------------------------------------------- S7-S8 fifteen minutes: both at the half
S(c[6], LV.whoosh(.45, .4), .3)
ride("p0", "half", -1, .05, c[7], c[8], 102, '<span id="p0v">0</span>%', "direction:ltr"); ride("p1", "half", 1, .05, c[7], c[8], 102, '<span id="p1v">0</span>%', "direction:ltr")
m.add(cen("p0n", XL - 4, 440, 1312, 44, "Galaxy S26 Ultra", "nm", f"opacity:0;color:{BLU}") + cen("p1n", XR - 26, 460, 1312, 44, "iPhone 18 Pro Max", "nm", "opacity:0;color:var(--a)"),
      [f'tl.set("#p0n,#p1n",{{opacity:1}},{c[7] + .02:.3f});',
       f'(function(){{const o={{v:0}},a=document.getElementById("p0v"),b=document.getElementById("p1v");tl.to(o,{{v:1,duration:.42,ease:"power3.out",onUpdate:()=>{{a.textContent=Math.round(o.v*51);b.textContent=Math.round(o.v*50)}}}},{c[7]:.3f});}})();'])
hide(m, ["p0", "p1", "p0n", "p1n"], c[8] - .16); tag(m, "tQ", "بعد 15 دقيقة · <bdi>GSMArena</bdi>", 66, 1444, c[7] + .1); m.add(css="#tQ{font-size:32px;padding:4px 14px}"); hide(m, ["tQ"], c[8] - .16)
S(c[7], tones(lambda t: min(1, t / .42) * .5, 164, 494, .45), .3); S(ws(42), LV.sub_hit(), 1.0); S(ws(42), SX.glass(1180, .9), .35); m.use("both_at_half")
# ---------------------------------------------------------------- S9-S10 the verdict
shade(9, "linear-gradient(180deg,rgba(4,8,14,.45) 0%,rgba(4,8,14,.30) 26%,rgba(4,8,14,0) 40%,rgba(4,8,14,0) 58%,rgba(4,8,14,.55) 72%,rgba(4,8,14,.70) 100%)", c[8], c[9])
shade(10, "linear-gradient(180deg,rgba(4,8,14,.80) 0%,rgba(4,8,14,.62) 26%,rgba(4,8,14,.10) 42%,rgba(4,8,14,0) 55%,rgba(4,8,14,.75) 74%,rgba(4,8,14,.85) 100%)", c[9], m.T)
m.add(cen("v0", 540, 1080, 1210, 210, "آيفون", css="color:var(--a);font-family:Rubik;opacity:0;text-shadow:0 0 60px rgba(79,227,184,.35),0 10px 50px rgba(0,0,0,.95)") + cen("v0s", 540, 1080, 1450, 46, "الفرق <bdi dir=ltr>2:57</bdi> ساعة · حسابنا من أرقام <bdi>GSMArena</bdi>", "rb", "opacity:0"),
      [f'tl.fromTo("#v0",{{opacity:0,scale:1.35}},{{opacity:1,scale:1,duration:.18,ease:"power3.in",immediateRender:false}},{ws(45) - .1:.3f}); tl.fromTo("#v0s",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{c[8] + .15:.3f});'])
hide(m, ["v0", "v0s"], c[9] - .16); S(ws(45) + .06, LV.sub_hit(), 1.0)
m.add(cen("v1", 540, 1080, 1210, 190, "12 دقيقة", css="font-family:Rubik;direction:rtl;opacity:0;text-shadow:0 10px 50px rgba(0,0,0,.95)") + cen("v1s", 540, 1080, 1440, 46, "سامسونج أسرع حتى الامتلاء · <bdi>GSMArena</bdi>", "rb", "opacity:0"),
      [f'tl.fromTo("#v1",{{opacity:0,scale:1.35}},{{opacity:1,scale:1,duration:.18,ease:"power3.in",immediateRender:false}},{ws(48) - .1:.3f}); tl.fromTo("#v1s",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{ws(48):.3f});'])
S(ws(48) + .06, LV.sub_hit(), .9); S(m.T - .4, LV.riser(.4, 200, 900), .14); m.use("two_line_verdict")

BR = []
names = ["hook3d", "couple", "game", "metro", "plug", "charge3d", "cafe", "half3d", "drive", "run"]
for k, name, par, d in ((5, "CrossZoom", {"strength": .30}, .4), (9, "WhipPan", {"direction": [1, 0], "blur": .5}, .36)):
    if os.environ.get("BRIDGES", "1") == "1": LV.gl_bridge(f"{A}/{names[k - 1]}.mp4", c[k] - d / 2 - c[k - 1], f"{A}/{names[k]}.mp4", 0.0, d, name, f"{A}/br{k}.mp4", params=par, b_span=d / 2)
    BR.append((f"br{k}", f"br{k}.mp4", c[k] - d / 2, d))
S(c[5] - .3, LV.whoosh(.5, .45), .3); S(c[9] - .3, LV.whoosh(.5, .4), .35)
m.punch = {"sGame": (ws(16), 1.07), "sMetro": (ws(24) + .1, 1.08), "sPlug": (ws(29) + .12, 1.10), "sTrip": (ws(45) + .06, 1.08)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r22")); assert not clash, clash
m.mix(seed_whoosh=False, music_gain=.42, fx_duck=.72)
tl = m.write(extra_timeline={"type": "look-v3"}); LV.upgrade(m.HF, extra_videos=BR, accent=m.A)
print("moves", tl["moves"], "unmatched", m.unmatched())
