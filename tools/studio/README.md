# JUWWA Studio

Production tools for JUWWA reels. Each tool is one file, runs from the command line, and is
tested on real footage before it is used in a reel.

| Tool | What it does | Example |
|---|---|---|
| `camera.py` | 2.5D camera moves from one real photo: a depth model (Depth Anything V2 Small) makes near things grow and slide more than far ones, so a still plays as a dolly, orbit, crane or reveal. | `python3 camera.py photo.jpg shot.mp4 --move dolly --seconds 4` |
| `track.py` | Pins graphics to real footage: optical-flow tracking of a region, robust position/scale/rotation, smoothed, exported as JSON plus GSAP lines for HyperFrames. | `python3 track.py clip.mp4 150 750 600 450 pin.json --selector "#pin" --start 12.4` |
| `beats.py` | Beat grid of the score (tempo, beats, bars, accents) and snapping of planned cuts onto it. | `python3 beats.py score.wav --json beats.json --snap 4.5,10.2` |
| `qa.py` | Release gates: 1080x1920 at 30 fps, length, -14 LUFS and true peak, at most 3 flashes per second (WCAG 2.3.1), fast start, size for the media host, no engagement asks in the caption. Exit code 1 on failure. | `python3 qa.py reel.mp4 --caption caption.txt` |
| `monogram.html` | The "JW" monogram, white at 62%, bottom-centre above Instagram's interface. | paste into the root composition |
| `../trends.py` | Google Trends demand: trending searches in US, GB, SA, AE, EG, JO filtered to tech, plus rising queries in Computers & Electronics. | `python3 ../trends.py --json trends.json` |

Editing guidance from the skill and prompt repositories is pulled per reel with
`pbank brief` (hook, pacing, captions, camera, transitions, sound, ending facets), and
`pbank refresh` updates every source before each production run.

## palette.py (visual_system v4)
No logo colours: picks a per-reel accent palette from a curated library (the yellow-green band around the logo lime is banned), scored on caption contrast, harmony with the reel's own footage, and novelty versus the last reels (log: tools/radar_state/palette_log.json).

    python3 tools/studio/palette.py pick --reel R07 --clips assets/*.mp4 --apply index.html
    python3 tools/studio/palette.py restyle index.html --name ion-cyan

## music_director.py
Per-video music integration: `brief` writes an ElevenLabs music prompt timed to the edit (hook, whisper drop, impacts, riser, loop ending); `pick` scores candidate tracks on beat-to-cut alignment (best start offset), energy contour vs the edit, section boundaries near key moments, voice clarity in the 1-4 kHz band after ducking, loopability and vocals.

    python3 tools/studio/music_director.py brief timeline.json
    python3 tools/studio/music_director.py pick timeline.json voice.wav m0.wav m1.wav m2.wav m3.wav
