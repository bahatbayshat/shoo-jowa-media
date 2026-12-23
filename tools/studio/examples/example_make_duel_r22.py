"""R22: three clips from the two X-ray phone renders. All levels follow GSMArena's published numbers (claims.md):
hook = both cells drain on one clock (left 16:23, right 19:20); charge = 0/51/84/100 % at 0/15/30/43 min against 0/50/81/100 % at 0/15/30/55; half = both stopped at 15 min."""
import sys, json, numpy as np
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit"); from duel_comp import Duel, orbit_cam
c = json.loads(sys.argv[1]); ST = "/home/claude/reel1/r22/stock"; BK = "/home/claude/hf/bk"
S_H, I_H = 16 + 23 / 60, 19 + 20 / 60
e = lambda x: float(np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1)))
hour = lambda t: float(np.interp(t, [.30, c["dead"], c["gap"], c["gap1"]], [0, S_H, S_H, I_H]))
sam = lambda q: float(np.interp(q, [0, 15, 30, 43], [0, .51, .84, 1.0])); iph = lambda q: float(np.interp(q, [0, 15, 30, 55], [0, .50, .81, 1.0]))
mins = lambda t: float(np.interp(t, [.18, c["full_s"], c["full_s"] + .18, c["full_i"]], [0, 43, 43, 55]))
which = sys.argv[2:] or ["hook", "charge", "half"]
if "hook" in which:
    d = Duel(f"{BK}/r22_orbit/", rig=orbit_cam); T = c["hook"]
    fl = lambda t: 1.0 if t < c["dead"] else max(0, 1 - (t - c["dead"]) / .10)
    d.write(f"{ST}/hook3d.mov", T, cam=lambda t: .75 * t / T, left=lambda t: max(0, 1 - hour(t) / S_H), right=lambda t: max(0, 1 - hour(t) / I_H), studio=lambda t: 1.0 - .45 * e((t - c["dead"]) / .3), zoom=lambda t: c["zh"][0] + (c["zh"][1] - c["zh"][0]) * t / T, gain=lambda t: (1.25, 1.25), cy=.5, dy=c["dh"])
if "charge" in which:
    d = Duel(f"{BK}/r22_plug/"); T = c["charge"]
    pop = lambda t, a: 1.2 + 1.3 * np.exp(-max(0, t - a) * 5) * (t >= a)
    d.write(f"{ST}/charge3d.mov", T, cam=lambda t: 0.0, left=lambda t: sam(mins(t)), right=lambda t: iph(mins(t)), zoom=lambda t: c["zc"][0] + (c["zc"][1] - c["zc"][0]) * t / T, cy=.5, dy=c["dc"], gain=lambda t: (pop(t, c["full_s"]), pop(t, c["full_i"])))
if "half" in which:
    d = Duel(f"{BK}/r22_orbit/", rig=orbit_cam); T = c["half"]
    lv = lambda a: (lambda t: a * (1 - (1 - min(1, t / .42)) ** 3))
    d.write(f"{ST}/half3d.mov", T, cam=lambda t: 1 - .30 * t / T, left=lv(.51), right=lv(.50), zoom=lambda t: c["zq"][0] + (c["zq"][1] - c["zq"][0]) * t / T, cy=.5, dy=c["dq"], gain=lambda t: (1.2, 1.2))
json.dump({"hour": [[round(t, 3), round(hour(t), 3)] for t in np.arange(0, c["hook"], .05)], "min": [[round(t, 3), round(mins(t), 2)] for t in np.arange(0, c["charge"], .05)]}, open("/home/claude/reel1/r22/duel.json", "w"))
