# Counsel question — automatic attendance by location (slice 184)

Drafted 17 Dec 2026 for Surbhi to send. Not sent by Claude.
Surbhi's decision the same day: pursue option (a) — reverse the current
"not tracked" position — and make it a per-Company setting.

---

Subject: Employee location tracking for automatic attendance — may we, and how?

Dear [Counsel],

We are considering a change to our HR product and would like your view before we
build anything. We have deliberately not started.

## What we do today

Our Android app records an employee's location **only at the single moment they
press Check In or Check Out**. Nothing is captured in between. The app asks only
for "while using the app" location permission, and the phone is never even given
the workplace coordinates — the check that the punch was made near the workplace
happens on our server.

We tell employees this in the app, in these words:

> "Nothing between punches. You are not tracked while you work."

## What we are considering

Automatic attendance. The phone would hold the site boundary and monitor the
employee's position **continuously in the background** — including when the app
is closed and the screen is off — so that:

- arriving at the workplace signs them **in** automatically;
- leaving signs them **out** automatically.

This requires Android's "Allow all the time" location permission.

It would be a **per-company setting**: each client company decides whether to
switch it on for its own staff. We would not switch it on for anyone by default.

## Why we want it

Our client's frontline staff frequently forget to scan in at the start of a
shift. Under the attendance rules, a day with a missing scan is held and unpaid
until someone corrects it by hand. At one client this is currently hundreds of
days a month affecting over a hundred people. Automatic attendance is aimed at
that problem — the intent is that staff are paid correctly, not that they are
watched.

## The population

Mostly retail and frontline staff in India — security guards, housekeeping,
counter staff. Many have limited literacy in English and limited digital
literacy. At one client only 6 of roughly 500 staff have any email address on
record. So the manner in which any notice or consent is given matters.

## Our questions

1. **Lawfulness.** May an employer collect continuous background location from an
   employee's personal phone during working hours under the DPDP Act? On what
   basis — consent, or legitimate use? Does it matter whether the phone is the
   employee's own or company-issued?

2. **Consent in an employment relationship.** If consent is the basis, can it be
   freely given where refusing may affect how a person's attendance and pay are
   recorded? What makes consent valid here rather than nominal?

3. **Reversing what we already told staff.** We have told employees in writing
   that they are not tracked while they work. What is required to change that
   position — a fresh notice, fresh consent, a waiting period? Does it differ for
   existing staff versus new joiners?

4. **Opt-out and detriment.** Must an employee be able to refuse? If they refuse,
   is it sufficient that they continue to mark attendance manually as today, with
   no other consequence? Can an employer make it mandatory?

5. **Retention.** Your earlier advice set 30 days for GPS, given in the context of
   delivery drivers' route trails. Does the same period apply to continuous
   location of store and office staff, or should it be shorter? We would prefer to
   keep only the arrival and departure events and discard the raw position points
   as soon as the event is decided — does that change your view?

6. **Minimisation.** If we collect location only during the employee's own shift
   hours and never outside them, does that materially improve our position?

7. **Who is responsible.** Where our client company switches this on for its own
   staff, who is the data fiduciary — the client, or us as the software provider?
   What must our data processing agreement say, and must the client issue its own
   notice and collect its own consent?

8. **Pay consequences.** The automatic sign-out may occasionally fire early — for
   example if the phone loses signal indoors — which would record a shorter day
   and reduce pay. What obligations follow from an automated record affecting
   wages: a right to be told, to see the record, to contest and have it corrected?
   Does this attract any additional requirement because it is automated?

9. **How notice must be given.** Given the literacy levels described above, what
   form must the notice and consent take to be effective — language, format,
   whether it can be in-app only, whether it must be on paper and signed?

10. **Anything else.** Is there any other Indian legal requirement we should be
    aware of for workplace location monitoring — under labour law, state Shops and
    Establishments rules, or otherwise — that we have not asked about?

We would rather design this correctly from the start than retrofit it. If your
view is that it should not be done in this form, we would welcome your sense of
what a compliant version would look like — or whether we should instead solve the
missing-scan problem without background tracking at all.

Many thanks,

Surbhi
