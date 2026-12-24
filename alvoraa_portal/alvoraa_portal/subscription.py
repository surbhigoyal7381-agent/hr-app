"""Alvoraa subscription plans — the single source of truth.

Everything Frappe HR does is an Alvoraa HR feature. Everything ERPNext does is
available only on the Custom plan. See MODULE_ACCESS_STRATEGY.md.

Before this file the plan definition existed in THREE places: `_preset_map` twice
in tenant_api.py and `MODULE_PRESETS` in the admin page's JavaScript. Three copies
of a pricing decision is three chances to disagree.

How a feature is switched off, and why it takes more than one mechanism:

    module_defs   hide it from the Frappe desk (a Module Profile blocks these).
                  UI ONLY - blocking Payroll removes the sidebar entry but does
                  NOT stop /api/resource/Salary Slip.
    roles         the actual boundary. Withhold these and the server refuses.
    app           our own apps only; if it is not installed the doctypes do not
                  exist. The strongest gate, but unavailable for anything inside
                  hrms or erpnext.

Two facts from the running site constrain this:

  * Recruitment has NO Module Def of its own - Job Opening, Job Applicant and
    Interview all live in the `HR` module - so it can only be gated by roles.
    Blocking a module would take Core HR with it.
  * Frappe HR DEPENDS on ERPNext: payroll posts Journal Entries, expenses link
    Supplier and Bank Account, payroll reads Timesheet. ERPNext can never be
    uninstalled on any plan, so it is hidden, never removed.
"""

import functools

import frappe
from frappe import _

# ── Alvoraa HR features ──────────────────────────────────────────────────────
# `required` features cannot be switched off on any plan.
#
# `opt_in` features are OFF everywhere until somebody switches them on for a
# named tenant. Mark anything new with it.
#
# The reason is that we deploy one image to every tenant at once. Without this,
# adding a feature to the registry hands it to everyone the moment the container
# restarts - including tenants on a plan that never included it, and customers
# who have not asked for it, seen it, or been trained on it. A module appearing
# in someone's desk overnight is not a gift; it is a support call, and sometimes
# a compliance question about who could see what.
#
# It closes the two ways a new feature used to leak on. A site with no recorded
# feature list falls back to "everything the registry has", and a plan bundle
# like enterprise is defined the same way. Both now mean "everything except what
# is opt-in", so the fallback keeps its job - never locking an existing tenant
# out - without quietly handing out things nobody bought.
#
# Switching one on is one tick in the admin console, which writes the key into
# that tenant's own feature list. Explicit always wins: a tenant who has been
# given an opt-in feature keeps it.

