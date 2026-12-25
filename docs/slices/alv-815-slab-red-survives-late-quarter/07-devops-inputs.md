# ALV-815: DevOps inputs

## §5 Release readiness (25 Dec 2026). Risk tier 1. Advice only

Nothing was run that writes. Nothing pushed, nothing deployed, nothing changed on dev or production
(SSH: SELECT, `docker ps`, `ls`, `md5sum`, reading files). This file is not committed.

Labels: **proven** = read or counted today. **inferred** = worked out. **not checked**.

### Read this first

**The "18 days, 15 people" is not the whole effect. November is mostly missing from it.**

1. Meena (made up) came at 13:55 on a November day.
2. Most November days were never worked out and saved: 13,041 of 14,318 Attendance records have no
   saved verdict (proven, `dtc.alvoraa.co`).
3. The 18 was counted from saved verdicts, so her day is not in it.
4. The salary report works every day out fresh. After the release it charges her the red.

My estimate from the scans: about **23 more November days, about 22 people** (estimate: SQL copy of
the rule over check-ins; on December it found 13 of the 16 saved days, so the true figure may be
higher). The Rs 2,300 is therefore too low. New money figure: not computed.
Nothing is stored for those days, so no screen disagrees. But the decision was taken on "November: 2 days, Rs 200".

| Who | Today | After release | After the 18-record reprocess |
|---|---|---|---|
| Meena, saved December day | quarter, no red everywhere | report: red. Her screen: no red | red on both |
| Meena, never-saved November day | screen shows no marks; report: no red | report: red. Screen: no marks | same |
| Ravi (31+ min late, stayed) | quarter, no red | same | same |
| Staff at the other six production sites | no pay rules | no change | no change |

### 1. Which sites

Proven by SELECT on each site's `Alvoraa Payroll Rule Set` and `Alvoraa Attendance Slab`.

| Site | Rule set | What it sees |
|---|---|---|
| `dtc.alvoraa.co` | Durga Trading Company, late 30 min, red bands with quarters 20-24, 40-44, 65-68% | 18 saved days (15 people, all Permanent; 2 Nov, 16 Dec) plus the November estimate above |
| `aahr`, `alvoraa.co`, `demo`, `grace`, `teemac`, `tft` | none | nothing |
| `ppj.dev` | AK Jewellers, same 12 bands. "Anu ki Company" has late rule 0 | 0 days gain a red on stored scans (estimate, same SQL). A new test day would |
| `dev`, `amata.dev` | none | nothing |
| `test_site` (dev) | not checked | |

AK Jewellers' rule set was edited today 11:45 by a demo user (proven). Somebody may be testing there.

DTC also has: 0 submitted Salary Slips, 0 waive-off records, 1 Payroll Entry and it is cancelled (proven).

### 2. CI and deploy facts

- `.github/workflows/ci.yml`: this push is "heavy". Must be green: Lint, Key guard, Python tests 1-6
  and payroll, "Python tests", Frontend build (proven from the file).
- `EXPECTED_BROWSER_TESTS` stays 82: no `*_test.js` added or removed (proven from the diff). No DOM
  test asserts the changed sentence (grep). Engineer's 82/0 and module results: not re-run by me.
- **Deploy does not wait for CI.** It starts when Build Image succeeds (`deploy.yml` `workflow_run`).
  Last runs: build about 14 min, CI about 50-60 min. So dev changes before CI finishes.
- Production does wait for a person: the `production` environment has `required_reviewers` (proven,
  GitHub API). Approve only after CI on `main` is green.
- **Every automatic deploy runs `bench --site all migrate`** (`deploy.yml`, plan step, `migrate=true`),
  whether or not this change needs it.
- Last production deploy (run 51636949183): 29 min. Maintenance mode about 00:36 to 00:43 UTC,
  about 7 min for all seven sites (inferred from log times).
- No `bench build` by hand. The image build runs `bench build --production --app alvoraa_portal`
  (`deploy/Dockerfile:344`), and the deploy copies assets into the volume
  (`scripts/refresh_bench_files.sh`). **Never run `bench build` on the server.**
- No asset-version edit. `get_build_version()` is the modified time of `sites/assets/assets.json`
  (read in the running `compose-backend-1`, `frappe/utils/__init__.py:942`), used as `?v=` in
  `www/hrms-employee.html`.
- Running now (proven): production `prod-8ac53d6` (pin `.image.env` and five containers), dev
  `dev-f8ad292` (`.image.dev.env` and five containers). Disk 110 GB free. Python files identical to
  `f8ad2925` on both.
