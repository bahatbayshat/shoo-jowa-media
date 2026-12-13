"""R17 «ما هذه النقطة الخضراء؟» — format F (guess 2; answers R13's tease). Green dot = an app is using the camera
(Apple Support 108331, iOS 14+); orange = microphone; Control Center names the app (Apple iPhone User Guide); Android 12+:
an icon that turns into a dot, Quick Settings -> tap it to see the app (source.android.com Privacy indicators).
New mechanism: screenkit = tracked screen replacement (per-frame corners from the green key, perspective-warped
self-made UI, despilled rim) + a loupe that magnifies the status bar. 7 shots in ~28.5 s. Moves: option_tiles,
status_dot (R13), none from R15/R16. NAME FREEZE: no channel name anywhere."""
import os, sys
import numpy as np, cv2
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import motionkit as mk
import screenkit as sk
from motionkit import Reel, hide, tag, option_tiles, status_dot

m = Reel("R17", n_tokens=46)
ws, we = m.ws, m.we
m.music(f"{m.R}/music/score.wav")
m.shots([("sHook", "hook.mp4"), ("sSelfie", "selfie.mp4"), ("sVoice", "voice.mp4"), ("sCC", "cc.mp4"), ("sPill", "pill.mp4"),
         ("sQS", "qs.mp4"), ("sNext", "next.mp4")],
        cut_tokens=(8, 13, 20, 26, 34, 41), min_len=0.8)
c = m.C
L = lambda i: c[i + 1] - c[i]
A = f"{m.HF}/assets"
S = f"{m.R}/stock"
UI = f"{m.R}/ui"

jobs = [("selfie", "selfie", 0.5, L(1) + 0.3, -1, 1),
        ("voice", "voice", 3.3, L(2) + 0.3, -1, 1)]
mk.prep_clips(jobs, S, A)

# ---------------------------------------------------------------- screen-space UI per keyed shot
home_hook = cv2.cvtColor(cv2.imread(f"{UI}/home_hook.png"), cv2.COLOR_BGR2RGB)
home_tap = cv2.cvtColor(cv2.imread(f"{UI}/home_tap.png"), cv2.COLOR_BGR2RGB)
home_ios = cv2.cvtColor(cv2.imread(f"{UI}/home_ios.png"), cv2.COLOR_BGR2RGB)
cc_ios, pill, qs, dialog, arrow = (sk.rgba(f"{UI}/{n}.png") for n in ("cc_ios", "pill", "qs_tap", "dialog", "arrow"))
GREEN, ORANGE = (48, 209, 88), (255, 159, 10)


def dot(img, x, y, r, k, col=GREEN):
    if k <= 0:
        return img
    out = img.copy(); rr = max(1, int(r * k))
    glow = np.zeros(img.shape[:2], np.float32); cv2.circle(glow, (x, y), int(rr * 2.4), 1.0, -1, cv2.LINE_AA)
    glow = cv2.GaussianBlur(glow, (0, 0), rr)[..., None] * 0.55
    out = (out.astype(np.float32) * (1 - glow) + np.array(col, np.float32) * glow).astype(np.uint8)
    cv2.circle(out, (x, y), rr, col, -1, cv2.LINE_AA)
    return out


T_DOT = 0.30                                    # the green dot pops 0.3 s in: the phenomenon in second 0-1
HOOK_DOT = (660, 54)


def ui_hook(t, q):
    return dot(home_hook, *HOOK_DOT, 17, sk.back(min(1.0, (t - T_DOT) / 0.25)) if t >= T_DOT else 0)


def post_hook(fr, t, q, Hm):
    k = sk.ease((t - 0.75) / 0.35) * (1 - sk.ease((t - (L(0) - 0.35)) / 0.3))
    return sk.loupe(fr, (300, 800), sk.to_frame(Hm, *HOOK_DOT), r=165, zoom=3.2, k=k)


t_cc = ws(21) - c[3]                            # «مركز»: Control Center slides down


def ui_cc(t, q):
    img = dot(home_ios, 700, 30, 16, 1.0)
    k = sk.ease((t - t_cc) / 0.35)
    return sk.over(img, cc_ios, 0, int(-cc_ios.shape[0] * (1 - k)), alpha=k) if k > 0 else img


def post_cc(fr, t, q, Hm):                       # the iPhone is small in this clip: a slow push-in around it
    return sk.zoom(fr, 430, 640, 1.45 + 0.05 * t / max(L(3), 1))


t_pill, t_morph = ws(28) - c[4], ws(33) - c[4] - 0.1   # «تظهر» the icon, «نقطة» it becomes a dot


