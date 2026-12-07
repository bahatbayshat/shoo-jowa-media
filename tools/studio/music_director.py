"""JUWWA music director: build and measure a professional music integration for every video.

1. brief(timeline)   -> an ElevenLabs music prompt whose sections are timed to this edit (hook, whisper drop,
                        reveal impact, build, loop ending), so every reel gets its own score shape.
2. score(track, ...) -> measured fit of one candidate track:
     beat_cut   share of the edit's cuts that land within +-80 ms of a beat (best start offset searched)
     energy_fit correlation between the music's loudness contour and the edit's intensity curve
     section    seconds from each key moment (reveal, whisper start/end) to the nearest music boundary
     clarity    dB by which the voice exceeds the ducked music in the 1-4 kHz speech band while speaking
     loop       how similar the last second sounds to the first (seamless replay)
     vocals     words detected by Whisper (any word rejects the track)
3. pick(tracks, ...) -> ranked tracks, best start offset, verdict.

timeline.json: {"T": 42.4, "cuts": [...], "whisper": [a, b], "hits": [t, ...]}  (hits = reveals / impacts)

CLI
  python3 music_director.py brief timeline.json [--bpm 104] [--mood "tense, modern"]
  python3 music_director.py pick timeline.json voice.wav m0.wav m1.wav ... [--json out.json]
"""
import argparse, json, subprocess, sys
import numpy as np, soundfile as sf
import librosa

SR = 22050


def load(p, sr=SR):
    y, _ = librosa.load(p, sr=sr, mono=True)
    return y


def intensity_curve(tl, fps=10):
    """What the edit asks of the music, 0..1 per 0.1 s: steady base, a dip under the whisper,
    a spike decaying after each hit, small lifts on cuts, a lift into the loop ending."""
    n = int(tl["T"] * fps) + 1
    t = np.arange(n) / fps
    c = np.full(n, 0.6)
    if tl.get("whisper"):
        a, b = tl["whisper"]
        c[(t >= a) & (t <= b)] = 0.15
    for h in tl.get("hits", []):
        c += 0.4 * np.exp(-np.maximum(0, t - h) / 1.5) * (t >= h)
    for k in tl.get("cuts", [])[1:-1]:
        c += 0.08 * np.exp(-np.abs(t - k) / 0.3)
    c[t > tl["T"] - 1.5] += 0.1
    return np.clip(c, 0, 1)


def boundaries(y, sr=SR):
    """Times where the music's loudness changes sharply (drops, impacts, section changes)."""
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    db = librosa.amplitude_to_db(rms + 1e-6)
    tt = librosa.frames_to_time(np.arange(len(db)), sr=sr, hop_length=512)
    k = max(1, int(0.5 * sr / 512))
    sm = np.convolve(db, np.ones(k) / k, mode="same")
    d = np.abs(sm[2 * k:] - sm[:-2 * k])                 # change across ~1 s
    idx = [i for i in range(1, len(d) - 1) if d[i] > 4 and d[i] >= d[i - 1] and d[i] >= d[i + 1]]
    return [float(tt[i + k]) for i in idx], tt, db


def vocals(path):
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return None
    a16 = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                       capture_output=True).stdout, np.float32)
    m = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(a16, beam_size=1, vad_filter=True)
    return " ".join(s.text for s in segs).strip()


