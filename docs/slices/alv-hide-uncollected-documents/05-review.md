# 05 — Senior architect review: hide the document types the employee does not send

**Verdict: SHIP WITH FIXES.** The code does what she asked, in the smallest way, and
the one JS test I could run fails for the right reason when I break the change. Two
things need her written yes before it goes to a tenant: the employee also loses the
**View** button on documents HR holds about her, and the expiry email and bell still
name documents the card no longer shows.

`SHIP WITH FIXES` is advice. It is not permission to deploy.

## What I read, and where

| Thing | Value |
|---|---|
| Worktree | `/Users/mac/hr-app/.claude/worktrees/hide-uncollected-docs` |
| Branch under review | `slice/hide-uncollected-docs` at `2bd91c58c` |
| Base | `ffdbc40f2` |
| `origin/dev` when I fetched | `df458a6fc` |
| Commands I ran | `git diff ffdbc40f..2bd91c58c`, `git merge-tree --write-tree origin/dev HEAD`, `node alvoraa_portal/tests/portal_visibility_100_test.js`, two mutated runs of that same JS suite |
| Commands I could **not** run | `bench run-tests` for the 3 new Python tests. `hrlocal-bench` bind-mounts `/Users/mac/hr-app` (the shared checkout), not this worktree — `docker inspect hrlocal-bench` proved it. Building a stack for the branch was out of scope for a read-only review. |

**There is no `00-impact-analysis.md`, no brief and no functional spec for this change.**
`docs/slices/alv-hide-uncollected-documents/` did not exist until I made it for this
file. By `CLAUDE.md` §2 the change skipped steps 1–3. For a change this small that is a
defensible call, but it means there are no acceptance criteria to walk and no NFR claim
to check the code against, so **this slice is unreviewable against a spec**. I reviewed
it against her two recorded sentences instead. *(Proven: `git status`, `ls docs/slices`.)*

---

## Findings, worst first

### 1 — P2 / Major. The employee also loses the **View** button on documents HR holds about her

- `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js:5192`
- `alvoraa_portal/alvoraa_portal/hr_api.py:4193`

**What happens.** The card draws a **View** button on any row where `has_file` is 1:

```js
if (r.has_file) action += "... mpfOpenDoc('"+esc(r.name)+"', this, 'open_my_document') ...>View</button>";
```

That button is the only way an employee can download her own copy of a document HR
uploaded — an appointment letter, an offer letter, a Company Issued card, a PF form, or
an Aadhaar copy HR attached at joining. Those rows are of types with `collect_from` of
`HR`, `Store Admin` or `Manager`. After this change `hr_api.py:4193` filters them out of
`rows` entirely, so the row is gone and the button with it.

**Concrete input.** A DTC employee has one row of type "Appointment letter",
`collect_from = "HR"`, `status = Verified`, `attachment` set. Before: her My Documents
card lists it with a Verified badge and a **View** button; she can download it. After:
the row is not in the reply, the card does not mention it, and she cannot download it
from the portal at all. *(Proven by reading the two files. Not checked: whether DTC
actually has such a type — see finding 5.)*

**Why this is a finding and not a bug.** This is exactly what "hide them completely"
means, taken literally. But her ask was about *clutter on the profile*, and the View
button is a capability, not clutter. **This is the direct answer to her question (e): yes,
this changes what employees can do, not only what they see.** She should say yes to that
in writing, or the fix below.

**Smallest fix if she does not want the capability lost.** Keep the row when it has a
file, drop it when it does not. In `hr_api.py`, instead of filtering `document_type`,
fetch all rows and drop only the ones that are both not hers to send and have no file:

```python
rows = [r for r in rows if (types.get(r.document_type) or {}).get("collect_from") == "Employee" or r.attachment]
```

That removes every "Pending — collected by HR" nag row (which is all she complained
about) and keeps the download. It costs one more line and no extra query. **I am not
recommending one over the other — this is her call, not mine.**

### 2 — P2 / Major. The expiry email and bell still name documents the card no longer shows

- `hrms/hrms/alvoraa_employee_documents/employee_documents.py:367`, `:379`, `:395`, `:485`

**What happens.** `expire_documents()` selects rows by `expiry_date` and `status` only —
there is no `collect_from` filter at line 367 or in the "expiring soon" loop. It then
calls `_notify(...)` at 379 and 395, and `_notify` puts the employee on the recipient
list at line 485:

