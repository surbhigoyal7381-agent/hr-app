# Slice 201 — Chrome push for the portal: the source request

Ticket: ALV-764. Started 22 Dec 2026 in Session 3.

## Her words

- "will this enable push notification on the notifications alvoraa send it to this app"
- "does this also enable the push notifications from the chrome browser like other
  applications do. can we include that as well, if that is not covered?"
- "yes, start the slice for Chrome push"

## Scope of this slice

Web push from the portal's own service worker, so an Alvora notice reaches a person in
Chrome (Android phone, desktop, the portal added to the home screen; iPhone only when
installed to the home screen) even when the portal is closed.

## Out of scope (a later slice)

Push inside the Android phone app (`mobile/field-app`). Its My HR page is an Android
WebView, which cannot receive web push. The app needs Firebase Cloud Messaging, a new
permission and a new build.

## Read in the code on dev at 8f986b52 (re-read before relying on it)

- `alvoraa_portal/alvoraa_portal/www/hrms-employee.html` (about line 106) and
  `www/field-checkin.html` (about line 1362) call `serviceWorker.register`.
- A search of `alvoraa_portal/alvoraa_portal/public` and `www` found no `PushManager`,
  no `Notification.requestPermission`, no `push` listener and no `showNotification`.
- The phone app has no Firebase library and no `google-services.json`.

## Not checked yet

- Which service worker file is registered, and its scope.
- What in-portal notices exist today and where the server creates them (the bell,
  "Pending for you", announcements ALV-240, shift reminders ALV-161).
- Whether Frappe's own features (Notification Log, Push Notification Settings and its
  relay) already cover part of this. Frappe-first: check before proposing new code.
- Whether the Content-Security-Policy and nginx config allow a push subscription.

## Facts that constrain the design

- Email is muted on production, so push may be the only channel outside the portal.
- Tenant login domains such as dtc.alvoraa.co have no mailbox.
- Phones are sometimes shared between workers.
- Every user's language is "en" today.

## Open questions for her at the brief gate

1. Which events send a push, and which never do.
2. What may show on a locked screen. Pay figures and leave reasons should not.
3. Opt-in per person with a way to turn it off; a per-company switch, off by default.
4. A shared phone or browser: who gets the push after another person signs in, and
   what happens at sign-out.
5. Who holds the web push key pair, and where it is stored.
6. Pilot on dev.alvoraa.co first, then which tenants.

Local build only. No push to dev, no tenant change and no key creation without her word.

## Priorities review

No review file exists in `docs/product/priorities/` in the shared checkout, so this idea
has no rank. It does not block the slice.
