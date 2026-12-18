# 07 DevOps inputs - slice 186 (hide HR notes on the Salary Slip from the employee)

## §1 Brief - 17 Dec 2026

Read: worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, SHA a4fca9c82. No bench, container, dev or production access used by me. The production facts (Employee reads Salary Slip on 7 sites, 0 notes) come from the brief and are **not checked by me**.

**Headline: no migrate, no data change, no new container or job. Run cost is close to nothing. One red flag matters: the existing Employee Advance Comment guard probably would NOT stop the getdoc / docinfo paths, so copying it alone may leave the leak open.**

### What I read (proven, from files)

- `hooks.py` already has `permission_query_conditions["Comment"]` and `has_permission["Comment"]`, both pointing at `advance_access.py` (lines ~783 and ~821 at this SHA). `comment_query_conditions` adds an SQL filter on `tabComment` for Employee Advance only and leaves other doctypes alone. `comment_has_permission` is the one-row version.
- `Salary Slip` already has `doc_events.onload` (`recovery_limit.slip_onload`) and `on_update` (`payroll_slip.post_slip_notes`, which calls `doc.add_comment("Comment", text)`).
- The Comment hook has one owner today. Frappe allows one function per doctype in these two dicts (not checked: whether it accepts a list here). So slice 186 must **extend the Advance functions**, not add a second entry.

### Red flags - paths that return comments (all INFERRED from Frappe v15 behaviour; Frappe source is not in this repo and I did not open it this session. The engineer must read it on the bench before trusting any row)

