# 098 wave B - Round 2 re-review (after review fix round 1)

**Verdict: SHIP.** All six findings are fixed. I found nothing the fixes broke. SHIP means ready to present for Surbhi's decision; it is not permission to push or deploy.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/098b-joiner-page`, HEAD `e4f47845`. I read the fixes with `git diff 8090bde4..HEAD`: 5 commits, all by `surbhigoyal7381-agent`, 5 files. I also read the "Review fix round 1" section of 03.

**What I ran myself:**
- `joiner_page_098b_test.js`: **155 passed, 0 failed**.
- `wc -c joining.html`: **48,646**.
- `check_design_system`, `check_undefined_js`, `check_tag_balance`.
- The full DOM suite: **45 run, 0 not run, 0 failed**.

**Not run by me:** any Python test. The engineer reports "098b 25 OK" and the rest of 03's results; those figures are **unverified by me**. CI must show them green on the pushed SHA.

## Findings, one by one

| Finding | State | Evidence |
|---|---|---|
| **M1** Send races a blur save | **fixed** | **Proven by reading.** `submit_invite` now locks the row (`for_update`) and calls `doc.reload()` straight after `_mine()`. That is the same lock as the upload. The test `test_m1_...` commits a `set_value` between `_mine()` and the save. `set_value` updates `modified` by default, so without the lock and reload the stale-save check would fire. The test can therefore fail for the right reason. 03 says it was seen failing with `TimestampMismatchError` (**not re-run by me**). **Inferred:** a blur save that loses the race now gets a 417 in the background after the thank-you screen shows. Nothing visible happens and no data is lost (`check_if_latest`). |
| m2: the 403 sentence | **fixed** | **Proven.** `ended(err)` copies `err.message` into `gone-why` on save, upload and Send. A real ending still reads the same words, because `_gone()` sends the same sentence. |
| m1(a): "+ N more" Hide, and close on jump | **fixed** | **Proven against prototype v2** (`/Users/mac/hrlocal-data/prototypes/098-joiner-one-page-hr-user/prototype-v2.html`; it is outside the repo, which is why the engineer did not find it). In the prototype, `jump()` calls `closeAll()`; the build now closes the list in `jump()`. The prototype has a separate "Hide" button inside the open panel, under a heading; the build relabels the toggle "Hide" while the list is open. **P4, acceptable:** same words, same action, one control fewer. Escape still closes the list. |
| m1(b): "Needed" line under a document | **fixed** | **Proven against the prototype.** The prototype sets `touched` for a document on a jump and on a muted Send. The build sets `SHOWN["doc:"+name]` in both places (the item now carries `name`). The line clears once a file is held. Nit: the new `<p class="line need">` has no `role="status"`, unlike the field lines. A screen reader still hears the muted-Send message through the live region. |
| Nit: `S.sent_one` | **fixed** | **Proven:** grep count 0. |
| m3: shrink test | **fixed (partly, as stated)** | **Proven:** I ran it; it passes. The stand-in canvas records the size, the type and the quality, so it would fail if the 1600 px, 0.82 or "send the smaller copy" rules changed. A PDF is never drawn, and an unreadable photo goes as it is. Real image quality and phone orientation stay with human case H2. That is honest scope, not a gap. |

## What the fixes could have broken

