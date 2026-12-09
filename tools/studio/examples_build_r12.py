"""R12 «تبلّل هاتفك: تضعه في الأرز؟ صح أم خطأ؟» — format B (myth versus fact, 1/5). Apple's support page says not to
put a wet iPhone in rice (small particles of rice could damage it); what to do instead: tap it gently with the port
facing down, leave it in a dry place with moving air, wait at least 30 minutes before charging, no heat, nothing
pushed into the port. First reel on type system v2; 10 shots in about 32 s; no move from R10/R11.
NAME FREEZE: no channel name anywhere."""
import os, sys
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import motionkit as mk
from motionkit import (Reel, hide, tag, phone_sink, drops_pull, verdict_stamp, particle_stream, big_mark, drip_fall,
                       air_lines, timer_ring, ban_ring, tone, noise, thud, click)

m = Reel("R12", n_tokens=67)
ws, we = m.ws, m.we
m.music(f"{m.R}/music/score.wav")
m.shots([("sWater", "water.mp4"), ("sRice", "rice.mp4"), ("sIph", "iphone.mp4"), ("sPort", "port.mp4"), ("sHand", "hand.mp4"),
         ("sFan", "fan.mp4"), ("sClock", "clock.mp4"), ("sDry", "dryer.mp4"), ("sSwab", "swab.mp4"), ("sChg", "charge.mp4")],
        cut_tokens=(2, 13, 22, 31, 38, 46, 54, 57, 62), min_len=0.8)
c = m.C
L = lambda i: c[i + 1] - c[i]

# ---- footage timing
RING = ws(66) + 0.05        # the green charging ring is on the phone's screen (source 8.55 s)
jobs = [("water", "water", 6.0, (L(0) + 0.3) / 0.66, 0.42, 0.66),         # the phone sinks, 1.5x
        ("rice", "rice", 1.9, (L(1) + 0.3) / 1.5, 0.5, 1.5),               # from where the pile is in focus, slowed
        ("iphone", "iphone", 2.0, L(2) + 0.3, "band", 1),
        ("port", "port", 0.1, (L(3) + 0.3) / 2.6, 0.456, 2.6),            # the empty port, well before the plug arrives at 3.1 s
        ("hand", "hand", 1.0, L(4) + 0.3, -1, 1),
        ("fan", "fan", 4.4, L(5) + 0.3, -1, 1),
        ("clock", "clock", 3.0, L(6) + 0.3, "band", 1),
        ("dryer", "dryer", 5.0, L(7) + 0.3, 0.427, 1),
        ("swab", "swab", 3.4, L(8) + 0.3, -1, 1),
        ("charge", "charge", 8.55 - (RING - c[9]), L(9) + 0.3, 0.727, 1)]
assert all(j[2] >= 0 for j in jobs), [(j[0], round(j[2], 2)) for j in jobs if j[2] < 0]
mk.prep_clips(jobs, f"{m.R}/stock", f"{m.HF}/assets")
P = m.palette("serious, minimal")        # away from R11 electric blue; red for wrong, white for right
print("palette", P["palette"], m.A, m.AL, P["why"])
print("T", m.T, "cuts", c, "shot lengths", [round(b - a, 2) for a, b in zip(c[:-1], c[1:])])
if os.environ.get("STAGE") == "prep":
    sys.exit(0)

m.captions([(0, 1, "hl:0"), (2, 4, "hl:4"), (5, 7, "hl:5;rd:7"), (8, 9, ""), (10, 12, "hl:12"), (13, 13, "rd:13"), (14, 16, "hl:14"),
            (17, 21, "rd:17,18"), (22, 25, "hl:23"), (26, 27, "rd:27"), (28, 30, "hl:30"), (31, 34, "hl:32"), (35, 37, "hl:37"),
            (38, 42, "hl:42"), (43, 45, "hl:45"), (46, 48, "hl:47,48"), (49, 50, ""), (51, 53, "hl:53"), (54, 56, "rd:55,56"),
            (57, 61, "rd:58,59"), (62, 63, "rd:63"), (64, 66, "hl:66")])

