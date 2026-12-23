"""masking.py rNN : per-word speech-to-background ratio (300-3400 Hz) of the final mix. The voice track is located in the mix by least squares.
Words below +3 dB are listed: move or lower the effect that covers them. Idea from the R19 independent review."""
import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt, resample_poly
r = sys.argv[1]; V = f"/home/claude/voicelab/{r}/out"; mix, sr = sf.read(sys.argv[2] if len(sys.argv) > 2 else f"/home/claude/hf/{r}/assets/mix.wav")
import os
vp = f"{V}/voice_stereo.wav"; v, sv = sf.read(vp if os.path.exists(vp) else f"{V}/polished.wav")
mono = lambda x: x.mean(1) if x.ndim > 1 else x
mix, v = mono(mix), mono(v)
if sv != sr: v = resample_poly(v, sr, sv)
bp = butter(4, [300, 3400], "band", fs=sr, output="sos"); M, Vb = sosfiltfilt(bp, mix), sosfiltfilt(bp, v)
best = None
for lag in range(int(.23 * sr), int(.27 * sr), 24):
    n = min(len(M) - lag, len(Vb)); a = float(M[lag:lag + n] @ Vb[:n]);  best = max(best or (0, 0), (a, lag))
lag = best[1]; n = min(len(M) - lag, len(Vb)); W = np.zeros_like(M); W[lag:lag + n] = Vb[:n]
w = json.load(open(f"{V}/words.json")); out = []
for x in w:
    a, b = int(x["s"] * sr) + lag, int(x["e"] * sr) + lag; m, s = M[a:b], W[a:b]
    if len(s) < 400: continue
    g = float(m @ s) / max(float(s @ s), 1e-9); res = m - g * s
    out.append((x["w"], round(a / sr, 2), round(10 * np.log10(max((g * g * float(s @ s)), 1e-12) / max(float(res @ res), 1e-12)), 1)))
print("median", np.median([o[2] for o in out]), "dB;", "covered words:", [o for o in out if o[2] < 3])