```python
recipients = [u for u in [emp.user_id, *(u for u in hr_users if employee in scope[u])] if u]
```

So the employee gets an email **and** a portal bell notification naming a document type
that is nowhere in her portal, with nothing she can do about it.

**Concrete input.** A type "Police verification", `collect_from = "HR"`, `has_expiry = 1`,
one row on an employee with `expiry_date` = yesterday, `status = Verified`. The nightly
job sets it Expired, then emails her: *"Employee document expired: … Police
verification"*. She opens My Documents. It says **"You have no documents to send."** She
has no way to find out what the email means. *(Proven by reading the code path end to
end. Not checked: whether DTC has a non-Employee type with `has_expiry` set.)*

Note the contrast: `chase_documents()` at line 418 **does** filter
`{"collect_from": "Employee"}`. So the daily reminder was already right and the expiry
notice was already inconsistent with it. This change makes that inconsistency visible to
the employee for the first time.

**Smallest fix.** Add the same filter the chase job already uses to the recipient list in
`_notify`: include `emp.user_id` only when at least one of that employee's rows in the
batch is of a type with `collect_from == "Employee"`. HR's copy of the notice is
unaffected. **Out of this branch's scope** — raise it as its own ticket, do not grow this
change (`no-over-engineering.md` §6).

### 3 — P3 / Minor. Test 2 can fail for a reason that has nothing to do with the change

- `alvoraa_portal/alvoraa_portal/tests/test_my_documents_only_collected_by_me.py:64-70`

```python
out = self._as_employee()
self.assertEqual(out["rows"], [])
self.assertEqual(out["summary"], "")
```

**What happens.** This asserts the employee's **whole** list is empty. The fixture
employee is `fixtures_078.people()["no_photo"]`, shared through
`test_joiner_to_employee_082._Base.setUpClass:110`. `fill_checklist`
(`employee_documents.py:163`) gives a new Employee one Pending row per **applicable**
type, and `applicable_types` (line 140) returns every type that has no grade and no
designation set — it does not filter on `collect_from`. So the moment anything in the
test run creates an `Employee Document Type` with `collect_from = "Employee"` **before**
that fixture employee is inserted, this employee carries a Pending row, and the
assertion fails while the code under test is perfectly correct.

Test 1 in the same file guards against exactly this with `_only_ours(out)`. Test 2 does
not, which looks like an oversight rather than a decision. *(Inferred — it rests on
reading `applicable_types`, `fill_checklist` and `_Base.setUpClass`. I could not run the
suite to see it either pass or fail.)*

**Smallest fix.** `self.assertEqual(self._only_ours(out), [])` and assert the summary does
not count the HR row, the way test 1 does.

### 4 — P3 / Minor. Test 3 cannot fail because of this change, and the file leaves two document types behind on the test site

- `test_my_documents_only_collected_by_me.py:72-83` and `:22-27`

**Test 3** (`hr_still_sees_every_type`) calls
`employee_documents_read.get_employee_documents`. **Nothing in this diff touches that
module** — I checked, the diff is five files and that is not one of them. So the test
cannot go red as a result of this change. It is a useful regression guard for a future
narrowing, and it is honest about being one, but **it is not evidence for question (d)**.
The evidence for (d) is in the next section, read from the source. Keep the test, do not
count it. Its patch target is right, by the way: `_plan_on` imports `has_feature` from
`alvoraa_portal.subscription` inside the function body
(`employee_documents_read.py:77-80`), so `patch("alvoraa_portal.subscription.has_feature")`
takes effect. *(Proven.)*

**The leftover types.** `setUp` creates `S100OnlyMineSendType` and `S100OnlyMineHrType`
and `_clean` only deletes **rows**, never the two types. Both have no grade and no
designation, so `applicable_types` returns them for ever after, and **every Employee
inserted later in the same test run gains two extra Pending rows and a changed
`documents_summary`**. I cannot name a specific test that this breaks without running the
suite, so I am not ranking it higher — but it is the same class of fault as finding 3,
pointing the other way. *(Inferred.)* Register the two types in `addCleanup` as well.

### 5 — P3 / Minor. One line of the card can now only print nonsense

