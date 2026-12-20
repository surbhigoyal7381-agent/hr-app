app_name = "alvoraa_goals"
app_title = "Alvora Goals"
app_publisher = "AllAboutHR"
app_description = "Cascaded goal management with evidence-based progress tracking"
app_email = "support@alvoraa.co"
app_license = "MIT"
required_apps = ["frappe/hrms"]

doc_events = {
    "Individual Goal": {
        "validate": "alvoraa_goals.controllers.goal.validate_individual_goal",
        "after_insert": "alvoraa_goals.controllers.goal.after_insert_goal",
        "before_submit": "alvoraa_goals.controllers.goal.before_submit_goal",
        "on_submit": "alvoraa_goals.controllers.goal.on_submit_goal",
        # Slice 010 group D: while an open review holds the Objective, its
        # definition is locked (before_validate runs even with ignore_validate),
        # it cannot be deleted, and a fact change reaches the review's copy.
        "before_validate": [
            "alvoraa_goals.review_items.enforce_definition_lock",
            # ALV-692: nobody approves their own reading or sets their own score.
            "alvoraa_goals.controllers.approval_lock.refuse_self_approval",
            "alvoraa_goals.kra_scoring.refuse_changes_after_approval",   # slice 178: SEC-5
        ],
        "before_update_after_submit": [
            "alvoraa_goals.review_items.enforce_definition_lock",
            "alvoraa_goals.controllers.approval_lock.refuse_self_approval",
            "alvoraa_goals.kra_scoring.refuse_changes_after_approval",
        ],
        "on_trash": [
            "alvoraa_goals.review_items.refuse_delete_while_held",
            "alvoraa_goals.kra_scoring.refuse_delete_after_readings",
        ],
        "on_update": "alvoraa_goals.review_items.refresh_copies_of",
        # Fix round (security review M2; code review minor 7): a held Objective
        # keeps its name, copies follow a rename, and a submitted Objective's
        # facts reach its copies too.
        "before_rename": "alvoraa_goals.review_items.refuse_rename_while_held",
        "after_rename": "alvoraa_goals.review_items.follow_rename",
        "on_update_after_submit": "alvoraa_goals.review_items.refresh_copies_of",
    },
    "Goal Evidence": {
        "before_validate": "alvoraa_goals.controllers.approval_lock.refuse_row_save",   # ALV-692: no stand-alone row save
        "on_trash": "alvoraa_goals.controllers.approval_lock.refuse_row_save",
        "before_insert": "alvoraa_goals.controllers.evidence.validate_evidence",
        "after_insert": "alvoraa_goals.controllers.evidence.after_insert_evidence",
    },
    "KPI Progress Log": {
        "before_validate": "alvoraa_goals.controllers.approval_lock.refuse_row_save",   # ALV-692
        "on_trash": "alvoraa_goals.controllers.approval_lock.refuse_row_save",
    },
    "Goal Progress Update": {
        "before_validate": "alvoraa_goals.controllers.approval_lock.refuse_row_save",   # ALV-692
        "on_trash": "alvoraa_goals.controllers.approval_lock.refuse_row_save",
    },
    "KPI": {
        "validate": "alvoraa_goals.controllers.kpi.validate_kpi",
        # Slice 010 group D: the same review lock, delete rule and copy refresh.
        # Phase 3 adds the rating guard after the lock: nobody writes a rating on
        # the live KPI any more (SEC-2).
        "before_validate": [
            "alvoraa_goals.review_items.enforce_definition_lock",
            "alvoraa_goals.controllers.kpi.refuse_rating_changes",
            "alvoraa_goals.controllers.approval_lock.refuse_self_approval",   # ALV-692
            "alvoraa_goals.kra_scoring.refuse_changes_after_approval",   # slice 178: SEC-5
        ],
        "on_trash": [
            "alvoraa_goals.review_items.refuse_delete_while_held",
            "alvoraa_goals.kra_scoring.refuse_delete_after_readings",
        ],
        # Slice 178: a measure's approval, add or cancel moves its objective's stored figure (By KRA cycles only).
        "on_update": [
            "alvoraa_goals.review_items.refresh_copies_of",
            "alvoraa_goals.kra_scoring.on_kpi_change",
        ],
        "after_delete": "alvoraa_goals.kra_scoring.on_kpi_change",
        # Fix round (security review M2): a held KPI keeps its name; copies follow a rename.
        "before_rename": "alvoraa_goals.review_items.refuse_rename_while_held",
        "after_rename": "alvoraa_goals.review_items.follow_rename",
    },
    # Slice 178: how a cycle is scored is fixed at creation and cannot be forged.
    "Appraisal Cycle": {
        "validate": "alvoraa_goals.kra_scoring.guard_scoring_mark",
    },
    # Slice 010 group D: the three review settings accept only their own choices.
    "HR Settings": {
        "validate": "alvoraa_goals.review_items.validate_hr_settings",
    },
}

