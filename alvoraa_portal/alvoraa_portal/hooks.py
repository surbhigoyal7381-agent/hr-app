app_name = "alvoraa_portal"
app_title = "Alvora HRMS"
app_publisher = "AllAboutHR"
app_description = "Multi-brand vendor portal with order tracking and delivery management"
app_email = "support@alvoraa.co"
app_license = "MIT"
required_apps = ["frappe/erpnext"]

# ── Alvora colours on the desk ────────────────────────────────────────────
# `app_include_css` is served on DESK pages only (/app/*). It does NOT reach
# the employee portal: `hrms-employee.html` and the other www pages are website
# pages, they carry their own design system, and `scripts/check_design_system.py`
# counts the colours on them in CI. So this changes what HR and admins see, and
# leaves what an employee sees exactly as it was.
app_include_css = "/assets/alvoraa_portal/css/alvora_theme.css"

# ── ALV-394: what the joiner types is not what their account is called ───
# 079 gives a joiner an opaque login id, so the number or email HR reached
# them on matches nothing. This swaps one for the other.
#
# `before_login`, not `before_request`: the login happens inside
# `HTTPRequest()` (frappe/app.py:242), which is TWO LINES BEFORE the
# before_request loop (:244). A hook there never runs on a sign-in at all.
before_login = ["alvoraa_portal.auth.let_the_joiner_type_what_hr_gave_them"]

# ── Post-login redirect: portal users → their portal; admins → /app ───────
on_login = [
            # Slice 182. FIRST, so an expired starting password is refused before
            # anything below runs. It fails open on an error: Frappe's run_trigger
            # has no try/except, so a raise here would stop every sign-in.
            "alvoraa_portal.auth.refuse_an_expired_starting_password",
            "alvoraa_portal.auth.on_login",
            # ALV-249 D-3: a login linked by a direct database write, or whose
            # role lost Employee read, gets its own-record row before it is in.
            "alvoraa_portal.own_record_permission.on_login"]

# ── Nothing but the password screen, until they choose one (ALV-242) ──────
# ALV-232 only chose where a first-use session LANDS. The back button walked
# straight past it into the whole app, and since HR issues one password per
# batch that meant signing in as a colleague and reading their pay. This runs
# on every request, so it covers the portal, /me, /checkin and the desk at once.
# It fails open by design - see alvoraa_portal.auth.lock_until_password_chosen.
before_request = [
    # Slice 187: the 60-minute end of a My HR session, on every read path.
    # FIRST, so everything below sees an ended session as Guest. An ordinary
    # session costs one dict lookup. See field_app_portal_bridge.
    "alvoraa_portal.field_app_portal_bridge.end_a_session_that_is_over",
    # ALV-249: no request may ask Frappe to skip User Permissions or
    # permissions. Every path, "/" with cmd included. See request_guard.py.
    "alvoraa_portal.request_guard.drop_permission_skips",
    "alvoraa_portal.auth.lock_until_password_chosen",
    # Slice 079 (079-SEC-3): a new joiner's sign-in opens their joining
    # form and nothing else. The same shape as the line above and the
    # OPPOSITE failure mode - it fails CLOSED. See
    # alvoraa_portal.auth.lock_to_the_joining_page.
    "alvoraa_portal.auth.lock_to_the_joining_page",
    # The bare "/" again. The get_website_user_home_page hook below is
    # asked fourth and can be overruled by a default workspace, so it is
    # not enough on its own. See auth.route_the_bare_root.
    "alvoraa_portal.auth.route_the_bare_root",
]

# ── The bare address "/" lands where login does (slice 024) ───────────────
# Frappe resolves "/" through get_home_page(), which asks this hook. Without
# it, typing https://<tenant>/ dropped a signed-in employee into the desk,
# and every tenant had to be configured by hand to avoid that. The function
# returns None for a platform operator and for Guest, so /app and the sign-in
# page keep working untouched.
get_website_user_home_page = "alvoraa_portal.auth.home_page_for"

# ── Redirect /login to the branded login page ─────────────────────────────
website_redirects = [
    # Was r"^/login$", which NEVER matched: Frappe strips slashes off `source`
    # and compares against a path with no leading slash, so an anchored regex
    # cannot match (see the note on /hrms-home below). The effect was that
    # /login quietly served Frappe's own unbranded login page instead of ours.
    {"source": "/login", "target": "/alvoraa-login"},

    # The control plane was renamed from kinexus-* to alvoraa-*. These keep
    # existing bookmarks and any live session working.
    {"source": "/kinexus-login", "target": "/alvoraa-login"},
    {"source": "/kinexus-admin", "target": "/alvoraa-admin"},
    # /hrms-home was retired — its role is now covered by /hrms-employee.
    # Kept as a redirect so existing bookmarks and live sessions don't 404.
    # NOTE: Frappe strips slashes off `source` and matches it against a path with
    # no leading slash, so an "^/…$"-anchored source never matches. Keep it plain.
    {"source": "/hrms-home", "target": "/hrms-employee"},
]

# ── Portal route rules ────────────────────────────────────────────────────
website_route_rules = [
    {"from_route": "/vendor-portal",   "to_route": "vendor-portal"},
    {"from_route": "/driver-portal",   "to_route": "driver-portal"},
    {"from_route": "/hrms-employee",   "to_route": "hrms-employee"},
    {"from_route": "/goals-portal",    "to_route": "goals-portal"},
    {"from_route": "/alvoraa-login",   "to_route": "alvoraa-login"},
    {"from_route": "/alvoraa-admin",   "to_route": "alvoraa-admin"},
    # The field app. Short and typeable, because a driver is given this address
    # verbally or on a slip of paper, not as a link.
    {"from_route": "/checkin",         "to_route": "field-checkin"},
    # Slice 082: the attendee's phone page for one CRM event form (the QR opens it).
    {"from_route": "/event-form/<route>", "to_route": "event-form"},
]

# ── Page parts for the employee portal (slice 034, OPS-31) ──────────
# `{{ ess_part("home") }}` pastes one piece of the portal's markup into the page.
# It exists because Frappe compiles at most 32 Jinja templates per worker, and
# the portal page's chain already uses about 25 - so splitting its markup into
# one file per area with `{% include %}` runs into the cache and costs +33 %.
# A part holds no Jinja, so it is read and pasted rather than compiled, and the
# number of parts stops mattering. See ess_parts.py for the rules it keeps.
jinja = {"methods": [
    "alvoraa_portal.ess_parts.ess_part",
    # ALV-175: our own templates/emails/standard.html calls this to close the
    # gap where no outgoing Email Account has our lockup set at all.
    "alvoraa_portal.email_brand.resolve_header_logo",
    # Slice 078, counsel 29 Oct 2026: our own copies of hrms'
    # templates/emails/{birthday,anniversary}_reminder.html ask this before
    # putting a person's photograph into a company-wide email. Off unless a
    # System Manager has ticked it on; fails closed.
    "alvoraa_portal.people_settings.photo_in_emails",
]}

# ── Doctype event hooks ────────────────────────────────────────────────────
# No desk-side JavaScript. portal_switch.js was removed in ALV-152: it bound
# to markup Frappe 16 never shows. "Switch to Employee Portal" is now an Action
# row in Navbar Settings, which Frappe's own menu runs (module_access.py).

# The "Field attendance app" tab on HR Settings (slice 013 step 2): the counts
# beside the switch, the confirm before turning it off or removing a
# designation, and the change history. The rules themselves are on the server
# (field_app_settings.py); this only asks before HR does something that stops
# phones working.
doctype_js = {
    "HR Settings": "public/js/hr_settings_field_app.js",
    # Slice 095: HR's steps on an approved advance or loan (documents, Create deduction).
    # ALV-659: "Change monthly amount", on the request and on a plain recurring deduction.
    "Employee Advance": ["public/js/change_monthly_amount.js", "public/js/employee_advance_loans.js"],
    "Additional Salary": "public/js/change_monthly_amount.js",
    # The "Field attendance app" section on the Employee form (slice 013 step
    # 5): the state line, the invite and block dialogs, the phones and the code
    # history. The QR encoder loads first; the section draws the code from E7's
    # answer in the browser, so no other request ever carries it (AC-47).
    "Employee": ["public/js/alvoraa_qr.js", "public/js/employee_field_app.js"],
    # ATT-07: the "Reprocess Attendance" button, offered where the employees and
    # the dates are already chosen. The first click only previews - it writes
    # nothing until the numbers have been seen and agreed.
    "Payroll Entry": "public/js/payroll_entry_reprocess.js",
    # Slice 181 (ALV-704): the recovery-limit banner on the slip and the live line on the Company.
    "Salary Slip": "public/js/salary_slip_recovery.js",
    "Company": "public/js/company_recovery_limit.js",
    # Slice 078: Invite, Export and Purge on the joiner submission form. HR
    # reviews a submission in Desk - that IS HR's own screen, and HR Manager
    # already has Desk - so three buttons there need no new portal page.
    #
    # ONE dict, like override_whitelisted_methods below: a second
    # `doctype_js = {...}` later in this file would REPLACE this one and
    # silently drop every entry above.
    "Alvoraa Joiner Submission": "public/js/alvoraa_joiner_submission.js",
}

# The phone list (slice 013 step 5, US-18): default "joined in the last 7
# days", status with its reason or date, and the note that there is no "last
# seen" column on purpose.
doctype_list_js = {
    "Alvoraa Field Device": "public/js/alvoraa_field_device_list.js",
    # Slice 085 (AC-8): the Held chip on the Attendance list.
    "Attendance": "public/js/attendance_list_held.js",
}