- `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js:5198`

```js
} else if (!r.has_file && r.status !== "Verified") {
  action += "...collected by " + esc(r.collect_from || "HR") + "</span>";
}
```

**What happens.** Every row that reaches the browser now has `collect_from == "Employee"`.
That branch existed to say *"collected by HR"* on a row the employee cannot fill. It can
now only ever render **"collected by Employee"**, which is meaningless to the reader.

**Concrete input.** HR sets a row of an Employee-collected type to `Received` by hand
without attaching a file. `employee_can_act` returns False (Received is not in
`OPEN_STATUSES`), `has_file` is 0, status is not Verified, so the card prints
*"collected by Employee"* next to that document. The same text appears on every open row
for an employee whose `status` is not `Active`. *(Proven by reading the condition against
`employee_can_act` at `employee_documents.py:29-38`.)*

The branch is not in the diff, but the diff is what made it wrong. **Delete it** — see
"What to delete".

### 6 — P3 / Minor. The merge into `dev` conflicts, in the test file only, and the two intents do not fight

Covered in full under question (g) below. One mechanical conflict in
`alvoraa_portal/tests/portal_visibility_100_test.js`. `portal.js` auto-merges.

### 7 — P4 / Nit. "Hidden" is not "forbidden", and that is worth knowing

`employee_documents_read.open_my_document:338-353` has no `collect_from` check. It serves
any row whose `parent` is the caller's own Employee record. So an employee who already
knows a row name can still download a now-hidden document of her own. **This is not a
leak** — it is her own document, and there is no path by which she learns another
person's row name. I mention it only so nobody later reads "hidden completely" as an
access control. *(Proven.)*

---

## Her seven questions, answered

### (a) Does it match the ask — proven

**The field name is right.** `Employee Document Type.collect_from`, a Select, label
*"Collected By"*, `reqd: 1`, `default: "Employee"`, options exactly
`Employee`, `HR`, `Store Admin`, `Manager`
(`hrms/hrms/alvoraa_employee_documents/doctype/employee_document_type/employee_document_type.json`).
I read the JSON; I did not take the name from the brief. **Proven.**

So, from `hr_api.py:4186` and `:4193`:

| Type's `collect_from` | Before | After |
|---|---|---|
| `Employee` | shown | **shown** |
| `HR` | shown, no upload | **hidden** |
| `Store Admin` | shown, no upload | **hidden** |
| `Manager` | shown, no upload | **hidden** |
| type row deleted after the document row was made | shown, blank collector, no upload | **hidden** |

Because `collect_from` is `reqd: 1` with a default, there is no fifth case — no type can
have it blank. **Proven.** The last row is a behaviour change nobody wrote down: a row
whose type has since been deleted now disappears. The employee could never act on it
anyway, so I rank it a nit, not a finding.

Her decision was "hide them completely", and that is what the code does: the rows are
never read from the database, so nothing reaches the browser. The test's
`assertNotIn(HR_TYPE, str(out))` asserts exactly that. **Proven.**

### (b) Does it break upload — no. Proven

There are two gates, and the change touches neither.

1. `employee_can_act(employee_status, row_status, collect_from)`
   (`employee_documents.py:29-38`) returns True only for `Active` **and**
   `collect_from == "Employee"` **and** status in `("Pending", "Rejected", "Expired")`.
2. `send_my_document` (`hr_api.py:4262`) re-reads `collect_from` from the database itself
   and calls `employee_can_act` again. `attach_document`
   (`employee_documents.py:281-295`) then checks `collect_from != "Employee"` a third
   time and throws.

**Nothing uploadable is now hidden.** Every hidden row has `collect_from` in
(`HR`, `Store Admin`, `Manager`) or a deleted type, and `employee_can_act` already
returned False for all of those — so no hidden row ever had an Upload button. **Proven.**

**Nothing shown is un-uploadable in a misleading way.** Every shown row has
`collect_from == "Employee"`, and `can_upload` is computed with the same one rule the
server enforces. A Received or Verified row still shows no Upload button, which is the
slice-100 lock, unchanged. **Proven.**

The one race is pre-existing: if someone flips a type from `Employee` to `HR` between
page load and upload, the server refuses with a clear message. Unchanged by this diff.

### (c) The summary change — what else reads the stored field

