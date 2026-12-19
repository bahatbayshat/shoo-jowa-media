#!/usr/bin/env python3
"""Look v2 proofs: three 4-5 s windows of R16 rebuilt with the new stack, next to the published R16 ("before").
  A  kinetic Arabic headline + caption system      (R16 0.00-5.00 s, maps -> sat)
  B  designed shot transition + synced SFX         (R16 7.40-12.40 s, sat -> stars, WhipPan down = the signal falls)
  C  diagram / annotation build (draw-on, morph)   (R16 24.056-28.35 s, sky: four ranges meet at the phone)
Usage: python3 -I build_proofs.py [a|b|c|all] [--render]"""
import json, math, os, shutil, subprocess, sys, time
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/lab")
import look_v2 as L
import numpy as np, soundfile as sf

RND = "/home/claude/reel1/studio_rnd"
PROOFS = f"{RND}/proofs"
WORK = f"{RND}/work"
R16 = "/home/claude/hf/r16"
VOICE = "/home/claude/voicelab/r16/out/mix.wav"
MUSIC = "/home/claude/reel1/r16/music/score.wav"
WORDS = "/home/claude/voicelab/r16/out/words.json"
HALD = f"{WORK}/hald_v2.png"
ACC = "#ff7448"
ENV = dict(os.environ, HYPERFRAMES_CHROME_PATH="/usr/bin/google-chrome", HYPERFRAMES_NO_TELEMETRY="1")


def project(name):
    p = f"/home/claude/hf/rnd_{name}"
    os.makedirs(f"{p}/assets", exist_ok=True)
    for f in ("hyperframes.json", "package.json"):
        shutil.copy(f"{R16}/{f}", f"{p}/{f}")
    json.dump({"id": f"rnd_{name}", "name": f"rnd_{name}", "createdAt": "2026-12-19T00:00:00.000Z"}, open(f"{p}/meta.json", "w"))
    L.ensure_assets(p)
    return p


def page(T, videos, body, js, css=""):
    vids = "\n".join(f'<video id="{i}" class="clip full" data-start="{s:.3f}" data-duration="{d:.3f}" data-track-index="{k}" '
                     f'src="assets/{f}" muted playsinline></video>' for i, f, s, d, k in videos)
    return f"""<!doctype html>
<html lang="ar"><head><meta charset="UTF-8" /><meta name="viewport" content="width=1080, height=1920" />
{L.head_scripts()}
<style>{L.TYPE_CSS}
:root {{ --a: {ACC}; --ink: #f4f1ea; }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #0a0a0c; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; }}
.full {{ position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; }}
video.full {{ object-fit: cover; }}
svg.g {{ position: absolute; left: 0; top: 0; overflow: visible; }}
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{T:.3f}" data-width="1080" data-height="1920">
{vids}
  <audio id="mix" src="assets/mix.wav" data-start="0" data-duration="{T:.3f}"></audio>
  <div id="fx" class="clip full" data-start="0" data-duration="{T:.3f}" data-track-index="5" data-track-kind="graphics">
    <div class="full v2shade"></div>
{body}
  </div>
</div>
<script>
{L.EASES_JS}
const tl = gsap.timeline({{ paused: true }});
{js}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
tl.seek(0);
</script>
</body></html>"""


def render(p, out, T):
    t = time.time()
    subprocess.run(["npx", "hyperframes", "lint", p], env=ENV, cwd=p, capture_output=True, text=True)
    r = subprocess.run(["npx", "hyperframes", "render", p, "-o", out, "--quiet"], env=ENV, cwd=p, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:]); raise SystemExit(1)
    return round(time.time() - t, 1)


def before(name, t0, T):
    out = f"{PROOFS}/p{name}_before.mp4"
    L.sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{T:.3f}", "-i", f"{R16}/out/r16.mp4", "-c:v", "libx264",
          "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", out])
    return out


