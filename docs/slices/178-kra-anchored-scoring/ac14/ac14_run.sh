#!/bin/sh
# AC-14, repeatable. LOCAL stack only (made-up people, no tenant data).
#  1. seed:    ac14_seed.py once on the branch code, then dump the database (mysqldump) to ac14.sql
#  2. capture: ac14_capture.py on the branch code  -> branch.json
#  3. restore the dump, capture again on a container that mounts origin/dev code -> dev.json
#  4. restore the dump again and diff:   diff dev.json branch.json
# The ``before`` code is a second container from the same image on the same site volume, with the three apps
# mounted from a git worktree of the base commit. See 04-test-report.md, "AC-14".
echo "see the comments; run the steps by hand with your own container names"
