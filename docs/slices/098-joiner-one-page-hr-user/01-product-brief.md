---
slice: 098-joiner-one-page-hr-user
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-06
status: draft - for Surbhi's gate (build, change or drop)
inputs: [01a-ux-opportunities.md, 07-devops-inputs.md §1, no-over-engineering.md, usage-discipline.md]
risk tier: 1 (ask 1 changes who can create a login; the form collects ID documents)
---

# 098 - New joiner form: one page, clear checks, run by an HR User

## 0. Read this first

**Bad news first, in bold.**

- **There is no usage data.** Production has had zero joiner invites. DTC has the feature ON but nobody has used it in anger. Everything below about "pain" is read from code and from Surbhi's own description. No demand figure exists, and I have not invented one.
- **I could not run git.** My tools here cannot run `git rev-list --left-right --count dev...origin/dev`, so I cannot say how far this checkout is from `origin/dev`. The UX and DevOps notes both read `dev` at `54218858`, and that is the commit in my session's git status. Absences I report below are checked by search of that checkout only. **Not checked against origin.**
- **No priorities review exists** in `docs/product/priorities/` (the folder is empty). I cannot rank this slice against other work. Surbhi has chosen it herself; that is the only ranking there is.
- **Her description of the Send button is not quite right.** Today the button is not hidden and not disabled. It only exists on the last card (card 5 of 6), and the server throws an error when it is clicked.

**Settled before this brief (not re-opened):**

| Ask | Status | In this slice? |
|---|---|---|
| 6 - second emergency contact | Already built (ALV-495, `3ac90381`, her decision 28 Nov 2026, on `origin/dev` and `origin/main`) | **No.** Only two tidy-ups (section 6) |
| 7 - uploaded documents become Employee attachments | Split out on her word, 6 Dec 2026. Waits on counsel's written retention answer (082-PRIV-2) and the reader question (082-PRIV-1) | **Explicitly out. Not scoped here.** |
| 3 (her numbering: remove "bring it on day one") | Decided by her, 6 Dec 2026 | **In.** Counsel exception is recorded, not a blocker (section 4) |

## 1. Job to be done

**Persona:** HR User (new), HR Manager, Employee-joiner. CXO: no change.

> "As the HR person at DTC, I want to send a new starter a link and get back a complete, correct record that I can turn into an employee in a few clicks, **without needing the HR Manager to do it for me**, so I can onboard people without chasing."

> "As a new starter on a cheap Android phone, I want to fill in the form once, see clearly what is still missing, and send it without ringing anyone."

What changes for the others: HR Manager keeps everything and keeps export and purge. The CXO sees nothing different.

## 2. Current pain (a story, not a statistic)

A starter fills in five screens. They press Send on the last one. The server replies: "These still need an answer: Your mobile number, Aadhaar card." Both fields are two screens back. **There is no Back control on any card.** The browser's Back button leaves the page. The starter has to guess, scroll nowhere, and start over from the phone's history. That is the most likely cause of the "a lot of navigation" feeling (inferred from code; nobody has reported it, because nobody has used it).

Counts (read in code by the UX designer, dev `54218858`):

- Joiner: 5 screens to cross (4 if no documents are asked), minimum 5 taps with everything to hand. The step list shows 2 steps and the form has 5.
- HR: 3 Desk screens, 2 dialogs and 1 confirm. A forgotten Link step leaves the joiner's sign-in open.
- The browser checks nothing. The server is the only judge, and only at Send.

**Measured, so the myth stays dead:** `joining.html` is already ONE HTML file, 35,339 bytes, six hidden cards shown one at a time. "One page" changes **zero** network requests and zero bytes. It is a layout job, not a rebuild.

## 3. Whole-product comparison

Built on the UX scan (read 6 Dec 2026 from help pages and search results; **no screenshots, no trial accounts, nothing "seen"**).

