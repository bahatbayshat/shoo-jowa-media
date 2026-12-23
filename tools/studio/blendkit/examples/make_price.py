"""R19: licensed clip 589631005 (a hand opens a laptop, green screen); the price appears inside the laptop's own screen."""
import sys, subprocess, cv2, numpy as np
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import screenkit as sk
R = "/home/claude/reel1/r19"; CW, CH = 1440, 900
SQ = f"{R}/stock/open_sq.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.9", "-t", "4.2", "-i", f"{R}/stock/open.mov", "-vf",
                "crop=2000:2160:830:0,scale=1080:1920:flags=lanczos", "-r", "30", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-an", SQ], check=True)
F = "/home/claude/ext/motion/gfonts_ar/repo/ofl"
fonts = f"<style>@font-face{{font-family:Kufam;src:url('file://{F}/kufam/Kufam[wght].ttf');font-weight:400 900}}@font-face{{font-family:Rubik;src:url('file://{F}/rubik/Rubik[wght].ttf');font-weight:300 900}}</style>"
sk.layer(fonts + "<div style='position:absolute;inset:0;display:flex;align-items:center;justify-content:center;direction:ltr;font-family:Kufam;font-weight:900;font-size:292px;color:#f6f3ec;letter-spacing:-6px;text-shadow:0 0 60px rgba(255,138,74,.45)'>2,899<span style='font-size:172px;margin-left:12px;color:#ff8a4a'>$</span></div>", (CW, CH), f"{R}/price.png")
P = sk.rgba(f"{R}/price.png")
wall = cv2.cvtColor(cv2.resize(cv2.imread("/home/claude/hf/bk/wall.png"), (CW, CH)), cv2.COLOR_BGR2RGB)
T_PRICE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
yy = np.linspace(-1, 1, CH)[:, None]; xx = np.linspace(-1, 1, CW)[None]; vig = np.clip(1 - 0.55 * (xx**2 + yy**2) ** .8, .2, 1)[..., None]


def ui(t, q):
    k = sk.ease((t - T_PRICE + 0.12) / 0.3)
    base = (wall.astype(np.float32) * (1 - 0.86 * k) * vig).astype(np.uint8)
    if t < T_PRICE - 0.12:
        return base
    s = 1.0 + 0.55 * (1 - sk.ease((t - T_PRICE + 0.12) / 0.22)) + 0.03 * (t - T_PRICE)
    w, h = int(CW * s), int(CH * s)
    big = cv2.resize(P, (w, h), interpolation=cv2.INTER_LINEAR); x, y = (w - CW) // 2, (h - CH) // 2
    big = big[y:y + CH, x:x + CW] if x >= 0 else big
    out = sk.over(base, big, 0, 0, sk.ease((t - T_PRICE + 0.12) / 0.14))
    fl = max(0, 1 - abs(t - T_PRICE) / 0.10) * 0.5                       # one soft flash as the number lands
    return np.clip(out.astype(np.float32) + 255 * fl * vig, 0, 255).astype(np.uint8)


def post(f, t, q, Hm):
    """remaining key green (the lid's edge while the hand covers a corner) goes dark; the green light on the deck is neutralised"""
    x = f.astype(np.int16); mx = np.maximum(x[..., 0], x[..., 2]); left = (x[..., 1] - mx) > 90
    x[..., 1] = np.minimum(x[..., 1], (0.55 * x[..., 0] + 0.45 * x[..., 2] + 3).astype(np.int16) * 1 + 6) if False else np.minimum(x[..., 1], np.minimum(mx, (0.5 * x[..., 0] + 0.5 * x[..., 2]).astype(np.int16) + 8))
    x[left] = (9, 13, 19)
    pts = np.zeros(f.shape[:2], np.uint8); c = q.mean(0); cv2.fillConvexPoly(pts, (c + (q - c) * 1.03).astype(np.int32), 1)
    keep = pts.astype(bool) & ~left
    x[keep] = f[keep]
    return x.clip(0, 255).astype(np.uint8)


sk.render(SQ, 0.0, 4.1, f"{R}/stock/price_sq.mp4", ui, canvas=(CW, CH), post_fn=post)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{R}/stock/price_sq.mp4", "-vf", "scale=1778:1920:flags=lanczos,crop=1080:1920:345:0",
                "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", f"{R}/stock/price.mov"], check=True)
print("ok")
