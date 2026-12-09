"""R11 «لماذا يتباطأ شحن هاتفك بعد 80٪؟» — two-stage charging: full current up to about 80 %, then the phone itself
eases the current (trickle), because a battery that sits full ages faster; heat can stop it at 80 %, Optimized
Battery Charging waits at 80 % overnight, and iPhone 15 and later let you set the limit yourself.
Signature object: one battery bar that races to 80 %, crawls the last four cells, waits, and takes a limit knob.
Built on motionkit; every move is new (none from R09/R10). NAME FREEZE: no channel name anywhere."""
import sys
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import motionkit as mk
from motionkit import (Reel, hide, tag, energy_dash, battery_bar, cross_out, slow_chevrons, current_bars, life_bar,
                       slot_grid, thermo_rise, week_dots, shield_draw, tone, noise, thud, click)

m = Reel("R11", n_tokens=86)
ws, we = m.ws, m.we
m.music(f"{m.R}/music/score.wav")
m.shots([("sHook", "hookA.mp4"), ("sNotice", "notice.mp4"), ("sChg", "charger.mp4"), ("sCab", "cable.mp4"), ("sBrake", "brake.mp4"),
         ("sFlow", "flow.mp4"), ("sDrip", "drip.mp4"), ("sFull", "full.mp4"), ("sPark1", "park1.mp4"), ("sPark2", "park2.mp4"),
         ("sHeat", "heat.mp4"), ("sNight", "night.mp4"), ("sOff", "off.mp4"), ("sMorn", "morning.mp4"), ("sSet", "iphone.mp4"),
         ("sTog", "toggles.mp4"), ("sProt", "protect.mp4"), ("sLoop", "hookL.mp4")],
        cut_tokens=(5, 14, 16, 18, 22, 27, 32, 38, 44, 47, 54, 60, 63, 67, 71, 76, 81), min_len=0.8)
c = m.C
L = lambda i: c[i + 1] - c[i]                                  # length of shot i

# ---- footage timing: the action in each clip lands on its word (source seconds measured on frame strips)
PULL = ws(15) + 0.10        # charger yanked out (source 6.45 s)
PRESS = ws(20) + 0.05       # shoe lands on the brake pedal (source 7.75 s)
DROP1 = ws(30) + 0.10       # first drop leaves the tap (source 5.58 s); the next one follows 0.98 s later at k = 1.36
DROP2 = DROP1 + (6.30 - 5.58) * 1.36
LAMP = ws(60) + 0.15        # bedside lamp goes off (source 10.95 s)
LIFT = ws(66)               # hand lifts the phone (source 3.80 s)
FLIP = ws(72)               # first toggle flips (source 2.00 s); the next at 2.80, 3.65, 4.40 s, clip sped up to k = 0.86
FLIPS = [FLIP + (s - 2.0) * 0.86 for s in (2.0, 2.8, 3.65, 4.4)]
FULL = ws(80) + 0.10        # the green battery on the pad is completely filled (source 18.0 s)
PLUG = 0.62                 # hook: the cable is in (source 4.5 s; hook.mp4 starts at source 3.0 s, hookA at 3.9 s)
jobs = [("hook", "hook", 3.0, 9.5, 0.48, 1),
        ("notice", "notice", 6.3, L(1) + 0.35, 0.38, 1),
        ("charger", "charger", 6.45 - (PULL - c[2]), L(2) + 0.3, -1, 1),
        ("cable", "cable", 9.2, L(3) + 0.3, 0.45, 1),
        ("brake", "brake", 7.75 - (PRESS - c[4]), L(4) + 0.3, 0.20, 1),
        ("flow", "flow", 0.4, L(5) + 0.3, 0.17, 1),
        ("drip", "drip", 5.58 - (DROP1 - c[6]) / 1.36, (L(6) + 0.3) / 1.36, -1, 1.36),
        ("full", "level", 0.0, (L(7) + 0.3) / 4, "band", 4),
        ("park1", "park1", 0.3, L(8) + 0.3, -1, 1),
        ("park2", "park2", 1.0, L(9) + 0.3, -1, 1),
        ("heat", "heat", 1.0, L(10) + 0.3, 0.62, 1),
        ("night", "night", 2.9, L(11) + 0.3, 0.37, 1),
        ("off", "night", 10.95 - (LAMP - c[12]), L(12) + 0.3, 0.05, 1),
        ("morning", "morning", 3.80 - (LIFT - c[13]), L(13) + 0.3, 0.46, 1),
        ("iphone", "morning", 4.2, (L(14) + 0.3) / 2, 0.28, 2),      # same phone held in the hand, tighter and at half speed
        ("toggles", "alarms", 2.0 - (FLIP - c[15]) / 0.86, (L(15) + 0.3) / 0.86, 0.88, 0.86),
        ("protect", "pad", 18.0 - (FULL - c[16]), L(16) + 0.3, 0.62, 1)]