- **Deleted guard `t.required &&` on the Needed line: safe.** **Proven by reading.** The line shows only when `SHOWN["doc:"+name]` is set. Only `jump()` and muted Send set it, and both use items from `outstanding()`. `outstanding()` lists a document only when `t.required`. `D.documents` does not change while the page is open. So an optional document can never reach the line, and the guard was dead code. Deleting it is the right call.
- **New in this round: `desk_request` now wraps all four joiner endpoints** (the security review's F-B1, fixing where the 429 wait was read).
  - **Old tab still refused cleanly** (**proven by reading**). The wrapper uses `functools.wraps`, and Frappe's `inspect.signature` follows the whole chain, so `bringing` is still dropped.
  - **Only our own refusals are caught** (**proven**). It catches only `FieldAppRefusal`. The only `refuse()` on these endpoints comes through `_limited`, and `joiner_public.py` has no direct `refuse(` (grep, 0). A `PermissionError` (403) or `ValidationError` passes through unchanged, so the 403 and refusal paths behave as before.
  - **The page reads the wait from the right place.** It reads `body.values.retry_after_s`, which matches the real HTTP test `test_fb1_...` (not run by me).
- **Page size: 48,646 bytes, 506 under the 49,152 gate.** Passes. The room is small: one more paragraph of copy could break it. Treat the next joiner-page change as size-sensitive. The 3G timing on dev is still not measured (07 §5 check 4).

## Still open (unchanged, not this round's job)

- m4: write 49,152 into AC-139.
- m5: the pre-main count means less than planned (Surbhi / BA).
- The security review's F-B2 and wave A's F1, as that review says.
- Fast 3G, AC-41 on dev, H2 and H3 on real phones.

**Subtract pass.** I dropped a note about the background 417 retries after Send. They are invisible and harmless, so they do not need a finding.

---

# 098 wave B - senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The hard stop and the format checks are real server controls, and the old page is refused cleanly. But **one likely race on the main Send path** can show a joiner a technical Frappe error. Prove it with a test first, then fix it (about 3 lines on the server).

Wave A's review (BLOCK, then fixed) is kept below the line at the end of this file. This section covers only wave B.

---

## 0. Where I looked, and what I could not do

| | |
|---|---|
| Checkout | worktree `/Users/mac/hr-app/.claude/worktrees/098b-joiner-page`, branch `slice/098b-joiner-page` |
| Code reviewed at | `c6b5231b`. While I worked, `9d4b6bd3` landed on this branch. It is the DevOps agent's 07 §5 and changes docs only (+89 lines in `07-devops-inputs.md`, **proven** by `git show --stat`). |
| Base | `origin/dev` fetched today = `1ac56954` = merge base. 21 commits, all by `surbhigoyal7381-agent`. **The brief's base `0987bf5c` is not on any branch** (`git branch -a --contains` is empty). It is probably a SHA from before a rebase. I used the merge base instead. |
| Read in full | `joiner_public.py` diff and the functions it touches (`_mine`, `save_draft`, `_keep`, `_write_the_allow_list`, `submit_invite`, `what_is_still_needed`, `help_line`), `www/joining.html` script (lines 380-928) and its bar markup and strings, the `portal.js` and `settings.py` hunks, `field_app_limits._limited`, `test_joiner_098b.py`, and the 078/079 test diffs. I also read 00b, 03 (wave B and fix round 1), 04, the end of 02, 07 §4 wave B and the head of §5, and prototype v2 (string spot-check and the open-list code). |
| Frappe source | Read inside container `alv095-bench`. Image `alvoraa-app:dev-52f54cf`, frappe `012667b`. That is another session's stack. **I only read files there; I ran nothing on it.** |
| Ran myself | `joiner_page_098b_test.js` **142 passed, 0 failed**. `portal_settings_dialog_310_test.js` **91 passed, 0 failed**. `wc -c joining.html` = **47,955**. Eight `ci.yml` static checks, all OK: api paths, design system, portal handlers, undefined JS, tag balance, brand spelling, demo passwords, assets gate. |
| **Not run by me** | **No Python test.** I had no stack of my own, and the other stacks belong to other sessions. So the figures "098b 23 OK, 078 55, 079 92, 098_files 17, security_010 45+5" are **the engineer's and the tester's, unverified by me**. CI must show them green on the pushed SHA. No browser, no phone, no Fast 3G run. |

## 1. Blockers

None.

## 2. Majors

### M1 - P2 - Typing the last field and tapping Send fires two requests at once, and Send can fail with a technical error

**Label: inferred from code. Not reproduced.** No test in this slice could have shown it. The page tests use a stub server. The Python tests call the functions one at a time.

- **Inputs / state.** A joiner types in a field and taps **Send** directly. On a phone, the tap first moves focus off the field, so the `change` event fires. `joining.html:854` calls `saveSoon()`, which posts `save_draft`. Then the `click` fires, and `joining.html:908` posts `submit_invite`. Nothing makes Send wait for the save that is already running. Both requests are now in flight.
- **What happens on the server.** Production runs 4 workers with 2 threads each (`deploy/Dockerfile:339`, **proven**), so the two requests run at the same time.
  - Both start with `_mine()` (`joiner_public.py:147`), which loads the row with no lock.
  - `save_draft` saves and commits first.
  - `submit_invite` then saves through `_keep` (`:428`). Frappe's `check_if_latest` re-reads the row `for_update=True` (`frappe/model/document.py:1097` and `:1432`, **proven**). It finds a newer `modified` and raises `TimestampMismatchError`.
- **What the joiner sees.** The page puts the server's sentence in the bar (AC-50 path, `joining.html:917`). That sentence is roughly "Error: <row> (Alvoraa Joiner Submission) has been modified after you have opened it ... Please refresh to get the latest document."
- **Why it is wrong.** No data is lost: the stale-save check protects the row, and pressing Send again works. But the most common way to finish the form (type the last answer, press Send) can fail with a developer message on first use. The old page had a "Check and send" screen between the last field and Send, so this window is **new in wave B** (inferred). The impact analysis marked Reliability as "improves" and did not name it. AC-53's "one more save before Send" was the design's guard against exactly this. It was dropped on 7 Dec on the reasoning "Send carries every value itself". That is true for the values, but not for this race.
- **Smallest fix (server, which also covers an old tab).** At the top of `submit_invite`, straight after `_mine()`, lock the row and reload it:
  - `frappe.db.get_value(DOCTYPE, doc.name, "name", for_update=True)`
  - `doc.reload()`
  - This is the same lock pattern `upload_invite_file` already uses at `:689`.
- **Test first.** Write a Python test that commits a change to the row between `_mine()` and the save. For example, patch `what_is_still_needed` to run `frappe.db.set_value(...)` plus a commit, then call the real function. It must fail on today's code and pass after the fix.
- **If the reproduction shows it does not fire**, close this as "not a defect" with that test as the evidence. If it fires on most Sends, re-rank to **P1**.
- **Owner:** `hrms-fullstack-engineer`.

## 3. Minors

### m1 - P3 - The built bar differs from the approved prototype in two places, without a recorded yes

**Proven by reading.**

1. **The "+ N more" list has no Hide button, and it stays open after a name is tapped.**
   - 01b §5.1 (line 97) says: "'Hide' button, Escape closes it. **Tapping a name closes the list and jumps.**"
   - Prototype v2 line 353 draws the Hide button.
   - In the build, `jump()` (`joining.html:694`) calls `refresh()`, and `refresh()` closes the list only when fewer than 3 items are left. The toggle still reads "+ N more" while the list is open.
2. **A Needed document gets no "Needed - add this to send" line.** Prototype v2 line 323 draws this line under a document as well as under a field. `drawDocs()` (`:596`) has no such line. AC-47 speaks only of fields, so the spec does not require it, but the drawn design does.

The memory rule "build the prototype as drawn; any change needs her yes" applies. **Fix:** in `jump()`, close the list and add a Hide label, about 3 lines. Or Surbhi accepts the difference in writing. Neither change touches the server.

### m2 - P3 - When the sign-in ends mid-form, the screen always says "your employer has closed it", even when the session only lapsed

**Proven by reading.**

- `ended()` (`joining.html:782`) shows the `gone` card with its fixed text, and treats every 403 as an ending.
- But a lapsed or signed-out session also returns 403. Sources: `_mine` "Please sign in." (`joiner_public.py:137`, `PermissionError`), and Frappe's own refusal for a Guest.
- So the joiner reads "Either you have already sent your form, or your employer has closed it", with code JOIN-ENDED. HR then looks at an invite that is fine. This is the confident wrong answer that the ALV-343 comment in the same file (lines 170-181) warns against.
- `begin()` already copies `err.message` into `gone-why`. `ended()` does not.
- **Smallest fix:** one line in `ended(err)`, copying the server sentence the same way `begin()` does.
- How often joiner sessions lapse: **not checked** (the session expiry setting was not read). It is probably rare, hence P3.

### m3 - P3 - The browser shrink (AC-113 to 115, OPS-25) is a control with no automated test

**Proven:** 04 says jsdom has no canvas. Only the human case H2 covers it.

- The code falls back to sending the file as it is, so the worst case is a larger upload, not an error (inferred from `shrink()`, `:759`).
- Add one case to H2: a **portrait** photo taken on an older Android phone. The canvas drops the orientation data, and whether `createImageBitmap` applies the orientation first depends on the browser. **Not checked.**
- Owner: QA, at the dev check.

### m4 - P4 - The "48 KB" question is already answered

- 02 (end) and 07 §5 both ask Surbhi "48,000 or 49,152?".
- 07 §4 wave B line 921, which **she approved on 7 Dec**, already says "at most **49,152** bytes (48 KB, spec OPS-26)". The tests use 49,152 (**proven**).
- The page is 47,955 bytes, which leaves 1,197 bytes of room.
- **Fix:** write 49,152 into AC-139 and close the question. No need to ask her again.

### m5 - P4 - The impact analysis's "hurt group" probably does not exist

00b §8 and 07 §5 plan a pre-main count of rows that were "not yet sent, with a promise and no file". The old `submit_invite` wrote `bring_on_day_one` only inside a request that then either saved (status Submitted) or threw. A throw rolls the whole request back. So a promise can only sit on a **Submitted** row, and those rows only show the legacy thank-you line (inferred from the old code at `origin/dev` and Frappe's rollback on exception). The count is still worth running, but its meaning is smaller. **Not checked:** whether HR can move a Submitted row back to Invited.

<details><summary>Nits (2)</summary>

- `S.sent_one` ("Sent.") is no longer used anywhere in `joining.html` (grep, **proven**). Delete it.
- Name-length rule: JavaScript counts a character outside the basic range (an emoji, for example) as 2, and Python counts it as 1. So a one-emoji name passes the page and is refused by the server. The server sentence then shows (AC-50). Harmless.
</details>

## 4. The specific checks asked for

| Check | Result | Label |
|---|---|---|
| The hard stop and format checks are server-side and cannot be bypassed | Yes. `submit_invite` is the only joiner path that sets `Submitted` (grep of the joiner modules: `joiner_public.py:567` only). It re-checks `what_is_still_needed` (files only, `:598-603`) and `_wrong_looking` (reads the stored row, so earlier drafts are checked too) before the write. The joiner holds no write right on the DocType. A muted Send on the page is convenience only. | proven (read) |
| A joiner with the old page open is refused cleanly | Yes. Frappe drops an argument the function does not declare: `frappe.call` → `get_newargs` → `inspect.signature`, which follows `functools.wraps` through `_limited` (`frappe/__init__.py:1145, 1157`). So `bringing` never reaches the code. The old page shows the server sentence (`origin/dev` `joining.html:705-709`), and reads `out.bringing \|\| ""` on success. A real-HTTP test exists (`test_joiner_098b.py:145`, expects 417, the document named, no TypeError). | proven by reading; HTTP test not run by me |
| No stored file name leaks | The page never puts the server's `joiner-...` name in the DOM: `FILES[type] = file.name` or the document's name, `:806`; after a reload, `:508`. A test with a break-check covers it (142-pass run). The upload **response** still carries `file_name` (`joiner_public.py:784`, wave A). Only the joiner can see it, and the page ignores it. | proven |
| 403 handling | Save, upload and Send each call `ended()` on a 403, with no retry timer. Tests pass. See **m2** for the wording. A CSRF failure is 400, not 403 (`frappe/exceptions.py:81`), so it is not shown as an ending. | proven |
| Page-size gate 47,955 bytes | 47,955 by `wc -c`. Gate 49,152 (m4). First content on Fast 3G: **not measured** (dev, 07 §5 check 4). | proven / not checked |
| The "bring it" removal in all 8 places (spec 9.1) | All 8 as stated: (1) no `data-bring`; (2) no `BRING`; (3) signature is `values` only; (4) column kept, `depends_on` hides it when empty; (5) both counters count files only; (6) strings gone, except the legacy `bring_list` line, shown only when `promised` is set; (7) `promised` kept, the `bringing` return gone; (8) export `joiner_invite.py:821` and erase `alvoraa_joiner_submission.py:170` kept. No "will bring / bring it on / bring the rest" left outside tests (grep). | proven |
| Over-engineering | None found. Rung: customisation of existing files. **0** new DocTypes, endpoints, settings, flags, jobs, dependencies, hooks or patches (16 files in the diff; none is a DocType JSON, `hooks.py` or `patches.txt`). `help_line` replaces `_contact_line` rather than adding a second copy. One shared fixture replaces two rule tables. | proven |

## 5. AC verification (wave B)

| AC | State | Evidence |
|---|---|---|
| 35-40, 42, 43, 45, 47, 49-52, 54-61 | met | Page test, 142 pass (I ran it). Break-checks by tester and engineer (04, 03). |
| 41 (four screens) | met as amended | Surbhi accepted about 5 screens (02 end). Dev re-check not done. |
| 44 | met as amended | 244 px with a Needed document (her decision). Parity gap in **m1**. |
| 46 | met | The D3 fix; test passes. |
| 53 | dropped by decision | But see **M1**: the dropped save was also the race guard. |
| 62-72, 81-91 | met (code read) | Python tests **not run by me**. |
| 73-80 | met | Shared fixture, page side (I ran it). AC-78 is a textarea, by her decision. |
| 106-112 | met | D1 fix; tests pass (I ran them). |
| 113-115 | partial | No automated test (**m3**). |
| 116-117, 132 | met (wave A pins) | Not re-run by me. |
| 118-121 | met | Settings test, 91 pass (I ran it). AC-120's server half: there is no server Aadhaar logic to stop a save (inferred). |
| 122, 127-130 | met | Per 04. Not re-run by me. |
| 131 (no value in a new string or log) | met | I read the diff. New `.format()` calls carry labels, document type names, or HR's phone or email only. No new log call. |
| 123, 126, 133 | not checked | 123: file does not exist yet. 126: needs a dev copy (H3). 133: release notes not written yet. |
| 139 | partial | Size met. Fast 3G not measured. |

## 6. NFRs and the seven dimensions

| Budget | Measured or reasoned | Result |
|---|---|---|
| Page at most 48 KB (49,152) | 47,955 (`wc -c`, proven) | pass |
| 3G phone at most 2.5 s (`nfr-budget.md:56`) | not measured | open (07 §5 check 4) |
| At most 20 saves in a normal run, never 120 (AC-60) | page test | pass |

| Dimension | 00b claimed | Code shows | Match? |
|---|---|---|---|
| Performance | slight degrade, bounded | 35,381 → 47,955 bytes. Two in-memory checks at Send, no new query in a loop. | yes |
| Security | improves | Server hard stop; unknown argument dropped (Frappe source read) | yes |
| Reliability | improves, R2 named | R2 handled cleanly. **M1 is a new race that was not named.** | **no** |
| Scalability | neutral | Nothing scales with headcount | yes |
| Maintainability | mixed | Rules live twice, tied by one fixture | yes |
| Data integrity | improves | Improves. Even under M1, no write is lost (`check_if_latest`, inferred). | yes |
| Compliance / privacy | improves | Labels only in refusals. Aadhaar is a warning only. | yes |

## 7. Compliance verification (spec §16, wave B rows)

| Obligation | Mechanism | Test | State |
|---|---|---|---|
| SEC-6 hard stop | `what_is_still_needed` counts files only; `bringing` parameter removed | 098b AC-81 to 86 incl. real HTTP; 079 rewritten to the opposite | discharged (Python not run by me) |
| SEC-9 format checked at Send only | `_wrong_looking` in `submit_invite` only; no `options` | draft-saves / Send-refuses test; AC-65 static | discharged |
| SEC-10 no new surface | 4 endpoints, none guest; CSRF kept | 098_pins, csrf_343 | discharged (not run by me) |
| SEC-11 / AC-130-131 no value in logs | labels only | `sec11_ac130` (break-checked); my diff read | discharged |
| SEC-12 429 | no retry, shows the wait | page test | discharged |
| PRIV-1 nothing new collected | allow-list pinned | AC-71 | discharged |
| PRIV-5 Aadhaar warning, never a control | `isAadhaarName`, warning text, Save still sends | settings test sections 12 | discharged |
| PRIV-6 no dead end | `help_line` in bar, under a failed Needed doc, in refusals | page + Python tests | discharged |
| OPS-25 shrink | `shrink()` | none automated | **partial** (m3) |
| OPS-26/45 weight and time | size test | time not measured | **partial** |

## 8. What to delete

- `S.sent_one` in `joining.html` (unused).
- Nothing else. I looked for and found no unneeded file, flag, setting, helper or abstraction. `window.JOINER_RULES` stays, because the fixture parity test (AC-73) needs it.

## 9. What was done well

- **One fixture read by both the Python test and the page test.** The two copies of the format rules cannot drift without a red test.
- **The old assertion was rewritten to the opposite, not deleted** (`test_joiner_079.py`, "is_no_longer_an_answer"), and the change is named in the notes.
- **The old-tab risk was settled with a real-HTTP test**, not assumed. The test checks for a TypeError, so it can fail.
- **A test that could not fail was caught and strengthened** (the old-promise test now names the missing document). The break-checks are listed one by one.
- **The server stays the only control.** The page's muted Send is described in the code as convenience.

## 10. Confidence, and open questions

- **High** on the server controls, the 8 places, the old-tab path and the page behaviour: code read, DOM tests run, Frappe source read.
- **Medium** on M1: traced end to end in code and config, but not reproduced. It holds the verdict at SHIP WITH FIXES. It moves to SHIP if the test shows it cannot happen, or to BLOCK if it fires on most Sends.
- **Not verified by me:** every Python test count, Fast 3G, real phones, AC-126.
- **Must know (holds the verdict):** M1's reproduction. Owner: `hrms-fullstack-engineer`.
- **Should know:** m1, Surbhi: accept the two differences from the prototype, or build them.

**Subtract pass on this review.** I removed these draft findings because their scenario is rare or harmless:
- the contact line appearing twice after a server refusal;
- background retries after a submitted save;
- transparent PNGs turning black, which is the server's existing behaviour.

I also removed a long Frappe excerpt.

---
---

# 098 wave A - senior architect review (step 5)

**Verdict: BLOCK.** One line in the permission patch gives an HR User the right to
**export every joiner's details from Desk**, on any tenant that already has custom
permission rows for this DocType - and the test that should have caught it runs the
patch twice, so it never sees the state a real site is left in.

Everything else in wave A is good work. The blocker is one word (`"export": 0`) plus a
changed test. I expect this to be a short fix round, not a rethink.

---

## 0. What I read, and what I could not do

| | |
|---|---|
| Worktree | `/Users/mac/hr-app/.claude/worktrees/098-joiner-one-page-hr-user` |
| Branch / HEAD | `slice/098-joiner-one-page-hr-user` at `12e5f2cb`, nothing pushed |
| Diff read | `git diff b15b81d2..HEAD` - all 21 files, in full, plus the unchanged code each change depends on (`alvoraa_joiner_submission.py`, `employee_photo.py`, `joiner_housekeeping.expire_the_dead_sign_ins`, `hrms/alvoraa_hr_core/access.py`) |
| Frappe source | v16.35.0, read **read-only** inside the running container `alv586-bench` (another session's): `model/document.py`, `model/base_document.py`, `model/meta.py`, `model/create_new.py`, `permissions.py`, `modules/import_file.py`, `core/doctype/custom_docperm/custom_docperm.json` and its controller. I changed nothing in that container. |
| One thing I ran | A three-line in-memory probe (no insert, no commit, no DB write) to settle the blocker: `/private/tmp/claude-501/s/855406635193/scratchpad/probe3.py`. Output quoted in B-1. |
| **Could not do** | **I ran no test.** `alv098-bench` is stopped and starting it risked OOM-killing the two live benches (`alv586`, `alv589f`); the Docker VM is 7.75 GB. Every test figure below is **the engineer's, restated as theirs** - I verified test *quality* by reading, not test *results*. |
| Upstream artifacts | `00-impact-analysis.md`, `02-functional-spec.md`, `01b-ux-design.md` §15-17.2, `03-implementation-notes.md`. **They are not committed on this branch** - they exist only in the shared checkout's working tree (see N-4). I read them there. |

Claims below are labelled **proven** (I read the line or ran the command), **inferred**,
or **not checked**.

---

## 1. Blocker

### B-1 (P1, and P0 if any live tenant has custom rows on this DocType) - the patch grants HR User `export` on the joiner DocType

**File:** `alvoraa_portal/alvoraa_portal/patches/v1_0/joiner_hr_user_and_legal_hold_098.py:58-64`

```python
made = frappe.get_doc({
    "doctype": "Custom DocPerm", "parent": DOCTYPE, "role": "HR User",
    "permlevel": 0, "read": 1, "write": 1, "create": 1,
}).insert(ignore_permissions=True)
```

**Inputs / state.** A tenant that already has at least one `Custom DocPerm` row for
`Alvoraa Joiner Submission` but no HR User row at permlevel 0. `bench migrate` runs the
patch once.

**What actually happens.** The row is created with **`export = 1`**.

The chain, all proven:

1. `Custom DocPerm.export` has `"default": 1` in `custom_docperm.json` (v16.35.0). It is
   the only one of the ten rights that defaults to on.
2. `Document.insert()` sets `__islocal` then calls `_set_defaults()`
   (`document.py:472-474`), which fills every field left unset from `frappe.new_doc()`
   (`document.py:1071-1077`, `base_document.py:309-321`).
3. Probe output, run by me on `alv586-bench`, replaying exactly what `insert()` does to
   exactly this dict:
   `export after insert's own _set_defaults: 1` / `valid_dict export: 1`
   (`report: 0 share: 0 delete: 0` - those defaults are off, so only `export` leaks).
4. `get_role_permissions` collects every permission row for the user's roles **at
   permlevel 0** (`permissions.py:316-329`), so this row's `export` becomes the
   doctype-level right.
5. `can_export` (`permissions.py:648-656`) then returns true, which is the Desk
   list-view / report-view export of the whole table.

**Why that is wrong.** It is the exact right the slice exists to withhold. Spec §8.1
says HR User, level 0, `export = 0`; §8.4 says HR User must not "export the list from
Desk"; AC-1 and AC-5 both assert it false. The data is every joiner's name, mobile,
email, address and two emergency contacts. On the priority order this sits on rung 1-2
(personal data, DPDP security safeguards), not rung 3.

**Why no test caught it.** `test_joiner_098_roles.py:203-215` calls
`patch.execute()` **twice**, then asserts `assertFalse(hu.export)`. The second run takes
the `elif ... or row.export` branch and writes `export: 0` - so the second run cleans up
after the first. A real site runs the patch **once** (Patch Log), and later migrates skip
it. The test is green and proves the opposite of what it reads as. This is the same shape
as the lessons already paid for: a test that could not fail for the fault it guards.

**Smallest fix.** Add `"export": 0` to the insert dict. Then change the test: assert the
full ten-flag vector (`NEVER_FOR_HR_USER` is already defined at the top of the file,
line 28) after **one** `execute()`, and only then call it a second time for the
idempotency assertion.

**Same one-word fix in four more places, lower impact (P3).** The two level-1 rows in
this patch and the three level-2 rows in
`joiner_sign_in_field_level_alv590.py:42-46` are inserted the same way and also get
`export = 1`. Proven harmless **today**, because `get_role_permissions` ignores rows
above permlevel 0 (`permissions.py:317`) - so no right is granted. But it is an
unintended flag sitting in a customer's permission table, and the `exists()` guard means
a re-run never corrects it. Set `"export": 0` on all five inserts in the same change.

**What I could not check, and it decides whether this is P1 or P0.** Whether
`dtc.alvoraa.co` or `aahr.alvoraa.co` has any `Custom DocPerm` row for
`Alvoraa Joiner Submission`. The impact analysis says the same (§13). One read-only
count per site settles the blast radius:
`SELECT role, permlevel, export FROM tabCustom DocPerm WHERE parent='Alvoraa Joiner Submission'`.
If any site has rows but no HR User row, that site is the exposed one.

---

## 2. Majors

### M-1 (P2) - the ALV-590 refusal can block a hire, not just a cancel

**Files:** `joiner_invite.py:683-699` (the guard), `alvoraa_joiner_submission.py:97-118`
(`_close_the_sign_in`), `hrms/alvoraa_hr_core/access.py:96-98` (`refuse` **throws**).

The guard sits in `end_the_sign_in`, which is called from `on_update` for **all four**
status moves into a terminal state - cancelled, expired, **hired (the link)**, turned
down - not only from `cancel_invite`. `refuse()` raises `PermissionError`, and the guard
sits **before** the `try` block, so the exception leaves `end_the_sign_in`, leaves
`on_update`, and fails the caller's `doc.save()`. Proven by reading all three files.

**Inputs / state.** A `Submitted` row whose joiner account no longer holds the joiner
role - for example an admin removed it by hand, a Role Profile was applied (the known
trap that silently undoes `add_roles`), or a bulk role clean-up ran.

**What actually happens.** `link_the_employee` raises. HR cannot complete the hire, and
reads "This invite points at an account that is not a joiner's sign-in ... Ask a System
Manager to check the invite." `_refuse_a_revival` and the "status unchanged" short-circuit
mean there is no second attempt: the row can only be moved on by a System Manager fixing
the account. `cancel_invite` is blocked the same way, so HR cannot even close the row.

**Why that is wrong.** The security property being protected is "never close an account
that is not a joiner's". Returning `False` achieves that completely. Throwing adds a
second effect nobody asked for: it blocks an unrelated business action. Nothing in
ALV-590 or the impact analysis §6.2 asks for the status move to be blocked.

One more consequence, inferred from reading `joiner_housekeeping.expire_the_dead_sign_ins`
(lines 336-352): the nightly job catches the exception per row and then commits the batch,
so such a row is committed as `Expired` with its account untouched and only an Error Log
row to say so, and `done` undercounts. The end state is the same as before this slice
(the old code swallowed everything), so it is not a regression - but it is now reached by
a deliberate refusal rather than a failure, and nobody is told.

**Smallest fix.** In `end_the_sign_in`, log the refusal and `return False` instead of
throwing:

```python
if not frappe.db.exists("Has Role", {...}):
    from hrms.alvoraa_hr_core.access import log_refusal
    log_refusal("ALV-590", f"{ENDPOINT}.end_the_sign_in", DOCTYPE, doc.name)
    return False
```

`cancel_invite` already returns the new status, so HR still sees the invite cancelled;
the staff account is still never touched. The ALV-590 test's oracle changes from "raises
`PermissionError`" to "the victim account is unchanged (`enabled`, roles, password)",
which is the stronger oracle anyway - it asserts the thing that matters instead of the
mechanism. **If you prefer the throw**, that is a legitimate call, but it needs writing
down as an accepted trade-off in the release note, because the first time it fires it
will look like a bug in the Link button.

### M-2 (P2) - HR is never told, before pressing Link, that the face becomes a staff photo

**Files:** `public/js/alvoraa_joiner_submission.js:276-281` (the confirmation),
`:305-314` (the result lines).

Spec §13.6 says the confirmation **gains** "Their photograph, if they sent one, becomes
{name}'s staff photo." It did not. The dialog still reads only "Everything this person
sent becomes part of {0} ({1}), their joiner sign-in is closed, and this cannot be
undone." The photograph is mentioned **after** the fact, in the result message.

This is the single widening in the slice that changes who sees a person's face
(spec §16.3: colleagues, from the day HR links). The one human in the loop should be told
before the irreversible press, not after. Proven by reading both functions.

It is also a claim in the handoff that the source contradicts:
`03-implementation-notes.md` says the Desk JS gained a "photograph line on the link
confirmation". It gained result lines only. Where the brief and the source disagree, the
source wins.

**Smallest fix.** One clause in the `frappe.warn` description string.

### M-3 (P2) - two ACs that guard who sees personal data have no test at all

Read, not assumed - I listed every `def test_` in the five new files and the two edited
ones:

* **AC-13**: HR User calling `export_submission` over **real HTTP**, by GET and by POST,
  returns 403 with no download body and writes no Access Log row. The only test
  (`test_joiner_098_roles.py:72`) calls the Python function directly. `export_submission`
  is `@frappe.whitelist()` with **no `methods=`**, so it is GET-reachable - which is why
  the spec asked for the HTTP half specifically. **Not checked by any test.**
* **AC-34** second half: a user whose only role is HR User cannot read the new Access Log
  rows. I verified structurally that the Access Log JSON has rows for System Manager and
  HR Manager only (proven, no HR User row), so the behaviour is almost certainly right -
  but nothing asserts it, so a future permission patch on that DocType would not go red.

Also missing, lower value: **AC-33** (the sign-in row survives an erasure), **AC-6** (HR
User B reads HR User A's row), **AC-23** (HR User links and cancels a held row and the
hold stays 1), **AC-105** (a replaced-in file is deleted by the 45-day clock).

**Smallest fix.** AC-13 as an HTTP test alongside the existing CSRF test (the pattern
exists in the joiner suite). AC-34 as a two-line `has_permission` assertion in the
Access Log test class. The other three are cheap; AC-23 is the one I would not skip,
because it is the interaction between the two things this wave changed.

---

## 3. Minors

### m-1 (P3) - AC-147 cannot tell "never sent one" from "the clock deleted it"

`joiner_to_employee.py:258-262`. `_copy_the_photograph` returns `none_held` for both
cases, and the JS says "No photograph was held, so no staff picture was added."
AC-147 and §13.6 require the two to read differently ("They sent no photograph" vs
"Their photograph is no longer held"), because the second one tells HR the retention
clock ran and the first does not. Also the four result strings are all paraphrases rather
than §13.6's words. Proven by comparing the JS to §13.6 line by line.

### m-2 (P3) - the "documents left behind" count is wrong in three of the four photo outcomes

`joiner_to_employee.py:230`: `"documents_left_behind": documents - (photograph == "copied")`.

The photograph is **copied, not moved** - the joiner's `File` row stays on the invite. So
the file really is still there, and §13.6 says that line "stays true". Subtracting one
makes the number understate what is on the invite when a copy happened, and **not**
subtracting in the `already_has_one` and `could_not_copy` cases means the same file is
counted as a "document" in those. Pick one rule and apply it to all four outcomes. My
recommendation: delete the subtraction, which is also the smaller code.

### m-3 (P3) - the refusal an HR User gets on export still says "Only HR can invite a joiner."

`joiner_invite.py:160-166`. Spec §13.5 asks for "Only an HR Manager can do this." for
export and purge, and names the current sentence as wrong for them. The endpoint name
passed into `_require_hr` was done properly (AC-12, proven, and the test asserts
`log_refusal`'s second argument); the message was not. Reachable only by a crafted
request today, because the Desk buttons are hidden - so Minor, not Major.

### m-4 (P3) - new wording that wave B will immediately replace

`joiner_public.py:723-728`. `_contact_line()` returns "Please contact {0}." Spec §13.3
defines this sentence as `help_line`: "Cannot find it, or cannot upload it? Ring {phone}
or write to {email}." Wave A now ships a different sentence in two refusals, and wave B
will build `help_line` and have to find and replace it. Either ship §13.3's wording now
(it is the same amount of code) or accept the churn in writing.

### m-5 (P3) - the reverse steps need the release runbook, not just the notes

`joiner_sign_in_field_level_alv590.py:55-65` writes `DocField.permlevel` back to 0 with
`update_modified=False`, so the DocType's `migration_hash` is unchanged and a later
`bench migrate` on the **same image** will not re-apply level 2. The engineer found and
documented this. The consequence worth stating in the runbook: **if a reverse is run by
mistake on a site still running the new code, the ALV-590 hole reopens and nothing goes
red.** Repair is `frappe.reload_doc(..., force=True)`. Also note that a full rollback
needs **two** reverses (098 and ALV-590) and that they are deliberately asymmetric:
ALV-590 puts `user` back to level 0, while 098 leaves `legal_hold` at level 1 on purpose.
The reasoning for the asymmetry is sound and documented.

Related, and good: I verified the engineer's §14 correction is right. The migrate gate for
a DocType **is** `migration_hash`, not the `modified` stamp -
`import_file.py:128-141` skips the timestamp short-circuit for `doctype == "DocType"` and
compares the content hash. So the Access Log JSON's new Select option lands even though
its `modified` was not bumped, and the new "Joiner sign-in made" row will validate.
Proven.

### m-6 (P3) - the branch is 13 commits behind `origin/dev`, including 270 new lines in a file this slice edits

`origin/dev` is now `3a2fb816`; the branch is based on `b15b81d2`. The incoming work is
097b-1 (appraisal frame) and ALV-579, and it changes
`public/js/ess/portal.js` by +270 lines - the same file wave A edits at ~9638. Nothing
incoming touches a joiner file (checked with `git diff --stat`). Rebase, read the
incoming diff rather than trusting it, and **re-run `test_joiner_words_305` afterwards**,
because that test ties the page's `LABELS` to `portal.js`'s `OCS_JOINER_READS`.

### m-7 (P3) - the slice's own artifacts are not on the branch

`docs/slices/098-joiner-one-page-hr-user/` on this branch holds only
`03-implementation-notes.md`. The brief, UX design, security requirements, DevOps inputs,
functional spec and impact analysis exist **only as uncommitted files in the shared
checkout**. Anyone reviewing or releasing from the branch cannot see what was agreed, and
an accident in the shared checkout loses them. Commit them.

### m-8 (P4) - a tenant can configure a document type nobody can ever satisfy

`joiner_public.py:273-278` and `:538-545`. An "ambiguous" type (another asked type plus
six hex characters) is refused at upload **and** excluded from `_sent_types`. If such a
type is also marked required, `what_is_still_needed` names it for ever and `submit_invite`
can never succeed - the joiner's only message is "We cannot take this document through
the form." Fail-closed is the right choice and the spec asked for it (AC-93/94); the
likelihood is close to zero. Worth one sentence in the release note so that nobody debugs
it from scratch.

### Nits (one list, no action expected)

* `document_type` is now interpolated into the stored filename with the `[:40]` truncation
  removed (`joiner_public.py:701`). Correct - truncation would break exact identity - and
  the value is tenant-set, not joiner-set, so this is not a new hole. No character check
  on the type name, as before.
* `kept = [f for f in existing if f not in same]` compares dicts by value; fine at 12
  files, and the rows differ by `name`.
* `documents - (photograph == "copied")` relies on `bool` arithmetic; see m-2.

---

## 4. AC verification (wave A only)

Evidence is **code read by me** plus **test bodies read by me**. I ran nothing; where a
row says a test covers an AC, the pass is the engineer's claim, not mine.

| AC | Verdict | Evidence |
|---|---|---|
| AC-1 | **met** (shipped-row sites only) | `test_joiner_098_roles.py:105` reads the live meta and asserts the ten-flag vector. **It does not cover the state after the patch runs once on a custom-row site - that is B-1.** |
| AC-2 | met | `:217` the hand-made `export=1` path; proven the `elif` sets export 0 |
| AC-3 | met | second `execute()` takes no branch; proven by reading |
| AC-4 | met | `execute()` touches only three row shapes; `:262` snapshots Employee rows |
| AC-5 | met | `test_joiner_079.py:753-762`, narrowed to level 0 correctly; `report`/`export` assertions intact |
| AC-6 | **not met (no test)** | HR User row is `permlevel 0`, `if_owner` absent (proven in the JSON), so the behaviour is right; nothing asserts it |
| AC-7 | met | `:229` reverse leaves the hand-made row and the hold rows |
| AC-8 | **partial** | counts are in `03-implementation-notes.md` prose, not printed per site; a release step |
| AC-9 | met | `:72` and `:90` cover the five endpoints for HR User and a plain Employee |
| AC-10 | met | `:57` pins `HR_ROLES` and `HR_ROLES_WIDE` |
| AC-11 | **claimed, not verifiable by me** | break-testing, 33 cases, engineer's notes |
| AC-12 | met | `:86` asserts `log_refusal`'s endpoint argument; proven correct against `access.refuse` |
| AC-13 | **not met** | see M-3; no HTTP test, and the endpoint is GET-reachable |
| AC-14 | met | `:87` asserts `erased_on` empty after the refusal |
| AC-15 | met | `:150` password returned, not in the row |
| AC-16 | **partial** | `:65` asserts one key (`links_issued`), not all four |
| AC-17, 18 | **partial** | `alvoraa_joiner_submission.js:102-112` gates both buttons on `frappe.user.has_role`; proven in source, **no DOM test, not opened in a browser** |
| AC-19 | **partial** | `depends_on` is in the JSON (proven); no DOM test |
| AC-20, 21 | met | `:121` sets and the stored value stays 0, **and** asserts the HR User's ordinary edit survived. A real test. |
| AC-22 | **partial** | HR Manager proven at `:132`; System Manager not separately asserted |
| AC-23 | **not met (no test)** | held row + HR User link/cancel is untested |
| AC-24 | **partial** | `:114` reads the live meta for `legal_hold.permlevel == 1`; the aged-held-row half is the existing 079 test, not re-asserted here |
| AC-25-28 | met | `test_joiner_to_employee_082.py:358` (rewritten, see below) and the existing 082 suite |
| AC-29 | **open question, deliberately** | nobody has checked whether a plain HR User can save the prefilled Employee at DTC. No test assumes it. Recorded, not guessed. See §8. |
| AC-30 | met | `:262` snapshots `DocPerm`, `Custom DocPerm` and `permlevel` Property Setters on Employee around `execute()`+`reverse()` |
| AC-31 | met | `:148` one row, right `viewed_by`, no password, no name |
| AC-32 | **partial** | `:161` proves the invite survives a failed row; the Error Log half is not asserted |
| AC-33 | **not met (no test)** | survival across erasure |
| AC-34 | **partial** | no HR User row on the Access Log (proven in the JSON); neither half is tested - see M-3 |
| AC-69, 70 | met | `test_joiner_098_files.py:320` ties `_LABELS` to the page's `LABELS`; both read correctly in source |
| AC-71 | **not met** | engineer records this gap; no allow-list key-set test |
| AC-92, 93 | met | `:100`, `:114` |
| AC-94 | met | `:137` refusal plus zero File rows |
| AC-95 | met | `:173`, `:189`; reserved stem `__photo__` proven at `joiner_public.py:701` |
| AC-96 | **claimed, not verifiable by me** | shown failing against the substring code, engineer's notes |
| AC-97, 98 | met | `:201`, `:215`, both check bytes on disk, not row counts |
| AC-99, 100 | met | `:227` mocks `frappe.delete_doc` to fail, rolls back, and asserts the directory listing is unchanged. Strong. |
| AC-101, 102 | met | `:281` twelve, the thirteenth refused, no "first day", a retake still accepted |
| AC-103 | met | `:297` |
| AC-104 | **partial, honestly labelled** | `:253` proves the lock is taken and taken before the count; no two-thread race |
| AC-105 | **not met (no test)** | the replaced-in file against the 45-day clock |
| AC-116 | **partial** | `test_joiner_078.py:1198` pins the tuples (120, 40); the 121st-save-over-HTTP half not run |
| AC-117 | met | same table |
| AC-124, 125 | met | `test_joiner_098_pins.py:29`, `:56` |
| AC-127, 128 | met | `:62`, `:71` |
| AC-129 | met | existing joiner CSRF test, unchanged |
| AC-130, 131 | **partial** | new log lines write only row names, type and byte count (proven by reading `joiner_public.py:716-718`, `joiner_invite.py:617`); the marker-flow test is the existing 078/079 one, not re-asserted for the new lines |
| AC-132 | met | `:82` pins 180 and 45 |
| AC-133 | met (my check) | I read the notes and the diff: no sentence claims HR User cannot export personal data, and the compliance text names ALV-588 explicitly |
| AC-141, 142, 143 | met | `test_joiner_098_photo.py:58` four steps in order |
| AC-144 | met, and this is the best test in the slice | `:89` now asserts the **trigger** (no extra `File` on the User, `user_image == image`), after break-testing proved the old version could not fail on a patched Frappe |
| AC-145 | met | `:127` asserts the Employee owns the file and the bytes are on disk |
| AC-146 | met | `:145` |
| AC-147 | **partial** | `:153` covers "already has one"; the two `none_held` cases are not distinguished - see m-1 |
| AC-148 | met | `person.check_permission("write")` at `joiner_to_employee.py:192`, **before** `_copy_the_photograph` at `:210` (proven); `test_joiner_098_pins.py:86`; the 082 guard `test_the_source_holds_no_bypass` was **not** widened (proven: no `frappe.db.commit` and no `ignore_permissions` in the new code - both live inside `employee_photo`) |
| AC-149 | **met, word for word** | `www/joining.html:233` compared character by character against the spec's sentence |
| AC-150 | met | the `keeps` string is untouched in the diff |

**Prototype parity.** Wave A does not build the one-page form, so parity applies to three
strings only: the photo sentence (AC-149, exact), and the two second-contact labels in
both `joining.html` and `portal.js` (AC-39, exact, and now equal to `_LABELS`). All three
match §15-17.2. Proven by reading the diff against the spec text.

---

## 5. NFR and the seven dimensions

| Budget / dimension | Impact analysis claimed | My finding | Verdict |
|---|---|---|---|
| Performance | neutral, +1 lock and +1 delete per upload | Agreed. One `for_update` read and one `exists` on a rare path. The lock is held across a decode and re-encode, but it is per-submission, so only one joiner's own two parallel uploads can ever contend. | pass (reasoned, not measured) |
| Security | "degrades the surface, improves the controls" | **The degrade is larger than claimed.** The controls are real (second tuple, `legal_hold` at level 1, exact file identity, the ALV-590 guard). But B-1 hands HR User an export right on some sites, which is a widening nobody agreed. | **fail until B-1 is fixed** |
| Reliability | improves, one narrow window named | Agreed, and the window is tested (AC-99/100 with a real disk check). **New, not in the analysis:** the ALV-590 refusal can now fail a `doc.save()` in four status transitions - M-1. | partial |
| Scalability | neutral | Agreed. No new query that grows with headcount, no job, no loop over employees. | pass |
| Maintainability | degrades slightly | Agreed, and it is honest about why (second tuple, second patch, a file-identity rule). Add m-4: one more copy of a sentence wave B will rewrite. | pass with the named debt |
| Data integrity | improves | Agreed and verified: exactly one file per type, bytes follow the row, the trace is merged not overwritten (`t["changed"].setdefault`, proven), the migrate gate correction in §14 is right. | pass |
| Compliance / privacy | mixed, each piece hers | Agreed on the pieces named. **Missing from the analysis:** B-1 is a compliance regression (DPDP security safeguards), and M-2 means the human approving the visibility widening is not told before they approve it. | **fail until B-1 and M-2** |

Nothing in `nfr-budget.md` for wave A is measurable without the page (the 48 KB and 2.5 s
gates are wave B). I measured nothing; the rows above are reasoned from the code.

---

## 6. Compliance verification

| Obligation (spec §16.2) | Mechanism in the diff | Test that proves it | Status |
|---|---|---|---|
| Storage limitation - replaced file deleted at once | `joiner_public.py:706-709`, `delete_permanently=True` | `test_joiner_098_files.py:201`, `:215` (bytes on disk) | **discharged** |
| Storage limitation - both clocks untouched | no change to the settings | `test_joiner_098_pins.py:82` | **discharged** |
| Security safeguards - export and purge stay narrow | `HR_ROLES` untouched; `_require_hr("export_submission")` with no wide tuple | `test_joiner_098_roles.py:72` (Python level) | **partial** - no HTTP test (AC-13, M-3), and **B-1 defeats the Desk half of it** |
| Security safeguards - `legal_hold` fails closed | permlevel 1 in the JSON; no HR User level-1 row | `:114`, `:121` | **discharged** |
| Security safeguards - an invite cannot close a staff account | the ALV-590 guard plus `user` at permlevel 2 | `test_joiner_end_sign_in_alv590.py:83`, `:102`, with a kept regression case at `:125` | **discharged** (see M-1 for the side effect) |
| Accountability - a durable record of login creation | Access Log Select option + `_record_joiner_event` after the commit, failure swallowed | `test_joiner_098_roles.py:148`, `:161` | **partial** - AC-33 (survives erasure) and AC-34 (HR User cannot read it) untested |
| Notice - the photo purpose is stated | `joining.html:233`, exact | the words test (engineer's run) | **discharged** |
| Aadhaar voluntary - warn, never call it a control | wave B | - | not in wave A |
| Data-principal rights - export and purge with HR Manager | as above | as above | **partial**, same reason |
| Visibility delta is agreed and declared | `joining.html:233` tells the joiner | - | **partial** - the joiner is told; **HR is not told before pressing Link** (M-2) |
| No decision automation, no AI | none added; verified by reading the whole diff | - | **discharged** |
| No personal data in a new log or message | `joiner_public.py:716-718` (row, type, byte count), `joiner_invite.py:617`, Access Log row holds submission + HR user only (proven) | AC-130/131 rest on the existing suite | **discharged by reading**, thinly tested |

The spec carried a real compliance sub-analysis (§16), so this axis is reviewable. One
honest sentence to keep: §15 and §16.3 already refuse to claim that keeping joiner export
at HR Manager protects emergency-contact data, and name ALV-588. That is the right call
and the test file repeats it instead of asserting the defect is intended
(`test_joiner_098_roles.py:262`). Do not let B-1's fix quietly become an argument that
ALV-588 is now also handled - it is not.

---

## 7. What to delete

* **The `documents_left_behind` subtraction** (`joiner_to_employee.py:230`). It makes a
  true count untrue in one case and leaves it untrue in two others. Deleting it is less
  code and more honest (m-2).
* **`_contact_line()`** (`joiner_public.py:723-728`), *or* its wave B replacement. Two
  sentences for one job. Pick §13.3's wording now and build it once (m-4).
* Nothing else. I looked for the usual suspects and found none: **no new DocType, no new
  endpoint, no new settings field, no feature flag, no abstraction layer, no compatibility
  shim, no new dependency, no background job, no cache.** The slice is on the right rungs
  of the ladder: configuration (permission rows, permlevels, one Select option) where
  configuration can do it, new code only where Frappe offers nothing (`allow_roles` does
  not exist on `whitelist`; nothing replaces a file by type). The subtract pass in the
  impact analysis §11 was real, and the diff matches it.

**The opposite check.** Things that should have been there and are: the row lock before
the count, the Employee `write` check before any file write, the swallowed Access Log
failure, the never-blocking photo copy, the fail-closed ambiguous type. The two things
genuinely missing are B-1's one word and M-3's two tests.

---

## 8. Open question - it does not change my verdict

**AC-29 is open, and I am not guessing it.** Nobody has checked whether a user whose only
HR role is HR User can save the prefilled Employee on DTC's data. The spec calls it the
brief's kill criterion. The engineer recorded it as "a manual check with an EMPTY result"
and no test assumes the answer - both correct. It does not block wave A's code review: if
the answer turns out to be no, ask 1 is bigger than this slice and that is a scope
decision, not a defect in this diff. **It does block calling wave A done**, because the
whole point of the wave is that an HR User can run the flow end to end.

The one check that settles it: on a dev copy of DTC, sign in as a user holding only
`Employee` + `HR User`, run `details_for_a_new_employee`, fill the four fields HR types,
and press Save on the Employee form. Record the result and the date.

---

## 9. What was done well

Specifically, and these are the decisions I would want copied into other slices:

* **The break-testing, and publishing what it found.** Three tests could not fail and all
  three shipped green in the first draft - including a Desk-save test whose crash was
  invisible because our own image patches Frappe's `file.py`. Finding that by
  experiment rather than by reading is exactly the standard, and writing "without
  break-testing we would have shipped a test that could never have caught the crash it
  was written for" is worth more than the three fixes.
* **The permlevel reasoning.** Putting `user` at level 2 rather than 1, with the proof
  that `status` at a level makes `cancel_invite` silently do nothing, and deriving the
  general rule "never protect a field our own code saves with `doc.save()`". I verified
  the Frappe behaviour independently (`document.py:1021-1033`,
  `base_document.py:1484-1509`): a protected field is reset to the **stored** value, so
  `cancel_invite`'s save of `status` and `cancel_reason` is unaffected, and the joiner's
  own `_keep` passes `ignore_permissions=True` so it bypasses the check entirely. The
  analysis was right and the code matches it.
* **Keeping `HR_ROLES` and adding a second tuple**, rather than widening one tuple that
  gated five endpoints. The cheap change was the dangerous one.
* **The file-identity work.** Catching that Frappe glues six hex characters onto the stem
  with no separator, and matching with an escaped `fullmatch` rather than `in`, is the
  kind of detail that would otherwise have deleted the wrong file in production.
* **`test_an_hr_user_cannot_set_a_hold_and_an_hr_manager_can`** asserts that the HR User's
  *ordinary* edit survived alongside the hold being reset. Without that second assertion
  the test would pass if the whole save had failed. That is how to write a permlevel test.
* **Refusing to assert ALV-588 as intended**, and replacing the assertion with a
  before/after snapshot of Employee permission rows. A test that encodes a known defect as
  correct is how defects become permanent.
* **Not widening the 082 guard.** The photo copy routes its one `ignore_permissions`
  through `employee_photo._store`, so `test_the_source_holds_no_bypass` passed unchanged.
  That is the right direction of travel.
* **Honest gap lists** in `03-implementation-notes.md`, including "AC-29: a manual check
  with an EMPTY result". One claim in that file is wrong (M-2's confirmation line); the
  rest I spot-checked held.

---

## 10. Confidence

**Proven** (I read the line, or ran the command and saw the output):

* B-1's whole chain - the `export` default, `_set_defaults` on insert (probe output
  quoted), permlevel-0 filtering in `get_role_permissions`, `can_export`.
* The shipped JSON path is **not** affected by B-1, because `import_doc` sets
  `frappe.flags.in_import = True` (`import_file.py:211`) and `_set_defaults` returns early
  on that flag (`document.py:1072`).
* `migration_hash`, not `modified`, is the DocType migrate gate - §14's correction is
  right, and the Access Log Select option will land.
* The permlevel reset target is the stored value, and `ignore_permissions` skips the check.
* Every permission row and field permlevel now in `alvoraa_joiner_submission.json`.
* The guard's call path from `cancel_invite`, the expiry job and `link_the_employee`, and
  that `refuse()` throws.
* AC-148's ordering, AC-149's exact wording, AC-39/AC-70's label equality.
* `origin/dev` has moved 13 commits ahead and none of them touches a joiner file.

**Inferred** (stated with what it rests on): that a test whose body I read would fail if
its mechanism were removed; that no live tenant is exposed by B-1 (rests only on nobody
having found Custom DocPerm rows - it is **not** checked); that the expiry job commits a
failed row's status change (rests on reading Frappe's save ordering, not on a run).

**Not checked** (and what it would take):

* **Any test result.** I ran none - `alv098-bench` is stopped and starting it risked
  OOM-killing two live benches. Every figure in `03-implementation-notes.md` is restated
  as the engineer's claim. To verify: start the `alv098-*` stack when no other bench is
  up, or let CI run it.
* **Whether any live site has `Custom DocPerm` rows on this DocType.** This decides
  whether B-1 is P1 or P0. One read-only query per site.
* **AC-29** (see §8) and **AC-126** (the Employee `Phone` format check) - both manual,
  both recorded as open.
* **The Desk form in a browser**: AC-17, AC-18, AC-19 are proven in source and have no
  DOM test. A five-minute click as an HR User would close all three.
* Whether the running dev and production containers carry `ALVORAA PATCH 078` in Frappe's
  `file.py`. The Dockerfile applies it at build (engineer's read of the repo), so any image
  built from it has it; the live files were not read. It matters only for the
  `_keep_the_login_in_step` path, and the test now checks the trigger rather than the
  crash, so the exposure is small. Read the marker in the live container as a release step.

---

## 11. The short version

| | |
|---|---|
| **Blocks the release** | B-1, the patch's `export` default. One word, plus a test that runs `execute()` once. |
| **Wants a decision, then a fix or a written acceptance** | M-1 (the guard blocking a hire), M-2 (tell HR before Link), M-3 (two missing permission tests). |
| **Ship with it, tracked** | m-1 to m-8. |
| **Before wave A can be called done** | AC-29, by hand, on a DTC copy. |
| **Before any push** | rebase on `origin/dev` (13 commits), read the incoming diff, re-run `test_joiner_words_305`, and commit the slice's own artifacts. |

This verdict is advice. The decision to ship is Surbhi's.
