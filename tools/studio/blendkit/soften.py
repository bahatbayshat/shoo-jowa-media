"""soften.py SRC_DIR DST_DIR FPS_SCALE : tone down the hard-edged light panel beside the lid in 'open' renders with a smooth, flicker-free tone curve."""
import sys, glob, os, re, cv2, numpy as np
a, b = sys.argv[1:3]; k = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0; os.makedirs(b, exist_ok=True)     # k = rendered fps / 15
ss = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1))
X, Y = np.meshgrid(np.arange(720, dtype=np.float32), np.arange(1280, dtype=np.float32))
for f in sorted(glob.glob(f"{a}/f_*.jpg")):
    i = int(re.search(r"(\d+)\.jpg", f).group(1)) / k
    x = cv2.imread(f).astype(np.float32); mn, mx = x.min(2), x.max(2)
    x0 = np.interp(i, [0, 10, 14, 20, 35], [560, 560, 548, 566, 610])
    reg = ss((X - x0) / 26) * ss((Y - 505) / 40) * (1 - ss((Y - 690) / 60))
    w = (reg * (1 - ss((mx - mn - 30) / 40)))[..., None]
    y = np.where(x > 30, 30 + (x - 30) * .24, x)
    out = x * (1 - w) + y * w
    soft = cv2.GaussianBlur(out, (0, 0), 7); out = out * (1 - w * .8) + soft * w * .8          # and lose its hard top edge
    cv2.imwrite(f"{b}/{os.path.basename(f)}", out.clip(0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 97])