def ui_pill(t, q):
    img = home_tap.copy()
    if t < t_pill:
        return img
    if t < t_morph:
        k = sk.back((t - t_pill) / 0.3)
        p = cv2.resize(pill, (max(2, int(140 * k)), max(2, int(72 * k))), interpolation=cv2.INTER_AREA)
        return sk.over(img, p, 668 - p.shape[1] // 2, 52 - p.shape[0] // 2)
    k = min(1.0, (t - t_morph) / 0.3)                       # the pill shrinks into the dot
    if k < 1:
        w = int(140 * (1 - k) + 34 * k); h = int(72 * (1 - k) + 34 * k)
        p = cv2.resize(pill, (w, h), interpolation=cv2.INTER_AREA)
        p[..., 3] = (p[..., 3].astype(np.float32) * (1 - k * 0.2)).astype(np.uint8)
        img = sk.over(img, p, 720 - w // 2, 52 - h // 2)
    return dot(img, 720, 52, 17, sk.ease(k))


t_qs, t_dlg = 0.05, ws(37) - c[5] + 0.25        # QS already sliding at the cut; the dialog opens on «واضغطها»


def ui_qs(t, q):
    img = dot(home_tap, 720, 52, 17, 1.0)
    k = sk.ease((t - t_qs) / 0.45)
    img = sk.over(img, qs, 0, int(-1100 * (1 - k)), alpha=1.0)
    if t >= t_dlg:
        kd = sk.back((t - t_dlg) / 0.3)
        d = cv2.resize(dialog, (max(2, int(800 * kd)), max(2, int(450 * kd))), interpolation=cv2.INTER_AREA)
        img = sk.over(img, d, 450 - d.shape[1] // 2, 1300 - d.shape[0] // 2)
    return img


t_arrow = ws(45) - c[6] - 0.15                  # «السهم»
ARROW_AT = (660, 54)


def ui_next(t, q):
    img = home_hook.copy()
    if t >= t_arrow:
        k = sk.back((t - t_arrow) / 0.25); s = max(2, int(46 * k))
        a = cv2.resize(arrow, (s, s), interpolation=cv2.INTER_AREA)
        img = sk.over(img, a, ARROW_AT[0] - s // 2, ARROW_AT[1] - s // 2)
    return img


def post_next(fr, t, q, Hm):
    k = sk.ease((t - t_arrow - 0.1) / 0.3)
    return sk.loupe(fr, (300, 800), sk.to_frame(Hm, *ARROW_AT), r=165, zoom=3.2, k=k)


keyed = [("hook.mp4", "hook.mov", 0.0, L(0) + 0.3, ui_hook, (900, 2012), post_hook),
         ("cc.mp4", "thumb.mov", 1.5, L(3) + 0.3, ui_cc, (900, 1935), post_cc),
         ("pill.mp4", "tap.mov", 11.8, L(4) + 0.3, ui_pill, (900, 2304), None),
         ("qs.mp4", "tap.mov", 3.2, L(5) + 0.3, ui_qs, (900, 2304), None),
         ("next.mp4", "hook.mov", 10.5, L(6) + 0.3, ui_next, (900, 2012), post_next)]
only = os.environ.get("KEYED")
for name, src, ss, dur, fn, canvas, post in keyed:
    if os.environ.get("STAGE") == "prep" and (only is None or only in name):
        sk.render(f"{S}/{src}", ss, dur, f"{A}/{name}", fn, canvas=canvas, post_fn=post)
        print("keyed", name, round(dur, 2))

P = m.palette("curious, vivid, playful")
print("palette", P["palette"], m.A, m.AL, P["why"])
print("T", m.T, "cuts", c, "shot lengths", [round(b - a, 2) for a, b in zip(c[:-1], c[1:])])
if os.environ.get("STAGE") == "prep":
    sys.exit(0)

m.captions([(0, 3, "hl:1;lo"), (4, 7, "hl:7;lo"), (8, 12, "hl:9"), (13, 17, "rd:15"), (18, 19, "hl:19"),
            (20, 22, "lo"), (23, 25, "hl:25;lo"), (26, 30, "hl:29;lo"), (31, 33, "hl:33;lo"), (34, 37, "lo"),
            (38, 40, "hl:39;lo"), (41, 45, "hl:45;lo")])

# S0-S1 the guess: three answers with a countdown; on «الكاميرا» of the answer the right tile lights up
option_tiles(m, "op", 145, 1300, [("bolt", "شحن"), ("bell", "إشعار"), ("camera", "الكاميرا")],
             [ws(4) - 0.05, ws(5) - 0.05, ws(7) - 0.05], ws(9) - 0.02, 2)
hide(m, ["op"], c[2] - 0.12)
tag(m, "tSrc1", "support.apple.com", 120, 1600, ws(10), ltr=True)
hide(m, ["tSrc1"], c[2] - 0.12)
# S2 orange = microphone
status_dot(m, "od", 860, 1452, ws(15) - 0.05, color="#ff9f0a", r=24)
tag(m, "tMic", "برتقالية = الميكروفون", 150, 1410, ws(15) + 0.1)
hide(m, ["od", "tMic"], c[3] - 0.12)
# S3 iPhone: Control Center names the app
tag(m, "tIos", "آيفون · iOS 14+", 120, 1320, ws(21), ltr=True)
tag(m, "tUi1", "واجهة توضيحية", 120, 1430, ws(21) + 0.1)
hide(m, ["tIos", "tUi1"], c[4] - 0.12)
# S4-S5 Android 12+
tag(m, "tAnd", "أندرويد 12 أو أحدث", 470, 1330, ws(27))
tag(m, "tSrc2", "source.android.com", 120, 1440, ws(29), ltr=True)
hide(m, ["tAnd"], c[5] - 0.12)
tag(m, "tUi2", "واجهة توضيحية", 120, 1330, c[5] + 0.3)
hide(m, ["tSrc2", "tUi2"], c[6] - 0.12)

m.punch = {"sSelfie": (ws(9), 1.08), "sVoice": (ws(15), 1.07), "sNext": (ws(45), 1.06)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r17"))
assert not clash, f"moves reused from the previous two reels: {clash}"
m.mix()
tl = m.write()
print("moves", tl["moves"]); print("unmatched", m.unmatched())
