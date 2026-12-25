"""Review your own attendance month by month, and ask HR to fix a day that is wrong.

The correction engine is Frappe HR's **Attendance Request**. It already creates
and overwrites Attendance rows on approval, skips holidays and days already on
leave, and reverses itself cleanly on cancel. None of that is re-implemented
here. This module is the employee's view of their own record, the honest state
of a request they raised, and HR's side of the decision.

THE BUG THIS STARTED FROM. The portal's reason dropdown was a hardcoded list
that had drifted from the field it writes to. Four of its six options - Field
Work, Training, Outdoor Work, Other - are not on the Attendance Request field,
and Frappe refuses any Select value that is not in the field's own options. So
an employee who picked "Other", the obvious choice for "I forgot to punch in",
got an error instead of a request. Two things fix that for good: the field's
option list is widened to cover the real cases, and the portal now builds its
dropdown FROM the field rather than from a copy of it. A copy can drift again;
the field cannot disagree with itself.

WHY "DRAFT" WAS THE WRONG WORD. An employee may create an Attendance Request
but not submit one, so every request they raise sits at docstatus 0 until HR
acts. The portal showed that as "Draft", which reads as "you never finished
it". Worse, a rejected request looked identical to a waiting one. The review
fields added here carry the state a person actually needs - waiting, approved,
declined, withdrawn - and the reason, when there is one.

NO ignore_permissions ANYWHERE IN THIS MODULE, deliberately. Every read is a
`frappe.get_list` under the caller's own permissions AND narrowed to the
employee it is about; every write goes through the document's own permission
check. See `_me()` and `_may_review()`.

A manager raising a correction for a report is permitted by the permission
system rather than past it: `manager_scope` grants one User Permission per
manager, per report, scoped to four doctypes and never to all of them.
"""

import calendar as _calendar
import contextlib
import re
from datetime import datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, getdate, nowdate

import alvoraa_portal.punch_fix as punch_fix
import alvoraa_portal.held_day as held_day
import alvoraa_portal.held_reminders as held_reminders
import alvoraa_portal.attendance_proof as attendance_proof
import alvoraa_portal.attendance_levels as attendance_levels
from alvoraa_portal.held_day import _switch_on, is_in_final_slip, preview
from alvoraa_portal.call_cache import close_cache, holiday_list_for, is_open, once, open_cache
from alvoraa_portal.grooming import month_lines
# ALV-315. The one definition of "these two punches are the same event" lives
# with the pay engine, which has collapsed on it since slice 326. Imported, not
# repeated: two numbers that are meant to agree and are written down twice will
# stop agreeing, and this screen disagreeing with the engine about a day is the
# bug being fixed.
from alvoraa_portal.payroll_rules import DUPLICATE_PUNCH_MINUTES, punch_minutes
from alvoraa_portal.payroll_rules_apply import breaks_by_day, grace_resolver, shift_day
from alvoraa_portal.shift_standard import STANDARD as _SHIFT_STANDARD
from alvoraa_portal.attendance_analytics import (
	DEFAULT_TOLERANCE_MINS,
	TOLERANCE_KEY,
	_reports_to,
	late_on,
	org_late_grace,
	_shift_minutes,
	_shift_row,
)

REQUEST = "Attendance Request"
# Slice 191: the two facts a manager's request carries. Written only by `raise_for_report`.
ACTING_BY = "alvoraa_raised_by_manager"
ACTING_TOLD = "alvoraa_told_in_person"
ACTING_COLUMNS = (ACTING_BY, ACTING_TOLD)

# Who files punches for the biometric machines (ALV-210): DTC's hand-made
# `biometric.sync@...` account and the product's own `attendance.sync@<site>`
# (slice 041). Administrator runs the imports. Anybody else filed it by hand.
MACHINE_OWNERS = ("biometric.sync@", "attendance.sync@")

# ALV-211. Surbhi's rule: every client's shift accepts punches before it starts
# and after it ends. Frappe's 1-hour default left a late out-punch unlinked, the
# day counted 0 hours and was marked Absent (DTC, 535 days). Three hours at
# first; four since 13 Nov 2026 (Surbhi approved ALV-337's standard: 86 November
# punches fell between three and four hours and were lost). One number, read
# from the shift standard, so a new shift starts where the standard puts it.
SHIFT_WINDOW_MINS = _SHIFT_STANDARD["begin_check_in_before_shift_start_time"]

# The reasons an employee can give, in the order they are offered.
#
# The first two are Frappe HR's own and must keep their exact spelling - the
# controller reads `reason == "Work From Home"` to decide the status. The rest
# are ours, and exist because the two shipped options describe planned absence
# and this screen is mostly used for the opposite: a day that was worked and
# recorded wrongly.
#
# `help` is what the employee reads under the option. It is here rather than in
# the page because the option list and its explanation must not be able to
# drift apart, which is the exact bug this module was written to fix.
REASONS = [
	("Forgot to Punch In", "You were at work but did not clock in."),
	("Forgot to Punch Out", "You clocked in but did not clock out, so the day looks short."),
	("Missed Punch Both Ways", "Neither clock-in nor clock-out was recorded."),
	("Marked Absent by Mistake", "The day shows as absent but you worked it."),
	("Work From Home", "You worked, from somewhere that is not the office."),
	("On Duty", "Official work away from your usual place of work."),
	("Field Work", "Client visit, site visit or delivery."),
	("Training", "A course, workshop or certification."),
	("Other", "Anything the reasons above do not cover. Please explain below."),
]


def _shift_start(cache, shift):
	"""What time the shift is meant to begin, in minutes past midnight.

	Separate from `_shift_minutes`, which gives its LENGTH. Both read the same
	cached row through `_shift_row`, so the two screens can never disagree
	about a shift - and neither can read the other's answer by mistake, which
	is what used to happen and is why a 09:30 shift was judged from 09:00.
	"""
	row = _shift_row(cache, shift)
	if not row or row.start_time is None:
		return None
	return row.start_time.total_seconds() / 60.0


def _becomes(reason):
	"""What the day will be marked, if HR approves.

	Mirrors AttendanceRequest.get_attendance_status: Work From Home is the only
	reason with a status of its own; every other reason marks the day Present.
	A half-day request overrides both, and the page says so where it is offered.
	"""
	return "Work From Home" if reason == "Work From Home" else "Present"


# ── setup: widen the field's own option list ─────────────────────────────────

def default_shift_window(doc, method=None):
	"""Shift Type before_insert (ALV-211): Frappe's 60-minute default, or an
	empty field, becomes SHIFT_WINDOW_MINS. Any other figure somebody typed is
	kept."""
	for field in ("begin_check_in_before_shift_start_time",
	              "allow_check_out_after_shift_end_time"):
		if doc.get(field) in (None, "") or cint(doc.get(field)) == 60:
			doc.set(field, SHIFT_WINDOW_MINS)


def install_reasons():
	"""Put our reasons on the Attendance Request field.

	A Property Setter rather than an edit to the doctype JSON. We vendor a fork
	of `hrms`, and a JSON edit would conflict on every rebase against upstream
	for as long as the product exists. A Property Setter is additive, survives
	`bench migrate`, and can be removed without touching Frappe HR's code.

	Runs from `after_migrate`, so existing tenants get it too. The `baseline`
	mechanism was the other candidate and would have been wrong: it seeds NEW
	tenants only, so every site already live - including the one this was
	reported on - would never have received it.
	"""
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	field = frappe.get_meta(REQUEST).get_field("reason")
	shipped = (field.options or "").split("\n") if field else []

	# Anything an organisation added for themselves is kept. Ours are appended,
	# so their existing requests keep validating and their own wording survives
	# a migrate - which is the whole reason this is a widening and not a set.
	wanted = list(shipped)
	for value, _help in REASONS:
		if value not in wanted:
			wanted.append(value)

	if wanted == shipped:
		return False

	make_property_setter(REQUEST, "reason", "options", "\n".join(wanted), "Text",
	                     validate_fields_for_doctype=False)
	frappe.clear_cache(doctype=REQUEST)
	return True


def install_review_fields():
	"""The state of a request, in words a person can act on.

	Attendance Request has no status field of its own - upstream expects a
	Workflow. A Workflow was the first choice and does not fit: Frappe forbids
	a draft going straight to cancelled (`apply_workflow` throws "Illegal
	Document Status"), so "Declined" could not be a cancelled state; and
	installing one would change how the Desk behaves for every existing tenant.

	Fields alongside docstatus is what **Leave Application** already does
	natively in this same app, so it is the app's own idiom rather than an
	invention. `on_submit` / `on_cancel` keep them true when somebody acts from
	the Desk instead of the portal.
	"""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({REQUEST: [
		{"fieldname": "alvoraa_review_section", "fieldtype": "Section Break",
		 "label": "Review", "insert_after": "explanation"},
		{"fieldname": "alvoraa_review_status", "fieldtype": "Select",
		 "label": "Review Status", "insert_after": "alvoraa_review_section",
		 "options": "Waiting\nApproved\nDeclined\nWithdrawn",
		 "default": "Waiting", "read_only": 1, "in_list_view": 1,
		 "description": "Set by the portal, and kept true when the Desk is used instead."},
		{"fieldname": "alvoraa_review_note", "fieldtype": "Small Text",
		 "label": "Note to the Employee", "insert_after": "alvoraa_review_status",
		 "description": "Shown to the employee. Say why, in plain words."},
		{"fieldname": "alvoraa_review_column", "fieldtype": "Column Break",
		 "insert_after": "alvoraa_review_note"},
		{"fieldname": "alvoraa_reviewed_by", "fieldtype": "Link", "options": "User",
		 "label": "Decided By", "insert_after": "alvoraa_review_column", "read_only": 1},
		{"fieldname": "alvoraa_reviewed_on", "fieldtype": "Datetime",
		 "label": "Decided On", "insert_after": "alvoraa_reviewed_by", "read_only": 1},
		# 045 AC-82 / SEC-19. WHO decided is already recorded. This records in
		# WHAT CAPACITY, and no existing field can carry it.
		#
		# The alternative was to work the capacity out at read time, by asking
		# whether the decider was the employee's `reports_to` user. It was
		# rejected: `reports_to` changes, so the same record would answer
		# differently next year - and the year in question is exactly the year
		# somebody raises a grievance about this approval.
		#
		# **No default, and no backfill.** Every request decided before this
		# ships keeps an EMPTY value, which the screen reads as "not recorded".
		# Defaulting it to "Manager" would put a claim in the record that
		# nobody made.
		{"fieldname": "alvoraa_decided_as", "fieldtype": "Select",
		 "label": "Decided As", "insert_after": "alvoraa_reviewed_on",
		 "options": "\nManager\nHR", "read_only": 1,
		 "description": "The capacity the decision was made in. Empty means it "
		                "was decided before this was recorded."},
		# Slice 191 (ALV-745): which manager raised it and what they said about telling the person.
		# Written by `raise_for_report` only; `stamp_acting_fields` and `guard_acting_fields` keep it so.
		# No default and no backfill: empty means "no claim recorded". `ignore_user_permissions`: the
		# manager's own Employee id is not among her per-report User Permissions, and the report may hold
		# one on themselves, so without it the insert or the report's own read could be refused.
		{"fieldname": ACTING_BY, "fieldtype": "Link", "options": "Employee",
		 "label": "Raised By (Manager)", "insert_after": "alvoraa_decided_as",
		 "read_only": 1, "no_copy": 1, "in_standard_filter": 1, "ignore_user_permissions": 1},
		{"fieldname": ACTING_TOLD, "fieldtype": "Select", "label": "Told in Person (a claim)",
		 "insert_after": ACTING_BY, "options": "\nTold in person\nNot needed",
		 "read_only": 1, "no_copy": 1, "depends_on": "eval:doc." + ACTING_BY,
		 "description": "What the manager said when they raised it. A claim, not a check."},
	]}, ignore_validate=True)
	# Slice 177: the eight approval-level fields.
	attendance_levels.install_fields()
	return True


def after_migrate():
	"""Wired to BOTH after_migrate and after_install.

	after_migrate alone was not enough, and CI caught it: a site is built with
	`bench install-app`, which never runs a migrate, so the columns were simply
	absent and every write to them failed with "Unknown column". That was not a
	CI quirk - a brand new tenant would have been missing them in exactly the
	same way.

	Guarded on the doctype existing because install order is not ours to
	choose. A site that installs this app before Frappe HR gets nothing here
	and picks it up on the next migrate, rather than failing the install.
	"""
	if not frappe.db.exists("DocType", REQUEST):
		return False
	install_reasons()
	install_review_fields()
	return True


# ── keeping the state true when the Desk is used ─────────────────────────────

def on_submit(doc, method=None):
	"""Submitting IS approving - that is what creates the corrected Attendance.

	So a request approved from the Desk must not still read "Waiting" to the
	person who raised it.
	"""
	if doc.get("alvoraa_review_status") != "Approved":
		doc.db_set({"alvoraa_review_status": "Approved",
		            "alvoraa_reviewed_by": frappe.session.user,
		            "alvoraa_reviewed_on": frappe.utils.now()}, update_modified=False)


def on_cancel(doc, method=None):
	"""Cancelling an approved request undoes the attendance it created.

	Only "Withdrawn" is left alone: the employee pulling their own request back
	is a different event from HR turning it down, and flattening the two would
	tell the employee they were declined when they were not.
	"""
	if doc.get("alvoraa_review_status") != "Withdrawn":
		doc.db_set({"alvoraa_review_status": "Declined",
		            "alvoraa_reviewed_by": frappe.session.user,
		            "alvoraa_reviewed_on": frappe.utils.now()}, update_modified=False)


# ── who is asking ────────────────────────────────────────────────────────────

def _employee_for(user):
	"""The employee record behind a login, or None. Never throws.

	Separate from `_me()` because not every caller needs one. HR staff are
	often not on the payroll, and the review screen has to work for them.
	"""
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"},
	                           ["name", "employee_name", "company", "default_shift",
	                            "holiday_list", "date_of_joining"], as_dict=True)


def _me():
	me = _employee_for(frappe.session.user)
	if not me:
		frappe.throw(_("Your user is not linked to an employee record, so there is "
		               "no attendance to show."), frappe.PermissionError)
	return me


def _may_review():
	"""Whoever may submit an Attendance Request may decide one.

	Not a role list of our own. Approving IS submitting - it is the submit that
	writes the corrected Attendance row - so the permission that already governs
	that act is the truthful test, and an organisation that grants it to a new
	role gets the inbox for free.
	"""
	return bool(frappe.has_permission(REQUEST, "submit"))


def _export_standing():
	"""May this caller download the team's days as a file? "yes", "central" or "no".

	ONE DEFINITION, ASKED BY BOTH THE BUTTON AND THE ENDPOINT (slice 100,
	"attendance export"), so what the screen offers and what the server allows
	cannot differ. Three tests, in this order, evaluated on every call and
	cached nowhere:

	1. an HR role or System Manager (Administrator holds every role),
	2. `_may_review()`, the same right that opens the whole team page,
	3. `permitted_companies()` is not empty.

	"central" is a caller who passes 1 and 2 and fails 3: an HR login that is
	not limited to a company. Surbhi, 8 Dec 2026: nobody downloads more than
	they can open person by person, and such a login cannot open one person's
	month (slice 085). It must be refused BEFORE `team_days` runs, because for
	that caller `team_days` falls into the arm that returns every active employee.
	"""
	from hrms.alvoraa_hr_core.access import permitted_companies

	if not {"HR Manager", "HR User", "System Manager"} & set(frappe.get_roles()):
		return "no"
	if not _may_review():
		return "no"
	return "yes" if permitted_companies() else "central"


def _scope_conditions(user=None):
	"""The Employee conditions that say whom this HR caller looks after, or
	None when there is nothing to narrow by.

	**ONE DEFINITION FOR THE THREE SURFACES THAT ASK IT.** `_subject` asks
	before it will name an employee, `decide` before it will judge their
	request, and the picker before it will offer them. ALV-349: the picker
	used to ask nothing of its own, so it offered a group HR person 106 people
	and the month view refused 72 of them. Read the reasons for both
	conditions in `_refuse_outside_scope` below.
	"""
	from hrms.alvoraa_hr_core.access import (permitted_branches, permitted_companies,
	                                         permitted_employee_filters)

	# `user` is for a permission hook, which is asked about people other than the
	# session user (ALV-636). Left out, it is the session user, as before.
	user = user or frappe.session.user
	if permitted_companies(user):
		# As a list, never merged into a dict with a `name` key: see
		# `employee_in_scope` for why a dict would let a scope-less user in.
		return [[field, cond[0], cond[1]]
		        for field, cond in permitted_employee_filters(user).items()]
	branches = permitted_branches(user)
	if branches is not None:
		return [["branch", "in", branches]]
	# Slice 085 (SEC-4): an HR login with no company and no branch looks after
	# nobody. It used to get None here, which reads as "no limit" - everybody.
	# A caller who is not HR (a Shift Supervisor given the submit right, W1D-14)
	# keeps the old answer on purpose.
	if {"HR Manager", "HR User"} & set(frappe.get_roles(user)):
		return [["name", "in", []]]
	return None


def _refuse_outside_scope(employee, endpoint, name=None):
	"""Refuse, and log it, when this employee is outside what the caller looks after.

	The rule itself is `_scope_conditions`, shared with the picker so the two
	cannot disagree (ALV-259, ALV-349).

	**Why this is asked AS WELL AS Frappe's own permission check.** Frappe can
	only narrow by User Permissions, and on every tenant we run the HR logins
	hold none - so Frappe answers "yes, anybody". Our own entitlement is
	stricter: `permitted_companies` falls back to the company on the caller's
	own Employee record, which is what the HR queue is already narrowed by. Ask
	Frappe alone and the screen shows one company while the endpoint accepts
	any request name typed at it.

	**Narrowed only where there is an entitlement to narrow by**, and the branch
	is asked separately. Both conditions are `team_days`', for the reasons given
	there: a tenant's central HR login has no companies and the helper fails
	closed, and `permitted_companies` falling back to an ACTIVE Employee record
	means a leaver would otherwise GAIN the whole site.

	Logged as SEC-17, the code `attendance_analytics` already uses for "you can
	only see your own branches" - the same question, one module over.
	"""
	from hrms.alvoraa_hr_core.access import refuse

	conditions = _scope_conditions()
	if conditions is not None and not frappe.db.exists(
			"Employee", conditions + [["name", "=", employee]]):
		refuse(_("That employee is outside the companies and branches you look "
		         "after."), "SEC-17", endpoint, REQUEST, name)