doc_events = {
    # Slice 182 (counsel). Ticking "Force user to reset password" would stamp a
    # date on every user and quietly switch the first-sign-in lock off.
    "System Settings": {
        "validate": "alvoraa_portal.joiner_login.keep_the_reset_setting_locked",
    },
    # The payroll rules engine prices the slip from attendance (slice 059).
    # It runs AFTER Frappe's own validate, replaces payment_days with the
    # engine's paid days, and re-runs the calculation over them. It swallows
    # its own errors: a slip that cannot be produced is a person who cannot
    # be paid.
    "Salary Slip": {
        "validate": [
            "alvoraa_portal.payroll_slip.on_salary_slip_validate",
            # Slice 085: Held is not a status stock Frappe reads, so it would be
            # paid. Wired AFTER the engine's hook; does nothing for a rule-set company.
            "alvoraa_portal.held_day.deduct_held_days",
        ],
        # Slice 067: the notes the validate hook leaves for HR (held days, red
        # and green lines not applied). A new slip is not in the database yet
        # during validate, so a comment on it is refused; it is posted here.
        "on_update": "alvoraa_portal.payroll_slip.post_slip_notes",
        # Slice 181 (ALV-704): hands the recovery-limit warning to the slip form. Never raises.
        # Slice 186 (ALV-708): the second onload hook hands HR (only) the "notes are HR-only" flag and wording.
        "onload": ["alvoraa_portal.recovery_limit.slip_onload", "alvoraa_portal.slip_notes.slip_onload"],
        # Slice 066 (SEC-9, D2): a slip is not submitted with a stale grooming
        # line or one above the legal limit. Does nothing without a rule set.
        "before_submit": [
            # ALV-734: FIRST - puts the saved draft's paid days back, which Frappe's second
            # validate at submit replaced. The checks below then see the figures HR saw.
            "alvoraa_portal.payroll_slip.restore_draft_pay_before_submit",
            "alvoraa_portal.payroll_slip.check_grooming_before_submit",
            # ALV-752: Basic shown whole is submitted only with every deduction line beside it.
            "alvoraa_portal.payroll_slip.check_attendance_lines_before_submit",
            # Slice 087 (V5): not while an HR-filed or cut change in the period is unconfirmed.
            "alvoraa_portal.punch_fix.refuse_slip_while_unconfirmed",
            # Slice 095 (R-SYNC): the slip's advance and loan lines equal the report's.
            # DTC only; refuses on a real mismatch, lets an unexpected error through.
            "alvoraa_portal.advance_loans.check_slip_matches_report",
        ],
    },
    # Slice 095 (D1): a Company User Permission given to a Loan Approver changes their rows.
    "User Permission": {
        "after_insert": "alvoraa_portal.advance_access.on_company_permission_change",
        "on_update": "alvoraa_portal.advance_access.on_company_permission_change",
        "after_delete": "alvoraa_portal.advance_access.on_company_permission_change",
    },
    # Slice 095: advances and loans. The rules live in the document so the portal, Desk,
    # REST and Data Import all meet them. See advance_loans.py.
    "Employee Advance": {
        "validate": "alvoraa_portal.advance_loans.validate_advance",
        "before_submit": "alvoraa_portal.advance_loans.decide_advance",
        "before_update_after_submit": "alvoraa_portal.advance_loans.guard_after_submit",
        "on_trash": "alvoraa_portal.advance_loans.refuse_delete",
    },
    # Slice 095 (9 Dec 2026): no money against our Employee Advance before the employee accepts.
    "Payment Entry": {"validate": "alvoraa_portal.advance_loans.refuse_payment_before_accept"},
    "Journal Entry": {"validate": "alvoraa_portal.advance_loans.refuse_payment_before_accept"},
    # Slice 095 (round 3): a cancelled deduction lets go of its request.
    "Additional Salary": {
        "validate": [
            "alvoraa_portal.advance_loans.refuse_amend_of_loan_deduction",
            # ALV-657: a loss recovery or incentive kept for a batch is made, changed and submitted only by advance_opening.
            "alvoraa_portal.advance_opening.guard_batch_row",
        ],
        "on_trash": "alvoraa_portal.advance_opening.guard_batch_row",
        "on_cancel": "alvoraa_portal.advance_loans.release_deduction",
    },
    "Attendance": {
        "on_submit": [
            "alvoraa_portal.payroll_rules_apply.on_attendance_submit",
            "alvoraa_portal.day_change.on_submit",
        ],
        # Slice 085 (R5): approving is scoped to the HR login's companies, on every door.
        # An HR login does not submit a draft of its own day either, whoever made it (SEC-2).
        "before_submit": [
            "alvoraa_portal.attendance_doors.refuse_own_attendance_change",
            "alvoraa_portal.attendance_doors.refuse_outside_company",
        ],
        # Slice 085 (SEC-2): nobody confirms, cancels, deletes or makes their OWN
        # attendance, on any door. See attendance_doors.py.
        # Slice 085: the doors first, then the hold, which writes Held before the first save.
        "validate": [
            "alvoraa_portal.attendance_doors.refuse_own_attendance_new",
            "alvoraa_portal.held_day.hold_odd_punch_day",
        ],
        # Slice 088d: a person's change to the day's record needs a reason, while the
        # organisation's notice switch is on. Only for a person AT A DOOR (day_change.at_a_door):
        # the software's own writes, and a leave or request approval, pass untouched.
        "before_validate": "alvoraa_portal.day_change.before_validate",
        "on_update_after_submit": "alvoraa_portal.day_change.on_update_after_submit",
        "on_cancel": "alvoraa_portal.day_change.on_cancel",
        "before_update_after_submit": [
            "alvoraa_portal.attendance_doors.refuse_own_attendance_change",
            "alvoraa_portal.attendance_doors.refuse_outside_company",
            "alvoraa_portal.day_change.before_update_after_submit",
        ],
        "before_cancel": [
            "alvoraa_portal.attendance_doors.refuse_own_attendance_change",
            "alvoraa_portal.attendance_doors.refuse_outside_company",
            "alvoraa_portal.day_change.before_cancel",
        ],
        "on_trash": "alvoraa_portal.attendance_doors.refuse_own_attendance_change",
        # ALV-351: shows HR the held-day confirm fields on a missing-punch day.
        "onload": "alvoraa_portal.payroll_rules_apply.attendance_onload",
    },
    # ── Objectives must sit under a Key Result Area, when HR requires it ───
    # Enforced on the document, not only in the portal form: the rule is about
    # what the organisation accepts, so it has to hold for the desk, the API and
    # any import as well.
    "Individual Goal": {
        "validate": "alvoraa_portal.kra_api.validate_goal_kra",
    },

    # ── An attendance correction must report its real state ───────────────
    # Submitting an Attendance Request IS approving it - the submit is what
    # writes the corrected Attendance row. So a request decided from the Desk
    # has to stop saying "Waiting" to the person who raised it. Hung off the
    # document, not the portal endpoint, because the Desk is the other half of
    # where these get decided.
    "Attendance Request": {
        # Slice 085: after stock has written its row, the Held day is released
        # from the corrected time, by the shift's own thresholds.
        # Slice 087: `punch_fix.apply` replaces 085's `release_by_hr`: it adds the real
        # punch, sets the ticked ones aside, judges the day and writes the release.
        "on_submit": [
            "alvoraa_portal.attendance_correction.on_submit",
            "alvoraa_portal.punch_fix.apply",
        ],
        # Slice 104: filing a fix for a held day changes the person's reminder row in the same request.
        "after_insert": "alvoraa_portal.held_reminders.refresh_after_filing",
        "on_cancel": "alvoraa_portal.attendance_correction.on_cancel",
        "before_cancel": [
            "alvoraa_portal.attendance_doors.refuse_outside_company",
            # Slice 177 (ALV-699 review R1): a REST cancel runs this, not `validate`.
            "alvoraa_portal.attendance_levels.guard_fields",
            "alvoraa_portal.punch_fix.refuse_cancel",
            # Slice 191 (security review F1): Frappe skips `validate` on a cancel, so the same guard runs here.
            "alvoraa_portal.attendance_correction.guard_acting_fields",
        ],
        "before_update_after_submit": "alvoraa_portal.attendance_doors.refuse_outside_company",
        # Both validates are kept: 085's missing-time rule and 084's own-day window.
        "validate": [
            # Slice 087: first, so `alvoraa_for_held_day` and the derived In/Out are
            # set before the limit and the window read them.
            "alvoraa_portal.punch_fix.validate",
            "alvoraa_portal.held_day.validate_missing_time",
            # Slice 085: the monthly limit, on every door and on every draft edit (a
            # held-day draft edited into an ordinary request is counted); held-day
            # requests are outside it.
            "alvoraa_portal.held_day.enforce_monthly_limit",
            "alvoraa_portal.attendance_correction.refuse_own_day_outside_window",
            # Slice 177: nobody edits the approval-level fields by hand.
            "alvoraa_portal.attendance_levels.guard_fields",
            # Slice 103: last, so nothing above can restore a changed proof field.
            "alvoraa_portal.attendance_proof.guard_proof_fields",
            # Slice 191: nobody changes who raised a request, or what they said, after it exists.
            "alvoraa_portal.attendance_correction.guard_acting_fields",
        ],
        # Nobody approves their own correction - desk, REST or import (slice 010, SEC-9)
        # Slice 085 (SEC-3): and nobody decides a request they raised.
        "before_submit": [
            "hrms.alvoraa_hr_core.access.refuse_own_submit",
            "alvoraa_portal.attendance_doors.refuse_raiser_submit",
            "alvoraa_portal.attendance_doors.refuse_outside_company",
            # Slice 177: the manager step on every door, before the proof and punch-fix gates.
            "alvoraa_portal.attendance_levels.before_submit",
            # Slice 103: before punch_fix.before_submit, so a held day with no proof gets the proof sentence.
            "alvoraa_portal.attendance_proof.require_proof_before_approval",
            "alvoraa_portal.punch_fix.before_submit",
            "alvoraa_portal.held_day.note_held_day",
        ],
        # Slice 063, OD-1 remedy (iv): a half-day correction can reach a
        # half-day leave day at a company with an enabled pay rule set.
        "before_insert": [
            # Slice 103: the proof stamp, written by the server whatever the caller sent.
            "alvoraa_portal.attendance_proof.stamp_proof_required",
            # Slice 191: who raised it and the claim, kept only when the portal's own door set them.
            "alvoraa_portal.attendance_correction.stamp_acting_fields",
            # Slice 177: the approval rule in force, stamped by the server.
            "alvoraa_portal.attendance_levels.stamp_rule",
            "alvoraa_portal.leave_rules.prepare_half_day_correction",
        ],
        # Slice 086 (SEC-7): nobody but HR deletes a request filed for somebody else.
        "on_trash": "alvoraa_portal.punch_fix.refuse_delete_by_others",
    },

    # ── Portal context cache invalidation ─────────────────────────────────
    # Clear per-user portal_ctx_{user} cache when role or employee record changes
    # ── A punch, and the face on it, is not public inside the company ─────
    # Frappe HR ships no row filter for Employee Checkin and the Employee role
    # holds plain read on it, so without these two the only thing keeping one
    # employee out of another's photos is whether ERPNext happened to create a
    # User Permission row. The query condition filters lists; has_permission
    # guards opening one record by name. Both are needed - a list filter alone
    # leaves /app/employee-checkin/<name> open to anyone who guesses a name.
    "Employee Checkin": {
        "onload": "alvoraa_portal.field_app_access.log_photo_view",
        # Two handlers, one event, and the ORDER is the point.
        #
        # ALV-302 first: a machine punch keeps the time the machine recorded,
        # and one dated over 90 days back or over a day ahead is filed so
        # attendance skips it. It also clears the permlevel guard on `time`,
        # which is what stops a late punch being refiled at the moment it
        # arrived.
        #
        # ALV-337 second, and it reads `skip_auto_attendance` to decide whether
        # to bother: a punch ALV-302 has already filed is not a candidate to be
        # anybody's duplicate, and is not counted as an anchor either, because
        # the lookup only measures gaps from punches marking would still use.
        "before_insert": [
            "alvoraa_portal.field_app_access.check_machine_punch",
            "alvoraa_portal.punch_dedupe.skip_repeat_scan",
        ],
        # ALV-338: a person's own punch must be made near their own branch. On
        # validate, after Frappe HR has set the punch's shift. Machine punches and
        # punches HR adds are never measured. See branch_geofence.py.
        "validate": [
            "alvoraa_portal.branch_geofence.check_phone_punch",
            # Slice 087: the four marks on a punch are written by an approval only.
            "alvoraa_portal.punch_fix.guard_marks",
        ],
        # Slice 088c: a person's added or changed punch needs a reason code, while the
        # organisation's notice switch is on. `before_validate`, not `validate`: it runs even
        # when a script sets `ignore_validate` (alv291's retag does), the way
        # `field_app_access.guard_shift_type_change` does for the same reason. Message order
        # changes a little: "Pick a reason" now comes before the geofence message.
        "before_validate": "alvoraa_portal.punch_change.require_reason",
        # Slice 088c: write the append-only record of that change, after the punch is saved.
        "on_update": "alvoraa_portal.punch_change.write_log",
        "on_trash": [
            "alvoraa_portal.punch_fix.guard_marks",
            # Slice 088c: no hand-made delete while notices are on.
            "alvoraa_portal.punch_change.refuse_delete",
        ],
        # Slice 085: a late machine punch releases a Held day. Machine account
        # only; the slip refresh is queued after commit, with ids only.
        "after_insert": "alvoraa_portal.held_day.release_on_machine_punch",
    },

    "Employee": {
        # Two handlers, one event. The second stops a field phone working the
        # day its owner leaves: the punch endpoint already refuses a non-Active
        # employee, but a status that comes back to Active - a rehire, a
        # correction, a script - would otherwise re-arm a device secret that
        # somebody took with them.
        "on_update": [
            "alvoraa_portal.hr_api.invalidate_portal_context_cache",
            "alvoraa_portal.field_checkin.block_devices_for_leaver",
            # ALV-128 SEC-28: an unlinked login stops the app phones it signed in.
            "alvoraa_portal.field_app_device.block_phones_for_unlinked_login",
            # A manager may act for their own reports and nobody else. Moving
            # somebody's reporting line moves the permission with it, in the
            # same save, so the two can never disagree. See manager_scope.py.
            "alvoraa_portal.manager_scope.on_employee_update",
            # ALV-249: a staff login sees its own record and nobody else's.
            "alvoraa_portal.own_record_permission.on_employee_update",
            # Slice 089: a person saved as Left closes the open leaver reports
            # and tells each reporter. Returns at once unless the status just
            # became Left, and cannot fail the save. Before the photo handler,
            # which must stay last.
            "alvoraa_portal.leaver_report.on_employee_update",
            # Slice 095 (D1): a Loan Approver's rows follow a joiner or a company change.
            "alvoraa_portal.advance_access.on_employee_update",
            # Slice 201: a person with no Active record left keeps no phone-notification address.
            "alvoraa_portal.web_push.drop_for_leaver",
            # Slice 078 (OPS-12, OPS-13): derive the 48 px copy of a changed
            # photograph. LAST in the chain and guarded on
            # has_value_changed("image"), so the four handlers above are
            # untouched on an ordinary save. It catches everything and can
            # never fail an Employee save - this fires on every save of every
            # employee, payroll work included.
            "alvoraa_portal.employee_photo.on_employee_update",
        ],
        "on_trash":  ["alvoraa_portal.hr_api.invalidate_portal_context_cache",
                      # Slice 089: no orphan leaver ToDo naming a deleted person.
                      "alvoraa_portal.leaver_report.on_employee_trash"],
        # ALV-215 (063 SEC-17, R4): nobody changes a locked job, pay or bank
        # field on their own record, HR included. See employee_field_rights.py.
        "validate": ["alvoraa_portal.employee_field_rights.refuse_own_locked_change",
                     # Slice 076 Part C (AC-105): only the person sets their
                     # birthday opt-out; any other save puts it back.
                     "alvoraa_portal.home_people.keep_hide_birthday"],
        # ALV-266: only HR renames (or merges) an Employee ID.
        "before_rename": "alvoraa_portal.employee_field_rights.refuse_rename_unless_hr",
    },
    # ALV-215: an Employee import with a column the importer may not change is
    # refused with a message, instead of Frappe dropping the values silently.
    "Data Import": {
        "validate": "alvoraa_portal.employee_field_rights.refuse_import_of_locked_columns",
    },
    # ALV-215: a Promotion or Transfer that changes a field the submitter may
    # not change is refused, instead of Frappe silently putting the value back.
    # Cancel too: it writes the old values back the same way.
    "Employee Promotion": {
        "before_submit": "alvoraa_portal.employee_field_rights.refuse_locked_promotion_fields",
        "before_cancel": "alvoraa_portal.employee_field_rights.refuse_locked_promotion_fields",
    },
    "Employee Transfer": {
        "before_submit": "alvoraa_portal.employee_field_rights.refuse_locked_promotion_fields",
        "before_cancel": "alvoraa_portal.employee_field_rights.refuse_locked_promotion_fields",
    },
    # ALV-215: PAN, ESI, PF, IFSC and MICR are created when the first Indian
    # company is set up, after install. Lock them the moment they exist.
    "Custom Field": {
        "after_insert": "alvoraa_portal.employee_field_rights.lock_new_custom_field",
    },
    # ── Module access follows the plan, for the whole life of the tenant ──
    # A plan is chosen once; users arrive and change roles for years afterwards.
    # Without these the gate would apply only to whoever existed on sync day.
    #
    # Both hang off USER, never off Has Role. Editing roles in the user form does
    # not create or delete a Has Role document - Frappe deletes the removed rows
    # with one SQL statement and writes the rest with db_update() - so hooks on
    # that child doctype look correct and never fire.
    "User": {
        "validate":     [
            # Slice 043 (V-6): a user may not hold an AI intake mailbox unless
            # they are a sales user without an HR role. Silent on sites without
            # the field.
            "alvoraa_portal.ai_leads.guards.validate_user",
            # ALV-318: only HR's "Make sign-in" button may hand out the joiner
            # role. Anywhere else it locks the person out of every page but the
            # joining form. Refuses GAINING it, not holding it.
            "alvoraa_portal.joiner_invite.keep_the_joiner_role_to_the_invite",
        ],
        "after_insert": "alvoraa_portal.module_access.apply_on_user_insert",
        "on_update":    ["alvoraa_portal.hr_api.invalidate_portal_context_cache",
                         "alvoraa_portal.module_access.apply_on_user_update",
                         # ALV-128: a disabled login stops the app phones it signed
                         # in. (A changed password signs them out on their next
                         # call instead - field_checkin, 26 Sep 2026.)
                         "alvoraa_portal.field_app_device.block_phones_for_disabled_login",
                         # ALV-249: promoted to HR loses the own-record row,
                         # a disabled login loses it, back to staff gets it.
                         "alvoraa_portal.own_record_permission.on_user_update",
                         # Slice 095 (D1): the Loan Approver role granted or removed.
                         "alvoraa_portal.advance_access.on_user_update",
                         # Slice 201: a disabled login keeps no phone-notification address.
                         "alvoraa_portal.web_push.drop_for_disabled_user",
                         # ALV-319: the joiner gate caches "is this account a
                         # joiner?" per user. Taking the role away has to take
                         # effect, and before this it did not.
                         "alvoraa_portal.auth.forget_whether_they_are_a_joiner"],
    },
    # ALV-318: the joiner role is for ONE invited stranger at a time. A role
    # profile is applied to many people and re-applied on every save, so one
    # edit to a profile locks out everybody on it. That happened for real on
    # amata.dev on 5 November 2026.
    "Role Profile": {
        "validate": "alvoraa_portal.joiner_invite.keep_the_joiner_role_out_of_profiles",
    },
    # ── Global features cache invalidation ───────────────────────────────
    # Clear portal_features_global when HR configuration changes
    "Shift Type": {
        # ALV-211: a new shift accepts punches before and after it, 4 h each side
        # since 13 Nov 2026 (the ALV-337 shift standard's window).
        "before_insert": "alvoraa_portal.attendance_correction.default_shift_window",
        # ALV-302: the machine role may move last_sync_of_checkin forward and
        # change nothing else. In this entry because a second "Shift Type" key
        # would silently replace the handlers here.
        "before_validate": "alvoraa_portal.field_app_access.guard_shift_type_change",
        "after_insert": "alvoraa_portal.hr_api.invalidate_features_cache",
        "on_update":    "alvoraa_portal.hr_api.invalidate_features_cache",
        "on_trash":     "alvoraa_portal.hr_api.invalidate_features_cache",
    },
    "Leave Type": {
        "after_insert": "alvoraa_portal.hr_api.invalidate_features_cache",
        "on_update":    "alvoraa_portal.hr_api.invalidate_features_cache",
        "on_trash":     ["alvoraa_portal.hr_api.invalidate_features_cache",
                         # Slice 063 (D1): "Paid Leaves" cannot be deleted.
                         "alvoraa_portal.leave_rules.lock_paid_leaves"],
        # Slice 063 (D1): "Paid Leaves" is created once with the right flags,
        # then locked - only where a company's pay rule set is switched on.
        "validate":     "alvoraa_portal.leave_rules.lock_paid_leaves",
        "before_rename": "alvoraa_portal.leave_rules.lock_paid_leaves",
    },
    # Vendor Order: is_submittable removed; on_update covers all lifecycle events
    "Vendor Order": {
        "validate":  "alvoraa_portal.controllers.vendor_order.validate",
        "on_update": "alvoraa_portal.controllers.vendor_order.on_update",
    },
    "Order Rating": {
        "validate":      "alvoraa_portal.controllers.rating.validate",
        "before_insert": "alvoraa_portal.controllers.rating.before_insert",
        "after_insert":  "alvoraa_portal.controllers.rating.after_insert",
    },
    "Delivery Assignment": {
        "after_insert": "alvoraa_portal.controllers.delivery_assignment.after_insert",
        "on_update":    "alvoraa_portal.controllers.delivery_assignment.on_update",
    },
    "Delivery Partner": {
        "validate": "alvoraa_portal.controllers.delivery_partner.validate",
    },
    "Delivery Order": {
        "before_save": "alvoraa_portal.controllers.delivery_order.before_save",
        "on_update":   "alvoraa_portal.controllers.delivery_order.on_update",
    },
    "Delivery Feedback": {
        "validate":     "alvoraa_portal.controllers.delivery_feedback.validate",
        "after_insert": "alvoraa_portal.controllers.delivery_feedback.after_insert",
    },
    "Vehicle Maintenance Compliance": {
        "before_save": "alvoraa_portal.controllers.vehicle_compliance.before_save",
    },
    "Delivery Performance Scorecard": {
        "before_save": "alvoraa_portal.controllers.scorecard.before_save",
    },
    # ── The account an expense claim is owed from (slice 058) ─────────────
    # Frappe HR reads `Company.default_expense_claim_payable_account` and never
    # fills it; upstream expects a human to choose. Nobody did, so when ALV-178
    # restored ledger posting every claim hit "Payable Account is mandatory".
    # Filled from here rather than from `hrms.overrides.company` so no new edit
    # lands inside the vendored Frappe HR tree (ALV-169).
    "Company": {
        "after_insert": "alvoraa_portal.expense_accounts.set_expense_claim_payable_account",
        "on_update":    "alvoraa_portal.expense_accounts.set_expense_claim_payable_account",
        "validate":     [
            "alvoraa_portal.expense_accounts.validate_expense_claim_payable_account",
            # Slice 085 (SEC-6): who may change the held-day settings.
            "alvoraa_portal.held_day.guard_company_settings",
            # ALV-592 (SEC-6, same rule): who may stop showing salary slips.
            "alvoraa_portal.payslip_sharing.guard_company_settings",
            # Slice 194 (SEC-6): who may switch the Absence Follow-up list on.
            "alvoraa_portal.absent_without_leave.guard_company_settings",
            # Slice 095 (SEC-11): only a System Manager changes the advance and loan policy.
            "alvoraa_portal.advance_loans.guard_company_settings",
            # Goal check-ins: only an HR Manager of this company or a System Manager changes the rhythm.
            "alvoraa_portal.goal_checkins.guard_company_settings",
            # Slice 181 (SEC-1, 2): only an HR Manager of this company or a System Manager changes the recovery limit.
            "alvoraa_portal.recovery_limit.guard_company_settings",
            # Slice 201 (SEC-6): only an HR Manager of this company or a System Manager changes phone notifications.
            "alvoraa_portal.web_push.guard_company_settings",
        ],
    },
    # Slice 181 (ALV-704): the recovery-limit line on the payroll run. Our own hook, so no edit inside hrms/.
    "Payroll Entry": {
        "onload": "alvoraa_portal.recovery_limit.entry_onload",
    },
    # The other half of the same gap. A claim needs an expense account on its
    # TYPE as well. ALV-178 fills that, but only when a COMPANY is saved - so a
    # type added later has none, and every claim against it is refused.
    "Expense Claim Type": {
        "after_insert": "alvoraa_portal.expense_accounts.set_expense_claim_type_account",
    },
    # ── Nobody approves their own leave ───────────────────────────────────
    # Submitting a Leave Application is what approves or rejects it. Hung off
    # the document so the desk and REST API get the same rule as the portal,
    # even where HR Settings allows self-approval (slice 010, SEC-9).
    "Leave Application": {
        "before_submit": "hrms.alvoraa_hr_core.access.refuse_own_submit",
        # Slice 063, DTC only (an enabled pay rule set): current month only and
        # Leave Without Pay up to 5 a month, at filing and at approval, on
        # every door (SEC-6, SEC-13). Then the managers up the chain are told.
        "validate":      "alvoraa_portal.leave_rules.validate_leave_application",
        "on_submit":     "alvoraa_portal.leave_rules.notify_chain_on_approval",
        # ALV-249: HR may change the approver; see own_record_permission.
        "before_save":   "alvoraa_portal.own_record_permission.drop_old_approver_share",
    },
    # ── The field app's switches on HR Settings (slice 013 step 2) ────────
    # Turning the app off or removing a designation needs a reason in the same
    # save, on every door (desk, REST, set_value); the reason is emptied after
    # the Version row has kept it. alvoraa_goals validates its own three fields
    # on the same Single; each hook looks only at its own fields.
    "HR Settings": {
        "validate": "alvoraa_portal.field_app_settings.validate_hr_settings",
        "on_change": "alvoraa_portal.field_app_settings.clear_reason_after_save",
    },
    # ── A check-in radius a phone can honestly check (slice 013 step 4) ───
    # Under 100 m a phone's own position error refuses people standing at the
    # door. Refused when the Shift Location is saved, on every door; never at
    # punch time. 0 keeps Frappe HR's meaning, "no radius". A hook here, not
    # an edit to hrms, so `bench update` stays safe.
    "Shift Location": {
        "validate": "alvoraa_portal.field_checkin.refuse_small_radius",
    },
    # ALV-338: the same floor for the radius on a Branch.
    "Branch": {
        "validate": "alvoraa_portal.branch_geofence.refuse_small_radius",
    },
    # Slice 043 (SEC-8, V-1 to V-7): which mailboxes AI lead intake may read.
    # Refused on the document, so the desk, the REST API and imports all obey it.
    "Email Account": {
        "validate": "alvoraa_portal.ai_leads.guards.validate_email_account",
    },
    # Slice 043: a newly pulled email goes to AI lead intake at once (a queued
    # job, never inside the mail pull). The five-minute sweep is the safety net.
    "Communication": {
        "after_insert": "alvoraa_portal.ai_leads.intake.on_new_email",
        # Slice 186: no copy of a Salary Slip note is kept on the slip row (the `_comments` column).
        "on_update": "alvoraa_portal.slip_notes.clear_comments_copy",
    },
    # Slice 057 (A): a lead or deal reaching a status creates that step's CRM
    # Tasks (rows of Alvoraa CRM Step Task). No query unless the status changed.
    "CRM Lead": {
        "on_update": [
            "alvoraa_portal.crm_steps.on_status_change",
            # 4 Oct: a changed name or company reaches the "Lead / Deal" column on its tasks.
            "alvoraa_portal.crm_steps.refresh_task_labels",
        ],
        # Slice 082 (PRIV-5): an erased event lead leaves no Deleted Document,
        # Version or Comment copy. Does nothing for a lead without an event stamp.
        "after_delete": "alvoraa_portal.event_form.after_lead_delete",
        # ... and its assignment notices go first, or Frappe refuses the delete.
        "on_trash": "alvoraa_portal.event_form.clear_lead_notices",
    },
    # Slice 082 (SEC-6): no Guest row on User, Employee or CRM Lead - CRM's form
    # builder offers one click that would publish the staff list on a poster link.
    "Custom DocPerm": {
        "validate": "alvoraa_portal.event_form.refuse_guest_perm",
    },
    "CRM Deal": {
        "on_update": [
            "alvoraa_portal.crm_steps.on_status_change",
            # 4 Oct: a changed name or company reaches the "Lead / Deal" column on its tasks.
            "alvoraa_portal.crm_steps.refresh_task_labels",
        ],
    },
    # Slice 057, 4 Oct: the "Lead / Deal" column on every CRM Task, ours or made by
    # hand. One read of the lead or deal, only when the task is new or re-pointed.
    "CRM Task": {
        "validate": "alvoraa_portal.crm_steps.set_task_label",
        # Slice 082 (PRIV-5): a task unlinked from an event lead and deleted in
        # the same request leaves no Deleted Document or Version copy.
        "on_update": "alvoraa_portal.event_form.forget_unlinked_record",
    },
    # Slice 082 (PRIV-5): the same for the event lead's notes and call logs, which
    # CRM's "delete linked" unlinks and then deletes.
    "FCRM Note": {"on_update": "alvoraa_portal.event_form.forget_unlinked_record"},
    "CRM Call Log": {"on_update": "alvoraa_portal.event_form.forget_unlinked_record"},
    # ... and the assignment notice, whose text holds the person's name.
    "CRM Notification": {"on_update": "alvoraa_portal.event_form.forget_unlinked_record"},
    # Slice 057 (B): a message forwarded by a listed salesperson goes to AI lead
    # intake (a queued job, only after Meta's signature is checked). A site-config
    # read and nothing more for any other message.
    "WhatsApp Message": {
        "after_insert": "alvoraa_portal.ai_leads.whatsapp.on_whatsapp_message",
    },
    # Slice 066: nobody submits a grooming red on themselves, on any door.
    "Grooming Mark": {
        "before_submit": "hrms.alvoraa_hr_core.access.refuse_own_submit",
    },
    # Slice 066 (SEC-8): no comment, assignment or share on a grooming red or a
    # grooming review. One doctype-name comparison for every other row.
    "Comment": {
        "validate": "alvoraa_portal.grooming.refuse_side_record",
        # Slice 186: no copy of a Salary Slip note is kept on the slip row (the `_comments` column).
        "on_update": "alvoraa_portal.slip_notes.clear_comments_copy",
    },
    # Slice 186: the follow digest carries a slip's notes and changes. A follow for a person outside HR scope is refused.
    "Document Follow": {
        "validate": "alvoraa_portal.slip_notes.refuse_follow",
    },
    # Slice 089 (SEC-9): a leaver report is a ToDo carrying one marker field.
    # The guard refuses the reporter's edit or delete and a hand-made marked
    # ToDo; the update handler tells the reporter when a confirmer declines.
    # Every other ToDo passes through each of them on one attribute read.
    "ToDo": {
        "validate": ["alvoraa_portal.grooming.refuse_side_record",
                     "alvoraa_portal.leaver_report.guard_todo"],
        "on_trash": "alvoraa_portal.leaver_report.guard_todo",
        "on_update": "alvoraa_portal.leaver_report.on_todo_update",
    },
    "DocShare": {
        "validate": ["alvoraa_portal.grooming.refuse_side_record",
                     "alvoraa_portal.leaver_report.guard_share"],
    },
    # Slice 066, 25 Oct (security verification B2): no file, no tag on a mark.
    "File": {
        "validate": ["alvoraa_portal.grooming.refuse_side_record",
                     # Slice 188 (B1b): after Frappe tidies the parent name, a file may reach a waive-off request
                     # only through raise_waiver.
                     "alvoraa_portal.attendance_waiver.file_refuse_second"],
    },
    "Tag Link": {
        "validate": "alvoraa_portal.grooming.refuse_side_record",
    },
    # Slice 076 Part C (SEC-13): nobody approves their own expense claim, on
    # any door, whatever HR Settings says about self-approval.
    "Expense Claim": {
        "before_submit": [
            "hrms.alvoraa_hr_core.access.refuse_own_submit",
            # Slice 081 (081-SEC-3): an APPROVED claim carries its bill, on
            # every door - Desk, the REST API and a data import. On the
            # document and not in `apply_expense_claim`, because that endpoint
            # inserts with `ignore_permissions=True` and a rule written inside
            # a bypass is a rule inside a bypass.
            #
            # It fires only on an approval, and only for claims created on or
            # after the release. Both conditions are load-bearing and the
            # reasons are at `require_bill_before_submit`: a portal claim waits
            # as a DRAFT and `decide_expense` submits it for Decline as well as
            # Approve, so a bare gate would make declining impossible and would
            # strand every claim already in a queue.
            "alvoraa_portal.expense_evidence.require_bill_before_submit",
        ],
        # Review C: the claimant cannot pick their own approver (HR may).
        "validate": "alvoraa_portal.hr_api.keep_claim_approver",
        # ALV-249: HR may change the approver; see own_record_permission.
        "before_save": "alvoraa_portal.own_record_permission.drop_old_approver_share",
    },
    "Shift Request": {
        "before_save": "alvoraa_portal.own_record_permission.drop_old_approver_share",
    },
}