| Capability | Keka | Zoho People | greytHR | Darwinbox | Us today | This slice |
|---|---|---|---|---|---|---|
| Joiner fills a form by link on mobile | Yes, limited portal, mobile browser (read, Keka help) | Candidate onboarding records (read) | Welcome email, link, sectioned form, summary page at end (read) | Template per grade, digital document submission (read, blog) | Yes, 5 cards | One page |
| How missing fields are shown | **No evidence found** | **No evidence found** | **No evidence found** | **No evidence found** | One sentence on the last card | List beside Send, each item links to its field |
| Send blocked while incomplete | **No evidence found** | **No evidence found** | **No evidence found** | **No evidence found** | Not blocked; throws on click | Muted, tappable, reasons beside it |
| HR sees uploaded vs pending | Yes, with Remind (read) | Not found | HR reviews and validates (read) | Not found | A count on a Desk row | Not changed |
| Convert to employee | Not found | One action with field mapping (read) | Not found | Not found | 3 screens | Prefill stays; Link is the HR trip (decision 5) |
| Who can run it | Not found | Not found | Not found | Not found | HR Manager only | HR User too |

`[recall - verify]` all four use multi-step forms with progress and asterisks. I could not confirm it.

**What the benchmark does not tell us:** whether any competitor shows a blocked Send. This idea comes from Surbhi's reading of our form and our own 013 bottom-bar pattern, not from a competitor.

**What we will deliberately NOT do that they do:**

- No "upload on behalf of the candidate" and no Remind button (Keka). It lets HR put a document into someone's record. Wait for a real case and a log.
- No field-mapping screen (Zoho). Our map is one dict with one author. A settings screen would be a permanent bill.
- No step wizard or progress ring. One page removes the thing a wizard explains.
- No OCR on ID cards. That is AI reading identity documents, with the masking rules unsettled.
- No end-of-form summary card (greytHR). On one page the person is already looking at the answers.

## 3a. Three ways to solve it

| | Conventional | Better | Reimagined |
|---|---|---|---|
| Joiner form | Keep 5 cards, add Back buttons and a check per card | **One scrolling page, Send bar with "Still needed" links** | Chat-style form asking one thing at a time, in Hindi, with voice |
| HR | Widen the role | Widen the role; auto-link after the Employee is saved | One "Hire" button that does the whole thing |

**Could we not build this at all?** Partly. Back buttons alone would fix the worst pain, but they do not answer her asks 2 and 4 (early messages, visible Send). The role change cannot be avoided.

**Proposal: "Better".** Reimagined drops the notice rule and adds voice and language work that nobody has asked for. Conventional adds five more screens of code to keep a layout she has said she does not want.

**Cost-ladder rung:** new code in one existing page (`joining.html`) plus a few lines in `joiner_public.py`, and configuration (role list constant plus a permission row). **No new DocType, endpoint, app, setting or job.** Rejected cheaper rungs: "already there" and pure configuration cannot add a check or a bar to a page that has none.

## 4. The five asks, scoped

### Ask 1 - A plain HR User runs the whole flow

Confirmed in source this session: `HR_ROLES = ("HR Manager", "System Manager")` at `joiner_invite.py:78`, used at line 154 (the guard), and imported at `joiner_housekeeping.py:374-376`. The submission DocType gives HR User read only (per UX scan, read from the `.json`).

**What the widening costs.** Invite ends with a `user.insert(ignore_permissions=True)` (comment at `joiner_invite.py:599`: HR Manager holds no `create` on User). The only guard is the role check. Widening it lets an HR User create a login with a password. That is the intent, and it is said out loud so the security agent can cover it.

**Permission change by file edit alone may not reach every site** (DevOps OPS-3): a site that has ever opened Role Permissions Manager has custom permission rows, and Frappe then ignores the shipped ones. A patch that writes both is needed, as the 079 patch did.

**Not checked (must be tried as a real HR User on a dev copy):** that an HR User can save the prefilled Employee form. DTC has 18 hand-made permission-level rows on Employee fields (memory, 30 Nov 2026) and they may stop it. Also not checked: which role DTC's HR staff actually hold.

⚠ **DECISION 1 - which buttons does an HR User get?**

| Button | HR User | Why |
|---|---|---|
| Make the sign-in (invite) | **Yes** | The core job |
| View the submission | **Yes** | The core job |
| Make their employee record | **Yes** | Stock Employee already lets HR User create |
| Link the employee record | **Yes** | Without it the sign-in stays open |
| Cancel an invite | **Yes** | Undoing a mistake, no data leaves |
| Export | **No, HR Manager only** | Counsel wanted unmasked export restricted; export is a rights-request tool and is logged |
| Purge | **No, HR Manager only** | Deletion; counsel's rights-request path |
| Counts (`joiner_counts`) | **Yes** | Read-only numbers (recommend; security to confirm) |

**Recommendation:** as the table. Owner: Surbhi, with the security agent. Blocks: the permission patch.

