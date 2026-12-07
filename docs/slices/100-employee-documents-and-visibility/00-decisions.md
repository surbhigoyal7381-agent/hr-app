# Slice 100 — the product owner's decisions

Every one of these was given by the product owner in chat. Nothing here came from an
agent, and no agent may change a line of it.

## At the brief gate, 7 December 2026

**The brief is approved. Go on to design.** Not approval to write code — that gate comes
later, in `/slice-build`.

| # | Decision | What it replaces |
|---|---|---|
| **D6** | **Aadhaar is copied as the person sent it, and the screen says "not masked".** We build no masker. | The product manager offered three options and recommended this one. |
| **D7** | **Full scope, as originally decided. Every field is tickable from release 1** — documents, the number fields, bank details, date of birth and salary. | **Overrides the product manager's recommendation** to hold date of birth, salary and bank back to a later release. |
| **D8** | **A record that the warning was shown is enough.** Store who ticked it, when, which fields, and how many people will see them. No typed confirmation, no second approver. | The designer's typed-number experiment and the second-approver idea are both dropped. |

### What D6 needs from counsel

**It does not block the build, but it blocks lifting the legal hold on any invite that
holds an Aadhaar.** Counsel must confirm in writing that the EPFO/UAN exception in their
answer of 7 December 2026 covers DTC. Until that is on file, those invites stay held.

Nothing on any screen may imply we mask anything. The only existing Aadhaar control is
the sentence on the joining form asking the person to fetch UIDAI's own masked copy
(`www/joining.html:226`).

### What D7 means, said plainly

A store manager at DTC could be shown a colleague's salary and bank account, if the
System Manager ticks those boxes and clicks through the warning.

The product owner's position (D5) is that this is the customer's choice to make, because
we are the processor and they are the controller. Counsel's letter of 7 December 2026
says managers must have zero access. **Both are on file, in
`docs/legal/2026-12-07-counsel-answer-joiner-documents.md`. Neither is to be quoted
without the other.**

The product manager's reason for recommending otherwise is recorded and was heard: a
manager who sees a date of birth can work out someone's age, and one who sees salary can
rank their team. The product owner decided anyway. That is hers to decide.

### What D8 means for the design

The warning has to do its work on the first read, because nothing after it will. So the
warning itself carries the whole weight: name the field in plain words, name who will be
able to see it, say how many people that is, and say what it does not change.

## Earlier decisions, for reference

D1 to D5, and the amended D3' and D4', are in
`docs/legal/2026-12-07-counsel-answer-joiner-documents.md` §6 and §7.

## Still open, and still the product owner's

| # | Question | Who it blocks |
|---|---|---|
| **A3** | Payroll at DTC hold HR Manager, so they see everything — not PAN and UAN only, as counsel's rule 5 asks. From a memory note, **not re-read in the source**. | Needs confirming before the security requirements are written. |
| **OQ-2** | How many DTC logins hold read on `Employee`. Asked on 4 November 2026, still uncounted. | Needs the product owner's go to query DTC's data. |
| — | The named compliance owner is still `TODO` in `product-context.md`. | Someone has to accept the residual risk under D7 by name. |