# ── Row-level security ───────────────────────────────────────────────────────
permission_query_conditions = {
    "Employee Checkin": "alvoraa_portal.field_app_access.checkin_query_conditions",
    # A phone record links Employee but not Company, so a Company User Permission
    # never reached it and an HR user limited to one company could list every
    # company's phones (slice 013 step 2, C-11c).
    "Alvoraa Field Device": "alvoraa_portal.field_app_access.device_query_conditions",
    # The code record and the acknowledgement record (slice 013 step 3) link
    # only Employee too, so they are scoped the same way.
    "Alvoraa App Invite": "alvoraa_portal.field_app_access.invite_query_conditions",
    "Alvoraa Notice Acknowledgement": "alvoraa_portal.field_app_access.acknowledgement_query_conditions",
    # Slice 066 (SEC-4): the records' own read gate, NOT manager_scope's User
    # Permissions - those cannot say "today", and leave a new doctype open.
    "Grooming Mark": "alvoraa_portal.grooming.mark_query_conditions",
    "Grooming Review": "alvoraa_portal.grooming.review_query_conditions",
    # Slice 088: a signed register page is the most personal thing this product
    # stores about a shop worker, so the notice is scoped by company AND branch -
    # not by the company-only helper above, which would let one store's HR person
    # list every store's signatures.
    "Alvoraa Register Notice": "alvoraa_portal.register_notice.notice_query_conditions",
    # Slice 088c: the punch-change record is scoped the same way as the notice.
    "Alvoraa Punch Change": "alvoraa_portal.register_notice.punch_change_query_conditions",
    # 088 SEC-10: this log had NO entry here, so an HR Manager of one company could
    # list every company's rows in it. Found by the slice's privacy review, and it is
    # a gap that predates 088.
    "Alvoraa Photo Access Log": "alvoraa_portal.register_notice.photo_log_query_conditions",
    # Slice 189 (her Q7): an HR person lists the joiner rows of their own companies only. The rows hold a
    # person's details and files, and until now every HR Manager of every company on a site could list all.
    "Alvoraa Joiner Submission": "alvoraa_portal.joiner_joined.row_query_conditions",
    # ALV-440: this doctype had NO entry here either, so an HR Manager of one
    # company could list every company's findings. Nothing leaked because every
    # caller in data_review.py passes item_filters by hand - one forgotten
    # argument from a leak, and ALV-440 adds a desk-bell link to these records.
    "Alvoraa Data Review Item": "alvoraa_portal.data_review.item_query_conditions",
    # ALV-516: a new money table, scoped by company from the start rather than
    # relying on whatever User Permissions a tenant happens to hold. What would
    # otherwise leak is an employee name, whether they earn overtime, and the
    # free-text reason HR typed. `Alvoraa Green Eligibility` still has no entry
    # here - that is a change to a live money path and belongs in its own slice.
    "Alvoraa Overtime Eligibility":
        "alvoraa_portal.alvoraa_portal.doctype.alvoraa_overtime_eligibility.alvoraa_overtime_eligibility.eligibility_query_conditions",
    # Slice 095 (ALV-600): stock Employee Advance let every employee read every other's request,
    # reason and amount. Own record, Loan Approver and HR Manager of the company, nobody else.
    "Employee Advance": "alvoraa_portal.advance_access.advance_query_conditions",
    # ALV-657: a loss recovery or incentive kept for a batch is hidden from everyone (the Administrator aside) until the second person confirms.
    "Additional Salary": "alvoraa_portal.advance_opening.pending_row_conditions",
    # ALV-636: HR opens only the requests and claims of the people it looks after, in the list as
    # well as by name. Frappe's own answer for an HR login (no User Permissions) is "everybody".
    "Attendance Request": "alvoraa_portal.expense_evidence.scope_query_conditions",
    "Expense Claim": "alvoraa_portal.expense_evidence.scope_query_conditions",
    # ALV-636 (security N1): a proof file's row follows its parent's scope. Added to Frappe's own File filter.
    "File": "alvoraa_portal.expense_evidence.file_query_conditions",
    # Slice 188: a waive-off request is read by its person, its raiser, an approver of its company and HR in scope.
    # Never by the person's manager unless the manager raised it.
    "Alvoraa Attendance Waiver": "alvoraa_portal.attendance_waiver.waiver_query_conditions",
    # D4: the change history of a request is read by the same people as the request.
    "Version": "alvoraa_portal.advance_access.version_query_conditions",
    "Comment": "alvoraa_portal.advance_access.comment_query_conditions",
}