### Ask 2 - Show every validation message clearly

The page already receives each field's and document's `required` flag, so a missing list needs **no new endpoint**. Rung: new code in the page.

- Show what is missing on the page, beside Send, and as a line under each field: "Needed - add this to send".
- **The server stays the only final judge.** The page only displays what the server told it is required. Two rule lists would drift (DevOps recommendation, adopted).
- **Defect to fix in scope:** `_LABELS` (`joiner_public.py:518`) lacks the three second-contact fields, so if HR marks one required the joiner is told to fill in `alvoraa_second_relation`. (UX-D1; inferred from the code, not run.)

### Ask 3 (her "remove bring it on day one") - decided

Counted by the UX designer: the option lives in 8 places (button, browser list, send argument, stored column, "counts as valid" rule, thank-you and summary, read-back, HR export). I grep-confirmed `bring_on_day_one` at `joiner_public.py:280, 445, 469, 491`, `joiner_invite.py:787`, and the erase at `alvoraa_joiner_submission.py:170`.

Her rule: **mandatory is a hard stop. Optional means the joiner chooses. No escape hatch.** Her reason: the organisation already marks each document mandatory or optional in the Org Setting, so the only choice is whether the joiner gives it to the company at all, and we hold only a softcopy.

Scope: remove the third button and the `bringing` path. **Keep the stored column and existing rows** (nothing is migrated; removing a column is extra work with no benefit).

**Noted exception, not a blocker. Both sentences stay together so nobody re-opens this without seeing both:**

> **Counsel, 31 Oct 2026:** "Aadhaar. Must be voluntary, alternative IDs must be accepted."
> **Surbhi, 6 Dec 2026:** mandatory means a hard stop. Counsel's voluntariness is about the individual; the Org Setting is organisation-level, so a tenant ticking Aadhaar mandatory leaves that joiner no choice. She considered this and decided to proceed. She also noted counsel has said the privacy notice belongs to the employer, so the obligation may sit with the tenant. **Her decision stands.**

⚠ **DECISION 2 (a recommendation, not a gate) - one cheap settings-level safeguard.** Pick one:

| Option | What it does | Cost |
|---|---|---|
| **A (recommended)** | When HR ticks Aadhaar as mandatory in the Org Setting, show a plain warning: "Aadhaar must be voluntary and another ID must be accepted. Making it required leaves a starter with no choice." Hard stop is still allowed. | Small; same place as the existing sensitive-type warning from slice 079 (per UX scan; I did not read that file) |
| B | Aadhaar cannot be ticked mandatory at all | Smaller code, but it overrules her decision for the one document where counsel spoke |
| C | Nothing | Zero; the exception stays only in this document |

**Recommendation: A.** It records the exception where the tenant HR person actually decides, and it is the employer's own duty counsel pointed at. It needs no counsel call and does not block. I am not a lawyer. ⚠ COMPLIANCE: Surbhi decides A, B or C.

**One thing she should know (DevOps flag):** with the escape hatch gone, a starter whose phone camera is refused or whose file is over 5 MB has no way past a mandatory document. Smallest answer: beside a blocked mandatory document, show one line the page already can build: "Cannot find it or cannot upload it? Ring {HR contact}." HR can then relax the tick for that person's tenant or help. This is a sentence, not a feature. **In scope.**

### Ask 4 - Send visible, muted, with reasons beside it

Not hidden, not disabled today. Proposal (the 013 bottom-bar pattern, already in our UX learnings):

- A bar fixed at the bottom of the page. The button uses `aria-disabled="true"`, not `disabled`, so it stays tappable and a screen reader can reach it.
- Above it: "Still needed: Your mobile number, Aadhaar card". Each is a link to its field. Tapping a muted Send moves focus to the first missing field.
- When all is in: "Everything needed is in" and the button at full strength, "Send to DTC".
- Colour is never the only signal; every state has words.

### Ask 5 - One page, less navigation

**Lead with Back.** Today there is no Back on any card, so the server's refusal names fields two cards away. On one scrolling page the error and the field share a screen. That is the fix for the complaint she did not name.

In scope: one page with details, documents, optional photo and the Send bar. Delete the 2-row step list and the "Check and send" summary card (both become pointless).

⚠ **DECISION 3 - the notice.** Counsel's ruling puts the employer's notice before any input. **Recommend it stays its own first screen with a Start button.** It asks nothing, so it is not one of "several pages", and 600 words of notice above ten fields makes the form look longer than it is. Counsel's rule is met either way. Owner: Surbhi.

