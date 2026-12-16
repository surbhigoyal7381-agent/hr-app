"""Goal check-ins (ALV-662, ALV-663 and the check-in slice): a person tells their manager how every open goal is
going, the manager answers once, and nobody is chased.

What this module owns, in one place:
  * the rule for who may read a person's check-ins (`who_may_read`), used by every reader
  * the rule for who is due (`due_people`), used by the job, the Home card, the form and the HR page
  * the whitelisted endpoints (the DocType is closed to Desk and REST for everyone below Administrator, ALV-663)
  * the daily job: a bell on the due day, one nudge after 7 days, one notice to HR about people with no manager
  * the Company guard for the rhythm

A check-in writes NOTHING to the goal. It never changes `Individual Goal.progress_pct` or `.trajectory`, so it
cannot reach an appraisal score or the daily at-risk email (her decisions of 13 Dec 2026, D-A and OPS-15).

Words of a note or a reply are never written to a bell, a log line, an error or a job argument (PRIV-3).
"""

import hashlib
import json
import logging
import re

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, date_diff, get_first_day, getdate, now_datetime, nowdate

from hrms.alvoraa_hr_core import access

DT = "Goal Check-In"
COMPANY = "Company"
LOG = "Alvoraa Photo Access Log"
LOG_SOURCE = "Check-in history"

RHYTHM = "alvoraa_checkin_rhythm"
RHYTHMS = ("Weekly", "Monthly", "Quarterly")
DEFAULT_RHYTHM = "Monthly"
HR_ROLES = ("HR Manager", "HR User")

WORDS = 500  # the most characters in a note or a reply, counted on the server
PAGE_NOTES = 50  # one page of history
PAGE_PEOPLE = 20  # one page of the waiting list and of the HR list
BELL_DAYS = 2  # a due bell goes on the due day and the two days after, never later (D-F)
NUDGE_DAYS = 7
COMMIT_EVERY = 100
JOB = "alvoraa_portal.goal_checkins.run_company"

# Bells. `document_type` is this DocType and `document_name` is a fixed marker, never a record name, so the bell
# feed (notices.py) can tell our rows from anything else. The link is built here from constants.
MARK_DUE = "checkin-due::"
MARK_SENT = "checkin-sent"
MARK_NUDGE = "checkin-nudge::"
MARK_NOMANAGER = "checkin-nomanager::"
LINKS = {
	MARK_DUE: "/hrms-employee?checkin=form",
	MARK_SENT: "/hrms-employee?checkin=waiting",
	MARK_NUDGE: "/hrms-employee?checkin=waiting",
	MARK_NOMANAGER: "/hrms-employee?checkin=hr",
}

FIELDS = {
	COMPANY: [
		{
			"fieldname": "alvoraa_checkin_section",
			"fieldtype": "Section Break",
			"label": "Goal Check-Ins",
			"insert_after": "default_holiday_list",
			"collapsible": 1,
		},
		{
			"fieldname": RHYTHM,
			"fieldtype": "Select",
			"options": "\nWeekly\nMonthly\nQuarterly",
			"default": DEFAULT_RHYTHM,
			"label": "Goal Check-In Rhythm",
			"insert_after": "alvoraa_checkin_section",
			"description": "How often each person is asked to check in on their goals. Blank means Monthly.",
		},
	],
}


# ── install ──────────────────────────────────────────────────────────────────


def after_migrate():
	"""The Company field. Wired to after_migrate AND after_install: a site built with `bench install-app` never
	runs a migrate (the same reason `held_day.after_migrate` is listed twice)."""
	if not frappe.db.exists("DocType", COMPANY):
		return False
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(FIELDS)
	return True


def _log():
	"""The job's own logger, turned up to INFO so its one line is written (Frappe starts loggers at ERROR here)."""
	logger = frappe.logger("goal_checkins", allow_site=True)
	if logger.getEffectiveLevel() > logging.INFO:
		logger.setLevel(logging.INFO)
	return logger


# ── dates ────────────────────────────────────────────────────────────────────


def rhythm_of(company):
	"""The company's rhythm, read from the database every time (no cache to go stale). Blank is Monthly."""
	try:
		value = frappe.db.get_value(COMPANY, company, RHYTHM)
	except Exception:
		return DEFAULT_RHYTHM
	return value if value in RHYTHMS else DEFAULT_RHYTHM