has_permission = {
    # ALV-516. Both hooks, never just the query one: the row filter covers a
    # list and a report, this covers /app/<doctype>/<name> opened by guessing.
    "Alvoraa Overtime Eligibility":
        "alvoraa_portal.alvoraa_portal.doctype.alvoraa_overtime_eligibility.alvoraa_overtime_eligibility.eligibility_has_permission",
    "Employee Checkin": "alvoraa_portal.field_app_access.checkin_has_permission",
    # ALV-302: the machine role gets read and write on Shift Type, no more.
    "Shift Type": "alvoraa_portal.field_app_access.shift_type_has_permission",
    "Alvoraa Field Device": "alvoraa_portal.field_app_access.device_has_permission",
    "Alvoraa App Invite": "alvoraa_portal.field_app_access.invite_has_permission",
    "Alvoraa Notice Acknowledgement": "alvoraa_portal.field_app_access.acknowledgement_has_permission",
    # Slice 066 (SEC-4): one gate per record, the same rules as the list above.
    "Grooming Mark": "alvoraa_portal.grooming.mark_has_permission",
    "Grooming Review": "alvoraa_portal.grooming.review_has_permission",
    # ALV-266: only HR changes someone else's Employee record. See employee_field_rights.py.
    "Employee": "alvoraa_portal.employee_field_rights.employee_has_permission",
    # Slice 088: the same company-and-branch rule for one notice opened by name or
    # through the API, so a row filter on the list is not the only thing in the way.
    "Alvoraa Register Notice": "alvoraa_portal.register_notice.notice_has_permission",
    "Alvoraa Punch Change": "alvoraa_portal.register_notice.notice_has_permission",
    # Slice 100: the photo access log holds the removal reason, so one row opened by name gets the same
    # company-and-branch rule as the list. Before this a row fetched by name was not scoped at all.
    "Alvoraa Photo Access Log": "alvoraa_portal.register_notice.notice_has_permission",
    # Slice 189: the same company rule for one joiner row opened by name or through the API.
    "Alvoraa Joiner Submission": "alvoraa_portal.joiner_joined.row_has_permission",
    # ALV-440: the same company-and-branch rule for one finding opened by name,
    # so the row filter above is not the only thing in the way.
    "Alvoraa Data Review Item": "alvoraa_portal.data_review.item_has_permission",
    # Slice 100: an employee may not delete a document file. Refuses delete only; True otherwise.
    # Slice 188 adds the second: a proof bound to a waive-off request is never changed or deleted.
    "File": ["hrms.alvoraa_employee_documents.employee_documents.file_has_permission",
             "alvoraa_portal.attendance_waiver.file_has_permission"],
    "Alvoraa Attendance Waiver": "alvoraa_portal.attendance_waiver.waiver_has_permission",
    # ALV-636: the one-record half of the row filter above, and the door the proof files follow.
    "Attendance Request": "alvoraa_portal.expense_evidence.scope_has_permission",
    "Expense Claim": "alvoraa_portal.expense_evidence.scope_has_permission",
    # Slice 095 (ALV-600): the one-record half of the row filter above.
    "Employee Advance": "alvoraa_portal.advance_access.advance_has_permission",
    "Additional Salary": "alvoraa_portal.advance_opening.pending_row_has_permission",
    "Version": "alvoraa_portal.advance_access.version_has_permission",
    "Comment": "alvoraa_portal.advance_access.comment_has_permission",
}

