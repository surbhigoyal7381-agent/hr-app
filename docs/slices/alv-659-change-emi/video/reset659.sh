#!/bin/zsh
# Puts the demo site back to Ravi's loan (unchanged) and Pooja's loss recovery. alv659 stack only.
D=/Users/mac/hr-app/.claude/worktrees/alv-659/docs/slices/alv-659-change-emi/video
docker exec -i -e DEMO_PW="$(tr -d '\n' < /private/tmp/claude-501/s/474549855806/scratchpad/demo_pw.txt)" alv659-bench bash -lc 'cd /home/frappe/frappe-bench/sites && ../env/bin/python -' < $D/setup659.py 2>&1 | grep IDS
sleep 12
docker exec -i alv659-bench bash -lc 'cd /home/frappe/frappe-bench/sites && ../env/bin/python -' < $D/clearnotices659.py 2>&1 | grep cleared
