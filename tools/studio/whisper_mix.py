"""whisper_mix.py rNN : transcript of the final mix (small model) into rNN/whisper.txt"""
import sys, subprocess, numpy as np
from faster_whisper import WhisperModel
r = sys.argv[1]; b = subprocess.run(["ffmpeg", "-v", "error", "-i", f"/home/claude/reel1/{r}/review_copy.mp4", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
seg, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(np.frombuffer(b, np.float32), language="ar", beam_size=5); t = " ".join(s.text.strip() for s in seg); open(f"/home/claude/reel1/{r}/whisper.txt", "w").write(t); print(t)