**Short answer: nothing on any employee screen, and no report, notice, export or
notification. The stored field feeds two HR-facing form fields and nothing else. A
disagreement between the employee's card and HR's screen is now possible, it is
by design, and it is harmless — but it is written down nowhere.**

I grepped the whole tree for `documents_summary`, `refresh_summary` and `summary_text`
across `.py`, `.js`, `.html`, `.json`, `.csv` and `.md`. Every reader:

| Reader | What it is | Scope it uses | Changed by this diff? |
|---|---|---|---|
| `Employee.documents_summary` Custom Field (`hrms/.../setup.py:15-30`) | a read-only Data field on the Employee form's Documents tab — **Desk, HR only** | **all rows** | no |
| `Employee Onboarding.documents_summary` Custom Field (`setup.py:39-48`) | read-only Small Text on the Onboarding form — **Desk, HR only** | **all rows** | no |
| `hr_api.get_my_documents` reply | the employee's own card | **was all rows; now the rows shown** | **this is the change** |
| `refresh_summary` writers (`employee_documents.py:200, 237, 274, 314, 377`; `joiner_to_employee.py:351`; `employee_documents_read.py:318`) | recompute the stored field | all rows | no |
| `demo/pp_jewellers/seed_*.py`, `verify_ppj.py` | demo seeds | all rows | no |
| `hrms/.../tests/test_employee_documents.py:92, 102, 142, 175` | tests of the stored field | all rows | no |

**There is no reader of the stored field on any portal screen** — `portal.js` does not
contain the string `documents_summary` at all. The employee's card gets its number only
from the reply. **Proven.** `refresh_summary` and the stored field are genuinely
untouched; the builder's claim holds.

**Is a contradicting pair of numbers now possible? Yes, and here is exactly where.**
An employee with 6 Employee-collected rows (all Pending) and 2 HR-collected rows (both
Pending). Her card reads **"6 pending"**. HR opens the same person in Desk → Documents
tab and reads **"8 pending"**. Two different numbers for the same person on two screens.

That is not a defect, because the two numbers answer two different questions and HR can
see the rows behind theirs. **It is a defect only if nobody knows**, and right now the
only record of it is a two-line code comment at `hr_api.py:4225`. Say it in the HR-facing
field's description, or accept it in writing. I rank it **P3**, worth one line of
documentation, not a code change.

**On the builder's other claim:** yes, this removes one query — the
`frappe.db.get_value("Employee", ..., "documents_summary")` call is gone, and the types
query now returns fewer rows. Net query count goes **down by one**. **Proven by reading
the diff.** I did not measure it.

**And the summary change was necessary, not a ride-along** — see (h).

### (d) HR's view — it cannot be narrowed. Proven, and loudly: the two views are *not* the same function

HR's document view comes from
`alvoraa_portal/alvoraa_portal/employee_documents_read.py:104` —
`get_employee_documents(employee)`. **That file is not in the diff.** The five changed
files are `hr_api.py`, `public/js/ess/portal.js`,
`tests/test_my_documents_only_collected_by_me.py`, `translations/hi.csv` and
`tests/portal_visibility_100_test.js`.

And it could not be narrowed even by accident, because it selects types on a different
basis entirely (lines 106-121):

- it starts from `ticked_types()` — the organisation's chosen list;
- for a caller holding `HR Manager` or `System Manager` it **adds every type that has a
  file on that employee's record**, ticked or not (`attachment: ["is", "set"]`);
- **it never reads `collect_from` as a filter.** It only passes `collect_from` through as
  a label so a row with no file can say who collects it (line 141).

So HR keeps seeing every type, including the ones the employee no longer sees. **Proven.**

I also checked that an ordinary employee cannot reach that function and see the hidden
types through the back door. `get_employee_documents` → `_guard`
(`positions_profile.py:79`) → `may_view()` (`register.py:68`) → Frappe read permission on
`Alvoraa Position`. That DocType's shipped JSON grants read to **HR Manager and System
Manager only** — I parsed the permissions block. **Proven**, with one caveat: a tenant
could add a Custom DocPerm. DTC is the one tenant known to hand-write its own permission
rows, so **not checked for DTC** — the one query that settles it is
`select role from \`tabCustom DocPerm\` where parent = 'Alvoraa Position'` on that site.