def _subject(employee):
	"""Whose month is being asked for, and a refusal when it is not theirs to see.

	Three people open this screen and only one of them is looking at their own
	record. An employee reviews their own days. A manager checks a report's,
	because they are the one who will be asked to confirm what happened. HR
	reviews anybody's, because they are the one who decides.

	The whole screen is one person's daily movements - when they arrived, when
	they left, where they badged in. That is the most personal thing in the
	product, so the answer is a refusal rather than a quiet fallback to the
	caller's own month: a silent substitution would leave somebody believing
	they were looking at a colleague's record when they were not.
	"""
	# Deliberately not `_me()` first. An HR administrator is frequently not on
	# the payroll, and demanding an employee record before they may open
	# anybody's month refused the reviewers this screen is largely built for.
	me = _employee_for(frappe.session.user)

	if not employee:
		if not me:
			frappe.throw(_("Your user is not linked to an employee record, so there "
			               "is no attendance of your own to show. Open a colleague "
			               "instead."), frappe.PermissionError)
		return me, True
	if me and employee == me.name:
		return me, True

	if not _may_review():
		# Logged like the HR branch below (SEC-17, AC-3, AC-4): one line, the caller's login, no
		# employee id and no name. `refuse` writes it and throws the same PermissionError as before.
		from hrms.alvoraa_hr_core.access import refuse
		if not me:
			refuse(_("Your user is not linked to an employee record, so there "
			         "is nobody you can open."), "SEC-17", "attendance_correction._subject", REQUEST)
		if employee not in _reports_to(me.name, deep=True):
			refuse(_("You can only open the attendance of people who report to you."),
			       "SEC-17", "attendance_correction._subject", REQUEST)
	else:
		# **HR is scoped too (ALV-259).** The read below is `get_value`, which
		# applies no permissions, so without this a store's HR person could put
		# a name to any employee ID on the site - and `raise_for_report` and the
		# team page's one-person filter both come through here.
		_refuse_outside_scope(employee, "attendance_correction._subject")

	subject = frappe.db.get_value("Employee", employee,
	                              ["name", "employee_name", "company", "default_shift",
	                               "holiday_list"], as_dict=True)
	if not subject:
		frappe.throw(_("No such employee."), frappe.DoesNotExistError)
	return subject, False


@frappe.whitelist()
def whose_months_i_can_open(search=None, limit=25):
	"""The people this caller may open, for the picker on the review screen.

	Returns nobody rather than everybody when the caller reviews nothing, so an
	ordinary employee's picker is empty instead of being a staff directory.

	`search` matches the two things a person is known by - their name and their
	employee ID - because HR knows half the company by ID and nobody knows 403
	people by name. Frappe ANDs `or_filters` with `filters` as one bracketed
	group, so the Active-and-in-my-line narrowing below still holds for every
	row a search returns: a manager cannot type their way out of their own
	reporting line.
	"""
	me = _employee_for(frappe.session.user)
	term = str(search or "").strip()
	named = ({"employee_name": ("like", "%" + term + "%"),
	          "name": ("like", "%" + term + "%")} if term else None)
	if _may_review():
		# ALV-349: the same fence the month view refuses by, so nobody is
		# offered a person the page will then refuse to open.
		filters = [["status", "=", "Active"]] + (_scope_conditions() or [])
		rows = frappe.get_list("Employee", filters=filters,
		                       or_filters=named,
		                       fields=["name", "employee_name", "designation", "department"],
		                       order_by="employee_name asc",
		                       limit_page_length=cint(limit) or 25)
	else:
		# `_reports_to` IS the permission decision here, and it has already been
		# made by the time we get to this line. What follows only puts names to
		# an answer we have settled, so it reads with get_all rather than
		# get_list - a manager has no blanket read on Employee, and get_list
		# would hand back an empty picker that looks broken instead of a
		# refusal that explains itself.
		if not me:
			return []
		team = _reports_to(me.name, deep=True)
		if not team:
			return []
		rows = frappe.get_all("Employee", filters={"name": ("in", team), "status": "Active"},
		                      or_filters=named,
		                      fields=["name", "employee_name", "designation", "department"],
		                      order_by="employee_name asc",
		                      limit_page_length=cint(limit) or 25)
	return rows


# ── what the employee may choose ─────────────────────────────────────────────

@frappe.whitelist()
def reasons():
	"""The reasons on offer, read from the field itself.

	Deliberately not the REASONS list above. That list is what we ASK for at
	migrate time; the field is what will actually be accepted on save, and when
	the two disagree the field wins. Reading the field is what makes the
	original bug - a dropdown offering values the field refuses - impossible to
	reintroduce, including for an organisation that has edited the list itself.
	"""
	helps = dict(REASONS)
	field = frappe.get_meta(REQUEST).get_field("reason")
	out = []
	for value in (field.options or "").split("\n"):
		value = value.strip()
		if not value:
			continue
		out.append({"value": value, "help": helps.get(value, ""),
		            "becomes": _becomes(value)})
	return out


# ── the earlier-month check (slice 104, Part 0b) ─────────────────────────────

HELD_MONTHS_KEYS = ("months", "oldest")


@frappe.whitelist(methods=["POST"])
def held_months(employee=None):
	"""Which months hold Held days for one person, as counts only: `months` is `[{year, month, unpaid}]`
	oldest first and `oldest` is the first of them or None. No day, time, device, reason or amount.

	`_subject` is the one scope gate, exactly as `month()` uses it, so a refusal here is the same refusal;
	this has no scope rule of its own. One read through `get_list`, so the caller's own permission applies
	and the count equals what `month()` shows. A failure raises: it never answers 0 or an empty list, because
	the page paints "could not check" for an error and "all clear" only for a real, empty answer."""
	me, _is_self = _subject(employee)
	counts = {}
	for r in frappe.get_list("Attendance", filters={"employee": me.name, "docstatus": 1, "status": held_day.HELD},
	                         fields=["attendance_date"], limit_page_length=0):
		d = getdate(r.attendance_date)
		counts[(d.year, d.month)] = counts.get((d.year, d.month), 0) + 1
	months = [{"year": y, "month": m, "unpaid": n} for (y, m), n in sorted(counts.items())]
	return {"months": months, "oldest": months[0] if months else None}


# ── the month ────────────────────────────────────────────────────────────────

@frappe.whitelist()
def month(year=None, month=None, employee=None):
	"""One person's month, day by day, with enough to judge each day.

	The old calendar fetched punch-in, punch-out and hours worked and then drew
	none of them, so a person could see that a day was wrong but not what was
	wrong with it - and had nothing to tell HR. Every field here is on screen.

	`employee` is how HR and a manager review somebody else. It defaults to the
	caller, and `_subject` refuses anybody they may not open.
	"""
	me, is_self = _subject(employee)
	# Whoever is asking, when that is not the subject. Only `can_request`
	# below needs it, so somebody's own month does not pay for the read.
	asker = None if is_self else _employee_for(frappe.session.user)
	today = getdate(nowdate())
	year = cint(year) or today.year
	month = cint(month) or today.month
	if not 1 <= month <= 12:
		frappe.throw(_("{0} is not a month.").format(month))

	last = _calendar.monthrange(year, month)[1]
	start = "%04d-%02d-01" % (year, month)
	end = "%04d-%02d-%02d" % (year, month, last)

	# get_list, not get_all: the caller's own read permission applies, and the
	# employee filter narrows it to them on top of that.
	rows = frappe.get_list(
		"Attendance",
		filters={"employee": me.name, "docstatus": 1,
		         "attendance_date": ("between", [start, end])},
		fields=["name", "attendance_date", "status", "working_hours", "shift",
		        "in_time", "out_time", "late_entry", "early_exit", "leave_type",
		        # ALV-328: why the pay rules judged the day as they did, and when.
		        "alvoraa_rules_why", "alvoraa_evaluated_on"]
		       # Slice 085: how a held day ended. Absent until the site is migrated.
		       + (["alvoraa_release_how"] if frappe.db.has_column("Attendance", "alvoraa_release_how") else []),
		limit_page_length=0)

	leaves = frappe.get_list(
		"Leave Application",
		filters={"employee": me.name, "docstatus": 1, "status": "Approved",
		         "from_date": ("<=", end), "to_date": (">=", start)},
		fields=["name", "leave_type", "from_date", "to_date", "half_day"],
		limit_page_length=0)

	# The punches behind those hours. This is what lets the page draw the SHAPE
	# of a day - in at 09:32, out at 13:04, back at 13:50 - rather than a single
	# total. A missing second punch is the commonest cause of a short day, and
	# on a total alone it is invisible; on a strip of the day it is obvious.
	#
	# Bucketed by the attendance row it belongs to where that link is set,
	# because a night shift's punches fall on two calendar dates but belong to
	# one attendance day. Only punches with no link fall back to their own date.
	punches = {}
	by_attendance = {}
	# ALV-328: the same punches by working day, for the break, as the engine
	# counts them (ALV-402: a punch after midnight belongs to its shift's day).
	times_by_date = {}
	# ALV-210. A punch HR typed in carries the person's own badge number as its
	# "device" (HR-EMP-00171 on 14 Oct showed "830"), which reads as a machine
	# nobody owns. Such a punch, or one filed by somebody other than the
	# machines and the person themselves, says "added by HR" instead.
	own = frappe.db.get_value("Employee", me.name,
	                          ["attendance_device_id", "user_id"], as_dict=True) or {}
	for c in frappe.get_list(
			"Employee Checkin",
			filters={"employee": me.name,
			         "time": ("between", [start + " 00:00:00",
			                              frappe.utils.add_days(end, 1) + " 23:59:59"])},
			fields=["name", "log_type", "time", "attendance", "device_id", "owner", "shift_start"]
			       + (["alvoraa_fix_added_request", "alvoraa_fix_aside_request"]
			          if punch_fix.columns_ready() else []),
			order_by="time asc", limit_page_length=0):
		by_hand = (c.get("alvoraa_fix_added_request")
		           or (c.device_id and c.device_id == own.get("attendance_device_id"))
		           or (c.owner not in ("Administrator", own.get("user_id"))
		               and not (c.owner or "").startswith(MACHINE_OWNERS)))
		mark = {"log_type": c.log_type, "at": str(c.time)[11:16],
		        "where": _("added by HR") if by_hand else c.device_id,
		        "on": str(c.time)[:10]}
		if c.get("alvoraa_fix_aside_request"):
			# Slice 087: still shown, in words, but it does not count: no break is drawn from it.
			mark["set_aside"] = True
		else:
			times_by_date.setdefault(shift_day(c), []).append(get_datetime(c.time))
		if c.attendance:
			by_attendance.setdefault(c.attendance, []).append(mark)
		else:
			punches.setdefault(shift_day(c), []).append(mark)

	# `weekly_off` tells a Sunday apart from Diwali (043 AC-1). Both arrive as
	# Holiday rows on the same list and only this flag says which is which, so
	# without it the calendar has to draw them the same - and a person's week
	# then looks like a month of public holidays. It is read here, beside the
	# rest of the day, rather than derived from the weekday somewhere else: a
	# tenant whose staff are off on Thursdays is the reason this is data.
	holidays = {}
	weekly_offs = set()
	# WHICH list, and why this changed (043). This read used `me.holiday_list`
	# - the field on the Employee record. Frappe HR does not: it answers
	# "which holiday list is this person on" from Holiday List Assignment, and
	# `hr_api._own_upcoming_holidays` was moved onto that in slice 035 after
	# store staff at PP Jewellers were shown Head Office's holidays.
	#
	# So the calendar and the days-off card beside it could draw two different
	# lists for one person, and the calendar's was the one payroll ignores. The
	# assignment wins now; `me.holiday_list` is the fallback, so a tenant that
	# only ever set the Employee field keeps exactly the calendar it had.
	holiday_list = holiday_list_for(me.name, end) or me.holiday_list
	if holiday_list:
		for h in frappe.get_all("Holiday",
		                        filters={"parent": holiday_list,
		                                 "holiday_date": ("between", [start, end])},
		                        fields=["holiday_date", "description", "weekly_off"]):
			holidays[str(h.holiday_date)] = h.description
			if cint(h.weekly_off):
				weekly_offs.add(str(h.holiday_date))

	# Requests already raised for these days, so a person cannot ask twice and
	# can see where the first one got to.
	claimed = {}
	# PRIV-2: a manager's reason is for the employee, that manager and HR. Asked only if a request in the month
	# was declined by a manager, so a month without one costs no manager reads.
	reads_reason = lambda: is_self or attendance_levels.may_read_reason(me.name)
	for r in _my_requests_between(me.name, start, end, reads_reason):
		day = getdate(r["from_date"])
		while day <= getdate(r["to_date"]):
			claimed[str(day)] = r
			day = frappe.utils.add_days(day, 1)

	leave_days = {}
	for l in leaves:
		day = getdate(l.from_date)
		while day <= getdate(l.to_date):
			leave_days[str(day)] = l.leave_type
			day = frappe.utils.add_days(day, 1)

	by_date = {str(r.attendance_date): r for r in rows}
	tolerance = cint(frappe.db.get_default(TOLERANCE_KEY) or DEFAULT_TOLERANCE_MINS)
	shift_cache = {}
	grace_of = grace_resolver([me.name])

	days = []
	for n in range(1, last + 1):
		date = "%04d-%02d-%02d" % (year, month, n)
		att = by_date.get(date)
		marks = by_attendance.get(att.name) if att else None
		days.append(_day(date, att, holidays, leave_days, claimed, me,
		                 shift_cache, tolerance, today, grace_of,
		                 marks or punches.get(date, []), weekly_offs))
		_held_flags(days[-1], att, me)

	# ALV-328: the break the pay rules count, on the days they would count one.
	# Worked out from the punches read above, so a caller who may not read this
	# person's punches (a skip-level manager, unless the organisation allows it)
	# gets none, and nothing is worked out from an empty list.
	allowance, breaks = breaks_by_day(
		me.name, me.company,
		{str(r.attendance_date): (r.status, r.shift or me.default_shift) for r in rows},
		{d: t for d, t in times_by_date.items() if start <= d <= end})
	for day in days:
		day.update(breaks.get(day["date"], {}))

	# DIRECT REPORTS, FOR EVERYBODY - HR INCLUDED (18 Oct 2026). `can_request`
	# has always been "their own day, or a direct report's", and HR gets it only
	# where they genuinely are somebody's manager. `team_days` disagreed: it
	# handed HR the button on every row, so one HR user got no button here and a
	# button on all of them there. Settled THIS way, not the other:
	#
	#   * the raiser should not be the decider. `decide` refuses a person
	#     deciding their OWN record, not a person deciding what they themselves
	#     raised, so the only thing keeping HR's two hats apart is not offering
	#     the button;
	#   * HR loses nothing. They already decide every request, and their own
	#     route - the Attendance Request itself - is deliberately outside this
	#     window, which is the way round for an old day;
	#   * one rule instead of two. `team_days` now computes the same answer with
	#     the same call, so the two screens cannot drift apart again.
	can_request = is_self or bool(
		asker and me.name in _reports_to(asker.name, deep=False))
	# The manager switch. It never applies to somebody's own day: it is about
	# what a MANAGER may do for somebody else. An employee's own day has a
	# separate setting, `EMPLOYEE_FILING_WINDOW_KEY`, read below.
	if can_request and not is_self and not manager_on_behalf_on():
		can_request = False

	# TWO WINDOWS, ONE KEY IN THE PAYLOAD. A manager filing for somebody else is
	# bound by the manager window; a person looking at their OWN month is bound
	# by the employee window. Each is worked out with the call its own guard
	# enforces with, so the screen never offers a day the server throws on.
	# None, which blank gives for either, means the screen hides nothing.
	filing_from, filing_basis = None, None
	if can_request and not is_self:
		filing_from, filing_basis = manager_filing_from(me.name)
	elif is_self:
		filing_from, filing_basis = employee_filing_from(me.name)
	out = {
		"employee": me.name, "employee_name": me.employee_name,
		"route": attendance_levels.route_words(me.name) if is_self else None,
		"route_punch": attendance_levels.route_words(me.name, True) if is_self else None,
		"year": year, "month": month, "last_day": last,
		"tolerance_mins": tolerance,
		"late_grace_mins": org_late_grace(),
		"days": days,
		"totals": _totals(days),
		"hold_on": _switch_on(me.company),
		"notice_on": _notice_on(me.company),
		"is_self": is_self,
		"can_review": _may_review(),
		# Who may ask HR to fix a day on this record: the person themselves, or
		# their DIRECT manager.
		#
		# This was `is_self` alone, under a comment saying that a manager
		# raising one in somebody's name would put words in their mouth.
		# Surbhi settled the question the other way on 15 Oct 2026 - "let's get
		# the manager request the changes and the HR to confirm or reject it" -
		# and `raise_for_report` stamps "Raised by X on behalf of the employee"
		# on what it creates, so HR reads a request that says who is vouching
		# for the day instead of one that looks like the employee's own. The
		# words are no longer in anybody's mouth, so the reason for the old
		# answer has gone.
		#
		# DIRECT reports only, the same bound `raise_for_report` enforces
		# (Surbhi, 17 Oct 2026: "direct reports only"). It is worked out with
		# the same call for that reason: a flag that disagreed with the guard
		# would show a button that refuses when pressed. READING still reaches
		# the whole line, so a skip-level month opens as before - it is simply
		# read-only, and the screen says whose job it is.
		#
		# HR is NOT given it. They decide corrections; a reviewer who could
		# raise one as well would be deciding their own request, which SEC-9
		# forbids and `decide` already refuses.
		#
		# `asker` is read only on the path that needs it, so an employee
		# opening their own month still costs exactly the queries it did.
		"can_request": can_request,
		# THE OLDEST DAY THAT CALLER MAY FILE FOR, or None where no window
		# binds them. Returned so the screen can stop OFFERING a day it would
		# then refuse.
		#
		# `can_request` answers "may this person raise here at all", which is
		# a question about the MONTH. The filing window is a question about
		# the DAY, and the two were not the same: the form appeared on every
		# day of a report's month and the server refused the old ones with a
		# 417 - correctly, and invisibly, so it read as a dead button.
		# Surbhi, 18 Oct 2026: "if that is the case manager shouldn't be
		# allowed to raise request for that day, meaning the form shouldn't
		# be visible to them."
		#
		# One boundary per month, so the screen can compare any date against
		# it - for a MANAGER that is all it needs. For a person's OWN month the
		# joining day is an exception to the boundary, so the days it applies
		# to carry their own flag (`own_window`, added below). Worked out with
		# the SAME call the guard uses, for the same reason `can_request` is -
		# a boundary that disagreed with the guard would just move the dead
		# button rather than remove it.
		"can_request_from": filing_from,
		"can_request_basis": filing_basis,
		# Whether the TENANT allows the on-behalf path at all. Sent so the day
		# detail can say "your organisation does not allow this" instead of
		# "only this person or their manager can ask" - which would be untrue
		# with the switch off, because then their manager cannot either.
		"on_behalf_enabled": manager_on_behalf_on(),
	}
	if can_request and not is_self:
		# Slice 191 (PRIV-1): one boolean, only for the direct manager, read fresh. It draws the box; the server
		# judges again at send time. Never says whether the login is missing or disabled.
		out["needs_tick"] = bool(without_login([me.name]))
		out["asker_name"] = asker.employee_name
	if breaks:
		out["break_allowance_minutes"] = allowance
	if is_self:
		# Slice 103: so the day-fix form is drawn right. Display only; the document hook is the rule.
		out["proof_fix"] = attendance_proof.proof_needed(me.company, False)
		out["proof_away"] = attendance_proof.proof_needed(me.company, False, away=True)   # ALV-789: a timed away request
	# Slice 084: which of the person's OWN days the employee window refuses, and
	# their joining date when it is older than the boundary. Only on their own
	# month: another person's month is built from a field list with no joining
	# date, so a manager or skip-level reader has nothing to leak here. A day
	# the window leaves open carries no key at all.
	if is_self and filing_from:
		joined = me.date_of_joining
		for day in days:
			state = own_day_state(day["date"], day["date"], filing_from, joined)
			if state == "old":
				day["own_window"] = "outside"
			elif state == "joining":
				day["own_window"] = "joining"
		if joined and getdate(joined) < getdate(filing_from):
			out["joined_on"] = str(joined)
	# Slice 066: the grooming red on this month, only for a viewer its own read
	# gate lets in. Anybody else gets no `grooming` key at all, not an empty one.
	grooming = month_lines(me.name, start, end)
	if grooming is not None:
		out["grooming"] = grooming
	# Slice 188: the marks and the waive-off state of each day. No key at all where the pay rule set is off.
	from alvoraa_portal import attendance_waiver
	waivers = attendance_waiver.month_waivers(me, start, end)
	if waivers is not None:
		out["waivers"] = waivers
		# The engine's "Waived by ..." sentence is stored on the Attendance row. A viewer who is not told about a
		# day's request (a manager two or more levels up) does not get it either.
		for d in out["days"]:
			if d.get("rules_why") and "request" not in waivers["days"].get(d["date"], {}):
				d["rules_why"] = attendance_waiver.without_waiver_note(d["rules_why"])
				if not d["rules_why"]:
					del d["rules_why"]
	return out