def score(track, tl, voice=None, duck_gain=0.40, duck_depth=0.55):
    y = load(track)
    T = tl["T"]
    tempo, beats = librosa.beat.beat_track(y=y, sr=SR, units="time")
    tempo = float(np.atleast_1d(tempo)[0])
    period = 60 / tempo if tempo > 0 else 0.5
    cuts = np.array(tl.get("cuts", [])[1:-1])
    # best start offset (music time at video t=0) within one beat: maximise cuts within +-80 ms of a beat
    best = (0.0, -1.0, 9.9)
    for off in np.arange(0, period, 0.01):
        bt = beats - off
        bt = bt[(bt >= 0) & (bt <= T)]
        if len(bt) == 0 or len(cuts) == 0:
            continue
        err = np.array([np.min(np.abs(bt - c)) for c in cuts])
        share = float((err <= 0.08).mean())
        if share > best[1] or (share == best[1] and err.mean() < best[2]):
            best = (float(off), share, float(err.mean()))
    off, beat_cut, beat_err = best
    # energy contour vs the edit's intensity
    fps = 10
    want = intensity_curve(tl, fps)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=SR // fps)[0]
    have = librosa.amplitude_to_db(rms + 1e-6)
    i0 = int(off * fps)
    have = have[i0:i0 + len(want)]
    if len(have) < len(want):
        have = np.pad(have, (0, len(want) - len(have)), mode="edge")
    k = 10
    hs = np.convolve(have, np.ones(k) / k, mode="same")
    energy_fit = float(np.corrcoef(hs, want)[0, 1]) if hs.std() > 0 else 0.0
    # section boundaries near the key moments
    bnd, _, _ = boundaries(y)
    bnd = np.array([b - off for b in bnd if 0 <= b - off <= T])
    keys = list(tl.get("hits", [])) + list(tl.get("whisper", []))
    section = [round(float(np.min(np.abs(bnd - k))), 2) if len(bnd) else None for k in keys]
    # voice clarity in the 1-4 kHz band while speaking, after the planned ducking
    clarity = None
    if voice:
        v = load(voice)
        n = min(len(v), len(y) - int(off * SR), int(T * SR))
        m = y[int(off * SR):int(off * SR) + n]; v = v[:n]
        S_v = np.abs(librosa.stft(v, n_fft=2048, hop_length=512)); S_m = np.abs(librosa.stft(m, n_fft=2048, hop_length=512))
        f = librosa.fft_frequencies(sr=SR, n_fft=2048); band = (f >= 1000) & (f <= 4000)
        ve = S_v[band].sum(0); me = S_m[band].sum(0)
        speaking = ve > np.percentile(ve, 60)
        gain = duck_gain * (1 - duck_depth)
        if speaking.any():
            clarity = float(np.median(20 * np.log10((ve[speaking] + 1e-9) / (me[speaking] * gain + 1e-9))))
    # loop: last second vs first second (MFCC means, cosine)
    a = y[int(off * SR):int((off + 1) * SR)]; b = y[int((off + T - 1) * SR):int((off + T) * SR)]
    loop = None
    if len(a) > SR // 2 and len(b) > SR // 2:
        ma = librosa.feature.mfcc(y=a, sr=SR, n_mfcc=13).mean(1); mb = librosa.feature.mfcc(y=b, sr=SR, n_mfcc=13).mean(1)
        loop = float(np.dot(ma, mb) / (np.linalg.norm(ma) * np.linalg.norm(mb) + 1e-9))
    long_enough = len(y) / SR >= T + off - 0.05
    words = vocals(track)
    total = (2.0 * beat_cut + 2.0 * max(0.0, energy_fit) + (0.5 if loop and loop > 0.95 else 0)
             + (1.0 if clarity is not None and clarity >= 12 else 0) - (0 if long_enough else 3) - (5 if words else 0)
             - 0.2 * sum(min(s, 3) for s in section if s is not None) / max(1, len(section)))
    return {"track": track, "tempo": round(tempo, 1), "offset_s": round(off, 2), "beat_cut": round(beat_cut, 2),
            "beat_err_s": round(beat_err, 3), "energy_fit": round(energy_fit, 2), "section_dist_s": section,
            "clarity_db": None if clarity is None else round(clarity, 1), "loop": None if loop is None else round(loop, 3),
            "long_enough": long_enough, "vocals": words or "", "score": round(total, 3)}


def pick(tl, voice, tracks):
    res = sorted((score(t, tl, voice) for t in tracks), key=lambda r: r["score"], reverse=True)
    best = res[0]
    verdict = []
    if best["vocals"]:
        verdict.append("REJECT: vocals in every candidate")
    if best["beat_cut"] < 0.5:
        verdict.append("WARN: fewer than half the cuts sit on a beat; snap cuts or regenerate")
    if best["clarity_db"] is not None and best["clarity_db"] < 12:
        verdict.append("WARN: voice clarity under 12 dB in the speech band; duck deeper or EQ the music")
    if best["energy_fit"] < 0.2:
        verdict.append("WARN: music energy does not follow the edit; regenerate with brief()")
    return {"best": best, "ranked": res, "verdict": verdict or ["OK"]}


def brief(tl, bpm=104, mood="modern, curious, cinematic electronic"):
    T = tl["T"]
    parts = [f"Instrumental only, no vocals, no choir, no spoken words. {int(round(T + 2))} seconds. {mood}. {bpm} BPM, "
             "clean uncluttered mix that leaves the 1-4 kHz band open for a narrator."]
    hook_end = tl["cuts"][1] if len(tl.get("cuts", [])) > 1 else 3
    parts.append(f"0-{hook_end:.0f} s: an immediate, intriguing motif from the first beat, no intro.")
    if tl.get("whisper"):
        a, b = tl["whisper"]
        parts.append(f"{a:.0f}-{b:.0f} s: sudden drop to near silence, only a soft low drone.")
    for h in tl.get("hits", [])[:3]:
        parts.append(f"{h:.0f} s: a punchy impact and lift in energy.")
    parts.append(f"{max(0, T - 8):.0f}-{T - 1:.0f} s: tension rises with a filtered riser.")
    parts.append(f"ends at {T:.0f} s on an unresolved chord that loops back seamlessly to the opening motif.")
    return " ".join(parts)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("brief"); a.add_argument("timeline"); a.add_argument("--bpm", type=int, default=104); a.add_argument("--mood")
    b = sub.add_parser("pick"); b.add_argument("timeline"); b.add_argument("voice"); b.add_argument("tracks", nargs="+"); b.add_argument("--json")
    args = ap.parse_args()
    tl = json.load(open(args.timeline))
    if args.cmd == "brief":
        print(brief(tl, args.bpm, args.mood or "modern, curious, cinematic electronic"))
    else:
        r = pick(tl, args.voice, args.tracks)
        for x in r["ranked"]:
            print(f"{x['track'].split('/')[-1]:10s} score {x['score']:6.2f} beat_cut {x['beat_cut']} err {x['beat_err_s']} "
                  f"energy {x['energy_fit']} clarity {x['clarity_db']} loop {x['loop']} sections {x['section_dist_s']} vocals {x['vocals']!r}")
        print("best:", r["best"]["track"], "offset", r["best"]["offset_s"], "|", "; ".join(r["verdict"]))
        if args.json:
            json.dump(r, open(args.json, "w"), indent=1)
