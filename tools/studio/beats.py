"""Beat grid for cutting on the music.

  python3 beats.py score.wav --json beats.json [--snap 1.2,3.4,7.9] [--tol 0.12]
Writes tempo, every beat, bar starts (every 4th beat) and accents (the strongest onsets),
and prints planned cut times moved onto the nearest beat when one is within the tolerance.
"""
import argparse, json
import numpy as np, librosa


def grid(path):
    y, sr = librosa.load(path, sr=22050, mono=True)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    env = librosa.onset.onset_strength(y=y, sr=sr)
    onsets = librosa.onset.onset_detect(onset_envelope=env, sr=sr, units="time")
    strength = env[librosa.time_to_frames(onsets, sr=sr)] if len(onsets) else np.array([])
    accents = sorted(onsets[strength >= np.percentile(strength, 85)].round(3).tolist()) if len(onsets) else []
    beats = np.round(beats, 3).tolist()
    return {"tempo": round(float(np.atleast_1d(tempo)[0]), 1), "beats": beats, "bars": beats[::4], "accents": accents}


def snap(times, g, tol=0.12):
    """Move each cut to the nearest accent, else beat, when it is within tol seconds."""
    out = []
    for t in times:
        best = t
        for pool in (g["accents"], g["beats"]):
            if pool:
                c = min(pool, key=lambda b: abs(b - t))
                if abs(c - t) <= tol:
                    best = c
                    break
        out.append(round(best, 3))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio"); ap.add_argument("--json"); ap.add_argument("--snap", default="")
    ap.add_argument("--tol", type=float, default=0.12)
    a = ap.parse_args()
    g = grid(a.audio)
    print(f"tempo {g['tempo']} bpm, {len(g['beats'])} beats, {len(g['accents'])} accents")
    if a.snap:
        cuts = [float(x) for x in a.snap.split(",") if x.strip()]
        print("snapped cuts:", snap(cuts, g, a.tol))
    if a.json:
        json.dump(g, open(a.json, "w"))
