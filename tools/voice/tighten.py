#!/usr/bin/env python3
"""Tighten pauses in a voice take.

Every silence longer than --max seconds is shortened to --keep seconds by cutting
its middle out (the natural decay before the pause and the attack after it stay).
Usage: python3 tighten.py in.wav out.wav [--max 0.33] [--keep 0.30] [--db -42]
"""
import argparse
import numpy as np
import soundfile as sf


def tighten(x, sr, max_s=0.33, keep_s=0.30, db=-42.0):
    hop = int(sr * 0.010)
    n = len(x) // hop
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    ref = np.percentile(rms, 95)
    quiet = 20 * np.log10(rms / ref + 1e-12) < db
    cuts, i = [], 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            dur = (j - i) * hop / sr
            if dur > max_s and i > 0 and j < n:          # never touch the head or the tail
                mid = (i + j) * hop // 2
                drop = int((dur - keep_s) * sr)
                cuts.append((mid - drop // 2, mid - drop // 2 + drop))
            i = j
        else:
            i += 1
    out, pos, fade = [], 0, int(sr * 0.005)
    for a, b in cuts:
        seg = x[pos:a].copy()
        seg[-fade:] *= np.linspace(1, 0, fade)
        out.append(seg)
        pos = b
        x[pos:pos + fade] *= np.linspace(0, 1, fade)
    out.append(x[pos:])
    return np.concatenate(out), cuts


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--max", type=float, default=0.33)
    ap.add_argument("--keep", type=float, default=0.30)
    ap.add_argument("--db", type=float, default=-42.0)
    a = ap.parse_args()
    x, sr = sf.read(a.src)
    if x.ndim > 1:
        x = x.mean(axis=1)
    y, cuts = tighten(x.astype(np.float64), sr, a.max, a.keep, a.db)
    sf.write(a.dst, y, sr, subtype="PCM_16")
    print(f"{len(x) / sr:.2f}s -> {len(y) / sr:.2f}s, {len(cuts)} pauses tightened")
