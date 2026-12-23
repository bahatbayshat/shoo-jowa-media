#!/bin/bash
# render2.sh rNN : full render, then finish.sh (limiter, upload copy, QA)
export HYPERFRAMES_CHROME_PATH=/usr/bin/google-chrome HYPERFRAMES_NO_TELEMETRY=1
r=$1; cd /home/claude/hf; rm -f $r/out/$r.done; mkdir -p $r/out
npx hyperframes render $r -q looks -o $r/out/$r.mp4 > $r/out/render.log 2>&1 || { echo "render failed" > $r/out/$r.done; exit 1; }
exec /home/claude/hf/finish.sh $r
