#!/bin/zsh
# enc.sh in out : crf 30, small audio, for the Drive upload limit
FF=~/hrlocal-data/video-kit/tools/node_modules/ffmpeg-static/ffmpeg
$FF -y -loglevel error -i $1 -c:v libx264 -preset slow -crf 30 -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 48k -ac 1 -ar 32000 $2; ls -l $2 | awk '{print $5}'
