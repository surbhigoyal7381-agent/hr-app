# HR how-to: the new employee's login (slice 182, ALV-711, AC-99)

For HR Managers and System Managers. English only. Written 17 Dec 2026.
Screen names and button names below were read in the installed Frappe and ERPNext source,
not recalled. Anything not checked is marked **Not checked**.

## 1. What the message is

"Link and make their login" makes a login and gives you one WhatsApp message. The message
holds a **live username and password**. Treat it like a cash envelope.

- Before you press Send in WhatsApp, **look at the name at the top of the chat.** The wrong
  chat is the most likely mistake when you do many hires in one morning.
- Do not paste the message into a ticket, an email or a shared sheet.
- The message stays in your own WhatsApp history. Delete it there when it is sent.
- The worker is told to delete it too. It carries your number at the end, so the worker is
  told to save that number first.
- On a phone someone else uses, the message stays until it is deleted. Ask the worker not to
  install Alvora on a phone another person uses.

## 2. It went to the wrong number

Do this at once. Do not wait for the button to work.

1. **Write down the time you found out.** The reporting clock starts then, not when you press.
2. Open **Desk, then the joiner's form** (type "Alvoraa Joiner Submission" in the search bar,
   open the person). Find the line about the login, press **Sent to wrong number**, then
   **Stop the old password**.
3. Send the new message to the right number. It is shown in the box that opens.
4. **Tell your company's IT or legal contact straight away.** The box says two laws can apply
   and one can allow as little as six hours. They decide which applies. Alvora does not send
   any notice for you.
5. Tell the worker.

The button works even when the "Issue a new password" feature is off.

## 3. A worker forgot the password they chose (AC-99 point 2)

**Why HR cannot fix this from the joiner form.** "Issue a new password" refuses once the
worker has chosen their own password, on purpose: otherwise HR could quietly take over any
employee's account. And these tenants cannot send email, so the "Forgot password" link on the
sign-in page sends nothing. **Do not use the "Reset Password" button under Password on the
User form either**: it sends an email that never arrives.

**A System Manager sets it by hand.** HR Manager cannot (no write on User).

1. Check who is asking. A phone call from a number you already hold for them is enough.
   Never reset on a WhatsApp message alone.
2. Sign in to Desk as a System Manager. Open **Employee** (search bar, type "Employee"), open
   the person, and read the **User ID** field in the **User Details** section. That is their
   account name. It is not their email address, and that is normal.
3. Search "User" in the search bar and open that account. (The `joiner-...@joiner.invalid` shape is inferred from the product review, not read in code. Use whatever the User ID field shows.)
4. On the User form, open the section **Change Password** (it is collapsed, click the title).
5. Type a new password in **Set New Password**. It must pass the site's password rule.
6. Leave **Logout From All Devices After Changing Password** ticked.
7. Press **Save**. Wait for "Saved".
8. Tell the worker the new password by phone, or in a message they can delete. Tell them to
   change it themselves after they sign in.

**Not checked:** whether the worker is asked to choose a new password again at the next
sign-in after a hand reset. Look at the first sign-in with them on the phone.

## 4. Do not tick "Force User to Reset Password" (AC-99 point 3)

In **System Settings**, the field **Force User to Reset Password**. The product refuses the
change from empty or 0 to a number, and says why. If anyone gets round the refusal, Frappe
stamps today's date on every user with no date, the first-sign-in check then thinks every
joiner chose their own password, and the login line on the joiner form lies. Ask your Alvora
administrator.

## 5. "I never signed in", and the line says they did (AC-99 point 8)

Treat it as a possible takeover. Press **Sent to wrong number** on the joiner form (section
2). If that cannot be used, a System Manager sets a new password by hand (section 3), and
you tell your IT or legal contact.

## 6. The username switch (AC-99 point 7)

The login needs **Allow Login using User Name** in **System Settings** to be on. This slice
never turns it on. A System Manager does that, on purpose, tenant by tenant, after the
read-only count and the saved settings that AC-98 asks for, **outside the repository**. If it
is off when you press the link, the link still completes and the box tells you. Switch it on,
then press **Issue a new password** on the joiner form.

**Do it the same day.** If the joiner uploaded no documents, the joining form can be cleared
the same night, and then there is nothing left to press.

## 7. The joining date

The Employee form opens with today's date in **Date of Joining**. Change it to the person's
real first working day, earlier or later. Any day before their real start marks them absent
for every day since, and deleting those rows does not help.

## 8. Undoing a wrong promotion (AC-99 point 6)

**Not written, and not tested.** AC-99 requires the by-hand undo to be run once on the local
bench and read back, and OPS-49 requires it before the first promotion on production. That has
not been done. Until it is, do **not** improvise: do not restore a database backup for one
person (it rolls back everyone's attendance and leave). Ask the engineer. Each promotion
writes one row, "Joiner login handed over", holding the account's old type and roles, so the
undo has what it needs.

## 9. Still open

- The tabletop run of "HR sent it to the wrong number", before a second tenant (PRIV-4).
- The Hindi lines in the message are a draft until Surbhi has read them.