FEATURES = {
    "portal": {
        "desc": "Self-service app for every employee",
        "icon": "📱",
        "label": "Employee Portal",
        "required": True,
        "app": "alvoraa_portal",
        "module_defs": ["Alvoraa Portal"],
    },
    "leaves": {
        "desc": "Applications, allocations, policies, encashment",
        "icon": "🌴",
        "label": "Leaves",
        "required": True,
        "workspaces": ["Leaves"],
        "module_defs": ["HR"],
    },
    "attendance": {
        "desc": "Shifts, check-ins, regularisation",
        "icon": "🕑",
        "label": "Shift & Attendance",
        "required": True,
        "workspaces": ["Shift & Attendance"],
        # Alvoraa HR Core holds shared HR plumbing (access helpers, the attendance
        # score) and one doctype, Appraisal Cycle Exempt Grade. It used to be
        # claimed only by the opt-in `attendance_scoring` feature, so it was
        # blocked on every tenant that had not been given that feature. Since
        # 26 Sep 2026 attendance scoring is an Organisation Settings switch, not
        # a feature, so the module is claimed here, by a required feature: it is
        # never hidden by the deny-by-default sync, on any plan.
        "module_defs": ["HR", "Alvoraa HR Core"],
    },
    "expenses": {
        "desc": "Expense claims, advances, travel",
        "icon": "🧾",
        "label": "Expenses",
        "required": True,
        "workspaces": ["Expenses"],
        "module_defs": ["HR"],
    },
    "hr_setup": {
        "desc": "Holiday lists, HR policy, settings",
        "icon": "⚙️",
        "label": "HR Setup",
        "required": True,
        "workspaces": ["HR Setup"],
        "module_defs": ["HR"],
    },
    "tenure": {
        "desc": "Onboarding, transfers, promotions, exit",
        "icon": "📈",
        "label": "Onboarding & Exit",
        "workspaces": ["Tenure"],
        "module_defs": ["HR"],
    },
    "recruitment": {
        "desc": "Job openings, applicants, interviews, offers",
        "icon": "🎯",
        # No Module Def of its own - roles are the only lever here.
        "label": "Recruitment",
        "workspaces": ["Recruitment"],
        "roles": ["Interviewer"],
        "module_defs": ["HR"],
    },
    "payroll": {
        "desc": "Salary structures, slips, payment entries",
        "icon": "💰",
        "label": "Payroll",
        # Alvoraa Late Rules (the Attendance Deduction Rule and its records) is
        # available wherever attendance, leaves and payroll are sold. Attendance
        # and leaves are required on every plan, so payroll is the one that
        # decides. It used to belong to the opt-in `late_rules` feature; since
        # 26 Sep 2026 whether the rule ACTS is HR's switch in Organisation
        # Settings (hrms.alvoraa_hr_core.features.org_switch), not a feature.
        "module_defs": ["Payroll", "Alvoraa Late Rules"],
        "workspaces": ["Payroll"],
    },
    "tax_benefits": {
        "desc": "Tax slabs, exemptions, benefit claims",
        "icon": "📋",
        "label": "Tax & Benefits",
        "workspaces": ["Tax & Benefits"],
        "module_defs": ["Payroll"],
    },
    "performance": {
        "desc": "Appraisal cycles, calibration, scorecards",
        "icon": "⭐",
        # One sellable feature: Frappe HR's Performance workspace AND our
        # 37-doctype Performance Management module are sold together.
        "label": "Performance & Appraisals",
        "module_defs": ["Performance Management", "HR"],
        "workspaces": ["Performance"],
    },
    "goals": {
        "desc": "Objectives, KPIs, cascade, evidence",
        "icon": "🏁",
        "label": "Goals & KPIs",
        "app": "alvoraa_goals",
        "module_defs": ["Alvoraa Goals"],
    },
    "analytics": {
        "desc": "Dashboards and workforce reports",
        "icon": "📊",
        "label": "Analytics",
        "module_defs": ["Alvoraa Portal"],
    },
    "vendor": {
        "desc": "Vendor portal, driver app, orders",
        "icon": "🚚",
        "label": "Vendor & Driver Portal",
        "app": "alvoraa_portal",
        "module_defs": ["Alvoraa Portal"],
        # Opt-in from slice 016. The app is installed on EVERY tenant, so the
        # routes and doctypes exist everywhere whatever the plan - and
        # provision_tenant.sh writes `subscription_plan` but never `features`,
        # so the fallback in enabled_features() handed this module to every
        # site it created. Opt-in means a tenant has it only when its own
        # config names it, which is one tick in the admin console.
        "opt_in": True,
    },
    # ── Opt-in features (off everywhere until the console ticks them for a tenant) ──
    #
    # `late_rules` and `attendance_scoring` used to be here. Surbhi, 26 Sep 2026:
    # "Every company has their own rules", so they are not something the console
    # sells - they are two switches HR turns on in Organisation Settings
    # (hr_api.ALLOWED_ORG_SETTINGS), off by default. Their modules moved to
    # `payroll` and `attendance` above. A site config that still names either key
    # is harmless: an unknown key grants nothing.
    "field_checkin": {
        "desc": "Attendance from a phone for staff with no desk: photo, place and time, checked against the branch radius",
        "icon": "📍",
        "label": "Field Check-in & Geofencing",
        # Lives in the portal app, like the vendor and analytics features. The
        # real gate is @requires_feature on the endpoints, not a hidden module:
        # this one is reached from a phone that never opens the desk.
        "app": "alvoraa_portal",
        "module_defs": ["Alvoraa Portal"],
        "opt_in": True,
        # Attendance only. Deliberately not the late-coming rule: a customer can
        # have field punches without deductions, and most will start that way.
        "requires": ["attendance"],
    },
    "employee_documents": {
        "desc": "Document checklist on every employee: collected, verified, expiring",
        "icon": "🗂️",
        "label": "Employee Documents",
        "module_defs": ["Alvoraa Employee Documents"],
        "opt_in": True,
        "requires": ["tenure"],
    },
    "screening_forms": {
        "desc": "Screening questions on the application form, with screen-out rules per opening",
        "icon": "📝",
        "label": "Application Screening",
        "module_defs": ["Alvoraa Screening"],
        "opt_in": True,
        "requires": ["recruitment"],
    },
    "org_structure": {
        "desc": "Positions, vacancies and weighted assignment; the chart shows seats, not just people",
        "icon": "🏛️",
        "label": "Org Structure & Positions",
        "module_defs": ["Alvoraa Org Structure"],
        "opt_in": True,
        # The chart itself needs nothing - it falls back to drawing people, which
        # is what Frappe HR already does. This layer is what adds seats, so it
        # only needs the portal the chart is shown on.
        "requires": ["portal"],
    },
    "staff_list": {
        "desc": "A plain searchable list of the people this HR person looks after: name, job title, department, photo",
        "icon": "📇",
        "label": "Staff List",
        # No module_defs, no roles, no app. There is no desk workspace behind
        # this - it is one portal screen - and the registry already allows that
        # (`spec.get("workspaces") or []`). The gate that matters is the one in
        # staff_api.get_staff_list, on the server.
        "opt_in": True,
        # A portal screen and nothing else. `portal` is required on every plan,
        # so this dependency never refuses anyone; it is here to say what the
        # feature actually sits on.
        "requires": ["portal"],
        # ── Why this key exists at all, and why it is in NO plan bundle ──
        #
        # Until slice 034 one flag, `plan_org_structure`, gated two different
        # things: the org chart (positions, vacancies, seats - the paid layer)
        # and the plain People screen. An HR person on a tenant that had not
        # bought the org-structure layer therefore had no way to look someone
        # up at all.
        #
        # Surbhi's decision of 23 September 2026 (W1D-21) splits them. The org
        # chart STAYS behind `plan_org_structure` as a paid feature. The plain
        # staff list gets this switch of its own.
        #
        # It is deliberately in no plan bundle. `plan_features()` strips opt-in
        # keys from every bundle and `enabled_features()`'s fallback excludes
        # them, so shipping this key hands the feature to NOBODY - it arrives
        # only when somebody ticks it for a named tenant, which writes the key
        # into that tenant's own `features` list.
        #
        # That is the point, not an oversight. The commercial question - free or
        # paid, and on which plans - is left open on purpose, so it can be
        # settled by configuration later instead of by another code change.
        # When the answer comes it is either added to the bundles and loses
        # `opt_in`, or it stays an add-on. Either way, no redesign.
        #
        # Do not add this key to PLANS to "fix" a tenant that cannot see the
        # screen. Tick it on for that tenant.
    },
    "policy_library": {
        "desc": "Central policy library: department-owned, versioned, acknowledged, on the portal home page",
        "icon": "📚",
        "label": "Policy Library",
        "module_defs": ["Alvoraa Policy Library"],
        "opt_in": True,
        "requires": ["portal"],
    },
}

# ── Plans ────────────────────────────────────────────────────────────────────
# Starter  - employee self-service
# Business - running an HR department: hiring, lifecycle, payroll
# Enterprise - managing performance: appraisals, goals, analytics, vendor
# Custom   - Enterprise plus individually chosen ERPNext modules

_STARTER = ["portal", "leaves", "attendance", "expenses", "hr_setup"]
_BUSINESS = [*_STARTER, "tenure", "recruitment", "payroll", "tax_benefits"]
_ENTERPRISE = [*_BUSINESS, "performance", "goals", "analytics", "vendor"]

PLANS = {
    "starter": _STARTER,
    "business": _BUSINESS,
    "enterprise": _ENTERPRISE,
    # Custom carries every Alvoraa HR feature; the ERPNext modules it adds are
    # chosen per tenant and stored separately in `erpnext_modules`.
    "custom": _ENTERPRISE,
}

# ── ERPNext ──────────────────────────────────────────────────────────────────
# Selectable per tenant, alongside the Alvoraa HR features above. The control
# plane admin ticks whatever a tenant should have; the plan NAME is then derived
# from the selection (tenant_api), so choosing any ERPNext module makes the
# tenant "custom" automatically. There is no separate ERPNext-only flow.
ERPNEXT_SELLABLE = [
    "Accounts", "Assets", "Buying", "CRM", "Maintenance", "Manufacturing",
    "Projects", "Quality Management", "Selling", "Stock", "Support",
]