def _distinct_punches(marks):
	"""Fold a reader's repeat scans into one punch each (ALV-315).

	A biometric reader double-reads: one arrival is stored two, three, up to
	nine times, seconds apart. At DTC 1,960 of October's 24,707 punches landed
	within a minute of the person's previous one, on 1,280 employee-days.

	**Every duplicate flips the day's parity, and parity is how this screen
	works.** Where a tenant's check-ins carry no In/Out label - DTC's carry
	none - the day is read in order, first In, next Out, and an odd count means
	a punch is missing. So a single arrival stored twice reads as a complete
	in-and-out day. Measured on DTC's October: 724 days were flagged as needing
	a leaving time when nothing was missing, and 88 days genuinely missing a
	punch were hidden, because a duplicate padded the count to even. HR was
	being sent to the wrong 812 days.

	`marks` arrives in time order - the query that builds it is ordered by time
	- so one pass is enough. Gaps are measured across the date as well as the
	clock, because a night shift's punches sit on two calendar days and the
	minutes alone would make 23:59 and 00:01 look an hour apart.

	Nothing is written. The stored rows are left exactly as they are, so this
	is reversible and no figure already computed from them changes.
	"""
	kept, last = [], None
	for m in marks:
		at = _minutes(m.get("at"))
		on = m.get("on")
		when = (getdate(on).toordinal() * 1440 + at) if at is not None and on else None
		if when is not None and last is not None and when - last <= DUPLICATE_PUNCH_MINUTES:
			continue
		kept.append(m)
		if when is not None:
			last = when
	return kept


def _day(date, att, holidays, leave_days, claimed, me, shift_cache, tolerance, today,
         grace_of, marks=(), weekly_offs=()):
	# ALV-315, before anything reads them. The punch list the page draws, the
	# In/Out labels, the missing-punch flag and the worked span are all built
	# from `marks` below, and every one of them was wrong on a day the reader
	# double-read. Collapsing once here is what keeps them agreeing with each
	# other and with the pay engine.
	marks = _distinct_punches(marks)
	d = getdate(date)
	out = {
		"date": date,
		"weekday": _calendar.day_name[d.weekday()],
		"future": d > today,
		"today": d == today,   # ALV-789: the site's today, so the page does not guess it from the browser's clock
		"holiday": holidays.get(date),
		# True for a weekly off, False for a named public holiday. Kept beside
		# `holiday` rather than replacing it: `state` stays exactly what it was,
		# so the review screen and every existing test still read the same day
		# the same way, and the calendar gains the one fact it was missing.
		"weekly_off": date in weekly_offs,
		"leave_type": leave_days.get(date),
		"status": None, "shift": None, "in_time": None, "out_time": None,
		"hours": None, "expected_hours": None, "short_by": 0.0,
		"late_entry": 0, "early_exit": 0, "is_late": False, "grace_mins": 0,
		# WHERE the grace came from (043 AC-5). The day sheet says "15 minutes
		# of grace, set by <name>", and it can only say that truthfully if it
		# knows whether the figure is this shift's own or the organisation's
		# default. Without it the screen would have to guess, and a screen that
		# guesses at a number is the thing this wave exists to stop.
		"grace_source": None,
		"attendance": None,
		"punches": list(marks),
		"shift_starts": None, "shift_ends": None,
		"late_by_mins": 0, "missing_punch": False,
		# The span the hours were measured over, where the shift measures one
		# span rather than pairing (ALV-251). None means the page pairs, which
		# is what it has always done. See `_worked_span`.
		"worked_span": None,
		"request": claimed.get(date),
	}
	if not att:
		# A day with no record is not automatically an absence. Saying so would
		# put a red mark on every weekend and on today-before-you-leave.
		out["state"] = ("future" if out["future"]
		                else "holiday" if out["holiday"]
		                else "leave" if out["leave_type"]
		                else "no_record")
		return out

	shift = att.shift or me.default_shift
	expected = _shift_minutes(shift_cache, shift) if shift else None
	hours = flt(att.working_hours)

	out.update({
		"status": att.status, "shift": shift, "attendance": att.name,
		"in_time": str(att.in_time)[11:16] if att.in_time else None,
		"out_time": str(att.out_time)[11:16] if att.out_time else None,
		"hours": round(hours, 2),
		"expected_hours": round(expected / 60.0, 2) if expected else None,
		"late_entry": cint(att.late_entry), "early_exit": cint(att.early_exit),
		"leave_type": att.leave_type or out["leave_type"],
		"state": (att.status or "").lower().replace(" ", "_") or "no_record",
	})
	# ALV-328: sent only when the pay rules have judged the day.
	if att.get("alvoraa_rules_why"):
		out["rules_why"] = att.alvoraa_rules_why
	if att.get("alvoraa_evaluated_on"):
		out["evaluated_on"] = str(att.alvoraa_evaluated_on)[:19]

	# Where the shift sits in the day, so the page can draw the worked time
	# against the expected time rather than against an arbitrary 24 hours.
	begins = _shift_start(shift_cache, shift) if shift else None
	if begins is not None and expected:
		out["shift_starts"] = _hhmm(begins)
		out["shift_ends"] = _hhmm(begins + expected)

	# How late, in minutes, measured rather than taken on trust. Frappe's
	# `late_entry` is a yes/no, and "late" without "by how much" is the kind of
	# number that starts an unfair conversation.
	#
	# `late_by_mins` stays the plain fact: minutes past the shift start. Whether
	# the day COUNTS as late is a separate question, because the organisation
	# forgives the first few minutes, and the two must not be confused. The
	# month total and the chip count `is_late`; the day itself still shows the
	# true minutes, with the grace named beside them.
	if begins is not None and att.in_time:
		# ALV-502: the one grace rule, the pay engine's own. The sheet words only
		# two sources: this shift's, or the organisation's (a category or the rule
		# set is the organisation's rule).
		out["grace_mins"], source = grace_of(me.name, _shift_row(shift_cache, shift))
		out["grace_source"] = ("shift" if source == "shift"
		                       else "organisation" if out["grace_mins"] else None)
		arrived = _minutes(str(att.in_time)[11:16])
		if arrived is not None and arrived > begins:
			out["late_by_mins"] = int(round(arrived - begins))
			out["is_late"] = out["late_by_mins"] > out["grace_mins"]

	# An odd number of punches means one never registered. That is the single
	# commonest cause of a short day and the reason this screen exists, so it
	# is named rather than left for the employee to infer from the total.
	#
	# ALV-210. DTC's biometric sync sends no In/Out at all, so every punch read
	# as "Out" and a clean in-and-out day was called a missing punch. Where any
	# punch of the day has no label, the day is read in order - first In, next
	# Out - the same way the shift itself pairs them ("Alternating entries"),
	# and a missing punch is simply an odd count.
	if any(not m["log_type"] for m in marks):
		marks = [dict(m, log_type="IN" if i % 2 == 0 else "OUT")
		         for i, m in enumerate(marks)]
		out["punches"] = marks
		out["missing_punch"] = len(marks) % 2 == 1
	else:
		ins = len([m for m in marks if m["log_type"] == "IN"])
		outs = len([m for m in marks if m["log_type"] == "OUT"])
		out["missing_punch"] = bool(marks) and ins != outs
	if not marks and att.in_time and not att.out_time:
		out["missing_punch"] = True

	# Draw the day the way the shift counts it (ALV-251). `out["punches"]` is
	# read, not `marks`, because the block above may have just labelled them.
	out["worked_span"] = _worked_span(out["punches"],
	                                  _shift_row(shift_cache, shift) if shift else None)

	# Short only past the tolerance, and only when there is a shift to be short
	# of. Without a shift there is no expectation, so inventing a shortfall
	# would invent a problem - the same rule the analytics screen uses.
	# D11: a day worked two hours or more under its shift, from the counted scans, can take two missing
	# times. The same function the server checks at send, so the button never promises what is refused.
	d0 = getdate(date)
	# Same inputs as the server's check (`punch_fix.can_be_short`): the day's own shift, not the default one, and
	# not a leave day. The server stays the authority; this only has to agree with it.
	out["short_day"] = bool(att.shift and expected and att.status != "Held" and not att.leave_type
	                        and punch_fix.short_day(
		sorted((getdate(m["on"]) - d0).days * 1440 + int(m["at"][:2]) * 60 + int(m["at"][3:5])
		       for m in out["punches"] if not m.get("set_aside")), expected))
	if expected and att.status in ("Present", "Work From Home"):
		short = (expected - tolerance) / 60.0 - hours
		if short > 0:
			out["short_by"] = round(short, 2)
	return out


def _worked_span(marks, row):
	"""First punch to last punch, where that is how the shift counts the day.

	Frappe has two settings on a Shift Type, and `calculate_working_hours`
	reads both. Set to "First Check-in and Last Check-out" it does not pair
	anything at all: it takes ONE span and measures it. Set to "Every Valid
	Check-in and Check-out" it adds each pair up.

	The strip paired regardless, so on a first-to-last shift it drew slivers
	beside a correct eight-hour total - DTC, 27 Oct 2026, three punches at
	09:53, 09:53 and 18:21 against 8.47 hours worked (ALV-251). Returning the
	span the hours were measured over is what keeps the picture and the number
	telling one story.

	None where the page should go on pairing: a shift that counts every pair,
	a day with fewer than two punches, or a strictly-log-type shift with no In
	or no Out. A lone punch deliberately falls back, because the page draws
	that as an unfinished block to the end of the shift, and "we do not know
	when you left" is the truer picture of that day than a zero-width mark.
	"""
	if not row or len(marks or ()) < 2:
		return None
	if row.get("working_hours_calculation_based_on") != "First Check-in and Last Check-out":
		return None
	if row.get("determine_check_in_and_check_out") == "Strictly based on Log Type in Employee Checkin":
		ins = [m["at"] for m in marks if m.get("log_type") == "IN"]
		outs = [m["at"] for m in marks if m.get("log_type") == "OUT"]
		return [ins[0], outs[-1]] if ins and outs else None
	return [marks[0]["at"], marks[-1]["at"]]


