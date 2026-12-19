# Counsel's answers on the Joined hand-over (received 19 Dec 2026)

Received from Surbhi in chat on 19 Dec 2026 at about 23:10 IST, in reply to the short
message (08b). Recorded as she pasted it, then what each answer means for the build.
None of these is adopted until she decides (see the last section).

| Q | Counsel's answer | What it changes in the build | Size |
|---|---|---|---|
| C1 Manager holds the password | Acceptable with the same safeguards (unique 7-day password, fail-closed reset, delete-after-use line), plus on screen: "Forward once and delete. Do not sign in as this employee." | One line of wording on the manager's password screen. | Small |
| C2 Wrong-number send | The DPDP 72-hour and CERT-In 6-hour clocks start when the **manager** finds out. Name both deadlines on the "Tell HR immediately" screen; ideally a one-tap "Cancel password now" for the manager. | Wording with both deadlines; a new manager action that reuses HR's existing "Sent to wrong number" cancel. | Medium |
| C3 After joining | Never indefinite. Offer letter: employment + 5 years. CV: employment + 6 months. Interview notes: 6-12 months after joining. | New: a deletion clock per document type on the employee record, and a daily job. Nothing deletes employee documents by date today (the 5-years-after-exit rule for ID documents is only counted, not done). | Large - strategy change |
| C4 Before joining | Lawful to keep up to 4 months before the joining date. Delete 45 days after a missed joining date or an earlier offer cancellation, whichever comes first. | Matches the plan. Cancelled rows already count 45 days from closed_on (inferred from 00-impact-analysis; engineer to confirm in code). | None expected |
| C5 Leadership sees names | Sound under DPDP s.7(i) if limited to name, job, branch, joining date, and noted in the privacy notice. | None in code (already limited to those four). Privacy-notice line. | None |
| C6 "Not here yet" reason | Replace free text with fixed choices, e.g. Running late, Unreachable, Asked to postpone, Declined, Other - call manager. | Free-text box becomes a pick list. Reverses her R3 decision. "Declined" stays information for HR only; only HR marks "did not join". | Small-medium |
| C7 Gender and DOB before joining | Allowed. Add "Prefer not to say" for gender if possible. Delete both 45 days after a no-show. | "Prefer not to say": the form reads the employer's own Gender list; test_site has it (read 19 Dec on a189-bench); production tenants not checked. 45-day wipe of gender and DOB for no-shows: new, today they would go at 180 days with the other typed details. | Small |
| C8a Own documents | Let the joiner see his own offer letter and CV. Hiding interview notes from self-service is defensible if they are deleted in 6-12 months. | Reverses her Q3 decision. Today's build has one "HR only" flag; CV and offer letter need "hidden from the manager but shown to the person", interview notes stay HR only. | Medium |
| C8b A press by mistake | The "Tell HR" link is enough if HR can void the record, notify Payroll and Leadership, and cancel the password at once. | Needs an HR "undo the press" action if the build does not already have one (not checked). | Medium |
| Privacy notice | Add a short bilingual section: pre-joining data and the 45-day no-show purge, retention after joining, who sees what, the 7-day WhatsApp password hand-over, how to view or correct records and raise a grievance. | Not code. The notice is the employer's; we can supply draft text per tenant. | Separate task |

## Her decision (19 Dec 2026, about 23:20 IST)

Adopt counsel's answers, all into slice 189:

- **C3:** offer letter employment + 5 years; CV employment + 6 months; **interview notes 12 months after joining** (her pick, inside counsel's 6-12).
- **C6 and C8a: adopt both reversals.** The "Not here yet" reason becomes fixed choices (replaces her R3 acceptance). The joiner sees his own CV and offer letter; interview notes stay HR only (replaces her Q3 "HR only").
- **C2:** add the manager's one-tap "Cancel password now", and name the 72-hour and 6-hour deadlines on screen.
- **C1, C4, C7, C8b:** build into 189: the screen line; the 45-day rule; "Prefer not to say" and the 45-day wipe of gender and DOB for no-shows; HR can undo a mistaken press (void, tell Payroll and Leadership, cancel the password).
- The privacy-notice text is a separate task.

Process: a short delta to the plan (00-impact-analysis) for her approval first, then build, then tests and reviews.

## Her decision on the audit record (19 Dec 2026)

Her words: "keep the audit record for 5 years after exit". The record of who pressed what,
and when, on a joiner is kept while the person works there and 5 years after they leave.
This replaces her 19 Nov 2026 "kept indefinitely" for these rows. Not yet decided: the
period for a person who never joined: DECIDED 19 Dec 2026, "yes, 5 years after the joiner record closes".
