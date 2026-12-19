# Slice 182 — the dev measurement, and Surbhi's decision

**18 December 2026.** This closes the last open condition on the slice: the DevOps
acceptance of the slow link press (`07-devops-inputs.md` line 694,
`05p-pm-final-review.md` §5 item 6).

---

## 1. What was measured

Five presses of **Link and make their login**, twice over, on `ppj.dev.alvoraa.co`,
with made-up joiners created and deleted for the run. Timed around
`joiner_to_employee.link_the_employee` with `time.perf_counter()`.

| | median | worst | load on the box |
|---|---|---|---|
| Local bench | 2.0 s | — | — |
| Dev, first run | **7.9 s** | 11.4 s | about 5 |
| Dev, second run | **9.1 s** | 13.6 s | 8.0 |
| Her limit | **2.5 s** | | |

**The condition failed.** Dev is three to four times over the limit, on both runs.

What is known, and how well:

- **Proven.** Both runs are far over 2.5 s.
- **Proven.** The dev server sits at load 7–8, steady across 1, 5 and 15 minutes. It
  runs production on the same machine. The second run was busier than the first, so
  no reading on a quiet machine exists.
- **Inferred, from the local run.** About 2.0 s of the press is ERPNext's own
  `Employee.on_update`, which we did not write. Password hashing was 24 ms.
- **Not checked.** How the press behaves on a machine that is not also running
  production. That is the number that would separate our code from the shared box.

The ten made-up PPJ records were deleted afterwards; none remain.

## 2. Her decision

Relayed through the "Two levels leave approval" session and then **confirmed by
Surbhi directly, 18 Dec 2026**:

1. **She accepts the slowness for now.** The 2.5 s condition is not met, and the
   slice is not blocked on it.
2. **The speed must be fixed before the username login is switched on for any
   tenant.** That is a condition on the switch-on, not on this slice.
3. **New request: show a loading indicator after the press**, so HR can see it is
   working.

## 3. What the loading indicator fixes

`linkItNow` already passed `freeze: true`, but no `freeze_message` — and so does
every one of the seven `frappe.call`s on this screen, which is why this was never
noticed. Frappe's `frappe.dom.freeze` renders `msg || ""` into
`<p class="lead">`, and its stylesheet draws a grey overlay at 0.8 opacity with
**no spinner**. So HR saw a blank grey screen for the whole 8–13 seconds, with no
way to tell the difference between working and stuck.

The press now carries a message. Surbhi chose the wording and the two languages on
18 Dec 2026:

> जोड़ा जा रहा है। इसमें कुछ सेकंड लग सकते हैं।
> Linking. This can take a few seconds.

Hindi first, then English — the same order as the joiner's own message. This is the
first Hindi in Desk JavaScript; the two portal pages that already carry Hindi
(`field-checkin.html`, `event-form.html`) use their own language switcher, which
does not apply to an overlay that shows both lines at once.

Covered by `test_the_link_press_shows_a_loading_message_in_both_languages`
(`TestTheCodeItself182`). It is a source check, because this is Desk JavaScript with
no DOM test. Proven able to fail: with the message removed it fails on the missing
`freeze_message`, and passes again once restored.

**Not done, and deliberately so:** the other six message-less `freeze: true` calls on
this screen are left alone. They are fast, they predate this slice, and changing them
is not what was asked.

## 4. Confirmed again on 18 Dec 2026, after the diagnosis

The press was profiled (ALV-724). **66% of it is ERPNext's own `Employee.on_update`**,
because `erpnext/setup/doctype/employee/employee.py:174` calls `frappe.clear_cache()` on
every Employee save, so everything after it rebuilds the site cache. Password hashing is
under 1%. Our own press saves the Employee once, guarded, and the User once.

It is not specific to this press: a plain Employee save on the same bench takes a median
of **1,236 ms** when the employee has a login and **601 ms** when they do not. Any HR
edit to any employee wipes the site cache for everyone.