The other two surfaces that print `collect_from` — `portal.js:10639` (the Organisation
settings document-type picker, fed by `get_document_type_choices`) and `portal.js:15587`
(the HR drawer, fed by `get_employee_documents`) — are both HR/admin screens and both
untouched. **Proven.**

### (e) The live data — yes, it changes what employees can **do**, in one way

**The honest answer: one capability is lost, and it is not the upload.**

1. **Upload: nothing changes.** All 495 employees who can upload today keep exactly the
   same set of uploadable rows, because every hidden row already failed
   `employee_can_act`. See (b). **Proven from the code.**
2. **Download: this is the change.** Any of today's document rows whose type is collected
   by HR, a Store Admin or a Manager **and** which has a file loses its **View** button,
   so the employee can no longer download her own copy from the portal. Finding 1 above.
   The backfill earlier today created 2,757 checklist rows and moved 1,136 rows from
   Expired to Verified — a Verified row usually has a file, which is precisely the
   population that loses a button.
3. **Expiry notices: they keep arriving about documents she can no longer see.**
   Finding 2 above.

**How big is this at DTC? Not checked — I have no access to that site from here, and I
was asked not to run deploy commands.** Two read-only queries on `dtc.alvoraa.co` settle
it before anything ships, and I would run both:

```sql
-- 1. How many types are not the employee's to send, and do any of them expire?
select collect_from, count(*) as types, sum(has_expiry) as with_expiry
from `tabEmployee Document Type` group by collect_from;

-- 2. How many live rows WITH A FILE lose their View button?
select t.collect_from, count(*) as rows_with_a_file
from `tabEmployee Document` d
join `tabEmployee Document Type` t on t.name = d.document_type
where d.parenttype = 'Employee' and d.attachment is not null and d.attachment != ''
group by t.collect_from;
```

If row 2 returns zero outside `Employee`, finding 1 is theoretical at DTC and I would
drop it to P4. If it returns a few hundred, it needs her yes first. **I cannot tell you
which, and I will not guess.**

### (f) Test honesty

| Test | Can it fail for the right reason? |
|---|---|
| JS: *"the line under the heading is the server's summary of the rows shown, nothing else"* (`portal_visibility_100_test.js:230`) | **Yes — proven.** I re-ran the suite with the stub's `DOC_SUMMARY` changed from `"1 received"` to `"3 pending"`. Result: `83 passed, 1 failed`, and the failing line was this one. |
| JS: *"no documents: the empty state …"* (`:234`) | **Yes — proven.** I re-ran the suite with the new wording string-replaced back to the old wording in the loaded page source, simulating `portal.js` never having been changed. Result: `83 passed, 1 failed`, and the failing line was this one. |
| Python 1: `a_mixed_checklist_shows_only_what_she_sends_and_the_summary_matches` | **Yes — inferred, not run.** Revert `hr_api.py` and two assertions go red: `[r["document_type"] for r in self._only_ours(out)]` would be `[MINE_TYPE, HR_TYPE]`, and `assertNotEqual(out["summary"], stored)` would compare two identical strings, because the old code read `summary` from the same stored field `refresh_summary` had just written. This is the test that carries the change. Both halves bite. |
| Python 2: `a_checklist_of_hr_types_gives_an_empty_list_and_an_empty_summary` | **Yes, but it can also fail for the wrong reason** — finding 3. It asserts the employee's whole list is empty, which depends on test run order. |
| Python 3: `hr_still_sees_every_type_of_the_same_person` | **No — it cannot fail from this change**, because the diff does not touch the module it calls. A regression guard, not evidence. Finding 4. |

**On the import path.** The second commit fixed it, and the path is right now:
`from alvoraa_portal.tests.test_slice_100_documents import _Slice100` — that module
exists and `class _Slice100(t082._Base)` is at line 21. The file sits in
`alvoraa_portal/alvoraa_portal/tests/`, alongside 14 other `test_slice_100_*.py` files
that `bench run-tests` already picks up. **Proven by reading.** But **I did not run it**,
and that matters more than usual here: a test file that was once importing from the wrong
place has never been *seen* to run. `hrlocal-bench` mounts the shared checkout
`/Users/mac/hr-app`, not this worktree, so I could not run it without building a stack.
**Before this ships, somebody must actually run these three tests on a bench that mounts
this branch, and paste the output.** Until then "3 tests pass" is an unverified claim,
not evidence.

