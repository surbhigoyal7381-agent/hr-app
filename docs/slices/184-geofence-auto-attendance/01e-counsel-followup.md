# Counsel follow-up, 18 Dec 2026 — six questions

Drafted for Surbhi to send as a reply on the same thread. **Not sent by Claude.**
Supersedes the 17 Dec draft, which covered only questions 1 to 3.

---

Dear [Counsel],

Thank you — that is clear, and we are building to it. Your distinction between a
boundary check and location tracking is exactly our intent, and we have put it in
those words into both the client setting and the employee notice. The screens now
say "Boundary Check" and never "tracking".

Six follow-ups. Where you do not reply, we will apply the fail-closed position
noted under each, so nothing waits on you to go wrong.

## 1. The window is wider than "the shift", and we have decided to keep it wide

You approved a geofence limited to the shift window. Our system has never used the
bare shift times, so we want you approving the real number rather than the one the
words suggest.

Our shifts let a person punch **before** the shift starts and well **after** it
ends, because staff arrive early and work overtime. On one client's shift that is
**4 hours before** the start and **8.5 hours after** the end — a 10-hour shift
sitting inside a roughly 22.5-hour permitted window.

We considered narrowing the boundary check to one hour either side. We have decided
against it, for a practical reason: if the phone watched a **narrower** window than
the one that already accepts a punch, there would be days where a punch would have
counted but the phone was not looking. The wide window keeps the phone and the
attendance machine in step, and it works in the employee's favour — it is what
stops him losing a day.

Two things reduce what actually happens, as against that ceiling:

- The check **stops for the rest of the day as soon as the phone reports that he
  left.** On a normal 10:30 am to 8:30 pm day the watch really ends about 8:35 pm,
  not 5:00 am.
- Nothing is recorded between the two moments. The phone sends one word and a time.

Rather than ask you to rule on a number in the abstract, here is the exact wording
the employee will read on the screen where he chooses:

> **What your phone does**
> It checks one thing: are you inside the workplace boundary?
>
> **Why the hours are so wide — this is for you**
> Today it can check from 6:30 am to 5:00 am. That is on purpose, so you never lose
> a day. Reach work early and your phone still marks you in. Work late and it still
> counts. It is the same stretch of hours the attendance machine already accepts.
>
> **It stops as soon as you leave**
> Once your phone says you left, it stops checking for the rest of the day.
>
> **If anything goes wrong**
> A flat battery, no signal, or you stepped out and came back: ask HR to fix the
> day. It works the same as it always has.

**Question:** may the boundary check run for that full punch window, explained in
those words? If a ceiling of this width cannot be defended however it is explained,
please say so plainly and we will narrow it.

**If you do not reply:** we hold at the rostered shift plus 60 minutes either side.

## 1b. One change since you saw that wording

You approved the wide window having seen the screen text above, so we should tell you we
have since **moved two of those blocks off the screen and into the in-person briefing**: the
explanation of why the hours are wide, and what to do if the phone cannot report.

The reason is practical, not legal. With every required line added, the consent screen ran to
about two screenfuls on a small phone. A consent screen that a housekeeping worker will not
read to the end is not consent, however complete it is. The briefing you require is where
understanding actually happens, so that is where those two explanations now live, in both
languages, with the briefer told to stop and invite questions.

**What stays on the screen** is what a worker must read before choosing: what the phone
checks and what it does not, that nothing outside work is seen or saved, that it **stops as
soon as they leave**, that saying no costs nothing, and the hours themselves.

We read your approval as resting on the **substance** — a local boundary check that stores no
coordinates and stops on Exited — rather than on where the explanation is printed. Please
tell us if that is wrong and the explanation must appear on the screen itself.

## 2. Existing staff and new joiners

Your answer sets out the notice, the in-person briefing and the signed or
thumb-printed acknowledgment.

**Questions:** does that apply identically to **new joiners**, or may a new joiner's
acknowledgment be taken as part of the normal joining paperwork? And if an existing
employee declines, **may we ask again later**, or is a refusal final until they
raise it themselves?

**If you do not reply:** a refusal is final, nobody is asked twice, and joiners go
through the same separate briefing as everyone else.

## 3. One honest trade we want on the record

Keeping the check on the phone, as you advise, means our server no longer verifies
where the person was — it receives "entered" or "exited" and must accept it. Today,
by contrast, our server checks a manual punch against the workplace coordinates,
which is why it receives coordinates at all.

So the privacy-respecting design is also the **less verifiable** one. A modified
build of our own app could in principle send a false arrival, and the server could
not tell.

We think that is acceptable because the automatic mark **never affects pay on its
own** — a person always reviews it, the employee can contest it, and a real
sign-out still has to exist. The phone also flags when it detects a mock location,
and that flag is shown to HR.

**Question:** is that reasoning sound, and is anything further needed to defend an
automated record that a human then acts on?

**If you do not reply:** we do not switch the feature on for any client.

## 4. How long may a departure note be kept?

A "departure note" is the record that the phone thought somebody left at a given
time. It is **provisional**. Where the employee or HR confirms it, the time becomes
an ordinary attendance record and follows the 5-year rule you have already given us.

Our question is about the notes that were **never acted on** — the phone noticed a
departure, nobody confirmed it, and the day was settled some other way.

**Question:** how long may such a note be kept? It is evidence that could matter in
a wage dispute, but it is also a record of a movement that was never established as
fact.

**If you do not reply:** we keep it for the same 5 years as the attendance record it
sits beside, and build no purge for it.

## 5. Does the zero-coordinate rule reach backwards?

Your instruction is that the new feature discards raw coordinates immediately.

Separately, our clients' staff **already** press a check-in button in the app and on
the web portal, and for those punches we have always stored the latitude and
longitude, because the server checks them against the workplace. On one client's
system that is tens of thousands of rows, covering 91 distinct positions from the
app and 55 from the portal. All of it was disclosed in the notice people agreed to,
and the coordinate has a live purpose: proving somebody was at their workplace on a
day they are paid for.

**Question:** does the principle behind your zero-coordinate instruction reach
**backwards** to that stored data? We see three options and would value your view:

- **A — keep them.** The punch was pressed by the person, it was disclosed, and the
  coordinate still serves its purpose.
- **B — blank them after a short window.** Keep latitude, longitude and the map copy
  only while a day can still be disputed, then clear them, keeping the time. This is
  the option we would choose if retention is owed.
- **C — blank them now.** We have rejected this: it destroys the evidence that
  settles a disputed day, and nobody has asked for it.

We would also like to know whether this is **our** decision or each client's, since
they are the controller and we are the processor.

**If you do not reply:** option A, unchanged, and we record it as an open item in our
security questionnaire answers.

## 6. May we hold a scan of the signed sheet?

You require a signed or thumb-printed acknowledgment. Our product will refuse to
switch the feature on until the employer records that those sheets exist.

**Question:** may our system hold a **scan or photograph** of a signed or
thumb-printed sheet, or should it hold only a reference — a batch number, a count and
a date — with the paper staying with the employer? A thumbprint image is biometric
data, which is why we ask rather than assume.

**If you do not reply:** we hold a reference only, never an image, and the employer
keeps the paper.

Many thanks,

Surbhi