assert all(j[2] >= 0 for j in jobs), [(j[0], round(j[2], 2)) for j in jobs if j[2] < 0]
mk.prep_clips(jobs, f"{m.R}/stock", f"{m.HF}/assets")
m.loop_clips(h0=0.9, reverse=True)          # last shot = the plug-in played backwards: unplugged again, back on frame one
UNPLUG = m.T - PLUG
P = m.palette("energy, power, trust")
print("palette", P["palette"], m.A, P["why"])

m.captions([(0, 2, "hl:1"), (3, 4, "hl:3,4"), (5, 5, ""), (6, 8, "hl:7,8"), (9, 13, "rd:9"), (14, 15, "rd:15"), (16, 17, "rd:17;lo"),
            (18, 19, ""), (20, 21, "hl:21"), (22, 23, "hl:23"), (24, 26, "hl:25,26"), (27, 29, "wh"), (30, 31, "wh"),
            (32, 35, "hl:35"), (36, 37, "rd:36,37"), (38, 40, "hl:39,40"), (41, 43, "hl:43"), (44, 46, "rd:46"), (47, 49, "rd:48"),
            (50, 53, "hl:52"), (54, 55, "hl:55"), (56, 59, "hl:57"), (60, 62, "hl:62"), (63, 66, "hl:66"), (67, 70, "hl:68,69,70"),
            (71, 72, "hl:72"), (73, 75, "hl:74,75"), (76, 78, "rd:78;lo"), (79, 80, "hl:80;lo"), (81, 82, ""), (83, 84, ""), (85, 85, "hl:85")])

m.add(css="""
#sHook, #sLoop { filter: brightness(1.06) contrast(1.06); }
#sDrip { filter: brightness(.8) contrast(1.08); }
#sChg { filter: brightness(.86); }
#sPark2 { filter: brightness(.78) contrast(1.05); }
#sHeat { filter: brightness(.88) contrast(1.05); }
#sMorn { filter: brightness(.84); }
#sSet { filter: brightness(.84); }
#sTog { filter: brightness(.78); }
#sFlow { filter: brightness(.9) contrast(1.06); }
""")

# S0 hook: the cable goes in and the current streams into the phone, then brakes on "عن قصد"
energy_dash(m, "ed", 1080, 700, 1440, PLUG + 0.08, ws(3) - 0.05, c[1] - 0.14)        # runs along the cable itself
hide(m, ["ed"], c[1] - 0.12)

# S1 the bar races to 80 % and then crawls: the last four cells come in one slow step at a time (a picture of
# "slower", not a measured ratio: the claim ledger forbids any charging-time figure)
battery_bar(m, "bb1", 250, 655, 560, 150, c[1] + 0.12, fast=(c[1] + 0.3, ws(6) + 0.45),
            cells=[ws(8) + 0.35, ws(9) + 0.3, ws(11) + 0.2, ws(13) + 0.1])
hide(m, ["bb1"], c[2] - 0.12)

# S2 / S3 not the charger, not the cable
cross_out(m, "x1", 345, 830, 170, ws(14) + 0.12)
hide(m, ["x1"], c[3] - 0.1)
cross_out(m, "x2", 560, 650, 180, ws(17) - 0.02)
hide(m, ["x2"], c[4] - 0.12)

# S4 the phone itself hits the brakes
TB = slow_chevrons(m, "ch", 270, 1300, c[4] + 0.12, PRESS)
hide(m, ["ch"], c[5] - 0.12)

# S5 full current up to 80 % ... S6 (whisper) then it is eased, drop by drop
current_bars(m, "cb", 568, 1210, ws(22) + 0.2,                       # right-hand side: the drops fall on the left
             [(ws(28) + 0.02, 8), (ws(29) + 0.02, 6), (ws(29) + 0.42, 4), (DROP1, 3), (DROP2, 2)], bw=34, gap=8)
for t in (DROP1, DROP2):
    m.sfx(t, tone(1500, 0.09, 42, f2=900), 0.07); m.sfx(t + 0.02, tone(240, 0.12, 30), 0.05)