### (g) Conflict with `origin/dev` — one mechanical conflict, and the intents do **not** fight

**`git merge-tree --write-tree origin/dev HEAD` → exit 1, one conflict.** Output:

```
Auto-merging alvoraa_portal/alvoraa_portal/hr_api.py
Auto-merging alvoraa_portal/alvoraa_portal/public/js/ess/portal.js
Auto-merging alvoraa_portal/alvoraa_portal/translations/hi.csv
Auto-merging alvoraa_portal/tests/portal_visibility_100_test.js
CONFLICT (content): Merge conflict in alvoraa_portal/tests/portal_visibility_100_test.js
```

**`portal.js` merges clean, and that is the important half.** I read dev's
`a0381f1f7` diff on that file in full. It changes two places, neither of which this
branch goes near:

- lines ~5248-5266, the amber "who can see" paragraphs — ALV-633 removes a duplicated
  name from `pAll`, ALV-634 stops printing "Chosen on ." with no date;
- line ~16050, the Remove prompt wording — ALV-628.

This branch changes line 5182, the **empty state**, which dev does not touch. Different
sentences on the same card. **No contradiction in intent, no contradiction in wording,
and nothing to decide. Proven by reading both diffs.**

**The test-file conflict is positional, not semantic.** Dev's `df458a6fc` inserted a
27-line block (the ALV-633/634 screen checks) immediately **above** the line
`DOC_ROWS = [];`. This branch changed that same line to
`DOC_ROWS = []; DOC_SUMMARY = "";` and reworded the check below it. Git sees one edit
region. **The resolution is: keep dev's whole new block, then keep this branch's two
lines.** Nothing is dropped either way.

One thing to watch when resolving, and it is the only real risk in the merge: dev's new
block runs with whatever `DOC_ROWS` is at that point, and this branch changed that stub
row's `collect_from` from `"HR"` to `"Employee"`. Dev's four new checks all read
`p.ocs-warn` paragraphs and the "Who can open these?" sheet, which are driven by `MINE`,
not by the rows — so I expect them to pass unchanged. **Inferred, not proven**: I ran the
suite on this branch (84 passed, 0 failed) and read dev's checks, but I did not run the
merged file, because producing it would mean writing to the repo. **Run the JS suite once
after resolving.** That is the whole verification.

**Which wording should win?** Both. They are different sentences.

### (h) Over-engineering — the summary change earns its place; one line should go

**Was the summary change necessary? Yes.** It is not a second change riding along. If
only the rows were filtered, the card would print the stored count above a shorter list:
"8 pending" over a list of 6 rows. That is a wrong number on an employee's screen, which
by the priority order outranks almost everything else here. So the ask cannot be met
coherently without it. **And the chosen form is the cheapest one available**: it reuses
the existing `summary_text` helper on rows already in hand, adds no field, no cache and
no second stored value, and removes a query. On the ladder it is rung 4, new code, and
rungs 1-3 cannot filter a child table for one caller. **Correct call.**

Nothing in the diff is a new DocType, a new field, a flag, an abstraction or a
dependency. `hi.csv` is updated in the same change rather than left for later, and the
old keys are gone with no orphans — I grepped both old English strings across `.js`,
`.py`, `.csv` and `.html`: zero remaining uses. **Proven.**

## What to delete

1. **`portal.js:5198`, the `else if` branch that prints "collected by {collector}".** Its
   whole purpose was to label rows the employee cannot fill. Those rows no longer reach
   the browser, so it can only print "collected by Employee". Deleting the branch also
   makes the `collect_from` key in the reply payload dead — but leave the key, the JS
   suite asserts on it and it costs nothing. Finding 5.
2. **Nothing else.** I looked for a flag, an extra field, a helper, a shim and a widened
   payload, and there is none. The diff is 11 lines of Python, 4 of JS, 4 of CSV and
   tests.

