"""R10 «لماذا تشعر بنقرة في زجاج لا ينضغط؟» — haptics: the click under your finger is made by a motor
(Apple's Taptic Engine), a current pushing a heavy magnet back and forth for one short pulse at the moment you touch.
Signature move: the picture itself ticks (haptic_tick) every time the narration says "click".
Built on motionkit v1; every move is new (none from R08/R09). NAME FREEZE: no channel name anywhere."""
import sys
sys.path.insert(0, "/home/claude/shoo-jowa-media/tools/studio")
import motionkit as mk
from motionkit import (Reel, hide, tag, haptic_tick, ping, press_ring, slab_xsec, ghost_button, motor_box, lra,
                       pulse_trace, fixed_button, power_cut, bolt, key_row, rough_profile, tone, noise, thud, click, tock)

m = Reel("R10", n_tokens=85)
ws, we = m.ws, m.we
m.music(f"{m.R}/music/score.wav")
m.shots([("sHook", "hookA.mp4"), ("sHold", "hold.mp4"), ("sGlass", "glass.mp4"), ("sInside", "inside.mp4"), ("sSpk", "speaker.mp4"),
         ("sDial", "dial.mp4"), ("sTap", "tap.mp4"), ("sBtn", "charger.mp4"), ("sPad", "trackpad.mp4"), ("sPower", "power.mp4"),
         ("sPlasma", "plasma.mp4"), ("sKeys", "keys.mp4"), ("sTex", "dark.mp4"), ("sLoop", "hookL.mp4")],
        cut_tokens=(5, 14, 20, 26, 33, 40, 43, 53, 58, 61, 64, 71, 79))
c = m.C
m.loop_clips(h0=3.2)                       # hook.mp4 starts at 1.6 s of the source: hookA opens at source 4.80 s
P = m.palette("tactile, energy, hardware")
print("palette", P["palette"], m.A, P["why"])

m.captions([(0, 2, ""), (3, 4, "hl:3,4"), (5, 8, ""), (9, 10, "hl:10"), (11, 13, "rd:13"), (14, 16, "hl:15,16"), (17, 19, "rd:19"),
            (20, 22, "hl:22"), (23, 25, "hl:24,25"), (26, 27, "wh"), (28, 30, "wh"), (31, 32, "wh"), (33, 35, "hl:35"),
            (36, 39, "hl:39"), (40, 42, "hl:42;lo"), (43, 45, ""), (46, 48, "hl:47,48"), (49, 50, "hl:49,50"), (51, 52, "rd:51,52"),
            (53, 54, ""), (55, 57, "hl:56,57"), (58, 58, "rd:58;lo"), (59, 60, "rd:60;lo"), (61, 63, "hl:63"), (64, 66, "hl:66"),
            (67, 70, "hl:70"), (71, 74, "hl:74"), (75, 78, "hl:78"), (79, 82, ""), (83, 84, "rd:83,84")])

m.add(css="""
#sSpk { filter: saturate(.5) brightness(.62); }
#sBtn { filter: brightness(.55) saturate(.8); }
#sTex { filter: brightness(1.25) contrast(1.05); }
#sGlass { filter: brightness(.8) contrast(1.06); }
#sHook, #sLoop, #sHold { filter: brightness(1.12) contrast(1.06); }
""")

# S0 hook: the thumb taps the glass (source touchdowns at 5.05, 5.40 and 7.35 s) and the whole picture ticks with it
T1, T2, T3 = 0.25, 0.61, 2.54
for t, amp in ((T1, 13), (T2, 9), (T3, 12)):
    haptic_tick(m, t, amp=amp, sound=0.55)
ping(m, "pgA", 850, 1500, [T1]); ping(m, "pgB", 550, 1600, [T2]); ping(m, "pgC", 680, 1640, [T3])

# S1 long press: the ring fills while the thumb holds, ticks at "بنقرة", then the thumb lifts: nothing was pressed in
RT = ws(10) + 0.04
press_ring(m, "ring", 520, 1290, 150, ws(5) + 0.1, RT)
haptic_tick(m, RT, amp=14, sound=0.6); ping(m, "pgD", 520, 1290, [RT], r0=170, r1=250, n=10)
slab_xsec(m, "slab", 930, ws(11) - 0.02, ws(13) + 0.02)
m.add(js='tl.set("#slab",{scale:1.22,transformOrigin:"50% 50%"},0);')
hide(m, ["slab"], c[2] - 0.12)

# S2 solid glass, no button: a dashed button outline gets struck out
ghost_button(m, "gb", 560, 840, 96, ws(17) - 0.05, ws(19) + 0.02, mode="slash")
hide(m, ["gb"], c[3] - 0.12)

