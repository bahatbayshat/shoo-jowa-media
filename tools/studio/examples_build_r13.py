"""R13 «ما هذا الثقب الصغير في هاتفك؟» — format F (guess: options + countdown, reveal, one line of why, the next
item teased). The tiny hole beside the rear camera is a microphone (Apple: iPhone has several microphones; iFixit:
the rear microphone works with the rear camera when you film). Samsung: the SIM-tray hole and the microphone hole are
often near each other, the SIM hole is usually larger and has a small indentation for the pin, and a pin in the
microphone hole can damage internal parts. 7 shots in about 30 s; no move from R11/R12.
NAME FREEZE: no channel name anywhere."""
import json, os, subprocess, sys
import numpy as np
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import motionkit as mk
from motionkit import (Reel, hide, tag, spot_ring, option_tiles, sound_arcs, edge_diagram, status_dot, tone, noise, click)

m = Reel("R13", n_tokens=54)
ws, we = m.ws, m.we
m.music(f"{m.R}/music/score.wav")
m.shots([("sCam", "cam1.mp4"), ("sCam2", "cam2.mp4"), ("sFilm", "film.mp4"), ("sPin", "pin.mp4"), ("sSim", "sim.mp4"),
         ("sCards", "cards.mp4"), ("sNext", "cafe.mp4")],
        cut_tokens=(6, 15, 25, 30, 39, 48), min_len=0.8)
c = m.C
L = lambda i: c[i + 1] - c[i]
A = f"{m.HF}/assets"

# ---- footage
SS1, SS2 = 0.8, 6.0                                   # cam clip: shot 1 zoomed on the camera island, shot 2 wider
CROP1 = (1080, 1920, 1284, 100)                       # w, h, x, y in the 3840x2160 source -> 1080x1920 (1:1 pixels)
jobs = [("cam2", "cam", SS2, L(1) + 0.3, 0.492, 1),
        ("film", "film", 2.0, L(2) + 0.3, 0.555, 1),
        ("sim", "sim", 0.0, L(4) + 0.3, 0.588, 1),
        ("cards", "cards", 3.0, L(5) + 0.3, -1, 1),
        ("cafe", "cafe", 6.0, L(6) + 0.3, 0.683, 1)]
mk.prep_clips(jobs, f"{m.R}/stock", A)
w1, h1, x1, y1 = CROP1
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{SS1}", "-t", f"{L(0) + 0.3:.3f}", "-i", f"{m.R}/stock/cam.mov", "-an",
                "-vf", f"crop={w1}:{h1}:{x1}:{y1},scale=1080:1920:flags=lanczos,fps=30,setsar=1",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", f"{A}/cam1.mp4"], check=True)
# the pin photo (still, 2.3 s): a 1.33x crop around the pin, the frame kept alive by the shot's push-in
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-i", f"{m.R}/stock/pin.jpg", "-vf",
                f"crop=675:1200:732:400,scale=1080:1920:flags=lanczos,format=yuv420p,loop=-1:1,trim=duration={L(3) + 0.3:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", f"{A}/pin.mp4"], check=True)

TR = np.array(json.load(open(f"{m.R}/cam_track.json")))   # (source t, x, y, score): the microphone dot, template-tracked


def dot(src_t):
    i = int(np.argmin(np.abs(TR[:, 0] - src_t)))
    return float(TR[i, 1]), float(TR[i, 2])


def mic1(t):                                          # output position in shot 1 (zoomed crop)
    x, y = dot(SS1 + t)
    return (x - x1) * 1080 / w1, (y - y1) * 1920 / h1


def mic2(t):                                          # output position in shot 2 (full-height crop at fx 0.492)
    x, y = dot(SS2 + t - c[1])
    x0 = (3840 - 1215) * 0.492
    return (x - x0) * 1080 / 1215, y * 1920 / 2160


def follow(id, f, t0, t1, step=0.2):
    """Keep a graphic on a tracked point: x/y offsets from its position at t0, in steps."""
    bx, by = f(t0); t = t0; js = []
    while t < t1 - 1e-6:
        d = min(step, t1 - t); x, y = f(t + d)
        js.append(f'tl.to("#{id}",{{x:{x - bx:.1f},y:{y - by:.1f},duration:{d:.3f},ease:"none"}},{t:.3f});')
        t += d
    m.add("", js)
    return bx, by


