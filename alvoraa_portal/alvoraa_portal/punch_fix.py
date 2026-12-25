"""Punch fixes (slice 087): attendance follows the punches.

A request that carries a missing time, or a list of punches to set aside, is a
**punch fix**. HR approves it through `attendance_correction.decide` and nothing
else. The approval adds ONE real Employee Checkin as the approver, sets the
ticked punches aside (they stay on record, marked, and stop counting), judges the
day again from the real punches, writes the day, and keeps a before and after.
All of it is one transaction: any error undoes all of it.

Everything here is a `doc_events` hook, a Custom Field, a whitelisted endpoint or
the small subclass in `overrides/attendance_request.py`. No vendored file is edited.
The order of the file: fields, the day, the punches, raising, the card, approving,
the marks on a punch.
"""

import hashlib
import re
from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, formatdate, get_datetime, get_first_day, get_last_day, getdate, now_datetime, nowdate

import alvoraa_portal.attendance_levels as attendance_levels
import alvoraa_portal.held_day as held_day
import hrms.alvoraa_hr_core.access as access
from alvoraa_portal.payroll_rules import DUPLICATE_PUNCH_MINUTES
from alvoraa_portal.payroll_rules_apply import fold_repeat_scans, shift_day  # the one day rule (ALV-402, ALV-355)

REQUEST = "Attendance Request"
ATTENDANCE = "Attendance"
CHECKIN = "Employee Checkin"
COMPANY = "Company"

# ALV-430. Whether this organisation asks the employee to agree to a change
# somebody else made for them. Off is the simple workflow: HR approves and the
# change counts. On is what counsel required of DTC and Grace.
CONFIRM_SWITCH = "alvoraa_employee_confirms_changes"

# Slice alv-punchfix-simplify. A short day (D11): at least this many minutes under the shift,
# worked out from the counted scans. Surbhi, 27 Nov 2026 ("keep 120 minutes").
SHORT_DAY_MINUTES = 120
SECOND = "alvoraa_missing_time_2"

ADDED = "alvoraa_fix_added_request"
ASIDE = "alvoraa_fix_aside_request"
ASIDE_BY = "alvoraa_fix_aside_by"
ASIDE_ON = "alvoraa_fix_aside_on"
MARKS = (ADDED, ASIDE, ASIDE_BY, ASIDE_ON)
HR_ROLES = {"HR User", "HR Manager", "System Manager"}

# Slice 088. The notice whose printed page this change was signed on. A SECOND way out of
# the confirm, for the people who have no app at all: the employee signs the paper and HR
# records it. Deliberately not `alvoraa_confirmed_*`, because the employee's own screen has
# to say a different sentence - "You signed for it on the register", not "You confirmed it
# in the app" - and because the two have different evidence behind them. The field is
# created by `register_notice.after_migrate`, which owns slice 088's schema; the name lives
# here because this is the module that reads it.
SIGNED_NOTICE = "alvoraa_signed_notice"

SERVER_OWNED = ("alvoraa_needs_confirm", "alvoraa_confirmed_by", "alvoraa_confirmed_on", "alvoraa_replaces",
                "alvoraa_disputed_by", "alvoraa_disputed_on", "alvoraa_dispute_reason",
                "alvoraa_undone_by", "alvoraa_undone_on", "alvoraa_undone_reason",
                SIGNED_NOTICE)


# What a Confirm vouches for: the day, the time and kind, the punches to set aside, the words.
CONFIRMED_CONTENT = ("employee", "from_date", "to_date", "alvoraa_missing_time", "alvoraa_missing_log", "alvoraa_set_aside",
                     "explanation", "reason", "half_day", "half_day_date", SECOND)

FIELDS = {
	CHECKIN: [
		{"fieldname": ADDED, "fieldtype": "Link", "options": REQUEST, "read_only": 1,
		 "label": "Added By Fix Request", "insert_after": "skip_auto_attendance"},
		{"fieldname": ASIDE, "fieldtype": "Link", "options": REQUEST, "read_only": 1,
		 "label": "Set Aside By Fix Request", "insert_after": ADDED},
		{"fieldname": ASIDE_BY, "fieldtype": "Link", "options": "User", "read_only": 1,
		 "label": "Set Aside By", "insert_after": ASIDE},
		{"fieldname": ASIDE_ON, "fieldtype": "Datetime", "read_only": 1,
		 "label": "Set Aside On", "insert_after": ASIDE_BY},
	],
	REQUEST: [
		{"fieldname": "alvoraa_set_aside", "fieldtype": "Small Text",
		 "label": "Punches To Set Aside", "insert_after": "alvoraa_missing_log"},
		{"fieldname": "alvoraa_for_held_day", "fieldtype": "Check", "read_only": 1, "default": "0",
		 "label": "Raised For A Held Day", "insert_after": "alvoraa_set_aside"},
		{"fieldname": "alvoraa_fix_before", "fieldtype": "Small Text", "read_only": 1,
		 "label": "Day Before The Fix", "insert_after": "alvoraa_for_held_day"},
		{"fieldname": "alvoraa_fix_after", "fieldtype": "Small Text", "read_only": 1,
		 "label": "Day After The Fix", "insert_after": "alvoraa_fix_before"},
		# ALV-419: a request somebody else filed for the employee waits for their Confirm.
		{"fieldname": "alvoraa_needs_confirm", "fieldtype": "Check", "read_only": 1, "default": "0",
		 "label": "Needs The Employee's Confirm", "insert_after": "alvoraa_fix_after"},
		{"fieldname": "alvoraa_confirmed_by", "fieldtype": "Link", "options": "User", "read_only": 1,
		 "label": "Confirmed By", "insert_after": "alvoraa_needs_confirm"},
		{"fieldname": "alvoraa_confirmed_on", "fieldtype": "Datetime", "read_only": 1,
		 "label": "Confirmed On", "insert_after": "alvoraa_confirmed_by"},
		# V4: the employee's own request that replaces one filed for them ("Not right" with a time).
		{"fieldname": "alvoraa_replaces", "fieldtype": "Link", "options": REQUEST, "read_only": 1,
		 "label": "Replaces Request", "insert_after": "alvoraa_confirmed_on"},
		# V5 D-1: after HR approved a change, "Not right" without a time (or for a cut) is a dispute: the
		# employee's reason goes to HR and the day stays as approved.
		{"fieldname": "alvoraa_disputed_by", "fieldtype": "Link", "options": "User", "read_only": 1,
		 "label": "Disputed By", "insert_after": "alvoraa_replaces"},
		{"fieldname": "alvoraa_disputed_on", "fieldtype": "Datetime", "read_only": 1,
		 "label": "Disputed On", "insert_after": "alvoraa_disputed_by"},
		{"fieldname": "alvoraa_dispute_reason", "fieldtype": "Small Text", "read_only": 1,
		 "label": "Dispute Reason", "insert_after": "alvoraa_disputed_on"},
		# HR's "Undo this change" on an approved change the employee disputed (Surbhi, 21 Nov).
		{"fieldname": "alvoraa_undone_by", "fieldtype": "Link", "options": "User", "read_only": 1,
		 "label": "Undone By", "insert_after": "alvoraa_dispute_reason"},
		{"fieldname": "alvoraa_undone_on", "fieldtype": "Datetime", "read_only": 1,
		 "label": "Undone On", "insert_after": "alvoraa_undone_by"},
		{"fieldname": "alvoraa_undone_reason", "fieldtype": "Small Text", "read_only": 1,
		 "label": "Undone Reason", "insert_after": "alvoraa_undone_on"},
	],
	# ALV-430. The organisation's own choice, on the organisation's own record -
	# the same place and the same shape as the held-day switches next to it
	# (`held_day.FIELDS[COMPANY]`), because an HR Manager setting up a tenant
	# should find every attendance choice in one section rather than two.
	COMPANY: [
		{"fieldname": CONFIRM_SWITCH, "fieldtype": "Check", "default": "0",
		 "label": "Employees Confirm Changes Made For Them",
		 "insert_after": "alvoraa_limit_exempt_roles",
		 "description": "On: a change to someone's attendance that they did not ask "
		                "for waits for them to confirm it - in the app, or by signing "
		                "the monthly register - and their salary slip cannot be "
		                "submitted until they do. Off: an approved change simply "
		                "counts. A change already waiting keeps waiting if this is "
		                "switched off."},
	],
}


def confirms_are_on(company):
	"""ALV-430. Does this organisation ask the employee to agree to a change
	somebody else made for them?

	**Read in exactly one place.** `_own_the_confirm_fields` is the only
	function that sets `alvoraa_needs_confirm`, so gating it there is enough:
	the slip gate, the before-payroll list, the employee's day sheet and slice
	088's notice list all read that flag and go quiet by themselves. Putting a
	company check at each of those instead would be the same rule written
	seven times, and wrong the first time somebody adds an eighth reader.

	**A missing column answers YES, not no, and that is deliberate.** Between a
	deploy and its migrate the column does not exist yet, and the behaviour
	that is already live on that site is 087's: every change made for somebody
	waits for them. Answering "off" in that window would quietly drop the
	confirm - and at DTC the confirm is the condition counsel cleared them on.
	So the gap behaves exactly as the day before, and the switch only starts
	deciding once there is something to read. The same reasoning is why
	`columns_ready()` is left alone: it is 087's gate, and adding this column
	to it would make a missing switch turn 087's own features off.

	An unknown or empty company answers no: that is the default everywhere, and
	a request we cannot place must not take the save down.
	"""
	try:
		if not frappe.db.has_column(COMPANY, CONFIRM_SWITCH):
			return True
		if not company:
			return False
		return bool(cint(frappe.get_cached_value(COMPANY, company, CONFIRM_SWITCH)))
	except Exception:
		# Never the reason a save fails. The column exists or it does not; a
		# lookup that throws is a database problem, not an answer about policy.
		return False


def _company_of(employee):
	try:
		return frappe.db.get_value("Employee", employee, "company")
	except Exception:
		return None


def after_migrate():
	"""The eight fields. Wired to after_migrate AND after_install: a site built with
	`bench install-app` never runs a migrate."""
	if not (frappe.db.exists("DocType", REQUEST) and frappe.db.exists("DocType", CHECKIN)):
		return False
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(FIELDS)
	return True


def columns_ready():
	"""False on a site whose image is newer than its migrate: the readers then behave
	exactly as before instead of failing with an unknown column."""
	try:
		return bool(frappe.db.has_column(CHECKIN, ASIDE) and frappe.db.has_column(REQUEST, "alvoraa_set_aside")
		            and frappe.db.has_column(REQUEST, "alvoraa_needs_confirm")
		            and frappe.db.has_column(REQUEST, "alvoraa_undone_on"))
	except Exception:
		return False


def signed_column_ready():
	"""False until slice 088's migrate has run on this site. Kept apart from `columns_ready()`
	on purpose: that one is 087's gate, and folding this column into it would switch 087's own
	features off on a site that has 087 but not yet 088."""
	try:
		return bool(frappe.db.has_column(REQUEST, SIGNED_NOTICE))
	except Exception:
		return False


def counting_only(filters):
	"""Add "not set aside" to a punch query's filters (SEC-8): the readers that turn punches
	into pay or a flag about pay (month view break, analytics, team days, grooming) leave a
	set-aside punch out, as the engine does. Unchanged where the column does not exist yet."""
	if columns_ready():
		filters[ASIDE] = ("is", "not set")
	return filters


# ── what a punch fix is ──────────────────────────────────────────────────────

def aside_names(doc):
	return [n for n in re.split(r"[,\s]+", (doc.get("alvoraa_set_aside") or "").strip()) if n]


def is_punch_fix(doc):
	return held_day._has_time(doc) or bool(aside_names(doc))