scheduler_events = {
    "all": [
        "alvoraa_portal.scheduled_jobs.update_delivery_tracking",
        # Slice 076: hands at most two due notices to the long queue; writes
        # nothing itself. A notice goes out up to one tick after its time.
        "alvoraa_portal.announcements.send_due_announcements",
    ],
    "hourly": [
        "alvoraa_portal.scheduled_jobs.calculate_driver_ratings",
    ],
    "daily": [
        # Slice 095: an approved advance or loan nobody answered in the company's days becomes Not accepted.
        "alvoraa_portal.advance_loans.lapse_unanswered",
        # Faces have a shelf life. Deletes check-in photos past the retention
        # period the organisation set (default 90 days, 0 = keep for ever).
        # The punch, the time and the place stay - they are the record of work
        # done. Only the photo goes.
        "alvoraa_portal.field_app_photos.purge_old_checkin_photos",
        # Slice 078 (078-PRIV-6, counsel 29 Oct 2026): expires dead invite
        # links - which also deletes the row holding their clear-text key - then
        # erases what a joiner sent, on three clocks the employer sets: the
        # not-hired window, the untouched backstop, and the warning before it.
        # Nothing here is ever kept indefinitely, and legal hold wins.
        # **The only scheduled job this slice adds.**
        "alvoraa_portal.joiner_housekeeping.daily",
        # Slice 189 (counsel C3, C9): employee documents by their clock, and the end of the joiner audit trail.
        "alvoraa_portal.employee_document_retention.daily",
        "alvoraa_portal.scheduled_jobs.send_arrival_notifications",
        "alvoraa_portal.scheduled_jobs.check_compliance_alerts",
        # Pulls each tenant's error counts and scheduler state up to the control
        # plane, so a broken customer is visible before they telephone. Silent on
        # a tenant site. Titles and counts only, never tracebacks - health.py
        # explains why that line matters.
        "alvoraa_portal.health.collect_scheduled",
        # Slice 013 step 6 (US-21, US-22): the field app's clean-up. Marks
        # codes that ran out and retires their hash; deletes codes that never
        # set up a phone twelve months after they ended; checks that no stopped
        # record still holds a live secret; writes the day's counts, with no
        # names in them. Separate from the photo purge above on purpose - the
        # two answer different questions and one failing must not stop the other.
        "alvoraa_portal.field_app_housekeeping.daily",
        # Slice 066 retention: erases a leaver's grooming marks and reviews 6
        # months after the relieving date. OFF until the site config holds
        # grooming_erase_enabled = 1 - see the note above erase_daily.
        "alvoraa_portal.grooming.erase_daily",
        # Slice 081 (081-PRIV-1, OPS-15): the evidence files' three clocks -
        # a bill to the end of the 8th financial year after its claim's, a
        # day-fix file six months after the person left, and an abandoned
        # upload within a day. Legal hold wins on every pass, each pass logs
        # its own count, and the day-fix pass is OFF until the site config
        # holds alvoraa_dayfix_erase_enabled = 1. **The only scheduled work
        # this slice adds, and it is one entry in a list that already runs.**
        "alvoraa_portal.expense_evidence.daily",
    ],
    "monthly": [
        "alvoraa_portal.scheduled_jobs.generate_monthly_scorecards",
        # Counts every tenant's employees and pack users for the month just
        # ended. Returns silently on a tenant site - only the control plane has
        # anything to count. See usage.py.
        "alvoraa_portal.usage.collect_scheduled",
    ],
    # Slice 012: 06:30 site time, after overnight device sync and auto attendance.
    # Only queues the job on the long queue (a cron entry runs on default).
    # Finds doubtful attendance days and figures whose data needs review.
    "cron": {
        "30 6 * * *": [
            "alvoraa_portal.data_review.enqueue_morning_checks",
        ],
        # Slice 104: the daily held-day reminder. Only queues one job per company on the long queue.
        "0 7 * * *": [
            "alvoraa_portal.held_reminders.enqueue_daily",
        ],
        # Goal check-ins: the due bell, the 7-day nudge, the HR notice. Only queues one job per company on the long queue.
        "15 7 * * *": [
            "alvoraa_portal.goal_checkins.enqueue_daily",
        ],
        # Slice 043: enquiry emails into CRM leads. Returns before any query on a
        # site that has not switched it on; 25 emails at most per run (OPS-2).
        "*/5 * * * *": [
            "alvoraa_portal.ai_leads.intake.sweep",
            # Slice 201: the phone-notification check. Returns before any query unless somebody has opted in.
            "alvoraa_portal.web_push.enqueue_check",
        ],
        # Slice 043: fetch intake mailboxes every minute (Frappe fetches all mail
        # every ten). Each new email then goes to the AI at once (on_new_email).
        # Returns before any query on a site that has not switched intake on.
        "* * * * *": [
            "alvoraa_portal.ai_leads.intake.pull_intake_mailboxes",
        ],
        # Slice 057 (C): the founders' CRM summary, 09:00 site time. Returns
        # before any query unless the site config names a recipient.
        "0 9 * * *": [
            "alvoraa_portal.crm_summary.send_daily",
        ],
    },
}