_ERP_DESC = {
    "Accounts": "Ledgers, invoices, payments, financial reports",
    "Assets": "Asset register, depreciation, maintenance",
    "Buying": "Suppliers, purchase orders, receipts",
    "CRM": "Leads, opportunities, customer pipeline",
    "Maintenance": "Schedules, visits, service contracts",
    "Manufacturing": "BOMs, work orders, production planning",
    "Projects": "Projects, tasks, timesheets, costing",
    "Quality Management": "Inspections, non-conformance, procedures",
    "Selling": "Customers, quotations, sales orders",
    "Stock": "Inventory, warehouses, stock movements",
    "Support": "Issues, tickets, service levels",
}


def erp_feature_id(module_def):
    """Selection id for an ERPNext module. `Quality Management` -> `erp_quality_management`."""
    return "erp_" + module_def.lower().replace(" ", "_")


# The same shape as FEATURES, so the admin renders one catalogue rather than two.
ERPNEXT_FEATURES = {
    erp_feature_id(m): {
        "label": m,
        "desc": _ERP_DESC.get(m, ""),
        "icon": "🧰",
        "module_defs": [m],
        "erpnext": True,
    }
    for m in ERPNEXT_SELLABLE
}

# Not an ERPNext core module, but it lives in this catalogue rather than
# FEATURES for two reasons: `enterprise` is defined as every Alvoraa HR feature
# and this is not one, and it is useless without the ERPNext modules above.
# Putting it in FEATURES made six tests fail on exactly that invariant.
ERPNEXT_FEATURES["india_compliance"] = {
    "desc": "GST returns, e-invoicing, e-way bills, TDS, audit trail",
    "icon": "🇮🇳",
    "label": "Indian Compliance",
    "app": "india_compliance",
    "module_defs": ["GST India", "Income Tax India", "VAT India", "Audit Trail"],
    "workspaces": ["GST India", "Income Tax India"],
    "erpnext": True,
    # Refused without this rather than granted silently - see
    # unmet_requirements(). Without Accounts the app installs and then every
    # screen is denied by our own access control.
    #
    # Narrowed from [erp_accounts, erp_selling, erp_buying] on 2026-09-07, after
    # measuring rather than reasoning. Of the 26 doctypes this app ships, the
    # only ERPNext transaction any of them links to is Sales Invoice - and Sales
    # Invoice and Purchase Invoice are BOTH in the Accounts module. Sales Order
    # and Purchase Order are what live in Selling and Buying, and filing a GST
    # return needs neither. The rest of what it links to is Company, Account,
    # Cost Center, Territory and UOM: Accounts or Setup, and Setup is
    # infrastructure nobody is denied.
    #
    # Customer is the one that looks like a counter-example - its module IS
    # Selling. It arrives anyway, because linked_dependencies() grants whatever
    # the sold modules link to and Sales Invoice links to Customer.
    #
    # What the old list cost: Indian Compliance lives in the Finance pack, so
    # requiring Selling and Buying meant Finance could never be sold on its own.
    # A services company wanting bookkeeping and GST filing was told to buy a
    # wholesale pack as well - 550 a user instead of 300, for modules they would
    # never open. That is bundling dressed up as a dependency.
    #
    # One thing is genuinely reduced: an e-way bill can be raised from a
    # Delivery Note as well as from a Sales Invoice, and Delivery Note is in
    # Stock. A tenant with Accounts alone raises e-way bills from the invoice,
    # which is the common case. A narrower feature is not a broken one.
    "requires": ["erp_accounts"],
}

# Frappe CRM - the standalone CRM app (frappe/crm), not ERPNext's Lead and
# Opportunity. Same catalogue as india_compliance for the same reason: it is not
# an Alvoraa HR feature, and `enterprise` is defined as all of those.
#
# `app` is what makes it install only where it is sold - and the install is the
# real gate. Deliberately NO `roles`: it reuses ERPNext's Sales User and Sales
# Manager, and withholding those from tenants without the CRM would break
# ERPNext Selling for them. Its two modules are claimed here so that
# deny-by-default stops blocking them the day a tenant buys it; without this
# entry the CRM's own page check (crm.api.check_app_permission) refuses every
# user but Administrator, because FCRM sits in their blocked modules.
#
# No `requires`: it runs without any ERPNext module. Its ERPNext link (deal ->
# Customer) is a setting on the tenant, off by default. (Slice 040.)
ERPNEXT_FEATURES["crm"] = {
    "desc": "Leads, deals, tenders, email — the standalone CRM",
    "icon": "🤝",
    "label": "Frappe CRM",
    "app": "crm",
    "module_defs": ["FCRM", "Lead Syncing"],
    "erpnext": True,
}

# Frappe WhatsApp (shridarpatil/frappe_whatsapp) - Meta's WhatsApp Cloud API:
# accounts, templates, notifications on document events, bulk sends, flows.
# Same catalogue as the CRM for the same reason. `app` makes it install only
# where sold. No `roles`: every one of its doctypes is System Manager only, so
# the tenant's own administrator configures it and nobody else sees it. No
# `requires`: it works on an HR-only tenant. In no plan bundle, so an existing
# tenant has it unticked until someone ticks it. (Slice 042.)
ERPNEXT_FEATURES["whatsapp"] = {
    "desc": "WhatsApp messages, templates and notifications through Meta's Cloud API",
    "icon": "💬",
    "label": "WhatsApp",
    "app": "frappe_whatsapp",
    "module_defs": ["Frappe Whatsapp"],
    "erpnext": True,
}

# AI lead intake (slice 043): chosen sales mailboxes read by AI, real enquiries
# turned into Frappe CRM leads with the columns filled. An add-on to the CRM, not
# part of it: it is priced separately, sends email text to an outside model
# provider, and needs the tenant's acceptance of that. No app and no module of
# its own - the code lives in alvoraa_portal and the sweep checks this key.
ERPNEXT_FEATURES["crm_ai_intake"] = {
    "desc": "Reads chosen sales mailboxes and turns real enquiries into CRM leads, columns filled by AI",
    "icon": "✉️",
    "label": "AI lead intake",
    "module_defs": [],
    "erpnext": True,
    "requires": ["crm"],
}