# S3 the click is made by a motor hidden inside the phone
haptic_tick(m, ws(20) + 0.06, amp=8, sound=0.45)
motor_box(m, "mot", 300, 1120, 470, 160, ws(22) - 0.02)
tag(m, "tMot", "محرّك <b>اهتزاز</b>", 330, 1310, ws(23) + 0.15)
hide(m, ["mot", "tMot"], c[4] - 0.12)

# S4 whisper: current pushes a heavy magnet back and forth (linear actuator)
m.sfx(ws(26) - 0.45, noise(1.2, 250, 1800, 0.4, 0.5), 0.03)
lra(m, "lra", 160, 1090, c[4] + 0.12, c[5] - 0.18, t_coil=ws(26) + 0.12)
hide(m, ["lra"], c[5] - 0.12)

# S5 one short pulse, exactly when you touch (the finger lands on the key at source 4.2 s = "لمستك")
SPK = ws(35) + 0.26
TCH = c[5] + (4.2 - 2.22) * 1.25
pulse_trace(m, "pt", 110, 1330, 860, ws(33) + 0.02, SPK)
haptic_tick(m, SPK, amp=9, sound=0.5)
haptic_tick(m, TCH, amp=12, sound=0.55); ping(m, "pgE", 770, 1000, [TCH], r0=60, r1=140)
hide(m, ["pt"], c[6] - 0.12)

# S6 "so you feel it: a click" - the finger taps (source 5.75 s) and the frame gives the big tick
TAP = c[6] + (5.75 - 4.33)
haptic_tick(m, TAP, amp=17, sound=0.7); ping(m, "pgF", 470, 300, [TAP], r0=54, r1=150, n=10)

# S7 even the round button of iPhone 7 is a fixed piece
fixed_button(m, "fb", 540, 860, ws(44) - 0.05, ws(49) + 0.02, ws(52) + 0.03)
tag(m, "tI7", "iPhone 7", 395, 1010, ws(47) + 0.02, ltr=True)
hide(m, ["fb", "tI7"], c[8] - 0.12)

# S8 MacBook trackpad: a click you can see
PADT = ws(54) + 0.08
haptic_tick(m, PADT, amp=10, sound=0.5); ping(m, "pgG", 800, 960, [PADT], r0=50, r1=130)

# S9 switch it off (finger lands at source 7.92 s) and the click disappears: flat line, no tick
OFF = c[9] + (7.92 - 7.67)
power_cut(m, "pw", OFF, c[10] - 0.03)
pulse_trace(m, "pt2", 110, 1480, 860, ws(59) - 0.05, ws(60) + 0.12, spike=False)
m.sfx(ws(60) + 0.12, thud(), 0.22)
hide(m, ["pt2"], c[10] - 0.12)

# S10 because it is made with electricity
bolt(m, "bz1", 130, 600, 760, ws(63) + 0.02); bolt(m, "bz2", 870, 520, 820, ws(63) + 0.12, flip=True)

# S11 it can tick under every letter you type: four keys spell the word
key_row(m, "kr", 164, 1250, ["ن", "ق", "ر", "ة"], ws(64) + 0.05, [ws(66) + 0.02, ws(68), ws(69), ws(70) + 0.02])
hide(m, ["kr"], c[12] - 0.12)

# S12 a smooth sheet of glass, and the motor gives it a texture
rough_profile(m, "rp", 140, 1240, 800, ws(72), ws(78) - 0.02)
haptic_tick(m, ws(78), amp=9, sound=0.5)
hide(m, ["rp"], c[13] - 0.12)

# S13 loop: the button you feel does not exist
ghost_button(m, "gb2", 540, 1560, 120, ws(79) + 0.12, ws(83) + 0.06, mode="vanish")

m.punch = {"sHold": (RT, 1.13), "sGlass": (ws(19), 1.12), "sInside": (ws(22), 1.13), "sDial": (TCH, 1.12), "sBtn": (ws(52), 1.10),
           "sPower": (OFF, 1.12), "sPlasma": (ws(63), 1.14), "sTex": (ws(78), 1.12), "sLoop": (ws(83), 1.10)}

clash = sorted(set(m.moves) & mk.recent_moves(2, before="r10"))
assert not clash, f"moves reused from the previous two reels: {clash}"
m.mix(whisper=(26, 32))
tl = m.write()
print("T", m.T, "cuts", c, "shot lengths", [round(b - a, 2) for a, b in zip(c[:-1], c[1:])])
print("moves", tl["moves"]); print("unmatched", m.unmatched())
print("times", {k: round(v, 2) for k, v in dict(RT=RT, SPK=SPK, TCH=TCH, TAP=TAP, PADT=PADT, OFF=OFF).items()})