- `main` differs from `dev` only by `demo/` files, and a trial merge of this branch into `main`
  changes just the 7 ALV-815 files (proven, `git merge-tree`). If `dev` moves, check again.
- `deploy/nginx.conf` is not touched. The deploy still restarts the shared nginx, as always.

### 3. Commands. ALL FOR SURBHI TO APPROVE. None run

**A. Before anything (Surbhi, on the DTC desk, read only):** export the salary report and the daily
attendance workings report for November and December. These are the "before".

**B. Local to dev**

```bash
cd /Users/mac/hr-app/.claude/worktrees/alv-815-slab-red-survives-late-quarter
git fetch origin && git rebase origin/dev      # read anything that comes in
git push origin HEAD:dev                        # APPROVE: starts CI, build, dev deploy
gh run list --branch dev --limit 6
```

Checks on dev (read only). Expect `dev-<new sha>` three ways and the new sentence:

```bash
ssh root@100.127.29.62 'cat /var/www/html/hr-app/deploy/compose/.image.dev.env; docker ps --format "{{.Names}} {{.Image}}" | grep devstack; docker exec devstack-backend-1 bash -c "cd /home/frappe/frappe-bench && grep -c \"band_red and band_quarters > 0\" apps/alvoraa_portal/alvoraa_portal/payroll_rules.py; grep -c \"no red mark for being late\" sites/assets/alvoraa_portal/js/ess/portal.js"'
```

**C. dev to main** (only after testing on dev; night, IST)

```bash
cd /Users/mac/hr-app && git fetch origin
git worktree add --detach .claude/worktrees/release-alv815 origin/main
cd .claude/worktrees/release-alv815
git merge --no-ff origin/dev -m "Release: ALV-815 late quarter keeps the band's red"
git diff --stat HEAD^1 HEAD                     # only ALV-815 files, nothing under demo/
git push origin HEAD:main                       # APPROVE
gh run list --branch main --limit 4             # wait for CI green, THEN approve the deploy in GitHub
```

Then repeat the dev checks with `.image.env`, `compose`, and open the DTC salary report again. Diff it
with the export from step A: only red counts (and red money) on late days in the three bands should move.

### 4. The reprocess (separate approval, after release)

What it does (`payroll_reprocess.py`, proven): re-runs the rules and overwrites the saved verdict on
**every** record in the dates and employees given, changed or not. Skips submitted slips. Commits.
Writes one `Alvoraa Payroll Reprocess Log`.

**Correction to the earlier note:** the preview **does** show reds (before/after totals, and per day, in
the data and in the on-screen table). Only its money column is blind to reds, so it reads Rs 0.

**Do not run it for the 15 people over the whole period.** That rewrites 749 records, 357 of them never
worked out before (proven). It would publish new marks, quarters and holds on November days.

Run it date by date, only for the person on that date: 18 records on 14 dates (proven). The Payroll
Entry button cannot be used (the only entry is cancelled). Of the 18, 17 were last worked out before the
rule set was last edited (23 Dec) and 1 has a scan changed since, so the preview may show more than a
red. **Stop if it shows anything except: 18 days, reds 0 to 1, quarters and holds unchanged.**

Script, **not run or tested**. Save on the Mac as `/Users/mac/hrlocal-data/alv815_reprocess.py`; it is sent to the server on stdin. Dry run by default.

```python
import json, os, frappe
frappe.init(site="dtc.alvoraa.co", sites_path="."); frappe.connect()
from alvoraa_portal.payroll_reprocess import preview, apply
from alvoraa_portal.payroll_rules_apply import VERDICT_FIELDS
rows = frappe.db.sql("""select a.name, a.employee, a.attendance_date from `tabAttendance` a
  join `tabAlvoraa Attendance Slab` s on s.parent=a.company
   and a.alvoraa_attendance_percent>=s.percent_from and a.alvoraa_attendance_percent<s.percent_to
  join `tabEmployee` e on e.name=a.employee
  where a.docstatus=1 and s.quarters_off>0 and s.raises_red=1 and a.alvoraa_reds=0
   and ifnull(e.employment_type,'')<>'Contract'
   and a.alvoraa_rules_why like '%%No red: the late quarter replaces%%'""", as_dict=True)
dates = {}
for r in rows:
    dates.setdefault(str(r.attendance_date), []).append(r.employee)
print("records", len(rows), "dates", len(dates))
write = os.environ.get("APPLY") == "1"
if write:  # the undo copy, taken first
    old = frappe.get_all("Attendance", filters={"name": ("in", [r.name for r in rows])},
                         fields=["name"] + list(VERDICT_FIELDS))
    path = "/tmp/alv815_before_%s.json" % frappe.utils.now_datetime().strftime("%Y%m%d%H%M%S")
    json.dump(old, open(path, "w"), default=str); print("saved", path)
for d, emps in sorted(dates.items()):
    p = preview("Durga Trading Company", d, d, emps)
    print(d, p["totals"])
    if write:
        print(apply("Durga Trading Company", d, d, emps, confirmed=1)["log"])
```