def _hhmm(minutes):
	minutes = int(round(minutes)) % (24 * 60)
	return "%02d:%02d" % (minutes // 60, minutes % 60)


def _minutes(hhmm):
	try:
		h, m = str(hhmm).split(":")[:2]
		return int(h) * 60 + int(m)
	except (ValueError, TypeError):
		return None


def _held_flags(day, att, me):
	"""Slice 085: what the sheet needs to say about a Held day, or about a day
	that was Held and has been released. Words only: no reason is read or sent."""
	if not att:
		return
	if att.status == "Held":
		day["held"] = True
		day["state"] = "held"
		day["missing_punch"] = False
		marks = day["punches"]
		day["held_punches"] = len(marks)
		day["held_single_is_out"] = len(marks) == 1 and marks[0].get("log_type") == "OUT"
		req = day.get("request")
		if req and req.get("state") == "waiting":
			day["held_sent_by_you"] = frappe.db.get_value(REQUEST, req["name"], "owner") == frappe.session.user
	elif att.get("alvoraa_release_how"):
		how = att.alvoraa_release_how
		req = day.get("request")
		day["released"] = {"how": how, "time": (
			(day["out_time"] or "") if how == "Machine punch"
			else (req or {}).get("missing_time") or day["out_time"] or "")}
		day["released_after_final_slip"] = is_in_final_slip(me.name, day["date"])


def _totals(days):
	def count(*states):
		return len([d for d in days if d["state"] in states])
	return {
		"present": count("present", "work_from_home"),
		"absent": count("absent"),
		"half_day": count("half_day"),
		"leave": count("on_leave", "leave"),
		"holiday": count("holiday"),
		"no_record": count("no_record"),
		"short_days": len([d for d in days if d["short_by"] > 0]),
		"hours_short": round(sum(d["short_by"] for d in days), 1),
		"missing_punches": len([d for d in days if d["missing_punch"]]),
		"held": count("held"),
		# Only days past the grace period. A day inside it is on time as far as
		# the organisation's policy is concerned, and counting it here is what
		# made this total disagree with the deduction card beside it.
		"late_days": len([d for d in days if d["is_late"]]),
		"hours_worked": round(sum(d["hours"] or 0 for d in days), 1),
	}


# ── the requests ─────────────────────────────────────────────────────────────

REQUEST_FIELDS = ["name", "employee", "employee_name", "from_date", "to_date",
                  "reason", "explanation", "half_day", "half_day_date", "docstatus",
                  "alvoraa_review_status", "alvoraa_review_note",
                  "alvoraa_reviewed_by", "alvoraa_reviewed_on", "creation"]


def request_fields():
	"""REQUEST_FIELDS, plus the capacity column when the site actually has it.

	045 AC-82 / the migration risk the `07` raised. `alvoraa_decided_as`
	installs from `after_migrate`, so a deploy that skips migrations leaves the
	column absent - and a `fields` list naming a column that is not there makes
	the READ fail, not just the write. Every screen that lists corrections would
	go blank.

	Asking the schema costs one cached lookup and means the queue degrades to
	"capacity not recorded" instead of to an error page.
	"""
	fields = list(REQUEST_FIELDS)
	try:
		if frappe.db.has_column(REQUEST, "alvoraa_decided_as"):
			fields.append("alvoraa_decided_as")
		# Slice 085: the missing time a held-day request carries.
		if frappe.db.has_column(REQUEST, "alvoraa_missing_time"):
			fields += ["alvoraa_missing_time", "alvoraa_missing_log"]
		if frappe.db.has_column(REQUEST, "alvoraa_missing_time_2"):
			fields.append("alvoraa_missing_time_2")
		# Slice 087: which punches a fix would set aside. Read to tell a punch fix from an
		# ordinary request; `_shape` turns it into one flag and sends no punch name.
		if frappe.db.has_column(REQUEST, "alvoraa_set_aside"):
			fields.append("alvoraa_set_aside")
		# ALV-419: a request waiting on the employee's Confirm, for the rows that offer Approve.
		if frappe.db.has_column(REQUEST, "alvoraa_needs_confirm"):
			fields += ["alvoraa_needs_confirm", "alvoraa_confirmed_on"]
	except Exception:
		pass
	# Slice 177: the approval-level columns (and `modified`), only where the site has them.
	return fields + attendance_levels.level_fields()


def _state(row):
	"""One word for where a request has got to.

	Read from docstatus first, because that is the only part Frappe itself
	guarantees. The review field is a label on top of it, and a site migrated
	before this slice has requests with no label at all - those must still
	report something true rather than blank.
	"""
	status = row.get("alvoraa_review_status")
	if row.get("docstatus") == 1:
		return "approved"
	if row.get("docstatus") == 2:
		return "withdrawn" if status == "Withdrawn" else "declined"
	# Still a draft. Declining and withdrawing both leave it here - Frappe will
	# not move a draft to cancelled - so the label is the only thing separating
	# them, and both have to be read or a withdrawn request reads as waiting.
	if status in ("Declined", "Withdrawn"):
		return status.lower()
	return "waiting"


SAY = {
	"waiting": _("Waiting for HR"),
	"approved": _("Approved - your attendance has been corrected"),
	"declined": _("Not approved"),
	"withdrawn": _("You withdrew this"),
}


def _evidence_set(rows):
	"""Which of these requests carry a file. **One query for the whole page.**

	A flag read per row would be one query per card on the busiest page in the
	product, which is what OPS-7 prices. The cost must be the same for 47 cards
	as for 5.
	"""
	from alvoraa_portal import expense_evidence

	return expense_evidence.has_evidence(
		REQUEST, [r.get("name") for r in rows if r.get("name")])


def _shape(row, evidence=None, keep_levels=False):
	"""One request, as the screen reads it.

	`evidence` is the set of request names that carry a file, worked out once
	for the whole page by `_evidence_set`. Passed by every list caller; when it
	is None - a single request, just created or just decided - the one lookup is
	made here, which is one query for one row rather than a cache to go stale.
	"""
	row = dict(row)
	if evidence is None:
		evidence = _evidence_set([row])
	# Slice 081: a word, never a url. The screen says "Evidence attached" and
	# the file itself only ever arrives through `open_evidence`, one per tap
	# (AQ5, AC-45).
	row["has_evidence"] = bool(row.get("name") and row["name"] in evidence)
	row["state"] = _state(row)
	row["says"] = SAY[row["state"]]
	# Slice 177: on a stamped request the words come from the one server function, and the stored
	# manager-step and manager-proof fields are not part of what an employee's screen receives.
	if not keep_levels:      # HR's queue keeps them: the turn order reads them; `to_review` strips them last
		row["record"] = attendance_levels.record_lines(row)
		said = attendance_levels.words(row)
		if said:
			row["says"], row["level"] = said["pill"], said
		for k in attendance_levels.FIELDS[2:] + ("modified",):
			row.pop(k, None)
	row["note"] = row.get("alvoraa_review_note")
	for k in ("from_date", "to_date", "half_day_date", "alvoraa_reviewed_on", "creation"):
		if row.get(k):
			row[k] = str(row[k])
	# 045 AC-82(e). What the record says about the capacity, said in words the
	# screen can print without working anything out. An empty value is "not
	# recorded" and never "Manager" - it belongs to a decision made before this
	# field existed, and guessing backwards would put a claim in the record
	# that nobody made.
	row["decided_as"] = row.get("alvoraa_decided_as") or None
	row["missing_time"] = (frappe.utils.get_time(row["alvoraa_missing_time"]).strftime("%H:%M")
	                       if row.get("alvoraa_missing_time") else None)
	row["missing_log"] = row.get("alvoraa_missing_log") or None
	row["missing_time_2"] = (frappe.utils.get_time(row["alvoraa_missing_time_2"]).strftime("%H:%M")
	                         if row.get("alvoraa_missing_time_2") else None)
	# Slice 103 (PRIV-3): the stamp and who verified are for approvers (`to_review` reads them
	# before this and sends a `proof` object); the employee's own answers never carry them.
	for k in ("alvoraa_proof_required", "alvoraa_proof_verified_by", "alvoraa_proof_verified_on",
	          "alvoraa_proof_file") + ACTING_COLUMNS:
		row.pop(k, None)
	set_aside = (row.pop("alvoraa_set_aside", None) or "").strip()
	row["punch_fix"] = bool(row["missing_time"] or set_aside)
	return row


def _notice_on(company):
	"""PRIV-1 (ALV-490 r2): does this company's monthly notice list manager-filed times?"""
	from alvoraa_portal.register_notice import notices_are_on
	return bool(notices_are_on(company))


BATCH_LINE = "One of {0} sent together."   # stored as data, not translated: the cut below must find it
_BATCH_LINE_RE = re.compile(r"\n*One of \d+ sent together\.")


def batch_line(n):
	return BATCH_LINE.format(n)


def _without_batch_line(rows):
	"""AC-80: the employee (and anyone reading a month) never sees how many others were in the send. HR's
	card reads the stored words, which keep the line."""
	for r in rows:
		if r.get("explanation"):
			r["explanation"] = _BATCH_LINE_RE.sub("", r["explanation"]).strip()
	return rows


def _my_requests_between(employee, start, end, reads_reason=True):
	rows = frappe.get_list(
		REQUEST, filters={"employee": employee, "docstatus": ("!=", 2),
		                  "from_date": ("<=", end), "to_date": (">=", start)},
		fields=request_fields() + attendance_levels.hr_view_fields(), order_by="creation asc", limit_page_length=0)
	# ALV-511: the month list keeps the LAST request it sees for a day, so the order must put the newest last.
	# With no order Frappe sorts by `modified` newest first, and a taken-back request (saved without touching
	# `modified`) came last and hid the newer one the person had sent in its place.
	evidence = _evidence_set(rows)
	mine = not is_open()
	if mine:
		open_cache()
	try:
		attendance_levels.preload(rows)      # one memo for the list, so the cost does not grow with the rows
		out = _without_batch_line([_shape(r, evidence) for r in rows])
	finally:
		if mine:
			close_cache()
	if any(r.get(attendance_levels.STEP) == "Declined" for r in out) \
			and not (reads_reason() if callable(reads_reason) else reads_reason):
		for r in out:
			attendance_levels.hide_reason(r)
	return out


@frappe.whitelist()
def my_requests(limit=20):
	"""Every request this person raised, newest first, with its real state."""
	me = _me()
	rows = frappe.get_list(
		REQUEST, filters={"employee": me.name}, fields=request_fields() + ["owner"],
		order_by="creation desc", limit_page_length=cint(limit) or 20)
	evidence = _evidence_set(rows)
	# Slice 096 (US-9): what a request a manager filed for this person says on their own card.
	cards = punch_fix.status_cards(me, rows)
	mine = not is_open()
	if mine:
		open_cache()
	try:
		attendance_levels.preload(rows)
		out = _without_batch_line([_shape(r, evidence) for r in rows])
	finally:
		if mine:
			close_cache()
	for r in out:
		r.pop("owner", None)
		if r["name"] in cards:
			r["filed_for_me"] = cards[r["name"]]
	return out


@frappe.whitelist(methods=["POST"])  # ALV-411: a write; no GET link may change attendance
def raise_correction(from_date, to_date=None, reason=None, explanation=None,
                     half_day=0, half_day_date=None, file_id=None,
                     missing_time=None, missing_log=None, missing_time_2=None):
	"""Ask HR to fix a day.

	Always for the caller's own employee record. The employee is never taken
	from the request - this endpoint is whitelisted, and a field that named
	somebody else would let anyone rewrite anyone's attendance.

	Slice 081: `file_id` is a photograph or a document the person chose to
	attach, uploaded on its own call a moment ago. **It is optional, and a
	request sent without one says nothing about it** - there is no nudge and no
	"are you sure?", because a confirm on an optional field is a nudge (081-SEC-8,
	AC-33). The form tells them plainly, before the file picker, that their
	manager reads the request and will see anything attached; that is a
	transparency control and never a restriction on the manager.
	"""
	from alvoraa_portal import expense_evidence

	me = _me()
	to_date = to_date or from_date
	if getdate(to_date) < getdate(from_date):
		frappe.throw(_("The last day cannot be before the first day."))
	if getdate(from_date) > getdate(nowdate()):
		frappe.throw(_("You cannot raise a correction for a day that has not happened yet."))
	punch_fix.refuse_away_today(reason, from_date, to_date)   # before the proof question, so nobody attaches a file first

	away = _away_time_fields(reason, missing_time, missing_time_2, from_date, to_date)
	held = {} if away else _held_request_fields(missing_time, missing_log, from_date, to_date)
	if away and not (explanation or "").strip():
		# ALV-418 (counsel, 21 Nov): a request that carries times needs a reason too.
		frappe.throw(_("Say why, so HR can decide. A reason is needed on every request."))
	if held:
		# ALV-418 (counsel, 21 Nov): a held day needs a reason too. The reason value is still
		# picked from In or Out; what the person writes goes in the explanation.
		reason = held.pop("reason")
		if not (explanation or "").strip():
			frappe.throw(_("Say why, so HR can decide. A reason is needed on every request."))
	else:
		allowed = {r["value"] for r in reasons()}
		if reason not in allowed:
			frappe.throw(_("{0} is not one of the reasons on offer.").format(reason or ""))
		if reason == "Other" and not (explanation or "").strip():
			frappe.throw(_("Please say what happened, so HR can act on it."))

	# Slice 103: proof asked for by the company, refused before anything is claimed or created.
	# The document hook is the rule; this is the same answer, said first and in words.
	if not str(file_id or "").strip() and attendance_proof.proof_needed(me.company, bool(held), away=bool(away)):
		frappe.throw(attendance_proof.missing_sentence())

	# Claimed before the request is created, for the same reason as a claim's
	# bill: the loser of two taps is refused before it has inserted anything.
	# None when nothing was attached, which is the ordinary case here.
	reserved = expense_evidence.reserve(file_id, expense_evidence.REQUEST)

	doc = frappe.get_doc({
		"doctype": REQUEST,
		"employee": me.name,
		"employee_name": me.employee_name,
		"company": me.company,
		"from_date": from_date,
		"to_date": to_date,
		"reason": reason,
		"explanation": explanation,
		"half_day": cint(half_day),
		"half_day_date": half_day_date if cint(half_day) else None,
		"alvoraa_review_status": "Waiting",
		**held, **away,
	})
	# No ignore_permissions. The Employee role holds create on Attendance
	# Request, so this is a real permission check and not a formality.
	doc.insert()
	expense_evidence.attach(reserved, expense_evidence.REQUEST, doc.name)
	return _shape(doc.as_dict())


def _held_request_fields(missing_time, missing_log, from_date, to_date):
	"""The extra fields of a request for a Held day, or {} for an ordinary one.

	A held day asks for the time and In or Out, and nothing else (PRIV-2): the
	reason is one of the existing ones, chosen here from which punch is missing.
	Whether the day really is Held is the document's own validate."""
	if not missing_time:
		return {}
	if missing_log not in ("IN", "OUT"):
		frappe.throw(_("Say whether the missing punch was in or out."))
	if str(to_date or from_date) != str(from_date):
		frappe.throw(_("A held day is one day. Send each held day on its own."))
	try:
		missing_time = frappe.utils.get_time(missing_time).strftime("%H:%M:%S")
	except Exception:
		frappe.throw(_("That time was not understood. Enter it like 18:30."))
	return {"reason": "Forgot to Punch Out" if missing_log == "OUT" else "Forgot to Punch In",
	        "alvoraa_missing_time": missing_time, "alvoraa_missing_log": missing_log}


def _away_time_fields(reason, missing_time, missing_time_2, from_date, to_date):
	"""ALV-789 (owner, 24 Dec 2026): On Duty, Work From Home, Field Work or Training sent WITH the times of the
	day, as a missed punch is. Returns the time fields to put on the request, or {} when there are none to put.

	The reason stays what the person chose. Whether the first time is an In or an Out is never sent: the
	request's own `validate` works it out from the day. Only these four reasons are read here; any other
	reason with a time goes the way it always did, through `_held_request_fields`. Everything else (one day,
	the shift's window, no future time, two times on a day with no scan, a manager only for a direct report)
	is the request's own `validate`, the same for the Desk and REST."""
	if reason not in punch_fix.AWAY_REASONS or not missing_time:
		return {}
	if str(to_date or from_date) != str(from_date):
		frappe.throw(_("Times can be added to one day at a time. Send each day on its own with its times, or send "
		               "the days with no times."))
	try:
		times = [frappe.utils.get_time(t).strftime("%H:%M:%S") for t in (missing_time, missing_time_2) if t]
	except Exception:
		frappe.throw(_("That time was not understood. Enter it like 18:30."))
	if not punch_fix.second_ready() and len(times) == 2:
		frappe.throw(_("Two times cannot be sent yet on this site. Send one time, or ask HR."))
	out = {"alvoraa_missing_time": times[0]}
	if len(times) == 2:
		out[punch_fix.SECOND] = times[1]
	return out


@frappe.whitelist(methods=["POST"])  # ALV-411: a write; no GET link may change attendance
def withdraw(name):
	"""Take back a request HR has not decided yet.

	Deleting it would be the easy path and the wrong one: it would erase the
	fact that the employee ever raised the day, which is the thing they may
	need to point at later.
	"""
	me = _me()
	doc = frappe.get_doc(REQUEST, name)
	if doc.employee != me.name:
		frappe.throw(_("That request is not yours."), frappe.PermissionError)
	if doc.docstatus != 0:
		frappe.throw(_("HR has already decided this one, so it cannot be withdrawn."))
	# **A DECLINE IS A DECISION, AND IT STAYS A DRAFT (ALV-275).** Frappe will
	# not move a draft to cancelled, so `decide` leaves a declined request at
	# docstatus 0 with HR's reason on it - which the check above cannot see.
	# Without this the employee who raised it could withdraw their own refusal:
	# the `db_set` below would overwrite "Declined" with "Withdrawn" and put
	# their own name in `alvoraa_reviewed_by` over HR's, leaving HR's note on a
	# record that says the employee took it back. The decision would vanish and
	# the row would contradict itself.
	#
	# Asked through `DONE_STATES`, the module's one definition of "stopped
	# waiting" - the HR queue below already asks it, and it is read at call
	# time, so being defined further down the file is fine.
	if doc.get("alvoraa_review_status") in DONE_STATES:
		if doc.get("alvoraa_review_status") == "Declined" and doc.get("alvoraa_mgr_step") == "Declined":
			frappe.throw(_("Your manager has already declined this one, so it cannot be withdrawn. "
			               "Raise it again if the day is still wrong."))
		if doc.get("alvoraa_review_status") == "Declined":
			# Says what happened, and what to do next - the day may still be
			# wrong, and a fresh request is how they say so.
			frappe.throw(_("HR has already declined this one, so it cannot be "
			               "withdrawn. Raise it again if the day is still wrong."))
		frappe.throw(_("You have already withdrawn this one."))
	doc.db_set({"alvoraa_review_status": "Withdrawn",
	            "alvoraa_reviewed_by": frappe.session.user,
	            "alvoraa_reviewed_on": frappe.utils.now()}, update_modified=False)
	return _shape(frappe.get_doc(REQUEST, name).as_dict())


# ── HR's side ────────────────────────────────────────────────────────────────

# The states that mean a correction has stopped waiting. `_state` reads them
# too; they are named here so a query can ask the same question the screen asks
# without re-deriving it row by row.
DONE_STATES = ("Declined", "Withdrawn")


def review_queue_filters(user=None):
	"""The filters for "corrections waiting on this caller" (W1D-05, SEC-5).

	One definition, used by the queue itself and by the frame's count, so the
	bell and the screen can never disagree (AC-51, AC-52).

	Two things it gets right that a hand-written filter dict would not:

	**Waiting is asked in the database, not in Python.** `to_review` used to
	read 50 rows by creation date and then drop the ones that were declined or
	withdrawn, so the screen could show 41 of a "50". Asking for
	`alvoraa_review_status not in (Declined, Withdrawn)` puts the state filter
	below the cap, where it belongs. A row that was never labelled - NULL or
	empty, on a site migrated before that field existed - is still waiting;
	Frappe coalesces the column for a `not in`, and a test pins it.

	**The scope depends on the caller, on purpose.** For an HR caller the queue
	is `permitted_employees()` minus themselves, so a store's HR person gets
	their store and not head office. For a reviewer who is NOT HR - a Shift
	Supervisor a tenant has given the submit permission to - nothing is
	narrowed, because they hold no HR entitlement, so an HR filter would return
	the empty set and silently kill a working flow (W1D-14, AC-52 row 4).

	Returns (filters, is_hr_scope). `filters` is never empty of conditions.
	"""
	user = user or frappe.session.user
	filters = {"docstatus": 0, "alvoraa_review_status": ["not in", list(DONE_STATES)]}
	me = _employee_for(user)
	my_name = me.name if me else None
	if my_name:
		# Your own request is not yours to decide, so it is not in your queue.
		filters["employee"] = ["!=", my_name]

	from hrms.alvoraa_hr_core.access import permitted_companies, permitted_employees

	if not permitted_companies(user):
		# Slice 099 (SEC-6): an HR login that looks after no company looks after
		# nobody. It used to fall through as "not HR" and read the whole queue.
		# A reviewer who is not HR (a Shift Supervisor) keeps today's scope.
		if {"HR Manager", "HR User"} & set(frappe.get_roles(user)):
			filters["employee"] = ["in", []]
			return filters, True
		return filters, False

	names = permitted_employees(user)
	if my_name:
		names = names - {my_name}
	if not names:
		# Entitled to nobody. An empty `in` list matches nothing, which is the
		# fail-closed answer; it is NEVER left as "no condition" (SEC-4).
		filters["employee"] = ["in", []]
		return filters, True
	filters["employee"] = ["in", sorted(names)]
	return filters, True


# ── who may decide, in what capacity, and from when (045 D-12) ──────────────
#
# 042's D-2 was never built: Wave 2 left "who may decide an attendance
# correction, and from when" open, and the fail-closed behaviour shipped - HR
# was offered nothing on a covered row at all. Surbhi answered it on
# 24 September 2026, and this is the answer:
#
#   * **HR sees a covered person's correction from day one.** They already did,
#     through `review_queue_filters`' HR scope; what was missing was the
#     labelling, so the row now says who it is with and until when.
#   * **HR may act from day three**, counted as two working days on the
#     REQUESTER'S OWN holiday list - not the decider's, and not the company's
#     default. A shop assistant in a store that closes Tuesdays gets their own
#     Tuesdays, because the clock is about how long their manager has had.
#   * **When HR acts, the record says HR decided**, not the manager.

HR_WAIT_WORKING_DAYS = 2


def _working_days_away(employee, start, days, step):
	"""Walk `days` working days from `start` - forward (step 1) or back (step -1).

	ONE counter, two callers: the HR wait walks forward from the day a request
	was raised, the manager's filing window walks back from today. A second
	counter is how the two would come to disagree about what a working day is.

	Working days are counted on the EMPLOYEE'S OWN holiday list, which in Frappe
	carries the weekly offs as Holiday rows too - so a store that closes on
	Tuesdays gets its own Tuesdays, and a weekend is never assumed to be
	Saturday and Sunday.

	**When the employee has no readable holiday list** the count falls back to
	calendar days and says so through `basis`, rather than throwing or quietly
	borrowing the company default. Walking back, that fallback is the TIGHTER
	answer - skipping a day can only push the far end further away - so missing
	configuration narrows the window rather than opening it.

	Returns (date string, basis).
	"""
	start = getdate(start)
	# Far enough that a run of holidays cannot leave the loop short, and a hard
	# stop so a holiday list full of holidays cannot spin for ever.
	span = days * 2 + 30
	edge = frappe.utils.add_days(start, span * step)
	first, last = sorted([str(start), str(getdate(edge))])
	holidays = set()
	basis = _("calendar days, because this person has no holiday list")
	try:
		# This app's own cached helper, so a screen that asks twice pays once.
		# `raise_exception=False` inside it is what stops an unset store making
		# a correction undecidable.
		hlist = holiday_list_for(employee, start)
		if hlist:
			holidays = {
				str(getdate(d)) for d in frappe.get_all(
					"Holiday",
					filters={"parent": hlist, "parenttype": "Holiday List",
					         "holiday_date": ["between", [first, last]]},
					pluck="holiday_date",
				)
			}
			basis = _("working days on this person's own holiday list")
	except Exception:
		# A missing or malformed holiday list must not make a correction
		# undecidable. Logged WITHOUT personal content: the document name is
		# enough for an authorised human to open it, and no name, id or reason
		# goes into a log line.
		frappe.log_error(
			title="attendance_correction: holiday list unreadable",
			message=f"employee={employee} while counting a working-day window",
		)

	return _walk(holidays, start, days, step), basis


def _walk(holidays, start, days, step):
	"""The counting loop of `_working_days_away`, on its own so the batch path (slice 177) uses the same
	one. `holidays` is a set of "yyyy-mm-dd" strings."""
	span = days * 2 + 30
	counted, day, walked = 0, getdate(start), 0
	while counted < days and walked < span:
		day = frappe.utils.add_days(day, step)
		walked += 1
		if str(getdate(day)) not in holidays:
			counted += 1
	return str(getdate(day))


def hr_may_act_from(doc):
	"""The date an HR caller may first decide somebody else's manager's request.

	Two WORKING days after the request was raised, counted on the requester's
	own holiday list. Returns (date string, basis).
	"""
	return _working_days_away(doc.employee, doc.get("creation") or nowdate(),
	                          HR_WAIT_WORKING_DAYS, 1)


# ── may a MANAGER file at all, and how far back (SEC-9a, SEC-10, SEC-11) ────
#
# Surbhi, 15 Oct 2026: "let's keep it a customizable window default to 48 hrs.
# else HR will do the manual adjustments themselves in case of some genuine
# case." Settled that day as two whole working days, per tenant.
#
# **REVERSED ON 18 OCT 2026, after she tested it live.** Her words:
#
# "it should be a setting per tenant in the organisation setting. First
# setting: allow manager to approve request for attendance and leaves on behalf
# of their reporting [staff]. with sub setting - how many working days is
# allowed for manager to raise approval request, default to blank meaning no
# limit. this will keep it flexible for an organisation to decide."
#
# So the switch answers "may a manager do this at all", and the window - which
# shipped first, as the only control - becomes its sub-setting, with blank
# meaning no limit.
#
# NAMED FOR THE CAPABILITY, NOT FOR ATTENDANCE. The switch covers attendance
# corrections today and leave when that is built, which is what she asked for;
# a key with "attendance" in it would need a second switch beside it and two
# answers to one question.
#
# Stored as a Frappe default and read per request - the idiom
# `alvoraa_attendance_late_grace_mins` already uses, so there is no migration
# and no new DocType, and an existing tenant needs nobody to touch their site.
#
# WHO IT BINDS, AND WHO IT MUST NOT. The window is on the MANAGER's filing path
# only. HR's own manual route is deliberately not bounded by it, because that
# route is the way out when a day is older than the window - which is what
# Surbhi's answer says. An employee raising their OWN day is not bounded by
# THIS window: an employee's own day has its own setting,
# `EMPLOYEE_FILING_WINDOW_KEY` (slice 084, Surbhi, 19 Nov 2026), which neither
# reads nor changes this one.
MANAGER_ON_BEHALF_KEY = "alvoraa_manager_on_behalf_enabled"
MANAGER_FILING_WINDOW_KEY = "alvoraa_manager_filing_window_days"
# Slice 084: how far back an employee may raise their OWN day. A separate key
# on purpose - the two settings answer different questions for different people.
EMPLOYEE_FILING_WINDOW_KEY = "alvoraa_employee_filing_window_days"


def manager_on_behalf_on():
	"""May a manager raise a request for a direct report on this tenant?

	**UNSET MEANS ON, deliberately.** This capability already ships and DTC's
	managers use it, so a switch that failed closed would take it away from
	every existing tenant the moment it was added, silently, with nobody having
	chosen that. `org_features.org_switch` is the idiom next door and it fails
	closed on purpose - right for a rule that deducts pay and starts off, wrong
	for a capability people already have. Hence a reader of its own.

	Anything other than "0" is on, so a value nobody can read cannot quietly
	remove a working screen.
	"""
	return str(frappe.db.get_default(MANAGER_ON_BEHALF_KEY) or "").strip() != "0"


def manager_filing_window_days():
	"""How many working days back a manager may file for - or None for no limit.

	**Blank is the default and it means NO LIMIT** (Surbhi, 18 Oct 2026). The
	tenant decides; the product no longer imposes two days on an organisation
	that never asked for a limit.

	NOT read as `get_default(KEY) or DEFAULT`, which is the idiom next door and
	the trap here: a stored "0" is falsy, so it would fall through the `or` and
	become the unset answer - and blank and 0 are now at OPPOSITE ends of this
	setting. Blank is no limit at all; 0 is the tightest window there is, today
	only. They must never be confused for each other.
	"""
	raw = frappe.db.get_default(MANAGER_FILING_WINDOW_KEY)
	if raw is None or str(raw).strip() == "":
		return None
	return max(0, cint(raw))


def manager_filing_from(employee):
	"""The oldest day a manager may file for about this person, or (None, None).

	ONE derivation for the guard and for both screens. A boundary worked out
	twice is a boundary that eventually disagrees with the refusal, and then
	the screen offers a day the server throws on.
	"""
	days = manager_filing_window_days()
	if days is None:
		return None, None
	earliest, basis = _working_days_away(employee, nowdate(), days, -1)
	return str(earliest), basis


def employee_filing_window_days():
	"""How many working days back an employee may raise their OWN day - or None.

	Blank is the default and means NO LIMIT; 0 means today only. Read the same
	careful way as `manager_filing_window_days`, for the same reason: a stored
	"0" is falsy, so `get_default(KEY) or DEFAULT` would turn the tightest
	setting into the unset one. Its own reader and its own key, so setting one
	window can never move the other.
	"""
	raw = frappe.db.get_default(EMPLOYEE_FILING_WINDOW_KEY)
	if raw is None or str(raw).strip() == "":
		return None
	return max(0, cint(raw))


def employee_filing_from(employee):
	"""The oldest day this employee may raise for themselves, or (None, None).

	ONE derivation for the guard, the month and the request history. Returns
	before any holiday read when no limit is set.
	"""
	days = employee_filing_window_days()
	if days is None:
		return None, None
	earliest, basis = _working_days_away(employee, nowdate(), days, -1)
	return str(earliest), basis


def own_day_state(from_date, to_date, earliest, joined):
	"""What the employee window says about one request or one day.

	"open"    - from the boundary onwards.
	"joining" - older than the boundary, but it is the joining day and nothing
	            else: the joining day is always allowed, on its own.
	"range"   - starts on the joining day and runs on to later days.
	"old"     - anything else older than the boundary.

	A blank joining date gives no exception. The sheet asks it about a single
	day (from == to) and the guard about the whole request, so the screen and
	the refusal cannot disagree.
	"""
	from_date, to_date = getdate(from_date), getdate(to_date)
	if from_date >= getdate(earliest):
		return "open"
	if joined and from_date == getdate(joined):
		return "joining" if to_date == from_date else "range"
	return "old"


def refuse_own_day_outside_window(doc, method=None):
	"""Attendance Request `validate`: keep a person's OWN day inside the window.

	On the DOCUMENT, not in the two portal endpoints, so the Desk and the REST
	API are bound too. It runs on `validate` and not `before_insert` because the
	Employee role may edit a draft after creating it: raise today, then move
	`from_date` back six months. It acts on a new record, or one whose dates or
	employee changed, so HR's submit, cancel and an edit of the explanation pay
	nothing. Someone else's record is never touched - HR and managers raise for
	other people by their own routes - and blank means no limit.

	Nothing is logged. A refusal is lawful behaviour, and HR's route stays open.
	"""
	if not (doc.is_new() or any(doc.has_value_changed(f)
	                            for f in ("from_date", "to_date", "employee"))):
		return
	if employee_filing_window_days() is None:
		return
	# Slice 085 (AC-69): a held-day request carries the missing time; a day somebody
	# worked is never shut out by the window. `validate_missing_time` runs first in
	# the hook list and refuses a time on a day that is not Held.
	# Slice 087: keyed on the server's own flag, not on "carries a time": a punch fix on an
	# ordinary day carries a time too and is held to the window.
	# "Not right" replacements are not the employee's choice either (review M1), as in the monthly limit.
	if doc.get("alvoraa_for_held_day") or doc.get("alvoraa_replaces"):
		return
	from hrms.alvoraa_hr_core.access import is_own_record

	if not is_own_record(doc.employee):
		return
	earliest, basis = employee_filing_from(doc.employee)
	joined = frappe.db.get_value("Employee", doc.employee, "date_of_joining")
	state = own_day_state(doc.from_date, doc.to_date, earliest, joined)
	if state in ("open", "joining"):
		return
	# Dates and fixed words only: nothing about the person goes in a sentence.
	day = lambda d: frappe.utils.formatdate(d, "EEE d MMM")
	if state == "range":
		frappe.throw(_("Your joining day, {0}, can be asked about on its own: set To to "
		               "the same day. Days after it that are older than {1} are HR's to "
		               "fix: tell HR which days and why.").format(day(joined), day(earliest)))
	text = " ".join([
		_("This day is older than your organisation lets you raise yourself."),
		_("The oldest day you can raise yourself is {0}, counted in {1}.").format(
			day(earliest), basis),
		_("HR can still fix it: tell HR which day it was and why."),
	])
	if joined and getdate(joined) < getdate(earliest):
		text += " " + _("The one exception is your joining day, {0}.").format(day(joined))
	frappe.throw(text)


RANGE_MAX_DAYS = 7


def _say_day(day):
	return getdate(day).strftime("%a %d %b %Y").replace(" 0", " ", 1)


@contextlib.contextmanager
def bulk_row():
	"""One row of the several-people send: a one-day row gets the same strict rules as a run of days."""
	frappe.flags.alvoraa_bulk_row = True
	try:
		yield
	finally:
		frappe.flags.alvoraa_bulk_row = False


def without_login(names):
	"""Slice 191: which of these (Active) employees have no login the portal could show a request to.
	No `user_id`, or a `user_id` whose User is missing or disabled. Two reads for any number of names.
	The batch form of `grooming._subject_user` (a test pins the two together); it does not look at
	`status`, because every caller has already limited itself to Active direct reports."""
	names = [n for n in names if n]
	if not names:
		return set()
	user_of = {e.name: e.user_id for e in frappe.get_all(
		"Employee", filters={"name": ("in", names)}, fields=["name", "user_id"], limit_page_length=0)}
	enabled = set(frappe.get_all(
		"User", filters={"name": ("in", [u for u in user_of.values() if u] or [""]), "enabled": 1}, pluck="name"))
	return {n for n in names if user_of.get(n) not in enabled}


def stamp_acting_fields(doc, method=None):
	"""before_insert (slice 191, SEC-4). Both fields start empty on every door except the portal's own
	`raise_for_report`, which sets them from the session inside `portal_filing()`. A caller's own value
	(REST, Desk, import, amend, duplicate) is never kept."""
	if not frappe.flags.get("alvoraa_portal_filing"):
		for f in ACTING_COLUMNS:
			doc.set(f, None)


def guard_acting_fields(doc, method=None):
	"""validate (slice 191, SEC-5). Nobody changes either field after the request exists, whatever their role.
	`read_only` protects nothing on save in Frappe. A change is refused; a save that keeps the same values is not."""
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	if any((doc.get(f) or None) != (before.get(f) or None) for f in ACTING_COLUMNS):
		from hrms.alvoraa_hr_core.access import refuse
		refuse(_("Who raised this request, and what they said about telling the person, cannot be changed. "
		         "Nothing was saved."), "SEC-2", "Attendance Request save", REQUEST, doc.name)


def acting_columns():
	"""The two columns this site has (a deploy without a migrate lacks them). Read by `to_review` only."""
	try:
		return [c for c in ACTING_COLUMNS if frappe.db.has_column(REQUEST, c)]
	except Exception:
		return []


def _acting_lines(rows):
	"""name -> {"by": manager's name, "told": ...} for the HR queue, from the raw rows. One read for the page."""
	ids = {r.get(ACTING_BY) for r in rows if r.get(ACTING_BY)}
	names = {e.name: e.employee_name for e in frappe.get_all(
		"Employee", filters={"name": ("in", list(ids) or [""])}, fields=["name", "employee_name"],
		limit_page_length=0)} if ids else {}
	return {r["name"]: {"by": names.get(r[ACTING_BY]) or r[ACTING_BY], "told": r.get(ACTING_TOLD) or None}
	        for r in rows if r.get(ACTING_BY)}


@contextlib.contextmanager
def portal_filing():
	"""The insert inside `raise_for_report`, the portal's one door for a manager. Marks it, so the rules
	that only that door enforces (D-2: no Confirm for a plain status fix) are not given to a request that
	was posted straight to the document."""
	frappe.flags.alvoraa_portal_filing = True
	try:
		yield
	finally:
		frappe.flags.alvoraa_portal_filing = False


def _range_rules(subject, from_date, to_date, reason, half_day):
	"""Slice 096: what a request for several days (or one row of the several-people send) must pass, on
	the server, so a direct call is held to the same rules as the screen. Reads only; each check is one
	query. Runs after the date, window and reason checks of `raise_for_report`."""
	first, last = getdate(from_date), getdate(to_date)
	if last > getdate(nowdate()):
		frappe.throw(_("You cannot raise a correction for a day that has not happened yet."))
	if (last - first).days + 1 > RANGE_MAX_DAYS:
		frappe.throw(_("{0} days at most in one request. The last day you can pick is {1}. "
		               "For more days, send a second request.").format(
			RANGE_MAX_DAYS, _say_day(frappe.utils.add_days(first, RANGE_MAX_DAYS - 1))))
	if reason not in held_day.RANGE_REASONS or cint(half_day):
		frappe.throw(_("Several days: only reasons that put a day right are offered. A reason that lowers a day, "
		               "or needs its own words, or a half day, is for one day at a time."))
	name = subject.employee_name or subject.name
	# One overlap query, not one per day.
	slip = frappe.get_all(
		"Salary Slip", filters={"employee": subject.name, "docstatus": 1, "start_date": ("<=", last),
		                        "end_date": (">=", first)},
		fields=["start_date"], order_by="start_date asc", limit_page_length=1)
	if slip:
		frappe.throw(_("{0} is already on a final salary slip. Ask HR to correct it.").format(
			_say_day(max(first, getdate(slip[0].start_date)))))
	held = frappe.get_all(
		"Attendance", filters={"employee": subject.name, "status": held_day.HELD, "docstatus": 1,
		                       "attendance_date": ("between", [first, last])},
		fields=["attendance_date"], order_by="attendance_date asc", limit_page_length=1)
	if held:
		frappe.throw(_("{0} is held. A held day needs a time, not a reason. Send it from the Held view, "
		               "or pick days that leave it out.").format(_say_day(held[0].attendance_date)))
	# Stock refuses any request not cancelled (docstatus below 2), and a Declined or Withdrawn draft is
	# still one (Surbhi, 4 Dec, Q3): so the refusal says so in words, naming the first day it touches.
	near = frappe.get_all(
		REQUEST, filters={"employee": subject.name, "docstatus": ("<", 2), "from_date": ("<=", last),
		                  "to_date": (">=", first)},
		fields=["from_date", "docstatus", "alvoraa_review_status"], order_by="from_date asc",
		limit_page_length=1)
	if near:
		day = _say_day(max(first, getdate(near[0].from_date)))
		state = near[0].alvoraa_review_status
		if state == "Declined":
			frappe.throw(_("HR already declined a request for {0}. Ask HR to file it.").format(day))
		if state == "Withdrawn":
			frappe.throw(_("A request for {0} was withdrawn. Ask HR to file it.").format(day))
		if near[0].docstatus == 1 or state == "Approved":
			frappe.throw(_("HR already approved a request for {0}. One request cannot cover it. "
			               "Pick days that leave it out.").format(day))
		frappe.throw(_("{0} already has a request waiting with HR for {1}. One request cannot cover it. "
		               "Pick days that leave it out, or wait for HR.").format(name, day))


def _refuse_outside_filing_window(employee, from_date):
	"""Refuse a manager-filed day that is older than the tenant's window.

	BLANK MEANS NO LIMIT, so there is nothing to check and any past day goes
	through. 0 MEANS "TODAY ONLY". Walking back zero working days from today
	lands on today, so the oldest filable day is today - the tightest setting on
	offer, and the reading that cannot be arrived at by accident. If 0 meant "no
	limit" the tightest-looking number would be the loosest behaviour, which is
	how a control gets switched off by somebody trying to tighten it.
	"""
	days = manager_filing_window_days()
	if days is None:
		return
	earliest, basis = _working_days_away(employee, nowdate(), days, -1)
	if getdate(from_date) >= getdate(earliest):
		return
	if days == 0:
		frappe.throw(_("Your organisation only lets a manager file for today. "
		               "Ask HR to correct an earlier day."))
	frappe.throw(
		_("This day is more than {0} working days old, so it is outside the "
		  "filing window - ask HR to correct it. The oldest day you can file "
		  "for is {1}, counted in {2}.").format(
			days, frappe.utils.formatdate(earliest), basis))


def _manager_user_for(employee):
	"""The login of this employee's own `reports_to`, or None.

	`reports_to` is the single source of truth for who somebody's manager is
	(045 AC-25). The org chart is not asked, and neither is
	`get_effective_manager`, which falls back to the first active HR Manager
	when `reports_to` is empty - a helper written to answer "who do we notify"
	must not decide "who may read" (045 AC-83 / SEC-7).
	"""
	if not employee:
		return None
	return _manager_of(employee)[0]


def _manager_name_for(employee):
	"""What to call this person's manager on screen, or None.

	**A refusal that names nobody is a bad refusal.** "This is still with their
	manager" tells an HR person to wait for somebody the product will not name,
	and nobody can chase a blank. So the name is read from the manager's own
	Employee row first - that is the name the rest of the product prints - and
	from the login's full name second.

	Only the manager's NAME comes back. No contact detail, no id, nothing else
	off that row: a refusal needs one word, not a record.
	"""
	return _manager_of(employee)[1]


def _manager_of(employee):
	"""(login, name) of this employee's `reports_to`, or (None, None).

	Asked once per call when a call memo is open (`_load_managers` fills it for
	a whole list at once), and fresh every time otherwise.
	"""
	def read():
		mgr = frappe.db.get_value("Employee", employee, "reports_to")
		if not mgr:
			return (None, None)
		row = frappe.db.get_value("Employee", mgr, ["employee_name", "user_id"],
		                          as_dict=True) or {}
		return (row.get("user_id"),
		        row.get("employee_name")
		        or frappe.db.get_value("User", row.get("user_id"), "full_name")
		        or None)

	return once(("ac_manager", employee), read)


def _load_managers(employees):
	"""Fill the call memo with every listed employee's manager in two queries.

	The bell counts the whole queue on every page load, and asking per row
	would make that grow with the number of people. Only `_manager_of`'s own
	answers are stored, so nothing here can disagree with it. A manager with no
	`employee_name` is left for `_manager_of` to read, so its fallback to the
	login's full name still applies.
	"""
	employees = [e for e in set(employees) if e]
	if not employees or not is_open():
		return
	reports = dict(frappe.get_all("Employee", filters={"name": ("in", employees)},
	                              fields=["name", "reports_to"], as_list=True))
	mgr_ids = sorted({m for m in reports.values() if m})
	mgrs = {m.name: m for m in frappe.get_all(
		"Employee", filters={"name": ("in", mgr_ids)},
		fields=["name", "user_id", "employee_name"])} if mgr_ids else {}
	for e in employees:
		m = mgrs.get(reports.get(e))
		if m is None and reports.get(e):
			continue        # their manager's record is unreadable here; ask later
		if m is not None and not m.employee_name:
			continue
		answer = (m.user_id, m.employee_name) if m else (None, None)
		once(("ac_manager", e), lambda answer=answer: answer)


def decided_as(doc, user=None):
	"""`Manager`, `HR`, or **None** - derived by the server, never declared.

	045 SEC-19. The value is worked out here from the caller's real
	relationship to the employee at the moment of the decision. There is no
	argument for it on any endpoint, and a `decided_as` in a request body
	changes nothing - a test supplies one and asserts the stored value is
	unmoved.

	The order matters: being the employee's own manager wins. Somebody who is
	both a manager and HR, deciding their own report's request, decided as the
	manager - that is the act they performed.
	"""
	user = user or frappe.session.user
	# Slice 177: on a request stamped with a manager rule the capacity is the step performed. The
	# manager's own steps are stamped "Manager" by their endpoints; anything reaching here is HR's.
	if attendance_levels.rule_of(doc) in attendance_levels.MANAGER_STAMPS:
		from hrms.alvoraa_hr_core.access import permitted_companies

		return "HR" if once(("ac_permitted_companies", user), lambda: permitted_companies(user)) else None
	if user and user == _manager_user_for(doc.employee):
		return "Manager"

	# **Not everybody who is not the manager is HR.** W1D-14: a tenant may give
	# the submit permission on Attendance Request to a Shift Supervisor, who
	# holds no HR entitlement at all and whose queue is deliberately NOT
	# narrowed. Calling them "HR" would be a false claim in an audit field, and
	# - worse - it would put them behind the two-working-day wait and silently
	# kill a flow that works today. Wave 4 was not asked to narrow that.
	#
	# So they get None, which reads as "not recorded". That is the honest
	# answer: the record does not know in what capacity they acted, because the
	# product has never had a word for it.
	from hrms.alvoraa_hr_core.access import permitted_companies

	return "HR" if once(("ac_permitted_companies", user),
	                    lambda: permitted_companies(user)) else None


def _decided_as_is_storable():
	"""Is there a column to write the capacity into?

	**This is the difference between a degraded feature and a broken one.**
	`alvoraa_decided_as` installs from `after_migrate`, so a deploy that skips
	migrations leaves the column absent. Writing to it then fails with "Unknown
	column" - and because that write is on the path EVERY decision takes, every
	attendance correction would fail, managers included, not only HR overrides.

	So the write is guarded. With no column the approval still works and only
	the capacity is lost, which reads afterwards as "not recorded" - the same
	thing a pre-existing record says.
	"""
	try:
		return bool(frappe.db.has_column(REQUEST, "alvoraa_decided_as"))
	except Exception:
		return False


def not_yours_yet(doc, capacity, user=None):
	"""Why this caller may not decide this request today, in words, or None.

	ONE ANSWER FOR `decide` AND FOR EVERY ROW THAT OFFERS THE BUTTONS. DTC,
	22 Oct 2026: HR pressed Approve on a request inside the wait below, and
	the server refused with a 403. The refusal was right; offering the button
	was not. So the row now asks this same function and draws the sentence
	instead of the buttons - the screen holds no copy of the rule.

	`capacity` is `decided_as(doc)` for the caller; passed in because both
	callers already have it.
	"""
	# **Whoever raised it does not decide it.** The note on `month()` says
	# the raiser should not be the decider, but `decide` only ever refused a
	# person deciding their OWN record. A manager who also holds an HR role
	# could raise a correction for their report and then approve it, which
	# is one person vouching for a day and accepting their own word for it.
	# The raiser is the document's owner: `raise_for_report` and
	# `raise_correction` both insert as the caller.
	user = user or frappe.session.user
	if doc.get("owner") and doc.get("owner") == user:
		return _("You raised this request, so someone else decides it.")
	# Slice 177: a stamped request has its own turn order, asked BEFORE the punch-fix clause below.
	stamp = attendance_levels.rule_of(doc)
	if stamp:
		return attendance_levels.turn_sentence(doc, stamp, user)
	# Slice 087: a punch fix is decided by HR only, and HR need not wait for a manager.
	if doc.get("punch_fix") or punch_fix.is_punch_fix(doc):
		if not punch_fix.HR_ROLES & set(frappe.get_roles(user)):
			return _("Only HR decides a punch fix.")
		return None
	# **The wait applies only where there is a manager who could act.**
	#
	# 045 AC-81, the no-manager clause. The two working days exist to give
	# the employee's own manager first refusal. Somebody with no
	# `reports_to`, or whose `reports_to` has no login, has nobody to give
	# it to - so there is nothing to wait for, and HR decides straight
	# away, which is what HR does today. Most people in a shop have no
	# manager recorded; without this clause the window stops a working flow
	# for all of them and tells them to wait for a person the product
	# cannot name.
	#
	# **This restores what HR does today. It is not a new policy.** The
	# answer behind the window was "HR sees from day one, acts from day
	# three", and it was about waiting for a MANAGER. It was never about
	# waiting for nobody.
	#
	# `_manager_user_for` is the same derivation `decided_as` uses, so the
	# two cannot drift: whoever counts as the manager for the capacity is
	# exactly whoever the wait is for.
	if capacity != "HR":
		return None
	mgr_user = _manager_user_for(doc.employee)
	if not mgr_user:
		return None
	# **A request the manager raised is not waited on.** Surbhi, 22 Oct 2026,
	# amending 045 AC-81: when the employee's own manager raised it (through
	# `raise_for_report`, which inserts as the manager), HR may decide at
	# once. The wait gives the manager first refusal, and the manager cannot
	# decide what they raised themselves - so HR would be waiting for nobody.
	if doc.get("owner") == mgr_user:
		return None
	# **And only when that manager can decide at all.** Surbhi, 23 Oct 2026:
	# approving is submitting, and on standard permissions only HR User, HR
	# Manager and System Manager may submit an Attendance Request. A manager
	# with just the Employee role - most line managers, Vaneet at DTC
	# included - can never decide, so HR waiting two days for them was
	# waiting for nobody. The wait gives first refusal only to a manager the
	# permission system lets decide.
	# One lookup per manager, not per request (slice 076: it was a DocShare query
	# for every queued row, twice a call). With no cache open it runs each time.
	if not once(("ac_mgr_submit", mgr_user),
	            lambda: frappe.has_permission(REQUEST, "submit", user=mgr_user)):
		return None
	may_act_from, basis = hr_may_act_from(doc)
	if getdate(nowdate()) >= getdate(may_act_from):
		return None
	mgr = _manager_name_for(doc.employee)
	# Says what happened, why, and what to do next - never "not allowed".
	# **And it names the person.** Where the record holds no name at all it
	# says plainly who to go to, instead of an anonymous "their manager".
	if mgr:
		return _("This is still with {0} until {1}. You can decide it as HR "
		         "from then, counted as two {2}.").format(
			mgr, frappe.utils.formatdate(may_act_from), basis)
	return _("This is still with the manager on this person's record until "
	         "{0} - the record has no name for them. You can decide it as HR "
	         "from then, counted as two {1}. To act sooner, ask HR to check "
	         "who this person reports to.").format(
		frappe.utils.formatdate(may_act_from), basis)


def _with_decide_flag(rows, user=None):
	"""Add `can_decide` and `not_yet` to each waiting row, from `not_yours_yet`.

	Asked once per person, day raised and raiser, not once per row. The
	managers behind the whole list are read in two queries into a memo that
	lives for this call only, so the bell can count the whole queue without
	growing with the number of people.
	"""
	mine = not is_open()
	if mine:
		open_cache()
	try:
		_load_managers(r.get("employee") for r in rows)
		attendance_levels.preload(rows)
		seen = {}
		for r in rows:
			key = (r.get("employee"), str(r.get("creation") or "")[:10], r.get("owner"),
			       r.get("name") if attendance_levels.rule_of(r) else None)
			if key not in seen:
				doc = frappe._dict(r)
				seen[key] = not_yours_yet(doc, decided_as(doc, user), user)
			r["not_yet"] = seen[key]
			r["can_decide"] = not seen[key]
			if attendance_levels.rule_of(r):
				# Slice 177: worked out here, inside the memo that is open for this whole list.
				r["with_manager"] = attendance_levels.with_manager(r)
				r["trail"] = attendance_levels.trail(r, user or frappe.session.user)
	finally:
		if mine:
			close_cache()
	return rows


@frappe.whitelist()
def to_review(limit=50):
	"""What is waiting on this caller to decide.

	`get_list` under the caller's own permissions, so an organisation that has
	scoped Attendance Request by department gets that scoping here for free,
	on top of the scope in `review_queue_filters`.

	The return shape is unchanged - a plain list - because today's page reads it
	as one. The frame's bell counts the SAME filters without the cap, so when
	there are more waiting than the cap, the bell's number is the true total and
	the new Inbox page says "showing the first 50 of 60" beside it (N3).
	"""
	if not _may_review():
		frappe.throw(_("You do not review attendance corrections."), frappe.PermissionError)
	filters, _is_hr = review_queue_filters()
	cap = cint(limit) or 50
	# Slice 177: with approval levels the oldest rows are the ones still with a manager, and they would
	# fill the cap and push out rows HR can decide. So where a stamped request exists the whole queue is
	# read, the ones still with a manager leave (they are in HR's read-only group), and the cap is applied
	# to what is left. Without one the read is exactly what it was.
	levelled = attendance_levels.has_fields() and bool(frappe.db.exists(
		REQUEST, {"docstatus": 0, attendance_levels.F_RULE: ["in", list(attendance_levels.MANAGER_STAMPS)]}))
	rows = frappe.get_list(
		REQUEST, filters=filters,
		fields=request_fields() + ["owner"] + attendance_proof.proof_columns() + acting_columns(),
		order_by="creation asc", limit_page_length=0 if levelled else cap)
	# Slice 103: read from the raw rows, because `_shape` drops the proof columns.
	proofs = attendance_proof.proof_rows(rows)
	# Slice 191: the same, for the two facts HR reads ("Raised by", "Told in person").
	acting = _acting_lines(rows)
	# The state filter is in the query now, so nothing should fall out here.
	# The line stays as a second lock: `_state` is the screen's own definition
	# of waiting, and if the two ever disagree the screen must win.
	_evidence = _evidence_set(rows)
	rows = _with_decide_flag(
		[r for r in (_shape(x, _evidence, keep_levels=True) for x in rows) if r["state"] == "waiting"])
	if levelled:
		rows = [r for r in rows if not r.get("with_manager")][:cap]
	# Read only to decide who raised it. The raiser's login is not part of
	# the row, so it is not sent.
	cards = punch_fix.card_context(rows)
	mine = _employee_for(frappe.session.user)
	# Slice 096 (v8): HR only, one line "a query was sent, read it in your To Do", worked out by looking for
	# the ToDo given to THIS caller. Never the words, and nothing on the request itself.
	asked = punch_fix._query_todos([r["name"] for r in rows], user=frappe.session.user) if _is_hr else set()
	for r in rows:
		r.pop("owner", None)
		for k in attendance_levels.FIELDS[1:] + ("modified", "with_manager"):
			r.pop(k, None)
		# Slice 103 Part B: may THIS caller mark the proof verified? Only the server's `verify_proof`
		# decides; this decides whether to offer the button.
		p = proofs[r["name"]]
		p["can_verify"] = bool(r.get("can_decide") and p.pop("one_file") and p["state"] == "attached"
		                       and not (mine and mine.name == r["employee"]))
		r["proof"] = p
		if r["name"] in acting:
			r["acting"] = acting[r["name"]]
		r["query_in_todo"] = r["name"] in asked
		# Slice 087: Now, If approved and the token the approval needs, from the same
		# function the approval runs. Never cached.
		if r.get("punch_fix"):
			r["card"] = punch_fix.card(r, cards)
		# Slice 085: what approving a held day's request will do (Q3). Only the old screen reads it,
		# and only when the card could not be made (a site that has not migrated yet).
		if r.get("missing_time") and not r.get("card"):
			r["held_preview"] = preview(r["employee"], r["from_date"], r["missing_time"],
			                            r["missing_log"])
	return rows


def _refuse_if_workflow_governs():
	"""ALV-434: an organisation's own Workflow on Attendance Request blocks every approval here.

	The portal approves a draft straight to submitted. A Workflow that expects its own
	steps (Draft -> Submit for Approval -> Pending Approval -> Approve) refuses that move
	with "Workflow State transition not allowed from Draft to Approved" - at Grace, from
	18 Oct to 22 Nov 2026, no portal approval could succeed. Said first, in words the
	approver can act on, and before anything is written.
	"""
	from frappe.model.workflow import get_workflow_name

	workflow = get_workflow_name(REQUEST)
	if workflow:
		frappe.throw(
			_("This request cannot be approved here, because your organisation has its own "
			  "approval steps switched on for attendance requests (the workflow \"{0}\"). "
			  "Nothing was changed. Ask your system administrator to switch that workflow "
			  "off, so requests are approved here.").format(workflow),
			title=_("Not approved"))


def _submit_or_say_why(doc):
	"""Submit, and never let a refusal reach the approver with no sentence (ALV-434).

	Frappe's own permission check inside `submit()` raises PermissionError with NO
	message, which the portal can only show as "Something went wrong at the office".
	A refusal that already carries words (our own hooks, the tenant's scripts) is
	passed on untouched.
	"""
	try:
		doc.submit()
	except frappe.PermissionError:
		if frappe.local.message_log:
			raise
		frappe.throw(
			_("You are not allowed to approve this request. Nothing was changed. "
			  "Ask an HR Manager of {0} to approve it.").format(
				frappe.db.get_value("Employee", doc.employee, "company") or _("this company")),
			frappe.PermissionError, title=_("Not approved"))


def decide_gates(doc, name, endpoint):
	"""Every gate on deciding one request, in the order `decide` always asked them. Returns the
	caller's capacity. Raises the same sentences. `decide` and `attendance_proof.verify_proof`
	both call it, so "same gates as decide" is true by construction (slice 103). A move, not a
	change: `endpoint` only names the caller in the refusal log."""
	# **TWO QUESTIONS, BECAUSE ONE OF THEM IS NOT ENOUGH (ALV-269).**
	#
	# `get_doc` above makes no read check, and `db_set` on the decline path
	# makes none either, so anybody holding the submit permission could decline
	# any employee's draft by naming it - the names are sequential - and read
	# the explanation back out of the return value. Approving was never exposed,
	# because `submit()` asks the first question below itself. The asymmetry was
	# the original fault.
	#
	# FIRST: may they submit THIS document? `_may_review` only asked whether
	# they may submit AN Attendance Request. This applies the tenant's own User
	# Permissions, which is exactly what `submit()` does, so decline can never
	# be more permissive than approve.
	#
	# Asked as `has_permission` and refused by hand, not as `check_permission`.
	# Frappe raises `PermissionError` with NO message, and nothing on the client
	# reads the field it puts the sentence in - the reviewer would have been
	# told "Something went wrong at the office", and nothing would have been
	# logged. `refuse` gives them a sentence and writes the SEC-17 line, so a
	# probe leaves a trace.
	#
	# SECOND: are they entitled to this employee at all? Frappe can only narrow
	# by User Permissions, and our HR logins hold none, so the first question
	# answers "yes, anybody" on every tenant we run. The HR queue beside this is
	# narrowed by `permitted_companies`, so without the second question the
	# screen shows one company and the endpoint accepts any name - ALV-259's
	# fault again, one surface over.
	from hrms.alvoraa_hr_core.access import refuse

	if not doc.has_permission("submit"):
		refuse(_("You cannot decide that request. Ask HR if it should be yours "
		         "to decide."), "SEC-17", endpoint,
		       REQUEST, name)
	_refuse_outside_scope(doc.employee, endpoint, name)
	# Approve and decline alike: deciding your own correction is not a review.
	# The before_submit hook repeats this for the desk and the REST API.
	from hrms.alvoraa_hr_core.access import refuse_own_decision
	refuse_own_decision(doc.employee, REQUEST, doc.name, endpoint)
	# Slice 099 (Q10): the entitled reviewer who is too late is told who got
	# there first, from the stamp `decide` itself wrote. A withdrawn request
	# keeps the old sentence: the stamp then names the employee, not a decider.
	review_status = doc.get("alvoraa_review_status")
	if review_status != "Withdrawn" and (doc.docstatus == 1 or review_status == "Declined"):
		from alvoraa_portal.hr_api import already_decided_sentence
		frappe.throw(already_decided_sentence(
			doc.docstatus == 1, doc.get("alvoraa_reviewed_by")))
	if doc.docstatus != 0 or review_status in ("Declined", "Withdrawn"):
		frappe.throw(_("This one has already been decided."))

	# 045 AC-81 / AC-82 / D-12. The capacity is derived here, from the caller's
	# real relationship to the employee at this moment. Nothing in the request
	# body can influence it - `decide()` takes no `decided_as` argument, and
	# adding one later would be a change somebody has to make on purpose.
	capacity = decided_as(doc)
	not_yet = not_yours_yet(doc, capacity)
	if not_yet:
		frappe.throw(not_yet, frappe.PermissionError)
	return capacity


@frappe.whitelist(methods=["POST"])  # ALV-411: a write; no GET link may change attendance
def decide(name, approve, note=None, seen=None):
	"""Approve or decline one request.

	Approving submits it, and the submit is what makes Frappe HR write the
	corrected Attendance row - the correction is never written here. Declining
	leaves the document as a draft with a reason on it, because Frappe will not
	move a draft to cancelled and deleting it would destroy the record.
	"""
	if not _may_review():
		frappe.throw(_("You do not review attendance corrections."), frappe.PermissionError)

	# Locked, so two people pressing Approve at once decide it once (slice 087, SEC-7).
	try:
		doc = frappe.get_doc(REQUEST, name, for_update=True)
	except frappe.DoesNotExistError:
		# 099: a name that does not exist reads exactly like one outside the caller's scope,
		# with no second "not found" message, so request names cannot be walked.
		frappe.clear_messages()
		from hrms.alvoraa_hr_core.access import refuse
		refuse(_("That employee is outside the companies and branches you look "
		         "after."), "SEC-17", "attendance_correction.decide", REQUEST, None)
	capacity = decide_gates(doc, name, "attendance_correction.decide")

	stamp = {"alvoraa_review_note": (note or "").strip() or None,
	         "alvoraa_reviewed_by": frappe.session.user,
	         "alvoraa_reviewed_on": frappe.utils.now()}
	# Guarded on the column existing. A deploy that skipped migrations must
	# lose the capacity, not the approval - see `_decided_as_is_storable`.
	#
	# `capacity` is None for a reviewer who is neither the manager nor HR - a
	# Shift Supervisor a tenant has given the submit permission to (W1D-14).
	# Nothing is written for them, so the record says "not recorded" rather
	# than making a claim the product has no word for.
	if capacity and _decided_as_is_storable():
		stamp["alvoraa_decided_as"] = capacity

	if cint(approve):
		if punch_fix.is_punch_fix(doc):
			# The one door (SEC-1): approved on exactly what the card showed, and only here.
			if not seen or seen != punch_fix.seen_token(doc):
				frappe.throw(_("This day changed after you opened it. Open it again."))
			doc.flags.punch_fix_decided = True
		_refuse_if_workflow_governs()
		doc.update(stamp)
		# submit() runs its own permission check, so _may_review() above is a
		# clear message rather than the only thing standing in the way.
		_submit_or_say_why(doc)
		result = _shape(frappe.get_doc(REQUEST, name).as_dict())
		# A held day released after its slip was final: HR is told in words (Q4).
		result["slip_final"] = frappe.flags.get("held_slip") == "final"
		if result.get("punch_fix"):
			# The real status, so HR's toast can say what happened (slice 087, N3).
			result["day_status"] = frappe.db.get_value(
				"Attendance", {"employee": doc.employee, "attendance_date": doc.from_date, "docstatus": 1}, "status")
			# Slice 104, AC-48: a held day released while its month's slip is still a draft. The server
			# picks the sentence from the real slip state (the draft was just re-priced). The two
			# final-slip sentences name an arrear, which this slice does not build, so they are not here.
			if doc.get("alvoraa_for_held_day") and frappe.flags.get("held_slip") == "refreshed" \
					and result["day_status"] != held_day.HELD:
				result["slip_note"] = _("Approved. The day is paid on {0}'s slip, which is still a draft.").format(
					frappe.utils.formatdate(doc.from_date, "MMMM"))
		return result

	if not (note or "").strip():
		frappe.throw(_("Please say why, so the employee knows what to do next."))
	stamp["alvoraa_review_status"] = "Declined"
	attendance_levels.stamp_outcome(doc, frappe.session.user)
	doc.db_set(stamp, update_modified=False)
	return _shape(frappe.get_doc(REQUEST, name).as_dict())


# ── a manager's whole team, one page ─────────────────────────────────────────
#
# Surbhi, 17 Oct 2026: "we would need one page with filter for all the
# reporting persons first", and "only attendance facts".
#
# ATTENDANCE FACTS ONLY. No quarters, no marks, no money. A manager confirming
# what happened on a Tuesday does not need to know what their team earns, and
# putting it on the screen would hand every manager their reports' pay as a
# side effect of a correction workflow.
#
# The day's SHAPE is what a manager needs: who has no clock-out, who is absent
# on a day they badged in, who is simply absent. Those three are the whole job.

# What a day needs, worst first. The order IS the value of the page: a manager
# opening it should meet the days somebody must act on, not scroll to them.
#
# ALV-211 split "absent but badged in" in two, because they need different
# answers. "absent_not_counted": a punch fell outside the shift's window (or
# was never linked to a shift), so the system did not count it - a setup
# fault. "absent_short": every punch counted and the hours were still under
# the shift's absent threshold - a real short day.
NEEDS = ("no_clock_out", "absent_not_counted", "absent_short", "absent", "short", "ok")


def counted_scans(punches):
	"""How many scans this day COUNTS as, repeat scans folded (ALV-649).

	A reader often reads the same card twice as somebody walks past, so the number of
	rows saved is not the number of events that happened. `punch_minutes` drops the
	seconds and folds anything within DUPLICATE_PUNCH_MINUTES of the scan before it,
	which is the same fold the pay engine and the held-day decision use.

	THE ONE DEFINITION for this screen. `_flag` and the row `team_days` returns both read
	it, so the "Counted" column and THIS SCREEN'S flag cannot drift apart.

	It is NOT the same bucketing as the held-day decision: `held_day._day_logs` groups a
	day's punches by the day its SHIFT started (ALV-402), this groups by calendar date, so
	on a shift crossing midnight the two look at different punches. Inside one bucket the
	fold itself is order-proof - `collapse_duplicate_punches` sorts first. Narrowing that
	gap is ALV-402's work, not this one's.

	ALV-649 exists because the two numbers already looked as if they had drifted:
	HR-EMP-00001 on 5 Dec 2026 has scans at 21:01:48 and 21:01:52, four seconds apart,
	so four rows are saved and three events are counted - an odd number, which is why
	the day is held. The sheet printed 4 and the phone said one scan was missing, and
	both were right.
	"""
	return len(punch_minutes([get_datetime(p.time) for p in punches]))


def _flag(row, punches, shift, counted):
	"""What is wrong with this day, in one word.

	Judged from the attendance record, the day's punches and the shift row,
	NOT from the pay engine - this screen reads the same whether or not a rule
	set is switched on.

	`counted` is `counted_scans(punches)`, worked out by the caller so one day is never
	folded twice. It is REQUIRED, and has no default: a default would be the one route by
	which a caller could hand this function a `counted` that disagrees with the `punches`
	beside it, which is the exact drift ALV-649 exists to abolish.
	"""
	status = (row.get("status") or "").strip()
	# Repeat scans folded first, as the pay engine folds them (ALV-338 review).
	# With no hour thresholds (13 Nov rule) a double-read arrival is a Present row
	# the engine HOLDS; counted raw it would read as a finished two-punch day and
	# leave the held pay with nobody prompted to confirm the time.
	if counted % 2 == 1:
		# ATT-06. One punch is not a short day, it is an unfinished one, and it
		# is the single commonest thing a manager is asked about. ALV-351: three
		# or five punches are unfinished too - the pay engine holds them the
		# same way - so they ask for the same leaving time.
		return "no_clock_out"
	if status == "Absent":
		if not punches:
			return "absent"
		if any(not p.shift_start for p in punches):
			return "absent_not_counted"
		if shift and shift.start_time is not None and shift.end_time is not None:
			# The shift's own window: from its start less the early allowance to
			# its end plus the late one. A night shift ends the next day.
			day = datetime.combine(getdate(row.get("attendance_date")), time())
			opens = day + shift.start_time - timedelta(
				minutes=cint(shift.begin_check_in_before_shift_start_time))
			closes = day + shift.end_time + timedelta(
				minutes=cint(shift.allow_check_out_after_shift_end_time))
			if shift.end_time <= shift.start_time:
				closes += timedelta(days=1)
			if any(not opens <= get_datetime(p.time) <= closes for p in punches):
				return "absent_not_counted"
		return "absent_short"
	if status == "Half Day":
		return "short"
	return "ok"


def _punches_by_day(people_ids, from_date, to_date):
	"""Each person's punches on each day, in one read.

	One punch is the signal this page exists for, and it cannot be read off the
	Attendance row: a day with one punch and a day with none both show no
	out-time and nought hours, and they need opposite answers from a manager.
	`shift_start` says whether Frappe linked the punch to a shift at all.
	"""
	days = {}
	if not people_ids:
		return days
	for p in frappe.get_all(
			"Employee Checkin",
			filters=punch_fix.counting_only({"employee": ("in", people_ids),
			         "time": ("between", [str(from_date) + " 00:00:00",
			                              str(to_date) + " 23:59:59"])}),
			fields=["employee", "time", "shift_start"], limit_page_length=0):
		days.setdefault((p.employee, str(p.time)[:10]), []).append(p)
	return days


@frappe.whitelist()
def team_days(from_date=None, to_date=None, employee=None, only=None,
              depth="direct", department=None, branch=None,
              start=0, page_length=50, limit=2000):
	"""Every day across the caller's team, with what needs a look first.

	`employee` narrows to one person. `only` keeps a single flag, or "held"
	(the status), for the filter chips. `department` and `branch` narrow the people.

	`depth` is "direct" or "all". Surbhi, 17 Oct 2026: a manager may only ACT
	for a direct report, so the page opens on the people they can actually do
	something about. "all" shows the whole line they are accountable for, which
	is the same choice Attendance Insights already offers. HR sees everybody
	either way, so it does nothing for them.

	ONE PAGE AT A TIME. HR opens this across the whole company - 363 people on
	DTC - so `start` and `page_length` return a slice, and `total` says how many
	there were. The counts are deliberately for the WHOLE period and not the
	page: a chip reading "4 need a look" has to mean four altogether, or a
	manager stops at the end of page one believing they are done.

	Paging bounds the payload, NOT the server's reading. The flags depend on
	punch counts worked out after the query, so the window has to be read and
	flagged before it can be sliced. What bounds the reading is the period: a
	fortnight by default, three months at most.

	PERMISSION IS DECIDED HERE, NOT LEFT TO A FILTER. A manager holds no
	blanket read on Attendance, so a `get_list` would return an empty page that
	looks broken rather than a refusal that explains itself - the same reason
	`whose_months_i_can_open` reads with `get_all` once it has settled who the
	caller may see. The team is settled first, every row is inside it, and the
	read is explicit.
	"""
	from hrms.alvoraa_hr_core.access import (permitted_branches, permitted_companies,
	                                         permitted_employee_filters)

	me = _employee_for(frappe.session.user)
	may_review = _may_review()
	standing = _export_standing()
	limited_branches = None
	if may_review:
		team = None              # HR: their entitlement, narrowed below if asked
	else:
		if not me:
			frappe.throw(_("Your user is not linked to an employee record, so "
			               "there is nobody you can open."), frappe.PermissionError)
		team = _reports_to(me.name, deep=(str(depth) == "all"))
		if not team:
			return {"people": [], "rows": [], "counts": {}, "nobody": True,
			        "total": 0, "start": 0, "page_length": cint(page_length) or 50,
			        "from_date": str(getdate(from_date or nowdate())),
			        "to_date": str(getdate(to_date or nowdate()))}

	# Slice 102: the whole scope is settled FIRST, whoever is asked for, so the Department and
	# Branch lists below can be drawn from it. They used to be drawn from the filtered reply,
	# so choosing one filter took the choices away from the others.
	if team is None:
		# **The HR ENTITLEMENT, not every employee on the site (ALV-259).**
		#
		# This read is `get_all`, which applies no permissions - deliberately,
		# for the reason in the docstring above - so the scope has to be in the
		# filters, and it was not. A store's HR person, entitled to one branch,
		# was shown everybody with their arrival times, departure times and
		# punches, while the picker beside it correctly offered only their own
		# store. The screen looked right, which is why it went unseen.
		#
		# `permitted_employee_filters` is the same definition the review queue
		# uses, so the two surfaces cannot drift. Active only, because this page
		# is about who is in today; the helper returns every status on purpose.
		#
		# NARROWED WHENEVER THERE IS ANY ENTITLEMENT TO NARROW BY. A tenant's
		# central HR login - HR Manager with no Employee record and no Company
		# permission, which is how the admin logins are set up - has no
		# companies, and the helper fails closed, so applying it unconditionally
		# would show them NOBODY. Hence the condition.
		#
		# BUT THE BRANCH IS ASKED SEPARATELY, and that is not a tidy-up.
		# `permitted_companies` falls back to the caller's own ACTIVE Employee
		# record, so a store HR person whose record stops being Active has no
		# companies - and a company-keyed guard would then hand them the whole
		# site. The ordinary way that happens is somebody leaving: the Employee
		# is marked Left, the login is not disabled yet, and they would GAIN
		# site-wide attendance instead of losing it. `attendance_analytics`
		# already asks the branch on its own for this reason (DEF-8).
		scope = {"status": "Active"}
		if permitted_companies():
			scope = dict(permitted_employee_filters(), status="Active")
		else:
			branches = permitted_branches()
			if branches is not None:
				scope["branch"] = ["in", branches]
		# What the scope REALLY narrows by, for the Download line and its audit
		# row. A System Manager who also holds a Branch permission is not
		# narrowed (`permitted_employee_filters` returns before it asks), so
		# reading the permission directly would say "your branches only" about a
		# whole-site list.
		limited_branches = (scope.get("branch") or [None, None])[1]
		scope_ids = frappe.get_all("Employee", filters=scope,
		                           pluck="name", limit_page_length=0)
	else:
		scope_ids = list(team)

	if employee:
		# One person: the same gate the month view uses, so a manager cannot
		# reach outside their tree by naming somebody.
		subject, _is_self = _subject(employee)
		people_ids = [subject.name]
		limited_branches = None   # as before: the Download line names branches only for a list, not one person
	else:
		people_ids = scope_ids

	today = getdate(nowdate())
	to_date = getdate(to_date or today)
	from_date = getdate(from_date or frappe.utils.add_days(to_date, -13))
	if from_date > to_date:
		frappe.throw(_("The last day cannot be before the first day."))
	if (to_date - from_date).days > 92:
		frappe.throw(_("Please choose a period of three months or less."))

	# Narrowed on the PEOPLE rather than on their days, so a department filter
	# empties the person picker too and the page stays self-consistent.
	who_filters = {"name": ("in", people_ids or [""])}
	if department:
		who_filters["department"] = department
	if branch:
		who_filters["branch"] = branch
	people = {p.name: p for p in frappe.get_all(
		"Employee", filters=who_filters,
		fields=["name", "employee_name", "designation", "department", "branch",
		        "default_shift"]
		# The file's Company and Employee number columns. Only for a caller who
		# may download: the same list goes to every manager looking at their own
		# reports, and a payroll number there would be a visibility change nobody
		# asked for (slice 100, D-4).
		+ (["company", "employee_number"] if standing == "yes" else []),
		order_by="employee_name asc", limit_page_length=0)}
	if department or branch:
		people_ids = list(people.keys())

	# The lists the Person, Department and Branch boxes offer, drawn from the caller's whole scope so choosing one
	# filter never takes the choices away from another. With no filter set `people` IS the whole scope, so
	# nothing more is read, and `everyone` is left out (None, never []: an empty list is truthy in JS and would
	# empty the box). With a filter set, one read of the scope: Department and Branch stay whole, and `everyone`
	# is narrowed by the chosen department and branch - never by the chosen person - so the box never offers
	# somebody the filters would then hide. Same ids as the scope above, so nobody outside it is named.
	if employee or department or branch:
		pool = frappe.get_all("Employee", filters={"name": ("in", scope_ids or [""])},
		                      fields=["name", "employee_name", "department", "branch"],
		                      order_by="employee_name asc", limit_page_length=0)
		everyone = [{"name": o.name, "employee_name": o.employee_name} for o in pool
		            if (not department or o.department == department) and (not branch or o.branch == branch)]
	else:
		pool, everyone = people.values(), None

	rows = frappe.get_all(
		"Attendance",
		filters={"employee": ("in", people_ids or [""]), "docstatus": 1,
		         "attendance_date": ("between", [str(from_date), str(to_date)])},
		fields=["name", "employee", "attendance_date", "status", "working_hours",
		        "shift", "in_time", "out_time", "late_entry", "early_exit"],
		order_by="attendance_date desc", limit_page_length=0)

	punches_on = _punches_by_day(people_ids, from_date, to_date)
	shift_cache, grace_of = {}, grace_resolver(people_ids)
	# Every shift on these rows, read once - never once per row.
	shifts = {s.name: s for s in frappe.get_all(
		"Shift Type",
		filters={"name": ("in", list({r.shift for r in rows if r.shift}) or [""])},
		fields=["name", "start_time", "end_time",
		        "begin_check_in_before_shift_start_time",
		        "allow_check_out_after_shift_end_time",
		        "working_hours_threshold_for_absent", "enable_early_exit_marking"],
		limit_page_length=0)}

	# Which rows this caller may actually ACT on, answered with the same two
	# questions `month()` asks and the same two the guard enforces.
	#
	# WHAT CHANGED, 18 Oct 2026. This said `can_raise_all = bool(may_review)`,
	# so HR got the button on every row while `month()` gave them none - the
	# same user, two answers, found by pressing it live. Acting now stops at
	# the DIRECT reports for everybody, HR included; the reasoning is on
	# `can_request` in `month()`.
	#
	# An empty set when the tenant has switched the capability off, so a
	# switched-off tenant sees no buttons rather than buttons that refuse.
	direct_ids = set()
	if me and manager_on_behalf_on():
		direct_ids = set(_reports_to(me.name, deep=False))

	# The window, per person, because it is counted on the EMPLOYEE'S OWN
	# holiday list - a store that shuts on Tuesdays gets its own Tuesdays.
	# Worked out only for the people this caller can act for and only when a
	# window is set, so the common cases - no limit, or nobody to act for -
	# cost nothing, and HR opening 363 people costs nothing either.
	filing_from = {}
	if direct_ids and manager_filing_window_days() is not None:
		for emp in direct_ids.intersection(people_ids):
			filing_from[emp] = manager_filing_from(emp)[0]

	out, counts = [], {}
	for r in rows:
		who = people.get(r.employee)
		if not who:
			continue
		day_punches = punches_on.get((r.employee, str(r.attendance_date)), [])
		n = len(day_punches)
		# ALV-649: folded once, read twice - by the flag below and by the row's
		# "counted". The two can never disagree about the same day.
		counted = counted_scans(day_punches)
		shift = shifts.get(r.shift)
		flag = _flag(r, day_punches, shift, counted)
		counts[flag] = counts.get(flag, 0) + 1
		# Slice 102: "held" is a STATUS, not one of the flags (a held day with one punch reads
		# no_clock_out, one with two reads ok), so it is chosen on the status. Counted beside the
		# flags, inside the same scope loop, so the chip's number is the caller's own people only.
		if r.status == held_day.HELD:
			counts["held"] = counts.get("held", 0) + 1
		if only and (r.status != held_day.HELD if only == "held" else flag != only):
			continue
		out.append({
			"attendance": r.name,
			"employee": r.employee,
			"employee_name": who.employee_name,
			"designation": who.designation,
			"department": who.department,
			"branch": who.branch,
			"date": str(r.attendance_date),
			"status": r.status,
			"hours": flt(r.working_hours, 2),
			"shift": r.shift,
			"in_time": str(r.in_time)[11:16] if r.in_time else None,
			"out_time": str(r.out_time)[11:16] if r.out_time else None,
			"punches": n,
			# ALV-649: how many of those `n` saved scans the system actually counts.
			# Equal to `punches` on an ordinary day; smaller when a reader double-read.
			"counted": counted,
			"flag": flag,
			# The hours below which the shift marks a day Absent, so the
			# screen can say "under 2 hours worked". None when the shift sets
			# none.
			"absent_under": (flt(shift.working_hours_threshold_for_absent) or None
			                 if flag == "absent_short" and shift else None),
			"late": bool(late_on(r, shift_cache, grace_of, who.default_shift)),
			"early": bool(r.early_exit),
			# Slice 101: does this day's shift mark early exits at all? Where it
			# does not, "No" in the file would be a guess, so the file leaves the
			# cell empty. Read from the shifts already fetched above (no new
			# query), and sent only to callers who may export, like `company`.
			**({"early_tracked": bool(shift and cint(shift.enable_early_exit_marking))}
			   if standing == "yes" else {}),
			# The day as well as the person: a day older than the window
			# would be refused, and a button that dies when pressed is worse
			# than no button.
			"can_raise": (r.employee in direct_ids
			              and (r.employee not in filing_from
			                   or str(r.attendance_date) >= filing_from[r.employee])),
		})

	order = {f: i for i, f in enumerate(NEEDS)}
	out.sort(key=lambda d: (order.get(d["flag"], 99), d["date"], d["employee_name"]))

	# The page. `limit` stays as the outer safety net it always was; a caller
	# cannot ask for a page bigger than it.
	total = len(out)
	size = min(cint(page_length) or 50, cint(limit) or 2000)
	begin = max(0, cint(start))
	page = out[begin:begin + size]

	# Slice 191 (PRIV-1): which rows the manager may act on need the tick box. Two reads for the whole page.
	raisable = {d["employee"] for d in page if d["can_raise"]}
	if raisable:
		bare = without_login(list(raisable))
		for d in page:
			if d["can_raise"]:
				d["needs_tick"] = d["employee"] in bare

	# Slice 104, AC-35: HR is told which held days nobody on the portal will chase. Two reads for the
	# whole page. "Reachable" is the reminder job's own rule (`held_reminders.run_company`): the
	# supervisor is an Active employee who has a login.
	if may_review:
		held_ids = list({d["employee"] for d in page if d["status"] == held_day.HELD})
		if held_ids:
			boss_of = {e.name: e.reports_to for e in frappe.get_all(
				"Employee", filters={"name": ("in", held_ids)}, fields=["name", "reports_to"], limit_page_length=0)}
			reachable = set(frappe.get_all(
				"Employee", filters={"name": ("in", [b for b in boss_of.values() if b] or [""]),
				                     "status": "Active", "user_id": ("is", "set")}, pluck="name"))
			for d in page:
				if d["employee"] in boss_of:
					d["no_supervisor"] = boss_of[d["employee"]] not in reachable

	return {
		"from_date": str(from_date),
		"to_date": str(to_date),
		"people": sorted(people.values(), key=lambda p: p.employee_name or ""),
		"rows": page,
		"counts": counts,
		"everyone": everyone,
		"departments": sorted({o.department for o in pool if o.department}),
		"branches": sorted({o.branch for o in pool if o.branch}),
		"total": total,
		"start": begin,
		"page_length": size,
		# HR sees everybody, so `depth` does nothing for them. Said here so the
		# screen can leave out a control that would change nothing - an option
		# that visibly does nothing reads as a broken page.
		"everybody": bool(may_review),
		# Slice 191: the name the "Your name is on this" line prints (the caller's own, once per answer).
		"asker_name": me.employee_name if me else None,
		"depth": "all" if str(depth) == "all" else "direct",
		# Slice 100: the Download button. `export_blocked` is the one caller who
		# holds the role but is not limited to a company; the screen says why
		# the button is missing instead of leaving a silent gap.
		"can_export": standing == "yes",
		"export_blocked": standing == "central",
		"branches_limited_to": limited_branches if standing == "yes" else None,
	}


@frappe.whitelist(methods=["POST"])  # ALV-411: a write; no GET link may change attendance
def raise_for_report(employee=None, from_date=None, to_date=None, reason=None,
                     explanation=None, half_day=0, half_day_date=None,
                     missing_time=None, missing_log=None, told_in_person=0, missing_time_2=None):
	"""A manager asks HR to fix a day for somebody who reports to them.

	Surbhi, 15 Oct 2026: "let's get the manager request the changes and the HR
	to confirm or reject it." The manager raises; HR decides. This endpoint
	does the first half and nothing more - it creates a request in the same
	Waiting state an employee's own request starts in, and `decide` is
	unchanged.

	WHY THIS IS NOT A PARAMETER ON `raise_correction`. That endpoint says, in
	its own docstring, that the employee is never taken from the request
	because "a field that named somebody else would let anyone rewrite anyone's
	attendance". That is right, and it stays right. The difference here is that
	the named employee is CHECKED: `_subject` refuses anybody outside the
	caller's reporting tree before a document is built.

	WHO ASKED IS RECORDED, in the explanation, so HR reads a request that says
	who is vouching for the day rather than one that appears to have come from
	the employee themselves.
	"""
	# A CALL THAT ARRIVES WITH NOTHING GETS A SENTENCE, NOT A CRASH.
	#
	# On 18 Oct 2026 the ppj.dev error log held two entries 35ms apart: a
	# correct refusal, and a second call with no body at all, which Frappe
	# answered with "missing 2 required positional arguments". The second,
	# uglier error is the one that reached the screen, so a correct refusal
	# read as a crash.
	#
	# Checked BEFORE `_subject`, which would read a missing employee as "my own
	# month" and send a bodyless call down the employee's own path. An empty
	# request must do nothing at all.
	if not employee or not from_date:
		frappe.throw(_("That request was incomplete, so nothing was sent. "
		               "Reload the page and try again."))

	# THE PERSON'S LOCK, before any read (SEC-7). A one-person filing and a several-people send for the same
	# person at once must not both file: whoever comes second waits here until the first has committed, and
	# only then reads, so the overlap checks below see the first one's request. The send takes the same lock
	# first (`held_team._file_bulk_row`, `_file_one`), so the order is always Employee then anything else.
	# Taking it again inside a send's own row costs one query and waits for nothing.
	if isinstance(employee, str):
		frappe.db.get_value("Employee", employee[:140], "name", for_update=True)

	subject, is_self = _subject(employee)
	if is_self:
		# Their own day: the ordinary endpoint, with its ordinary rules.
		return raise_correction(from_date, to_date, reason, explanation,
		                        half_day, half_day_date,
		                        missing_time=missing_time, missing_log=missing_log,
		                        missing_time_2=missing_time_2)

	# ── ACTING STOPS AT THE DIRECT REPORTS ───────────────────────────────────
	#
	# Surbhi, 17 Oct 2026, asked whether a manager may act for somebody two
	# levels down: "direct reports only."
	#
	# `_subject` allows the whole line, because READING a month is a different
	# question and managers already have that - narrowing it there would take
	# away a screen they use today. Acting is narrowed here instead.
	#
	# It also closes a real gap. `manager_scope` grants the Frappe permission
	# for DIRECT reports only, so a request for somebody further down passed
	# this function and then failed on the document's own permission check -
	# a confusing refusal, and only ever for skip-level reports, which is
	# exactly the case nobody tries by hand. Now the refusal is here, in words
	# that say what to do instead.
	#
	# ALV-425 (086, Surbhi 23 Nov 2026): this runs for EVERY caller. It used to be skipped for anyone who
	# may submit a request (HR and the Shift Supervisor), so they could file for somebody who does not
	# report to them. HR still decides requests elsewhere; this door is the manager's.
	me_now = _employee_for(frappe.session.user)
	direct = _reports_to(me_now.name, deep=False) if me_now else []
	if subject.name not in direct:
		frappe.throw(
			_("{0} does not report directly to you, so this is their own "
			  "manager's to raise. You can still open their attendance to "
			  "see what happened.").format(subject.employee_name or subject.name),
			frappe.PermissionError)

	to_date = to_date or from_date
	if getdate(to_date) < getdate(from_date):
		frappe.throw(_("The last day cannot be before the first day."))
	if getdate(from_date) > getdate(nowdate()):
		frappe.throw(_("You cannot raise a correction for a day that has not "
		               "happened yet."))
	punch_fix.refuse_away_today(reason, from_date, to_date)

	away = _away_time_fields(reason, missing_time, missing_time_2, from_date, to_date)
	held = {} if away else _held_request_fields(missing_time, missing_log, from_date, to_date)
	if held:
		reason = held.pop("reason")
	else:
		allowed = {r["value"] for r in reasons()}
		if reason not in allowed:
			frappe.throw(_("{0} is not one of the reasons on offer.").format(reason or ""))
		if reason == "Other" and not (explanation or "").strip():
			frappe.throw(_("Please say what happened, so HR can act on it."))

	# The tenant's two settings (SEC-9a). Checked AFTER the shape of the
	# request, so a manager who got the reason wrong is told about the reason,
	# and the window is checked on `from_date` because that is the oldest day
	# being asked about.
	#
	# The switch refuses in plain words that say what to do next. HR's own
	# route is not this endpoint - it is the Attendance Request itself - so
	# switching this off closes the manager's shortcut and nothing else.
	if not manager_on_behalf_on():
		frappe.throw(_("Your organisation does not let a manager ask for somebody "
		               "else's attendance to be fixed. Ask HR to correct this day."),
		             frappe.PermissionError)
	# A held day is never outside the window: a day somebody worked must not be
	# lost for ever (slice 085, US-18).
	if not held:
		_refuse_outside_filing_window(subject.name, from_date)
	# Slice 096: a run of days, or any row of the several-people send, gets the stricter rules.
	if not held and (getdate(to_date) > getdate(from_date) or frappe.flags.get("alvoraa_bulk_row")):
		_range_rules(subject, from_date, to_date, reason, half_day)

	# ALV-418 (counsel, 21 Nov): a reason on every request somebody files for another person, held
	# days included. Asked after the permission and window checks, so those refusals still come first.
	if not (explanation or "").strip():
		frappe.throw(_("Say why, so HR can decide. A reason is needed on every request."))
	# Slice 191 (SEC-3): a report with no login cannot be shown this request, so the manager must say they
	# told them. Judged here, last, so every older refusal still comes first; the browser's flag only draws the box.
	no_login = bool(without_login([subject.name]))
	first = (subject.employee_name or "").split(" ")[0] or _("them")
	if no_login and cint(told_in_person) != 1:
		if frappe.flags.get("alvoraa_bulk_row"):
			frappe.throw(_("{0} has no login, so this one cannot be sent with others. Open {0}'s own day, "
			               "tick that you told them, and send it from there.").format(first))
		frappe.throw(_("{0} has no login, so HR cannot show them this request. Tell {0} in person, "
		               "then tick the box. Nothing was sent.").format(first))
	me = _employee_for(frappe.session.user)
	note = (explanation or "").strip()
	if me:
		# SEC-8 (086): the manager's id too, and whose manager, so the record can be read a year later.
		stamp = _("Raised by {0} ({1}), their reporting manager, on behalf of the employee.").format(
			me.employee_name or me.name, me.name)
		note = (note + "\n\n" + stamp).strip() if note else stamp

	doc = frappe.get_doc({
		"doctype": REQUEST,
		"employee": subject.name,
		"employee_name": subject.employee_name,
		"company": subject.company,
		"from_date": from_date,
		"to_date": to_date,
		"reason": reason,
		"explanation": note,
		"half_day": cint(half_day),
		"half_day_date": half_day_date if cint(half_day) else None,
		"alvoraa_review_status": "Waiting",
		# Slice 191 (SEC-2): the manager is the session's own Employee, never a parameter.
		ACTING_BY: me_now.name,
		ACTING_TOLD: "Told in person" if no_login else "Not needed",
		**held, **away,
	})
	# No ignore_permissions. A manager raising this for a report is allowed by
	# the permission system itself: `manager_scope` holds one User Permission
	# per manager, per report, scoped to Attendance Request and three other
	# doctypes. So Frappe permits the insert because the manager genuinely is
	# permitted, and the decision lives in data somebody can list rather than
	# in a line of Python nobody can audit.
	#
	# An earlier version called `insert(ignore_permissions=True)` after
	# checking the reporting line here. It worked, and
	# `NoQuietBypass.test_this_module_never_ignores_permissions` caught it -
	# which is exactly what that test is for.
	with portal_filing():
		doc.insert()
	if held or away:
		# Slice 104, D3 (and ALV-789, owner 24 Dec 2026, for a timed On Duty / Work From Home / Field Work /
		# Training request): the employee is told, in this request. A failed write never undoes the filing; the
		# morning job makes the missing row (held_reminders._repair_told).
		try:
			frappe.db.savepoint("held_told")
			held_reminders.tell_employee(doc.as_dict())
		except Exception as e:
			frappe.db.rollback(save_point="held_told")
			# Our own short message: a bare log_error stores the failing code's local values (times, names, the note).
			frappe.log_error(title="Held notice failed", message="The notice could not be written ({0}).".format(type(e).__name__),
			                 reference_doctype=REQUEST, reference_name=doc.name)
	return _shape(doc.as_dict())