# ── Attendance corrections: the field's own option list, and the review fields
#
# after_migrate rather than the `baseline` seeder: baseline seeds NEW tenants
# only, so every site already live would never have received these - including
# the one the missing "forgot to punch in" reason was reported on. Both calls
# are idempotent.
after_migrate = [
    "alvoraa_portal.attendance_correction.after_migrate",
    # The photo, GPS accuracy and offline columns on Employee Checkin. Same
    # reasoning as the line above: sites already live never get a baseline run.
    "alvoraa_portal.field_checkin.after_migrate",
    # ALV-338: the pin and radius fields on Branch, where missing.
    "alvoraa_portal.branch_geofence.after_migrate",
    # A branch on attendance, leave, claims and the rest, so location HR's
    # Branch permission applies to them (slice 011). See branch_scope.py.
    "alvoraa_portal.branch_scope.after_migrate",
    # Slice 012: indexes for the scoped figures, then the first data check.
    # Must stay AFTER branch_scope - two of the indexes need its column.
    "alvoraa_portal.data_review.after_migrate",
    # Slice 013 step 2: the field app's switches on HR Settings.
    "alvoraa_portal.field_app_settings.after_migrate",
    # Slice 187: an index on tabSessions.user, re-made by every migrate (a Frappe
    # upgrade may rebuild that core table). See the function's docstring.
    "alvoraa_portal.field_app_portal_bridge.ensure_sessions_user_index",
    # Slice 013 step 5: the field app section on the Employee form.
    "alvoraa_portal.field_app_desk.after_migrate",
    # 059: the salary working's link in the Payroll menu. The Payroll
    # workspace is a STANDARD one shipped by Frappe HR, so every upgrade
    # re-imports its file and replaces the record - a link added by hand
    # disappears silently at the next upgrade. Re-applied here instead.
    "alvoraa_portal.payroll_menu.after_migrate",
    # ALV-487: change tracking on Salary Slip, so an after-submit rewrite of a
    # payslip line's working is recorded with who and when. Frappe HR leaves
    # `condition` and `formula` open after submission while sealing `amount`, and
    # it was measured on 28 Nov 2026 that such a change writes nothing anywhere.
    # Configuration, not code - one Property Setter. See salary_slip_history.py.
    "alvoraa_portal.salary_slip_history.after_migrate",
    # The reporting lines that already existed when manager review arrived, and
    # any that drifted through a direct database write. The doc_event above
    # keeps them right from here on.
    "alvoraa_portal.manager_scope.after_migrate",
    # Slice 166/167: LMS and Helpdesk ship with public defaults (guest course
    # access, a public jobs board, guest ticket creation). provision_tenant.sh
    # already applies the safe values right after each app installs, but this
    # is the safety net for a site where either app reaches a site by some
    # other path - a no-op on every site until the app is actually installed,
    # and a no-op forever after the one-time write. See lms_defaults.py and
    # helpdesk_defaults.py for why this never flips a value HR chose back.
    "alvoraa_portal.lms_defaults.after_migrate",
    "alvoraa_portal.helpdesk_defaults.after_migrate",
    # Slice 081: the legal-hold flag on Expense Claim and Attendance Request,
    # the same Custom Field `branch_scope.after_migrate` already puts on those
    # two doctypes; and the day the bill rule starts applying, set once. On
    # migrate AND on install, because a site built with `bench install-app`
    # never runs a migrate. See expense_evidence.after_migrate.
    "alvoraa_portal.expense_evidence.after_migrate",
    # Slice 059: the columns the pay-rule engine writes each day's verdict
    # into. The engine and its tests were committed without them, and nothing
    # noticed because both its hooks return early on a company with no rule
    # set - which, until DTC's exists, is every company. See payroll_fields.py.
    "alvoraa_portal.payroll_fields.after_migrate",
    # Slice 085 (ALV-392): the Held status and the fields behind it. Both lists,
    # because a site built with `bench install-app` never runs a migrate.
    "alvoraa_portal.held_day.after_migrate",
    "alvoraa_portal.punch_fix.after_migrate",
    # ALV-592: whether a company shows salary slips to its own employees. Both
    # lists, for the same reason as the two above.
    "alvoraa_portal.payslip_sharing.after_migrate",
    # Slice 194: the Absence Follow-up tick on Company. Both lists, as above.
    "alvoraa_portal.absent_without_leave.after_migrate",
    # Slice 088: the link from a changed day to the printed page the employee signed,
    # for the staff who have no app. AFTER punch_fix, because it is inserted after that
    # module's `alvoraa_replaces` field, and a Custom Field with an `insert_after` naming
    # a field that does not exist yet lands at the bottom of the form instead.
    "alvoraa_portal.register_notice.after_migrate",
    # Slice 088c: the reason Select on Employee Checkin. After register_notice so the
    # DocType exists; a no-op until it does.
    "alvoraa_portal.punch_change.after_migrate",
    "alvoraa_portal.day_change.after_migrate",
    # Slice 057, 4 Oct: the "Lead / Deal" column on CRM Task. A no-op without CRM.
    # ALV-194: the link from a Job Opening back to the seat it is filling, so
    # the chart can say "this hole is being recruited for" rather than only
    # "this hole". A no-op until Frappe HR is installed. See org_job_link.py.
    "alvoraa_portal.org_job_link.after_migrate",
    "alvoraa_portal.crm_steps.ensure_task_label_field",
    # Slice 080: the "Alternative number" field. Before the line below, so the
    # field exists by the time field rights are applied. See alternative_number.py.
    "alvoraa_portal.alternative_number.after_migrate",
    # ALV-495: the SECOND emergency contact (name, relation, phone) on Employee.
    # Here too it must come before field rights are applied. The three are
    # permlevel 0 on purpose - the employee edits them later from the portal, so
    # they are NOT on employee_field_rights.LEVEL_2. See second_emergency_contact.py.
    "alvoraa_portal.second_emergency_contact.after_migrate",
    # ALV-469: the two org fields and the Gig Worker / Freelancer types. See org_label.py.
    "alvoraa_portal.org_label.after_migrate",
    # Slice 089: the one Custom Field on ToDo (writes only what is missing).
    "alvoraa_portal.leaver_report.after_migrate",
    # ALV-215 (063 SEC-17): job, pay and approver fields HR-only (level 2), bank
    # and ID fields HR Manager only (level 1). Re-applied every migrate, so a
    # reset in Role Permission Manager is put right. See employee_field_rights.py.
    "alvoraa_portal.employee_field_rights.apply",
    # Slice 076 Part C: the birthdays switch (ships off), the opt-out tick and
    # the expense decline reason. See home_people.py.
    "alvoraa_portal.home_people.after_migrate",
    # ALV-318: the sentence on the joiner role saying what it is for, so the next
    # person reading a role list does not tick it out of curiosity. It lives in
    # `make_role`, which 079's patch already ran on every live site - and a patch
    # never runs twice, so without this line no existing tenant would get it.
    # Safe to run every migrate.
    "alvoraa_portal.joiner_invite.make_role",
    # Slice 082: the five event-form fields on CRM Lead. A no-op without CRM.
    "alvoraa_portal.event_form.ensure_fields",
    # Slice 090: the Leadership role, with no Desk access. Last in the list, so
    # nothing that names the role runs after it and puts Desk access back.
    "alvoraa_portal.people_trends.make_role",
    # Slice 095: Loan Approver (WITH Desk access, the one role here that keeps it), the
    # advance and loan fields, two salary components, and the Employee Advance rights.
    "alvoraa_portal.advance_loans.after_migrate",
    # ALV-752: the eight Salary Components the slip's attendance deduction lines use. Both lists.
    "alvoraa_portal.payroll_slip.make_line_components",
    # Goal check-ins: the rhythm field on Company. Both lists, because a fresh install never runs a migrate.
    "alvoraa_portal.goal_checkins.after_migrate",
    # Slice 201: the phone-notification switch and "last good send" on Company. Both lists, because a fresh install never runs a migrate.
    "alvoraa_portal.web_push.after_migrate",
    # Slice 189 / ALV-766: Joiner CV, Joiner offer letter and Joiner interview documents, marked HR only. Both lists.
    "alvoraa_portal.joiner_joined.make_the_hr_only_types",
    # Slice 189: only a System Manager sets the retention clocks, also on a site whose own permission rows hide the JSON's.
    "alvoraa_portal.employee_document_retention.let_system_managers_set_the_clocks",
    # Slice 188: the Attendance Waiver Approver role, no Desk access, held by nobody. Last, so nothing after it
    # gives Desk access back.
    "alvoraa_portal.attendance_waiver.make_role",
]