P = m.palette("fun, kinetic")                          # away from R12 white-steel and R11 electric blue
print("palette", P["palette"], m.A, m.AL, P["why"])
print("T", m.T, "cuts", c, "shot lengths", [round(b - a, 2) for a, b in zip(c[:-1], c[1:])])
print("mic1 at 0.8/2.0", [tuple(round(v) for v in mic1(t)) for t in (0.8, 2.0)], "mic2 at pick", tuple(round(v) for v in mic2(ws(14))))
if os.environ.get("STAGE") == "prep":
    sys.exit(0)

m.captions([(0, 2, "hl:2"), (3, 5, "hl:3"), (6, 8, ""), (9, 10, ""), (11, 12, "hl:12"), (13, 14, "hl:14"),
            (15, 19, "lo"), (20, 22, "hl:21;lo"), (23, 24, "hl:24;lo"), (25, 27, ""), (28, 29, "rd:28"), (30, 31, "hl:30"),
            (32, 34, "hl:32"), (35, 38, "rd:37"), (39, 41, "hl:41"), (42, 43, ""), (44, 47, "hl:45"), (48, 49, "lo"),
            (50, 53, "hl:53;lo")])

m.add(css="""
#sCam, #sCam2 { filter: brightness(1.12) contrast(1.08) saturate(1.1); }
#sFilm { filter: brightness(.9); }
#sCards { filter: brightness(.82) saturate(.9); }
#sSim { filter: brightness(1.05) contrast(1.05); }
""")

# S0 hook: the tiny hole is found, then followed while the phone moves in the hand
m.sfx(0.02, tone(1760, 0.18, 20), 0.05)
spot_ring(m, "rg1", *mic1(ws(2) - 0.05), 70, ws(2) - 0.05, c[1] - 0.08)
follow("rg1", mic1, ws(2) - 0.05, c[1] - 0.08)

# S1 the guess: three answers with a countdown; on «ميكروفون» the right one lights up and the hole is ringed again
option_tiles(m, "op", 145, 1200, [("reset", "إعادة ضبط"), ("vent", "تهوية"), ("mic", "ميكروفون")],
             [ws(6) - 0.05, ws(9) - 0.05, ws(11) - 0.05], ws(14) - 0.02, 2)
spot_ring(m, "rg2", *mic2(ws(14)), 58, ws(14), c[2] - 0.08)
follow("rg2", mic2, ws(14), c[2] - 0.08)
hide(m, ["op"], c[2] - 0.12)

# S2 more than one microphone: the one on the back takes in what is in front of the camera
sound_arcs(m, "sa", 540, 560, ws(20) - 0.1, c[3] - 0.1)
tag(m, "tMic", "سفلي <b>·</b> أمامي <b>·</b> خلفي", 250, 1290, ws(17) - 0.05)
hide(m, ["tMic"], c[3] - 0.12)

# S3-S5 the drawn edge: the pin is refused by the microphone hole; the SIM hole is larger and has a recess
edge_diagram(m, "ed", 135, 1180, c[3] + 0.08, ws(35), ws(32) - 0.05, ws(37), ws(41), ws(45), ws(47) - 0.05)
tag(m, "tSrc", "samsung.com", 345, 1035, ws(30), ltr=True)
hide(m, ["tSrc"], c[5] - 0.12)
hide(m, ["ed"], c[6] - 0.12)

# S6 the next item: a green light switches on at the top of a phone that is filming
status_dot(m, "gd", 775, 335, ws(52) - 0.05)

m.punch = {"sFilm": (ws(22), 1.08), "sSim": (ws(37), 1.08), "sCards": (ws(41), 1.08), "sNext": (ws(52), 1.10)}

clash = sorted(set(m.moves) & mk.recent_moves(2, before="r13"))
assert not clash, f"moves reused from the previous two reels: {clash}"
m.mix()
tl = m.write()
print("moves", tl["moves"]); print("unmatched", m.unmatched())
print("jobs", [(j[0], round(j[2], 2), round(j[3], 2)) for j in jobs])