# Frappe LMS (frappe/lms) - courses, lessons, quizzes, certificates. Same
# catalogue as CRM/WhatsApp for the same reason: not an Alvoraa HR feature, so
# it does not count towards `enterprise`.
#
# `app` makes it install only where sold. No `roles`: every doctype is either
# System Manager/Moderator only (LMS Settings, course authoring) or governed by
# the app's own enrolment logic, not a Frappe role we would otherwise withhold.
#
# `requires: ["hr_setup"]` - internal training only (Surbhi's decision, 28 Sep
# 2026): a tenant buying LMS with no Employee records has nothing to attach a
# course completion to, the same reasoning india_compliance uses for
# `erp_accounts`. hr_setup is the one HR feature every plan already carries, so
# in practice this never blocks a real tenant - it exists so a bare custom plan
# cannot tick LMS with no HR underneath it.
#
# Off by default (no `opt_in` - it is simply absent from every PLANS list below,
# the same "not sold" state as CRM and WhatsApp; see test_it_is_in_no_standard_plan
# in test_whatsapp_feature_042 for the pattern this mirrors).
#
# Requires Frappe Payments installed first (its own `required_apps`), but
# Payments is infrastructure, not a second thing to buy - provision_tenant.sh
# installs it unconditionally inside `has_feature lms`, the same way
# india_compliance's ERPNext prerequisites are installed inline.
#
# Privacy: it ships open (`allow_guest_access=1`, `allow_job_posting=1` by
# default). alvoraa_portal.lms_defaults applies safe values once, right after
# install - see that module for the "never flip back" rule. (Slice 166/167.)
ERPNEXT_FEATURES["lms"] = {
    "desc": "Courses, lessons, quizzes and certificates for internal training",
    "icon": "🎓",
    "label": "Learning & Certification",
    "app": "lms",
    # LMS ships TWO module defs - `LMS` (courses) and `Job` (the public jobs
    # board, `lms/modules.txt`). Both are claimed here: `allow_job_posting=0`
    # (lms_defaults.py) turns off the board's public page, but the Job module
    # itself would still show in the desk sidebar for anyone who has it.
    "module_defs": ["LMS", "Job"],
    "erpnext": True,
    "requires": ["hr_setup"],
}

# Frappe Helpdesk (frappe/helpdesk) - tickets, SLAs, a customer portal, email-to-
# ticket. Same catalogue as CRM/WhatsApp for the same reason: not an Alvoraa HR
# feature.
#
# `app` makes it install only where sold. No `roles`: Helpdesk defines its own
# "Agent" and "Agent Manager" roles inside the app rather than reusing an
# ERPNext one, so withholding a shared role would not touch it either way.
#
# No `requires`: a resold customer-support desk (Surbhi's decision, 28 Sep
# 2026), not an internal HR tool, so it works on an HR-only tenant the same way
# WhatsApp does. It needs Telephony installed first (its own `required_apps`),
# installed unconditionally inside `has_feature helpdesk`, the same way LMS
# carries Payments.
#
# Privacy: its customer portal, guest ticket creation and sign-up defaults are
# set safely on install by alvoraa_portal.helpdesk_defaults - see that module.
ERPNEXT_FEATURES["helpdesk"] = {
    "desc": "Tickets, SLAs, a customer portal, email-to-ticket - a resold support desk",
    "icon": "🎫",
    "label": "Customer Helpdesk",
    "app": "helpdesk",
    "module_defs": ["Helpdesk"],
    "erpnext": True,
}

# Two things called "CRM" in one catalogue would be confusing, so ERPNext's own
# Lead/Opportunity module says which one it is. The KEY stays `erp_crm`: tenants
# already hold it in their `features` list, and renaming it would lock them out.
ERPNEXT_FEATURES["erp_crm"]["label"] = "CRM (classic ERPNext)"

# ── Frappe's own framework modules ───────────────────────────────────────────
# Clutter for an HR tenant: Website, Integrations, Automation and the rest are
# not part of the product. Hidden from ordinary users, but NOT from the tenant's
# own administrators, who legitimately need Integrations to connect other systems.
FRAPPE_HIDDEN = [
    "Automation", "Contacts", "Custom", "Email", "Geo",
    "Integrations", "Printing", "Website", "Workflow",
    # Core and Desk are the desk's own machinery - user management, settings,
    # the module list itself. An ordinary employee has no business there; their
    # interface is the portal. Hidden from them too, by decision 2026-08-23.
    #
    # They are NOT hidden from the people who need them:
    #   * the tenant's own administrators - exempted in module_access.py
    #   * the control plane - sync_site refuses to run there at all
    "Core", "Desk",
]

# Kept as an explicit, empty statement of intent. Nothing is unconditionally
# visible any more: what an ordinary user sees is decided entirely by the plan.
FRAPPE_ALWAYS_VISIBLE = []

# The desk's own shell. Hidden from employees, but anyone who is expected to WORK
# in the desk needs it - an HR Manager sent to /app/hr with these blocked lands on
# a crippled screen. Kept for the HR variant of the profile.
DESK_SHELL = ["Core", "Desk"]

# Plumbing Frappe HR needs. Always installed, always hidden, never sold.
ERPNEXT_INFRASTRUCTURE = [
    "Bulk Transaction", "Communication", "EDI", "ERPNext Integrations",
    "Portal", "Regional", "Setup", "Subcontracting", "Telephony", "Utilities",
]

# Doctypes that exist only to run the business, never to run a tenant. They
# install everywhere because they ship with the app and stay empty off the
# control plane.
#
# Named here for one reason, and it is a security one. linked_dependencies()
# derives what a tenant may read from what the SOLD modules link to - and these
# live in the Alvoraa Portal module, which every tenant buys. So the day
# Alvoraa Usage Record gained a Link to Sales Invoice, Sales Invoice stopped
# being blocked for every tenant on the platform. Nobody wrote that rule; it
# fell out of a field being added to a billing record.
#
# A test caught it. Without this list the next Link on a billing doctype does
# the same thing again, quietly, to whatever it points at.
CONTROL_PLANE_DOCTYPES = [
    "Alvoraa Access State",
    "Alvoraa Tenant Access Log",
    "Alvoraa Plan", "Alvoraa Plan Feature",
    "Alvoraa Module Price",
    "Alvoraa Operations Pack", "Alvoraa Pack Feature",
    "Alvoraa Pricing Settings",
    "Alvoraa Subscription", "Alvoraa Subscription Addon", "Alvoraa Subscription Pack",
    "Alvoraa Usage Record", "Alvoraa Usage Pack",
    "Alvoraa Tenant Health", "Alvoraa Tenant Error",
]

