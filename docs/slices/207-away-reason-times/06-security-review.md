# Slice 207 (ALV-789): security and privacy review

# Round 3, 25 Dec 2026, head `cc75a566` (changes since `2505c2a2`)

## Verdict: SHIP. No blocker, but N1 and N2 are each only partly closed

Reading only: no test, bench or container was run. This is a code verdict, not permission to push. It assumes the tester's Python run on this head is green.
**proven** = I read the lines, here or in Frappe `v16.35.0` (the version CI pins). **inferred** = follows from them. Nothing below was tried on a running site.

### The main gap in one example (made-up person)

Meera's company has the ordinary proof switch on and the held-day proof switch off.

1. On the portal she sends On Duty, 9:40 AM to 6:15 PM, with no file. It is refused: "needs proof". Correct.
2. She sends the same thing by a hand-made API call, but types the reason as `On Duty ` with a space at the end.
3. Our checks look for exactly `On Duty`, do not find it, and let the request through without asking for proof.
4. Frappe then trims the space and saves `On Duty`. HR sees a normal request, with no "proof required" mark.

| Who | Effect |
|---|---|
| An employee using the portal | None. The portal refuses the odd spelling |
| An employee who can write API calls | Can skip the proof, written-reason and changed-reason rules |
| HR | Still decides, but is not told that proof was due |

## Findings, ranked

**N3. Minor, P3. A space after the reason walks round the away rules. Proven by reading; not run.**
- Our `validate` compares the raw reason (`punch_fix.py:525`, `:528-532`, `:534`). Frappe trims it later: `document.py:486` (insert) and `:594` (save) run our hook, `:487` and `:597` run `_validate`, and `base_document.py:1116` trims there.
- Proof: the stamp is set even earlier, on the raw reason (`attendance_proof.py:67`, `:70`), and approval reads only the stamp (`:139`).
- N1: a "Forgot to Punch In" request with times can still become On Duty in one edit, because neither reason matches the list.
- Today: a no-time `On Duty ` for today passes only if the person already has a punch today. With no punch, the ordinary no-time rule refuses it.
- Portal calls are safe: the reason must match the offered list exactly (`attendance_correction.py:1406`, `:3086`).
- Limit on the harm: the same two times can already go in without proof as a missed punch (R5).
- **Fix:** trim `doc.reason` in the first `before_insert` hook and at the top of `punch_fix.validate`. Test with `On Duty ` on a new request and on an edit.

**N4. Minor, P3. The today rule and the no-time rule are not asked again on an edit. Inferred.** Desk or API only.
- Send On Duty with no times for another day, then move the date to today. `refuse_away_today` runs only on a new request (`punch_fix.py:524-525`).
- Send "Other" with no times for today (possible once there is a punch), then change it to On Duty. The reason lock covers only requests that have times.
- Clear the times on a "Forgot to Punch" draft, then change it to On Duty. Or send a no-time half day, then untick half day. Either leaves a no-time request on a no-scan day.
- Result: the kind of no-time request that was accepted before this slice. HR sees no times and decides.
- **Fix:** ask both rules again when an edit changes the date, the reason or the half day.

**N2, what is left. Minor, P3. A failed notice can still store personal data. Proven by reading.**
- The new message is clean (`attendance_correction.py:3173`). But Frappe adds the whole web request to the same row, in `metadata` (`error.py:81`, `:159`). It hides only names such as password, token and key (`logger.py:121-128`). So the employee, both times and the written reason are still stored.
- The new test reads only `method` and `error`, so it cannot see this (`test_away_reason_times_alv789.py:571-576`).
- The next-morning repair still logs a title only, so it stores local values (`held_reminders.py:268`).
- Only the System Manager role can read these rows, and it happens only on a failure. `metadata` is Frappe's behaviour for every logged error in the app, so that part is a wider ticket, not this slice's.
- **Fix here:** give `held_reminders.py:268` the same short message.

**F4. Still open, the owner's decision:** HR can change the times on a request a manager filed and then approve it alone. HR can no longer change the reason on one that has times.

## The five questions

