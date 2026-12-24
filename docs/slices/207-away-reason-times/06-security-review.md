# Slice 207 (ALV-789): security and privacy review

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
