"""R16 «هاتفك يعرف مكانك بلا إنترنت؟» — G slot fallback (no news item passed) -> bench format "second-person journey":
you are a GPS signal. Sources: gps.gov (20,200 km), USCG NAVCEN (time delay -> range, four satellites), NOAA + Penn State
(receivers only listen), Google Maps Help (offline maps). 8 shots in ~40.5 s; one 3D render shot (satellite, S2).
New moves: signal_beam, range_rings. No move from R14/R15. NAME FREEZE."""
import os, sys
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import motionkit as mk
from motionkit import Reel, hide, tag, sound_arcs, signal_beam, range_rings

m = Reel("R16", n_tokens=81)
ws, we = m.ws, m.we
m.music(f"{m.R}/music/score.wav")
m.shots([("sMaps", "maps.mp4"), ("sSat", "sat.mp4"), ("sStars", "stars.mp4"), ("sClock", "clock.mp4"), ("sView", "view.mp4"),
         ("sSky", "sky.mp4"), ("sRemote", "remote.mp4"), ("sCar", "car.mp4")],
        cut_tokens=(7, 19, 31, 41, 49, 58, 66), min_len=0.8)
c = m.C
L = lambda i: c[i + 1] - c[i]
A = f"{m.HF}/assets"
jobs = [("maps", "maps", 2.0, L(0) + 0.3, 0.29, 1),
        ("sat", "sat", 3.0, L(1) + 0.3, 0.92, 1),
        ("stars", "stars", 0.0, min(6.8, L(2) + 0.3), 0.6, 1),
        ("clock", "clock", 2.0, L(3) + 0.3, 0.73, 1),
        ("view", "view", 1.0, L(4) + 0.3, 0.02, 1),
        ("sky", "stars2", 4.0, L(5) + 0.3, 0.5, 1),
        ("remote", "remote", 2.0, L(6) + 0.3, 0.68, 1),
        ("car", "car", 2.0, L(7) + 0.3, 0.13, 1)]
mk.prep_clips(jobs, f"{m.R}/stock", A)

P = m.palette("warm, golden, journey, discovery")
print("palette", P["palette"], m.A, m.AL, P["why"])
print("T", m.T, "cuts", c, "shot lengths", [round(b - a, 2) for a, b in zip(c[:-1], c[1:])])
if os.environ.get("STAGE") == "prep":
    sys.exit(0)

m.captions([(0, 2, "hl:2"), (3, 6, "hl:6"), (7, 9, "hl:9"), (10, 13, ""), (14, 18, "hl:16"), (19, 21, ""), (22, 25, "hl:25"),
            (26, 30, ""), (31, 34, "hl:33"), (35, 36, ""), (37, 40, "hl:37"), (41, 44, ""), (45, 48, "hl:48"),
            (49, 53, "hl:50"), (54, 57, ""), (58, 62, "rd:59"), (63, 65, "hl:65"), (66, 71, "hl:71"),
            (72, 76, "hl:73"), (77, 80, "")])
m.add(css="""
#sStars, #sSky { filter: brightness(1.2) contrast(1.08); }
#sSat { filter: brightness(1.15); }
#sCar { filter: brightness(1.1) saturate(1.05); }
""")

# S2 the satellite: altitude + source
tag(m, "tAlt", "20,200 km", 330, 1330, ws(16) - 0.05, ltr=True)
tag(m, "tSrc1", "gps.gov", 120, 1430, ws(16), ltr=True)
hide(m, ["tAlt", "tSrc1"], c[2] - 0.12)
# S3 one trip: the pulse falls from the sky to the phone; the readout counts to 67 ms
signal_beam(m, "sb", 880, 640, 520, 1440, ws(20), ws(25) - ws(20) + 0.3, ms_to=67)
tag(m, "tCalc", "20,200 km ÷ 299,792 km/s", 120, 1560, ws(26), ltr=True)
hide(m, ["sbL", "sbT", "tCalc"], c[3] - 0.12)
# S4 what the signal carries
tag(m, "tCarry", "مكان القمر + وقت الخروج", 140, 1420, ws(35) - 0.05)
hide(m, ["tCarry"], c[4] - 0.12)
# S5 time -> distance
tag(m, "tForm", "المسافة = سرعة الضوء × زمن الرحلة", 110, 1420, ws(45) - 0.1)
tag(m, "tSrc2", "USCG NAVCEN", 110, 1530, ws(46), ltr=True)
hide(m, ["tForm", "tSrc2"], c[5] - 0.12)
# S6 four satellites, four range circles, one point
range_rings(m, "rr", [(170, 660), (930, 620), (200, 1120), (920, 1060)], (560, 1400), ws(50) - 0.05, stagger=0.42, grow=0.75)
hide(m, ["rr"], c[6] - 0.12)
# S7 the phone only listens
sound_arcs(m, "sa", 575, 1440, ws(63) - 0.1, c[7] - 0.2, n=3, r0=330, r1=150, period=1.0)
# S8 the map is the part that needs data
tag(m, "tMap", "الخريطة: إنترنت أو نسخة محمّلة", 110, 1420, ws(73) - 0.05)
tag(m, "tSrc3", "Google Maps Help", 110, 1530, ws(76), ltr=True)

m.punch = {"sSat": (ws(16), 1.08), "sClock": (ws(37), 1.08), "sRemote": (ws(65), 1.08), "sCar": (ws(76), 1.07)}
clash = sorted(set(m.moves) & mk.recent_moves(2, before="r16"))
assert not clash, f"moves reused from the previous two reels: {clash}"
m.mix()
tl = m.write()
print("moves", tl["moves"]); print("unmatched", m.unmatched())
