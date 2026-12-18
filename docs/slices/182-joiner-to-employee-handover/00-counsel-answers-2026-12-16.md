# Counsel's answers — slice 182

Received 16 Dec 2026, same day as the questions. Ticket ALV-711.
Questions asked in `00-counsel-questions-2026-12-16.md`.

**Both answers go against us.** Counsel's words are reproduced below without softening.

---

## Answer 1 — the shared starting password is NOT safe enough as planned

> "No, it is not safe enough as planned. Giving every new worker the exact same starting
> password — with no expiry and a lock that fails open — means anyone who learns that one
> password could break into any pending worker's account."

### The smallest fix counsel requires before go-live, as four items

1. **A unique random starting password for each worker.** Not the same one for everyone.
2. **Unused starting passwords expire after 7 days.** HR gets a button to issue a fresh one.
3. **The first-login password screen must FAIL CLOSED** — block access if the check
   errors — **and the global reset setting must be locked** so it cannot switch the check
   off by accident.
4. **A line in Hindi and English asking the worker to delete the WhatsApp message** once
   they have set their own password.

---

## Answer 2 — a message to the wrong number IS a breach, straight away

> "Yes, it counts as a data breach right away — even if the stranger never signs in.
> Sending a worker's name, login ID, workplace app link, and live password to a stranger
> already exposes their personal data and puts their account at risk."

> "Under the DPDP Act, the employer must notify both the affected worker and the Data
> Protection Board once they find out — not wait to see if someone logs in."

### What counsel says to build

A **"Sent to Wrong Number"** button in Alvoraa that:

- cancels the old password at once
- issues a new one
- checks whether anyone signed in before the cancellation
- saves a record for the client's breach report

---

## What this reverses

| Counsel asks for | What it reverses | Whose decision |
|---|---|---|
| A unique password per worker | Surbhi's requirement 2, given by name on 16 Dec: the system sets the password to one shared starting value | **Hers** |
| Unused passwords expire after 7 days | Surbhi's decision of 16 Dec: "No, leave it working" — an unused login never expires | **Hers** |
| The password screen fails CLOSED | The deliberate fail-open design of slice 072 / ALV-242. `auth.py` says so in its own docstring. Fail-open exists so a broken check cannot lock a whole workforce out | Engineering, with her to accept the risk |
| The global reset setting is locked | Nothing. This closes the silent switch-off at `auth.py:121-129`. Already an accepted build item | Nobody — it is in |
| A "delete this message" line, Hindi and English | Nothing. It is an addition to the message | Nobody — it is in |
| A "Sent to Wrong Number" button | Nothing. New scope, and it did not exist in the brief | Nobody — counsel requires it |

## One thing that gets SIMPLER

A unique password per worker removes the public-repository problem completely. There is no
shared value left to keep out of the code, so no per-tenant settings key is needed either.
The earlier decision "the starting password is never a value in the code" stops being a
constraint and becomes a non-issue.

It also weakens the reason for six digits in the login id. Six digits were chosen because
the password was shared, which made the suffix the only secret. With a unique password per
person the suffix carries much less weight. Six digits stay unless Surbhi says otherwise —
there is no reason to undo a decision just because its original reason got smaller.

---

## Surbhi's answers, 16 Dec 2026 — she took BOTH of counsel's fixes

### 1. A unique random password for each worker. YES.

Reverses her own requirement 2 of this morning. HR copies it off the screen either way, so
HR's work does not change.

**What this closes, with nothing left to decide:**

- The constraint "the starting password is never a value in the code" **disappears**.
  There is no shared value to protect, so nothing needs keeping out of the public
  repository.
- **No per-tenant settings key is needed.** This also sidesteps what the analyst found:
  Frappe puts global defaults into every signed-in browser's page data (`boot.py:51`,
  `defaults.py:105-118`), `get_cover_settings` shows every key to any HR Manager
  (`settings.py:448-458`), and guarded keys write their old and new values into Version
  rows (`settings.py:689`, `:713-718`). A shared password in a settings key would have been
  handed to every signed-in browser on the tenant. It is now moot.
- Spec item **D-A is closed**. Spec sections 0.2, 0.3 and US-5 fall away.
  "Show login message" becomes "issue a fresh password".