def _mins(value, date):
	"""Minutes from the start of `date`; over 1440 for a punch after midnight on the shift day (ALV-402),
	so a screen can place it after the evening punches."""
	return int((get_datetime(value) - get_datetime(getdate(date))).total_seconds() // 60)


def _hhmm(value):
	return get_datetime(value).strftime("%H:%M")


def say_time(value):
	"""The ONE place a time becomes words inside a server sentence. 24-hour in release 1; release 2
	reads the organisation's 12/24 setting here, so the four sentences that carry a time follow it."""
	return _hhmm(value)


def second_ready():
	"""False until the migrate that adds the second time has run: a request then carries one time."""
	try:
		return bool(frappe.db.has_column(REQUEST, SECOND))
	except Exception:
		return False


def times_of(doc):
	"""The times a request asks to add, as they were saved: one, or two on a short day."""
	return [frappe.utils.get_time(doc.get(f)) for f in ("alvoraa_missing_time", SECOND)
	        if doc.get(f) not in (None, "")]


def short_day(offsets, shift_minutes):
	"""THE rule for a short day (D11, SEC-7), used by the month list and by the server's own check.
	`offsets` are the counted scans as minutes from the start of the day, earliest first. A short
	day has an even number of scans (2 or more) and is worked at least SHORT_DAY_MINUTES under
	the shift. Worked time is the pairs, 1st to 2nd, 3rd to 4th."""
	n = len(offsets)
	if n < 2 or n % 2 or not shift_minutes:
		return False
	worked = sum(offsets[i + 1] - offsets[i] for i in range(0, n, 2))
	return shift_minutes - worked >= SHORT_DAY_MINUTES


def can_be_short(row):
	"""Can this day row be a short day? It has a shift, it is not Held, and it is not a leave day: a day with
	approved leave (a half day, say) is not short of its shift, the person was away for the rest (D-C)."""
	return bool(row and row.shift and row.status != held_day.HELD and not row.get("leave_application"))


def punch_window(shift, date):
	"""(start, end) in which a punch can be added for the shift on `date`: the shift's own start and end
	widened by the Shift Type's "begin check-in before" and "allow check-out after" minutes. The range a
	one-time missed punch is already held to when it is approved (ALV-770, owner 23 Dec)."""
	start, end = shift_window(shift, date)
	doc = frappe.get_cached_doc("Shift Type", shift)
	return (start - timedelta(minutes=cint(doc.begin_check_in_before_shift_start_time)),
	        end + timedelta(minutes=cint(doc.allow_check_out_after_shift_end_time)))


def shift_window(shift, date):
	"""(start, end) of the shift on `date`, as datetimes; the end is after midnight on a night shift."""
	doc = frappe.get_cached_doc("Shift Type", shift)
	start = datetime.combine(getdate(date), held_day._as_time(doc.start_time))
	end = datetime.combine(getdate(date), held_day._as_time(doc.end_time))
	return start, (end if end > start else end + timedelta(days=1))


# ── the day ──────────────────────────────────────────────────────────────────

DAY_FIELDS = ["name", "employee", "attendance_date", "shift", "status", "company", "in_time",
              "owner", "attendance_request", "leave_application", "creation", "working_hours",
              "late_entry", "early_exit"]


def day_row(employee, date, for_update=False):
	return frappe.db.get_value(
		ATTENDANCE, {"employee": employee, "attendance_date": getdate(date), "docstatus": 1},
		DAY_FIELDS, as_dict=True, for_update=for_update)


def day_state(employee, date, row=None, emp=None, ctx=None):
	"""None when the day can be fixed, else one word: left, unmarked, slip, leave,
	hand, noshift. ONE answer, asked at raise and again at approval (SEC-5). A caller that
	has the employee's status and the day's row already passes them in, with `ctx` (from
	`card_context`) holding every pending leave and slip, so a list of cards asks once."""
	status = emp.status if emp else frappe.db.get_value("Employee", employee, "status")
	if status != "Active":
		return "left"
	row = row or day_row(employee, date)
	if not row:
		return "unmarked"
	# A day that was Held keeps 085's arrear path (Surbhi, 21 Nov): approval goes through even on a
	# final slip, the slip is never touched, and the day is flagged released-after-final-slip.
	day = getdate(date)
	if row.status != held_day.HELD and (
			any(x.employee == employee and x.start_date <= day <= x.end_date for x in ctx["slips"]) if ctx
			else held_day.is_in_final_slip(employee, date)):
		return "slip"
	if row.status == "On Leave" or (
			any(x.employee == employee and x.from_date <= day <= x.to_date for x in ctx["leaves"]) if ctx
			else frappe.db.exists("Leave Application", {
				"employee": employee, "docstatus": 1, "status": "Approved",
				"from_date": ("<=", day), "to_date": (">=", day)})):
		return "leave"
	# Only auto-attendance sets `in_time`, and it creates rows as Administrator; a
	# status-only request leaves its own link; leave leaves its link. What is left,
	# made by a named person, was marked by hand.
	if not row.in_time and row.owner != "Administrator" \
			and not row.attendance_request and not row.leave_application:
		return "hand"
	if not row.shift:
		return "noshift"
	return None


def blocked_sentence(code, employee, date):
	if code == "hand":
		made = frappe.utils.formatdate(day_row(employee, date).creation, "d MMM")
		return _("HR marked this day by hand on {0}, so punches do not change it. If it is "
		         "wrong, ask HR to look at it.").format(made)
	return {
		"slip": _("It is on a salary slip that is already final, so its punches cannot be "
		          "changed here. Tell HR which day it was and what happened. HR can pay the "
		          "difference with an Additional Salary."),
		"leave": _("It is covered by approved leave, so punches do not change it. If you worked "
		           "that day, ask HR to cancel the leave first."),
		"unmarked": _("This day has not been marked yet. You can fix it once it has."),
		"left": _("This person has left, so no punch can be added. Decline it and say why."),
		"noshift": _("This day has no shift, so its hours cannot be worked out. Ask a "
		             "System Manager to set the shift on the day, then approve again."),
	}[code]


# ── the punches ──────────────────────────────────────────────────────────────

def day_punches(employee, date):
	"""Every punch of the day, set-aside ones too, for the card, the sheet and the token. The same
	day rule as the engine (ALV-402): a punch counts on its `shift_start` date, or its own date
	with no shift, so a 00:00 departure is the last punch of the day before."""
	date = getdate(date)
	rows = frappe.get_all(
		CHECKIN, filters={"employee": employee,
		                  "time": ("between", [f"{date} 00:00:00", f"{add_days(date, 1)} 23:59:59"])},
		fields=["name", "time", "log_type", "device_id", "shift_start",
		        ADDED, ASIDE],
		order_by="time asc")
	return [r for r in rows if shift_day(r) == str(date)]


def counted(employee, date, aside=()):
	"""The punches the day is judged from: the same list `worked_out` reads."""
	return held_day._day_logs(employee, date, None, aside)


def kind_for(before_count, after_count, log_type):
	"""Arrival, Leaving, Back in after a break or Out for a break (01b v2.2)."""
	if not before_count:
		return "Arrival"
	if log_type == "OUT":
		return "Leaving" if not after_count else "Out for a break"
	return "Back in after a break"


def derive_many(employee, date, times, aside=(), shift=None, logs=None):
	"""[(log_type, label, datetime)] for punches added at `times` on `date`, earliest first. Each is
	IN when an even number of scans come before it, OUT when odd, and the added ones before it count.
	The server's answer is the one stored: a log type sent by a client is never read."""
	shift = shift or frappe.db.get_value(ATTENDANCE, {"employee": employee, "attendance_date": getdate(date),
	                                                  "docstatus": 1}, "shift")
	logs = counted(employee, date, aside) if logs is None else logs
	shift_doc = frappe.get_cached_doc("Shift Type", shift) if shift else frappe._dict()
	first = logs[0].time if logs else None
	placed = [get_datetime(x.time) for x in logs]
	out = []
	for when in sorted(held_day.extra_when(shift_doc, date, frappe.utils.get_time(t), first) for t in times):
		before = sum(1 for x in placed if x < when)
		log_type = "IN" if before % 2 == 0 else "OUT"
		out.append((log_type, kind_for(before, len(placed) - before, log_type), when))
		placed.append(when)
	return out


def derive(employee, date, when_time, aside=(), shift=None, logs=None):
	"""(log_type, label, datetime) for a punch added at `when_time` on `date`."""
	return derive_many(employee, date, [when_time], aside, shift, logs)[0]


def outcome(row, add=None, aside=(), logs=None):
	"""What the day comes to, from the counted punches, with `add` = (time, log_type), or a list
	of those, put in and `aside` (punch names) left out. THE one function: the card calls it
	to show "If approved" and the approval calls it to write, so they cannot differ."""
	logs = held_day._day_logs(row.employee, row.attendance_date, row.shift, aside) if logs is None else logs
	status, hours, late, early, first, last = held_day.worked_out(row, add, aside, logs)
	count = len(logs) + (len(add) if add and isinstance(add[0], (tuple, list)) else 1 if add else 0)
	# An odd count is still a missing punch. Held stays held; elsewhere the company's switch decides.
	if count % 2 and (row.status == held_day.HELD or held_day._switch_on(row.company)):
		status = held_day.HELD
	return {"status": status, "hours": flt(hours, 3), "late": cint(late), "early": cint(early),
	        "in_time": first, "out_time": last, "count": count}


def _snapshot(row, aside=()):
	"""The day as the audit fields keep it: counted punches, times only, no names."""
	logs = counted(row.employee, row.attendance_date, aside)
	return frappe.as_json({"status": row.status, "working_hours": flt(row.working_hours, 2),
	                       "late_entry": cint(row.late_entry), "early_exit": cint(row.early_exit),
	                       "punches": [_hhmm(x.time) for x in logs]})


def _token(modified, punches):
	return hashlib.sha1(f"{modified}|{','.join(sorted(p.name for p in punches))}".encode()).hexdigest()


def seen_token(doc):
	"""What HR saw: the request as last saved and the ids of the day's punches. If
	either moves, an approval sent with the old token is refused (SEC-1)."""
	return _token(doc.modified, day_punches(doc.employee, doc.from_date))


# ── raising (validate: Desk, REST, the portal) ───────────────────────────────

def refuse_if_the_words_would_be_lost(text):
	"""ALV-436. Refuse a reason that the database would quietly empty.

	Frappe cleans every `Small Text` field on save (`base_document._sanitize_content`, through
	`frappe.utils.html_utils.sanitize_html`) and removes anything shaped like a tag it does not
	recognise. `<machine down>` is shaped like one, so it disappears - silently, and AFTER our
	own "a reason is needed" refusal has already passed. `Punch missed <not my fault>` is stored
	as `Punch missed `, and a reason typed entirely inside brackets is stored EMPTY. A reason
	that empties itself is the one thing a reason must not do: it is the evidence counsel
	cleared DTC and Grace on.

	**It cleans the text itself rather than reading back what was stored.** Our `validate` hook
	runs BEFORE Frappe cleans - `document.insert` calls `run_before_save_methods()` and only
	then `_validate()` - so the hook sees the raw text. Calling the same function Frappe is
	about to call is what makes this honest instead of a guess about hook ordering.

	**An honest refusal, not a silent repair.** Surbhi chose this over keeping the raw text
	(which would then have to be escaped on every screen that shows it) and over showing a
	preview before sending (more honest still, and much more work), 23 Nov 2026.

	Measured the same day against thirteen ordinary reasons - Hindi, an emoji, `&`, an
	apostrophe, newlines, an email address, `9 > 8`, `a<b`, `Site A -> Site B`, `100%` and
	`<35 degrees>` - and none of them is refused. Only `<word...>` beginning with a LETTER is
	eaten, because only that parses as a tag, and that is exactly what this refuses.
	"""
	from frappe.utils.html_utils import sanitize_html

	if not text or not isinstance(text, str):
		return
	if sanitize_html(text) != text:
		frappe.throw(_("Please write the reason without < and > around a word. Anything "
		               "between them is removed when it is saved, so what you wrote "
		               "would be lost."))


def validate(doc, method=None):
	"""Attendance Request validate, first in the list. Runs on a draft only: at
	submit Frappe validates again with docstatus 1, and the approval has its own checks.

	It also owns `alvoraa_for_held_day`: set here on a new request from whether the
	day is Held now, and put back to the stored value on an edit. A client value is
	never read, so a time cannot be used to dodge the monthly limit."""
	# ALV-436, before the column guard below: a reason that would empty itself is refused on
	# every door into this DocType - the portal, the Desk, an import - and on a site whose
	# migrate has not run yet. One rule in one place, rather than at each endpoint that
	# accepts one; the next endpoint somebody adds is covered without being told.
	refuse_if_the_words_would_be_lost(doc.get("explanation"))
	# ALV-789 (security N3): Frappe trims a Select's value later, so "On Duty " would be saved as "On Duty" after every
	# rule below had looked at the spelling with the space and let it through.
	if isinstance(doc.get("reason"), str):
		doc.reason = doc.reason.strip()
	if not frappe.db.has_column(REQUEST, "alvoraa_for_held_day"):
		return
	before = None if doc.is_new() else doc.get_doc_before_save()
	# Security M1: `alvoraa_review_status` is read-only only on the Desk form; REST would let the employee
	# reopen a request they took back or HR declined (SEC-8 bypass). Every real writer uses `db_set`
	# (take back, decline, approve), which skips this hook, so a save keeps what is stored.
	if before is not None:
		doc.alvoraa_review_status = before.get("alvoraa_review_status")
	elif doc.get("alvoraa_review_status") in ("Declined", "Withdrawn", "Approved"):
		doc.alvoraa_review_status = "Waiting"
	if before is not None:
		# An edit keeps the stored value, unless it is no longer a punch fix: a held-day draft
		# edited into an ordinary request is an ordinary request and counts (085 F4).
		doc.alvoraa_for_held_day = cint(before.get("alvoraa_for_held_day")) if is_punch_fix(doc) else 0
	else:
		doc.alvoraa_for_held_day = 1 if (is_punch_fix(doc) and str(doc.from_date) == str(doc.to_date)
		                                 and held_day._held_row(doc.employee, doc.from_date)) else 0
	if before is not None:
		# Whose day it is never changes on a saved request of ANY kind, for anyone including Administrator (SEC-4, ALV-419).
		if before.employee != doc.employee or any(
				before.get(f) and doc.get(f) and before.get(f) != doc.get(f) for f in ("employee_name", "company")):
			frappe.throw(_("A request cannot be moved to another employee. Withdraw it and send a new one for the right person."))
	if before is not None:
		_refuse_edit_by_others(doc, before)
		_refuse_a_changed_time(doc, before)
	_own_the_confirm_fields(doc, before)
	if not doc.docstatus and doc.get(SECOND) not in (None, "") and not held_day._has_time(doc):
		frappe.throw(_("A second time needs a first time. Add the first time too."))
	if doc.is_new() and not doc.docstatus:
		refuse_away_today(doc.reason, doc.from_date, doc.to_date)
		refuse_no_time_on_no_punch_day(doc, "filing")
	if (before is not None and not doc.docstatus and doc.reason != before.reason and held_day._has_time(before)
			and (doc.reason in AWAY_REASONS or before.reason in AWAY_REASONS)):
		# ALV-789 (security N1): the rules above look at the four away reasons, so changing the reason of a request
		# that carries times would walk round them in two edits. Nothing in the product changes the reason of a
		# saved request (a correction makes a new one), so it is refused like a changed time.
		frappe.throw(_("The reason cannot be changed on a request that has times. Take it back and send a new one."))
	if before is not None and not doc.docstatus and (
			getdate(doc.from_date) != getdate(before.from_date) or getdate(doc.to_date) != getdate(before.to_date)
			or doc.reason != before.reason or cint(doc.half_day) != cint(before.half_day)):
		# ALV-789 (security N4, architect T6): an edit that changes the day, the reason or the half-day tick is
		# asked the two filing rules again. An edit that touches none of them is not, so an old waiting request
		# still saves.
		refuse_away_today(doc.reason, doc.from_date, doc.to_date)
		refuse_no_time_on_no_punch_day(doc, "filing")
	if not doc.docstatus and doc.reason in AWAY_REASONS:
		_keep_away_rules_on_every_door(doc, before)
	if doc.docstatus or not is_punch_fix(doc):
		return

	if str(doc.from_date) != str(doc.to_date):
		frappe.throw(_("A punch fix is for one day. Send each day on its own."))
	# Only the employee sends their own fix. A manager or HR person may send a time
	# for a Held day (085) and nothing else; a manager never sets a punch aside.
	hr_empty = _hr_on_a_no_scan_day(doc)
	if doc.is_new() and frappe.session.user != "Administrator" and not access.is_own_record(doc.employee) \
			and not (doc.alvoraa_for_held_day and not aside_names(doc)) and not hr_empty:
		access.refuse(_("Only the employee can send a punch fix for an ordinary day. Ask them to send it, "
		                "or ask HR."), "SEC-4", "Attendance Request insert", REQUEST, doc.name)
	row = day_row(doc.employee, doc.from_date)
	code = day_state(doc.employee, doc.from_date, row)
	if code and code != "noshift":
		frappe.throw(blocked_sentence(code, doc.employee, doc.from_date))

	# SEC-1: whoever files is the employee or their manager (HR and Administrator keep their freedom).
	login = frappe.db.get_value("Employee", doc.employee, "user_id")
	filer = frappe.session.user
	limited = doc.is_new() and filer != "Administrator" and not held_day._filed_by_hr(filer, login)
	if limited and filer == login and aside_names(doc):
		access.refuse(_("You cannot set a punch aside yourself. Add the time that is missing, or tell HR "
		                "which punch is wrong."), "SEC-1", "punch_fix.validate", REQUEST, doc.name)
	ticked = _check_aside(doc)
	# A request that replaces an approved change is judged as if that change were already gone, so the
	# In/Out it stores now is the one it will have when it is approved.
	gone = _added_by(doc.get("alvoraa_replaces"))
	if held_day._has_time(doc):
		aside = list(ticked) + gone
		times = _in_order(doc, row, aside)
		types = derive_many(doc.employee, doc.from_date, times, aside, row.shift if row else None)
		_check_not_a_repeat(doc, [t[2] for t in types], aside)
		# Surbhi, 29 Nov (D-B): two times are the EMPLOYEE's own ask. HR, a manager and Administrator never file them.
		# ALV-770 (owner, 23 Dec): HR may file both times for a day with no scan at all, as the employee does,
		# and only both: one time would leave the day with one scan, held.
		if hr_empty and len(types) == 1 and filer != login:
			frappe.throw(_("This day has no punches, so it needs two times: when the person came in and when they left."))
		if len(types) == 2 and filer != login and not hr_empty and (doc.is_new() or doc.has_value_changed(SECOND)):
			frappe.throw(_("Only the employee can ask to add two times. Ask them to send it, or add one time."))
		if limited:
			_keep_to_what_can_be_added(doc, row, types, aside)
		doc.alvoraa_missing_log = types[0][0]
	elif len(counted(doc.employee, doc.from_date, ticked)) == 0:
		frappe.throw(_("A day cannot be left with no punches. Add a punch too."))
	# Nothing in a refusal names a person or quotes the note.


def _keep_away_rules_on_every_door(doc, before):
	"""ALV-789 (owner, 24 Dec): for the four away reasons, on every door (portal, Desk, REST, import), on a new
	request and on an edit of a draft:
	- a request with times needs a written reason ("a reason on every timed request");
	- a half day is not judged from typed times;
	- an edit cannot take the times off a request that had them, on a day that needs them.
	A request that already exists keeps saving: the reason is asked on an edit only if it had one, and the other two
	only when the edit itself makes the fault, so nothing already waiting gets stuck."""
	timed = held_day._has_time(doc)
	had_times = before is not None and held_day._has_time(before)
	if timed and not (doc.get("explanation") or "").strip() and (
			before is None or (before.get("explanation") or "").strip()):
		frappe.throw(_("Say why, so HR can decide. A reason is needed on every request."))
	if timed and cint(doc.half_day) and not (had_times and cint(before.get("half_day"))):
		frappe.throw(_("A half day cannot have times. Remove one of them."))
	if had_times and not timed:
		refuse_no_time_on_no_punch_day(doc, "filing")


def _hr_on_a_no_scan_day(doc):
	"""ALV-770: HR (or Administrator) filing for somebody else's day that has no counted scan at all and can be
	fixed. ALV-789 (owner, 24 Dec): and a manager through the portal's own door (`raise_for_report`, which stamps
	`alvoraa_raised_by_manager` and nothing else can) with one of the four away reasons. A manager is still held
	to everything the employee is held to: `validate` runs `_keep_to_what_can_be_added` for them."""
	import alvoraa_portal.attendance_correction as ac

	user = frappe.session.user
	login = frappe.db.get_value("Employee", doc.employee, "user_id")
	hr = user == "Administrator" or held_day._filed_by_hr(user, login)
	managers_door = bool(doc.get(ac.ACTING_BY) and doc.reason in AWAY_REASONS)
	if user == login or not (hr or managers_door) or not held_day._has_time(doc) or aside_names(doc):
		return False
	row = day_row(doc.employee, doc.from_date)
	return bool(row and can_be_short(row) and not counted(doc.employee, doc.from_date))


def _in_order(doc, row, aside):
	"""The request's times, earliest first. A second time that falls before the first (a night shift
	crossing midnight) is swapped into the right field, so the first field is always the earlier."""
	times = times_of(doc)
	if len(times) == 2 and row and row.shift:
		shift = frappe.get_cached_doc("Shift Type", row.shift)
		logs = counted(doc.employee, doc.from_date, aside)
		first = logs[0].time if logs else None
		a, b = (held_day.extra_when(shift, doc.from_date, t, first) for t in times)
		if a > b and doc.reason in AWAY_REASONS and doc.is_new():
			# ALV-789 (owner, 24 Dec): the two boxes are "came in" and "left". Sorting them quietly would record the
			# opposite of what the person typed (a 12-hour clock left on AM, say). A night shift is not affected:
			# `extra_when` has already moved its early-morning time to the next day, so it is in order here.
			login = frappe.db.get_value("Employee", doc.employee, "user_id")
			if frappe.session.user == login:
				frappe.throw(_("You left before you came in. Check the two times."))
			first_name = (frappe.db.get_value("Employee", doc.employee, "employee_name") or "").split(" ")[0] or _("They")
			frappe.throw(_("{0} left before coming in. Check the two times.").format(first_name))
		if a > b:
			times.reverse()
			doc.alvoraa_missing_time = times[0].strftime("%H:%M:%S")
			doc.set(SECOND, times[1].strftime("%H:%M:%S"))
	return times


def _keep_to_what_can_be_added(doc, row, types, aside):
	"""SEC-7, SEC-8 and D11 R1 to R4, on a NEW request from the employee or their manager (HR and
	Administrator are not held to them). One place, so the portal, REST and the Desk are all covered."""
	# The employee's own replacement of a request somebody filed for them (V4, "Not right") takes over what
	# HR or the manager chose, so it is judged the way that request was: it is not held to the even count.
	logs = counted(doc.employee, doc.from_date, aside)
	if len(types) == 1 and doc.get("alvoraa_replaces") and logs:
		return
	# ALV-770: a day with no punch at all takes two times, when you came in and when you left.
	empty = not logs and can_be_short(row)
	if empty and len(types) == 1:
		frappe.throw(_("This day has no punches, so it needs two times: when you came in and when you left."))
	if (len(logs) + len(types)) % 2:
		frappe.throw(_("That would leave a scan missing on this day. A day with one scan missing takes one "
		               "time. A short day takes two: when you came back and when you left."))
	if len(types) == 1:
		return
	if not (row and row.shift):
		frappe.throw(_("No shift is set, so times cannot be added. Ask HR to set one."))
	if not empty and (not can_be_short(row) or not short_day(
			[_mins(x.time, doc.from_date) for x in logs], _shift_minutes(row.shift, doc.from_date))):
		frappe.throw(_("Two times can be added only to a short day: one worked at least {0} hours under "
		               "its shift. This day is not one. Add one time, or ask HR.").format(SHORT_DAY_MINUTES // 60))
	start, end = punch_window(row.shift, doc.from_date)
	for _t, _l, when in types:
		if when < start or when > end:
			frappe.throw(_("{0} is outside the shift's punch window, which runs {1} to {2}. Enter the time you "
			               "really came in or left. For a time outside it, ask HR.").format(
				say_time(when), say_time(start), say_time(end)))
		if when > now_datetime():
			frappe.throw(_("{0} has not happened yet. Enter the time you really came in or left.").format(
				say_time(when)))
	if frappe.db.exists(REQUEST, {
			"employee": doc.employee, "from_date": getdate(doc.from_date), "docstatus": ("<", 2),
			"alvoraa_review_status": ("not in", ["Declined", "Withdrawn"]),
			"alvoraa_undone_on": ("is", "not set"), SECOND: ("is", "set"),
			"name": ("!=", doc.get("alvoraa_replaces") or "")}):   # the request this one replaces does not count
		frappe.throw(_("Two times were already sent for this day. A day is fixed once. If it is still wrong, "
		               "tell HR."))


def _shift_minutes(shift, date):
	start, end = shift_window(shift, date)
	return int((end - start).total_seconds() // 60)


def _filed_for_someone_else(owner, employee):
	"""Was this request filed by somebody other than the employee? (SEC-7, slice 086.)"""
	return owner != frappe.db.get_value("Employee", employee, "user_id")


def _refuse_edit_by_others(doc, before):
	"""SEC-7 (086, Surbhi 23 Nov 2026): once a request is filed for somebody, only HR may change what it
	says. Not the manager who filed it and not the employee it is about. Under case A there is no Confirm
	to clear, so this is the guard. It looks at the CONTENT, so HR's approval and the employee's Confirm
	and Not right (which write with `db_set`) are not in its way."""
	login = frappe.db.get_value("Employee", before.employee, "user_id")
	if not _filed_for_someone_else(before.owner, before.employee) or held_day._filed_by_hr(frappe.session.user, login):
		return
	if any(doc.has_value_changed(f) for f in CONFIRMED_CONTENT):
		access.refuse(_("This request was sent for somebody, so only HR can change it. Ask HR, or withdraw "
		                "it and send a new one."), "SEC-7", "Attendance Request edit", REQUEST, doc.name)


def _refuse_a_changed_time(doc, before):
	"""Once a request the EMPLOYEE sent exists, nobody changes what it asks: not the time, not the second
	time, not the punches to set aside, not the day (Surbhi, 29 Nov, ALV-496: moving it to another day
	would skip the checks for that day). Two reasons, one rule.
	1. SEC-1, SEC-7, SEC-8 and R1 to R5 are checked when a request is created. An edit would walk round
	   all of them, so the edit is refused instead of the checks being run twice.
	2. Counsel, 27 Nov 2026 (D11.6): an addition the employee asked for needs no entry on the monthly
	   notice only while HR approves it WITHOUT changing it. Nothing in the portal lets HR change it
	   (`decide` writes only the decision); the Desk and REST could, so this closes them.
	The employee takes the request back and sends a new one; HR says no with a reason."""
	login = frappe.db.get_value("Employee", before.employee, "user_id")
	if not login or before.owner != login:
		return

	def asks(d):
		return ([str(frappe.utils.get_time(d.get(f))) if d.get(f) not in (None, "") else None
		         for f in ("alvoraa_missing_time", SECOND)], sorted(aside_names(d)),
		        str(getdate(d.get("from_date"))), str(getdate(d.get("to_date"))),
		        # The reason is the employee's own words (counsel, 27 Nov answer 2): only the employee may correct it.
		        (d.get("explanation") or "").strip() if frappe.session.user != login else None)
	# The employee turning it into an ordinary request (no time, nothing set aside) asks for nothing, so it is
	# not widened (085 F4). Only the employee: for anyone else it would be HR's change dressed as the employee's
	# own ask, off the notice and with no HR reason (security M2). The reason is locked too (security m2).
	# Ordinary requests (Work From Home, On Duty) are not this slice's: HR may still edit them on the Desk.
	if (is_punch_fix(doc) or (is_punch_fix(before) and frappe.session.user != login)) and asks(doc) != asks(before):
		access.refuse(_("A request cannot be changed here once it is sent. The employee can take it back and send a "
		                "new one. HR can say no with a reason."), "SEC-7", "Attendance Request edit",
		              REQUEST, doc.name)


def refuse_delete_by_others(doc, method=None):
	"""Attendance Request on_trash (SEC-7, 086): the same rule for a delete. Deleting would erase what was
	said in somebody's name. The employee may still delete their own draft; HR and Administrator may delete."""
	login = frappe.db.get_value("Employee", doc.employee, "user_id")
	if _filed_for_someone_else(doc.owner, doc.employee) and not held_day._filed_by_hr(frappe.session.user, login):
		access.refuse(_("This request was sent for somebody, so only HR can delete it. Withdraw it instead."),
		              "SEC-7", "Attendance Request delete", REQUEST, doc.name)


def _added_by(request):
	"""The punches an approved, not undone change added and that still count (what a replacement takes over)."""
	if not request or frappe.db.get_value(REQUEST, request, "docstatus") != 1 \
			or frappe.db.get_value(REQUEST, request, "alvoraa_undone_on"):
		return []
	return frappe.get_all(CHECKIN, filters={ADDED: request, ASIDE: ("is", "not set")}, pluck="name")


def _own_the_confirm_fields(doc, before):
	"""ALV-419. A request filed by anybody but the employee waits for the employee's Confirm. The
	server decides that when the request is created (Administrator, the break-glass account, is
	not a person filing for somebody, so it is the one exception) and puts all three fields back
	to what is stored on every edit, so a client value changes nothing. They are written by
	`confirm` alone, with no validate, so this does not stand in its way."""
	if not frappe.db.has_column(REQUEST, "alvoraa_needs_confirm"):
		return
	if before is None:
		login = frappe.db.get_value("Employee", doc.employee, "user_id")
		filer = frappe.session.user
		# Counsel, 21 Nov (manager additions): a request the employee's MANAGER files that only ADDS a time
		# goes straight to HR. HR-filed requests, and anything that sets a punch aside, still wait. A manager
		# is whoever files for the employee without an HR role (the same test as `_filed_by_hr`); decided
		# here from the session, never from the client.
		manager_adds = (filer != login and not held_day._filed_by_hr(filer, login)
		                and held_day._has_time(doc) and not aside_names(doc))
		# ALV-430: the organisation's choice, asked once, here. Off means the
		# simple workflow and nothing downstream has to know about it.
		asks = confirms_are_on(_company_of(doc.employee))
		# Slice 096 (D-2): a manager's plain status fix (one of the six reasons, no time, no cut, no half
		# day) needs no Confirm, so it never holds a salary slip behind an answer nobody can give.
		# Only through the portal's door (`raise_for_report`), where the range rules are enforced: the same
		# manager posting the document straight to Frappe keeps the Confirm (security review F1).
		manager_status = (frappe.flags.get("alvoraa_portal_filing") and filer != login
		                  and not held_day._filed_by_hr(filer, login)
		                  and not held_day._has_time(doc) and not aside_names(doc)
		                  and not cint(doc.half_day) and doc.reason in held_day.RANGE_REASONS)
		doc.alvoraa_needs_confirm = 0 if (not asks or filer in ("Administrator", login)
		                                  or manager_adds or manager_status) else 1
		doc.alvoraa_confirmed_by = doc.alvoraa_confirmed_on = None
		# Slice 088: a brand new request has never been on a printed page. Cleared here as well
		# as owned above, so a client that sends the field on create cannot pre-sign its own change.
		doc.set(SIGNED_NOTICE, None)
		doc.alvoraa_disputed_by = doc.alvoraa_disputed_on = doc.alvoraa_dispute_reason = None
		doc.alvoraa_undone_by = doc.alvoraa_undone_on = doc.alvoraa_undone_reason = None
		# Only `confirm` sets the link (a process flag a client cannot send), so it cannot be used to
		# dodge the monthly limit.
		doc.alvoraa_replaces = frappe.flags.get("punch_fix_replaces")
	else:
		for f in SERVER_OWNED:
			doc.set(f, before.get(f))
		# Decided again on every save, from who is saving and what the request now does (review B1): an edit
		# by anybody but the employee that ADDS a cut puts the Confirm back and clears any earlier one.
		login = frappe.db.get_value("Employee", doc.employee, "user_id")
		adds_cut = bool(set(aside_names(doc)) - set(aside_names(before)))
		# ALV-430: an edit that would newly ASK for a confirm is the organisation's
		# choice too. A confirm already asked for is NOT - see `SERVER_OWNED` above,
		# which puts the stored value back before this runs, so switching a company
		# off never clears a change the employee has already been shown as waiting.
		if (not cint(doc.alvoraa_needs_confirm) and frappe.session.user not in ("Administrator", login)
				and adds_cut and confirms_are_on(_company_of(doc.employee))):
			doc.alvoraa_needs_confirm = 1
			doc.alvoraa_confirmed_by = doc.alvoraa_confirmed_on = None
		# SEC-7 (from 086's review): a Confirm is for what the employee saw. If the filer changes what the
		# request says after that, the Confirm is cleared and the employee must confirm again. Cleared, not
		# refused: HR may need to correct a typo, and nothing is lost by asking the employee once more.
		if doc.get("alvoraa_confirmed_on") and any(doc.has_value_changed(f) for f in CONFIRMED_CONTENT):
			doc.alvoraa_confirmed_by = doc.alvoraa_confirmed_on = None


def _check_aside(doc):
	"""Each punch to set aside must be this employee's, on this day, and still counting."""
	names = aside_names(doc)
	for name in names:
		row = frappe.db.get_value(CHECKIN, name, ["employee", "time", "shift_start", ASIDE],
		                          as_dict=True)
		if not row or row.employee != doc.employee or shift_day(row) != str(getdate(doc.from_date)):
			access.log_refusal("SEC-4", "punch_fix.validate", REQUEST, doc.name)
			frappe.throw(_("One of the punches you picked is not on this day. Open the day again and pick "
			               "from the list."))
		# ALV-355: only an already-set-aside punch is refused. `skip_auto_attendance` is not a reason:
		# it also marks real punches, which count and which HR may need to set aside.
		if row.get(ASIDE):
			frappe.throw(_("One of the punches you picked does not count already, so there is nothing to "
			               "set aside."))
	return names


def _check_not_a_repeat(doc, whens, aside):
	"""None of the added times is within the repeat-scan window of a counted scan or of another added time."""
	window = timedelta(minutes=DUPLICATE_PUNCH_MINUTES, seconds=59)
	whens = list(whens)
	for when in whens:
		for x in counted(doc.employee, doc.from_date, aside):
			if abs(get_datetime(x.time) - when) <= window:
				frappe.throw(_("There is already a punch at {0} (within {1} minutes). Check the time.").format(
					say_time(x.time), DUPLICATE_PUNCH_MINUTES))
	if len(whens) == 2 and abs(whens[0] - whens[1]) <= window:
		frappe.throw(_("The two times are within {0} minutes of each other. Check the times.").format(
			DUPLICATE_PUNCH_MINUTES))


@frappe.whitelist(methods=["POST"])
def send(date, time=None, set_aside=None, note=None, file_id=None):
	"""The employee's send: one or two punches to add (two only on a short day) and/or punches to
	set aside (refused for the employee, SEC-1), own record only. Exactly these four things; the kind of punch and the reason are worked out
	here, never taken from the caller (PRIV-1)."""
	import alvoraa_portal.attendance_correction as ac

	me = ac._me()
	# One time, or two on a short day: a single "HH:MM", or a list (JSON text or a real list).
	if isinstance(time, str) and time.strip().startswith("["):
		time = frappe.parse_json(time)
	times = [t for t in (time if isinstance(time, (list, tuple)) else [time]) if t]
	if len(times) > 2:
		frappe.throw(_("A request takes one time, or two on a short day. Send the rest in another request "
		               "after HR decides."))
	if len(times) == 2 and not second_ready():
		frappe.throw(_("Two times cannot be sent yet on this site. Send one time, or ask HR."))
	if isinstance(set_aside, str) and set_aside.strip().startswith("["):
		set_aside = frappe.parse_json(set_aside)
	ticked = [n for n in (set_aside if isinstance(set_aside, (list, tuple)) else
	                      re.split(r"[,\s]+", str(set_aside or ""))) if n]
	if not times and not ticked:
		frappe.throw(_("Enter the time first."))
	# ALV-418 (counsel, 21 Nov): a reason on every request, a Held day too. This reverses PRIV-2.
	if not (note or "").strip():
		frappe.throw(_("Say why, so HR can decide. A reason is needed on every request."))
	try:
		times = [frappe.utils.get_time(t).strftime("%H:%M:%S") for t in times]
	except Exception:
		frappe.throw(_("That time was not understood. Enter it like 18:30."))
	if getdate(date) > getdate(frappe.utils.nowdate()):
		frappe.throw(_("You cannot send a fix for a day that has not happened yet."))
	# Slice 103: proof asked for by the company. Refused before anything is claimed or created;
	# the document hook is the rule. A file offered when it is optional is kept all the same.
	from alvoraa_portal import attendance_proof, expense_evidence

	if not str(file_id or "").strip() and attendance_proof.proof_needed(me.company, True):
		frappe.throw(attendance_proof.missing_sentence())
	reserved = expense_evidence.reserve(file_id, expense_evidence.REQUEST)
	doc = frappe.get_doc({
		"doctype": REQUEST, "employee": me.name, "employee_name": me.employee_name,
		"company": me.company, "from_date": date, "to_date": date,
		"reason": "Other", "explanation": (note or "").strip() or None,
		"alvoraa_missing_time": times[0] if times else None, "alvoraa_set_aside": ", ".join(ticked) or None,
		"alvoraa_review_status": "Waiting"})
	if len(times) == 2:
		doc.set(SECOND, times[1])
	if times:
		log_type, _label, _when = derive_many(me.name, date, times, ticked)[0]
		doc.reason = "Forgot to Punch Out" if log_type == "OUT" else "Forgot to Punch In"
	# No permission bypass: the Employee role holds create on this DocType.
	doc.insert()
	expense_evidence.attach(reserved, expense_evidence.REQUEST, doc.name)
	return ac._shape(doc.as_dict())


def _window_minutes(row):
	"""The punch window as minutes from midnight on the day, for the portal to say a refusal before the send;
	None for no shift."""
	if not row.shift:
		return None
	start, end = shift_window(row.shift, row.attendance_date)
	lo, hi = punch_window(row.shift, row.attendance_date)
	day = datetime.combine(getdate(row.attendance_date), datetime.min.time())
	if end.date() != start.date():
		# A night shift: "to" is past midnight (over 1440), as the screen counts a time after midnight.
		return {"from": max(0, int((lo - day).total_seconds() // 60)), "to": int((hi - day).total_seconds() // 60)}
	return {"from": max(0, int((lo - day).total_seconds() // 60)), "to": min(1439, int((hi - day).total_seconds() // 60))}


def _shift_line(shift):
	"""Start, end and expected hours of a Shift Type, for the day sheet and the card."""
	doc = frappe.get_cached_doc("Shift Type", shift)
	start, end = held_day._as_time(doc.start_time), held_day._as_time(doc.end_time)
	span = (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute)
	return {"start": start.strftime("%H:%M"), "end": end.strftime("%H:%M"),
	        "expected": round((span % 1440) / 60, 2)}


def _source(p):
	return (_("Added by HR") if p.get(ADDED) else _("Machine") if p.device_id else _("Check In on this portal"))


def _filer(owner, employee_login):
	"""Who filed a request for somebody: ("HR" or "manager", full name). The employee sees the name of
	a manager and not of HR (v1 decision 7); HR sees both names."""
	kind = "HR" if held_day._filed_by_hr(owner, employee_login) else "manager"
	return kind, frappe.db.get_value("User", owner, "full_name") or owner


def _reason_of(explanation):
	"""The filer's own words: a request a manager files has the system's stamp ("Raised by ...") added after a blank line."""
	return (explanation or "").split("\n\n")[0].strip() or None


@frappe.whitelist()
def day_sheet(date):
	"""Everything the employee's day sheet draws for ONE of their own days: whether it can be
	fixed (a code and its sentence), the shift, the punches with their marks, and the latest
	punch fix for the day. One day, a handful of queries, own record only, never cached."""
	import alvoraa_portal.attendance_correction as ac

	me = ac._me()
	out = {"date": str(getdate(date)), "blocked": None, "blocked_text": None}
	# Slice 103: so the proof block is drawn right. Display only; the document hook is the rule.
	from alvoraa_portal import attendance_proof
	out["proof_required"] = attendance_proof.proof_needed(me.company, True)
	# Slice 096 (PRIV-4): a request a manager filed that COVERS this day, whatever day it starts on.
	spanning = frappe.get_all(
		REQUEST, filters={"employee": me.name, "docstatus": ("<", 2), "from_date": ("<=", getdate(date)),
		                  "to_date": (">=", getdate(date))},
		fields=STATUS_FIELDS, order_by="creation desc", limit_page_length=5)
	cards = status_cards(me, spanning)
	for r in spanning:
		if r.name in cards:
			out["status_request"] = cards[r.name]
			break
	code = day_state(me.name, date)
	if code:
		out["blocked"], out["blocked_text"] = code, blocked_sentence(code, me.name, date)
	row = day_row(me.name, date)
	if not row:
		return out
	out.update({"status": row.status, "hours": flt(row.working_hours, 2), "held": row.status == held_day.HELD,
	            "shift": _shift_line(row.shift) if row.shift else None})
	# ALV-355: a punch counts unless HR set it aside or it is a repeat scan the engine folds.
	every = day_punches(me.name, date)
	counting = {p.name for p in fold_repeat_scans([p for p in every if not p.get(ASIDE)], date)}
	# D11: the same rule the server enforces at send, so the button and the refusal cannot disagree.
	out["short_day"] = bool(
		can_be_short(row) and short_day(
			[_mins(p.time, date) for p in every if p.name in counting], _shift_minutes(row.shift, date)))
	# ALV-770: a Marked-Absent day with no counted scan and no request on it takes two times (came in, left).
	out["window"] = _window_minutes(row)
	out["no_punch"] = bool(can_be_short(row) and not counting and row.status == "Absent" and not row.attendance_request)
	out["punches"] = [{"name": p.name, "time": _hhmm(p.time), "m": _mins(p.time, date), "log_type": p.log_type,
	                   "source": _source(p),
	                   "added": bool(p.get(ADDED)), "aside": bool(p.get(ASIDE)),
	                   "counted": p.name in counting}
	                  for p in every]
	for r in frappe.get_all(
			REQUEST, filters={"employee": me.name, "docstatus": ("<", 2), "from_date": getdate(date)},
			fields=["name", "docstatus", "alvoraa_review_status", "creation", "from_date", "to_date",
			        "alvoraa_missing_time", "alvoraa_missing_log"] + (["alvoraa_missing_time_2"] if second_ready() else []) + [
			        "alvoraa_set_aside", "explanation", "alvoraa_review_note",
			        "alvoraa_reviewed_on", "alvoraa_reviewed_by", "alvoraa_needs_confirm", "alvoraa_confirmed_on",
			        "alvoraa_replaces", "alvoraa_disputed_on", "alvoraa_dispute_reason", "owner", "employee", "employee_name",
			        *attendance_levels.level_fields(), *attendance_levels.hr_view_fields()],
			order_by="creation desc", limit_page_length=5):
		if is_punch_fix(r):
			state = ac._state(r)
			filed_for = r.owner != frappe.session.user
			needs = bool(cint(r.alvoraa_needs_confirm))
			confirm_state = ("confirmed" if r.alvoraa_confirmed_on
			                 else "disputed" if r.alvoraa_disputed_on else "not_yet") if needs else None
			out["request"] = {
				"name": r.name, "state": state, "sent_at": str(r.creation)[11:16],
				"time": frappe.utils.get_time(r.alvoraa_missing_time).strftime("%H:%M") if held_day._has_time(r) else None,
				"log_type": r.alvoraa_missing_log, "aside": aside_names(r), "note": r.explanation,
				# D11: the later time of a short day, with the In or Out the SERVER works out (SEC-2).
				"time_2": _hhmm_t(r.get(SECOND)) if r.get(SECOND) not in (None, "") else None,
				"log_type_2": _second_type(r, me.name, date),
				# ALV-419: waiting on the employee's own Confirm, and whether HR or a manager filed it.
				# V5: approval never waits. `needs_confirm` = HR-filed or a cut, confirmed before pay is locked;
				# `can_confirm` = Confirm is offered; `can_not_right` = filed for the employee and still open
				# (pending or approved), so Not right is offered (also for a manager's addition).
				"needs_confirm": needs, "confirm_state": confirm_state,
				"can_confirm": bool(needs and confirm_state == "not_yet" and state in ("waiting", "approved")),
				"can_not_right": bool(filed_for and state in ("waiting", "approved") and not r.alvoraa_disputed_on),
				"level": attendance_levels.words(r), "record": attendance_levels.record_lines(r),   # slice 177: the stamped request's pill and line, or None
				"was_filed": filed_for, "approved": state == "approved",
				"disputed": ({"on": str(r.alvoraa_disputed_on)[:10], "reason": r.alvoraa_dispute_reason}
				             if r.alvoraa_disputed_on else None),
				"filed_by": "HR" if held_day._filed_by_hr(r.owner, frappe.session.user) else "manager",
				"filed_by_name": (_filer(r.owner, frappe.session.user)[1]
				                  if filed_for and not held_day._filed_by_hr(r.owner, frappe.session.user) else None),
				"filer_reason": _reason_of(r.explanation) if filed_for else None,
				"item": _filed_item(r, me.name, date),
				"confirmed_at": str(r.alvoraa_confirmed_on)[11:16] if r.alvoraa_confirmed_on else None,
				"declined_by_you": bool(state == "declined" and r.alvoraa_reviewed_by == frappe.session.user),
				"replaces": _replaced(r, me),
				"hr_note": r.alvoraa_review_note if state in ("declined", "approved") else None,
				"decided_on": str(r.alvoraa_reviewed_on)[:10] if r.alvoraa_reviewed_on else None}
			break
	return out


def _second_type(r, employee, date):
	"""IN or OUT of the later time of a two-time request, from the punches without this request's own."""
	if r.get(SECOND) in (None, ""):
		return None
	return derive_many(employee, date, times_of(r), aside_names(r) + _added_by(r.name))[1][0]


def _filed_item(r, employee, date):
	"""What a request asks, for the Confirm block: add a punch (with its kind), or set one aside."""
	if held_day._has_time(r):
		types = derive_many(employee, date, times_of(r), aside_names(r))
		out = {"kind": "add", "time": _hhmm(types[0][2]), "label": types[0][1]}
		if len(types) == 2:
			out.update({"time_2": _hhmm(types[1][2]), "label_2": types[1][1]})
		return out
	for name in aside_names(r)[:1]:
		t = frappe.db.get_value(CHECKIN, name, "time")
		return {"kind": "aside", "time": _hhmm(t) if t else None}
	return None


def _replaced(r, me):
	"""The request this one replaces (the employee said "Not right" to it), for the screens."""
	if not r.alvoraa_replaces:
		return None
	old = frappe.db.get_value(REQUEST, r.alvoraa_replaces, ["alvoraa_missing_time", "owner"], as_dict=True)
	if not old:
		return None
	kind, name = _filer(old.owner, me.user_id if "user_id" in me else frappe.session.user)
	return {"time": _hhmm_t(old.alvoraa_missing_time) if old.alvoraa_missing_time else None,
	        "filed_by": kind, "filed_by_name": name}


def home_rows(employee):
	"""Requests somebody filed for this employee that wait for their Confirm, for Home's "Needs you" row
	(V4, P-19). One row each; the caller's own facts only. Bounded."""
	if not columns_ready():
		return []
	login = frappe.db.get_value("Employee", employee, "user_id")
	out = []
	for r in frappe.get_all(
			REQUEST, filters=dict(_unconfirmed_filters(), employee=employee),
			fields=["name", "from_date", "owner", "docstatus", "alvoraa_missing_time", "alvoraa_set_aside"],
			order_by="from_date desc", limit_page_length=10):
		kind, who = _filer(r.owner, login)
		out.append({"name": r.name, "date": str(r.from_date), "filed_by": kind, "filer": who,
		            "punch_fix": is_punch_fix(r), "approved": r.docstatus == 1})
	return out


# ── the card HR reads (the same `outcome` the approval runs) ─────────────────

def card_context(rows):
	"""Everything the cards of these waiting requests read, in about eight queries for the whole
	list (AC-35): the requests, the employees, the day rows, the punches, and the approved leave
	and final slips that overlap. `card` then reads memory, not the database."""
	rows = [r for r in rows if r.get("punch_fix")]
	if not rows or not columns_ready():
		return {}  # a site whose image is newer than its migrate: no cards, no unknown column
	names, emps = [r["name"] for r in rows], list({r["employee"] for r in rows})
	days = [getdate(r["from_date"]) for r in rows]
	lo, hi = min(days), max(days)
	by_emp = {}
	for p in frappe.get_all(
			CHECKIN, filters={"employee": ("in", emps), "time": ("between", [f"{lo} 00:00:00", f"{add_days(hi, 1)} 23:59:59"])},
			fields=["name", "employee", "time", "log_type", "device_id",
			        "shift_start", "shift_end", ADDED, ASIDE], order_by="time asc", limit_page_length=0):
		by_emp.setdefault(p.employee, []).append(p)
	return {
		"req": {x.name: x for x in frappe.get_all(
			REQUEST, filters={"name": ("in", names)},
			fields=[f for f in ("name", "modified", "alvoraa_missing_time", SECOND, "alvoraa_set_aside", "alvoraa_needs_confirm",
			                 "alvoraa_confirmed_on", "alvoraa_replaces", "owner", "creation", "explanation")
			        if f in ("name", "modified", "owner", "creation") or frappe.db.has_column(REQUEST, f)],  # M2: before migrate
			limit_page_length=0)},
		"emp": {x.name: x for x in frappe.get_all(
			"Employee", filters={"name": ("in", emps)}, fields=["name", "status", "user_id"], limit_page_length=0)},
		"att": {(x.employee, str(x.attendance_date)): x for x in frappe.get_all(
			ATTENDANCE, filters={"employee": ("in", emps), "docstatus": 1, "attendance_date": ("between", [lo, hi])},
			fields=DAY_FIELDS, limit_page_length=0)},
		"punches": by_emp,
		"leaves": frappe.get_all(
			"Leave Application", filters={"employee": ("in", emps), "docstatus": 1, "status": "Approved",
			                              "from_date": ("<=", hi), "to_date": (">=", lo)},
			fields=["employee", "from_date", "to_date"], limit_page_length=0),
		"slips": frappe.get_all(
			"Salary Slip", filters={"employee": ("in", emps), "docstatus": 1, "start_date": ("<=", hi), "end_date": (">=", lo)},
			fields=["employee", "start_date", "end_date"], limit_page_length=0),
	}


def card(row, ctx=None):
	"""Now and If approved for one waiting punch fix, plus the token to send back. Pass the
	`card_context` of the whole list; alone, it makes the context for this one row."""
	if not columns_ready():
		return {}
	doc = frappe._dict(row)
	ctx = ctx or card_context([dict(row, punch_fix=True)])
	req, emp = ctx["req"][doc.name], ctx["emp"].get(doc.employee)
	date = getdate(doc.from_date)
	day = ctx["att"].get((doc.employee, str(date)))
	punches = [p for p in ctx["punches"].get(doc.employee, []) if shift_day(p) == str(date)]
	out = {"blocked": day_state(doc.employee, date, day, emp, ctx) if emp else "left", "seen": _token(req.modified, punches),
	       "own_day": bool(emp and emp.user_id == frappe.session.user),
	       # V5: approval never waits. This is only the quiet line under the reason: does the change need the
	       # employee's confirmation before pay is locked, and where does it stand.
	       "awaiting_confirm": bool(cint(req.alvoraa_needs_confirm) and not req.alvoraa_confirmed_on
	                                )}
	# V4 (P-15, P-16, P-17): who filed it, when, and whether the employee has confirmed; and the request
	# this one replaces. HR sees the filer's name.
	if req.owner != (emp.user_id if emp else None):
		kind, who = _filer(req.owner, emp.user_id if emp else None)
		needs = bool(cint(req.alvoraa_needs_confirm))
		out["filed"] = {"by": kind, "name": who, "on": str(req.creation)[:10], "at": str(req.creation)[11:16],
		                "needs_confirm": needs,
		                "state": ("confirmed" if req.alvoraa_confirmed_on else "not_yet") if needs else None,
		                "reason": _reason_of(req.explanation),
		                "confirmed_on": (str(req.alvoraa_confirmed_on)[:10], str(req.alvoraa_confirmed_on)[11:16])
		                if req.alvoraa_confirmed_on else None}
	if req.alvoraa_replaces:
		old = frappe.db.get_value(REQUEST, req.alvoraa_replaces, ["alvoraa_missing_time", "owner"], as_dict=True)
		if old:
			kind, who = _filer(old.owner, emp.user_id if emp else None)
			out["replaces"] = {"time": _hhmm_t(old.alvoraa_missing_time) if old.alvoraa_missing_time else None,
			                   "by": kind, "name": who}
	if not day:
		return out
	ticked = aside_names(req)
	out["now"] = {"status": day.status, "hours": flt(day.working_hours, 2),
	              "shift": _shift_line(day.shift) if day.shift else None,
	              "punches": [{"time": _hhmm(p.time), "m": _mins(p.time, date), "log_type": p.log_type,
	                           "source": _source(p), "aside": bool(p.name in ticked or p.get(ASIDE)),
	                           "ticked": p.name in ticked, "name": p.name} for p in punches]}
	# Q6: HR is told in words when the punch to set aside came from a machine.
	out["sets_aside_machine"] = any(p["ticked"] and p["source"] == _("Machine") for p in out["now"]["punches"])
	if out["blocked"] or not day.shift:
		return out
	# The same list `_day_logs` returns (counting punches, the ticked ones left out), from memory.
	# A replacement of an approved change: approving it first puts that change back, so its added
	# punch does not count in the preview (the same as `apply`).
	gone = set(frappe.get_all(CHECKIN, filters={ADDED: req.alvoraa_replaces}, pluck="name")) if req.get("alvoraa_replaces") else set()
	# ALV-355: the same punches `_day_logs` returns - not set aside, not ticked, repeat scans folded.
	logs = fold_repeat_scans([p for p in punches if not p.get(ASIDE) and p.name not in ticked and p.name not in gone], date)
	add = None
	if held_day._has_time(req):
		types = derive_many(doc.employee, date, times_of(req), ticked, day.shift, logs)
		add = [(t[2], t[0]) for t in types]
		out["kind"] = types[0][1]
		# SEC-9: what HR is asked to add, in order, each marked typed (not scanned).
		out["asks"] = [{"time": _hhmm(t[2]), "log_type": t[0], "label": t[1]} for t in types]
	try:
		after = outcome(day, add, ticked, logs)
	except Exception:
		return out
	# If approved: what counts, the added punch, and the ticked ones struck through (AC-27).
	shown = ([{"time": _hhmm(x.time), "m": _mins(x.time, date), "added": False} for x in logs]
	         + [{"time": _hhmm(a[0]), "m": _mins(a[0], date), "added": True} for a in (add or [])]
	         + [{"time": p["time"], "m": p["m"], "added": False, "aside": True} for p in out["now"]["punches"] if p["ticked"]])
	out["after"] = {"status": final_status(doc.get("reason"), after["status"]), "hours": flt(after["hours"], 2), "late": after["late"],
	                "still_held": after["status"] == held_day.HELD,
	                "punches": sorted(shown, key=lambda x: x["m"])}
	return out


# ── approving ────────────────────────────────────────────────────────────────

# ALV-770 (owner, 22 Dec 2026): "person should state their time". These four reasons are work away from the punch
# clock. ALV-789 (owner, 24 Dec 2026): they take the two times too, like a missed punch. On a one-day request for a
# day that can take times, at filing, the times are a must. A range, a half day, a day that cannot take times and an
# approval keep what they always did, so nothing already waiting gets stuck.
AWAY_REASONS = ("Work From Home", "On Duty", "Field Work", "Training")


def refuse_away_today(reason, from_date, to_date=None):
	"""ALV-789 (owner, 25 Dec 2026): none of the four away reasons can be started for TODAY, on any door. Today is not
	marked yet and has no times to type; tomorrow it is. A request that already exists is never asked this again (only
	a new one is). "Today" is the site's own clock (`nowdate`), so a night shift that began yesterday has yesterday
	for its day, which stays open once it is marked."""
	if reason in AWAY_REASONS and from_date and getdate(from_date) <= getdate(nowdate()) <= getdate(to_date or from_date):
		frappe.throw(_("Today is not marked yet. Send this tomorrow, with both times."))


def final_status(reason, status):
	"""ALV-789 (owner, 24 Dec): a Work From Home request keeps the status Work From Home, so the figures that count
	those days (org figures, HR dashboard, trends) do not lose them. Only a day judged Present becomes it. One answer,
	used by the review card and by `apply`, so the word HR approves is the word stored."""
	return "Work From Home" if reason == "Work From Home" and status == "Present" else status


def _no_time_on_no_punch_day(doc, at="filing"):
	"""True for a request with no time and no set-aside, when any day it covers has no counted punch and is
	marked Absent (or not marked at all, for a reason that is not work away). A half day is held to it too: it
	would otherwise end as a Half Day with no hours.

	A request for one of the four away reasons is held to it only at filing, only for one whole day, and only
	when the day is a marked Absent day with no scan that `day_state` says can take times.

	It asks two things per day (the day's row and its punches), in a loop. It is bounded: it stops at the first
	offending day, a future day has no row, and the filing window limits how far back a request can start."""
	if is_punch_fix(doc):
		return False
	away = doc.reason in AWAY_REASONS
	if away and (at != "filing" or str(doc.from_date) != str(doc.to_date) or cint(doc.half_day)):
		return False
	for n in range(date_diff(doc.to_date, doc.from_date) + 1):
		day = add_days(getdate(doc.from_date), n)
		# A day off is never marked by the approval (`should_mark_attendance`), so it cannot become a 0-hour day.
		if not doc.include_holidays and doc._is_day_off(day):
			continue
		row = day_row(doc.employee, day)
		if away and not (row and row.status == "Absent" and day_state(doc.employee, day, row) is None):
			continue
		if (not row or row.status == "Absent") and not counted(doc.employee, day):
			return True
	return False


def refuse_no_time_on_no_punch_day(doc, at):
	"""`at` is "filing" or "approval". Slice 096's manager status fix, a request filed for somebody else with
	one of its six reasons, is left exactly as it was."""
	import alvoraa_portal.attendance_correction as ac

	# ALV-770 (owner, 23 Dec): only a request the portal's own manager door stamped (`raise_for_report` sets
	# `alvoraa_raised_by_manager`, and nothing else can) keeps slice 096's no-time status fix. Everyone else,
	# the employee, HR, the Desk, REST and Data Import, gets the same refusal.
	if doc.reason in held_day.RANGE_REASONS and doc.get(ac.ACTING_BY):
		return
	if not _no_time_on_no_punch_day(doc, at):
		return
	if at == "approval":
		if str(doc.from_date) == str(doc.to_date) and day_row(doc.employee, doc.from_date):
			frappe.throw(_("This request has no times and the day has no punches, so approving it would leave the day "
			               "held with no hours. Decline it and ask the employee to open the day, press Add missing time "
			               "and enter when they came in and left. Then approve that request."))
		frappe.throw(_("This request has no times and a day in it has no punches or has not been marked, so approving "
		               "it would leave that day held with no hours. Decline it and ask the employee to send the times "
		               "for each such day, one day at a time, once the day has been marked. For work away from the "
		               "office, choose On Duty, Work From Home, Field Work or Training."))
	if str(doc.from_date) != str(doc.to_date):
		frappe.throw(_("This request has no times and a day in it has no punches, so it would leave that day held "
		               "with no hours. Send each such day on its own with the times, or choose On Duty, Work From "
		               "Home, Field Work or Training for work away from the office."))
	if frappe.session.user != frappe.db.get_value("Employee", doc.employee, "user_id"):
		frappe.throw(_("This day has no punches, so a request with no time would leave it held with no hours. Add "
		               "the times the person came in and left."))
	code = day_state(doc.employee, doc.from_date)
	if code == "unmarked":
		frappe.throw(blocked_sentence(code, doc.employee, doc.from_date))
	if code:
		# The day sheet is locked (HR marked it by hand, say), so there is no Add missing time button to point at.
		frappe.throw(_("This day has no punches and cannot be fixed from the day sheet, so HR needs to look at it. "
		               "Ask HR."))
	frappe.throw(_("This day has no punches, so HR needs the times. Open the day and press Add missing time, or "
	               "press Something wrong? Tell HR, choose On Duty, Work From Home, Field Work or Training, and "
	               "enter when you came in and when you left."))


def before_submit(doc, method=None):
	"""One door (SEC-1) and HR in scope (SEC-3). The own-day and raiser rules are the
	two hooks listed before this one."""
	refuse_no_time_on_no_punch_day(doc, "approval")
	if not is_punch_fix(doc):
		return
	if not doc.flags.get("punch_fix_decided"):
		frappe.throw(_("A punch fix is approved from the review card, so HR sees what will change first. "
		               "Open it from the Attendance page or the Inbox."))
	if not HR_ROLES & set(frappe.get_roles()):
		access.refuse(_("Only HR decides a punch fix."), "SEC-3", "punch_fix.before_submit", REQUEST, doc.name)
	if not access.employee_in_scope(doc.employee):
		access.refuse(_("That employee is outside the companies and branches you look after."), "SEC-17",
		              "punch_fix.before_submit", REQUEST, doc.name)
	code = day_state(doc.employee, doc.from_date)
	if code:
		frappe.throw(blocked_sentence(code, doc.employee, doc.from_date))


def _unconfirmed_filters():
	"""Requests that need the employee's confirmation before pay is locked and have not had it: HR-filed
	or a cut (`alvoraa_needs_confirm`), not confirmed in the app, not
	declined or withdrawn. Approved ones count: approval never waits (V5)."""
	f = {"alvoraa_needs_confirm": 1, "alvoraa_confirmed_on": ("is", "not set"), "docstatus": ("<", 2),
	     "alvoraa_undone_on": ("is", "not set"),
	     "alvoraa_review_status": ("not in", ["Declined", "Withdrawn"])}
	# Slice 088. Signing the printed register is the other way out, and the only one the staff
	# this matters to actually have: no app, no screen, a thumb print on paper. Added HERE rather
	# than at each reader for the reason `confirms_are_on` gives - the slip gate, the
	# before-payroll list, the Workings column, the day sheet and Home all read this one
	# function, so they all learn it at once and none of them can learn it differently.
	# Guarded on the column: between a deploy and its migrate the field does not exist, and a
	# filter naming a missing column would take the salary slip down rather than let it through.
	if signed_column_ready():
		f[SIGNED_NOTICE] = ("is", "not set")
	return f


def _what(r):
	"""A change in words: "added 14:40", "set aside 11:00"."""
	bits = []
	if held_day._has_time(r):
		bits.append(_("added {0}").format(_hhmm_t(r.alvoraa_missing_time)))
	for name in aside_names(r):
		t = frappe.db.get_value(CHECKIN, name, "time")
		bits.append(_("set aside {0}").format(_hhmm(t) if t else "?"))
	return _(", ").join(bits) or _("a correction")


def unconfirmed_changes(employees=None, start=None, end=None, limit=100, respect_switch=True):
	"""The unconfirmed changes (see `_unconfirmed_filters`) with their day in [start, end], for the given
	employees or everybody. Plain facts: employee, day, what, who filed it, whether HR has approved.

	**ALV-430: a company that does not ask for confirmations has no unconfirmed changes.**
	Gating the READER as well as the writer is not belt and braces, it closes a real dead end,
	and the first version of this switch had it. A row flagged while the company was ON keeps
	its flag when the company goes OFF - deliberately, because a flag is a fact about a change
	the employee was already shown as waiting, not a setting. But `withdraw_filed` refuses an
	APPROVED request, and the other two exits are the app (which the staff this matters to do
	not have) and the signed register (slice 088, paused). So an approved, unconfirmed change
	at a company that has switched off would have held that person's salary slip **for ever,
	with no exit** - the same shape of fault 088 exists to remove. Found by the 087 session
	reviewing this change, 22 Nov 2026.

	Nothing is falsified by passing them over: `alvoraa_confirmed_on` stays empty and the flag
	stays 1, so the history still says plainly that nobody confirmed. Only the block lifts, and
	the block is the one thing the switch governs. `respect_switch=False` asks the same question
	ignoring the switch, which is how the slip gate counts what it is letting through.
	"""
	filters = _unconfirmed_filters()
	if employees is not None:
		filters["employee"] = ("in", list(employees) or [""])
	if start and end:
		filters["from_date"] = ("between", [start, end])
	rows = frappe.get_all(
		REQUEST, filters=filters, order_by="from_date asc", limit_page_length=limit,
		fields=["name", "employee", "employee_name", "from_date", "owner", "docstatus", "alvoraa_review_status",
		        "alvoraa_missing_time", "alvoraa_set_aside", "alvoraa_disputed_on", "alvoraa_reviewed_on"])
	logins = {}
	asks = {}
	out = []
	for r in rows:
		if respect_switch:
			# Cached per company, not per row: a payroll run reads hundreds of
			# rows and they share a handful of companies (NFR, query count).
			company = _company_of(r.employee)
			if company not in asks:
				asks[company] = confirms_are_on(company)
			if not asks[company]:
				continue
		login = logins.setdefault(r.employee, frappe.db.get_value("Employee", r.employee, "user_id"))
		kind, who = _filer(r.owner, login)
		out.append({"name": r.name, "employee": r.employee, "employee_name": r.employee_name,
		            "date": str(r.from_date), "what": _what(r), "filed_by": kind, "filer": who,
		            "approved": r.docstatus == 1, "disputed": bool(r.alvoraa_disputed_on),
		            "reviewed": str(r.alvoraa_reviewed_on)[:10] if r.alvoraa_reviewed_on else None})
	return out


def _day_label(date):
	return frappe.utils.formatdate(date, "d MMM")


def refuse_slip_while_unconfirmed(doc, method=None):
	"""Salary Slip before_submit (V5, Option 1): the slip of an employee cannot be submitted while an
	HR-filed or cut change in its period is unconfirmed, unless it is withdrawn. Names each change.
	Manager additions and the employee's own requests never block it."""
	if doc.docstatus == 2 or not doc.employee or not columns_ready():
		return
	rows = unconfirmed_changes([doc.employee], doc.start_date, doc.end_date, limit=20)
	# Surbhi, 21 Nov: a change for a day that is already on a final slip is paid as an arrear in this slip,
	# so it holds this slip too until the employee confirms.
	# Only the slip that carries the arrears: the one whose period holds the day HR approved it.
	rows += [r for r in unconfirmed_changes([doc.employee], "1900-01-01", frappe.utils.add_days(doc.start_date, -1), limit=20)
	         if r["approved"] and r["reviewed"] and str(doc.start_date) <= r["reviewed"] <= str(doc.end_date)
	         and held_day.is_in_final_slip(doc.employee, r["date"])]
	if not rows:
		# ALV-430. The gate is about to let this slip through. If the company
		# has switched confirmations off and there ARE unconfirmed changes in
		# the period, say so once, here: an auditor asking "was this person
		# paid on changes they never agreed to" deserves an answer, and the
		# absence of a refusal is not one. Only asked when the switch is off
		# and only when the gate would otherwise pass, so an ordinary payroll
		# run at a company that never switched it on costs nothing.
		if not confirms_are_on(_company_of(doc.employee)):
			passed = unconfirmed_changes([doc.employee], doc.start_date, doc.end_date,
			                             limit=20, respect_switch=False)
			if passed:
				# **Ids and a count, and nothing else** (087 PRIV rule, and the
				# 06-security-review check): no reason text, no punch times, no
				# names. The slip's own id is logged rather than its period, so
				# the line carries no date at all and still points an auditor at
				# exactly one document.
				access.security_logger().warning(
					"punch_fix slip allowed with %s unconfirmed change(s) slip=%s "
					"employee=%s reason=company_confirmations_off",
					len(passed), doc.name, doc.employee)
		return
	first = (doc.employee_name or "").split(" ")[0] or _("the employee")
	lines = "; ".join(_("{0}: {1}, sent by {2} ({3})").format(_day_label(r["date"]), r["what"], r["filer"], r["filed_by"])
	                  for r in rows)
	frappe.throw(_("The salary slip for {0}, {1}, cannot be submitted. {2} not confirmed: {3}. Ask {4} to "
	               "confirm in the app, record the signed register, or withdraw the change.").format(
		doc.employee_name or doc.employee, frappe.utils.formatdate(doc.start_date, "MMM yyyy"),
		_("1 change is") if len(rows) == 1 else _("{0} changes are").format(len(rows)), lines, first))


def unconfirmed_text_by_employee(employees, start, end):
	"""One line per employee for the Salary Workings report (DTC pays outside the portal)."""
	if not columns_ready() or not employees:
		return {}
	out = {}
	for r in unconfirmed_changes(employees, start, end, limit=1000):
		out.setdefault(r["employee"], []).append(f"{frappe.utils.formatdate(r['date'], 'EEE d MMM')} {r['what']}")
	return {k: "; ".join(v) for k, v in out.items()}


STATUS_FIELDS = ["name", "owner", "from_date", "to_date", "reason", "explanation", "docstatus", "creation",
                 "alvoraa_review_status", "alvoraa_review_note", "alvoraa_reviewed_on",
                 "alvoraa_missing_time", "alvoraa_set_aside", "half_day"]
QUERY_MAX = 500


def _query_todos(names, user=None):
	"""The requests among `names` that a query has been sent about, read from the ToDos (all of them, or
	only the ones given to `user`). A query is a ToDo for each HR user in scope whose words start with the
	request's name and a space. It is NOT given a reference to the request: a ToDo that refers to a document
	makes Frappe write an "Assigned" comment, holding the words, on that document's timeline, and the
	filing manager reads that timeline. (Frappe will not take a bare name in `reference_name` or `sender`.)"""
	if not names:
		return set()
	filters = {"assigned_by": ("is", "set")}
	if user:
		filters["allocated_to"] = user
	found = frappe.get_all("ToDo", filters=filters, or_filters=[["description", "like", n + " %"] for n in names],
	                       fields=["description", "owner"])
	if not found:
		return set()
	# Only a ToDo the REQUEST'S OWN EMPLOYEE made counts. Frappe sets `owner` to the session user on insert,
	# so a manager who makes himself a ToDo that starts with the request's name cannot switch the link off.
	employee_of = {r.name: r.employee for r in frappe.get_all(REQUEST, filters={"name": ("in", names)},
	                                                          fields=["name", "employee"])}
	login_of = {e.name: e.user_id for e in frappe.get_all(
		"Employee", filters={"name": ("in", list(set(employee_of.values())) or [""])}, fields=["name", "user_id"])}
	return {n for n in names for d in found
	        if d.description.startswith(n + " ") and login_of.get(employee_of.get(n)) == d.owner}


def status_cards(me, requests):
	"""What the employee sees about requests a MANAGER filed for them (US-9, US-13): who sent it, the days,
	what they become, HR's answer, and whether they may still send HR a query. Only manager-filed status
	requests get a card (not their own, not HR's, not a punch fix). A few queries for the whole list;
	never anything about other people in the send, and never the query's words."""
	mine = [r for r in requests if r.owner != frappe.session.user
	        and not held_day._filed_by_hr(r.owner, frappe.session.user) and not is_punch_fix(r)]
	if not mine:
		return {}
	names = [r.name for r in mine]
	asked = _query_todos(names)
	approved = [r for r in mine if r.docstatus == 1]
	changed = {}
	if approved:
		for a in frappe.get_all(ATTENDANCE, filters={"attendance_request": ("in", [r.name for r in approved]),
		                                            "docstatus": 1},
		                        fields=["attendance_request", "attendance_date", "status"],
		                        order_by="attendance_date asc", limit_page_length=0):
			changed.setdefault(a.attendance_request, []).append(str(a.attendance_date))
	slips = frappe.get_all("Salary Slip", filters={"employee": me.name, "docstatus": ("<", 2)},
	                       fields=["start_date", "end_date", "creation"], limit_page_length=0) if approved else []
	filers = {u.name: u.full_name for u in frappe.get_all(
		"User", filters={"name": ("in", list({r.owner for r in mine}))}, fields=["name", "full_name"])}
	out = {}
	for r in mine:
		state = ("approved" if r.docstatus == 1 else
		         r.alvoraa_review_status.lower() if r.alvoraa_review_status in ("Declined", "Withdrawn") else "waiting")
		days = changed.get(r.name, [])
		out[r.name] = {
			"name": r.name, "state": state, "from_date": str(r.from_date), "to_date": str(r.to_date),
			"days": (getdate(r.to_date) - getdate(r.from_date)).days + 1,
			"filed_by_name": filers.get(r.owner) or r.owner, "sent_on": str(r.creation)[:10],
			"filer_reason": _reason_of(r.explanation),
			"becomes": "Work From Home" if r.reason == "Work From Home" else "Present",
			"hr_note": r.alvoraa_review_note if state in ("declined", "approved") else None,
			"decided_on": str(r.alvoraa_reviewed_on)[:10] if r.alvoraa_reviewed_on else None,
			"changed_days": days if state == "approved" else [],
			"slip_month": _slip_month(days, r.alvoraa_reviewed_on, slips) if state == "approved" else None,
			"can_ask_hr": state in ("waiting", "approved") and r.name not in asked,
			"asked": r.name in asked,
		}
	return out


def _slip_month(days, reviewed_on, slips):
	"""AC-84, 85: the month of a salary slip that was made AFTER HR approved, for changed days that all sit
	in one month, or None. A slip made earlier was not built from the corrected days."""
	if not days or not reviewed_on or len({d[:7] for d in days}) != 1:
		return None
	first = getdate(days[0])
	for sl in slips:
		if getdate(sl.start_date) <= first <= getdate(sl.end_date) and get_datetime(sl.creation) > get_datetime(reviewed_on):
			return first.strftime("%B")
	return None


def _hr_in_scope(employee, leave_out):
	"""Enabled HR Manager and HR User logins for whom this employee is in scope, minus `leave_out`."""
	users = frappe.get_all("Has Role", filters={"role": ("in", ["HR Manager", "HR User"]), "parenttype": "User"},
	                       pluck="parent")
	enabled = frappe.get_all("User", filters={"name": ("in", list(set(users)) or [""]), "enabled": 1}, pluck="name")
	return [u for u in sorted(enabled) if u not in leave_out and access.employee_in_scope(employee, u)]


@frappe.whitelist(methods=["POST"])
def ask_hr(name, text):
	"""The employee sends HR one private question about a request a manager filed for them. Changes no
	state: the request, its dates and every Attendance row stay as they are. The words go to HR only, as a
	ToDo for each HR user in scope (Surbhi, 4 Dec: option B), never onto the request, so the filing manager
	cannot read them through the form, REST or the timeline. One question per request."""
	import alvoraa_portal.attendance_correction as ac
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	me = ac._me()
	text = (text or "").strip() if isinstance(text, str) else ""
	doc = frappe.get_doc(REQUEST, name)
	if doc.employee != me.name:
		access.refuse(_("That request is not about you."), "SEC-4", "punch_fix.ask_hr", REQUEST, name)
	row = frappe._dict(doc.as_dict())
	if doc.owner == frappe.session.user or held_day._filed_by_hr(doc.owner, frappe.session.user) or is_punch_fix(row):
		access.refuse(_("You cannot send HR a message about this request here."), "SEC-4", "punch_fix.ask_hr",
		              REQUEST, name)
	if doc.docstatus == 2 or doc.get("alvoraa_review_status") in ("Declined", "Withdrawn"):
		frappe.throw(_("This request is closed, so there is nothing to ask about."))
	if _query_todos([name]):
		frappe.throw(_("You have already sent HR a message about this request."))
	if not text:
		frappe.throw(_("Write what is not right, so HR can look into it."))
	if len(text) > QUERY_MAX:
		frappe.throw(_("Keep it to {0} characters.").format(QUERY_MAX))

	recipients = _hr_in_scope(me.name, {doc.owner, frappe.session.user})
	if not recipients:
		# Nobody would get it. Say so now, in words, and write nothing: a "Sent" the office never received
		# is worse than no button (review M2).
		frappe.throw(_("Nobody in HR can receive this message here. Please tell HR in person. "
		               "Your day stays as it is."))
	manager = frappe.db.get_value("User", doc.owner, "full_name") or doc.owner
	body = frappe.utils.escape_html(text).replace("\n", "<br>")
	for user in recipients:
		frappe.get_doc({
			"doctype": "ToDo", "allocated_to": user, "assigned_by": frappe.session.user,
			"description": name + " " + _("Query from {0}, {1}").format(me.employee_name, formatdate(nowdate(), "d MMM yyyy"))
			+ "<br>" + _("About: {0}, {1} to {2} (filed by {3})").format(
				doc.reason, formatdate(doc.from_date, "d MMM yyyy"), formatdate(doc.to_date, "d MMM yyyy"), manager)
			+ "<br>" + body}).insert()
		# The bell names the people and the request, never the words.
		enqueue_create_notification(user, {
			"type": "Alert", "document_type": REQUEST, "document_name": name, "from_user": frappe.session.user,
			"subject": _("{0} sent HR a query about a request filed by {1}.").format(me.employee_name, manager)})
	access.security_logger().warning("punch_fix ask_hr request=%s employee=%s", name, me.name)
	return {"ok": True}


@frappe.whitelist()
def before_payroll(month=None):
	"""HR's list before payroll: the unconfirmed changes of the month, for the employees this caller looks
	after (company and branch, fail closed). Not a screen of its own: a card on the HR page."""
	import alvoraa_portal.attendance_correction as ac

	if not HR_ROLES & set(frappe.get_roles()):
		access.refuse(_("Only HR sees this list."), "SEC-3", "punch_fix.before_payroll", REQUEST, None)
	first = get_first_day(month or nowdate())
	conditions = ac._scope_conditions()
	scoped = frappe.get_all("Employee", filters=conditions, pluck="name", limit_page_length=0) \
		if conditions is not None else None
	rows = unconfirmed_changes(scoped, first, get_last_day(first), limit=100)
	# An approved change the employee sent their own time against: HR approves that request instead (its
	# approval reverses this one), so there is no Undo to press.
	instead = {x.alvoraa_replaces: x for x in frappe.get_all(
		REQUEST, filters={"alvoraa_replaces": ("in", [r["name"] for r in rows] or [""]), "docstatus": 0,
		                 "alvoraa_review_status": "Waiting"},
		fields=["name", "alvoraa_replaces", "alvoraa_missing_time"])}
	for r in rows:
		r["can_withdraw"] = not r["approved"]  # D-2: only a change still pending can be withdrawn
		rep = instead.get(r["name"])
		r["instead"] = {"name": rep.name, "time": _hhmm_t(rep.alvoraa_missing_time)} if rep and rep.alvoraa_missing_time else None
		r["can_undo"] = bool(r["approved"] and r["disputed"] and not r["instead"])  # Undo only on a disputed approved change
	return {"month": str(first), "rows": rows, "manager_waiting": _manager_waiting(scoped, first)}


def _manager_waiting(scoped, first):
	"""AC-121: how many requests a manager filed are still waiting for HR, for days in this calendar
	month, among the people this caller looks after. A count only: nothing here blocks a salary slip.
	"Filed by a manager" is the test `_filed_by_hr` already uses, asked once per distinct filer."""
	if scoped is not None and not scoped:
		return 0
	filters = {"docstatus": 0, "alvoraa_review_status": ("not in", ["Declined", "Withdrawn"]),
	           "from_date": ("<=", get_last_day(first)), "to_date": (">=", first)}
	if scoped is not None:
		filters["employee"] = ("in", scoped)
	rows = frappe.get_all(REQUEST, filters=filters, fields=["employee", "owner"], limit_page_length=0)
	logins = {e.name: e.user_id for e in frappe.get_all(
		"Employee", filters={"name": ("in", list({r.employee for r in rows}) or [""])},
		fields=["name", "user_id"], limit_page_length=0)}
	by_filer = {}
	count = 0
	for r in rows:
		key = (r.owner, logins.get(r.employee))
		if key[0] == key[1]:
			continue          # the employee's own request
		if key not in by_filer:
			by_filer[key] = not held_day._filed_by_hr(*key)
		count += by_filer[key]
	return count


@frappe.whitelist(methods=["POST"])
def withdraw_filed(name):
	"""HR takes back a change that was filed for an employee and is still pending (V5 D-2). It becomes
	Withdrawn, so it no longer blocks the slip. An approved change cannot be withdrawn."""
	doc = frappe.get_doc(REQUEST, name, for_update=True)
	if not HR_ROLES & set(frappe.get_roles()) or not access.employee_in_scope(doc.employee):
		access.refuse(_("That request is outside the people you look after."), "SEC-17", "punch_fix.withdraw_filed",
		              REQUEST, name)
	access.refuse_own_decision(doc.employee, REQUEST, name, "punch_fix.withdraw_filed")
	if doc.docstatus != 0 or doc.get("alvoraa_review_status") != "Waiting" or not cint(doc.get("alvoraa_needs_confirm")):
		frappe.throw(_("Only a change that is still waiting for HR can be withdrawn."))
	doc.db_set({"alvoraa_review_status": "Withdrawn", "alvoraa_reviewed_by": frappe.session.user,
	            "alvoraa_reviewed_on": now_datetime()})
	access.security_logger().warning("punch_fix withdrawn request=%s user=%s", name, frappe.session.user)
	return {"name": name}


def _reverse(orig, user):
	"""Take an approved change back through the same marks, deleting nothing: a set-aside punch counts again;
	a punch the change added is marked not counted, with its aside link pointing at this request (the undo
	record). Order matters: the restore comes first, because both use the same link."""
	frappe.flags.in_punch_fix_apply = True
	try:
		for name in frappe.get_all(CHECKIN, filters={ASIDE: orig.name}, pluck="name"):
			punch = frappe.get_doc(CHECKIN, name)
			punch.update({ASIDE: None, ASIDE_BY: None, ASIDE_ON: None, "skip_auto_attendance": 0})
			punch.save()
		for name in frappe.get_all(CHECKIN, filters={ADDED: orig.name}, pluck="name"):
			punch = frappe.get_doc(CHECKIN, name)
			punch.update({ASIDE: orig.name, ASIDE_BY: user, ASIDE_ON: now_datetime(), "skip_auto_attendance": 1})
			punch.save()
	finally:
		frappe.flags.in_punch_fix_apply = False


@frappe.whitelist(methods=["POST"])
def undo_change(name, reason):
	"""HR undoes an approved change the employee disputed (Surbhi, 21 Nov). A reason is required. The day is
	judged again from the real punches by the same `outcome` approval uses, the draft slip is refreshed as
	usual, who, when and why are kept on the request, and the change no longer holds the salary slip. HR in
	scope, never on their own day, POST only; nothing is deleted. If the employee sent their own time, HR
	approves that request instead (it reverses this one)."""
	if not (reason or "").strip():
		frappe.throw(_("Say why you are undoing this change."))
	doc = frappe.get_doc(REQUEST, name, for_update=True)
	if not HR_ROLES & set(frappe.get_roles()) or not access.employee_in_scope(doc.employee):
		access.refuse(_("That request is outside the people you look after."), "SEC-17", "punch_fix.undo_change", REQUEST, name)
	access.refuse_own_decision(doc.employee, REQUEST, name, "punch_fix.undo_change")
	if doc.docstatus != 1 or not is_punch_fix(doc) or not doc.get("alvoraa_disputed_on") or doc.get("alvoraa_undone_on"):
		frappe.throw(_("Only an approved change that the employee disputed can be undone, and only once."))
	code = day_state(doc.employee, doc.from_date)
	if code and code != "noshift":
		frappe.throw(blocked_sentence(code, doc.employee, doc.from_date))
	row = day_row(doc.employee, doc.from_date, for_update=True)
	if not row or not row.shift:
		frappe.throw(blocked_sentence("unmarked" if not row else "noshift", doc.employee, doc.from_date))
	user = frappe.session.user
	_reverse(doc, user)
	actual = outcome(row)
	_write_day(row, (actual["status"], actual["hours"], actual["late"], actual["early"],
	                 actual["in_time"], actual["out_time"]))
	_engine_must_agree(row, actual)
	if actual["status"] == held_day.HELD:  # the day is open again: the old "HR decision" no longer stands
		frappe.db.set_value(ATTENDANCE, row.name, {"alvoraa_release_how": None, "alvoraa_release_by": None,
		                                          "alvoraa_release_on": None}, update_modified=False)
	doc.db_set({"alvoraa_undone_by": user, "alvoraa_undone_on": now_datetime(),
	            "alvoraa_undone_reason": reason.strip()}, update_modified=False)
	frappe.flags.held_slip = held_day.refresh_draft_slip(doc.employee, row.attendance_date)
	access.security_logger().warning("punch_fix undone request=%s attendance=%s user=%s outcome=%s",
	                                     name, row.name, user, actual["status"])
	return {"name": name, "status": actual["status"]}


def record_register_signature(requests, notice):
	"""The seam with slice 088 (088 spec section 8.5): these changed days were on a page the
	employee signed, so the confirm they were waiting for has happened on paper.

	**It writes and it does not decide.** Who may record, whether the page is the latest one,
	whether the recorder is the filer, whether the content still matches what was printed -
	every one of those is `register_notice.record`'s to answer, and it answers them before it
	calls this. The reason for the split is the one the slice exists for: the decision needs
	the notice, the photo and HR's scope, none of which belong in this module.

	No commit. The caller owns the transaction, so a photo that fails to save takes the
	signature with it rather than leaving a change marked signed with no evidence behind it.

	It is deliberately quiet about a request it cannot mark: a request that has since been
	confirmed in the app, withdrawn or undone is simply left alone. The page the employee
	signed was true when it was printed; a change that has moved on since is `register_notice`'s
	"changed after printing" state, not an error to throw in HR's face mid-save."""
	if not signed_column_ready():
		frappe.throw(_("This site has not been updated for the signed register yet."))
	if not notice or not frappe.db.exists("Alvoraa Register Notice", notice):
		frappe.throw(_("That notice does not exist."))
	marked = []
	for name in (requests or []):
		row = frappe.db.get_value(REQUEST, name,
		                          ["name", "docstatus", "alvoraa_confirmed_on", "alvoraa_undone_on",
		                           "alvoraa_review_status", SIGNED_NOTICE], as_dict=True)
		if not row or row.docstatus == 2 or row.get(SIGNED_NOTICE) \
				or row.alvoraa_confirmed_on or row.alvoraa_undone_on \
				or row.alvoraa_review_status in ("Declined", "Withdrawn"):
			continue
		frappe.db.set_value(REQUEST, name, SIGNED_NOTICE, notice, update_modified=False)
		marked.append(name)
	if marked:
		access.security_logger().info(
			"punch_fix register signature notice=%s requests=%s user=%s",
			notice, ",".join(marked), frappe.session.user)
	return marked


@frappe.whitelist(methods=["POST"])
def confirm(name, ok, reason=None, time=None, time2=None):
	"""The employee answers a request somebody filed for them: Confirm (ok=1) or Not right (ok=0).

	Approval never waits for this (V5): it can come before or after HR decides. Confirm is for an HR-filed
	or a cut change (`alvoraa_needs_confirm`); a manager's addition needs none, but the employee can still
	say Not right. Not right needs a reason, and a time when one was sent:
	- still pending: the filed request is declined and, with a time, the employee's OWN request goes in
	  its place (`alvoraa_replaces`), in the same transaction;
	- already approved (D-1): the day stays as approved. With a time it is a NEW request; with no time, or
	  for a cut, it is a dispute: the reason goes to HR.
	Own request only; who and when are recorded on the request."""
	import alvoraa_portal.attendance_correction as ac

	me = ac._me()
	doc = frappe.get_doc(REQUEST, name, for_update=True)
	if doc.employee != me.name:
		access.refuse(_("That request is not about you."), "SEC-4", "punch_fix.confirm", REQUEST, name)
	approved = doc.docstatus == 1
	if doc.owner == frappe.session.user or doc.docstatus == 2 or doc.get("alvoraa_review_status") in ("Declined", "Withdrawn") \
			or (doc.docstatus == 0 and doc.get("alvoraa_review_status") != "Waiting"):
		frappe.throw(_("There is nothing to confirm on this request."))
	user, now = frappe.session.user, now_datetime()
	if cint(ok):
		if not cint(doc.get("alvoraa_needs_confirm")):
			frappe.throw(_("There is nothing to confirm on this request."))
		if doc.get("alvoraa_confirmed_on"):
			frappe.throw(_("You have already confirmed this one."))
		doc.db_set({"alvoraa_confirmed_by": user, "alvoraa_confirmed_on": now}, update_modified=not approved)
		access.security_logger().warning("punch_fix confirm request=%s employee=%s user=%s answer=confirmed",
		                                     name, me.name, user)
		return ac._shape(frappe.get_doc(REQUEST, name).as_dict())
	if not (reason or "").strip():
		frappe.throw(_("Say what is not right, so HR knows what to fix."))
	filed_time = _hhmm_t(doc.alvoraa_missing_time) if held_day._has_time(doc) else None
	# ALV-770 (owner, 23 Dec): HR entered both times for a no-scan day, so the employee gives both corrected times.
	filed_two = _hhmm_t(doc.get(SECOND)) if filed_time and doc.get(SECOND) else None
	if filed_time and not (time or "").strip() and not (filed_two and (time2 or "").strip()):
		frappe.throw(_("Enter the time first."))
	if filed_two and not ((time or "").strip() and (time2 or "").strip()):
		frappe.throw(_("HR sent two times, so your own change needs two times: when you came in and when you left. "
		               "Enter both."))
	frappe.db.savepoint("pf_not_right")
	replacement = disputed = None
	try:
		if approved:
			if filed_time:
				replacement = _replacement(doc, me, reason, [time, time2] if filed_two else [time], [filed_time, filed_two] if filed_two else [filed_time])
			else:
				doc.db_set({"alvoraa_disputed_by": user, "alvoraa_disputed_on": now,
				            "alvoraa_dispute_reason": reason.strip()}, update_modified=False)
				disputed = True
		else:
			# Declined first: the one-open-request rule then lets the replacement in.
			doc.db_set({"alvoraa_review_status": "Declined", "alvoraa_review_note": reason.strip(),
			            "alvoraa_reviewed_by": user, "alvoraa_reviewed_on": now})
			replacement = _replacement(doc, me, reason, [time, time2] if filed_two else [time], [filed_time, filed_two] if filed_two else [filed_time]) if filed_time else None
	except Exception:
		frappe.db.rollback(save_point="pf_not_right")
		raise
	access.security_logger().warning("punch_fix confirm request=%s employee=%s user=%s answer=not right replacement=%s disputed=%s",
	                                     name, me.name, user, replacement, bool(disputed))
	out = ac._shape(frappe.get_doc(REQUEST, name).as_dict())
	out["replacement"], out["disputed"] = replacement, bool(disputed)
	return out


def _hhmm_t(value):
	return frappe.utils.get_time(value).strftime("%H:%M")


def _replacement(filed, me, reason, given, sent):
	"""The employee's own request for the time, or the two times, they say are right. The same checks as `send`
	(the request's own `validate` runs them: day, window, repeat within 2 minutes, kind), plus: not the time
	or times that were sent."""
	try:
		whens = [frappe.utils.get_time(t).strftime("%H:%M:%S") for t in given]
	except Exception:
		frappe.throw(_("That time was not understood. Enter it like 18:30."))
	if sorted(w[:5] for w in whens) == sorted(sent):
		frappe.throw(_("That is the time that was sent. If it is right, go back and press Confirm.") if len(sent) == 1
		             else _("Those are the times that were sent. If they are right, go back and press Confirm."))
	log_type, _label, _when = derive_many(me.name, filed.from_date, whens, _added_by(filed.name))[0]
	new = frappe.get_doc({
		"doctype": REQUEST, "employee": me.name, "employee_name": me.employee_name, "company": me.company,
		"from_date": filed.from_date, "to_date": filed.from_date,
		"reason": "Forgot to Punch Out" if log_type == "OUT" else "Forgot to Punch In",
		"explanation": (reason or "").strip() or None, "alvoraa_missing_time": whens[0],
		"alvoraa_review_status": "Waiting"})
	if len(whens) == 2:
		new.set(SECOND, whens[1])
	frappe.flags.punch_fix_replaces = filed.name
	try:
		new.insert()  # as the employee, no permission bypass
	finally:
		frappe.flags.punch_fix_replaces = None
	return new.name


def refuse_cancel(doc, method=None):
	"""An approved fix is never cancelled: cancelling would not take the punch back."""
	# before_cancel only runs on a submitted request, and by then docstatus already reads 2.
	if is_punch_fix(doc):
		frappe.throw(_("Raise a new request to change this day."))


def apply(doc, method=None):
	"""Attendance Request on_submit, the ONE writer of the day for a punch fix. Any
	error raised here undoes the whole approval, punches and all."""
	if not is_punch_fix(doc):
		return
	row = day_row(doc.employee, doc.from_date, for_update=True)
	if not row or not row.shift:
		frappe.throw(blocked_sentence("unmarked" if not row else "noshift", doc.employee, doc.from_date))
	user = frappe.session.user
	before = _snapshot(row)
	was_held = row.status == held_day.HELD
	# The employee's own request that replaces an approved change: approving it puts that change back first
	# (the same marks as "Undo this change"), so the day does not carry both times.
	orig = frappe.get_doc(REQUEST, doc.alvoraa_replaces) if doc.get("alvoraa_replaces") else None
	if orig and orig.docstatus == 1 and not orig.get("alvoraa_undone_on") and is_punch_fix(orig):
		_reverse(orig, user)
		orig.db_set({"alvoraa_undone_by": user, "alvoraa_undone_on": now_datetime(),
		             "alvoraa_undone_reason": _("Replaced by the employee's own request {0}.").format(doc.name)},
		            update_modified=False)
	ticked = _check_aside(doc)
	add = None
	if held_day._has_time(doc):
		types = derive_many(doc.employee, doc.from_date, times_of(doc), ticked, row.shift)
		_check_not_a_repeat(doc, [t[2] for t in types], ticked)
		add = [(t[2], t[0]) for t in types]
	expected = outcome(row, add, ticked)

	frappe.flags.in_punch_fix_apply = True
	try:
		# Set aside FIRST: the repeat-scan hook looks back from a new punch at the punches
		# that are still kept, and a ticked one next to the added time must not be one.
		for name in ticked:
			punch = frappe.get_doc(CHECKIN, name)
			punch.update({ASIDE: doc.name, ASIDE_BY: user, ASIDE_ON: now_datetime(), "skip_auto_attendance": 1})
			punch.save()
		# Both added times or neither (SEC-10): one savepoint, undone if any insert is refused.
		frappe.db.savepoint("pf_apply_add")
		try:
			for when, log_type in (add or []):
				punch = frappe.get_doc({"doctype": CHECKIN, "employee": doc.employee, "time": when,
				                        "log_type": log_type, ADDED: doc.name, "skip_auto_attendance": 0})
				punch.insert()
				punch.reload()
				if get_datetime(punch.time) != when:
					frappe.throw(_("The time could not be stored as typed. Ask a System Manager to check your "
					               "rights on punches."))
				if not punch.shift:
					frappe.throw(_("{0} is outside the shift's punch window. Check the time.").format(say_time(when)))
				if punch.skip_auto_attendance:
					frappe.throw(_("A punch within {0} minutes of another is not counted. Check the time.").format(
						DUPLICATE_PUNCH_MINUTES))
				# Linked after insert (stock sets the shift only while there is no link) and in the
				# same transaction, so Frappe's marking job can never take it for an unmarked punch.
				frappe.db.set_value(CHECKIN, punch.name, "attendance", row.name)
		except Exception:
			frappe.db.rollback(save_point="pf_apply_add")
			raise
	finally:
		frappe.flags.in_punch_fix_apply = False

	# Read back from the real punches. A punch after midnight is on this day through its
	# `shift_start` (ALV-402), the same rule the engine, the card and `worked_out` use.
	actual = outcome(row)
	if any(actual[k] != expected[k] for k in ("status", "hours", "late", "early", "count")):
		frappe.throw(_("The day did not come out as the review card showed, so nothing was changed. "
		               "Open the card again."))
	status = final_status(doc.reason, actual["status"])
	result = (status, actual["hours"], actual["late"], actual["early"],
	          actual["in_time"], actual["out_time"])
	if was_held:
		held_day._write_release(row.name, row, result, "HR decision" if actual["status"] != held_day.HELD
		                        else None, user if actual["status"] != held_day.HELD else None)
	else:
		_write_day(row, result)
	frappe.db.set_value(ATTENDANCE, row.name, "attendance_request", doc.name)
	_engine_must_agree(row, actual)
	after = frappe._dict(row, status=status, working_hours=actual["hours"],
	                     late_entry=actual["late"], early_exit=actual["early"])
	doc.db_set({"alvoraa_fix_before": before, "alvoraa_fix_after": _snapshot(after)}, update_modified=False)
	frappe.flags.held_slip = held_day.refresh_draft_slip(doc.employee, row.attendance_date)
	access.security_logger().warning(
		"punch_fix approved request=%s attendance=%s approver=%s outcome=%s", doc.name, row.name, user,
		status)


def _write_day(row, outcome_tuple):
	status, hours, late, early, in_time, out_time = outcome_tuple
	frappe.db.set_value(ATTENDANCE, row.name, {
		"status": status, "working_hours": flt(hours, 3), "late_entry": cint(late),
		"early_exit": cint(early), "in_time": in_time, "out_time": out_time,
		"half_day_status": "Absent" if status == "Half Day" else None, "modify_half_day_status": 0})


def _engine_must_agree(row, actual):
	"""At a company with a pay rule set the engine decides what is paid. If it would
	still hold a day the approval just wrote as worked (or the other way round), the
	two disagree and nothing is changed (AC-54)."""
	from alvoraa_portal.payroll_rules_apply import evaluate_attendance

	verdict = evaluate_attendance(row.name)
	if verdict is not None and bool(verdict.held) != (actual["status"] == held_day.HELD):
		access.security_logger().warning("punch_fix engine disagrees attendance=%s", row.name)
		frappe.throw(_("The pay engine would still hold this day. Decline it and ask HR to look at it in "
		               "the Desk."))


# ── the marks on a punch (SEC-6) ─────────────────────────────────────────────

def guard_marks(doc, method=None):
	"""Employee Checkin validate and on_trash: the four marks are written by an
	approval and by nothing else, and a marked punch is never edited or deleted.
	Administrator is the one exception, and the change is logged by id."""
	if frappe.flags.get("in_punch_fix_apply") or not columns_ready():
		return
	before = None if doc.is_new() else doc.get_doc_before_save()
	was_marked = bool(before and (before.get(ADDED) or before.get(ASIDE)))
	trashing = method == "on_trash"
	moved = trashing and bool(doc.get(ADDED) or doc.get(ASIDE))
	if not trashing:
		moved = any(str(doc.get(f) or "") != str((before.get(f) if before else None) or "") for f in MARKS)
		if was_marked:
			moved = moved or any(str(doc.get(f) or "") != str(before.get(f) or "")
			                     for f in ("employee", "log_type", "skip_auto_attendance")) \
				or get_datetime(doc.time) != get_datetime(before.time)
	if not moved:
		return
	if frappe.session.user == "Administrator":
		access.security_logger().warning("punch_fix marked punch changed by Administrator checkin=%s", doc.name)
		return
	access.refuse(_("This punch was added or set aside by an approved fix, so it cannot be changed or "
	                "deleted. Raise a new request to change the day."), "SEC-6",
	              "Employee Checkin " + (method or "validate"), CHECKIN, doc.name)