**1. Are N1 and N2 closed?** Partly, both. The exact N1 steps I gave are now refused (proven, `punch_fix.py:527-532`); N3 and N4 are other ways to the same place. For N2 the traceback is gone from the filing path; `metadata` and the repair line remain.

**2. Can the today rule be got round?**

| Way | Answer |
|---|---|
| New request by portal, Desk, REST or import | Refused (proven), except the spelling in N3 on REST |
| Manager, single or several people | Refused (proven, `attendance_correction.py:3078`; `held_team.py:310` and `:507` use that door) |
| HR filing for someone on the Desk | Refused (proven, `punch_fix.py:525`) |
| Range that starts, ends or passes through today | Refused (proven, `punch_fix.py:1213`) |
| Another day, then change the date or reason | **Possible: N4** (inferred) |
| A future day by Desk or REST | Allowed, and still waiting when that day comes (inferred). The notes say so; the owner has not been asked |
| A false date from the phone or browser | No effect. The server compares with its own `nowdate()` (proven) |

The page's `today` is sent by the server (proven, `attendance_correction.py:591`, `:937`). The team form does not hide the four reasons; the server refuses them.

**3. Does the rule open anything?** No (proven). In both portal doors it runs after the identity check, and for a manager after the direct-report check. On the Desk and REST it runs after Frappe's create-permission check (`document.py:477`). The sentence is fixed and depends only on the reason and dates the caller sent. It says nothing about a person or their day.

**4. Is `todayable()` test-only?** Yes (proven). It is defined in `tests/utils.py:166` and used by two test files. No product Python imports the tests folder. It is not whitelisted, so the web cannot call it, and it does nothing until a test starts it.

**5. Marks that changed**

| Id | Round 2 | Now | Why |
|---|---|---|---|
| SEC-4 | Partial | Partial | Today is closed for the four reasons on a new request. N3, N4 and HR's later hour of today on a missed punch remain |
| SEC-8 | Partial | Partial | My N1 route is closed; N3 is a new way round |
| SEC-9 | Partial | Partial | N3, and a missed-punch time sent by Desk or API can still have no written reason |
| PRIV-2 | Partial | Partial | Traceback fixed on filing; `metadata` and the repair line remain |

SEC-2 stays Partial (F4). **Count unchanged: 9 met, 5 partial, 0 not met.** Residual risks R1 to R5 below are unchanged and still have no name or date against them.

**Not checked:** N3 and N4 on a bench, a real Error Log row, any Python test on this head, the page in a browser.

---

# Round 2 (kept as written; Round 3 above wins where they differ)

