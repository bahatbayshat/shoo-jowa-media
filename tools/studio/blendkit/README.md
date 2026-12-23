# blendkit + Look v3 (23 Dec 2026)
- `laptop.py`: logo-free laptop in Blender Cycles (shots open, hero, display, inside; body and accent colours; `frames` = explicit list, so slow moves are rendered sparsely).
- `interp.py`: optical-flow in-betweens for unevenly spaced frames, to 30 fps.
- `soften.py`: smooth tone-down of the light panel beside the lid in "open".
- `../lab/sfx_v3.py`: glass, touch, light_on, power_down, shutter. `../lab/masking.py rNN`: words covered by effects (target: every word at +3 dB or more).
- `examples/`: R19 (touch MacBook) and R20 (MacBook Neo) build scripts: each real tap cut to its count, keyboard light-off, timeline hang, price inside the laptop's own screen.
Cost: 30-60 s per 720x1280 frame on 2 cores; about 20-36 frames per shot are enough.