### 2. Unused starting passwords expire after 7 days. YES.

Reverses her decision of this morning, "No, leave it working". HR gets a button to issue a
fresh one. The cost she accepted: a joiner who was away for two weeks has to go back to HR.

Spec item **D-C is settled**. It adds a fourth state line to HR's form which is **not in
the approved prototype** — the designer must draw it and she must agree it before it is
built.

### 3. Still hers to accept — fail closed, narrowly

Counsel wants the first-sign-in password screen to fail closed. Today it fails open on
purpose (slice 072 / ALV-242) so a broken check cannot lock a whole workforce out.

**Recommended, and in the spec as AC-126 to AC-128:** fail closed ONLY for accounts still
on an issued starting password; keep failing open for everyone else. A broken check can
then block newly promoted joiners and nobody else.

### Six digits stay

The suffix was made six digits because the password was shared, which made the suffix the
only secret. With a unique password per person that reason shrinks. Six stays: there is no
reason to undo a decision because its original reason got smaller, and it costs two
characters.

---

## The password value has been scrubbed from this folder

16 Dec 2026. Three files held it as plain text — `00-requirements-as-given.md`,
`01-product-brief.md` and `01a-ux-opportunities.md`, 18 occurrences in total. The folder
was untracked and NOT git-ignored, and the repository is public, so a `git add` of the
folder would have published it.

- All 18 replaced. A grep of the whole worktree now returns nothing.
- **It was never committed.** `git log --all -S` finds it in no commit on any branch.
- **The published prototype never contained it** — grep count 0.
- Two throwaway test scripts in the scratchpad held it and have been deleted.

---

## Design gate, v2 — approved 16 Dec 2026

Surbhi said "go ahead as drawn". **All five of the designer's own decisions were approved
with it**, not just the three items she asked for. Published at
https://claude.ai/artifact/9s7P8oDcMgMm9q1wdAZgFw (v1 stays at its own link).

Approved as drawn:

1. **Sent to wrong number** — a quiet right-aligned second row at the bottom of the state
   box, on its own line. Confirm built into the page, opening "Sent to the wrong number?
   It happens. Telling us straight away is the right thing to do." Four bullets for the
   effects. Buttons **Go back** and **Stop the old password**, focus on Go back, no typed
   word. After the press: what was found FIRST — and never "nobody signed in" when the
   check could not be read — then what the company must do, then the record note, then the
   new message.
2. **The fourth state line** — "The starting password expired on 23 Dec… Issue a new one",
   **amber not grey**, with a right-aligned button. Her original three lines unchanged.
3. **OQ-1 closed: build the button.** Drawn the same on the form and in the dialog.
4. **"Show login message" is renamed "Issue a new password."** With a unique password per
   person and no stored copy, "show" would be false. The designer's guard against misuse
   is approved too: the box points HR to *Sent to wrong number*, so the routine button is
   not used to bury a mistake.
5. **Sent to wrong number also appears on the expired line**, wider than AC-114, because
   the message already left with the person's name, login and link.
6. **No permanent "sent to wrong number" mark** is left on the form afterwards.

### Still open after this gate — neither blocks the build

- **V2-5: two sentences need counsel's confirmation.** "Your company makes this report,
  not Alvora" and "the report counts from when you found out". Also whether the CERT-In
  clock needs a line (OQ-8). Queued below as counsel question 3. They are on screen in the
  prototype she just approved, so if counsel corrects them the wording changes, not the
  design.
- **V2-6: the Hindi is still a draft.** Two new lines in v2. Her standing rule: nothing in
  Hindi reaches a real person until she has read it. This gates the RELEASE, not the build.

---

# Counsel question 3 — queued, not yet sent

Two sentences are on screen for HR after they report a message sent to a wrong number.
Please confirm or correct both:

1. **"Tell the Data Protection Board. Your company makes this report, not Alvora."**
   We believe the employer is the data fiduciary and makes the report. Alvora is the
   processor. Is that right as written, and is it right to tell HR so on screen?

2. **"Write down when you found out. The report counts from then, not from when you
   pressed the button."** We believe the clock runs from discovery. Confirm.