m.add(css="""
#sWater { filter: brightness(.88) contrast(1.06) saturate(1.05); }
#sRice { filter: brightness(.84) contrast(1.08); }
#sClock { filter: brightness(.84); }
#sDry { filter: brightness(.9); }
#sFan { filter: brightness(.9) contrast(1.05); }
""")

# S0 hook: the phone is already under water (footage); a splash is heard on frame one
m.sfx(0.03, noise(0.7, 350, 6500, 0.01, 0.6), 0.12); m.sfx(0.05, thud(), 0.5)

# S1 the rice: a phone outline is buried in it, the two answers appear as stamps, then the belief: rice pulls the water in
phone_sink(m, "ps", 540, 880, c[1] + 0.1, ws(5) - 0.12)
verdict_stamp(m, "oY", 300, 1010, ws(5) + 0.02, "صح", ok=True, s=0.62, hold=ws(8) - 0.14)
verdict_stamp(m, "oN", 780, 1010, ws(7) + 0.02, "خطأ", ok=False, s=0.62, hold=ws(8) - 0.14)
drops_pull(m, "dp", 540, 1200, ws(10) - 0.1, c[2] - 0.2, color="#62b8ff", size=1.7)
hide(m, ["dp"], c[2] - 0.12)

# S2 the verdict lands on the phone; the source is named
verdict_stamp(m, "v1", 540, 1380, ws(13) + 0.02, "خطأ", ok=False, s=1.15)
tag(m, "tSrc", "support.apple.com", 268, 640, ws(14) + 0.1, ltr=True)
hide(m, ["v1", "tSrc"], c[3] - 0.12)

# S3 why: fine rice particles get into the port; then the second hook
particle_stream(m, "pt", 686, 925, c[3] + 0.15, ws(28) - 0.05)
hide(m, ["pt"], ws(28) - 0.02, d=0.12)
big_mark(m, "qm", 540, 1330, ws(28) + 0.04)
hide(m, ["qm"], c[4] - 0.12)

# S4 tap it gently, port down: drops leave the bottom end of the phone
drip_fall(m, "df", 735, 1350, [ws(31) + 0.12 + 0.42 * k for k in range(7)], color="#62b8ff", size=1.6)
hide(m, ["df"], c[5] - 0.12)

# S5 a dry place with moving air
air_lines(m, "al", 130, 1190, 820, c[5] + 0.2, c[6] - 0.2)
hide(m, ["al"], c[6] - 0.14)

# S6 wait at least half an hour before charging
timer_ring(m, "tr", 540, 1430, 150, ws(47) - 0.05, ws(50) + 0.32)
hide(m, ["tr"], c[7] - 0.12)

# S7 / S8 no hot air, nothing pushed into the port
ban_ring(m, "b1", 640, 1450, 190, ws(55) - 0.05)
hide(m, ["b1"], c[8] - 0.1)
ban_ring(m, "b2", 700, 1250, 190, ws(58) - 0.02)
hide(m, ["b2"], c[9] - 0.1)

# S9 the two verdicts; the phone charges again on "صح"
verdict_stamp(m, "v2", 660, 770, ws(63) + 0.02, "خطأ", ok=False, s=0.9, hold=ws(64) - 0.12)
verdict_stamp(m, "v3", 660, 770, ws(66) + 0.02, "صح", ok=True, s=1.0)
m.sfx(RING, tone(1046, 0.5, 6, f2=1568), 0.06)

m.punch = {"sRice": (ws(8), 1.10), "sIph": (ws(17), 1.10), "sPort": (ws(28), 1.12), "sHand": (ws(32) + 0.05, 1.10),
           "sFan": (ws(43), 1.09), "sClock": (ws(51), 1.08), "sChg": (RING, 1.10)}

clash = sorted(set(m.moves) & mk.recent_moves(2, before="r12"))
assert not clash, f"moves reused from the previous two reels: {clash}"
m.mix()
tl = m.write()
print("moves", tl["moves"]); print("unmatched", m.unmatched())
print("times", {k: round(v, 2) for k, v in dict(RING=RING, V1=ws(13), Q=ws(28), T=m.T).items()})
print("jobs", [(j[0], round(j[2], 2), round(j[3], 2)) for j in jobs])