# Slice 057, 4 Oct: CRM installed after this app gets the "Lead / Deal" column at once.
# Slice 082: and the five event-form fields on CRM Lead.
after_app_install = [
    "alvoraa_portal.crm_steps.on_app_install",
    "alvoraa_portal.event_form.on_app_install",
]

# And on a fresh install, which never runs a migrate. Without this a brand new
# tenant has no review columns at all, and every correction fails on "Unknown
# column alvoraa_review_status". CI is what found it - it builds its site with
# `bench install-app` and nothing else.
after_install = [
    # Slice 079: the Alvoraa Joiner role. The patch that makes it cannot reach a
    # site built from scratch - Frappe marks patches done at install - so a new
    # tenant had no role and every joiner invite refused. See joiner_invite.make_role.
    "alvoraa_portal.joiner_invite.make_role",
    "alvoraa_portal.attendance_correction.after_migrate",
    "alvoraa_portal.field_checkin.after_migrate",
    # ALV-338: the pin and radius fields on Branch, where missing.
    "alvoraa_portal.branch_geofence.after_migrate",
    "alvoraa_portal.branch_scope.after_migrate",
    # Slice 012: indexes only - a new site has no data to check. After branch_scope.
    "alvoraa_portal.data_review.after_install",
    # Slice 025: the Alvoraa logo, so a brand new tenant is branded before anyone
    # logs in - no upload, no docker cp, nothing to copy at provisioning time.
    # provision_tenant.sh already runs `install-app alvoraa_portal`, so this is the
    # one place it needs to live. Deliberately NOT in after_migrate: see brand.py
    # and baseline.py on why a default a tenant may change is applied once.
    "alvoraa_portal.brand.after_install",
    # Slice 013 step 2: the field app's switches on HR Settings.
    "alvoraa_portal.field_app_settings.after_migrate",
    # Slice 187: an index on tabSessions.user, re-made by every migrate (a Frappe
    # upgrade may rebuild that core table). See the function's docstring.
    "alvoraa_portal.field_app_portal_bridge.ensure_sessions_user_index",
    # Slice 013 step 5: the field app section on the Employee form.
    "alvoraa_portal.field_app_desk.after_migrate",
    # 059: the salary working's link in the Payroll menu. The Payroll
    # workspace is a STANDARD one shipped by Frappe HR, so every upgrade
    # re-imports its file and replaces the record - a link added by hand
    # disappears silently at the next upgrade. Re-applied here instead.
    "alvoraa_portal.payroll_menu.after_migrate",
    # ALV-487: change tracking on Salary Slip, so an after-submit rewrite of a
    # payslip line's working is recorded with who and when. Frappe HR leaves
    # `condition` and `formula` open after submission while sealing `amount`, and
    # it was measured on 28 Nov 2026 that such a change writes nothing anywhere.
    # Configuration, not code - one Property Setter. See salary_slip_history.py.
    "alvoraa_portal.salary_slip_history.after_migrate",
    # The reporting lines that already existed when manager review arrived, and
    # any that drifted through a direct database write. The doc_event above
    # keeps them right from here on.
    "alvoraa_portal.manager_scope.after_migrate",
    # ALV-149: a new tenant's app name is "Alvora HRMS", not Frappe's default.
    # Same once-only reasoning as brand.after_install above.
    "alvoraa_portal.brand_text.after_install",
    # Slice 081 / ALV-312: the legal-hold flag on Expense Claim and Attendance
    # Request, and the day the bill rule starts applying. Its own docstring and
    # its `after_migrate` entry both say "on migrate AND on install", and it was
    # only in `after_migrate` - so provision_tenant.sh, which runs `install-app`
    # and never a migrate, left a new tenant with no legal-hold field at all and
    # took the cutoff from the next release instead of from its install date.
    # After branch_scope above, which creates `alvoraa_branch` on these same two
    # doctypes. Safe to run again, so being in both lists costs nothing.
    "alvoraa_portal.expense_evidence.after_migrate",
    # ALV-174: outgoing email stops saying "Sent via ERPNext" and gets the
    # Alvora lockup in its header, from a tenant's first email onward. Safe to
    # run again later (a patch does, on migrate) if the sending Email Account
    # is set up after this point - apply() is idempotent either way.
    # Slice 059: the columns the pay-rule engine writes each day's verdict
    # into. The engine and its tests were committed without them, and nothing
    # noticed because both its hooks return early on a company with no rule
    # set - which, until DTC's exists, is every company. See payroll_fields.py.
    "alvoraa_portal.payroll_fields.after_migrate",
    # Slice 085 (ALV-392): the Held status and the fields behind it. Both lists,
    # because a site built with `bench install-app` never runs a migrate.
    "alvoraa_portal.held_day.after_migrate",
    "alvoraa_portal.punch_fix.after_migrate",
    # ALV-592: whether a company shows salary slips to its own employees. Both
    # lists, for the same reason as the two above.
    "alvoraa_portal.payslip_sharing.after_migrate",
    # Slice 194: the Absence Follow-up tick on Company. Both lists, as above.
    "alvoraa_portal.absent_without_leave.after_migrate",
    # Slice 088: the link from a changed day to the printed page the employee signed,
    # for the staff who have no app. AFTER punch_fix, because it is inserted after that
    # module's `alvoraa_replaces` field, and a Custom Field with an `insert_after` naming
    # a field that does not exist yet lands at the bottom of the form instead.
    "alvoraa_portal.register_notice.after_migrate",
    # Slice 088c: the reason Select on Employee Checkin. After register_notice so the
    # DocType exists; a no-op until it does.
    "alvoraa_portal.punch_change.after_migrate",
    "alvoraa_portal.day_change.after_migrate",
    # ALV-194: the link from a Job Opening back to the seat it is filling, so
    # the chart can say "this hole is being recruited for" rather than only
    # "this hole". A no-op until Frappe HR is installed. See org_job_link.py.
    "alvoraa_portal.org_job_link.after_migrate",
    "alvoraa_portal.email_brand.after_install",
    # Slice 080: same as after_migrate, and this is the half that matters - a
    # patch would never run here, so a new tenant would not have the field.
    "alvoraa_portal.alternative_number.after_migrate",
    # ALV-495: same as after_migrate, and for the same reason - a new tenant
    # whose HR ticks the second emergency contact must not be reading a column
    # that does not exist. See second_emergency_contact.py.
    "alvoraa_portal.second_emergency_contact.after_migrate",
    # ALV-469: the two org fields and the Gig Worker / Freelancer types. See org_label.py.
    "alvoraa_portal.org_label.after_migrate",
    # Slice 089: the one Custom Field on ToDo (writes only what is missing).
    "alvoraa_portal.leaver_report.after_migrate",
    # ALV-215: same as after_migrate - a new tenant must not start open.
    "alvoraa_portal.employee_field_rights.apply",
    # Slice 076: the Notice Sender role without desk access. Frappe makes it
    # WITH desk access while syncing the Announcement permissions; this runs
    # after that. Live sites get the same from the notice_sender_role patch.
    "alvoraa_portal.announcements.make_role",
    # Slice 076 Part C: same three fields as after_migrate.
    "alvoraa_portal.home_people.after_migrate",
    # Slice 082: the event-form fields, for a site that had CRM before this app.
    # A no-op without CRM; after_app_install covers CRM arriving later.
    "alvoraa_portal.event_form.ensure_fields",
    # Slice 090: the Leadership role, with no Desk access. Last in the list, so
    # nothing that names the role runs after it and puts Desk access back.
    "alvoraa_portal.people_trends.make_role",
    # Slice 095: same as after_migrate - a fresh install never runs a migrate.
    "alvoraa_portal.advance_loans.after_migrate",
    # ALV-752: the eight Salary Components the slip's attendance deduction lines use. Both lists.
    "alvoraa_portal.payroll_slip.make_line_components",
    # Goal check-ins: the rhythm field on Company. Both lists, because a fresh install never runs a migrate.
    "alvoraa_portal.goal_checkins.after_migrate",
    # Slice 201: the phone-notification switch and "last good send" on Company. Both lists, because a fresh install never runs a migrate.
    "alvoraa_portal.web_push.after_migrate",
    # Slice 189 / ALV-766: Joiner CV, Joiner offer letter and Joiner interview documents, marked HR only. Both lists.
    "alvoraa_portal.joiner_joined.make_the_hr_only_types",
    # Slice 189: only a System Manager sets the retention clocks, also on a site whose own permission rows hide the JSON's.
    "alvoraa_portal.employee_document_retention.let_system_managers_set_the_clocks",
    # Slice 188: the Attendance Waiver Approver role, no Desk access, held by nobody. Last, so nothing after it
    # gives Desk access back.
    "alvoraa_portal.attendance_waiver.make_role",
]