3. **Does the CERT-In six-hour clock also apply here, and should the screen say so?**
   If it does, HR is being told about one deadline while a shorter one is running.

---

## Two things closed, so no later agent re-raises them

### R8 is NOT open. She said it directly, not by approving a drawing.

The spec's revision note says D-B (a unique random password per worker) and D-C (the
7-day expiry) were "treated as accepted" because prototype v2 draws them, and asks for a
one-line confirmation. **That confirmation already exists and is stronger than an
inference from the drawing.** She was asked both as direct questions on 16 Dec 2026, before
v2 was drawn, and answered:

- "Own random password each" — her words, chosen over keeping the shared value.
- "Expire after 7 days" — her words, chosen over her own earlier "never expire".

Both are recorded above under "Surbhi's answers, 16 Dec 2026 — she took BOTH of counsel's
fixes". **D-B and D-C are settled. D-A is moot.** The withdrawals the spec lists — US-5,
AC-32, AC-33, AC-37, AC-49, AC-116 — stand.

### V2-7 settled: the latest issue date

After a wrong-number press, the grey "login not used yet" line shows **the date of the
latest issue row**, not the original handover date. The designer's recommendation, taken.
A stale handover date would tell HR the message went out on a day it did not, which is the
one fact that matters when a breach report is being written from this screen.
Not referred to her — it is a display detail with one defensible answer.

### The password scrub is verified, after the final edits

The spec report says the value is still in three files. **It is not.** Re-checked today,
after every edit:

- `grep -rc` across the whole worktree, `.git` excluded: no hit anywhere.
- The three named files — `00-requirements-as-given.md`, `01a-ux-opportunities.md`,
  `01-product-brief.md` — return 0 each.
- `git log --all -S`: still in no commit on any branch.
- The spec's only example is the fake placeholder.

The spec report was written from a read taken before the scrub.

---

## Strategy gate — her four answers, 17 Dec 2026

### 1. Account type: the SAME SHAPE AS EXISTING STAFF

**System User with the Employee role.** Not the "Employee Self Service" user type.

Her requirement of 16 Dec asked for "a permission of Employee, and Employee Self Service".
Those are not a pair in Frappe, and the facts put to her were:

- The "Employee Self Service" **user type** carries exactly one role, also called
  "Employee Self Service" — read in `hrms/setup.py` around line 640. Not "Employee".
- Counted on local `test_site`: **all 114 accounts holding the "Employee" role are System
  Users.** Zero accounts use the Employee Self Service type, and zero hold its role. The
  type exists on the site and has never been used.
- Seven doctype permission files in our own apps name the role "Employee", so those
  screens expect it.

**What this changes in the strategy:** step 3 of the promotion sets `user_type` to
**"System User"**, and the role granted is **"Employee"**. The architecture diagram and
the step table both say "Employee Self Service" and must be corrected. The permission
bypass is still needed — `user_type` is permlevel 1 either way.

**One consequence to state plainly, not checked on any live tenant:** Frappe's own usage
count counts System Users only. Every promoted joiner now adds to that count. Every
existing employee login on this bench is already a System User, so this matches what the
tenants already carry rather than adding a new class of account.

### 2. The sign-in check LETS PEOPLE THROUGH on an error

DevOps' position, taken. Frappe's `run_trigger` has no try/except, so an unhandled error
in a login hook blocks **every** sign-in on the tenant. The lookup sits in a `try` that
fails open. She accepted that trade knowing it is a hole: the forced password change still
confines a new joiner if the lookup fails.

### 3. An erased row KEEPS its link, and the first name comes from the Employee

Item A3, taken. After the nightly clean-up, HR can still issue a new password and can
still see whose login it is. **This changes AC-60.**

### 4. The sign-in page gets ONE SENTENCE about an expired password

Item A5, taken. **This is a change to a screen outside the approved prototype v2**, so it
is recorded here as her explicit yes under the prototype-parity rule.

DevOps corrected the engineer's reason for it: a refusal in `on_login` comes after the
password has already been counted as a success, so a worker who retypes an expired
password is **not** at risk of a lockout. The sentence saves a phone call to HR. That is
the whole benefit, and she approved it on that basis.

