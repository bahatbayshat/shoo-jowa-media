#!/usr/bin/env python3
"""Integration test: the Look v2 production path on an unchanged motionkit Reel (R16's script, voice and clips),
written to a scratch project (/home/claude/hf/rnd_glue) and a scratch reel dir, rendering only 0-6 s.
Proves: grade_clips, captions_v2 (instead of m.captions), headline, gl_bridge with b_span, sfx_to_reel,
m.mix(seed_whoosh=False), m.write(), upgrade() (plugins, fonts, eases, bridge video, no cut flash)."""
import os, shutil, subprocess, sys, time
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab")
import motionkit as mk
import look_v2 as L
from motionkit import Reel

HF = "/home/claude/hf/rnd_glue"; RD = "/home/claude/reel1/studio_rnd/glue_r16"
os.makedirs(f"{HF}/assets", exist_ok=True); os.makedirs(f"{RD}/music", exist_ok=True)
for f in ("hyperframes.json", "package.json"):
    shutil.copy(f"/home/claude/hf/r16/{f}", f"{HF}/{f}")
shutil.copy("/home/claude/reel1/r16/script_tagged.txt", f"{RD}/script_tagged.txt")
shutil.copy("/home/claude/reel1/r16/music/score.wav", f"{RD}/music/score.wav")
shutil.copy("/home/claude/hf/r16/assets/gsap.min.js", f"{HF}/assets/gsap.min.js")
names = ["maps", "sat", "stars", "clock", "view", "sky", "remote", "car"]
for n in names[:2]:                                   # the test renders 0-6 s: only the first two shots matter
    shutil.copy(f"/home/claude/hf/r16/assets/{n}.mp4", f"{HF}/assets/{n}.mp4")
for n in names[2:]:
    shutil.copy(f"/home/claude/hf/r16/assets/{n}.mp4", f"{HF}/assets/{n}.mp4")

t = time.time()
m = Reel("R16", n_tokens=81, hf=HF, rdir=RD, vo="/home/claude/voicelab/r16/out")
ws = m.ws
m.music(f"{RD}/music/score.wav")
m.shots([("sMaps", "maps.mp4"), ("sSat", "sat.mp4"), ("sStars", "stars.mp4"), ("sClock", "clock.mp4"), ("sView", "view.mp4"),
         ("sSky", "sky.mp4"), ("sRemote", "remote.mp4"), ("sCar", "car.mp4")], cut_tokens=(7, 19, 31, 41, 49, 58, 66), min_len=0.8)
c = m.C
L.grade_clips(f"{HF}/assets", names[:2], "/home/claude/reel1/studio_rnd/work/hald_v2.png", dur=None)
# palette without touching tools/radar_state/palette_log.json (m.palette() logs; a test must not)
m.PAL = {"palette": "test-vermilion"}; m.A, m.AS, m.AL = "#ff7448", "#ffd9c6", "#ff4d5e"; m.ar, m.alr = "255,116,72", "255,77,94"
# hook headline (tokens 0-6), then v2 captions from token 7 on
tok = lambda i: m.TOK[i].replace("*", "").rstrip(".،…")
h_html, h_js = L.headline("h0", [([(tok(i), ws(i)) for i in (0, 1, 2)], 104), ([(tok(i), ws(i)) for i in (3, 4, 5)], 86),
                                 ([(tok(6), ws(6))], 210)], y=350, accent={tok(6)}, t_out=c[1] - 0.4)
m.add(html=h_html, js=h_js)
G = [(7, 9, "hl:9"), (10, 13, ""), (14, 18, "hl:16"), (19, 21, ""), (22, 25, "hl:25"), (26, 30, ""), (31, 34, "hl:33"), (35, 36, ""),
     (37, 40, "hl:37"), (41, 44, ""), (45, 48, "hl:48"), (49, 53, "hl:50"), (54, 57, ""), (58, 62, "rd:59"), (63, 65, "hl:65"),
     (66, 71, "hl:71"), (72, 76, "hl:73"), (77, 80, "")]
L.captions_v2(m, G)
# one designed transition at the first cut (maps -> sat), 0.5 s
d = 0.5; cut = c[1]
info = L.gl_bridge(f"{HF}/assets/maps.mp4", cut - d / 2, f"{HF}/assets/sat.mp4", 0.0, d, "CrossZoom", f"{HF}/assets/br1.mp4",
                   params={"strength": 0.35}, b_span=d / 2)
L.sfx_to_reel(m, cut - d / 2 - 0.12, L.whoosh(0.75, 0.55), 0.8)
L.sfx_to_reel(m, ws(6), L.sub_hit(), 0.9)
m.mix(seed_whoosh=False)
m.write(extra_timeline={"type": "look-v2-test"})
L.upgrade(HF, extra_videos=[("br1", "br1.mp4", cut - d / 2, d)], accent=m.A)
env = dict(os.environ, HYPERFRAMES_CHROME_PATH="/usr/bin/google-chrome", HYPERFRAMES_NO_TELEMETRY="1")
lint = subprocess.run(["npx", "hyperframes", "lint", HF], env=env, cwd=HF, capture_output=True, text=True)
print("lint:", (lint.stdout + lint.stderr)[-800:])
t1 = time.time()
r = subprocess.run(["npx", "hyperframes", "render", HF, "-o", "/home/claude/reel1/studio_rnd/proofs/glue_test_0-6s.mp4", "--start", "0",
                    "--end", "6", "--quiet"], env=env, cwd=HF, capture_output=True, text=True)
print("render rc", r.returncode, (r.stdout + r.stderr)[-600:])
print({"bridge": info, "render_s": round(time.time() - t1, 1), "total_s": round(time.time() - t, 1)})