def period_start(rhythm, today=None):
	"""The first day of the period `today` is in: Monday, the 1st, or 1 Jan / 1 Apr / 1 Jul / 1 Oct."""
	today = getdate(today or nowdate())
	if rhythm == "Weekly":
		return add_days(today, -today.weekday())
	if rhythm == "Quarterly":
		return getdate("%d-%02d-01" % (today.year, ((today.month - 1) // 3) * 3 + 1))
	return get_first_day(today)


def next_due(rhythm, today=None):
	start = period_start(rhythm, today)
	if rhythm == "Weekly":
		return add_days(start, 7)
	return add_months(start, 3 if rhythm == "Quarterly" else 1)


def period_label(rhythm, start):
	"""The period in the person's words: 'December', 'week of 14 Dec', 'October to December'."""
	start = getdate(start)
	if rhythm == "Weekly":
		return _("week of {0}").format(start.strftime("%d %b").lstrip("0"))
	if rhythm == "Quarterly":
		return _("{0} to {1}").format(start.strftime("%B"), add_months(start, 2).strftime("%B"))
	return start.strftime("%B")


# ── who is asking ────────────────────────────────────────────────────────────


def feature_on():
	"""Goals is an Enterprise-plan feature. A tenant without it gets nothing from this module (AC-83)."""
	from alvoraa_portal.subscription import has_feature

	return bool(has_feature("goals"))


def _gate(endpoint):
	"""Signed in, goals on. The caller's Active Employee, or a plain refusal."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	if not feature_on():
		access.refuse(_("Goal check-ins are not part of your organisation's plan."), "SEC-6", endpoint)
	me = frappe.db.get_value(
		"Employee",
		{"user_id": frappe.session.user, "status": "Active"},
		["name", "employee_name", "company", "reports_to"],
		as_dict=True,
	)
	if not me:
		access.refuse(
			_("Only an active employee can do this. Ask HR if you think your record is wrong."),
			"SEC-3",
			endpoint,
		)
	return me


def usable_manager(employee):
	"""{name, employee_name, user_id} of the person's manager, or None. Usable = set, Active, has a login, and not the
	person themselves. One lookup; the live `reports_to` is the only source (no chain, no stand-in)."""
	reports_to = frappe.db.get_value("Employee", employee, "reports_to")
	if not reports_to or reports_to == employee:
		return None
	m = frappe.db.get_value(
		"Employee", reports_to, ["name", "employee_name", "user_id", "status"], as_dict=True
	)
	if m and m.status == "Active" and m.user_id:
		return m
	return None


def _is_cxo(user, roles=None):
	"""System Manager or Administrator: the people `access` treats as 'every company'."""
	return user == "Administrator" or "System Manager" in (
		roles if roles is not None else set(frappe.get_roles(user))
	)


def hr_companies(user=None):
	"""The companies this user reads check-ins for as HR (M-1, decided by Surbhi, option a).

	An ordinary HR Manager or HR User: `access.permitted_companies`, unchanged. A System Manager or Administrator:
	ONLY the companies in their own Company User Permissions, never 'every company'. With none, nothing. This is kept
	here and not in `access`, whose answer other modules rely on."""
	user = user or frappe.session.user
	if not _is_cxo(user):
		return access.permitted_companies(user)
	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	return sorted({d.get("doc") for d in get_user_permissions(user).get("Company", []) if d.get("doc")})


def _in_hr_scope(subject, user):
	"""Is this person inside the user's HR scope for check-ins? Fails closed."""
	if not _is_cxo(user):
		return access.employee_in_scope(subject, user)
	branches = access.permitted_branches(user)
	filters = {"name": subject, "company": ["in", hr_companies(user) or [""]]}
	if branches:
		filters["branch"] = ["in", branches]
	return bool(frappe.db.exists("Employee", filters))


def who_may_read(subject, user=None):
	"""'self', 'manager', 'hr' or None: the ONE rule for reading a person's check-ins (SEC-2).

	self     the caller's own Active Employee is the subject
	manager  the subject's CURRENT `reports_to` is the caller's Active Employee, the subject is Active and is
	         not the caller. No chain, no skip-level, no stand-in.
	hr       the caller holds HR Manager or HR User AND the subject is in their company and branch scope.
	         The ROLE comes first: a System Manager with no HR role reads nothing. A System Manager or Administrator
	         with an HR role is held to their Company User Permissions (M-1), not to 'every company'.
	"""
	user = user or frappe.session.user
	if not user or user == "Guest" or not subject:
		return None
	subj = frappe.db.get_value("Employee", subject, ["name", "status", "reports_to"], as_dict=True)
	if not subj:
		return None
	me = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
	if me and subj.status == "Active":
		if me == subj.name:
			return "self"
		if subj.reports_to == me:
			return "manager"
	if set(HR_ROLES) & set(frappe.get_roles(user)) and _in_hr_scope(subject, user):
		return "hr"
	return None


def _leavers(users):
	"""Of these users, the ones who have Employee records and no Active one: people who have left. ERPNext keeps a
	leaver's login on and adds a Company permission for it, so only this check keeps them out (S-3 means 'no record at all')."""
	rows = frappe.get_all(
		"Employee",
		filters={"user_id": ["in", list(users) or [""]]},
		fields=["user_id", "status"],
		as_list=True,
	)
	return {u for u, _s in rows} - {u for u, st in rows if st == "Active"}


def _refuse_leaver(endpoint, rule):
	if frappe.session.user in _leavers([frappe.session.user]):
		access.refuse(
			_("Only an active employee can do this. Ask HR if you think your record is wrong."),
			rule,
			endpoint,
		)


def _hr_gate(endpoint):
	"""HR Manager or HR User (or Administrator), with companies. A System Manager alone is refused, and so is a
	leaver: HR with no Employee record at all is allowed, HR whose Employee record is not Active is not."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	if not feature_on():
		access.refuse(_("Goal check-ins are not part of your organisation's plan."), "SEC-6", endpoint)
	if not set(HR_ROLES) & set(frappe.get_roles()):
		access.refuse(_("Only HR can open this page."), "SEC-2", endpoint)
	_refuse_leaver(endpoint, "SEC-2")
	companies = hr_companies()
	if not companies:
		access.refuse(
			_("No company is set for you in HR. Ask an administrator to set one."), "SEC-2", endpoint
		)
	return companies


# ── who is due (one function for the job, Home, the form and HR) ─────────────


def open_goals(employee):
	"""The person's open goals: submitted, Active, in the company's current cycle (a goal with no cycle is kept)."""
	from alvoraa_portal import goals_api

	goals = frappe.get_all(
		"Individual Goal",
		filters={"employee": employee, "docstatus": 1, "status": "Active"},
		fields=["name", "goal_name", "kra", "appraisal_cycle", "employee"],
		order_by="creation asc",
		limit_page_length=0,
	)
	return goals_api.in_cycle(goals, goals_api.cycle_by_employee([employee]))


def _people_query(company, start, select, unchecked_only, branches=None, tail=""):
	"""Active people of one company with a login and at least one open goal, optionally only those with no check-in
	since `start`. One statement whatever the headcount; the scope stays in the database."""
	from alvoraa_portal import goals_api

	cycle = goals_api.current_cycle_name(company)
	args = {"company": company, "start": start}
	where = ""
	if cycle:
		where += " and ifnull(g.appraisal_cycle, '') in ('', %(cycle)s)"
		args["cycle"] = cycle
	if branches is not None:
		where += " and e.branch in %(branches)s"
		args["branches"] = tuple(branches) or ("",)
	if unchecked_only:
		where += (
			" and not exists (select 1 from `tabGoal Check-In` c where c.employee = e.name"
			" and c.checkin_date >= %(start)s)"
		)
	sql = (
		"select " + select + " from `tabEmployee` e join `tabIndividual Goal` g on g.employee = e.name"
		" where e.company = %(company)s and e.status = 'Active' and ifnull(e.user_id, '') != ''"
		" and g.docstatus = 1 and g.status = 'Active'" + where + tail
	)
	return sql, args


def due_people(company, start, branches=None):
	sql, args = _people_query(
		company, start, "distinct e.name, e.employee_name, e.user_id, e.reports_to, e.branch", True, branches
	)
	return frappe.db.sql(sql, args, as_dict=True)


def count_people(company, start, unchecked_only, branches=None):
	sql, args = _people_query(company, start, "count(distinct e.name)", unchecked_only, branches)
	return cint(frappe.db.sql(sql, args)[0][0])


# ── the form and the send ────────────────────────────────────────────────────


def _names_of_users(users):
	users = [u for u in set(users) if u]
	if not users:
		return {}
	return dict(
		frappe.get_all(
			"Employee", filters={"user_id": ["in", users]}, fields=["user_id", "employee_name"], as_list=True
		)
	)


def _pct(alias):
	"""The % column as the person wrote it. A row from before the columns has no outlook, and its stored 0 is only the
	column's default (the column cannot hold NULL), so it reads as no value (AC-2). Every row sent through
	send_checkin carries an outlook."""
	return f"if(ifnull({alias}.trajectory, '') = '', null, {alias}.completion_pct)"


def _last_per_goal(employee):
	"""The latest row for each goal of this person, with its reply. One statement."""
	rows = frappe.db.sql(
		"select c.goal, c.checkin_date, "
		+ _pct("c")
		+ " completion_pct, c.trajectory, c.note, c.reply_text, c.reply_seen,"
		" c.replied_by, c.replied_on from `tabGoal Check-In` c join (select goal, max(creation) mc"
		" from `tabGoal Check-In` where employee = %(e)s group by goal) m on m.goal = c.goal and m.mc = c.creation"
		" where c.employee = %(e)s",
		{"e": employee},
		as_dict=True,
	)
	names = _names_of_users(r.replied_by for r in rows)
	out = {}
	for r in rows:
		out[r.goal] = {
			"date": str(r.checkin_date or ""),
			"pct": r.completion_pct,
			"trajectory": r.trajectory or "",
			"note": r.note or "",
			"reply_text": r.reply_text or "",
			"seen": cint(r.reply_seen),
			"replied_by": names.get(r.replied_by) or "",
			"replied_on": str(r.replied_on or ""),
		}
	return out


@frappe.whitelist()
def get_checkin_form():
	"""Everything the form needs, in two or three statements: the open goals with 'last time', the manager's name,
	and whether the person is due."""
	me = _gate("goal_checkins.get_checkin_form")
	rhythm = rhythm_of(me.company)
	start = period_start(rhythm)
	goals = open_goals(me.name)
	last = _last_per_goal(me.name) if goals else {}
	manager = usable_manager(me.name)
	checked_in = bool(frappe.db.exists(DT, {"employee": me.name, "checkin_date": [">=", start]}))
	return {
		"employee": me.name,
		"goals": [
			{"goal": g.name, "goal_name": g.goal_name, "kra": g.kra or "", "last": last.get(g.name)}
			for g in goals
		],
		"manager": manager.employee_name if manager else None,
		"due": bool(goals) and not checked_in,
		"checked_in": checked_in,
		"label": period_label(rhythm, start),
		"next_due": str(next_due(rhythm)),
		"rhythm": rhythm,
		"words": WORDS,
	}


def _whole(value):
	"""A whole number 0..100 or None. 40.5, 'abc', True and 101 are all None."""
	if isinstance(value, bool) or value is None:
		return None
	if isinstance(value, float):
		value = int(value) if value == int(value) else None
	elif isinstance(value, str):
		value = int(value) if re.fullmatch(r"\d{1,3}", value.strip()) else None
	elif not isinstance(value, int):
		value = None
	return value if value is not None and 0 <= value <= 100 else None


@frappe.whitelist(methods=["POST"])
def send_checkin(rows, client_key, goals_seen=None):
	"""One check-in: one row per open goal, all rows or none, safe to send twice.

	`employee`, `checkin_date` and `owner` come from the session and the server clock, never from the request.
	Problems come back as a list (nothing saved); a request that tries to write for somebody else is refused.
	"""
	me = _gate("goal_checkins.send_checkin")
	rows = frappe.parse_json(rows) if isinstance(rows, str) else rows
	seen = frappe.parse_json(goals_seen) if isinstance(goals_seen, str) else goals_seen
	if (
		not isinstance(rows, list)
		or not rows
		or not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", str(client_key or ""))
	):
		frappe.throw(_("This check-in could not be read. Open the form again and send once more."))
	if len(rows) > 50:
		frappe.throw(_("A check-in can cover at most 50 goals."))

	# Two taps with the same key cannot both insert: one person, one lock.
	frappe.db.get_value("Employee", me.name, "name", for_update=True)
	have = frappe.db.count(DT, {"employee": me.name, "client_key": client_key})
	if have:
		return {"ok": True, "saved": have, "already": True}

	open_names = {g.name for g in open_goals(me.name)}
	manager = usable_manager(me.name)
	given = {}
	for row in rows:
		goal = row.get("goal") if isinstance(row, dict) else None
		if not goal or goal in given:
			frappe.throw(_("This check-in could not be read. Open the form again and send once more."))
		owner = frappe.db.get_value("Individual Goal", goal, "employee")
		if owner != me.name:
			access.refuse(
				_("You can only check in on your own goals."),
				"SEC-3",
				"goal_checkins.send_checkin",
				"Individual Goal",
				goal,
			)
		given[goal] = row

	new_goals = [g for g in open_names if g not in given and seen is not None and g not in set(seen)]
	if new_goals:
		return {
			"ok": False,
			"changed": True,
			"problems": [],
			"message": _(
				"A goal was added since you opened this form. Open it again. What you wrote is kept."
			),
		}

	problems = []
	clean = []
	for goal in sorted(open_names):
		row = given.get(goal)
		pct = _whole((row or {}).get("completion_pct"))
		outlook = (row or {}).get("trajectory")
		note = ((row or {}).get("note") or "").strip()
		if pct is None:
			problems.append(
				{
					"goal": goal,
					"field": "completion_pct",
					"message": _("Type how far along it is, a whole number from 0 to 100."),
				}
			)
		if outlook not in ("On Track", "Needs Help"):
			problems.append(
				{"goal": goal, "field": "trajectory", "message": _("Pick On track or Needs help.")}
			)
		elif outlook == "Needs Help" and not note:
			who = manager.employee_name if manager else _("your manager")
			problems.append(
				{"goal": goal, "field": "note", "message": _("Tell {0} what help you need.").format(who)}
			)
		if len(note) > WORDS:
			problems.append(
				{
					"goal": goal,
					"field": "note",
					"message": _("A note can be at most {0} characters. This one has {1}.").format(
						WORDS, len(note)
					),
				}
			)
		clean.append((goal, pct, outlook, note))
	if problems:
		return {"ok": False, "problems": problems}
	if not clean:
		return {"ok": False, "problems": [], "message": _("You have no open goals to write on.")}

	for goal, pct, outlook, note in clean:
		frappe.get_doc(
			{
				"doctype": DT,
				"goal": goal,
				"employee": me.name,
				"checkin_date": nowdate(),
				"completion_pct": pct,
				"trajectory": outlook,
				"note": note,
				"client_key": client_key,
				"manager_at_write": manager.name if manager else None,
			}
		).insert(ignore_permissions=True)

	if manager:
		_tell(manager.user_id, _("{0} sent a check-in").format(me.employee_name), "", MARK_SENT)
	closed = sum(1 for goal in given if goal not in open_names)
	return {
		"ok": True,
		"saved": len(clean),
		"already": False,
		"skipped": closed,
		"skipped_message": _closed_message(closed),
		"manager": manager.employee_name if manager else None,
		"next_due": str(next_due(rhythm_of(me.company))),
	}


def _closed_message(n):
	"""Goals the person's form still carried that were closed or cancelled meanwhile: skipped, the rest saved (AC-91)."""
	if not n:
		return ""
	return (
		_("1 goal was closed, so it was not sent")
		if n == 1
		else _("{0} goals were closed, so they were not sent").format(n)
	)


@frappe.whitelist()
def checkin_sent(client_key):
	"""Did the send with this key reach the office? Only the caller's own sends are visible to them."""
	me = _gate("goal_checkins.checkin_sent")
	return {"saved": bool(frappe.db.exists(DT, {"employee": me.name, "client_key": str(client_key or "")}))}


# ── history ──────────────────────────────────────────────────────────────────


def _log_read(employee):
	"""One access-log row per viewer, person and day, and never any words (PRIV-1). False when it cannot be
	written: the caller then withholds the notes, so 'your opening is recorded' is never untrue."""
	user = frappe.session.user
	try:
		if frappe.db.exists(
			LOG, {"employee": employee, "viewed_by": user, "viewed_on_date": nowdate(), "source": LOG_SOURCE}
		):
			return True
		emp = frappe.db.get_value("Employee", employee, ["employee_name", "company"], as_dict=True)
		frappe.get_doc(
			{
				"doctype": LOG,
				"employee": employee,
				"employee_name": emp.employee_name,
				"company": emp.company,
				"source": LOG_SOURCE,
				"viewed_by": user,
				"viewed_at": now_datetime(),
				"viewed_on_date": nowdate(),
			}
		).insert(ignore_permissions=True)
		return True
	except Exception:
		frappe.log_error(
			title="Check-in history log", message="Could not log a check-in history read on " + str(employee)
		)
		return False


@frappe.whitelist(methods=["POST"])
def get_history(employee, goal=None, page=0):
	"""A person's check-ins, newest first, 50 notes a page. Self, the current manager, or HR in scope (logged first)."""
	if frappe.db.exists("Employee", {"user_id": frappe.session.user, "status": "Active"}):
		_gate("goal_checkins.get_history")
	else:
		_hr_gate(
			"goal_checkins.get_history"
		)  # HR with no Employee record: same gate as hr_checkins; who_may_read still checks scope
	who = who_may_read(employee)
	if not who:
		access.refuse(
			_("You cannot read this person's check-ins."), "SEC-2", "goal_checkins.get_history", DT, employee
		)
	if who == "hr" and not _log_read(employee):
		frappe.throw(
			_("We could not record your opening of this history, so it is not shown. Try again in a minute.")
		)
	page = max(cint(page), 0)
	args = {"e": employee, "lim": PAGE_NOTES + 1, "off": page * PAGE_NOTES}
	extra = ""
	if goal:
		extra = " and c.goal = %(g)s"
		args["g"] = goal
	rows = frappe.db.sql(
		"select c.name, c.goal, g.goal_name, c.checkin_date, "
		+ _pct("c")
		+ " completion_pct, c.trajectory, c.note, c.reply_owed,"
		" c.reply_text, c.reply_seen, c.replied_by, c.replied_on, c.manager_at_write, c.client_key, c.creation"
		" from `tabGoal Check-In` c left join `tabIndividual Goal` g on g.name = c.goal"
		" where c.employee = %(e)s" + extra + " order by c.creation desc limit %(lim)s offset %(off)s",
		args,
		as_dict=True,
	)
	more = len(rows) > PAGE_NOTES
	rows = rows[:PAGE_NOTES]
	repliers = _names_of_users(r.replied_by for r in rows)
	mgr_ids = {r.manager_at_write for r in rows if r.manager_at_write}
	mgr_names = (
		dict(
			frappe.get_all(
				"Employee",
				filters={"name": ["in", list(mgr_ids)]},
				fields=["name", "employee_name"],
				as_list=True,
			)
		)
		if mgr_ids
		else {}
	)
	me = frappe.session.user
	managers = {}
	for r in rows:
		if r.manager_at_write:
			m = managers.setdefault(
				r.manager_at_write,
				{
					"name": mgr_names.get(r.manager_at_write) or "",
					"first": str(r.checkin_date),
					"last": str(r.checkin_date),
				},
			)
			m["first"] = min(m["first"], str(r.checkin_date))
			m["last"] = max(m["last"], str(r.checkin_date))
	if managers:
		# The manager now, even before they have written anything here, so the marker shows the day the change is made (AC-59).
		latest = max(managers, key=lambda k: managers[k]["last"])
		now = frappe.db.get_value("Employee", employee, "reports_to")
		if now and now != employee and now != latest:
			cur = frappe.db.get_value("Employee", now, ["employee_name", "user_id"], as_dict=True)
			if cur:
				replied = [
					str(r.replied_on)[:10]
					for r in rows
					if r.replied_by and r.replied_by == cur.user_id and r.replied_on
				]
				managers[now] = {
					"name": cur.employee_name or "",
					"first": min(replied) if replied else "",
					"last": "",
				}
	return {
		"viewer": who,
		"more": more,
		"page": page,
		"managers": sorted(managers.values(), key=lambda m: m["first"] or "9999-12-31"),
		"rows": [
			{
				"name": r.name,
				"goal": r.goal,
				"goal_name": r.goal_name or "",
				"date": str(r.checkin_date or ""),
				"completion_pct": r.completion_pct,
				"trajectory": r.trajectory or "",
				"note": r.note or "",
				"reply_owed": cint(r.reply_owed),
				"reply_text": r.reply_text or "",
				"seen": cint(r.reply_seen),
				"replied_by": "You" if r.replied_by == me else (repliers.get(r.replied_by) or ""),
				"replied_on": str(r.replied_on or ""),
				"client_key": r.client_key or str(r.checkin_date or ""),
				"manager_then": mgr_names.get(r.manager_at_write) or "",
			}
			for r in rows
		],
	}


@frappe.whitelist(methods=["POST"])
def mark_replies_read(goal):
	"""The person opened this goal's history, so its replies leave the Home card. Their own goal only."""
	me = _gate("goal_checkins.mark_replies_read")
	if frappe.db.get_value("Individual Goal", goal, "employee") != me.name:
		access.refuse(
			_("You can only open your own goals."),
			"SEC-2",
			"goal_checkins.mark_replies_read",
			"Individual Goal",
			goal,
		)
	frappe.db.sql(
		"update `tabGoal Check-In` set reply_read_on = %s where goal = %s and employee = %s"
		" and replied_on is not null and reply_read_on is null",
		(now_datetime(), goal, me.name),
	)
	return {"ok": True}


@frappe.whitelist()
def get_checkin_home():
	"""The Home card: due state, and replies the person has not opened (at most 5)."""
	if not frappe.db.exists("Employee", {"user_id": frappe.session.user, "status": "Active"}):
		# HR with no Employee record still gets the HR page link: same gate and same company scope as hr_checkins.
		_hr_gate("goal_checkins.get_checkin_home")
		branches = access.permitted_branches()
		return {
			"employee": None,
			"hr": True,
			"due": False,
			"checked_in": False,
			"label": "",
			"next_due": "",
			"replies": [],
			"hr_no_manager": sum(no_manager_count(co, branches) for co in hr_companies()),
		}
	me = _gate("goal_checkins.get_checkin_home")
	rhythm = rhythm_of(me.company)
	start = period_start(rhythm)
	checked_in = bool(frappe.db.exists(DT, {"employee": me.name, "checkin_date": [">=", start]}))
	has_goals = False if checked_in else bool(open_goals(me.name))
	replies = frappe.db.sql(
		"select c.goal, g.goal_name, c.replied_by, c.replied_on from `tabGoal Check-In` c"
		" left join `tabIndividual Goal` g on g.name = c.goal where c.employee = %s and c.replied_on is not null"
		" and c.reply_read_on is null order by c.replied_on desc limit 5",
		(me.name,),
		as_dict=True,
	)
	names = _names_of_users(r.replied_by for r in replies)
	companies = hr_companies() if set(HR_ROLES) & set(frappe.get_roles()) else []
	hr = bool(companies)
	no_manager = 0
	if hr:
		branches = access.permitted_branches()
		no_manager = sum(no_manager_count(co, branches) for co in companies)
	return {
		"employee": me.name,
		"hr": hr,
		"hr_no_manager": no_manager,
		"due": has_goals and not checked_in,
		"checked_in": checked_in,
		"label": period_label(rhythm, start),
		"next_due": str(next_due(rhythm)),
		"replies": [
			{
				"goal": r.goal,
				"goal_name": r.goal_name or "",
				"by": names.get(r.replied_by) or "",
				"on": str(r.replied_on),
			}
			for r in replies
		],
	}


# ── the manager: waiting list and reply ──────────────────────────────────────

_WAITING = (
	" from `tabGoal Check-In` c join `tabEmployee` e on e.name = c.employee"
	" where e.reports_to = %(me)s and e.status = 'Active' and c.reply_owed = 1 and c.replied_on is null"
)


def waiting_count(me):
	"""Notes waiting for this person's reply: one COUNT, the same for 20 reports or 1,000 (OPS-11)."""
	return cint(frappe.db.sql("select count(*)" + _WAITING, {"me": me})[0][0]) if me else 0


def waiting_rows(me, limit=None):
	"""One summary row for the Inbox: how many people, how long the oldest has waited."""
	if not me:
		return []
	r = frappe.db.sql(
		"select count(*), count(distinct c.employee), min(c.checkin_date)" + _WAITING, {"me": me}
	)[0]
	if not r[0]:
		return []
	days = date_diff(nowdate(), r[2])
	return [
		{
			"name": "checkin-replies",
			"action": "checkin_reply",
			"waiting_since": str(r[2]),
			"title": _("From {0} people. The oldest has waited {1} days.").format(r[1], days)
			if r[1] != 1
			else _("From 1 person. The oldest has waited {0} days.").format(days),
		}
	]


@frappe.whitelist()
def get_waiting(page=0):
	"""The manager's notes waiting for a reply, grouped by person, oldest person first, 20 people a page. Three
	statements whatever the number of reports."""
	me = _gate("goal_checkins.get_waiting")
	people = frappe.db.sql(
		"select c.employee, e.employee_name, min(c.checkin_date) oldest, count(*) n"
		+ _WAITING
		+ " group by c.employee, e.employee_name order by oldest asc, c.employee asc",
		{"me": me.name},
		as_dict=True,
	)
	total_notes = sum(p.n for p in people)
	oldest = min((p.oldest for p in people), default=None)
	page = max(cint(page), 0)
	chosen = people[page * PAGE_PEOPLE : (page + 1) * PAGE_PEOPLE]
	notes, covered = [], {}
	if chosen:
		ids = [p.employee for p in chosen]
		notes = frappe.db.sql(
			"select c.name, c.employee, c.goal, g.goal_name, g.kra, c.checkin_date, "
			+ _pct("c")
			+ " completion_pct, c.trajectory,"
			" c.note, c.client_key, c.manager_at_write, (select " + _pct("p") + " from `tabGoal Check-In` p"
			" where p.goal = c.goal and p.creation < c.creation order by p.creation desc limit 1) prev_pct"
			" from `tabGoal Check-In` c left join `tabIndividual Goal` g on g.name = c.goal"
			" where c.employee in %(ids)s and c.reply_owed = 1 and c.replied_on is null"
			" order by c.checkin_date asc, c.creation asc",
			{"ids": tuple(ids)},
			as_dict=True,
		)
		keys = tuple({n.client_key for n in notes if n.client_key}) or ("",)
		for r in frappe.db.sql(
			"select employee, client_key, count(*) n from `tabGoal Check-In` where employee in %(ids)s"
			" and client_key in %(keys)s and reply_owed = 0 group by employee, client_key",
			{"ids": tuple(ids), "keys": keys},
			as_dict=True,
		):
			covered[r.employee] = covered.get(r.employee, 0) + r.n
	by_person = {}
	for n in notes:
		by_person.setdefault(n.employee, []).append(
			{
				"name": n.name,
				"goal": n.goal,
				"goal_name": n.goal_name or "",
				"kra": n.kra or "",
				"date": str(n.checkin_date),
				"pct": n.completion_pct,
				"prev_pct": n.prev_pct,
				"trajectory": n.trajectory or "",
				"note": n.note or "",
				"before_you": bool(n.manager_at_write and n.manager_at_write != me.name),
			}
		)
	return {
		"notes": total_notes,
		"people": len(people),
		"oldest_days": date_diff(nowdate(), oldest) if oldest else 0,
		"page": page,
		"more": len(people) > (page + 1) * PAGE_PEOPLE,
		"list": [
			{
				"employee": p.employee,
				"employee_name": p.employee_name,
				"covered": covered.get(p.employee, 0),
				"notes": by_person.get(p.employee, []),
			}
			for p in chosen
		],
	}


@frappe.whitelist(methods=["POST"])
def send_reply(checkin, text="", seen=0):
	"""The manager's one answer to one note: a line, or the one word 'Seen'. Final: nobody can edit or delete it.

	`replied_by` and `replied_on` are the session and the server clock, whatever the request carries. The row is
	re-read under a lock, so two replies at once leave one."""
	_gate("goal_checkins.send_reply")
	row = frappe.db.get_value(
		DT, checkin, ["name", "employee", "reply_owed", "replied_on"], as_dict=True, for_update=True
	)
	if not row or who_may_read(row.employee) != "manager":
		access.refuse(
			_("Only this person's current manager can reply to their check-in."),
			"SEC-4",
			"goal_checkins.send_reply",
			DT,
			checkin,
		)
	if not row.reply_owed:
		frappe.throw(_("There is nothing to reply to on this check-in."))
	if row.replied_on:
		frappe.throw(_("This note has already been answered. A reply cannot be changed."))
	seen = cint(seen)
	text = (text or "").strip()
	if seen:
		text = ""
	elif not text:
		frappe.throw(_("Write a reply, or use Seen."))
	elif len(text) > WORDS:
		frappe.throw(_("A reply can be at most {0} characters. This one has {1}.").format(WORDS, len(text)))
	frappe.db.set_value(
		DT,
		checkin,
		{
			"reply_text": text,
			"reply_seen": 1 if seen else 0,
			"replied_by": frappe.session.user,
			"replied_on": now_datetime(),
		},
	)
	return {"ok": True}


# ── HR: names only ───────────────────────────────────────────────────────────


def _manager_gap(alias="e", m="m"):
	return (
		" left join `tabEmployee` "
		+ m
		+ " on "
		+ m
		+ ".name = "
		+ alias
		+ ".reports_to where (ifnull("
		+ alias
		+ ".reports_to, '') = '' or "
		+ alias
		+ ".reports_to = "
		+ alias
		+ ".name or "
		+ m
		+ ".name is null or "
		+ m
		+ ".status != 'Active' or ifnull("
		+ m
		+ ".user_id, '') = '')"
	)


@frappe.whitelist()
def hr_checkins(company=None, filter=None, page=0):
	"""One card per company in the caller's scope: four counts and, for one chosen count, a names-only list.

	The keys are an allow-list: employee, name, days, notes, date, manager. No note, percent, outlook or reply
	ever leaves here (PRIV-2)."""
	companies = _hr_gate("goal_checkins.hr_checkins")
	branches = access.permitted_branches()
	cards = []
	for co in companies:
		rhythm = rhythm_of(co)
		start = period_start(rhythm)
		everyone = count_people(co, start, False, branches)
		unchecked = count_people(co, start, True, branches)
		waiting = _waiting_people(co, branches)
		cards.append(
			{
				"company": co,
				"label": period_label(rhythm, start),
				"rhythm": rhythm,
				"due_date": str(start),
				"people": everyone,
				"counts": {
					"not_checked": unchecked,
					"waiting": sum(w.n for w in waiting),
					"no_manager": no_manager_count(co, branches),
					"checked_in": everyone - unchecked,
				},
			}
		)
	result = {"cards": cards, "list": None}
	if company and filter:
		if company not in companies:
			access.refuse(
				_("That company is outside the companies you look after."),
				"SEC-2",
				"goal_checkins.hr_checkins",
				COMPANY,
				company,
			)
		result["list"] = _hr_list(company, filter, max(cint(page), 0), branches)
	return result


def _scope_sql(branches, alias="e"):
	if branches is None:
		return "", {}
	return " and " + alias + ".branch in %(branches)s", {"branches": tuple(branches) or ("",)}


def _waiting_people(company, branches):
	cond, extra = _scope_sql(branches)
	return frappe.db.sql(
		"select c.employee, min(c.checkin_date) oldest, count(*) n from `tabGoal Check-In` c"
		" join `tabEmployee` e on e.name = c.employee where e.company = %(co)s and e.status = 'Active'"
		" and c.reply_owed = 1 and c.replied_on is null" + cond + " group by c.employee",
		dict(extra, co=company),
		as_dict=True,
	)


def _no_manager_sql(select, company, branches, tail=""):
	"""Active people of one company, inside the branch scope, with no manager on record: reports_to empty, the person
	themselves, or a manager who is not Active or has no login. No condition on goals or notes (her decision, m2)."""
	cond, extra = _scope_sql(branches)
	sql = (
		"select "
		+ select
		+ " from `tabEmployee` e"
		+ _manager_gap()
		+ " and e.company = %(co)s and e.status = 'Active'"
		+ cond
		+ tail
	)
	return sql, dict(extra, co=company)


def no_manager_count(company, branches=None):
	"""THE no-manager number. The bell, the Home row and the HR card all come from here, so one sentence carries one number."""
	sql, args = _no_manager_sql("count(distinct e.name)", company, branches)
	return cint(frappe.db.sql(sql, args)[0][0])


def no_manager_people(company, branches=None):
	"""The same people as `no_manager_count`: name, employee_name, branch."""
	sql, args = _no_manager_sql(
		"distinct e.name, e.employee_name, e.branch", company, branches, " order by e.employee_name"
	)
	return frappe.db.sql(sql, args, as_dict=True)


def _hr_list(company, filter, page, branches):
	today = nowdate()
	start = period_start(rhythm_of(company), today)
	cond, extra = _scope_sql(branches)
	rows = []
	if filter == "not_checked":
		for p in due_people(company, start, branches):
			rows.append(
				{"employee": p.name, "employee_name": p.employee_name, "days": date_diff(today, start)}
			)
		rows.sort(key=lambda r: r["employee_name"] or "")
	elif filter == "waiting":
		names = {
			e.name: e.employee_name
			for e in frappe.get_all(
				"Employee",
				filters={"company": company, "status": "Active"},
				fields=["name", "employee_name"],
				limit_page_length=0,
			)
		}
		for w in sorted(_waiting_people(company, branches), key=lambda w: (w.oldest, w.employee)):
			rows.append(
				{
					"employee": w.employee,
					"employee_name": names.get(w.employee, ""),
					"notes": w.n,
					"days": date_diff(today, w.oldest),
				}
			)
	elif filter == "no_manager":
		for e in no_manager_people(company, branches):
			rows.append({"employee": e.name, "employee_name": e.employee_name})
	elif filter == "checked_in":
		for e in frappe.db.sql(
			"select e.name, e.employee_name, max(c.checkin_date) last from `tabEmployee` e"
			" join `tabGoal Check-In` c on c.employee = e.name where e.company = %(co)s and e.status = 'Active'"
			" and c.checkin_date >= %(start)s"
			+ cond
			+ " group by e.name, e.employee_name order by e.employee_name",
			dict(extra, co=company, start=start),
			as_dict=True,
		):
			rows.append({"employee": e.name, "employee_name": e.employee_name, "date": str(e["last"])})
	else:
		frappe.throw(_("That list does not exist."))
	return {
		"company": company,
		"filter": filter,
		"total": len(rows),
		"rows": rows[page * PAGE_PEOPLE : (page + 1) * PAGE_PEOPLE],
	}


# ── the rhythm setting ───────────────────────────────────────────────────────


def guard_company_settings(doc, method=None):
	"""Company validate. Only an HR Manager of THIS company, a System Manager or Administrator changes the rhythm, on
	every door (Desk, REST, import). Same rule as the held-day settings, by the same helper."""
	before = doc.get_doc_before_save()
	old = (before.get(RHYTHM) if before else None) or DEFAULT_RHYTHM
	new = doc.get(RHYTHM) or DEFAULT_RHYTHM
	if old == new:
		return
	from alvoraa_portal.held_day import _may_change_settings

	if not _may_change_settings(doc.name):
		access.refuse(
			_("Only an HR Manager of this company or a System Manager can change the goal check-in rhythm."),
			"SEC-6",
			"Company save",
			COMPANY,
			doc.name,
		)


@frappe.whitelist()
def checkin_settings():
	"""The settings card's rows: the companies the caller looks after, with what the next due day would reach."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	if not feature_on():
		return []
	_refuse_leaver("goal_checkins.checkin_settings", "SEC-6")
	from alvoraa_portal.held_day import _may_change_settings

	out = []
	for co in hr_companies():
		rhythm = rhythm_of(co)
		out.append(
			{
				"company": co,
				"rhythm": rhythm,
				"next_due": str(next_due(rhythm)),
				"people": count_people(co, nowdate(), False),
				"can_edit": bool(_may_change_settings(co)),
			}
		)
	return out


@frappe.whitelist(methods=["POST"])
def save_checkin_settings(company, rhythm):
	if not feature_on():
		access.refuse(
			_("Goal check-ins are not part of your organisation's plan."),
			"SEC-6",
			"goal_checkins.save_checkin_settings",
		)
	_refuse_leaver("goal_checkins.save_checkin_settings", "SEC-6")
	if company not in hr_companies():
		access.refuse(
			_("That company is outside the companies you look after."),
			"SEC-6",
			"goal_checkins.save_checkin_settings",
			COMPANY,
			company,
		)
	if rhythm not in RHYTHMS:
		frappe.throw(_("The rhythm must be Weekly, Monthly or Quarterly."))
	doc = frappe.get_doc(COMPANY, company)
	doc.set(RHYTHM, rhythm)
	doc.save()
	return {"company": company, "rhythm": rhythm_of(company), "next_due": str(next_due(rhythm_of(company)))}


# ── bells and the daily job ──────────────────────────────────────────────────


def is_checkin_notice(row):
	"""Our own bell rows: type Alert and a fixed marker, so a Desk share on a check-in can never appear."""
	return row.type == "Alert" and str(row.document_name or "").startswith("checkin-")


def link_for(row):
	for mark, link in LINKS.items():
		if str(row.document_name or "").startswith(mark):
			return link
	return None


def _tell(user, subject, body, marker):
	"""One Notification Log row, type Alert (Frappe never emails it). No note or reply text ever goes in. This is
	the module's one bell insert: no role may create a Notification Log, the system writes it for the person."""
	frappe.get_doc(
		{
			"doctype": "Notification Log",
			"type": "Alert",
			"for_user": user,
			"subject": subject,
			"title": subject,
			"description": body or subject,
			"document_type": DT,
			"document_name": marker,
			"link": next(l for m, l in LINKS.items() if marker.startswith(m)),
		}
	).insert(ignore_permissions=True)


def enqueue_daily():
	"""The cron entry (default queue): only queues one job per company on the long queue."""
	for company in frappe.get_all(COMPANY, pluck="name"):
		frappe.enqueue(
			JOB,
			queue="long",
			timeout=900,
			job_id="goal-checkins::" + company,
			deduplicate=True,
			company=company,
		)


def run_company(company, today=None):
	"""One company's bells for one day. Safe to run twice; one failure here cannot stop another company."""
	today = getdate(today or nowdate())
	counts = {"due": 0, "belled": 0, "nudged": 0, "hr": 0}
	try:
		if not feature_on():
			return counts
		start = period_start(rhythm_of(company), today)
		if date_diff(today, start) <= BELL_DAYS:
			counts.update(_bell_due(company, start))
		counts["nudged"] = _nudge(company, today)
		counts["hr"] = _tell_hr_no_manager(company, start)
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="Goal check-in job failed for " + str(company), message=frappe.get_traceback())
	_log().info(
		"goal_checkins company=%s due=%s belled=%s nudged=%s hr=%s",
		company,
		counts["due"],
		counts["belled"],
		counts["nudged"],
		counts["hr"],
	)
	return counts


def _bell_due(company, start):
	people = [p for p in due_people(company, start) if p.user_id]
	marker = MARK_DUE + str(start)
	have = set()
	users = [p.user_id for p in people]
	for i in range(0, len(users), 500):
		have.update(
			frappe.get_all(
				"Notification Log",
				filters={
					"document_type": DT,
					"document_name": marker,
					"for_user": ["in", users[i : i + 500]],
				},
				pluck="for_user",
			)
		)
	rhythm = rhythm_of(company)
	subject = _("Your {0} check-in is due").format(period_label(rhythm, start))
	belled = 0
	for p in people:
		if p.user_id in have:
			continue
		_tell(p.user_id, subject, _("Write on the goals that moved."), marker)
		belled += 1
		if belled % COMMIT_EVERY == 0:
			frappe.db.commit()
	frappe.db.commit()
	return {"due": len(people), "belled": belled}


def _nudge(company, today):
	"""One bell per manager for every note that has waited 7 days, then each note is marked so it is never told twice."""
	rows = frappe.db.sql(
		"select c.name, m.user_id from `tabGoal Check-In` c join `tabEmployee` e on e.name = c.employee"
		" join `tabEmployee` m on m.name = e.reports_to where e.company = %(co)s and e.status = 'Active'"
		" and m.status = 'Active' and ifnull(m.user_id, '') != '' and m.name != e.name and c.reply_owed = 1"
		" and c.replied_on is null and c.nudged_on is null and c.checkin_date <= %(cut)s",
		{"co": company, "cut": add_days(today, -NUDGE_DAYS)},
		as_dict=True,
	)
	by_manager = {}
	for r in rows:
		by_manager.setdefault(r.user_id, []).append(r.name)
	for user, names in by_manager.items():
		n = len(names)
		subject = (
			_("1 note has waited 7 days for your reply")
			if n == 1
			else _("{0} notes have waited 7 days for your reply").format(n)
		)
		_tell(user, subject, "", MARK_NUDGE + str(today))
		frappe.db.set_value(DT, {"name": ["in", names]}, "nudged_on", today, update_modified=False)
		frappe.db.commit()
	return len(by_manager)


def _tell_hr_no_manager(company, start):
	"""One notice per HR user in scope, once per due date AND per company. It goes out only when at least one person with
	no manager on record has a note waiting, and then carries the full count (the same number as Home and the HR card)."""
	people = no_manager_people(company)
	if not people:
		return 0
	sql, args = _no_manager_sql(
		"distinct e.name",
		company,
		None,
		" and exists (select 1 from `tabGoal Check-In` c where c.employee = e.name"
		" and c.reply_owed = 1 and c.replied_on is null)",
	)
	waiting = {r[0] for r in frappe.db.sql(sql, args)}  # people with no manager AND a note waiting
	hr_users = [
		u
		for u in set(
			frappe.get_all(
				"Has Role", filters={"role": ["in", list(HR_ROLES)], "parenttype": "User"}, pluck="parent"
			)
		)
		if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")
	]
	gone = _leavers(hr_users)
	hr_users = [u for u in hr_users if u not in gone]
	scopes = access.permitted_employee_filters_many(hr_users)
	for u in hr_users:  # M-1: a System Manager is held to their Company permissions here too
		if _is_cxo(u):
			companies = hr_companies(u)
			scope = {"company": ["in", companies]} if companies else dict(access.NO_EMPLOYEES)
			branches = access.permitted_branches(
				u
			)  # and to their Branch permissions, as Home and the card are
			if companies and branches:
				scope["branch"] = ["in", branches]
			scopes[u] = scope
	marker = (
		MARK_NOMANAGER + hashlib.md5(company.encode()).hexdigest()[:10] + "::" + str(start)
	)  # per company, so HR over two companies hears of both
	told = set(
		frappe.get_all(
			"Notification Log",
			filters={"document_type": DT, "document_name": marker, "for_user": ["in", hr_users or [""]]},
			pluck="for_user",
		)
	)
	sent = 0
	for user in hr_users:
		scope = scopes.get(user) or {}
		if user in told or "name" in scope and scope["name"] == ["in", []]:
			continue
		companies, branches = scope.get("company"), scope.get("branch")
		if companies and company not in companies[1]:
			continue
		mine = [p for p in people if not branches or p.branch in branches[1]]
		if not any(p.name in waiting for p in mine):  # the bell goes out only when a note is waiting (n1)
			continue
		n = len(mine)
		_tell(
			user,
			_("1 person has no manager on record. Their check-ins wait for HR until a manager is set.")
			if n == 1
			else _(
				"{0} people have no manager on record. Their check-ins wait for HR until a manager is set."
			).format(n),
			"",
			marker,
		)
		sent += 1
	frappe.db.commit()
	return sent
