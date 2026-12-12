"""R14 «35 تريليون عملية في الثانية» — format E (a number made visible). Apple's stated figure for the Neural Engine of
the A17 Pro (iPhone 15 Pro): up to 35 trillion operations per second. Ladder: every person on Earth (about 8.3 billion,
UN 2026) doing one operation a second needs 35e12 / 8.3e9 = 4,217 s = 70 min 17 s to do what the chip does in one
second; after one minute they have done 1.4% of it. 8 shots in 34 s; no move from R12/R13. NAME FREEZE."""
import os, sys
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import motionkit as mk
from motionkit import Reel, hide, tag, number_roll, crowd_count, race_clock, compare_bars, tone

m = Reel("R14", n_tokens=66)
ws, we = m.ws, m.we
m.music(f"{m.R}/music/score.wav")
m.shots([("sChip", "chip1.mp4"), ("sNight", "night1.mp4"), ("sChip2", "chip2.mp4"), ("sCrowd", "crowd1.mp4"),
         ("sChalk", "chalk.mp4"), ("sClock", "clock.mp4"), ("sCrowd2", "crowd2.mp4"), ("sNight2", "night2.mp4")],
        cut_tokens=(7, 20, 24, 33, 42, 47, 59), min_len=0.8)
c = m.C
L = lambda i: c[i + 1] - c[i]
A = f"{m.HF}/assets"
jobs = [("chip1", "chip", 0.5, L(0) + 0.3, 0.45, 1),
        ("night1", "night", 3.0, L(1) + 0.3, 0.569, 1),
        ("chip2", "chip", 9.5, L(2) + 0.3, 0.62, 1),
        ("crowd1", "crowd", 2.5, L(3) + 0.3, 0.5, 1),
        ("chalk", "chalk", 2.0, L(4) + 0.3, 0.41, 1),
        ("clock", "clock", 3.0, L(5) + 0.3, -1, 1),
        ("crowd2", "crowd", 6.6, (L(6) + 0.3) / 1.25, 0.3, 1.25),
        ("night2", "night", 16.0, L(7) + 0.3, 0.569, 1)]
mk.prep_clips(jobs, f"{m.R}/stock", A)

P = m.palette("futuristic, precise")
print("palette", P["palette"], m.A, m.AL, P["why"])
print("T", m.T, "cuts", c, "shot lengths", [round(b - a, 2) for a, b in zip(c[:-1], c[1:])])
if os.environ.get("STAGE") == "prep":
    sys.exit(0)

m.captions([(0, 3, "hl:1"), (4, 6, "hl:5"), (7, 10, "lo"), (11, 13, "hl:12;lo"), (14, 19, "lo"), (20, 23, ""),
            (24, 27, ""), (28, 32, "hl:31"), (33, 37, ""), (38, 41, "hl:39"), (42, 43, ""), (44, 46, "hl:46"),
            (47, 52, "hl:50"), (53, 58, "hl:58"), (59, 63, "lo"), (64, 65, "hl:65;lo")])
m.add(css="""
#sChip, #sChip2 { filter: brightness(1.1) contrast(1.1); }
#sNight, #sNight2 { filter: brightness(.95) saturate(1.1); }
#sCrowd, #sCrowd2 { filter: brightness(.8) saturate(.9); }
#sChalk { filter: brightness(1.05); }
""")

# S0 the number: 35 rolls up, then the four groups of three zeros drop in while «تريليون» is said
number_roll(m, "nr", 540, 760, 0.12, [ws(2) - 0.1, ws(2) + 0.1, ws(2) + 0.3, ws(2) + 0.5])
hide(m, ["nr"], c[1] - 0.12)
# S1 whose number it is
tag(m, "tChip", "A17 Pro <b>·</b> iPhone 15 Pro", 250, 760, ws(15) - 0.05, ltr=True)
tag(m, "tNe", "16 نواة للذكاء الاصطناعي", 260, 860, ws(13) - 0.05)
hide(m, ["tChip", "tNe"], c[2] - 0.12)
# S3 every person on Earth
crowd_count(m, "cc", 540, 1000, ws(26) - 0.05, c[4] - 0.1, n=20)
# S4 one operation each, every second
tag(m, "tOne", "1 عملية / ثانية لكل إنسان", 230, 1060, ws(36) - 0.05)
hide(m, ["tOne"], c[5] - 0.12)
# S5-S6 the stopwatch of humanity: one minute is 1.4%; the full time is 01:10:17
race_clock(m, "rc", 540, 980, ws(42) + 0.1, ws(43) + 0.4, ws(47), ws(52) + 0.3)
hide(m, ["rc"], c[7] - 0.12)
# S7 the last rung, to scale
compare_bars(m, "cb", 540, 640, [("البشرية كلها", "01:10:17", 1.0), ("الشريحة", "00:00:01", 1 / 4217)], [ws(59) - 0.05, ws(64) - 0.05])

m.punch = {"sChip": (ws(5), 1.08), "sCrowd": (ws(31), 1.08), "sChalk": (ws(39), 1.08), "sNight2": (ws(65), 1.10)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r14"))
assert not clash, f"moves reused from the previous two reels: {clash}"
m.mix()
tl = m.write()
print("moves", tl["moves"]); print("unmatched", m.unmatched())