def compare(name, T):
    """Side by side at half scale (each 540x960) with small labels; audio = the after mix."""
    b, a = f"{PROOFS}/p{name}_before.mp4", f"{PROOFS}/p{name}_after.mp4"
    font = "/home/claude/ext/motion/gfonts_ar/repo/ofl/rubik/Rubik[wght].ttf"
    lab = lambda s: (f"drawtext=fontfile='{font}':text='{s}':x=24:y=24:fontsize=30:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=10")
    fc = (f"[0:v]scale=540:960,{lab('BEFORE (R16 as published)')}[l];[1:v]scale=540:960,{lab('AFTER (Look v2)')}[r];"
          f"[l][r]hstack=2[v]")
    out = f"{PROOFS}/p{name}_compare.mp4"
    L.sh(["ffmpeg", "-v", "error", "-y", "-i", b, "-i", a, "-filter_complex", fc, "-map", "[v]", "-map", "1:a", "-t", f"{T:.3f}",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", out])
    # contact sheet: 6 moments, before row over after row
    sheet = f"{PROOFS}/p{name}_contact.jpg"
    ts = [T * k / 6 + T / 12 for k in range(6)]
    rows = []
    for tag, src in (("b", b), ("a", a)):
        fr = []
        for i, t in enumerate(ts):
            f = f"{WORK}/cs_{name}_{tag}{i}.jpg"
            L.sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-vf", "scale=300:534", f])
            fr.append(f)
        rows.append(fr)
    args = []
    for f in rows[0] + rows[1]:
        args += ["-i", f]
    L.sh(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex",
          "".join(f"[{i}:v]" for i in range(12)) + "xstack=inputs=12:layout=" +
          "|".join(f"{(i % 6) * 304}_{(i // 6) * 538}" for i in range(12)) + ":fill=black", "-q:v", "3", sheet])
    return out, sheet


# =========================================================================== A
def proof_a(do_render):
    T, t0 = 5.0, 0.0
    p = project("pa")
    L.grade(f"{R16}/assets/maps.mp4", f"{p}/assets/maps.mp4", HALD, ss=0, dur=4.2, halation=0.3, grain=7)
    L.grade(f"{R16}/assets/sat.mp4", f"{p}/assets/sat.mp4", HALD, ss=0, dur=1.6, halation=0.35, grain=7)
    cut = 3.87
    vids = [("sMaps", "maps.mp4", 0, cut, 0), ("sSat", "sat.mp4", cut, T - cut, 0)]
    h_html, h_js = L.headline("hA", [([("هاتفك", 0.25), ("يعرف", 0.83), ("مكانك", 1.21)], 104), ([("حتى", 2.17), ("من", 2.61), ("دون", 2.77)], 86),
                                     ([("إنترنت؟", 2.97)], 210)], y=350, size=104, accent={"إنترنت؟"}, t_out=3.46)
    c_html, c_js = L.caption("cA", [("تخيّل", 3.91), ("أنك", 4.29), ("إشارة", 4.65)], t_end=T + 1, y=330, key={"إشارة"})
    body = f"""    <div id="kA" class="v2kick" style="top:290px">تحديد الموقع · GPS</div>
    {h_html}
    {c_html}"""
    js = f"""
tl.fromTo("#sMaps",{{scale:1.0}},{{scale:1.07,duration:{cut:.3f},ease:"none"}},0);
tl.fromTo("#sSat",{{scale:1.12}},{{scale:1.0,duration:0.9,ease:"v2out",immediateRender:false}},{cut:.3f});
tl.fromTo("#kA",{{opacity:0,x:30}},{{opacity:1,x:0,duration:0.35,ease:"v2out"}},0.15);
tl.fromTo("#kA",{{"--kw":"0%"}},{{"--kw":"100%",duration:0.6,ease:"v2out"}},0.2);
tl.to("#kA",{{opacity:0,duration:0.2}},3.5);
{h_js}
{c_js}"""
    open(f"{p}/index.html", "w").write(page(T, vids, body, js))
    sfx = L.place([(0.20, L.tick(3100, 0.05, 0.5), -8), (2.17, L.tick(2400, 0.05, 0.4), -10),
                   (2.97, L.sub_hit(), -1), (2.99, L.kenney("tile-land"), -6),
                   (cut - 0.42, L.whoosh(0.6, 0.7, 300, 3600), -3), (4.65, L.kenney("placement-a"), -8)], T)
    L.mix_final(f"{p}/assets/mix.wav", T, voice=VOICE, voice_at=0.25, music=MUSIC, music_at=t0, sfx=sfx, sfx_db=-6)
    before("a", t0, T)
    sec = render(p, f"{PROOFS}/pa_after.mp4", T) if do_render else None
    return T, sec


# =========================================================================== B
def proof_b(do_render):
    t0, T = 7.40, 5.0
    p = project("pb")
    sat_off = t0 - 3.87                      # sat local time at proof 0
    cut = 9.66 - t0                          # 2.26
    d = 0.5
    L.grade(f"{R16}/assets/sat.mp4", f"{p}/assets/sat.mp4", HALD, ss=sat_off, dur=cut + 0.3, halation=0.35, grain=7)
    L.grade(f"{R16}/assets/stars.mp4", f"{p}/assets/stars.mp4", HALD, ss=0, dur=T - cut + d, halation=0.3, grain=7)
    info = L.gl_bridge(f"{p}/assets/sat.mp4", cut - d / 2, f"{p}/assets/stars.mp4", 0.0, d, "WhipPan", f"{p}/assets/bridge.mp4",
                       params={"direction": [0, 1], "blur": 0.55}, easing="linear")
    vids = [("sSat", "sat.mp4", 0, cut - d / 2 + 0.04, 0), ("sStars", "stars.mp4", cut - d / 2, T - cut + d / 2, 0),
            ("sBridge", "bridge.mp4", cut - d / 2, d, 1)]
    ws = L.words_window(WORDS, t0, t0 + T)
    w = [(x[0].rstrip(".،"), round(x[1] - t0, 3)) for x in ws]
    c1_html, c1_js = L.caption("cB1", [x for x in w if x[1] < cut], t_end=cut - d / 2 - 0.05, y=300, key={"عشرين"})
    c2_html, c2_js = L.caption("cB2", [x for x in w if x[1] >= cut], t_end=T + 1, y=300, key={"سبعةٍ", "وستين"})
    num_html = '<div id="nB" style="position:absolute;right:90px;top:1180px;direction:rtl;font-family:Kufam;font-weight:900;font-size:150px;color:var(--ink);line-height:1"><span class="v2kick" style="position:relative;right:0;display:block;font-size:40px;margin-bottom:18px">الارتفاع · gps.gov</span><span id="nBv">٢٠٬٢٠٠</span> <span style="font-size:80px;color:var(--a)">كم</span></div>'
    beam = (f'<svg id="beam" class="g" width="1080" height="1920" viewBox="0 0 1080 1920">'
            f'<path id="beamP" d="M540 420 L540 1500" stroke="var(--a)" stroke-width="14" stroke-linecap="round" fill="none" style="filter:drop-shadow(0 0 22px {ACC})"/>'
            f'<path id="beamC" d="M540 420 L540 1500" stroke="#fff6ee" stroke-width="5" stroke-linecap="round" fill="none"/>'
            f'<circle id="land" cx="540" cy="1500" r="70" fill="none" stroke="var(--a)" stroke-width="6" opacity="0"/></svg>')
    body = f"    {c1_html}\n    {c2_html}\n    {num_html}\n    {beam}"
    t_n = w[1][1] + 0.05
    js = f"""
tl.fromTo("#sSat",{{scale:1.0}},{{scale:1.05,duration:{cut:.3f},ease:"none"}},0);
tl.fromTo("#sStars",{{scale:1.06}},{{scale:1.0,duration:1.4,ease:"v2out",immediateRender:false}},{cut + d / 2:.3f});
tl.fromTo("#nB",{{opacity:0,y:40}},{{opacity:1,y:0,duration:0.45,ease:"v2out"}},{t_n:.3f});
tl.fromTo("#nB .v2kick",{{"--kw":"0%"}},{{"--kw":"100%",duration:0.6,ease:"v2out"}},{t_n + 0.1:.3f});
tl.to("#nB",{{yPercent:-60,opacity:0,duration:0.22,ease:"v2in"}},{cut - d / 2 - 0.05:.3f});
tl.fromTo(["#beamP","#beamC"],{{drawSVG:"0% 0%",opacity:1}},{{drawSVG:"0% 100%",duration:{d:.2f},ease:"v2in",immediateRender:true}},{cut - d / 2:.3f});
tl.to(["#beamP","#beamC"],{{drawSVG:"100% 100%",duration:0.3,ease:"v2out"}},{cut + d / 2:.3f});
tl.fromTo("#land",{{opacity:1,scale:0.2,svgOrigin:"540 1500"}},{{opacity:0,scale:2.2,duration:0.7,ease:"v2out",immediateRender:false}},{cut + d / 2:.3f});
{c1_js}
{c2_js}"""
    open(f"{p}/index.html", "w").write(page(T, vids, body, js))
    sfx = L.place([(cut - d / 2 - 0.12, L.whoosh(0.75, 0.55, 260, 4800, pan=(0.2, -0.2)), -1),
                   (cut + d / 2 - 0.02, L.sub_hit(0.8, 58, 34), -4), (t_n, L.kenney("placement-b"), -9),
                   (w[[x[0] for x in w].index("سبعةٍ")][1], L.tick(2800, 0.05, 0.5), -12)], T)
    L.mix_final(f"{p}/assets/mix.wav", T, voice=VOICE, voice_at=0.25 - t0, music=MUSIC, music_at=t0, sfx=sfx, sfx_db=-6)
    before("b", t0, T)
    sec = render(p, f"{PROOFS}/pb_after.mp4", T) if do_render else None
    return T, sec, info


# =========================================================================== C
def proof_c(do_render):
    t0, T = 24.056, 4.294
    p = project("pc")
    L.grade(f"{R16}/assets/sky.mp4", f"{p}/assets/sky.mp4", HALD, ss=0, dur=T + 0.1, halation=0.3, grain=8)
    vids = [("sSky", "sky.mp4", 0, T, 0)]
    ws = L.words_window(WORDS, t0, t0 + T + 0.05)
    w = [(x[0].rstrip(".،"), round(x[1] - t0, 3)) for x in ws]
    tw = dict(w)
    sats = [(190, 950), (900, 905), (230, 1270), (870, 1225)]
    tgt = (545, 1560)
    shapes = []
    for (x, y) in sats:
        r = math.dist((x, y), tgt); a = math.atan2(tgt[1] - y, tgt[0] - x)      # an arc of the range circle around the phone
        shapes.append({"kind": "arc", "args": [x, y, 2 * r, 2 * r, a - 0.62, a + 0.62, False], "opts": {"roughness": 0.9, "bowing": 0.6, "disableMultiStroke": True, "curveStepCount": 20}})
    for (x, y) in sats:
        shapes.append({"kind": "circle", "args": [x, y, 54], "opts": {"roughness": 1.4, "disableMultiStroke": False}})
    shapes.append({"kind": "line", "args": [760, 452, 1000, 448], "opts": {"roughness": 1.6, "bowing": 2}})   # underline "أربعة"
    paths = L.rough(shapes, seed=11)
    svg = ['<svg id="dg" class="g" width="1080" height="1920" viewBox="0 0 1080 1920">', '<defs><clipPath id="clipF"><rect x="-200" y="-200" width="1480" height="2400"/></clipPath></defs>']
    ids_ring, ids_sat = [], []
    for i in range(4):
        pid = f"ring{i}"; ids_ring.append(pid)
        col = "var(--a)" if i == 3 else "rgba(244,241,234,.9)"
        svg.append(f'<path id="{pid}" d="{paths[i][0]}" fill="none" stroke="{col}" stroke-width="4.5" stroke-linecap="round" opacity="0.92"/>')
    for i in range(4):
        for j, dd in enumerate(paths[4 + i]):
            pid = f"sat{i}_{j}"; ids_sat.append(pid)
            svg.append(f'<path id="{pid}" d="{dd}" fill="none" stroke="var(--ink)" stroke-width="5" stroke-linecap="round"/>')
    for j, dd in enumerate(paths[8]):
        svg.append(f'<path id="ul{j}" d="{dd}" fill="none" stroke="var(--a)" stroke-width="7" stroke-linecap="round"/>')
    # target: a small circle that morphs into a location pin (MorphSVG)
    cx, cy = tgt
    circ = f"M{cx},{cy + 26} C{cx - 14.4},{cy + 26} {cx - 26},{cy + 14.4} {cx - 26},{cy} C{cx - 26},{cy - 14.4} {cx - 14.4},{cy - 26} {cx},{cy - 26} C{cx + 14.4},{cy - 26} {cx + 26},{cy - 14.4} {cx + 26},{cy} C{cx + 26},{cy + 14.4} {cx + 14.4},{cy + 26} {cx},{cy + 26}Z"
    pin = f"M{cx},{cy} C{cx - 14},{cy - 30} {cx - 52},{cy - 52} {cx - 52},{cy - 86} C{cx - 52},{cy - 116} {cx - 28},{cy - 138} {cx},{cy - 138} C{cx + 28},{cy - 138} {cx + 52},{cy - 116} {cx + 52},{cy - 86} C{cx + 52},{cy - 52} {cx + 14},{cy - 30} {cx},{cy}Z"
    svg.append(f'<path id="pin" d="{circ}" fill="var(--a)" stroke="none" opacity="0" style="filter:drop-shadow(0 8px 18px rgba(0,0,0,.55))"/>')
    svg.append(f'<path id="pinPath" d="{pin}" fill="none" stroke="none"/>')
    svg.append(f'<circle id="pinDot" cx="{cx}" cy="{cy - 88}" r="19" fill="#1a1110" opacity="0"/>')
    svg.append("</svg>")
    nums = "".join(f'<div id="n{i}" style="position:absolute;left:{x - 60}px;top:{y - 112}px;width:120px;text-align:center;font-family:Kufam;font-weight:800;font-size:54px;color:var(--ink);opacity:0;text-shadow:0 2px 12px rgba(0,0,0,.6)">{"١٢٣٤"[i]}</div>' for i, (x, y) in enumerate(sats))
    h_html, h_js = L.headline("hC", [[("أربعة", tw["أربعة"]), ("أقمار", tw["أقمارٍ"])]], y=300, size=124, accent={"أربعة"})
    c_html, c_js = L.caption("cC", [(x, t) for x, t in w if t >= tw["يحسب"] - 0.01], t_end=T + 1, y=540, key={"مكانه", "ووقته"})
    body = f"    {''.join(svg)}\n    {nums}\n    {h_html}\n    {c_html}"
    t_r = tw["أقمارٍ"] - 0.15
    js = [f'tl.fromTo("#sSky",{{scale:1.0}},{{scale:1.06,duration:{T:.3f},ease:"none"}},0);',
          'tl.set("#dg",{opacity:1},0);']
    for i in range(4):
        js.append(f'tl.fromTo("#n{i}",{{opacity:0,y:16}},{{opacity:1,y:0,duration:0.3,ease:"v2out"}},{tw["أربعة"] + 0.08 * i:.3f});')
    js.append(L.draw_on(ids_sat, tw["أربعة"] - 0.05, 0.28, stagger=0.04))
    js.append(L.draw_on(["ul0"] + (["ul1"] if len(paths[8]) > 1 else []), tw["أربعة"] + 0.1, 0.3, stagger=0.08))
    js.append(L.draw_on(ids_ring, t_r, 0.62, stagger=0.30))
    t_pin = tw["مكانه"] - 0.05
    js += [f'tl.fromTo("#pin",{{opacity:0,scale:0.2,svgOrigin:"{cx} {cy}"}},{{opacity:1,scale:1,duration:0.25,ease:"v2snap",immediateRender:false}},{tw["يحسب"]:.3f});',
           f'tl.to("#pin",{{morphSVG:"#pinPath",duration:0.42,ease:"v2snap"}},{t_pin:.3f});',
           f'tl.to("#pinDot",{{opacity:1,duration:0.15}},{t_pin + 0.3:.3f});',
           f'tl.to(["#ring0","#ring1","#ring2"],{{opacity:0.35,duration:0.4}},{t_pin:.3f});',
           f'tl.to("#pin",{{y:-10,duration:0.5,ease:"v2shake"}},{tw["ووقته"]:.3f});']
    js += [h_js, c_js]
    open(f"{p}/index.html", "w").write(page(T, vids, body, "\n".join(js)))
    ev = [(tw["أربعة"] - 0.05 + 0.04 * i, L.tick(2200 + 300 * i, 0.04, 0.5), -12) for i in range(4)]
    ev += [(t_r + 0.30 * i, L.scribble(0.62), -13) for i in range(4)]
    ev += [(tw["يحسب"], L.pop(380, 760), -8), (t_pin, L.kenney("tile-match"), -7), (t_pin + 0.02, L.sub_hit(0.5, 70, 44), -9)]
    sfx = L.place(ev, T)
    L.mix_final(f"{p}/assets/mix.wav", T, voice=VOICE, voice_at=0.25 - t0, music=MUSIC, music_at=t0, sfx=sfx, sfx_db=-6)
    before("c", t0, T)
    sec = render(p, f"{PROOFS}/pc_after.mp4", T) if do_render else None
    return T, sec


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    rr = "--render" in sys.argv
    os.makedirs(PROOFS, exist_ok=True); os.makedirs(WORK, exist_ok=True)
    if not os.path.exists(HALD):
        L.make_hald(HALD)
    log = {}
    for k, fn in (("a", proof_a), ("b", proof_b), ("c", proof_c)):
        if which in (k, "all"):
            t = time.time(); res = fn(rr); T = res[0]
            log[k] = {"T": T, "render_s": res[1], "total_s": round(time.time() - t, 1), "extra": res[2] if len(res) > 2 else None}
            if rr:
                log[k]["files"] = compare(k, T)
            print(k, log[k], flush=True)
    json.dump(log, open(f"{WORK}/proof_log_{which}.json", "w"), indent=1, ensure_ascii=False)
