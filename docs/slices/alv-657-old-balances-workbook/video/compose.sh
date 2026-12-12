#!/bin/zsh
# compose.sh <hi|en> <out.mp4>
W=~/hrlocal-data/video-kit-en/alv657/$1; cd $W; mkdir -p proj; cp script.final.json proj/script.json
if [ $1 = hi ]; then EB='Desk · HR Manager aur Loan Approver'; FT='Sample data · Sample Retail Pvt Ltd · koi bhi naam asli nahin hai'; else EB='Desk · HR Manager and Loan Approver'; FT='Sample data · Sample Retail Pvt Ltd · all names are made up'; fi
(cd tools && EYEBROW="$EB" FOOT="$FT" node cards_footage.js $W/proj) && tools/venv/bin/python footage.py $W/proj $W/proj/none.mp4 $2 | tail -3
