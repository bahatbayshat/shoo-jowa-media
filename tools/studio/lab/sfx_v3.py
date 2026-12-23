"""sfx_v3: owned, synthesized product-film sounds (no samples), stereo float 48 kHz, same convention as look_v2.
glass     a layer lifting off: inharmonic glass partials with a soft tail (pitch steps make a rising chord)
touch     a fingertip on glass: a short low thump under a tiny click (feels like a haptic tick)
light_on  a screen or lamp waking: a soft hum that swells, with an airy bloom
power_down a battery losing time: a falling tone that dies
shutter   a camera shutter: two fast noise bursts
Psychology note: each sound starts within one frame (33 ms) of the picture event it belongs to; the ear binds the two as one event."""
import numpy as np
from scipy.signal import butter, sosfilt
SR = 48000
_r = np.random.default_rng(23)


def _st(y, w=0.0):
    y = y / (np.abs(y).max() + 1e-9)
    d = int(w * SR)
    return np.stack([y, np.concatenate([np.zeros(d), y[: len(y) - d]]) if d else y], 1)


def glass(f=1180, dur=1.1, bright=1.0):
    t = np.arange(int(dur * SR)) / SR; y = np.zeros_like(t)
    for k, (m, a, d) in enumerate(((1, 1, 4.2), (2.32, .55, 6.5), (3.93, .34 * bright, 9), (5.41, .2 * bright, 13), (7.2, .1 * bright, 18))):
        y += a * np.sin(2 * np.pi * f * m * t + k) * np.exp(-t * d)
    y += sosfilt(butter(2, [3000, 9000], "band", fs=SR, output="sos"), _r.standard_normal(len(t))) * np.exp(-t * 60) * .5
    return _st(y * np.minimum(t / .002, 1), .0006)


def touch(dur=0.16):
    t = np.arange(int(dur * SR)) / SR
    y = np.sin(2 * np.pi * (150 * t + 40 * (1 - np.exp(-t * 60)) / 60)) * np.exp(-t * 42) + .30 * np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 240)
    return _st(y)


def light_on(dur=1.0, f=110):
    t = np.arange(int(dur * SR)) / SR; e = np.minimum(t / .10, 1) * np.exp(-np.maximum(t - .12, 0) * 3.4)
    y = sum(a * np.sin(2 * np.pi * f * m * t) for m, a in ((1, 1), (2, .5), (3, .32), (5, .14))) * e
    y += sosfilt(butter(2, [1800, 7500], "band", fs=SR, output="sos"), _r.standard_normal(len(t))) * e * .25
    return _st(y, .0004)


def power_down(dur=0.9, f0=520, f1=70):
    t = np.arange(int(dur * SR)) / SR; f = f1 + (f0 - f1) * np.exp(-t * 3.6)
    return _st((np.sin(2 * np.pi * np.cumsum(f) / SR) + .3 * np.sin(4 * np.pi * np.cumsum(f) / SR)) * np.minimum(t / .01, 1) * np.exp(-t * 2.6))


def shutter():
    t = np.arange(int(.16 * SR)) / SR; n = sosfilt(butter(2, [1200, 9000], "band", fs=SR, output="sos"), _r.standard_normal(len(t)))
    return _st(n * (np.exp(-t * 120) + (t > .07) * np.exp(-np.maximum(t - .07, 0) * 90) * .8))