Three options went to Surbhi - accept, move the press to a background job, or treat it
as infrastructure. **She chose: accept it for now.** No code change. The condition from
section 2 is unchanged and still binds: the speed is fixed before
`allow_login_using_user_name` is switched on for any tenant. ALV-724 stays open for it.

**The loading message was confirmed on dev**, not only in code: pressed on a made-up
joiner on `ppj.dev.alvoraa.co` and photographed mid-press, both lines rendering, the
Devanagari intact. The records were deleted afterwards. One observation worth passing on:
Frappe draws that overlay at 0.8 opacity over a light background with no spinner, so the
words are legible but subtle. Making it firmer is a style change nobody has asked for.

## 5. The Hindi is approved — 18 Dec 2026

The 16 Dec decision was that **Surbhi reads every Hindi line herself before it reaches a
real person** (`00-requirements-as-given.md`, "Decision, 16 Dec 2026 — who reviews the
Hindi"). That gate is now closed for this slice.

The joiner's WhatsApp message was rendered from the code itself — not retyped — with
`hr_contact` and `get_fullname` replaced by made-up values, and every Devanagari line was
classified against `www/field-checkin.html` and `www/event-form.html`:

| Group | Count | State |
|---|---|---|
| Full sentences | 5 | **Approved 18 Dec 2026** |
| Short labels and headings | 5 | Shown to her in the same message; no change asked |
| The help line | 1 | Already approved 17 Dec 2026 |
| Phone-install steps (6) and the "खोलें / Open" label (1) | 7 | Word-for-word from the live phone check-in page |
| **Total Devanagari lines in the message** | **18** | |

Her words: *"all five lines are fine, approve them."*

The five approved sentences are pinned by
`TestTheMessage182.test_the_five_hindi_sentences_are_the_wording_surbhi_approved`, the
same way the help line is pinned, so a reword cannot land quietly. The test was broken and
watched to fail before it was kept.

Two things were put to her and she did not ask for a change:

- The long sentence keeps **"Old Password"**, **"New Password"** and **"Confirm New
  Password"** in English on purpose, because that is literally what the Frappe screen
  says. Translating them would stop the words matching the buttons.
- **नमस्ते / Hello &lt;name&gt;** greets in Hindi but prints the name as it is stored, so a
  joiner whose name is stored in English sees a half-and-half line.

## 6. The DTC username switch stays off — 19 Dec 2026

On 18 Dec Surbhi said "switch it on for DTC", meaning `allow_login_using_user_name` in
System Settings on DTC production. **It was never switched on.** Two facts were put to her
before anything was touched:

1. It contradicts her own condition on ALV-724, recorded in section 2 and section 4 of this
   file: the link press is fixed **before** username login is switched on for any tenant.
2. `main` carries **no** username code at all. Checked by reading `joiner_login.py` on
   `main`: zero occurrences of `username`, `allow_login_using_user_name` or `_the_message`.
   So the switch would turn on a stock Frappe feature on production with none of slice 182's
   supporting work behind it — no readable username generated for anyone, no joiner message.

Read-only checks already made on DTC production, for when the switch is eventually
considered (proven, 18 Dec 2026):

| Check | Result |
|---|---|
| `allow_login_using_user_name` | `0` (off) |
| `allow_login_using_mobile_number` | `1` (already on) |
| Enabled users / with a username | 505 / 379 |
| Duplicate usernames | 0 |
| A username equal to another user's login id | 0 |
| A username equal to another user's mobile number | 0 |
| Usernames under 4 characters | 4 (two of 2 chars, two of 3) |
| Disabled users holding a username | 36 |
| Usernames equal to the email local part / different | 296 / 83 |

**Her decision, 19 Dec 2026: leave the switch alone** until slice 182 is on `main` and
ALV-724 is fixed. Do not re-propose it before both are true.