hide(m, ["cb"], c[7] - 0.12)

# S7 a battery that sits full ages faster
life_bar(m, "lb", 190, 1380, 700, c[7] + 0.2, ws(36) - 0.06)
hide(m, ["lb"], c[8] - 0.12)

# S8 / S9 the car park: eight bays fill at once, the last two need a search
slot_grid(m, "sg", 248, 1080, c[8] + 0.15, (ws(41) - 0.05, ws(43) + 0.25),
          [(c[9] + 0.08, ws(45) + 0.42), (ws(45) + 0.52, ws(46) + 0.42)])
hide(m, ["sg"], c[10] - 0.1)

# S10 a hot phone stops at 80 % altogether
thermo_rise(m, "th", 455, 770, c[10] + 0.12, ws(48) + 0.3)
tag(m, "tStop", "حرارة عالية = <b>80%</b>", 222, 1385, ws(50) + 0.02, alert=True)
hide(m, ["th", "tStop"], c[11] - 0.12)

# S11 at night it learns the charging routine
week_dots(m, "wd", 148, 1260, ws(56) - 0.12, c[12] - 0.45)
hide(m, ["wd"], c[12] - 0.12)

# S12 lights out: it waits at 80 % ... S13 and tops up just before the phone is picked up
m.sfx(LAMP, click(), 0.5); m.sfx(LAMP, tone(300, 0.45, 7, f2=90), 0.07)
battery_bar(m, "bb2", 250, 1300, 560, 150, c[12] + 0.1, pre=0.8, pause=(LAMP + 0.12, c[13] - 0.02))
hide(m, ["bb2"], c[13] - 0.001, d=0.001)
battery_bar(m, "bb3", 250, 1300, 560, 150, c[13] + 0.001, pre=0.8,
            cells=[ws(63) + 0.12, ws(63) + 0.5, ws(64) + 0.14, ws(65) + 0.02])
hide(m, ["bb3"], c[14] - 0.12)

# S14 iPhone 15 and later ... S15 you can stop it at 80 % yourself: the limit knob steps down with every toggle
tag(m, "tI15", "iPhone 15 <b>+</b>", 330, 1180, ws(68) - 0.05, ltr=True)
hide(m, ["tI15"], c[15] - 0.12)
battery_bar(m, "bb4", 250, 1290, 560, 150, c[15] + 0.12, full=True,
            limit=(c[15] + 0.3, [(FLIPS[0], 95), (FLIPS[1], 90), (FLIPS[2] - 0.36, 85), (FLIPS[2], 80)]))
hide(m, ["bb4"], c[16] - 0.12)

# S16 not a fault: protection
shield_draw(m, "sh", 596, 650, 4.2, ws(79) - 0.02, check=False)
hide(m, ["sh"], c[17] - 0.12)

# S17 loop: the last cells crawl in on purpose, the cable comes out, and the reel is back on its first frame
battery_bar(m, "bb5", 250, 640, 560, 150, c[17] + 0.12, pre=0.8,
            cells=[ws(82) + 0.05, ws(83) + 0.1, ws(84) + 0.3, ws(85) + 0.12])
hide(m, ["bb5"], m.T - 0.3)

m.punch = {"sHook": (ws(4), 1.12), "sNotice": (ws(9), 1.12), "sBrake": (TB, 1.14), "sHeat": (ws(52), 1.12),
           "sMorn": (LIFT, 1.10), "sTog": (FLIPS[0], 1.10), "sProt": (ws(80), 1.10), "sLoop": (ws(85) + 0.1, 1.10)}

clash = sorted(set(m.moves) & mk.recent_moves(2, before="r11"))
assert not clash, f"moves reused from the previous two reels: {clash}"
m.mix(whisper=(27, 31))
tl = m.write()
print("T", m.T, "cuts", c, "shot lengths", [round(b - a, 2) for a, b in zip(c[:-1], c[1:])])
print("moves", tl["moves"]); print("unmatched", m.unmatched())
print("times", {k: round(v, 2) for k, v in dict(PLUG=PLUG, PULL=PULL, PRESS=PRESS, TB=TB, DROP1=DROP1, DROP2=DROP2, LAMP=LAMP, LIFT=LIFT,
                                                 FLIP=FLIP, FULL=FULL, UNPLUG=UNPLUG).items()})
print("jobs", [(j[0], round(j[2], 2), round(j[3], 2)) for j in jobs])