# Doctypes in the Alvoraa Portal module that belong to the TENANT, not to us.
#
# Kept as a list beside the one above so that every `Alvoraa %` doctype in this
# module is deliberately classified as one or the other. Before this existed,
# every one of them was control-plane and a test asserted exactly that - so the
# first tenant-side doctype failed it. The answer is not to widen the
# control-plane list, which would quietly exclude tenant data from the access
# derivation; it is to say which kind each one is.
TENANT_DOCTYPES = [
    "Alvoraa Field Device",
    # Who opened whose check-in photo. The tenant's own record about its own
    # staff, so it belongs to the tenant, not to our control plane.
    "Alvoraa Photo Access Log",
    # Slice 012. Both are the tenant's own records about its own data, read and
    # written inside the tenant by HR and its System Manager - not our billing or
    # provisioning plumbing. So they are tenant-side, and stay inside the tenant
    # access derivation.
    "Alvoraa Data Review Item",
    "Alvoraa Leader View Settings",
    # Slice 013 step 2: the field-worker designation list on HR Settings. A
    # child table of the tenant's own HR Settings, so tenant-side.
    "Alvoraa Field Worker Designation",
    # Slice 013 step 3: a joining code for one of the tenant's employees, and
    # the record of which notice they read. Both the tenant's own.
    "Alvoraa App Invite",
    "Alvoraa Notice Acknowledgement",
    # Slice 013 step 6: one row a day of how the tenant's field app was used,
    # numbers only. The tenant's own, read by its HR.
    "Alvoraa Field App Daily Count",
    # Slice 043: what the tenant's AI lead intake did with each of its own emails.
    # The tenant's record, read by its System Manager - tenant-side.
    "Alvoraa AI Call Log",
    # Slice 057: the tenant's own CRM steps (status -> task), set by its sales manager.
    "Alvoraa CRM Step Task",
    # Slice 059, the pay-rule engine. All seven are the TENANT's own: its pay
    # rules as data (one record per company), the day-by-day verdicts those
    # rules produce, and the trail of who re-ran them. None of it is our
    # billing or provisioning plumbing - it is how that tenant pays its own
    # staff, read and written inside the tenant by its HR.
    "Alvoraa Payroll Rule Set",
    "Alvoraa Attendance Slab",
    "Alvoraa Mark Rate",
    "Alvoraa Leave Class",
    "Alvoraa Employee Category",
    "Alvoraa Green Eligibility",
    "Alvoraa Payroll Reprocess Log",
    # Slice 063: the tenant's own days-present table of leave earned, a child
    # table of its pay rule set. Tenant-side, like the rest of the rule set.
    "Alvoraa Leave Credit Row",
    # Slice 091: the tenant's own overtime table (last punch -> quarters earned), a
    # child table of its pay rule set. Tenant-side like every other child table of it:
    # how that tenant pays its own staff, not our billing or provisioning plumbing.
    "Alvoraa Overtime Band",
    # ALV-516: who earned overtime between which dates. The tenant's own
    # decision about its own staff, written by its HR - tenant-side like the
    # green grants it mirrors, not our billing or provisioning plumbing.
    # Slice 188: a tenant's own request to waive the marks of one of its own days.
    "Alvoraa Attendance Waiver",
    "Alvoraa Overtime Eligibility",
    # Slice 076: a notice the tenant's own HR or management sent to its own
    # staff. The tenant's record, read and written inside the tenant.
    "Announcement",
    # Slice 078: what a person the tenant is hiring sent in before their first
    # day. The tenant's own record about its own joiner, read and written inside
    # the tenant by its HR - not our billing or provisioning plumbing. So it is
    # tenant-side, and stays inside the tenant access derivation.
    "Alvoraa Joiner Submission",
    # Slice 088: the record of a printed change notice, and its two child tables.
    # The tenant's own record about its own employee - who was shown which changed
    # days, and whether they signed - read and written inside the tenant by its HR.
    # It holds a photograph of that employee's signature, which is about as far
    # from our billing plumbing as this product gets. So: tenant-side.
    "Alvoraa Register Notice",
    "Alvoraa Register Notice Change",
    "Alvoraa Register Notice Page",
    # Slice 088c: who changed whose punch, and why. Same reasoning: tenant-side, HR-only.
    "Alvoraa Punch Change",
    # Slice 201: a browser address a person turned phone notifications on for. The tenant's own record, closed to every role.
    "Alvoraa Push Subscription",
]

REQUIRED = [k for k, v in FEATURES.items() if v.get("required")]

# Everything a tenant gets without anybody deciding: the whole product, less
# the features that have to be asked for.
DEFAULT_ON = [k for k, v in FEATURES.items() if not v.get("opt_in")]

OPT_IN = [k for k, v in FEATURES.items() if v.get("opt_in")]


def is_opt_in(key):
    """Whether this feature has to be switched on for a tenant by name."""
    return bool(feature_spec(key).get("opt_in"))


def feature_spec(key):
    """A feature's definition, from whichever catalogue holds it.

    FEATURES is the Alvoraa HR product; ERPNEXT_FEATURES is what a tenant can
    add alongside it. Callers asking "what app does this need" or "what does it
    require" should not have to know which side a key lives on - and when
    india_compliance moved between them, every lookup that only checked FEATURES
    silently started returning nothing.
    """
    return FEATURES.get(key) or ERPNEXT_FEATURES.get(key) or {}


def unmet_requirements(selection):
    """Features in `selection` whose prerequisites are missing, as {key: [needed]}.

    Some features cannot stand on their own. india_compliance is the first: all
    25 of its doctypes hang off Sales Invoice, Purchase Invoice or the Accounts
    module, so ticking it without the ERPNext modules that provide them installs
    an app whose every screen is then denied by our own access control. The
    tenant sees a product they paid for and cannot open, and nothing in the UI
    explains why.

    Refused rather than auto-corrected. Quietly switching on Accounts, Selling
    and Buying because a fourth box was ticked would hand a tenant three modules
    they did not buy - a subscription bypass performed by the subscription
    system. The caller is expected to show these names and let a human decide.
    """
    chosen = set(selection or [])
    out = {}
    for key in chosen:
        needs = feature_spec(key).get("requires") or []
        missing = [n for n in needs if n not in chosen]
        if missing:
            out[key] = missing
    return out