| Path | Does the Comment permission hook cover it? | Label |
|---|---|---|
| `frappe.desk.form.load.getdoc` / `get_docinfo` (the slip form's comment timeline) | **Probably not.** I believe `get_comments` there reads with `frappe.get_all`, which skips permission checks. If so the Advance guard never protected this path either. | inferred, must test |
| `/api/resource/Salary Slip?fields=["_comments"]` and any list/report read | Not covered by a Comment hook at all. `_comments` is a text column on the slip row itself (first ~97 chars of each comment). Needs its own rule, e.g. blank it for non-HR on read. | inferred (from brief) |
| `frappe.client.get`, `/api/resource/Salary Slip/<name>` | Returns the document; `_comments` column comes with it. Same fix as the row above. | inferred |
| `/api/resource/Comment` and `frappe.client.get_list("Comment")` | Covered by `permission_query_conditions` and `has_permission` if extended to Salary Slip. | inferred |
| reportview `get`, `export_query`, Report Builder export | `_comments` can be a requested column. Same as list row. | inferred |
| Print, PDF, email of the slip | Comments are not in the stock print format. Not checked against our custom formats. | not checked |
| Realtime `doc_update` / `docinfo_update` events | Frappe sends a "docinfo changed" ping to the doc's viewers; I believe the payload names the doc, not the note text. When HR adds a comment, the employee's open slip may refetch via getdoc. | not checked |
| Version history (`Version` doctype, docinfo `versions`) | Comments are not Version rows. But a Version row for the slip may hold changed fields; any text copied from a note into a field would leak. | inferred |
| `Comment` rows of type other than "Comment" (Info, Edit, Label, Assignment, Shared) | The Advance guard filters by reference doctype, not comment type. A Salary Slip guard would hide the "Info"/"Edit" timeline entries too. Decide whether that is wanted. | proven for the Advance code; the choice is open |
| Mobile app / portal slip page | The portal may build its own slip view. Not checked whether it calls getdoc. | not checked |

**Why this matters:** the same trap is already possible for Employee Advance. If getdoc leaks there, that is a second finding for the security agent. I did not test it.

### What this adds to run

- **Hooks:** extend two existing functions (Comment query condition, Comment has_permission). If a hook is also needed for `_comments`, that is one more `doc_events` / `onload`-style function on Salary Slip (or a small override of the read path). No scheduler job, queue, worker, nginx, image or compose change. (proven for the files above)
- **Per-request cost (estimate, not measured):**
  - Comment list reads: one extra `or`-condition in SQL, plus for Salary Slip a sub-select on `tabSalary Slip` by the user's employee. Comment is indexed on `reference_doctype, reference_name` in stock Frappe (not checked). Negligible on one slip.
  - getdoc on a slip: if a filter is added, one more `frappe.db.get_value` for the slip's employee; the doc is already loaded. Sub-millisecond.
  - List and report reads: if `_comments` is blanked in Python for each row, cost grows with rows. A payroll register of ~2,000 slips is a loop of 2,000 cheap string assignments. Fine. **Avoid an extra query per row.**
  - Budget: `nfr-budget.md` not re-read for this brief; no number here is a measurement. Measure `getdoc` before and after on the local bench once built; ask for the budget line then.
- **Run cost in money:** nil. No new container, storage or paid service.

### Migrate or data changes

- **Migrate:** none expected. No new field, DocType or fixture. (inferred - depends on the engineer's design)
- **Existing `_comments` values:** 0 notes on production today (from the brief, not checked by me). So there is nothing to clear. **Recommend:** do NOT write a clearing patch. A guard that hides on read makes it unnecessary, and a patch that overwrites `_comments` is a one-way data step. If one is ever needed, it must be a separate approved step.
- **Dev and local tenants:** not checked. Dev and the demo sites may already hold held-day notes (post_slip_notes has run since slice 067). Hiding on read covers them with no data change.

### CI gates that should stop this regressing

| Gate | Why | Cost |
|---|---|---|
| A test as an Employee user: slip with a Comment, then call getdoc, get_docinfo, `/api/resource/Salary Slip` with `_comments`, `frappe.client.get`, and `Comment` get_list. Assert the note text is in none of them, and that the employee still reads own slip. Plus HR still sees the note. | One test per path is the only way to catch the hole in the row above. A test that only checks the Comment list would pass while getdoc leaks. It must be shown to fail before the guard is added. | small, runs in the normal app test job |
| A test that the held-day note really is posted on a fresh slip (so the guard is not hiding an empty set). | An empty result is not a finding. | small |
| `scripts/check_app_integrity.py` (already in ci.yml) | catches a duplicate hook key | already there |

No new script or workflow is recommended. Not recommended: a generic "no comments leak on any doctype" scanner (over-engineering for one doctype).

### Rollout shape (brief level)

local -> dev -> main, each on the user's word. Rollback is "redeploy the previous tag with migrations off" (no migration to undo). Nothing needs a rehearsal copy. After the deploy, read back as an Employee on dev (see the test above) rather than trusting a green run.

### Subtract pass

Removed from my first draft: a data-clearing patch, a realtime-event filter, an index on Comment, and a CI scanner. Kept only what the three open risks above need.

### Decisions needed (rows)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Recommend:** engineer reads Frappe's `get_comments` / `get_docinfo` on the bench and shows, with a failing test, whether the Advance Comment guard stops getdoc. Do not copy it blind. | A guard that covers the list but not the form leaves the leak open. | Employees keep reading HR notes on their own slip. | P1 | |
| OPS-2 | **Recommend:** also cover the `_comments` column on Salary Slip reads (form, list, reportview, export). | It is a separate leak of the first ~97 characters, outside the Comment doctype. | Part of each note still leaks. | P1 | |
| OPS-3 | **Recommend:** extend the existing Comment hook functions; no second hook entry. | One owner per doctype in `hooks.py`. | A duplicate or overridden hook silently drops the Advance guard. | P2 | |
| OPS-4 | **Recommend:** no patch to clear `_comments`; hide on read. | 0 notes today; a data overwrite is one-way. | None. | P3 | |
| OPS-5 | **Consider:** decide whether "Info"/"Edit" timeline rows on the slip are hidden from the employee too. | Guard by doctype hides them all. | An employee sees an odd, empty timeline. | P3 | |
| OPS-6 | **FYI:** check the same getdoc gap for Employee Advance (security agent). | Same code, same doubt. | A second live exposure. | P2 | |

## §2 Design - 18 Dec 2026

Read: worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`; files `01b-ux-design.md`, `prototype-v1/index.html`, `alvoraa_portal/alvoraa_portal/public/js/salary_slip_recovery.js`, `recovery_limit.py` (`slip_onload`), `hooks.py` (`doctype_js`, line ~141). No bench, container, dev or production touched. Frappe's own source was **not opened**, so every Frappe-behaviour row is **inferred**.

**Headline: no page-weight or load change. No bench build. One catch in the design: the hint text must not be written into the JS file, and hiding must never be the only guard.**

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-7 | **Recommend:** send the hint wording from the server, inside the HR-only onload value, not as a string in `salary_slip_recovery.js`. | The JS file is sent to every user who opens a slip, employees too. A string in it reaches the employee's browser and tells them hidden notes exist. (proven: `doctype_js` is not role-gated, and `slip_onload` is.) | Employee can read the hint in the page source. Small, but it is the exact thing the brief says must not happen. | P2 | |
| OPS-8 | **Recommend:** the server flag must be set for HR on every slip status, including cancelled and not over limit. Today `slip_onload` returns early for a cancelled slip and sets nothing when not over limit. | Hint is meant for draft, submitted and cancelled. New flag needs its own early-return rules. (proven from `recovery_limit.py` lines 76-89) | Hint missing on cancelled or normal slips; or the code is tied to the over-limit result. | P2 | |
| OPS-9 | **Recommend:** treat hiding the Activity area as cosmetic only. The real block is OPS-1 and OPS-2 (server stops note text and `_comments` leaving the server). | CSS or JS hiding leaves the data in the browser's network response. Anyone can read it in the browser tools. | Leak stays open while the screen looks clean. | P1 | |
| OPS-10 | **Recommend:** the test must read the raw server answer as an employee (getdoc, docinfo, `_comments`), not look at the page. | A page test passes while the data is still sent. | False pass. | P1 | |
| OPS-11 | **FYI:** after the dev deploy, open one slip as an employee and view the raw getdoc response. | See above; checks the landing, not the green run. | Unverified release. | P2 | |

### Page weight and load (3G budget)

- **No new file, route, image, font or request.** One existing JS file gains a few lines (inferred: well under 1 KB). The hint is plain text. (Fact: prototype has one `<script>` block, no external link, image or font; it is a review page, not shipped.)
- **Measured:** nothing. I did not time the form. `nfr-budget.md` was not re-read for this section, so I quote no budget figure. For a few JS lines I expect no visible change; **not measured**.
- **Server side:** adding a flag to the existing onload is a role check on values already loaded. Estimate: no extra query. If the engineer adds a database lookup for the employee link, that is one query per slip open. Say so then.

### Caching and what a deploy needs

- **No `bench build`, no assets step.** `doctype_js` files are read by Frappe from the app folder and sent inside the form's doctype answer, not built into a bundle. (**Inferred**, from how Frappe 15/16 works; not read in source this session.) This matters because `frappe-conventions.md` warns `bench build` can take portals offline.
- **Likely needs a restart and `bench clear-cache` on the dev and production sites.** The form definition is cached in Redis, so old JS may keep being sent. (**Inferred**; slice 181 added to this same file the same way.) Both are commands that need the user's approval. Whether the engineer's change also needs a migrate: none expected.
- **Browser cache:** an employee or HR with the slip open may keep the old script until a reload. **Not checked** how Frappe keys it. Harmless: old script just means no hint and no hiding. The server guard does the protecting, so no cache-bust is needed.
- Post-deploy proof (three ways, per the deploy lessons): image tag on every container, the file inside the container has the new lines, and the raw getdoc as an employee. For the JS line: the file in the app folder in the container, since assets are not involved.

### What must never be public or reach the employee's browser

| Item | Must the employee's browser receive it? | Label |
|---|---|---|
| Hint wording | No. Server sends it to HR only (OPS-7). | proven risk, fix inferred |
| Comment text (held-day note etc.) | No. In getdoc/docinfo, Comment list, `_comments`. Server stops it (OPS-1, OPS-2). | inferred, must be tested |
| Version / change-history rows | No. docinfo carries Version rows; if hidden only by JS the old values and who changed what are still in the response. Needs the same server cut. | inferred |
| Name of the person who wrote a note | No. Same rows. | inferred |
| A flag such as "hide_activity: true" | Harmless to send. It carries no data. | inferred |
| Realtime "doc updated" ping when HR adds a note | Employee's open slip may refetch. Payload believed to be name only, no text. | not checked |
| Print / PDF / email of the slip | Not checked against our custom print formats. | not checked |
| ESS portal Pay screen | Not checked whether it calls getdoc. | not checked |

### Subtract pass

Removed from my draft: a CDN or asset-versioning note (no asset added), a Redis cache design (none needed), a separate "version rows" patch (data is not changed). Removed nothing from the table above after the check.