```bash
# preview, writes nothing (APPROVE: runs code on production)
ssh root@100.127.29.62 'docker exec -i compose-backend-1 bash -lc "cd /home/frappe/frappe-bench/sites && ../env/bin/python -"' < /Users/mac/hrlocal-data/alv815_reprocess.py
# write (APPROVE separately, after reading the preview): take a backup, then add APPLY=1
ssh root@100.127.29.62 'docker exec compose-backend-1 bash -lc "cd /home/frappe/frappe-bench && bench --site dtc.alvoraa.co backup"'
ssh root@100.127.29.62 'docker exec -i -e APPLY=1 compose-backend-1 bash -lc "cd /home/frappe/frappe-bench/sites && ../env/bin/python -"' < /Users/mac/hrlocal-data/alv815_reprocess.py
```

Copy the undo file out of the container at once (`docker cp`), keep it off the repository (it is
personal data), delete it when no longer needed.

What Surbhi approves: (1) the preview run, (2) after reading it, the write.

**Undo:** no undo button. Either write the saved values back, or revert the code and run the same
dates again (gives the old result, with a new "worked out on" time and a second log).

Waive-off: a request charges what the engine says live (`alvoraa_attendance_waiver.py:125`), window
10 days. At most 5 of the 18 are still inside it today, fewer each day.

### 5. Watch after release

- Ping, portal opens, five production containers on one tag, workers healthy (the deploy checks these).
- DTC salary report against the "before" export (the real check of the change).
- Error Log on DTC, and waive-off requests on late days.
- A request raised before release on an affected day cannot be approved ("marks changed, ask again").
  DTC has 0 requests today, so none is affected now.

### 6. Rollback

Code (about 12-15 min, estimate; the image `prod-8ac53d6` is on the server, proven):

```bash
gh workflow run Deploy --ref main -f environment=production -f image_tag=prod-8ac53d6 -f run_migrations=false   # APPROVE, then approve in GitHub
gh workflow run Deploy --ref dev  -f environment=dev -f image_tag=dev-f8ad292 -f run_migrations=false           # dev equivalent
```

Then `git revert` on `dev` (and release it), or the next release brings the change back. Re-read the
tags on the day; if another release goes out first, "previous" is a different tag.

Reverting before the reprocess leaves nothing behind. **After** it, these stay: the saved red of 1 and
its wording on up to 18 records, the log rows, and any waive-off raised on those days. The screen would
then show a red the report does not charge, until the same dates are reprocessed on the old code.

### 7. Rows

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Tell Surbhi the November figure is far higher than 2 days before `main` | decision rested on it | pay report charges reds she did not expect | P1, Recommend | |
| OPS-2 | Export DTC reports before release, diff after | exact effect, no code | effect stays an estimate | P1, Recommend | |
| OPS-3 | Independent review and security check recorded before `main` (tier 1; none in the slice folder when read) | usage-discipline §1 | a pay change ships unreviewed | P1, Recommend | |
| OPS-4 | Approve the production deploy only after CI on `main` is green | deploy does not wait | untested code live | P1, Recommend | |
| OPS-5 | Reprocess the 18 records date by date, never the whole period | 357 unworked days would be published | marks appear that nobody asked for | P1, Recommend | |
| OPS-6 | Release at night IST | about 7 min maintenance on all seven sites | staff blocked at check-in | P2, Recommend | |
| OPS-7 | Fix the `late_quarter_after_minutes` help text in this release (and bump the JSON `modified`) | every automatic deploy migrates anyway, so no extra cost | screen help says "no red", which is now wrong | P3, Recommend | |

### 8. Verdict

**Ready with conditions** for `dev`: CI result read, and nothing else in the way.
For `main`: OPS-1 to OPS-4. The reprocess is its own later approval (OPS-5).

Not checked: full app suite; any screen in a browser; DTC report names on screen; the reprocess script;
new money total; whether DTC itself agrees with charging past days.

Subtract pass: removed monitoring tooling, capacity and performance sections (one `if`, no new query).