**The one genuine extra this creates (finding J7 in the UX scan):** today the draft is saved at "Next". One page has no Next, so a dropped signal could lose typing. The page must save quietly when a field loses focus and say "Saved" in words. It uses the existing `save_draft` endpoint, so no new endpoint. Without it, this slice would make the frontline experience worse on poor networks. **Needed before it can ship.**

**Page length warning (inferred from CSS, not measured):** roughly 2,300 to 3,000 px at 390 px wide, about 3 to 4 screens of scrolling for 10 fields and 4 documents. I do not know what DTC ticked. Measure on a phone before the design is called done.

⚠ **DECISION 4 - which navigation did she mean?** The joiner form, HR's trip between submission and Employee, or both? The UX designer scoped both.

⚠ **DECISION 5 - auto-link after the HR saves the Employee.** It removes the "forgotten Link" risk and one trip. **Recommend: NOT in this slice.** It changes a guard added on purpose (082-SEC-6, the name check on linking), and she has not said HR's trip is the complaint. If she answers "HR navigation too" in decision 4, bring it back as a small separate step with one confirm. This is my judgement call to shrink; it is hers to overrule.

## 5. Kano class and demand

| Item | Class | Basis |
|---|---|---|
| HR User can run the flow | **Must-be (proxy)** | A one-person HR team at DTC (product context: "HR is usually one person") may well hold HR User not HR Manager; needing a higher role than the person doing the job fails the job. Which role DTC staff hold: **not checked** |
| Clear messages, visible Send with reasons | **Performance (proxy)** | Better is better; a form that says what is missing is expected to work |
| One page, Back-free | **Performance (proxy)** | Less crossing is better |
| Quiet autosave with "Saved" | **Must-be (proxy)** | Losing typing on a poor signal causes anger; nobody notices when it works |
| Hard stop on mandatory documents | **Reverse for some joiners (proxy)** | A person without the document loses a choice. Her decision stands; noted |

**Why proxy:** no survey, no customer request that I can name, no support ticket, no demo note, and zero invites on production. The only demand evidence is Surbhi's own request and what the code does. I cannot say competitors "all" do anything. What would change the classes: the first five real joiners at DTC and a quick question to DTC HR about which role they hold.

**Priority order:** none exists. Not rankable against other work.

## 6. Thin slice

| Pile | Items |
|---|---|
| **Needed to validate now** | One page; "Still needed" list; muted Send bar; fields' missing-line; remove bring-later; the HR-contact line beside a blocked document |
| **Needed before it can ship** | Quiet autosave with "Saved"; HR User role change plus the patch that writes both permission tables; second-contact labels in the error (UX-D1); a test as a real HR User on a dev copy; phone measurement of page length |
| **Tidy-ups (ask 6 leftovers)** | (a) labels for the three second-contact fields in `_LABELS`; (b) the docstring at `joiner_to_employee.py:109` still says "seven values" (grep-confirmed) |
| **Worth doing later** | Auto-link after Employee saved; HR "who is stuck" list; Hindi and Punjabi strings (ALV-462) |
| **Not doing** | Ask 7 (own slice); upload on behalf; Remind; field-mapping screen; wizard or progress ring; OCR; compressing `/joining` in nginx (DevOps: do not); a new endpoint; a new setting; removing the old stored column |

**Out of scope, left alone on purpose:** joiner retention (decided 180 and 45 days, code and DTC still 30); ALV-383 (joiner audit gap); ALV-215 (gates Aadhaar masking); masking Aadhaar on the uploaded image.

## 7. Persona enhancements through the portal

| Persona | Enhancement | Job | In this slice? | Why |
|---|---|---|---|---|
| **Employee-joiner (frontline)** | One page, muted Send with "Still needed" links | Finish on a phone in one sitting | **Yes** | The slice's core |
| Employee-joiner | Quiet autosave, "Saved" | Not lose typing | **Yes** | Required by one-page |
| Employee-joiner | "Cannot find it? Ring {HR contact}" | No dead end | **Yes** | Needed once bring-later goes |
| Employee-joiner | Hindi and Punjabi | Own language | **Later** | Strings go through `_()` already; language file nearly empty (ALV-462); not this ask |
| **HR User** | Invite, view, make employee, link, cancel | Do the whole job | **Yes** | Ask 1 |
| HR User | Plain message when refused (e.g. export) | Know why, not just "no" | **Yes, if it is a wording change only** | Smallest; confirm it is wording |
| **HR Manager** | Keeps export and purge; Aadhaar warning in settings | Answer a rights request; avoid a trap | **Yes** (warning is decision 2) | |
| HR Manager | "Who is stuck on what" list | Chase | **Later** | No evidence anyone is stuck yet |
| **CXO** | Nothing | | **No** | No CXO number touches this |