# ── Row-level scoping ─────────────────────────────────────────────────────
# Doctype permissions grant the Employee role read on the whole table; these
# narrow each query to the caller's own rows (plus their direct reports').
permission_query_conditions = {
    "Individual Goal": "alvoraa_goals.permissions.individual_goal_query",
    "KPI":             "alvoraa_goals.permissions.kpi_query",
    "Goal Progress Audit Log": "alvoraa_goals.permissions.goal_progress_audit_log_query",   # ALV-713
    # ALV-663: no Desk or REST read of anyone's check-ins; the portal endpoints are the only door.
    "Goal Check-In":   "alvoraa_goals.permissions.goal_checkin_query",
    # Slice 010 group D (SEC-27): HR's desk follows the portal's stage rule.
    "Alvoraa Appraisal Extension": "alvoraa_goals.permissions.appraisal_extension_query",
    # Slice 010 group D fix round (security review B1, M4): a review's change
    # history and audit notes, and HRMS Appraisal scores, follow the same rule.
    # Frappe adds these to its own rules for the core doctypes; rows about any
    # other doctype are untouched.
    "Version": "alvoraa_goals.permissions.version_query",
    "Comment": "alvoraa_goals.permissions.comment_query",
    "Appraisal": "alvoraa_goals.permissions.appraisal_query",
}

has_permission = {
    "Individual Goal": "alvoraa_goals.permissions.has_employee_permission",
    "KPI":             "alvoraa_goals.permissions.has_employee_permission",
    "Goal Progress Audit Log": "alvoraa_goals.permissions.has_goal_progress_audit_log_permission",   # ALV-713
    "Goal Check-In":   "alvoraa_goals.permissions.has_goal_checkin_permission",   # ALV-663
    # Slice 010 group D (SEC-27): read by stage and company; desk writes refused.
    "Alvoraa Appraisal Extension": "alvoraa_goals.permissions.has_appraisal_extension_permission",
    # Slice 010 group D fix round (security review B1, M4).
    "Version": "alvoraa_goals.permissions.has_review_history_permission",
    "Comment": "alvoraa_goals.permissions.has_review_history_permission",
    "Appraisal": "alvoraa_goals.permissions.has_appraisal_permission",
}

scheduler_events = {
    "hourly": [
        "alvoraa_goals.scheduled_jobs.recalculate_all_progress",
    ],
    "daily": [
        "alvoraa_goals.scheduled_jobs.check_cascade_alignment",
        "alvoraa_goals.scheduled_jobs.send_progress_reminders",
        # Slice 010 group D (R9): remind HR from day 15 when open reviews still lock items.
        "alvoraa_goals.review_items.remind_hr_of_held_items",
    ],
}

fixtures = ["Evidence Validator"]

# Slice 010 group D: the review settings on HR Settings. On install too, because
# a site built with `bench install-app` never runs a migrate.
after_migrate = [
    "alvoraa_goals.review_items.after_migrate",
]

after_install = [
    "alvoraa_goals.review_items.after_migrate",
]

doctype_js = {
    "Shift Request": "public/js/shift_request.js",
}

