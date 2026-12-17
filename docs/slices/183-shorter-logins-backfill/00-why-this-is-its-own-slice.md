# Slice 182 — shorter logins for existing staff (the username backfill)

**Split out of slice 182 on Surbhi's decision, 16 Dec 2026.** Approved as its
own slice. **Not started.**

## What was asked, in her words

> "set the username instead for all the live sites because the email id gets
> too big and also create the user names same as their email id's id part (the
> part before @ symbol)"

Give **existing** users on **every live site** a username equal to the part of
their email address before the `@`, so people have a short login to type.

## Why it is not part of 181

1. **Slice 182 does not need it.** The joiner handover works without it.
2. **Different blast radius.** 181 touches one new person at a time. This
   touches every user on every live tenant: `alvoraa.co`, `dev.alvoraa.co`,
   `minda.alvoraa.co`, `dtc.alvoraa.co`, `champions.alvoraa.co`.
3. **Different go-ahead.** It needs a dry run, a named backup and Surbhi's
   approval **per site** — a one-off script run by hand, **never** a migration
   patch, or it would run on every tenant at the next migrate with nobody
   watching.
4. **It cannot be cleanly undone.** Once people sign in by username, clearing
   usernames locks them out.
5. **No demand evidence yet.** Nobody has measured whether long addresses are
   actually hurting staff. That is worth measuring before a tenant-wide write.

## What is already known, so it is not re-discovered

- `username` is `unique: 1` site-wide, so **collisions are certain**:
  `vikas.garg@dtc.alvoraa.co` and `vikas.garg@gmail.com` both reduce to
  `vikas.garg`. **Recommended:** the oldest account keeps the name; later ones
  are left alone and listed. **Not** a number suffix.
- **The dry run must report four buckets** — would be set, would collide,
  already set, skipped with reasons — and they must add up to the users in
  scope, or stop.
- **Skip:** Administrator and Guest; joiner temporary logins (their local part
  is a hash, so they would get an unreadable username); all-digit local parts
  (login matches email, mobile and username in one query with no ordering, so a
  username that looks like someone's mobile number is ambiguous); generic words
  like `admin`, `info`, `hr`.
- A raw write that hits the unique index **stops the loop partway**; a
  `doc.save()` **silently blanks the username** on a clash. Either way, re-count
  after the run.
- A raw write leaves **no Version row**, so the dry-run list is the only audit
  trail. Keep it outside the repository.
- `allow_login_using_user_name` is a **site-wide** switch per tenant, turned on
  by a person, with the value read back afterwards.
- **Order:** local → a throwaway copy → `dev.alvoraa.co` → smallest live
  tenants one at a time → Grace → DTC last, a working day apart.

## The one link back to 181

Slice 182's handover only works where `allow_login_using_user_name` is on, and
that is a per-tenant switch. **181 does not depend on this backfill**, but both
share one username namespace, so 182 must not take a name 181 has issued.

## Still to decide before this starts

- Is there real evidence that long addresses hurt staff?
- Are disabled users in or out?
- Which tenant goes first after dev?

## Ticket

**ALV-712** — https://alvoraa.youtrack.cloud/issue/ALV-712
Parent slice: **ALV-711** (slice 182).
