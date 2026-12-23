#!/bin/bash
# finish.sh rNN : sound of assets/mix.wav through a true-peak limiter, upload copy + QA, from an existing master
r=$1; cd /home/claude/hf/$r/out; rm -f $r.done ${r}_up.mp4
ffmpeg -v error -y -i $r.mp4 -i ../assets/mix.wav -map 0:v -map 1:a -c:v copy -af "aresample=192000,alimiter=limit=0.78:attack=2:release=40:level=false,aresample=48000" -c:a aac -b:a 192k -shortest ${r}_s.mp4 && mv ${r}_s.mp4 $r.mp4
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $r.mp4); BV=$(python3 -c "print(int(min(18.2e6*8/$D-192000,9e6)))")
ffmpeg -v error -y -i $r.mp4 -c:v libx264 -preset slow -b:v $BV -aq-mode 3 -g 60 -pix_fmt yuv420p -pass 1 -an -f mp4 /dev/null && ffmpeg -v error -y -i $r.mp4 -c:v libx264 -preset slow -b:v $BV -aq-mode 3 -g 60 -pix_fmt yuv420p -pass 2 -c:a copy -movflags +faststart ${r}_up.mp4
python3 /home/claude/shoo-jowa-media/tools/studio/qa.py ${r}_up.mp4 --caption /home/claude/reel1/$r/caption.txt > qa.log 2>&1
echo ok > $r.done