### Carried as defaults, not put to her — each has one defensible answer

- **A4**: the two credential buttons need WRITE on the row, not read.
- **A7**: 7 days is a fixed constant, not a setting.
- **A8**: the password keeps its three-words-plus-two-digits shape (about 88 million
  combinations).
- **A9**: when the username switch is off, the joiner account stays open until retention.
- **Rollback**: the guard and the promotion ship in ONE push, and we roll forward, never
  back. DevOps found that going back to an older image restores the job that deletes
  promoted logins. Setting `legal_hold` on promoted rows is the emergency brake if a
  rollback is ever forced — that is a data change and would need her word at the time.
- **The release checks**: DevOps' three-stage table replaces the engineer's single count.
  The engineer's "enabled" filter was wrong, because the guard keys on the Employee link
  alone, so disabled leavers are protected too.

---

# Counsel's answer to question 3 — received 17 Dec 2026

Sent and answered the same day. **Both sentences on the screen are confirmed. One thing
is missing and must be added.**

## Confirmed as written

1. **Who reports.** Under the DPDP Act the employer — the Data Fiduciary — notifies the
   Data Protection Board and the affected employee. **Not Alvora.** The screen may say so.
2. **When the clock starts.** It starts when HR **discovers** the mistake, not when they
   press the button. Counsel names the DPDP window as **72 hours**. Our screen never
   mentioned a figure; it only said the clock runs from discovery. That is right, and the
   figure is now on record.

## What must be ADDED — the CERT-In six-hour rule

Counsel's reasoning, in their own terms: accidental disclosure of live login credentials
can count as a reportable data breach or unauthorised access, **especially if someone
signed in before the password was cancelled**. So the screen must tell HR to check with
their IT or legal lead **right away**.

**The danger counsel names is exactly the one we asked about:** without this line, HR
calmly follows the 72-hour window and misses the six-hour one.

Note how this couples to a screen we have already built: the wrong-number result screen
**already reads the sign-in evidence before cancelling** and shows it first, including the
"a sign-in was recorded before you pressed this" variant. That variant is precisely the
case counsel says makes the six-hour rule bite. So the warning is most urgent on the exact
screen state that already exists.

## What this changes

- **A new line on the wrong-number result screen.** It sits with the "what your company
  needs to do now" list.
- **Prototype v2 does not show it.** Surbhi's prototype-parity rule applies, so the
  wording goes to her before it ships.
- It does NOT change the mechanism: evidence is still read before cancelling, one record
  is still written, and the notification letters are still out of scope.

## Still true, and worth keeping in view

The screen now carries two different deadlines from two different laws. Plain language
matters more here than anywhere else in the slice: HR reads it once, in a panic, having
just made a mistake.

## The CERT-In warning line — wording APPROVED by Surbhi, 17 Dec 2026

She approved it as drafted. **This is her explicit yes for a change outside approved
prototype v2**, under the prototype-parity rule. Build this text exactly:

> **Tell your IT or legal contact now — before you leave this screen.**
> Two different laws can apply when a password goes astray. One of them can allow as
> little as **six hours** from the moment you found out. The notice to the worker and to
> the Board allows longer. Your IT or legal contact decides which applies to you. Do not
> wait to find out.

Three deliberate choices in it, all put to her and all approved:

1. **It names six hours.** Vaguer wording would be legally safer and useless in a panic.
   The whole point of the line is that HR must not calmly take the longer route.
2. **It does NOT name 72 hours.** A comfortable number beside an uncomfortable one invites
   HR to read the comfortable one. "Allows longer" is honest without being an invitation.
3. **It avoids "CERT-In", "Data Fiduciary" and "unauthorised access".** HR reads this once,
   having just made a mistake. An acronym gives them nothing they can act on.

English only. This is an HR screen in Desk; the Hindi requirement covers the worker's
WhatsApp message, not this.

It sits in the "what your company needs to do now" list, shown in EVERY state of the
wrong-number result screen, with extra prominence in the state where a sign-in was
recorded before the press — that is the case counsel says makes the six-hour rule bite.

## The breach button is NOT gated by the feature switch — her decision, 17 Dec 2026

