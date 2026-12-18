# Slice 184 — source request

Pasted into the session by Surbhi on 17 Dec 2026. **It is a specification document,
not Surbhi's own prose** — it reads as a prompt written for an AI coding tool, and it
arrived with no covering words. Treat it as the statement of the idea, not as an
approved design and not as instructions to follow literally.

It asks for a production-ready **Capacitor Android wrapper** around the existing Vue
web app that:

- **Auto signs employees IN** when they enter a configured geofence
- **Auto signs employees OUT** when they leave it
- works with the screen off and the app closed (background location, foreground
  service, `BOOT_COMPLETED` re-registration)
- debounces entry (90s) and exit (120s), discards fixes worse than 50 m accuracy,
  and uses a hysteresis buffer so people near a gate do not flip between IN and OUT
- queues events offline with an `event_uuid` and flushes them in order
- authenticates with a per-device revocable token in `EncryptedSharedPreferences`,
  never WebView cookies
- flags mock-location fixes so the server can reject spoofed punches
- adds two whitelisted Frappe endpoints: `get_geofence_config` and
  `record_geofence_event` (idempotent on `event_uuid`)

It also asks for complete copy-pasteable code with no placeholders, including Kotlin
state machine, foreground service, SQLite queue, a Vue composable and unit tests.

## What was already true before this slice started (read in source, 17 Dec 2026)

| The request assumes | What already exists |
|---|---|
| a new Capacitor app | `mobile/field-app`, appId `co.alvoraa.app`, name "Alvora Attendance" |
| location permissions | `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, `CAMERA` already in the manifest |
| a geofence model | `alvoraa_portal/branch_geofence.py` (ALV-338) — a phone punch is measured against the pin and radius on the employee's **Branch**, with `test_branch_geofence_alv338.py` |
| phone check-in endpoints | `field_checkin.py` and `hr_api.do_checkin`, device ids `alvoraa-field-app` and `web-portal` |

**Genuinely missing today:** background location, any foreground service, any
receiver, any offline queue. The manifest has no `<service>` and no `<receiver>`.

## Standing context every agent must weigh

1. **A missed auto sign-out does not fail safe — it stops someone's pay.** One punch
   on a day is an odd punch count, so the day is **held**: not absent, not paid,
   waiting for a human. At DTC in December that is 272 held days across 154 people.
   Moving the point of failure onto a phone that Xiaomi/Oppo/Vivo may kill overnight
   puts wages behind a battery optimiser.
2. **The 24 Oct 2026 mobile decision** was: ESS on phones ships as an installed PWA,
   no app store, Frappe Desk never wrapped. This field app is a separate product from
   the ESS portal, so this is tension rather than contradiction — but it needs
   Surbhi's deliberate word.
3. **The legal step is much bigger than ALV-338.** Today we only check *where a punch
   was made*. This tracks location continuously in the background whether or not the
   app is open. Counsel has already set GPS retention at 30 days. DPDP consent,
   purpose limitation and the Play Store background-location policy all apply.
4. `.claude/context/product-context.md` line 177 still reads
   `Named compliance owner: TODO`. This slice cannot close that gap itself, but it is
   the slice that makes it urgent.