def requirement_error(selection):
    """One sentence naming what is missing, or None when the selection is whole."""
    unmet = unmet_requirements(selection)
    if not unmet:
        return None
    parts = []
    for key, missing in sorted(unmet.items()):
        label = feature_spec(key).get("label", key)
        names = ", ".join(
            feature_spec(m).get("label", m)
            for m in missing
        )
        parts.append(f"{label} also needs {names}")
    return "; ".join(parts) + "."


def plan_features(plan):
    """Feature keys included in a plan. Unknown plan -> enterprise.

    Unknown means a tenant provisioned before this file existed, or a typo. The
    safe direction is to grant MORE, never to lock a paying customer out of
    something they had yesterday.

    Opt-in features are excluded even when a plan bundle names one. A plan says
    what a tenant is ENTITLED to; the tick in the console says what they have
    actually been given. Those are different questions, and conflating them is
    how a customer who bought Enterprise last year wakes up with a module built
    this month that nobody has shown them.

    It is not a way of withholding what was paid for: switching it on is one
    tick, and the plan is what justifies the tick.
    """
    keys = PLANS.get((plan or "").lower(), PLANS["enterprise"])
    return [k for k in keys if not is_opt_in(k)]


def enabled_features(conf=None):
    """Features enabled for the current site.

    Reads the site's own config, which a tenant cannot edit. A site with no
    `features` recorded falls back to the whole product LESS anything opt-in -
    that covers every tenant provisioned before this existed, and a missing key
    must never lock anyone out.

    The opt-in exclusion is what makes a new feature default to off. We ship one
    image to every tenant at once, so without it, adding a key to the registry
    would hand that feature to every fallback site the moment the container
    restarted. Existing features are unaffected: none of them are opt-in, so the
    fallback grants exactly what it always did.

    A tenant whose config NAMES an opt-in feature keeps it. Explicit always wins
    over a default - that is the whole point of the tick in the console.
    """
    conf = conf if conf is not None else frappe.conf
    feats = conf.get("features")
    # `is not None`, not truthiness: an explicitly EMPTY list means "nothing
    # beyond the required features", which is a real state a downgrade can
    # produce. Treating [] as "unset" would silently grant the full product.
    if feats is not None:
        return list(feats) + [f for f in REQUIRED if f not in feats]
    plan = conf.get("subscription_plan")
    if plan:
        return plan_features(plan)
    return list(DEFAULT_ON)


def has_feature(name, conf=None):
    """True when this site is entitled to `name`. Required features always are."""
    if FEATURES.get(name, {}).get("required"):
        return True
    return name in enabled_features(conf)


def sold_and_unsold_workspaces(features):
    """(show, hide) — desk workspaces for a site with these features.

    Module blocking cannot do this job. Frappe HR puts Leaves, Expenses, HR
    Setup, Recruitment, Tenure, Performance and Shift & Attendance ALL inside
    one module called `HR`, so blocking that module hides the features a tenant
    bought alongside the ones it did not. Payroll and Tax & Benefits share
    `Payroll` the same way.

    Frappe hides a public workspace from everyone but a Workspace Manager when
    `is_hidden` is set, and that flag is per WORKSPACE - which is exactly the
    granularity the feature list needs.

    Both lists are returned, not just the hidden one: an upgrade has to put
    workspaces back, and a sync that only ever hides would make every plan
    change one-way.
    """
    features = set(features)
    show, hide = [], []
    for key, spec in FEATURES.items():
        for ws in spec.get("workspaces") or []:
            (show if (key in features or spec.get("required")) else hide).append(ws)
    # A workspace sold under ANY enabled feature stays visible, whatever else
    # claims it. Nothing shares one today; relying on that would be fragile.
    hide = [w for w in hide if w not in show]
    return sorted(set(show)), sorted(set(hide))


def blocked_module_defs_for_hr(features):
    """Block list for someone who works IN the desk - an HR Manager.

    Same as everyone else, minus the desk shell. They still lose Payroll,
    Accounts, Integrations and anything else the plan does not include; they just
    keep the screen those things would appear on.
    """
    return [m for m in blocked_module_defs(features) if m not in DESK_SHELL]


def allowed_module_defs(features):
    """Modules a site with these features may see. The allow-list.

    Everything else is blocked, which is the point: a module that appears in a
    future ERPNext release, or arrives with a third-party app, is not something
    the tenant bought, so it is denied until somebody sells it.

    Derived entirely from the registry: each feature names the module it lives in.

    DESK_SHELL is deliberately NOT here. Core and Desk stay hidden from ordinary
    users - that was a decision, not an oversight - and are given back only to
    people who work IN the desk, by blocked_module_defs_for_hr(). Adding them
    here would quietly reverse it for every employee.
    """
    features = set(features)
    allowed = set()

    for key, spec in FEATURES.items():
        if key in features:
            allowed.update(spec.get("module_defs") or [])

    for key, spec in ERPNEXT_FEATURES.items():
        if key in features:
            allowed.update(spec["module_defs"])

    return sorted(allowed)


def blocked_module_defs(features, existing=None):
    """Modules to block for a site with these features.

    DENY BY DEFAULT. This used to build an explicit blocked list - unsold
    features, unticked ERPNext modules, ERPNext plumbing, Frappe clutter - which
    meant anything nobody had thought of was allowed. A module from a future
    ERPNext release, or from a third-party app somebody installs, was visible to
    every tenant the day it appeared, because it was on nobody's list.

    Now the ALLOW-list is the definition and everything else is blocked. New
    modules are denied by default and stay denied until a feature claims them.

    `existing` is injected so this stays testable without a database, and so a
    caller that has already read the module list does not read it twice.
    """
    allowed = set(allowed_module_defs(features))

    if existing is None:
        existing = [m.name for m in frappe.get_all("Module Def", fields=["name"])]

    blocked = set(existing) - allowed

    # Belt and braces for a site whose Module Def table is unreadable or empty:
    # the plumbing and clutter that must never be visible, whatever else happens.
    blocked.update(m for m in ERPNEXT_INFRASTRUCTURE if m not in allowed)
    blocked.update(m for m in FRAPPE_HIDDEN if m not in allowed)

    return sorted(blocked - set(FRAPPE_ALWAYS_VISIBLE))