The engineer built "Sent to wrong number" behind `require_form_on()`, the same switch that
gates the rest of the joiner feature, and flagged it as probably wrong rather than change
it unasked.

**Surbhi took the recommendation: remove that gate from the breach button only.**

The reason, in one line: **the obligation outlives the feature.** If a tenant switches
pre-onboarding off, every login the feature already handed out still exists, and counsel's
ruling of 17 Dec still applies to every one of them — a message to a wrong number is a
reportable breach from the moment it is discovered. A switched-off feature must not be able
to stop HR reporting one.

Scope of the change: the gate comes off **"Sent to wrong number" alone**. Every other
guard on that endpoint stays exactly as built — HR role, write permission on the row,
company scope, the rate limit, POST only, and the row lock. "Issue a new password" keeps
its `require_form_on()` gate, because that one hands out a new credential rather than
containing a leaked one.

It needs its own test, and the test must fail first: with the feature switched off, the
breach button still works and "Issue a new password" still refuses.

---

## Review-round decisions — her two answers, 17 Dec 2026

### 1. The joiner form banner now tells the truth. New wording APPROVED.

The architect found that the form's blue banner says "It will not fill in the joining
date" while this slice fills it with today. **The spec contradicted itself** — AC-1
prefills the date and AC-6 deliberately keeps the banner unchanged — and nobody had put it
to her. Prototype v2 draws the old banner, so this is a change outside the approved
prototype with her explicit yes.

Build exactly this:

> The joining date is filled in with today's date. Change it to their real first working
> day — a date in the past marks them absent for every day since.

Why it earns its keep: this is the field that triggers the absence backfill. The Employee
form already says almost exactly this under the field itself, but that explanation hangs on
a 600 ms timer and may not appear at all on a slow form, so the banner is the only
reliable warning. Removing it was offered and she did not take it.

Also fix, in the same change: the module docstring saying "NO date of any kind" is now
false, and spec AC-6 must be corrected so no later reviewer restores the old banner.

### 2. The 2.0 second link press is ACCEPTED, in writing.

AC-101 set a 500 ms budget. Measured by the test engineer: **median 2.0 s over 7 runs,
range 1.94 to 2.47 s.** The password hash is only 24 ms. "Issue a new password" is about
160 ms and inside budget.

**The cause is not our code.** The architect traced it at source: ERPNext's
`Employee.on_update` does `update_nsm_model`, a **global** `frappe.clear_cache()`, a full
`update_user` User save, two User Permission inserts and `update_user_status`.

**Why we are not working around it.** A raw `user_id` write would skip ERPNext's User
Permission rows — and those rows are the promoted account's entire row scope. Making the
press faster would remove the thing that stops a new employee reading other people's
records. The architect recommended accepting it; so did DevOps.

**Her acceptance is recorded here as the written acceptance AC-101 requires.** It is once
per hire, and HR already pays this cost on any Employee save.

**The one condition DevOps attached:** take one measurement on dev after the push, and the
acceptance holds only while dev stays at or under 2.5 s. If dev is slower than that, it
comes back to her.

Noted and NOT taken: she was offered a progress indicator to stop the screen looking frozen
during the 2 seconds, and chose plain acceptance instead. The form JS does freeze the
screen during the call — read in the code, not seen in a browser.

### Also recorded: the impact analysis under-estimated this by more than double

The approved strategy said the press would be "bounded, 400 to 900 ms". It is 2.0 s. The
estimate was wrong, and it was labelled as unmeasured at the time, which is why it was
caught. Worth remembering the next time a timing estimate goes into a strategy.

---

## PM final review decisions — 17 Dec 2026

The product manager's verdict was **NOT READY to push today**, because her three gates are
open and nobody has seen a single Desk screen of this feature. It called the build itself
sound, and "ready with listed gaps" for **dev only** once the gates close.

### 1. One wording addition, APPROVED: save HR's number before you delete

She was offered three and took one.

**Verified before it was put to her:** HR's phone number is inside the same message that
counsel's "delete this message" line tells the worker to delete
(`joiner_login.py:279-281`). Following our own instruction leaves the worker with nobody to
call. One extra line fixes it.