## 8. The WOW

On a phone, the joiner scrolls to the bottom bar. Send is muted. Above it:

> **Still needed:** Your mobile number · Aadhaar card
> *(Cannot find a document? Ring Priya at HR on 98xxxxxx.)*

They tap "Your mobile number". The page jumps to that field, which now carries a line: "Needed - add this to send". They type it. The list shrinks to "Still needed: Aadhaar card". They upload. The bar reads "Everything needed is in" and the button turns solid: **Send to DTC**. Nothing was lost; the screen said "Saved" after each field.

**What the HR User sees** (the second WOW, quieter): the same Make-the-sign-in button works for them, without asking the HR Manager.

(Phone number above is a placeholder; the page would use HR's real contact via `contactWords()`.)

## 9. Run-side reality (DevOps §1)

No new container, queue, job or volume. No nginx change. One image, one patch for the permission rows, one migrate. No new monthly cost. The page stays ~35 KB; compression is not needed. The 3G cost is uploads (up to 5 MB each), not the page. **Keep one request per file with a per-file result**, so a dropped signal loses one file, not the form. Rate limit: 120 requests a minute per address; several joiners on one office Wi-Fi could meet it. Not made worse by this slice.

## 10. Success criteria

Baseline for all: **none; zero production invites. Measure first.**

| Measure | Baseline | Target | How instrumented |
|---|---|---|---|
| Joiners who send the form without HR phoning them (activation) | Baseline unknown - measure first | **The first 5 real joiners at DTC all send, with 0 phone calls to HR for "what's missing"** [ASSUMPTION: 5 is a sample size that gives a signal, not a statistic] | Ask DTC HR; plus submitted-state count from `joiner_counts` |
| Send attempts that the server refuses (quality) | Unknown | Falls to near 0, because the page shows what is missing first | Count the server's "These still need an answer" refusals; the server already produces them |
| Taps for a joiner with everything (efficiency) | **5** (read in code) | **2 plus the notice screen** (Start, Send, and typing) | Count on the prototype; a test walks it |
| HR User completes the flow with no HR Manager (adoption) | Impossible today (read in code) | A real HR User on a dev copy completes invite, make employee, link, cancel | A test as that role, plus one manual run |
| Typed text lost to a dropped signal (reliability) | Unknown | 0 in a cut-signal test | A test that kills the connection mid-form |

Banned: page views and logins. No AI in this slice, so no acceptance or override rate.

## 11. Thriving-workplace lens

- **Engagement:** a clear first-day experience; the new starter finishes without chasing. Small but real.
- **Collaboration:** HR User no longer waits on the HR Manager; the work moves to the person who does it.
- **Inclusiveness:** **the risk is the hard stop.** A frontline starter without a scanner or a document has no way forward but a phone call. Mitigated by the HR-contact line and, for Aadhaar, the settings warning (decision 2). Language remains English only (ALV-462).
- **Transparency:** the joiner sees what is missing, in words. Nothing is made visible about anyone else. No manager gets any new view of an individual.

## 12. Regulatory read

1. **Regime:** DPDP (personal and ID data of a joiner); employment law is not touched. Counsel's joiner-form rulings of 31 Oct 2026 apply. Not a lawyer.
2. **Whose obligation:** mainly the customer's (the employer owns the privacy notice, per counsel). Our part is that the form shows the notice first, keeps export masked and logged, and does not make a tenant's choice for them.
3. **What this makes possible:** a login can now be created by HR User (new access); mandatory documents cannot be deferred (less joiner choice); no new data is collected.
4. **Honest downside:** on the front page: "Platform forces employees to hand over Aadhaar." We would say: the employer chose mandatory, our settings warn them, and an alternative ID is accepted unless they choose otherwise. That is defensible only if the warning exists. **Which is why I recommend decision 2, option A.**

⚠ COMPLIANCE: the Aadhaar decision (2) is Surbhi's, and counsel's wording on it is advisable but not a blocker on her word.

## 13. Risks and red-team

| Risk | Detail | Cheapest check |
|---|---|---|
| Permission file edit silently does nothing | Custom permission rows override shipped ones (OPS-3) | Patch writes both; read rows back per site |
| HR User cannot save the prefilled Employee | DTC's 18 hand-made permission rows (30 Nov 2026) | Try as a real HR User on a dev copy before the build |
| One page is long on a phone | 3-4 screens (inferred) | Measure with DTC's real tick list |
| Autosave misses a field | Page loses typing | Cut-signal test |
| A joiner is stuck on a mandatory document | Camera refused, 5 MB limit | HR-contact line; Aadhaar warning |
| Client and server rule lists drift | Two judges | Page only shows server's flags; server stays the judge |
| A wrong role widening reaches production | `ignore_permissions=True` on user creation | Security agent, `01c` |
| An employee leaves or manager changes mid-flow | Not touched: this is a pre-hire flow | n/a |
| 10x volume | One HTML file and per-user rate limits; no change | n/a |

## 14. Subtract pass

Removed from my own draft: a second-wave plan for Hindi (parked in ALV-462); an "HR stuck list" and a Remind button; a progress indicator; a new endpoint for early validation (not needed); a column removal for `bring_on_day_one`; auto-link (moved out, decision 5). **I kept the autosave** because without it one page is worse than today on a poor signal. Removed nothing else; the five asks, the tidy-ups and the safeguards are the minimum.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | ⚠ Decision 1: HR User gets invite, view, make employee, link, cancel, counts; export and purge stay HR Manager? (I recommend yes) | Surbhi + security agent | The permission patch |
| 2 | ⚠ Decision 2: Aadhaar safeguard A, B or C? (I recommend A: a warning, no gate) | Surbhi | Settings change |
| 3 | ⚠ Decision 3: notice as its own first screen? (I recommend yes) | Surbhi | The page layout |
| 4 | ⚠ Decision 4: which navigation did she mean - joiner, HR, or both? | Surbhi | Whether decision 5 is in |
| 5 | ⚠ Decision 5: auto-link after Employee saved? (I recommend not in this slice) | Surbhi | Nothing in this slice |
| 6 | Which role do DTC's HR staff actually hold, and which fields and documents did DTC tick? | Surbhi / DTC HR | Page length and the real need for ask 1 |
| 7 | Can HR User save the prefilled Employee at DTC with its hand-made permission rows? | Engineer, on a dev copy | Calling ask 1 done |
| 8 | Is this checkout current with `origin/dev`? I could not run git | Anyone who can run `git rev-list --left-right --count dev...origin/dev` | Confidence in every "does not exist" finding above |

## Assumptions

- [ASSUMPTION] DTC's HR staff hold HR User, not HR Manager, which is why this ask exists.
- [ASSUMPTION] 5 joiners is a useful first sample, not a statistic.
- [ASSUMPTION] An HR contact line can be built from the page's existing `contactWords()` (per UX scan; I did not read it).
- [ASSUMPTION] The Aadhaar warning can sit beside the slice 079 sensitive-type warning (per UX scan; I did not read that file).
- [ASSUMPTION] Page length figures are inferred from CSS and need a phone measurement.
- [ASSUMPTION] All competitor claims are from help pages and search results, 6 Dec 2026, not screenshots.

## Kill criteria

Stop and tell Surbhi if:

- A real HR User on a dev copy **cannot save the prefilled Employee** and fixing it needs a change to DTC's own permission rows - then ask 1 is a bigger, riskier job than this slice.
- The one page measures **longer than about 4 screens** at DTC's real tick list on a phone, and autosave cannot make it feel safe - then fall back to the same cards plus Back buttons and the Still-needed bar.
- Counsel, when she next speaks to them, says a mandatory Aadhaar hard stop is not defensible even with the warning - then option B (it cannot be ticked mandatory).
- The first real joiners say the muted Send bar confuses them more than the old error.
- The permission patch does not read back correctly on any site after release.

## Handoff note (to the UX designer, then security)

Design the page as drawn above and measure on a phone with DTC's real ticks. The security agent should start from the `ignore_permissions=True` user-creation path, the two-table permission patch, and the export/purge split. Do not add auto-link, upload-on-behalf or ask 7 without a new decision from Surbhi.