def requires_feature(name, message=None):
    """Refuse an endpoint the tenant's plan does not include.

    Wave 6 hid the portal's Goals, Analytics and Vendor panels, and hiding was
    all it did - get_hr_analytics() and the eight vendor endpoints stayed
    whitelisted and answered anyone who called them. That is the same mistake
    the desk gates were criticised for: a menu that stops drawing something
    while the door behind it still opens.

    A decorator rather than an `if` in each function, so a new endpoint has to
    opt in deliberately instead of being forgotten. Applied ABOVE
    @frappe.whitelist() so the check runs before the body, not after.

    Required features never refuse: has_feature() short-circuits on them, so a
    misconfigured `features` list cannot lock a tenant out of its own leave
    screen.

    `message` replaces the default "<Label> is not included in your plan." for
    the endpoints where the default would itself be a leak. The payslip
    endpoints are the case it was added for (043 AC-31): "Payroll is not
    included in your plan." and "That payslip is not available." are different
    sentences, so a caller who tries a slip name can tell a tenant that never
    bought payroll from a slip that belongs to somebody else. Four causes, one
    sentence - which is only worth anything if it is the SAME sentence.
    """
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if not has_feature(name):
                if message:
                    frappe.throw(_(message), frappe.PermissionError)
                # feature_spec, not FEATURES: a gated ERPNext-side feature (the CRM
                # add-ons) must be named by its own label, not its key.
                label = feature_spec(name).get("label", name)
                frappe.throw(
                    _("{0} is not included in your plan.").format(label),
                    frappe.PermissionError,
                )
            return fn(*args, **kwargs)

        wrapper.__alvoraa_feature__ = name      # so tests can see the gate
        return wrapper

    return decorator


def linked_dependencies(features, links=None):
    """Doctypes outside the sold modules that the sold ones LINK to.

    Denying by module alone broke Frappe HR, and CI caught it before a customer
    did. ERPNext keeps the most fundamental HR entities in its `Setup` module:

        Employee, Company, Department, Designation, Branch, Holiday List

    Blocking Setup therefore denied `Employee` itself, and an HR Manager could
    not read a leave balance.

    The dependency list is DERIVED, not written down: whatever the sold modules
    link to, they need. 34 doctypes on a real site - Employee and Company among
    them, but also Bank Account, Journal Entry and Cost Center, because payroll
    posts to the ledger. A doctype a future Frappe HR release starts linking to
    is covered the day it appears.

    The trade, stated plainly: this grants READ on a handful of Accounts
    doctypes to every tenant. Payroll cannot work otherwise, and a broken
    product is worse than a slightly permeable one.

    Our own control-plane doctypes are excluded, and that exclusion is
    load-bearing. They sit in the Alvoraa Portal module, which every tenant
    buys, so without it a Link field added to a billing record grants every
    tenant read on whatever it points at. That is precisely what happened when
    Alvoraa Usage Record gained a Link to Sales Invoice: no rule changed, no
    plan changed, and Sales Invoice quietly stopped being blocked everywhere.
    See CONTROL_PLANE_DOCTYPES.
    """
    allowed = allowed_module_defs(features)
    if links is None:
        links = frappe.db.sql(
            """select distinct df.options
               from `tabDocField` df join `tabDocType` dt on dt.name = df.parent
               where df.fieldtype in ('Link', 'Table MultiSelect')
                 and df.options is not null and dt.module in %(m)s
                 and dt.name not in %(skip)s""",
            {"m": list(allowed) or [""], "skip": CONTROL_PLANE_DOCTYPES}, pluck=True)
    return sorted({d for d in (links or []) if d})


def workspace_scoped_doctypes(features, workspace_links=None):
    """Doctypes belonging to an unsold feature that shares a module with a sold one.

    Module-level denial cannot separate Recruitment from Leaves: Job Opening,
    Job Applicant and Interview all live in `HR`, and HR holds features every
    plan includes. So a tenant that never bought Recruitment could still open
    Job Opening by URL, and the desk still drew a Recruitment sidebar - because
    a sidebar is shown when at least one of its items is readable.

    The mapping we need is already in Frappe's own data: each Workspace lists
    the doctypes it contains. A feature names its workspace; the workspace names
    its doctypes. Nothing to write down, and a doctype added to the Recruitment
    workspace by a future Frappe HR release is covered the day it appears.

    Anything a SOLD workspace also lists is kept - Payroll lists Account,
    Currency and Journal Entry, which Leaves and Expenses need too. Overlap
    means shared, and shared means keep.
    """
    show, hide = sold_and_unsold_workspaces(features)

    if workspace_links is None:
        # TWO sources, because Frappe HR uses both and reading one is not enough.
        #
        # `Employee Separation` has no Workspace Link at all - it is referenced
        # only from the Tenure SIDEBAR. Reading links alone left it readable
        # while the rest of Tenure was denied, which is exactly how it was
        # spotted: with the feature switched off, Employee Separation was the
        # one thing still showing.
        #
        # A Workspace Sidebar carries the same name as its workspace, so both
        # sources key the same way.
        workspace_links = []
        for doctype, parent_type in (("Workspace Link", "Workspace"),
                                     ("Workspace Sidebar Item", "Workspace Sidebar")):
            if not frappe.db.table_exists(doctype):
                continue
            try:
                rows = frappe.get_all(
                    doctype,
                    filters={"link_type": "DocType", "parenttype": parent_type},
                    fields=["parent", "link_to"])
            except Exception:
                continue
            workspace_links += [(r.parent, r.link_to) for r in rows if r.link_to]

    sold, unsold = set(), set()
    for ws, dt in workspace_links:
        if ws in show:
            sold.add(dt)
        elif ws in hide:
            unsold.add(dt)

    return sorted(unsold - sold)


