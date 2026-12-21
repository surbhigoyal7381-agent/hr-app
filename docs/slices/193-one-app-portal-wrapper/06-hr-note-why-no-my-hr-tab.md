# Why a person may have no My HR tab, and what each help code means

For HR. One page. Written for slice 193 (the one app). Status: draft for the user's approval. Nothing here has been run on a phone.

## What the worker sees

The app has a bar at the bottom with two tabs: **Check in** and **My HR**. Some people have only Check in. That is not a fault. The app shows My HR only when all of the checks below pass. It never tells the worker which one failed.

## Why a person may have no My HR tab

Check them in this order. The first four are on Desk.

| Reason | Where to look on Desk | What it must be |
|---|---|---|
| My HR is off for the company | HR Settings. The option labelled "Field workers can open My HR from the app without typing a password" (field name `alvoraa_field_app_my_hr`) | Ticked. The on-screen label was read in the code, not yet checked on a screen |
| Her login is an office login | Employee: User ID. Then User: User Type, and the roles | User Type must be "Website User". She must not have HR Manager, HR User or System Manager, and must not be Administrator |
| She is still a joiner, or never chose her own password | User: the joiner role, and "Last Password Reset Date" | No joiner role. Last Password Reset Date filled |
| Her login asks for a second step, or a password change is due | System Settings and the User's security settings | Neither on |
| Her login is disabled, or no login is linked to her Employee | User: Enabled. Employee: User ID | Enabled, and linked |
| Her phone is blocked or not Active, or she is not an Active employee | Alvoraa Field Device list: Status. Employee: Status | Active |
| The phone is too old (code MYHR-PHONE below) | There is no Desk check, on purpose: the app does not record anything about the phone | Ask her for the phone's Android version. Android 8 or newer is needed, and a recent Android System WebView |

Where each of these is shown inside Desk has not been checked for the second-step row. Confirm it once before you hand this note out.

## What each help code means

A code appears on a screen only when the worker should tell HR. Ask her to read it out.

| Code on the screen | What the screen says | What it means | What HR does |
|---|---|---|---|
| MYHR-OPEN | "My HR could not open" | The app could not get a ticket or open the page. Usually no internet, or the office server did not answer | Ask her to check her internet and tap Try again. If it still fails, tell the engineer the time and the code |
| MYHR-WAIT | "Too many tries" | She asked for My HR too many times in a short while. The app says how long to wait | Nothing to fix. Check in still works. Ask her to wait, then tap Try again |
| PORTAL-NOSIGNIN | "My HR could not sign you in" | The office refused the sign-in. The screen names no reason, on purpose | Use the table above, top to bottom, on her login |
| MYHR-PHONE | "My HR is not available on this phone" | The phone's software cannot keep her pay apart from the app, so the app refuses to open My HR. Check in works as normal | Nothing in the app fixes it. She may update Android System WebView from the Play Store, or use the browser |
| MYHR-FILE | "We could not download this file" | A payslip file did not come down or did not look like a payslip | Ask her to tap Download PDF again. If it repeats, tell the engineer the time and the code |
| MYHR-SAVE | "Saving this file is not available in the app yet" | Files made inside the page (My documents, the attendance export) cannot be saved from the app in this pilot. These words are **not yet agreed by the user** | Send her a copy another way |

## What switching My HR off does, and does not do

**Switching the My HR option off stops new openings within about a minute. It does not end an hour that has already started.** A worker who opened My HR before you switched it off can keep using it until her hour ends, or until she signs out in Settings. To end it sooner, disable her login or ask her to sign out of My HR in Settings. (Decision O-5, option A.)

## What the worker is told

- The hour starts when My HR first opens, and lasts 60 minutes. A closed and reopened app asks for her fingerprint or phone PIN again.
- When the hour ends, the screen says "My HR is locked". It does not say why. Anything she had typed and not sent is gone.
- "Sign out of My HR" is in Settings. It locks My HR on this phone and closes the page. Check in is not affected.
- A payslip she opens in her phone's PDF app may stay in that app. The app cannot delete it from there. The words for this are a draft until counsel answers (C-2).
