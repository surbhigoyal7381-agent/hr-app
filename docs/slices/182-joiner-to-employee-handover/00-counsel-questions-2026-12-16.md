# Two questions for counsel — slice 182, joiner handover

Raised 16 Dec 2026 on Surbhi's instruction ("ask counsel now, in parallel").
Ticket: ALV-711. The build carries on while these are open. **The answers must be in
before any live tenant is switched on.**

---

## What we are planning to do

When HR finishes making a new employee's record, the system will:

1. Turn the person's temporary login into a real employee login.
2. Set their password to a **starting value that is the same for everyone**, and force
   them to change it the first time they sign in. They cannot use the app until they do.
3. Give them a short login id made from their name plus six random digits.
4. Produce a message, in Hindi and English, that **HR copies and sends by WhatsApp**,
   carrying the login id, the starting password and the address of the app.

The message goes by WhatsApp because these tenants cannot send email at all — the login
domain has no mailbox, so a password can never be emailed to these accounts.

The people affected are factory, retail and security staff. Many have a shared or family
phone.

---

## Question 1 — is a shared starting password, handed over on WhatsApp, a reasonable
## security safeguard under the DPDP Act?

Section 8(5) of the DPDP Act requires a data fiduciary to take reasonable security
safeguards to prevent a personal data breach.

What we think helps our position, and we would like confirmed or corrected:

- **The person cannot use the app until they choose their own password.** Being precise,
  because it matters: the starting password does not stop working after one use. They can
  sign in with it as often as they like. What happens is that every page sends them
  straight to the change-password screen until they have set their own. So the starting
  value gets them to one screen and no further.
- Two honest limits on that lock, which we are telling you rather than letting you
  assume otherwise:
  - **It fails open.** It is built so that if the check itself errors, the person is let
    through rather than shut out. That was deliberate — the alternative is locking a whole
    workforce out of the app — but it means the lock is not absolute.
  - **It can be switched off by accident.** If anyone ticks "Force user to reset password"
    in the system settings, the software stamps today's date onto every account that has
    never changed its password, and the redirect quietly stops for everybody. Nothing looks
    broken. We are building a check to catch this. To be accurate: we have read this
    behaviour in the software's own code and written it down as a known trap. We do not
    know of a case where it has actually happened.
- The login id is not guessable from the name alone — six random digits are added.
- There is no alternative delivery route. Email is impossible on these tenants.

What we think weakens it:

- Every new joiner at a tenant starts on the **same** password until they change it.
- WhatsApp is outside our control. The message sits on HR's phone and on the joiner's
  phone, possibly a shared one, until somebody deletes it.
- An unused login never expires, by decision. So a login created today and never used
  stays open on the starting password indefinitely.

**What we need:** is this reasonable as it stands? If not, what is the smallest change
that would make it reasonable — a password unique per person, an expiry on unused logins,
or something else?

---

## Question 2 — if the message goes to the wrong number, is that a reportable breach?

HR types or picks the number. A wrong digit sends the login id, the starting password and
the address of the app to a stranger.

**What we need, in two parts:**

(a) Is a message sent to the wrong number a **personal data breach** that must be
reported — to the Data Protection Board, and to the person — even when there is no
evidence anyone opened it or signed in?

(b) Does a stranger receiving a working login and starting password count as
**unauthorised access to personal data** before any sign-in happens?

The practical difference: whether HR must report a mistyped number at once, or only if
something is seen to happen afterwards. That decides what we build — a "report this"
button and a log, or nothing.

---

## What we are not asking

Whether to use WhatsApp at all. That is settled: email cannot be delivered on these
tenants, so there is no second option to weigh.