**My own subtract pass:** I cut four things from this review before sending — a note about
`emp.get("status") or "Active"` defaulting a blank status to Active (pre-existing in both
the read and the write path, unchanged here), a note about `hr_document_compliance`
chasing HR-collected mandatory types (pre-existing, HR-facing, not this change), a style
note on the `or [""]` guard at `hr_api.py:4193` (it is ten characters and it stops an
empty `IN ()`, keep it), and a paragraph on whether `what_is_shown_about_me().types` can
still name a hidden type (it can, but it names the organisation's chosen list, the same
for everybody, and reveals nothing about her own holdings — not a finding). None of them
would have changed a decision.

## What was done well

- **The field name was read, not assumed.** `collect_from` is the real fieldname and
  `"Employee"` is a real option in the Select. The whole change rests on that and it is
  right.
- **Filtering in the SQL rather than in the loop.** `document_type ["in", ...]` means the
  hidden rows are never read, so the claim "none of them reaches the browser" is
  structurally true, not a `delete` on the way out. That is the difference between hiding
  and not fetching, and the test asserts the strong version with
  `assertNotIn(HR_TYPE, str(out))`.
- **The summary was recognised as part of the ask.** Filtering the rows and leaving the
  count alone would have shipped a visibly wrong number. Catching that unprompted is the
  senior-developer standard in `CLAUDE.md` §2.
- **Test 1 carries the change in two independent assertions**, one on the rows and one on
  the summary against the stored field, with `refresh_summary` called first so the stored
  field really does disagree. That setup is what makes the second assertion able to fail.
- **The Hindi strings moved with the English ones**, in the same commit, with no orphans
  left behind.
- **`_only_ours` exists at all.** Writing a fixture-independent filter for a shared test
  employee is the right instinct. It just was not used in test 2.

## Confidence

**Proven** — I read it, or ran it and saw the output:

- the `collect_from` fieldname, its label, its four options and `reqd: 1`, from the
  DocType JSON;
- which types are hidden and which stay, from `hr_api.py:4186` and `:4193`;
- that upload is unaffected, from the three independent `collect_from` checks in
  `employee_can_act`, `send_my_document` and `attach_document`;
- every reader of `documents_summary`, `refresh_summary` and `summary_text` in the tree,
  and that `portal.js` contains no reference to `documents_summary`;
- that HR's view comes from a different, untouched function that never filters on
  `collect_from`;
- that `Alvoraa Position` grants read to HR Manager and System Manager only in the
  shipped JSON;
- the merge result against `origin/dev` at `df458a6fc` — one conflict, in the test file;
- that dev's `portal.js` edits and this branch's edit touch different sentences;
- that the JS suite passes on this branch (84 passed, 0 failed) **and that both new JS
  checks go red under a deliberate mutation** (83 passed, 1 failed, twice);
- that no orphaned old translation keys remain.

**Inferred** — a conclusion from what I read, with what it rests on named:

- that Python test 1 would fail if `hr_api.py` were reverted (rests on reading the old
  and new code beside the assertions);
- that test 2 is run-order fragile (rests on `applicable_types`, `fill_checklist` and
  `_Base.setUpClass:110`);
- that the two leftover document types pollute later Employee inserts in the same run
  (same three reads);
- that dev's four new JS checks still pass after the merge (rests on reading them against
  `MINE` rather than `DOC_ROWS`).

**Not checked** — and here is what I would need:

- **The three new Python tests have never been seen to run, by me or in any output I was
  shown.** `hrlocal-bench` bind-mounts `/Users/mac/hr-app`, not this worktree
  (`docker inspect`). I would need a bench that mounts this branch, then
  `bench run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_my_documents_only_collected_by_me`.
  **This is the biggest hole in the review.**
- **The merged test file has not been run.** Resolve the conflict, then
  `node alvoraa_portal/tests/portal_visibility_100_test.js`.
- **DTC's own type mix.** How many types are not the employee's to send, how many of
  those expire, and how many live rows with a file lose their View button. The two
  queries are in (e). This decides whether findings 1 and 2 are real at DTC or
  theoretical.
- **Whether DTC added a Custom DocPerm on `Alvoraa Position`** that would let an ordinary
  employee reach HR's drawer. One query, in (d).

**Unreviewable** — there is no impact analysis, brief or functional spec for this change,
so there are no acceptance criteria to walk and no NFR claim to check the code against.
I reviewed against her two recorded sentences of 9 Dec 2026 and her "hide them
completely" decision. There is no AC table and no NFR table in this review because there
is nothing to put in them, and inventing them would mean reviewing my own work.