Build it in Hindi and English, in the same block. **The Hindi is a draft until she reads
it**, like every other Hindi line in this slice.

### 2. DECLINED: telling the worker the login expires in 7 days

Offered and not taken. **Recorded so nobody re-proposes it**, and so the consequence is on
the record rather than discovered later:

- The message sets a 7-day clock (`joiner_login.py:211-212`) and **never mentions it**.
  Checked: the expiry appears nowhere in `_the_message`.
- A worker who puts the message aside for a week finds the login simply stopped, with no
  warning they were ever given.
- The screen they then meet says "Ask HR" and names nobody — see item 3.

### 3. DECLINED: putting HR's number on the expired-password screen

Offered and not taken. It would have been a change outside approved prototype v2. So a
worker whose starting password expired sees "Ask HR" with no name and no number, in English
only (`auth.py:985`, `alvoraa-login.html:623`), on what may be their first day.

**Items 2 and 3 compound.** A worker is not warned about the clock, and when it runs out is
told to ask a person they cannot identify. Her decision, recorded, not re-proposed.

### 4. The joining-date banner warns about BOTH directions. APPROVED.

This revises the wording she approved earlier the same day. Build exactly:

> The joining date is filled in with today's date. Change it to their real first working
> day, earlier or later — any day before their real start marks them absent for every day
> since.

Why: the earlier wording warned only about a date in the past. HR preparing a joiner ten
days before their first day would leave today's date in place, and the person is then marked
absent for those ten days — which is the same absence-backfill mechanism, reached from the
other side. That case is reasoned, not observed; the past-date case is the one that has
actually bitten DTC before.

### 5. A forgotten password: write the HR how-to, NO new code. APPROVED.

**Verified:** "Issue a new password" refuses once the person has chosen their own
(`joiner_login.py:509-515` reads `last_password_reset_date`), and these tenants cannot send
email at all, so Frappe's own forgot-password route is dead here.

A System Manager **can** already reset a password by hand in Desk. The gap was never the
code — it was that nobody wrote that down. So AC-99, the HR how-to, now has to carry it.

**Explicitly rejected:** letting HR reissue a password after the worker has chosen one. It
would let HR silently take over any employee's account, which is the thing counsel worried
about. Do not build it.

### Her wording change, 17 Dec 2026 — the help line

She read the Hindi in a phone mock-up and changed one line. "कुछ अटके तो फ़ोन करें" reads
too casual for a factory or a store floor.

| | |
|---|---|
| Was | कुछ अटके तो फ़ोन करें: {HR name, number} |
| Now | किसी भी सहायता के लिए फ़ोन करें: {HR name, number} |

She gave the Hindi only. **I changed the English line beside it to match** — "If you get
stuck, call:" became "For any help, call:" — because the two lines are a pair and one of
them casual undoes the point. That part was my judgement, not her instruction, so it was
put to her: **she confirmed it on 17 Dec 2026. The English line stands. Settled, not
open.**

Pinned by `test_the_help_line_is_the_wording_surbhi_gave`, which also asserts the old
words are gone, so nobody drifts it back. Carried through `01`, `01a`, `01b` and AC-51
in `02`.

**The other five new Hindi lines she left as drafted.**

### Still open after this review

- Her three gates: **the Hindi**, a browser trace of every screen, the migrate rehearsal.
- Her condition on the 2.0 s press: one measurement on dev, at or under 2.5 s.
- **A9 was never put to her as a question** — with the username switch off, the joiner's
  temporary account stays open until retention. The PM says it out loud; she has not ruled.
- **R6's "do it today" sentence** is new wording with no recorded yes from her.
- **X-2, unchecked:** a promoted joiner counts as a System User in Frappe's usage count
  (`usage.py:106`). Whether any plan or seat cap follows from that is unknown.
- **U-1, unchecked:** on a shared family phone, "keep Alvora on your phone" puts the
  worker's payslips in front of the family.
- **P-2, accepted not policed:** HR can hide a wrong-number mistake by pressing the routine
  "Issue a new password", which kills the old password but writes no breach record.
- No tests for the leaver case (AC-20) or the company-transfer case (AC-82).
