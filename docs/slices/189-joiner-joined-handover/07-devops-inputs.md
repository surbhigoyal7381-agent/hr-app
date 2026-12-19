# Slice 189 — DevOps inputs

Advice only. The Decision column is Surbhi's. Nothing was deployed, no live site probed, nothing committed.

## §1 Brief — first look (19 Dec 2026)

**Risk tier: 1.** It holds personal documents (CV, offer letter), creates an Employee, and sends notices to everyone.

**What I read:** worktree `189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `b0553902`. Files: `alvoraa_portal/alvoraa_portal/joiner_public.py` (upload limits, lines 95-101, 660-790), `joiner_to_employee.py` (link and copy, 186-412), `joiner_housekeeping.py` (`_tell`, 295-325), `announcements.py` and `notices.py` (docstrings), `deploy/compose/docker-compose.app.yml:212`, memory `email-sending-brevo.md`, slice 182 `07-devops-inputs.md`. **Not checked:** any bench, site or live tenant; real file sizes; headcount per tenant; whether `mute_emails` is on today.

### Headline

**1. Nothing new to run.** No new app, queue, worker, container or volume. Everything fits existing code and tables [inferred; the slice code does not exist yet].
**2. Do not rely on e-mail for any of this.** E-mail is muted bench-wide (set from `MUTE_EMAILS` in the compose file) and `dtc.alvoraa.co` has no MX [from memory, not re-checked]. Use `Notification Log`, as slices 076 and 083 do.
**3. The biggest risks are logic, not load:** a second press on "Joined", and a past or future joining date against payroll.

### What it adds, with cost

| Item | Reading | Label |
|---|---|---|
| CV and offer letter, HR side | Joiner uploads today cap at 5 MB a file, 12 files and 20 MB per joiner, stored `is_private: 1` (`joiner_public.py`). HR's uploads should reuse that cap and the same private path, not a new one | proven (read) |
| Storage | Two mandatory files plus optional ones: about 1-5 MB a joiner [estimate]. 100 joiners a month is roughly 0.1-0.5 GB a month before copying. Not a cost you will see | estimate |
| Copy to Employee | Today the copy makes **a new private `File` row**; the photograph shares bytes, the documents are re-stored (`store_a_copy`). So each document costs its size twice until the joiner row is erased by the nightly job | proven for the pattern; the doubling is inferred |
| Request or background job | One press = one lock, one Employee insert, up to 12 file copies. Estimate 1-3 s [not measured]; the 500 ms API budget in `nfr-budget.md` will probably be missed if copies run in the request. **Recommend:** measure with 12 x 5 MB on the local bench first. Only if it misses, move the copy (not the Employee insert) to the existing `default` queue, and **never pass file content or secrets as job arguments** | inference |
| Notices: Payroll, Leadership, HR | A few dozen rows per hire. Trivial | estimate |
| Home notice to everyone, DTC about 500 people | **One Notification Log row per person, as slice 076 does it** (commit every 200 rows, skip anyone who already has one). 500 rows per joiner, about 50 joiners a month at one tenant = 25,000 rows a month [estimate, rows are small]. A **single shared "who joined" row read by all** would cost 1 row, not 500. **Recommend the shared read** for the Home card, and per-person rows only for the manager, payroll, HR and the joiner | inference; **Consider** |
| Realtime | **Not needed.** Home loads on page open; the manager's "joinings soon" list and the Home card can wait for the next load. Realtime adds socket load for no gain on a phone that opens the app once a day | recommend |
| Welcome note from colleagues | Plain text, **cap 300 characters**, one note per sender per joiner, and a cap of, say, 100 notes per joiner [numbers are my proposal, not a measured need]. Rate limit: 10 notes per sender per hour. Stored as a `Notification Log` row for the joiner (type Alert, so no e-mail). 500 notes x 1 KB = 0.5 MB. Storage trivial | estimate |

### Red flags (each one needs an owner before the spec)

| ID | Flag | Recommendation | Level | Decision |
|---|---|---|---|---|
| OPS-1 | **Manager presses "Joined" twice, or HR and the manager both act.** Two Employees for one person is the worst outcome and cannot be undone | Re-read the joiner row under a lock (the pattern `link_the_employee` already uses: `for_update`), refuse if `employee` is already set, name the existing Employee in the refusal. A test must press twice | P1 · Recommend | |
| OPS-2 | **Joining date versus payroll.** Today's date as joining date may fall in a month whose payroll is already run, or the agreed date may be days earlier or later than the press. Backdated attendance and salary for a closed period are money | Agreed date from HR is information only; the Employee gets the press date, as asked. Show the manager both dates and say plainly if the press is late. Ask payroll for the cut-off day. **Question for Surbhi:** what if the press comes after the agreed date? | P1 · Recommend | |
| OPS-3 | **Documents must never become public.** Copies from private joiner files must stay `is_private: 1` | Reuse `store_a_copy`; add a test that no copied `File` has `is_private = 0` and that the URL needs a login. Never take a document from a public path | P1 · Recommend | |
| OPS-4 | **Notification text must name a reference, not a person or a document.** Slice 079 chose this on purpose: a notification can be copied into e-mail or a screenshot | Say "A joining is ready: JS-xxxx", not the name, salary or file name. The welcome card on the joiner's Home may name them: they are an employee by then | P2 · Recommend | |
| OPS-5 | **"Shown so it is not ignored" must not mean e-mail.** Muted e-mail looks like success and nothing arrives | Use a Home card the manager cannot miss (count on the bell plus a pinned card until pressed). **Read the mute switch on each tenant before you promise anything else** | P2 · Recommend | |
| OPS-6 | **Notes: spam and abuse.** 500 people can fill one joiner's bell with notes; one note can say anything | Size cap, one note per sender per joiner, per-sender rate limit, plain text escaped on the way in and out (slice 076 stores HTML-escaped), sender name shown, HR can delete. No attachments in notes | P2 · Recommend | |
| OPS-7 | **Scope: multi-company.** The Home card and the notes must reach only the joiner's company. A group-level tenant can hold several | Use the same audience rule as notices (`access.notice_audience_conditions`); never "all enabled users" | P1 · Recommend | |
| OPS-8 | **Welcome message "for a week, can switch off".** Needs one stored flag per user and a date check; no job | Compute from Employee `date_of_joining` plus 7 days at read time. Store only the switch-off. No scheduled job | P3 · Consider | |
| OPS-9 | **Retention.** The nightly job erases joiner data after the Employee is made. CV and offer letter now sit on the Employee under the existing document rules | Counsel's slice 182 answers cover what is kept and for how long [not re-read]. Ask: do HR's mandatory CV and offer letter fall under the same rule? | P2 · Ask | |
| OPS-10 | **Migrate.** New fields (joining date, manager) on the joiner row need a migrate on every tenant | Rehearse on a copy (`REHEARSAL.md`) at §5. No data patch; do not put anything in `patches.txt` | P2 · Recommend | |

### Subtract pass

I removed: a realtime channel, a background-job recommendation (kept only as "if measured to miss"), a new notes doctype (reuse `Notification Log`), any new scheduled job, an e-mail path. Nothing else removed.

### Questions

1. **(Must know, Surbhi)** If the manager presses "Joined" after the agreed date, which date do payroll and attendance start from? Default: the press date, with a visible warning.
2. **(Should know)** Is one shared Home card for everyone acceptable, or must every employee have their own row to mark as read? Default: shared card, each person can hide it for themselves.
3. **(Should know)** Real payroll cut-off day per tenant.

Left behind: this one file. I ran only read commands.
