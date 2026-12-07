"""JUWWA Voice Engine v2: one designed voice + voice-science shaping + spatial 'dimensions'.
Usage: python3 engine_v2.py RAW.(mp3|wav) OUTDIR [MUSIC.wav|-] [config.json]
Layers:
 1 identity     JUWWA Voice (ElevenLabs designed voice P7JGPaWAuTaglzIKGPxP), eleven_v4 performance tags
 2 shaping      auditory smile (formant x1.04) + charisma melody (pitch range x1.15)  [Praat Change gender]
 3 polish       close-mic warmth, mud cut, presence, air, de-ess, 3:1 compression
 4 dimensions   key words bloom into stereo (+-7 cent doubles, 11/17 ms), questions open into a short plate tail,
                the whispered secret comes close (proximity lift)
 5 mix          score ducked under the voice, -14 LUFS, true peak -1.5 dBTP, mono-safe"""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf, parselmouth
from parselmouth.praat import call

RAW, OUT = sys.argv[1], sys.argv[2]; MUSIC = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
SR = 48000; os.makedirs(OUT, exist_ok=True)
sh = lambda *a: subprocess.run(list(a), check=True)
def ff_af(src, dst, af): sh("ffmpeg", "-v", "error", "-y", "-i", src, "-af", af, "-ar", str(SR), "-ac", "1", dst)

# 0. raw -> mono 48k
raw = f"{OUT}/raw.wav"; sh("ffmpeg", "-v", "error", "-y", "-i", RAW, "-ac", "1", "-ar", str(SR), raw)

