AC-14, repeatable. LOCAL stack only: made-up people (the S178 fixtures), no tenant data.

1. Seed, once, on the branch code:      python3 ac14_seed.py <site>      then dump the database (mysqldump) to ac14.sql
2. Capture on the branch code:          python3 ac14_capture.py <site> branch.json
3. Restore the dump. Capture again from a second container (same image, same site volume) whose three apps
   (alvoraa_goals, alvoraa_portal, hrms) are mounted from a git worktree of the base commit:
                                        python3 ac14_capture.py <site> dev.json
4. Restore the dump again, then:        diff dev.json branch.json

Each capture runs the old cycle forward the old way (readings, approvals, generate, the review through every stage to
Completed, submit) and records every answer plus a snapshot of every cycle, goal, KPI, appraisal and review record.
ac14_result.diff is the result of the run recorded in 04-test-report.md.