Round 2, 25 Dec 2026, on the final code. Risk tier 1 (it decides who can put hours on a person's day).
Round 1 (24 Dec, head `ba4c8f16`) said "ship with fixes"; its text is in git at `ec8ae2fd`.

## Verdict: SHIP. No blocker, and nothing left that must be fixed first

Both of the owner's decisions are built as she said. One choice is still hers: F4, below. Two small gaps are worth closing (N1, N2); neither needs to hold the release.
This is a code verdict. It assumes the tester's Python run on this head is green; I did not run it. It is not permission to push.

### The two decisions in one example (made-up people)

Meera's company has the ordinary proof switch on and the held-day proof switch off. She was at a client on 11 Dec and did not scan.

| Step | Round 1 | Now |
|---|---|---|
| Meera sends On Duty, 9:40 AM to 6:15 PM, no photo | Sent, no proof | **Refused: "Your company needs proof for this fix"** |
| Arjun, her manager, sends the same for her | Sent, no proof, **Meera not told** | Sent, no proof (as the switch has always said), **Meera is told at once, with both times** |

## What was checked, and how

- Worktree `.claude/worktrees/alv-789-away-reason-times`, HEAD `2505c2a2`, on `origin/dev` `f8ad2925` (merge base is the same, after a fetch).
- Code reading, plus Frappe's own source at the version CI pins, `v16.35.0`. No bench, site or container was used.
- Run by me, on the host: both page tests. 38 of 38 and 48 of 48 pass. In round 1 I removed the name escaping in a scratch copy and 3 checks failed.
- **proven** = I read the line or ran it. **inferred** = follows from code I read. **not checked** = I did not look.

**This slice has no `01c-security-privacy-requirements.md`.** I wrote the requirements myself at review, so the reviewer should challenge the list, not only the marks.

## Round 1 findings, now

| Id | Now | Evidence |
|---|---|---|
| F1 proof rule | **Closed**, one edit gap (N1) | `attendance_proof.py:52`, `_needs_proof` (`:60`) |
| F2 written reason | **Closed for the four away reasons**; not for missed-punch times (see SEC-9) | `punch_fix.py:576-592` |
| F3 edits round the rules | **Closed for a one-step edit**; two steps still work (N1) | `punch_fix.py:589-592` |
| F4 HR edits a manager's times, then approves | **Open, for the owner** | `punch_fix.py:688`, `:701` |
| F5 the person is not told | **Closed** | `attendance_correction.py:3160` |
| F6 log line says the wrong status | **Closed**. The card, the stored day and the log line all use `final_status` | `punch_fix.py:1201`, `:1930` |

### F1: is "own request only" right, and can a person dodge it?

**Yes, it is consistent** with my F1 (I named `_needs_proof`, which covers only a person's own request) and with the decision. The switch's own text on the Company form says: "A fix a manager or HR raises for someone does not need proof."

| Door | Result |
|---|---|
| Portal form and direct portal call | Refused with no file, `raise_correction` |
| Desk, REST, import, as the employee | Saved with "proof required" stamped by the server. HR cannot approve it without a file (`require_proof_before_approval`). A value the person sends is ignored |
| Pretending somebody else raised it | Not possible. Frappe sets the owner from the session on every new record (`document.py:804-808`, v16.35.0) |
| Filing with no times, then adding them | Refused, `_refuse_a_changed_time` |
| Changing the reason afterwards | **Possible: N1** |
| Asking the manager to file | Allowed by design, and the refusal sentence suggests it. HR still decides and sees the manager's name |
| Using "Add missing time" instead | That door reads only the held-day switch. So at Meera's company the same two times can go in with no proof under "Forgot to Punch". Unchanged by this slice; the owner should know (R5) |

### F2 and F3: old records

An old request with no words still saves and can be approved. An old no-time request still saves and can be approved. **Proven** by reading: the checks run on drafts only, and compare with what was stored. The engineer's tests cover both.

### F5: the notice

- **Who can read it:** only the person it is for. Frappe filters the list and the single record by `for_user`; the one exception is the Administrator login. HR and System Managers cannot open it there.
- **What it holds:** the reason (one of four fixed words), both times, the day, and in the body the manager's name. It does not hold the written explanation. Frappe also keeps a copy of the body in the row's email field, but type Alert is on Frappe's never-email list.
- **Phone push:** sends no text at all, only "You have something new" (`web_push.py`).
- **Escaping:** the portal escapes the sentence (`ntRowHtml`, `ntOpenOne`). `notices.py` turns stored HTML codes back into characters first, which is safe because the page escapes after that. The sentence holds no typed text.
- **Can a failure stop the filing?** An ordinary error cannot: it goes back to a savepoint, is logged, and the filing stands. A database deadlock inside the notice is different: MariaDB drops the savepoint too, so the whole filing would fail with an error and the manager would send again. **Inferred**, rare, and the same as held days today. The engineer's test covers only an error raised before the database is touched.
- **One gap in the words, P4:** the portal does not draw the body, so Meera's notice says "Your supervisor", not Arjun's name. She sees his name when she opens the day.

## New findings

### N1. Minor, P3: two edits in a row still get past three of the rules
`punch_fix.py:576-592`, `:701`; `attendance_proof.py:114`. **Inferred.**
The rules look only at the four away reasons, and the reason itself may be changed on a draft.
- **Proof:** Meera sends "Forgot to Punch In" with two times (the held-day switch is off, so no proof is asked). She then changes the reason to On Duty through the API. The "proof required" stamp is not worked out again.
- **Written reason:** the same route through the Desk or API, with an empty explanation.
- **Times:** she changes On Duty to "Other" and clears the times, then changes it back to On Duty. The request now has no times.

**Limits:** needs hand-made API calls or the Desk. HR still decides on what the request says at that moment. The first two win nothing she could not get through a missed-punch request.
**Fix:** on a draft that carries times, treat a changed reason like a changed time and refuse it. One line in `_refuse_a_changed_time`, and one more compare for the no-time case.

### N2. Minor, P3: if the notice fails, the Error Log row can hold personal data
`attendance_correction.py:3169`. `frappe.log_error` with only a title stores the failing code's local values (`error.py:68`, v16.35.0). Here those include the sentence with both times, the manager's name and the request, with its explanation. **Inferred.** It happens only on a failure, and held days already work this way.
**Fix:** pass a short message of our own, such as the kind of error.

## Requirements, marked on this head

| Id | What must be true | Mark | Why |
|---|---|---|---|
| SEC-1 | Nobody approves their own timed request | **Met** | `refuse_own_submit` on every submit; `decide_gates` |
| SEC-2 | Whoever raised it does not approve it | **Partial** | Held for the raiser. F4: an HR editor can |
| SEC-3 | A manager files only for a direct report; the mark cannot be faked | **Met** | Checked in `raise_for_report`; the mark is cleared on other doors |
| SEC-4 | One day, inside the window, not in the future, in order; every door | **Partial** | HR can file a later hour of today. N1 for edits |
| SEC-5 | A locked day takes no times | **Met** | `day_state` at filing and at approval. See R2 for "locked" |
| SEC-6 | Only HR in scope approves, on exactly what the card showed | **Met** | `punch_fix.before_submit`; the `seen` check |
| SEC-7 | A typed time earns no overtime and no green | **Met** | `payroll_rules.py:836`, `:1084`, `:1107`. No test for the four reasons |
| SEC-8 | A company's proof rule is not weakened | **Partial** | F1 is closed; N1 is the one way round |
| SEC-9 | Every timed request carries a written reason | **Partial** | True for the four reasons, N1 aside. A missed-punch time sent by the Desk or API can still have none |
| SEC-10 | No name reaches the page as markup | **Met** | Page tests; the notice is escaped |
| SEC-11 | No new `ignore_permissions`, guest or GET door | **Met** | None added. The notice reuses an existing system write |
| PRIV-1 | The person is told when a manager puts hours on their day | **Met** | F5 |
| PRIV-2 | No name, time or reason text in a log | **Partial** | True on the normal path. N2 on a failure |
| PRIV-3 | A year later the record shows who asked, who approved, what changed | **Met** | Owner, manager mark, reviewer, before and after copy, change history |

**9 met, 5 partial, 0 not met.** Round 1 had 1 not met.

## Residual risk (needs the owner's name and a date)

| Id | Risk | Accepted by |
|---|---|---|
| R1 | An approved timed request can pay a full normal day on the person's word. HR's judgement is the control | Open |
| R2 | "Already paid" is known only from a submitted Salary Slip in Alvora. Our notes say DTC runs no payroll from Alvora, so a paid DTC month is not locked. The filing window defaults to no limit | Open |
| R3 | F4: Arjun files 9:40 to 6:15 for Meera. Priya in HR changes it to 8:00 to 8:00 and approves it herself. The change history shows it; nothing stops it, and Meera's notice still shows the old times | Open |
| R4 | The security log keeps about 2 MB. The request itself is the lasting record | Open |
| R5 | A manager's filing never needs proof, and "Add missing time" reads only the held-day switch. A company that wants proof on everything must keep **both** switches on (the default) and trust its managers | Open |

**Question for counsel** (I am not a lawyer): is a time the employee typed, with HR's approval, enough as a working-time record for a day away from the office?

## Not checked, and what would settle it

- On a bench: the N1 edits, the deadlock case, an HR filing for a later hour of today, no overtime for each of the four reasons, a real `security.log` line, and what an Error Log row holds after a failed notice.
- The Python tests on this head (the tester has them).
- Each tenant's two proof switches and filing window (a read-only look).
- What a timed request on a day off is worth in pay. How long these requests are kept. A real phone.
- How the Desk draws the notice body, which carries the manager's name.

## Subtract pass

Removed from my draft: a separate audit row for each notice, and a proof rule for managers. The request already keeps the first, and the second would go against the switch's own words.