def blocked_doctypes(features, existing=None, links=None, module_apps=None,
                     workspace_links=None):
    """Doctypes a site with these features must not expose.

    DERIVED, never listed. The modules come from blocked_module_defs(), which is
    deny-by-default, and the doctypes come from whatever actually lives in those
    modules on this site. So a doctype from a future ERPNext release, or from a
    third-party app, is denied the day it appears - it belongs to a module nobody
    sold.

    `existing` is injected by the caller so this stays a pure function and can be
    tested without a database.
    """
    if existing is None:
        existing = [
            (d.name, d.module)
            for d in frappe.get_all(
                "DocType",
                filters={"istable": 0, "custom": 0, "issingle": 0},
                fields=["name", "module"],
            )
        ]
    modules = sorted({m for _n, m in existing if m})
    blocked = set(blocked_module_defs(features, existing=modules))

    # Never deny a doctype owned by FRAPPE itself.
    #
    # Frappe's own doctypes are framework machinery, not product: Notification
    # Log, File, Comment, ToDo, the whole desk. Deny-by-default swept 140 of
    # them up, and the first thing a real user saw was
    #
    #     Insufficient Permission for Notification Log
    #
    # every time the desk polled its notification bell. Withholding them sells
    # nothing and breaks everything.
    #
    # They are still HIDDEN from the module list by blocked_module_defs - which
    # is the right lever for framework clutter, and always was. Hiding tidies
    # the desk; denying breaks it.
    if module_apps is None:
        module_apps = {
            m.name: m.app_name
            for m in frappe.get_all("Module Def", fields=["name", "app_name"])
        }
    blocked -= {m for m, app in module_apps.items() if app == "frappe"}

    # Whatever the sold modules link to, they need - whichever module holds it.
    needed = set(linked_dependencies(features, links=links))

    # ...with one exception, or the exemption swallows the product. Something in
    # the HR module links to Salary Slip, so a plain dependency rule made Payroll
    # readable on a Starter plan - the exact thing the plan exists to withhold.
    #
    # A module claimed by an UNSOLD Alvoraa feature is never exempted. ERPNext
    # modules still are: Frappe HR posts payroll to Journal Entry and reads Bank
    # Account, and the strategy has always been that ERPNext keeps working
    # underneath while staying out of sight.
    sold = set(allowed_module_defs(features))
    never_exempt = {
        m
        for key, spec in FEATURES.items() if key not in set(features)
        for m in (spec.get("module_defs") or [])
    } - sold
    if never_exempt:
        needed -= {name for name, module in existing if module in never_exempt}

    # Features sharing a module with a sold one cannot be separated above, so
    # take them from the workspace contents instead.
    by_workspace = set(workspace_scoped_doctypes(features, workspace_links))

    # Only OUR product's doctypes, never ERPNext plumbing. The Payroll workspace
    # lists Account, Currency, Cost Center and Journal Entry - things Leaves and
    # Expenses need too. Denying those to withhold Payroll would break the plan
    # the tenant did buy.
    known = {name: module for name, module in existing}
    owning_app = module_apps or {}
    by_workspace = {d for d in by_workspace
                    if owning_app.get(known.get(d)) == "hrms"}

    # An unsold doctype is not rescued by being LINKED from a sold module.
    # Job Applicant lives in `HR` and links to Job Opening, so the dependency
    # exemption was quietly handing Recruitment back to a tenant that never
    # bought it. Belonging to an unsold feature wins.
    needed = needed - by_workspace

    by_module = {name for name, module in existing
                 if module in blocked and name not in needed}

    return sorted(by_module | by_workspace)


def withheld_roles(features):
    """Roles a site must NOT grant, given its features. This is the real gate."""
    roles = []
    for key, spec in FEATURES.items():
        if key not in features:
            roles.extend(spec.get("roles", []))
    return sorted(set(roles))


def required_apps(features):
    """Our apps that must be installed for these features."""
    apps = {"alvoraa_portal"}          # the portal is on every plan
    for key in features:
        app = feature_spec(key).get("app")
        if app:
            apps.add(app)
    return sorted(apps)


@frappe.whitelist()
def get_plan_catalogue():
    """Plans and features, for the admin console.

    Exists so the admin page stops carrying its own copy of the plan definition.
    """
    # An ordered LIST, not a dict: the admin page renders these as a checklist and
    # the order is part of the product - required features first, then the ladder.
    def _row(k, v):
        return {
            "id": k,
            "label": v["label"],
            "desc": v.get("desc", ""),
            "icon": v.get("icon", ""),
            "required": bool(v.get("required")),
            "erpnext": bool(v.get("erpnext")),
            # So the console can badge it: shipped, but nobody has it unless
            # somebody ticks it for them.
            "opt_in": bool(v.get("opt_in")),
        }

    # Two groups, one catalogue. The admin ticks freely across both; the plan
    # NAME is derived from what ends up ticked, so any ERPNext choice makes the
    # tenant custom without the admin having to pick a plan first.
    return {
        "groups": [
            {"key": "alvoraa_hr", "label": "Alvora HRMS",
             "features": [_row(k, v) for k, v in FEATURES.items()]},
            {"key": "erpnext", "label": "ERPNext",
             "features": [_row(k, v) for k, v in ERPNEXT_FEATURES.items()]},
        ],
        # Flat list too - the admin page renders one grid and the plan presets
        # are matched against ids from both groups.
        "features": [_row(k, v) for k, v in FEATURES.items()]
                    + [_row(k, v) for k, v in ERPNEXT_FEATURES.items()],
        "plans": {k: list(v) for k, v in PLANS.items()},
    }


def feature_adoption(tenants):
    """Every sellable feature, with the tenants that actually have it.

    `tenants` is what list_tenants() returns, passed in rather than fetched so
    this stays a pure function - it is the same list the console already has.

    This is the answer to "we deployed something new, now what". A feature the
    registry knows about and no tenant holds is either brand new or forgotten,
    and both are worth seeing. Without it, an opt-in feature would sit switched
    off for ever because nobody remembered it shipped.
    """
    rows = []
    for key, spec in list(FEATURES.items()) + list(ERPNEXT_FEATURES.items()):
        holders = []
        for tenant in tenants or []:
            recorded = tenant.get("modules")
            if recorded is None:
                # No list of its own, so it gets whatever the fallback grants -
                # which never includes an opt-in feature.
                if not spec.get("opt_in"):
                    holders.append(tenant.get("site_name"))
            elif key in recorded or spec.get("required"):
                holders.append(tenant.get("site_name"))

        rows.append({
            "key": key,
            "label": spec.get("label", key),
            "erpnext": bool(spec.get("erpnext")),
            "required": bool(spec.get("required")),
            "opt_in": bool(spec.get("opt_in")),
            "tenants": sorted(h for h in holders if h),
            "count": len(holders),
            # The line the console shows in amber: shipped, switchable, and
            # nobody has it yet.
            "waiting": bool(spec.get("opt_in")) and not holders,
        })
    rows.sort(key=lambda r: (not r["waiting"], r["erpnext"], r["label"]))
    return rows