# ALV-215 step B: the Promotion / Transfer field picker returned any Employee
# field, bank number included, ignoring field levels. Ours checks the level and
# then calls the upstream function unchanged.
# One dict only. A second `override_whitelisted_methods = {...}` later in this
# file would replace this one and silently drop the override above.
override_whitelisted_methods = {
    "hrms.hr.utils.get_employee_field_property": "alvoraa_portal.employee_field_rights.get_employee_field_property",
    # ALV-232: Frappe hands a System User "/desk" after a password change, and
    # every staff account is a System User. The wrapper calls Frappe's function
    # unchanged and only swaps the path it returns. See auth.update_password.
    "frappe.core.doctype.user.user.update_password": "alvoraa_portal.auth.update_password",
    # Slice 088d: the two stock tools that mark days with nowhere to ask a reason. Refused up
    # front while notices are on, because the stock bulk loop swallows every error and then
    # prints "Attendance marked successfully". Otherwise they call the stock function unchanged.
    "hrms.hr.doctype.attendance.attendance.mark_bulk_attendance": "alvoraa_portal.day_change.mark_bulk_attendance",
    "hrms.hr.doctype.employee_attendance_tool.employee_attendance_tool.mark_employee_attendance": "alvoraa_portal.day_change.mark_employee_attendance",
    # Slice 100: zip_files hands out any file the caller can read in one download.
    # BOTH names: Frappe's own hook maps the old name to the new one, but the
    # override lookup is one name, once.
    "frappe.core.api.file.zip_files": "alvoraa_portal.employee_documents_read.zip_files",
    "frappe.core.doctype.file.file.zip_files": "alvoraa_portal.employee_documents_read.zip_files",
    # Slice 095 (ALV-600): hrms' get_advances ran a raw query for any employee id and checked nothing.
    "hrms.hr.doctype.expense_claim.expense_claim.get_advances": "alvoraa_portal.advance_access.get_advances",
    # Slice 095 (N1): the Employee form's Connections count read "Employee Advance: 1" to anybody who could open the form.
    "frappe.desk.notifications.get_open_count": "alvoraa_portal.advance_access.get_open_count",
    # Slice 095 (B-1): the two doors the Employee form really uses. get_open_count above is only the stock default.
    "hrms.overrides.employee_master.get_timeline_data": "alvoraa_portal.advance_access.get_timeline_data",
    "frappe.desk.form.linked_with.get_submitted_linked_docs": "alvoraa_portal.advance_access.get_submitted_linked_docs",
    # Slice 095 (F4): the stock Payment button on Employee Advance. Expense Claim and Leave Encashment use the same method and pass through.
    "hrms.overrides.employee_payment_entry.get_payment_entry_for_employee": "alvoraa_portal.advance_loans.get_payment_entry_for_employee",
    # Slice 095 (F-3): a loan is taken monthly, never whole in one month.
    "hrms.hr.doctype.employee_advance.employee_advance.create_return_through_additional_salary": "alvoraa_portal.advance_loans.create_return_through_additional_salary",
    # Slice 186 (ALV-708): the notes and change history of a Salary Slip are HR-only. Frappe's timeline readers use
    # get_all, which no permission hook can narrow, so each door is wrapped. Same signatures as Frappe's; one test pins them.
    "frappe.desk.form.load.getdoc": "alvoraa_portal.slip_notes.getdoc",
    "frappe.desk.form.load.get_docinfo": "alvoraa_portal.slip_notes.get_docinfo",
    "frappe.desk.form.load.get_communications": "alvoraa_portal.slip_notes.get_communications",
    "frappe.desk.form.save.savedocs": "alvoraa_portal.slip_notes.savedocs",
    "frappe.desk.form.save.cancel": "alvoraa_portal.slip_notes.cancel",
    "frappe.desk.form.save.discard": "alvoraa_portal.slip_notes.discard",
    "frappe.desk.form.activity.get_activity_timeline": "alvoraa_portal.slip_notes.get_activity_timeline",
    "frappe.desk.form.activity.get_more_email_activities": "alvoraa_portal.slip_notes.get_more_email_activities",
    "frappe.desk.form.activity.get_more_milestone_activities": "alvoraa_portal.slip_notes.get_more_milestone_activities",
    "frappe.realtime.has_permission": "alvoraa_portal.slip_notes.has_permission",
    # Other apps import Frappe's get_docinfo by name, which makes a second URL for the same function.
    # Frappe looks overrides up by URL text, so each of those names needs its own entry (the pin test finds new ones).
    "crm.api.activities.get_docinfo": "alvoraa_portal.slip_notes.get_docinfo",
    "india_compliance.gst_india.utils.get_docinfo": "alvoraa_portal.slip_notes.get_docinfo",
    "india_compliance.gst_india.utils.e_waybill.get_docinfo": "alvoraa_portal.slip_notes.get_docinfo",
    # The test modules of frappe and erpnext do the same, and ship in every bench, so a URL reaches them (proven: 200 with the note).
    "erpnext.tests.test_zform_loads.getdoc": "alvoraa_portal.slip_notes.getdoc",
    "frappe.core.doctype.doctype.test_doctype.getdoc": "alvoraa_portal.slip_notes.getdoc",
    "frappe.desk.doctype.system_health_report.test_system_health_report.getdoc": "alvoraa_portal.slip_notes.getdoc",
    "frappe.tests.test_fixture_import.savedocs": "alvoraa_portal.slip_notes.savedocs",
    "frappe.tests.test_form_load.get_docinfo": "alvoraa_portal.slip_notes.get_docinfo",
    "frappe.tests.test_form_load.getdoc": "alvoraa_portal.slip_notes.getdoc",
    "frappe.tests.test_permissions.getdoc": "alvoraa_portal.slip_notes.getdoc",
    "frappe.tests.test_virtual_doctype.savedocs": "alvoraa_portal.slip_notes.savedocs",
}

# ── Replace one upstream method wholesale, not monkeypatch it (ALV-174) ────
# CRM's own invitation email hardcodes "Frappe CRM" in the SUBJECT (Python, not
# a template) and in the body (a template that never reads the `title` it is
# passed) - see overrides/crm_invitation.py for why a template override cannot
# fix this and `override_doctype_class` is the right mechanism instead.
override_doctype_class = {
    "CRM Invitation": "alvoraa_portal.overrides.crm_invitation.AlvoraCRMInvitation",
    # Slice 087: three stock blocks a punch fix cannot get past (see the file).
    "Attendance Request": "alvoraa_portal.overrides.attendance_request.AlvoraAttendanceRequest",
    # ALV-475: HR's approved punch fix has no location to give (see the file).
    "Employee Checkin": "alvoraa_portal.overrides.employee_checkin.AlvoraEmployeeCheckin",
    # Slice 186: a refused automatic follow must not fail the slip's save (see the file).
    "Salary Slip": "alvoraa_portal.overrides.salary_slip.AlvoraSalarySlip",
    # ALV-724: the whole-site cache clear waits until after the commit, so an Employee
    # save stops rebuilding the cache it just emptied. See the file.
    "Employee": "alvoraa_portal.overrides.employee.AlvoraEmployee",
}