# 1. word timestamps (faster-whisper small, numpy input)
from faster_whisper import WhisperModel
a16 = subprocess.run(["ffmpeg", "-v", "error", "-i", raw, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
audio16 = np.frombuffer(a16, np.float32)
model = WhisperModel("small", device="cpu", compute_type="int8")
CFG = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else {}
segs, _ = model.transcribe(audio16, language=CFG.get("lang", "ar"), word_timestamps=True, beam_size=5,
                           initial_prompt=CFG.get("prompt"))
words = [dict(w=w.word.strip(), s=w.start, e=w.end) for sg in segs for w in sg.words]
def norm(t):
    t = re.sub(r"[ً-ْٰـ]", "", t)
    for a, b in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")]:
        t = t.replace(a, b)
    return re.sub(r"[^\w]", "", t).lower()
for w in words: w["n"] = norm(w["w"])
json.dump(words, open(f"{OUT}/words.json", "w"), ensure_ascii=False, indent=0)
def find(keys, exact=False):
    hits = []
    for w in words:
        n = re.sub(r"^(و|ف)?(ال)?", "", w["n"]) if exact else w["n"]
        if any((n == k) if exact else (k in w["n"]) for k in keys): hits.append(w)
    return hits
bloom = find(CFG.get("bloom", ["الشعر", "موصل", "ميه", "مايه", "100", "عازل"]))
quest = find(CFG.get("quest", ["قفازات", "سر", "قفاز"]), exact=True)
if CFG.get("quest_qmark"):                   # only words the transcript ends with "?" (English: "finger?" not "finger,")
    quest = [w for w in quest if "?" in w["w"]] or quest[:1]
def find_phrase(phrase):                     # consecutive words, e.g. "and your finger" -> (first word, last word)
    ks = [norm(k) for k in phrase.split()]
    for i in range(len(words) - len(ks) + 1):
        if all(words[i + j]["n"] == ks[j] for j in range(len(ks))): return words[i], words[i + len(ks) - 1]
    return None
whisper_span = None
if CFG.get("whisper_phrase_start") and CFG.get("whisper_phrase_end"):
    a_, b_ = find_phrase(CFG["whisper_phrase_start"]), find_phrase(CFG["whisper_phrase_end"])
    if a_ and b_: whisper_span = (a_[0]["s"], b_[1]["e"])
else:
    s_ = find(CFG.get("whisper_start", ["والسر"])); e_ = find(CFG.get("whisper_end", ["للكهرباء", "كهرباء"]))
    if s_ and e_: whisper_span = (s_[0]["s"], e_[0]["e"])
if whisper_span: bloom = [w for w in bloom if not (whisper_span[0] <= w["s"] <= whisper_span[1])]

# 2. shaping (duration-preserving, so timestamps stay valid)
snd = parselmouth.Sound(raw)
f0 = snd.to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=400).selected_array["frequency"]; f0 = f0[f0 > 0]
st = 12 * np.log2(f0 / np.median(f0)); raw_range = float(np.percentile(st, 95) - np.percentile(st, 5))
RANGE = float(np.clip(18.0 / raw_range, 1.0, 1.15))   # adaptive: lift to ~18 st melody, never more than x1.15
call(snd, "Change gender", 75, 400, 1.04, 0, RANGE, 1.0).save(f"{OUT}/shaped.wav", "WAV")

# 3. polish
ff_af(f"{OUT}/shaped.wav", f"{OUT}/polished.wav",
      "highpass=f=70,equalizer=f=170:t=q:w=1.0:g=1.5,equalizer=f=330:t=q:w=1.2:g=-2.5,"
      "equalizer=f=3200:t=q:w=1.0:g=2.5,highshelf=f=9500:g=2,deesser=i=0.35:m=0.5:f=0.5,"
      "acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=2")
v, _ = sf.read(f"{OUT}/polished.wav"); n = len(v)

def env(spans, fade=0.015, tail=0.0):
    g = np.zeros(n)
    for s, e in spans:
        a, b = int(max(0, s - fade) * SR), int(min(n / SR, e + tail) * SR)
        if b <= a: continue
        seg = np.ones(b - a); f = max(1, int(fade * SR))
        seg[:f] = np.linspace(0, 1, min(f, len(seg))); seg[-f:] = np.minimum(seg[-f:], np.linspace(1, 0, min(f, len(seg))))
        g[a:b] = np.maximum(g[a:b], seg)
    return g

# 4a. proximity lift on the whispered secret
L = v.copy(); R = v.copy()
if whisper_span:
    ff_af(f"{OUT}/polished.wav", f"{OUT}/prox.wav", "equalizer=f=190:t=q:w=0.9:g=3,highshelf=f=7000:g=1.5")
    p, _ = sf.read(f"{OUT}/prox.wav"); p = p[:n]; gw = env([whisper_span], fade=0.06)
    L = L * (1 - gw) + p * gw; R = R * (1 - gw) + p * gw

# 4b. bloom doubles on key words
def shifted(cents, delay_ms, name):
    ff_af(f"{OUT}/polished.wav", f"{OUT}/{name}.wav", f"rubberband=pitch={2 ** (cents / 1200):.5f},adelay={delay_ms}")
    x, _ = sf.read(f"{OUT}/{name}.wav"); x = np.pad(x, (0, max(0, n - len(x))))[:n]; return x
if bloom:
    gb = env([(w["s"], w["e"]) for w in bloom], fade=0.02, tail=0.12) * 10 ** (-9 / 20)
    L += shifted(7, 11, "dblL") * gb; R += shifted(-7, 17, "dblR") * gb

# 4c. plate tail on question ends (decorrelated synthetic plate, RT60 ~1.1 s)
if quest:
    rng = np.random.default_rng(7); t = np.arange(int(1.4 * SR)) / SR
    def ir(seed):
        r = np.random.default_rng(seed).standard_normal(len(t)) * np.exp(-6.9 * t / 1.1); return r / np.sqrt((r ** 2).sum())
    send = v * env([(max(0, w["e"] - 0.35), w["e"]) for w in quest], fade=0.03)
    from scipy.signal import fftconvolve, butter, sosfilt
    sos = butter(2, [350, 6500], btype="band", fs=SR, output="sos"); send = sosfilt(sos, send)
    g = 10 ** (-13 / 20)
    L += fftconvolve(send, ir(1))[:n] * g; R += fftconvolve(send, ir(2))[:n] * g

voice = np.stack([L, R], 1); voice /= max(1.0, np.abs(voice).max() / 0.95)
sf.write(f"{OUT}/voice_stereo.wav", voice, SR)

# 5. mix with ducked score + soft accent on the number
dur = n / SR + 1.2
if MUSIC:
    sh("ffmpeg", "-v", "error", "-y", "-i", f"{OUT}/voice_stereo.wav", "-stream_loop", "-1", "-i", MUSIC, "-filter_complex",
       f"[1:a]atrim=0:{dur:.2f},afade=t=in:d=0.6,afade=t=out:st={dur - 1.2:.2f}:d=1.2,volume=0.55,aformat=channel_layouts=stereo:sample_rates={SR}[m];"
       f"[0:a]apad=pad_dur=1.2,asplit=2[vo][sc];[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[md];"
       f"[vo][md]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), f"{OUT}/mix.wav")
else:
    sh("ffmpeg", "-v", "error", "-y", "-i", f"{OUT}/voice_stereo.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), f"{OUT}/mix.wav")
print(json.dumps({"words": len(words), "bloom": [w["w"] for w in bloom], "questions": [w["w"] for w in quest],
                  "whisper_span": whisper_span, "dur_s": round(n / SR, 2), "raw_range_st": round(raw_range, 2), "range_factor": round(RANGE, 3)}, ensure_ascii=False))
