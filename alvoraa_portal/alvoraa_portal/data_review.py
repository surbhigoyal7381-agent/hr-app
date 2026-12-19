"""Data to review: figures whose data looks wrong, found every morning (slice 012).

Push 1 of the leadership view. Three things live here:

  indexes           the nine indexes every scoped figure filters on
  morning checks    doubtful attendance days, leave that looks unrecorded,
                    leavers with no leaving date
  Data to review    HR's list of those findings, and their confirmations

Nothing here stores a figure. Findings hold counts and dates only - never an
employee, a name or a leave type.
"""

import json

import frappe
from frappe.utils import add_days, add_months, cint, flt, getdate, now_datetime, today

from alvoraa_portal.alvoraa_portal.doctype.alvoraa_data_review_item.alvoraa_data_review_item import (
	COUNT_FIELDS,
	item_name,
)
from alvoraa_portal.subscription import requires_feature

DOCTYPE = "Alvoraa Data Review Item"
SETTINGS = "Alvoraa Leader View Settings"

JOB_METHOD = "alvoraa_portal.data_review.run_morning_checks"
JOB_ID = "leader-data-checks"
FAILED_TITLE = "Leader data checks failed"
FAILED_ALERT_TITLE = "Data to review alert failed"

WINDOW_DAYS = 35           # how far back doubtful days are looked for
ABSENT_PCT = 95            # a day is doubtful at 95% or more marked absent...
CHECKED_IN_PCT = 5         # ...and fewer than 5% checked in

# ALV-440: a branch's punch feed judged against that branch's OWN normal for
# that weekday, rather than against a share of people marked absent. Why the
# weekday matters: a shop whose weekly off is Monday has no punches on Mondays,
# and a rule that does not know this either cries wolf every week or has to be
# set so loose it sees nothing. Learning the pattern from the branch's own data
# needs no holiday list to be right - and at DTC the Ambala Monday list is
# assigned to 1 employee of 63, so a rule that trusted it would be wrong.
FEED_BASELINE_WEEKS = 6    # how many earlier same-weekdays make "normal"
FEED_MIN_SAMPLES = 3       # ...of which at least this many must have data
FEED_MIN_NORMAL = 5        # a branch-weekday normally quieter than this is not judged
FEED_DROP_PCT = 40         # fires below 40% of that normal
HOLIDAY_MAJORITY_PCT = 50  # a day counts as the branch's holiday above this share
LEAVE_MONTHS_IN = 3        # leave used is judged from three months into the leave year
LEAVE_USED_PCT = 1         # below 1% of leave allocated looks unrecorded
DAILY_RULES = ("D6", "D18-1", "D18-2")
# Rules keyed by a branch and a day. They share one window, and a record of
# theirs still Open from before the window is looked at again so it can clear.
DAY_RULES = ("D5", "D20")
# ALV-573: days whose stored attendance no longer matches their punches (see flag_drift).
# One record per company, with no branch and no day, so its own list and its own commit.
# It is NOT in DAILY_RULES or DAY_RULES on purpose: HR's page re-check runs those on every
# page open, and this one reads punches and judges every flagged day.
DRIFT_RULE = "D21"

# How far back a day-rule record still Open is looked at again. Beyond this it
# is Cleared and left alone, which bounds three things that were all unbounded:
# how many Open records one dead branch can pile up, how far back the morning job
# reads punches (read_from counts 42 days further still), and how long the page
# carries a day nobody is going to fix. 180 days is well past any month anybody
# is still correcting payroll for, and far short of growing without limit.
OLD_DAY_LIMIT_DAYS = 180

# More Open items than one scope can have. Two day rules now share this cap:
# 25 branches x 35 days x 2 rules, plus a few per company. Reached only during a
# wide outage - and `data_review_items` reads NEWEST first so that if it ever is
# reached, the days dropped are the old ones, not today's.
MAX_ITEMS = 2000


def item_filters(scope, **extra):
	"""Filters limiting review records to an HR scope.

	The explicit branch filter matters for location HR: Frappe's User Permissions
	let a record with an EMPTY branch through, and a company-wide item carries
	company-wide counts that a store's HR person has no business reading.
	"""
	filters = {"company": ["in", list(scope.companies) or [""]], **extra}
	if scope.branches is not None:
		filters["alvoraa_branch"] = ["in", list(scope.branches) or [""]]
	return filters


def may_open_data_review(user=None):
	"""ALV-729: only a System Manager (or Administrator) may see Data to review.

	HR Manager and HR User no longer can, unless they also hold System Manager.
	One rule for the menu badge, the page, the analytics lines and the morning
	email. The records are not touched: HR can still open them in Desk.
	"""
	user = user or frappe.session.user
	if user == "Guest":
		return False
	return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def open_count_for_hr():
	"""How many figures need review in this user's scope, for the menu badge.

	One permission-checked read, only for a tenant whose plan includes analytics,
	and only for a System Manager (ALV-729).
	Never raises: a badge is not worth breaking the portal for (DEF-3, AC-31).
	"""
	try:
		from alvoraa_portal import org_figures as of
		from alvoraa_portal.subscription import has_feature

		if not may_open_data_review() or not has_feature("analytics"):
			return 0
		scope = of.hr_scope()
		if scope.not_linked:
			return 0
		return len(frappe.get_list(DOCTYPE, filters=item_filters(scope, status="Open"),
		                           pluck="name", limit_page_length=MAX_ITEMS))
	except Exception:
		return 0


def review_summary(scope):
	"""How many figures need review in this scope, and which days look wrong (AC-17, AC-46).

	Read with get_list, so the caller's own permissions apply too.
	"""
	if scope.not_linked:
		return {"open_count": 0, "doubtful_dates": []}
	rows = frappe.get_list(DOCTYPE, filters=item_filters(scope, status="Open"),
	                       fields=["item_type", "check_date"], limit_page_length=MAX_ITEMS)
	dates = sorted({str(r.check_date) for r in rows if r.item_type == "Doubtful day" and r.check_date})
	return {"open_count": len(rows), "doubtful_dates": dates}


# ── indexes (US-1, OPS-52, OPS-70) ───────────────────────────────────────────
#
# One-column indexes need a Property Setter as well as the index. Frappe 16
# drops a single-column index on a standard table whenever it re-syncs that
# table and the field is not marked "indexed" (database/schema.py, the drop
# list). A re-sync happens on an ERPNext update, and also any time somebody
# saves a Custom Field on Employee. `add_index` would mark the field itself,
# but skips that step during migrate and install - exactly where this runs.
# Two-column indexes are never dropped that way, so they need no marker.

SINGLE_COLUMN_INDEXES = (
	("Employee", "company"),
	("Employee", "branch"),
	("Employee", "department"),
	("Employee", "date_of_joining"),
	("Employee", "relieving_date"),
	("Employee Checkin", "time"),
)

TWO_COLUMN_INDEXES = (
	("Employee Checkin", ("alvoraa_branch", "time")),
	# Added 2026-11-13 (ALV-337). punch_dedupe asks "has this employee a kept
	# punch in the last two minutes" on EVERY punch insert - about 9,000 a month
	# at DTC. The employee link index alone narrows to that person's whole
	# history, which only grows; this pair narrows to the two minutes.
	("Employee Checkin", ("employee", "time")),
	("Attendance", ("alvoraa_branch", "attendance_date")),
	# Added 2026-09-16 (DEF-7). OPS-55 said this one waits until EXPLAIN shows a
	# full scan: at 1,000 people it did. "Data up to" and the job's "has this
	# company any attendance" read the whole Attendance table without it, and both
	# run on every call.
	("Attendance", ("company", "attendance_date")),
)


def add_indexes():
	"""Create the nine indexes. Safe to run again: it changes nothing then."""
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	for doctype, field in SINGLE_COLUMN_INDEXES:
		marked = frappe.db.exists(
			"Property Setter",
			{"doc_type": doctype, "field_name": field, "property": "search_index"},
		)
		# Only when missing: writing it again deletes and re-inserts the row and
		# clears the doctype's cache on every migrate. `is_system_generated` stays
		# True, so "Reset to defaults" in Customize Form leaves it alone.
		if not marked:
			make_property_setter(doctype, field, "search_index", "1", "Check", for_doctype=False)
		frappe.db.add_index(doctype, [field])

	for doctype, fields in TWO_COLUMN_INDEXES:
		# The branch column comes from slice 011's installer, which runs just
		# before this one in the hook lists. Checked anyway, so a site where it
		# is missing still migrates.
		if all(frappe.db.has_column(doctype, f) for f in fields):
			frappe.db.add_index(doctype, list(fields))


def after_install():
	"""A site built with `bench install-app` (CI) never runs after_migrate.

	No first check here: a new site has no data to check.
	"""
	add_indexes()
	_ensure_settings()


def after_migrate():
	add_indexes()
	_ensure_settings()
	# OPS-72: check once at deploy, so HR's attendance figure changes once - not
	# on deploy day and again at 06:30 the next morning. Queued for the long
	# worker, which keeps running while migrate holds the scheduler. (Frappe runs
	# a job inline only if Redis cannot be reached during migrate.)
	try:
		enqueue_morning_checks()
	except Exception:
		frappe.log_error(title=FAILED_TITLE, message=json.dumps(
			{"company": None, "stage": "queue after migrate", "error": "could not queue"}))


def _ensure_settings():
	from alvoraa_portal.alvoraa_portal.doctype.alvoraa_leader_view_settings.alvoraa_leader_view_settings import (
		ensure_default,
	)

	ensure_default()


# ── morning checks (US-3, US-5, US-7, OPS-48 to OPS-50) ──────────────────────
#
# 06:30: a cron entry queues one job on the long queue (a cron entry itself runs
# on the default queue). The job looks at every company:
#
#   D5     a branch's day is doubtful when at least ABSENT_PCT of the people
#          expected are marked absent and fewer than CHECKED_IN_PCT checked in -
#          or, for a company with no check-ins at all, the absent test alone.
#          Only for groups of at least the minimum group size (PRIV-10).
#   D20    a branch sending far fewer punches than it normally does on this
#          weekday - the rule that sees a dead feed D5's 95% bar misses (ALV-440)
#   D6     leave used under 1%, three months or more into the leave year
#   D18-1  people marked Left with no leaving date, per branch
#   D18-2  nobody in the company has a leaving date in the last 12 months
#
# Writes only what changed; never touches a Confirmed record; never deletes -
# a finding that stops firing is marked Cleared. Commits per company, so a
# failure keeps the companies already done.


def enqueue_morning_checks():
	"""The cron entry. Queues the job once; a second queue while it runs does nothing."""
	frappe.enqueue(JOB_METHOD, queue="long", timeout=900, job_id=JOB_ID, deduplicate=True)


def run_morning_checks(companies=None):
	"""Check every company, then stamp "last checked" only if all of them finished.

	`companies` narrows a run to some companies; the scheduled job passes none.
	"""
	from alvoraa_portal.alvoraa_portal.doctype.alvoraa_leader_view_settings.alvoraa_leader_view_settings import (
		min_group_size,
	)
	from alvoraa_portal.subscription import has_feature

	# D-9: a tenant whose plan has no analytics has no screen that uses these.
	if not has_feature("analytics"):
		return

	minimum = min_group_size()
	as_of = getdate(today())
	failed = False
	created = []
	for company in companies or frappe.get_all("Company", pluck="name", order_by="name asc"):
		stage = {"now": "start"}
		try:
			existing = existing_items(company, as_of)
			findings = company_findings(company, minimum, as_of, stage=stage,
			                            also_days=_open_day_rule_days(existing, as_of))
			stage["now"] = "save"
			apply_findings(existing, findings, allow_create=True, created=created)
			frappe.db.commit()
		except Exception as e:
			frappe.db.rollback()
			failed = True
			_log_failure(company, stage["now"], e)

		# ALV-573. Its own step and its own commit, so a fault here can never undo or
		# hold back the other rules of the same company.
		try:
			drift = {r.name: r for r in frappe.get_all(
				DOCTYPE, filters={"company": company, "rule": DRIFT_RULE},
				fields=["name", "status", *COUNT_FIELDS], limit_page_length=0)}
			apply_findings(drift, _flag_drift(company, as_of), allow_create=True, created=created)
			frappe.db.commit()
		except Exception as e:
			frappe.db.rollback()
			failed = True
			_log_failure(company, "flag drift", e)

	if not failed:
		frappe.db.set_single_value(SETTINGS, "last_checks_run_on", now_datetime())
		frappe.db.commit()

	# ALV-440: last, and after every commit. A finding nobody is told about is
	# not an alarm - four Pitampura findings sat Open on production from 16 to
	# 23 Nov 2026 while the branch's feed was dead (ALV-439). Never raises: the
	# findings are already saved and a mail must not undo them.
	if created:
		tell_hr_about(created)


def _log_failure(company, stage, error):
	"""Company, stage and the error's type. Never the traceback: its local values
	can hold counts and names (OPS-50, OPS-57)."""
	try:
		frappe.log_error(title=FAILED_TITLE, message=json.dumps(
			{"company": company, "stage": stage, "error": type(error).__name__}))
		frappe.db.commit()
	except Exception:
		pass


def _flag_drift(company, as_of):
	"""D21: {record name: finding} when some day's stored attendance differs from its punches.

	Reads the last WINDOW_DAYS days, never today (today's punches are still arriving). Counts
	only. Reuses the count fields, as D20 does: `affected_count` is days that differ,
	`people_count` is people, `expected_count` is the days that would go to Held, `absent_count`
	is the days whose status would change, `checked_in_count` is the days now Held that the
	punches would release.
	"""
	from alvoraa_portal import flag_drift

	start, end = getdate(add_days(as_of, -WINDOW_DAYS)), add_days(as_of, -1)
	found = flag_drift.preview(company, start, end)
	if not found["differ"]:
		return {}
	f = _finding(DRIFT_RULE, "Flag drift", company, affected_count=len(found["differ"]),
	             people_count=found["people"], expected_count=found["to_held"],
	             absent_count=found["status_changes"], checked_in_count=found["from_held"])
	return {f["name"]: f}


def _finding(rule, item_type, company, branch=None, check_date=None, **counts):
	return {"name": item_name(rule, company, branch, check_date), "rule": rule, "item_type": item_type,
	        "company": company, "alvoraa_branch": branch or None,
	        "check_date": getdate(check_date) if check_date else None,
	        **{f: counts.get(f, 0) for f in COUNT_FIELDS}}


def company_findings(company, minimum, as_of, rules=DAY_RULES + DAILY_RULES, branches=None,
                     stage=None, also_days=None):
	"""{record name: finding} for the rules asked, for one company. Grouped queries only.

	`branches` limits D18-1 to those branches (location HR's page re-check).
	`also_days` is (branch, day) pairs outside the 35-day window that must be
	looked at as well - the days of records still Open from an earlier run. Left
	out, they are read here; the job and the page pass the ones they already hold.
	"""
	from alvoraa_portal import org_figures as of

	stage = stage if stage is not None else {}
	out = {}
	# A company with no attendance yet has "no figures", not figures to review (AC-30).
	if not frappe.db.sql("select 1 from `tabAttendance` where company = %s and docstatus = 1 limit 1",
	                     company):
		return out

	holidays = frozenset()
	if any(r in rules for r in DAY_RULES):
		stage["now"] = "holidays"
		if also_days is None:
			also_days = _open_day_rule_days_before(company, add_days(as_of, -WINDOW_DAYS),
			                                       branches, as_of)
		# Far enough back to cover the punch rule's baseline weeks as well, so a
		# festival is not counted as one of a branch's normal same-weekdays.
		holidays = _holiday_branch_days(
			company, add_days(as_of, -WINDOW_DAYS - 7 * FEED_BASELINE_WEEKS), as_of)

	if "D5" in rules:
		stage["now"] = "doubtful days"
		out.update(_doubtful_days(company, minimum, as_of, also_days=also_days, holidays=holidays))

	if "D20" in rules:
		stage["now"] = "punch feed"
		out.update(_punch_feed(company, minimum, as_of, holidays=holidays, also_days=also_days))

	if "D6" in rules or "D18-2" in rules:
		stage["now"] = "leave"
		ys, _ye = of.leave_year(company, as_of)
	if "D6" in rules:
		leave = of.leave_figures(of.Scope((company,), None), as_of)["by_company"][company]
		if (as_of >= getdate(add_months(ys, LEAVE_MONTHS_IN)) and leave["allocated"] > 0
		        and leave["taken"] * 100 < leave["allocated"] * LEAVE_USED_PCT):
			f = _finding("D6", "Leave used", company, None, ys, affected_count=leave["requests"],
			             people_count=leave["people"], days_allocated=flt(leave["allocated"], 2))
			out[f["name"]] = f

	if "D18-1" in rules:
		stage["now"] = "leavers"
		for row in frappe.db.sql("""
			select e.branch, count(*) as n from `tabEmployee` e
			where e.company = %s and e.status = 'Left' and e.relieving_date is null
			group by e.branch""", company, as_dict=True):
			if branches is not None and row.branch not in branches:
				continue
			f = _finding("D18-1", "Leavers", company, row.branch, None, affected_count=cint(row.n))
			out[f["name"]] = f

	if "D18-2" in rules:
		stage["now"] = "leavers"
		recent = frappe.db.sql("""
			select count(*) from `tabEmployee` e
			where e.company = %s and e.relieving_date between %s and %s""",
			(company, add_days(add_months(as_of, -12), 1), as_of))[0][0]
		if not cint(recent):
			f = _finding("D18-2", "Leavers", company, None, ys)
			out[f["name"]] = f
	return out


def _doubtful_days(company, minimum, as_of, also_days=(), holidays=frozenset()):
	"""D5 for every named branch and day in the window. Three queries for the company,
	and a fourth only when a record older than the window is still Open.

	Employees with no branch are not checked (decision D-12).
	"""
	start, end = add_days(as_of, -WINDOW_DAYS), add_days(as_of, -1)
	params = {"company": company, "start": start, "end": end, "minimum": minimum,
	          "end_next": add_days(end, 1)}
	days = frappe.db.sql("""
		select a.alvoraa_branch as branch, a.attendance_date as day,
		       sum(a.status != 'On Leave') as expected, sum(a.status = 'Absent') as absent
		from `tabAttendance` a
		where a.docstatus = 1 and a.company = %(company)s
		  and a.alvoraa_branch is not null and a.alvoraa_branch != ''
		  and a.attendance_date between %(start)s and %(end)s
		group by a.alvoraa_branch, a.attendance_date
		having expected >= %(minimum)s and absent * 100 >= expected * {absent_pct}
	""".format(absent_pct=ABSENT_PCT), params, as_dict=True)

	older = sorted({(b, getdate(d)) for b, d in also_days if b and getdate(d) < getdate(start)})
	if older:
		# The same rule, for named days only. A day whose data has since been fixed
		# does not come back, and its record is Cleared below.
		rows = frappe.db.sql("""
			select a.alvoraa_branch as branch, a.attendance_date as day,
			       sum(a.status != 'On Leave') as expected, sum(a.status = 'Absent') as absent
			from `tabAttendance` a
			where a.docstatus = 1 and a.company = %(company)s
			  and a.alvoraa_branch in %(old_branches)s
			  and a.attendance_date in %(old_days)s
			group by a.alvoraa_branch, a.attendance_date
			having expected >= %(minimum)s and absent * 100 >= expected * {absent_pct}
		""".format(absent_pct=ABSENT_PCT),
			{**params, "old_branches": sorted({b for b, _d in older}),
			 "old_days": sorted({d for _b, d in older})}, as_dict=True)
		days += [r for r in rows if (r.branch, getdate(r.day)) in older]

	if not days:
		return {}

	# Check-ins are read from the oldest day being looked at, so a re-checked
	# old day is judged on its own check-ins.
	params = {**params, "start": min([getdate(d.day) for d in days] + [getdate(start)])}
	any_checkins = frappe.db.sql("""
		select 1 from `tabEmployee Checkin` c
		join `tabEmployee` e on e.name = c.employee
		where e.company = %(company)s and c.time >= %(start)s and c.time < %(end_next)s
		limit 1""", params)
	checked = {}
	if any_checkins:
		for r in frappe.db.sql("""
			select c.alvoraa_branch as branch, date(c.time) as day, count(distinct c.employee) as n
			from `tabEmployee Checkin` c
			join `tabEmployee` e on e.name = c.employee
			where e.company = %(company)s
			  and c.alvoraa_branch in %(branches)s
			  and c.time >= %(start)s and c.time < %(end_next)s
			group by c.alvoraa_branch, date(c.time)""",
			{**params, "branches": sorted({d.branch for d in days})}, as_dict=True):
			checked[(r.branch, getdate(r.day))] = cint(r.n)

	out = {}
	for d in days:
		# ALV-440: a festival the whole branch shares is not a doubtful day. The
		# alarm has to be quiet on the days it should be, or the days it should
		# not be stop being read - which is how the Pitampura feed in ALV-439
		# went ten days with four findings already Open.
		if (d.branch, getdate(d.day)) in holidays:
			continue
		expected, absent = cint(d.expected), cint(d.absent)
		n = checked.get((d.branch, getdate(d.day)), 0)
		if any_checkins and n * 100 >= expected * CHECKED_IN_PCT:
			continue
		f = _finding("D5", "Doubtful day", company, d.branch, d.day,
		             expected_count=expected, absent_count=absent, checked_in_count=n)
		out[f["name"]] = f
	return out


def _holiday_branch_days(company, start, end):
	"""(branch, day) that is a holiday for MOST of that branch's active people.

	**The source has to be Holiday List Assignment, not `Employee.holiday_list`.**
	That column is the pre-v16 one the hrms migration patch read *from*; nothing
	maintains it now, and `hrms.utils.holiday_list.get_holiday_list_for_employee`
	- registered as the `employee_holiday_list` override - does not look at it.
	The real answer is the latest submitted Holiday List Assignment for the
	employee with `from_date` on or before the day, and failing that the one for
	their company.

	An earlier version of this read the legacy column, and DTC shows exactly how
	badly that fails: on 23 Nov 2026 the column said 62 of Ambala's 63 people
	were on the ordinary calendar and 1 on "Ambala Monday off", while the
	assignments said all 62 were on the Monday-off list from 9 Nov - which is
	what the product's own resolver returns for them. Read the column and the
	rule is blind at the one branch it was written for; read the assignments and
	Ambala's Mondays are correctly quiet.

	**Most, not any.** One mis-assigned record must not be able to silence a
	whole branch's alarm for ever. Employees with no list at all stay in the
	denominator.

	**Shift Type.holiday_list is deliberately NOT consulted**, although
	`shift_type.get_holiday_list` puts it first. A shift's own list overriding
	the employee's dated assignment is the bug in ALV-354 - it is why Ambala
	still has Absent rows on its Mondays. This function answers "does the
	business say this branch is shut?", and the assignment is that answer. Taking
	the shift's view here would make the alarm agree with the bug.

	Three grouped queries for the company. No employee is named in a finding.
	"""
	people = frappe.db.sql("""
		select e.name as emp, e.branch as branch from `tabEmployee` e
		where e.company = %s and e.status = 'Active'
		  and e.branch is not null and e.branch != ''""", company, as_dict=True)
	if not people:
		return frozenset()

	# One row per employee in practice, plus the company's own fallback.
	assigned = {}
	for r in frappe.db.sql("""
		select a.assigned_to as who, a.holiday_list as lst, a.from_date as since
		from `tabHoliday List Assignment` a
		where a.docstatus = 1 and a.from_date <= %(end)s
		  and (a.assigned_to in %(people)s or a.assigned_to = %(company)s)
		order by a.from_date asc""",
		{"end": getdate(end), "company": company,
		 "people": [p.emp for p in people]}, as_dict=True):
		assigned.setdefault(r.who, []).append((getdate(r.since), r.lst))

	lists = sorted({lst for rows in assigned.values() for _since, lst in rows})
	if not lists:
		return frozenset()
	held = {}
	for r in frappe.db.sql("""
		select h.parent as lst, h.holiday_date as day from `tabHoliday` h
		where h.parent in %(lists)s and h.holiday_date between %(start)s and %(end)s""",
		{"lists": lists, "start": getdate(start), "end": getdate(end)}, as_dict=True):
		held.setdefault(r.lst, set()).add(getdate(r.day))

	days = sorted({d for dates in held.values() for d in dates})
	if not days:
		return frozenset()

	def list_on(emp, day):
		"""The latest assignment on or before `day` - the employee's, else their
		company's. Mirrors get_assigned_holiday_list's ordering."""
		for rows in (assigned.get(emp, ()), assigned.get(company, ())):
			chosen = None
			for since, lst in rows:            # ascending, so the last wins
				if since <= day:
					chosen = lst
			if chosen:
				return chosen
		return None

	heads, off = {}, {}
	for p in people:
		heads[p.branch] = heads.get(p.branch, 0) + 1
		for day in days:
			lst = list_on(p.emp, day)
			if lst and day in held.get(lst, ()):
				off[(p.branch, day)] = off.get((p.branch, day), 0) + 1

	return frozenset(key for key, n in off.items()
	                 if n * 100 > heads.get(key[0], 0) * HOLIDAY_MAJORITY_PCT)


def _punch_feed(company, minimum, as_of, holidays=frozenset(), also_days=()):
	"""D20: a branch sending far fewer punches than it normally does on this weekday.

	`minimum` is the tenant's own minimum group size (PRIV-10). A branch whose
	normal is smaller than that is never judged, so a finding never describes a
	group too small to be anonymous - the same floor every other rule here keeps.

	The rule that would have caught ALV-439 on the day it began. Pitampura went
	from thirty-odd people punching to nought or two overnight, and D5 did not
	see five of those nine days because they measured 92.7, 92.2, 94.1, 94.2 and
	94.2% absent against a 95% bar. Asking "did this branch send what it normally
	sends?" sees all nine, and does not care how big the branch is.

	What it deliberately does NOT catch, because it is a branch-level rule: a
	handful of people at a healthy branch who stop punching one or two at a time.
	Replayed against DTC's real November, this stayed silent on DTC Delhi, which
	sent me back to look again - and the 19 people there had last punches spread
	over six days, which is people leaving and never being marked as leavers, not
	a device. A dead reader stops everybody at once. See the correction on
	ALV-439; unrecorded leavers need their own rule and nothing covers them yet.

	"Normal" is the median of the branch's own punchers on up to
	FEED_BASELINE_WEEKS earlier SAME weekdays, counting only the same-weekdays it
	actually punched on, and **never a day already flagged as broken**. That last
	clause matters more than it looks: without it a branch limping along on two
	punches a day fed those two-punch days back into its own baseline, so after
	about five weeks the median was 2, the group-size floor applied, and the
	branch quietly stopped being judged at all. The alarm went off not because
	anything was fixed but because the rule had learned the fault. Earlier
	findings stayed Open, so HR kept one stale card and never heard another word.

	A shop closed every Monday still has no Monday samples - no holiday list
	involved - so it is never judged on a Monday. And a branch that stays dead
	keeps being flagged until somebody fixes it or the day falls past
	OLD_DAY_LIMIT_DAYS, which is what an alarm should do.

	Two grouped queries for the company. Counts and dates only, never a name.
	"""
	from statistics import median

	start, end = add_days(as_of, -WINDOW_DAYS), add_days(as_of, -1)
	older = {(b, getdate(d)) for b, d in also_days if b and getdate(d) < getdate(start)}
	first = min([getdate(start)] + [d for _b, d in older])
	read_from = add_days(first, -7 * FEED_BASELINE_WEEKS)

	# Days this rule has already called broken, with the normal each was judged
	# against. Two jobs, and the second is the one that matters:
	#
	#   * such a day must not become the normal it is compared against, or a
	#     branch limping on two punches a day teaches the rule that two is fine;
	#   * and when the baseline cannot be computed any more, the normal the
	#     finding was RAISED against is used instead. Without that, a day that
	#     stops being judged produces no finding, and `apply_findings` marks its
	#     record **Cleared** - so a feed that is still dead ends up telling HR it
	#     was fixed. Going quiet would be bad; cancelling the alarm is worse.
	flagged = {}
	for r in frappe.get_all(
		DOCTYPE, filters={"company": company, "rule": "D20",
		                  "status": ["in", ["Open", "Confirmed"]]},
		fields=["alvoraa_branch", "check_date", "people_count"],
		limit_page_length=MAX_ITEMS):
		if r.alvoraa_branch and r.check_date:
			flagged[(r.alvoraa_branch, getdate(r.check_date))] = cint(r.people_count)

	punched = {}
	for r in frappe.db.sql("""
		select c.alvoraa_branch as branch, date(c.time) as day, count(distinct c.employee) as n
		from `tabEmployee Checkin` c
		join `tabEmployee` e on e.name = c.employee
		where e.company = %(company)s
		  and c.alvoraa_branch is not null and c.alvoraa_branch != ''
		  and c.time >= %(read_from)s and c.time < %(end_next)s
		group by c.alvoraa_branch, date(c.time)""",
		{"company": company, "read_from": read_from, "end_next": add_days(end, 1)}, as_dict=True):
		punched[(r.branch, getdate(r.day))] = cint(r.n)
	if not punched:
		# No punches anywhere: this tenant does not take attendance from devices,
		# so there is no feed to lose. D5 still watches the absences.
		return {}

	# A branch-day is judged only while the branch is in use, which its own
	# attendance says. Only the keys of this are used, never the counts. Days before the window are judged only when a record of
	# theirs is still Open, so it can clear.
	clauses = ["a.attendance_date between %(start)s and %(end)s"]
	params = {"company": company, "start": getdate(start), "end": getdate(end)}
	if older:
		clauses.append("a.attendance_date in %(old_days)s")
		params["old_days"] = sorted({d for _b, d in older})
	expected = {}
	for r in frappe.db.sql("""
		select a.alvoraa_branch as branch, a.attendance_date as day,
		       sum(a.status != 'On Leave') as expected
		from `tabAttendance` a
		where a.docstatus = 1 and a.company = %(company)s
		  and a.alvoraa_branch is not null and a.alvoraa_branch != ''
		  and ({clauses})
		group by a.alvoraa_branch, a.attendance_date
	""".format(clauses=" or ".join(clauses)), params, as_dict=True):
		expected[(r.branch, getdate(r.day))] = cint(r.expected)

	out = {}
	for (branch, day), _exp in sorted(expected.items()):
		if day < getdate(start) and (branch, day) not in older:
			continue
		if (branch, day) in holidays:
			continue
		samples = []
		for w in range(1, FEED_BASELINE_WEEKS + 1):
			back = getdate(add_days(day, -7 * w))
			if (branch, back) in holidays or (branch, back) in flagged:
				continue
			if (branch, back) in punched:
				samples.append(punched[(branch, back)])
		normal = int(median(samples)) if len(samples) >= FEED_MIN_SAMPLES else 0
		# A day already flagged keeps at least the normal it was judged against,
		# so it clears when punches come back and not when the baseline runs out.
		normal = max(normal, flagged.get((branch, day), 0))
		if normal < max(cint(minimum), FEED_MIN_NORMAL):
			continue
		n = punched.get((branch, day), 0)
		if n * 100 >= normal * FEED_DROP_PCT:
			continue
		# No expected_count on purpose: the PRIV-10 floor is on `normal`, so a
		# day's own expected figure could be a count of one identifiable person.
		f = _finding("D20", "Punch feed", company, branch, day,
		             checked_in_count=n, people_count=normal)
		out[f["name"]] = f
	return out


def existing_items(company, as_of, rules=DAY_RULES + DAILY_RULES, branches=None):
	"""The records these rules are responsible for: doubtful days inside the window,
	and every leave and leavers record of the company."""
	fields = ["name", "status", "rule", *COUNT_FIELDS]
	out = {}
	base = {"company": company}
	if branches is not None:
		base["alvoraa_branch"] = ["in", list(branches) or [""]]
	day_rules = [r for r in rules if r in DAY_RULES]
	if day_rules:
		# Inside the window, plus every Open record older than it. Without the
		# second half, a doubtful day HR fixed after 35 days stayed Open for ever:
		# on their list, in the "needs review" count, and clearable only by saying
		# the absence was real, which would be untrue.
		for r in frappe.get_all(
			DOCTYPE, filters={**base, "rule": ["in", day_rules]},
			or_filters=[["check_date", ">=", add_days(as_of, -WINDOW_DAYS)], ["status", "=", "Open"]],
			fields=[*fields, "alvoraa_branch", "check_date"], limit_page_length=0):
			out[r.name] = r
	daily = [r for r in rules if r in DAILY_RULES]
	if daily:
		for r in frappe.get_all(DOCTYPE, filters={**base, "rule": ["in", daily]}, fields=fields,
		                        limit_page_length=0):
			out[r.name] = r
	return out


def _open_day_rule_days_before(company, start, branches=None, as_of=None):
	"""(branch, day) of day-rule records still Open from before the window.

	Bounded by OLD_DAY_LIMIT_DAYS. Without that bound a branch whose reader stays
	dead keeps a record Open for ever, and because `read_from` is 42 days before
	the OLDEST day being re-judged, every 06:30 run read one more day of that
	company's punches than the run before it. Six months in, the job was reading
	six months of check-ins. A record past the bound is still returned by
	`existing_items`, so `apply_findings` Clears it rather than leaving it stuck
	Open - it simply stops being re-judged.
	"""
	floor = add_days(getdate(as_of or today()), -OLD_DAY_LIMIT_DAYS)
	filters = {"company": company, "rule": ["in", list(DAY_RULES)], "status": "Open",
	           "check_date": ["between", [floor, add_days(getdate(start), -1)]]}
	if branches is not None:
		filters["alvoraa_branch"] = ["in", list(branches) or [""]]
	return [(r.alvoraa_branch, r.check_date) for r in frappe.get_all(
		DOCTYPE, filters=filters, fields=["alvoraa_branch", "check_date"], limit_page_length=0)]


def _open_day_rule_days(existing, as_of=None):
	"""(branch, day) of every day-rule record still Open, so a day outside the
	window is looked at again and can clear.

	Bounded by OLD_DAY_LIMIT_DAYS, for the reason in `_open_day_rule_days_before`.
	"""
	floor = add_days(getdate(as_of or today()), -OLD_DAY_LIMIT_DAYS)
	return [(r.get("alvoraa_branch"), r.get("check_date")) for r in existing.values()
	        if r.get("rule") in DAY_RULES and r.get("status") == "Open" and r.get("check_date")
	        and getdate(r.get("check_date")) >= floor]


def _save_kept_record(doc):
	"""Save a record on behalf of a System Manager (ALV-729). The one place that skips the role check.

	The DocType gives System Manager read only; write is HR's, for Desk. Now that
	a System Manager is the person who uses Data to review, their re-check and
	their confirm would be refused without this. The gates that matter are
	elsewhere: System Manager only, the caller's company and branch, the kind of
	record, and the controller's own flag check (via_rule_check / via_confirm).
	"""
	doc.flags.ignore_permissions = True
	doc.save(ignore_version=False)


def apply_findings(existing, findings, allow_create, created=None):
	"""Write only the differences. Returns how many records changed.

	`allow_create` is False on HR's page re-check: creating a record there would
	need rights HR does not have, so new findings wait for the morning (D-5).

	`created`, when a list is passed, collects the names of the records this call
	made - what ALV-440 tells HR about. A record that only had its counts changed
	is deliberately not in it: HR has already been told about that finding.
	"""
	changed = 0
	for name, f in findings.items():
		row = existing.get(name)
		if row is None:
			if not allow_create:
				continue
			doc = frappe.get_doc({"doctype": DOCTYPE, **{k: v for k, v in f.items() if k != "name"},
			                      "status": "Open", "first_found_on": now_datetime()})
			doc.flags.via_rule_check = True
			try:
				doc.insert()
				changed += 1
				if created is not None:
					created.append(doc.name)
			except frappe.DuplicateEntryError:
				pass            # another run made it a moment ago
			continue
		if row.status == "Confirmed":
			continue
		if row.status == "Cleared" and not allow_create:
			# Decision D-5: HR opening the page clears records; it never brings one
			# back. A finding that fires again is re-opened by the morning run.
			continue
		counts_differ = any(flt(row.get(k), 2) != flt(f[k], 2) for k in COUNT_FIELDS)
		if row.status == "Cleared" or counts_differ:
			doc = frappe.get_doc(DOCTYPE, name)
			doc.update({k: f[k] for k in COUNT_FIELDS})
			doc.status = "Open"
			doc.flags.via_rule_check = True
			_save_kept_record(doc)
			changed += 1

	for name, row in existing.items():
		if name not in findings and row.status == "Open":
			doc = frappe.get_doc(DOCTYPE, name)
			doc.status = "Cleared"
			doc.flags.via_rule_check = True
			_save_kept_record(doc)
			changed += 1
	return changed


# ── Who may read a finding at all (ALV-440) ───────────────────────────
#
# Both halves, because the house rule in hooks.py says so: "a list filter alone
# leaves /app/<doctype>/<name> open to anyone who guesses a name."
#
# This doctype had neither, and nothing leaked only because every caller in this
# module passes `item_filters` by hand. That is one forgotten argument away from
# a leak, and this slice adds a desk-bell link straight to these records' Desk
# form - so the safe thing becomes the default here instead.
#
# One rule, in one place: `org_figures.hr_scope`, the same one the page, the
# confirm endpoint and the morning alert all use. Administrator and System
# Manager get every company from `permitted_companies`, so they need no special
# case. Anyone with neither HR role nor a company gets nothing.


def _scope_sql(user=None):
	"""The scope as a SQL condition on this doctype. Returns "" for everybody.

	Values are escaped rather than bound: `permission_query_conditions` must
	hand back a finished string, so there is nowhere to put parameters.
	Company AND branch, matched together - one Branch record can serve two
	companies, and a company-wide finding (branch empty) is never location HR's.
	"""
	from alvoraa_portal import org_figures as of

	scope = of.hr_scope(user)
	if scope.not_linked or not scope.companies:
		return "1=0"
	table = "`tab%s`" % DOCTYPE
	companies = ", ".join(frappe.db.escape(c) for c in scope.companies)
	where = "%s.company in (%s)" % (table, companies)
	if scope.branches is not None:
		if not scope.branches:
			return "1=0"
		branches = ", ".join(frappe.db.escape(b) for b in scope.branches)
		# An IN list never matches an empty or NULL branch, which is exactly
		# what is wanted: a company-wide finding has no branch, and it is not
		# location HR's to read. That is the line `item_filters` draws too, and
		# it is the half Frappe's own User Permissions do NOT draw - they let a
		# record with an empty link field through.
		where += " and %s.alvoraa_branch in (%s)" % (table, branches)
	return where


def item_query_conditions(user=None):
	"""Row filter for Data to review records, in Desk, the API and reports."""
	sql = _scope_sql(user)
	return "" if not sql else sql


def item_has_permission(doc, user=None, ptype=None):
	"""The same rule for one record opened by name or through the API - READS only.

	**The third parameter must be called `ptype`.** Frappe calls this with
	`ptype=` and drops any keyword the function does not declare, so under any
	other name it is silently always None and every operation looks like a read.
	This function was first written with `permission_type`, which is exactly what
	happened: the scope test then applied to writes as well, and it broke the
	confirm path in `test_data_review_item_012` - an HR user with no company
	scope could no longer save a record the controller was happy to let them
	save. Red on dev CI, not caught locally because that module was not run.

	Writes are deliberately NOT judged here. They already have a stronger gate
	that this one cannot improve on: the controller refuses every save that does
	not carry `via_rule_check` or `via_confirm`, flags no client can set, and
	`data_review_confirm` checks the caller's scope itself before it saves. The
	hole this hook exists to close is a READ - `/app/<doctype>/<name>` opened by
	guessing a name.
	"""
	from alvoraa_portal import org_figures as of

	if ptype not in (None, "read", "report", "select"):
		return True                      # not ours to judge - see the docstring

	user = user or frappe.session.user
	scope = of.hr_scope(user)
	if scope.not_linked or not scope.companies:
		return False
	if doc.get("company") not in scope.companies:
		return False
	if scope.branches is not None and doc.get("alvoraa_branch") not in scope.branches:
		return False
	return True


# ── Telling HR a finding is new (ALV-440) ────────────────────────────────────

# How many findings a mail spells out before it says "and N more". The first
# morning after this ships, every day of a long-running outage becomes a new
# finding at once - at DTC that is ten Pitampura days plus whatever else - and a
# mail with fifty bullet points is not read any more carefully than no mail.
MAX_IN_MAIL = 12

NOTIFY_FIELDS = ("item_type", "rule", "company", "alvoraa_branch", "check_date",
                 "expected_count", "absent_count", "checked_in_count", "people_count",
                 "affected_count")


def _weekday_date(day):
	"""'Fri 13 Nov'. The weekday is named because the feed rule judges by weekday.

	Built by hand rather than with formatdate, which needs frappe.local.lang: a
	date that raised in here would swallow the whole mail in the guard below.
	"""
	d = getdate(day)
	return "{0} {1} {2}".format(d.strftime("%a"), d.day, d.strftime("%b"))


def _line(r):
	"""One plain sentence for one finding. Counts, dates and place names only."""
	from frappe import _

	where = r.get("alvoraa_branch") or r.get("company")
	if r.rule == "D20":
		return _("{0}, {1}: {2} people punched. This branch normally has about {3} "
		         "on a {4}.").format(where, _weekday_date(r.check_date),
		                             cint(r.checked_in_count), cint(r.people_count),
		                             getdate(r.check_date).strftime("%A"))
	if r.rule == DRIFT_RULE:
		return _("{0}: {1} attendance days for {2} people differ from their flagged punches. {3} "
		         "would change status: {4} would go to Held and {5} are Held now and would not "
		         "be. The rest differ in hours or late and early marks only.").format(
			where, cint(r.affected_count), cint(r.people_count), cint(r.absent_count),
			cint(r.expected_count), cint(r.checked_in_count))
	if r.rule == "D5":
		return _("{0}, {1}: {2} of the {3} people expected are marked absent, and {4} "
		         "punched.").format(where, _weekday_date(r.check_date), cint(r.absent_count),
		                            cint(r.expected_count), cint(r.checked_in_count))
	if r.rule == "D6":
		return _("{0}: only {1} leave requests have been entered this leave year.").format(
			where, cint(r.affected_count))
	if r.rule == "D18-1":
		return _("{0}: {1} people are marked as left with no leaving date.").format(
			where, cint(r.affected_count))
	return _("{0}: nobody has a leaving date in the last 12 months.").format(where)


def _system_managers():
	"""Enabled System Managers with an email address. A handful per tenant, not headcount.

	ALV-729: these, not the HR Managers, are the people who may see Data to review.
	"""
	out = []
	for user in frappe.get_all("Has Role", filters={"role": "System Manager", "parenttype": "User"},
	                           pluck="parent", distinct=True):
		if user in ("Administrator", "Guest"):
			continue
		row = frappe.db.get_value("User", user, ["email", "enabled"], as_dict=True)
		if row and row.enabled and row.email:
			out.append((user, row.email))
	return sorted(set(out))


def _readable_by(rows, user):
	"""The findings this HR user may read, by the SAME rule as their own page.

	It must be the same rule, and `has_permission` is not it. A tenant's Branch
	User Permission rows carry `applicable_for = "Employee"` - that is what
	`org_figures.hr_scope` looks for - and Frappe's
	`permissions.filter_allowed_docs_for_doctype` keeps a row only when
	`applicable_for` is empty or equals the doctype being tested. So asking
	`has_permission` about a finding record filters every one of those rows out,
	leaves the allowed list empty, and skips the check altogether: it answers
	True for every branch and every company. An earlier version of this function
	did exactly that, and a store HR Manager would have been mailed another
	branch's and another company's counts every morning (ALV-440 review).

	Company and branch are matched TOGETHER, as Scope's own docstring requires:
	one Branch record can serve two companies. A finding with no branch is
	company-wide, and location HR never sees one - the same line
	`item_filters` draws, and for the same reason.
	"""
	from alvoraa_portal import org_figures as of

	scope = of.hr_scope(user)
	if scope.not_linked or not scope.companies:
		return []
	return [r for r in rows
	        if r.company in scope.companies
	        and (scope.branches is None or r.get("alvoraa_branch") in scope.branches)]


def tell_hr_about(names):
	"""Tell every System Manager about the findings that are NEW this morning (ALV-440, ALV-729).

	Four rules, each with a test:

	  * **Only what is new.** A mail that arrives every morning whether or not
	    anything happened is filtered within a week, and then the one that
	    mattered is filtered too. A finding whose counts merely changed is not
	    re-sent, and there is no daily "all clear".
	  * **Only what that person may read**, by the same rule as their own page -
	    `_readable_by`, which explains why `has_permission` is not that rule.
	    Somebody with nothing readable is not written to at all.
	  * **Nothing about a person.** Counts, dates, company and branch names.
	    Never an employee, a name or a device (SEC-13, AC-36) - the same rule the
	    findings themselves follow.
	  * **One bad recipient never silences the rest.** The guard is INSIDE the
	    loop. It was outside once, which meant a single failure skipped every
	    later recipient and returned as though it had worked - the same silence
	    this whole ticket exists to end.

	Never raises. It runs after the findings are committed, and a message that
	cannot be sent must not undo them. When there was something to say and
	nothing went out, that is logged: a silent nought is the failure mode that
	let ALV-439 run for a week.
	"""
	try:
		rows = frappe.get_all(DOCTYPE, filters={"name": ["in", list(names)]},
		                      fields=["name", *NOTIFY_FIELDS], limit_page_length=0)
	except Exception as exc:
		_log_alert_failure(exc, len(list(names)))
		return
	if not rows:
		return

	sent = 0
	for user, email in _system_managers():
		try:
			mine = _readable_by(rows, user)
			if not mine:
				continue
			subject, body = _words_for(mine)
			_queue(email, subject, body, mine[0].name)
			sent += 1
		except Exception as exc:
			_log_alert_failure(exc, len(rows))
	if not sent:
		# Not an error - a tenant may simply have no System Manager with a login -
		# but somebody has to be able to find out why nothing arrived.
		_log_alert_failure(None, len(rows), note="nobody to tell")


def _words_for(mine):
	"""The subject and body for one recipient's own findings. No person in either."""
	from frappe import _

	mine.sort(key=lambda r: (r.rule, str(r.get("alvoraa_branch") or ""),
	                         str(r.get("check_date") or "")))
	feed_here = [r for r in mine if r.rule == "D20"]
	if feed_here:
		# The punch feed leads the subject wherever it appears: of everything
		# here it is the one that is still going wrong now. Escaped, because the
		# desk draws a notification's subject as HTML and a Branch name is
		# whatever somebody typed (the body below is escaped for the same reason).
		places = sorted({r.get("alvoraa_branch") or r.company for r in feed_here})
		named = ", ".join(frappe.utils.escape_html(p) for p in places[:3])
		if len(places) > 3:
			named = _("{0} and {1} more").format(named, len(places) - 3)
		subject = _("{0} may have stopped sending punches").format(named)
	elif len(mine) == 1:
		subject = _("1 new thing to check in Data to review")
	else:
		subject = _("{0} new things to check in Data to review").format(len(mine))

	shown, extra = mine[:MAX_IN_MAIL], max(0, len(mine) - MAX_IN_MAIL)
	body = "<p>" + _("Alvora's morning check found this. Open <b>Data to review</b> "
	                 "in the portal to see it in full.") + "</p><ul>" + "".join(
		"<li>" + frappe.utils.escape_html(_line(r)) + "</li>" for r in shown) + "</ul>"
	if extra:
		body += "<p>" + _("And {0} more in Data to review.").format(extra) + "</p>"
	if feed_here:
		body += "<p>" + _("A branch that sends far fewer punches than usual is normally a "
		                  "device that has stopped, not people staying away. Until it is "
		                  "fixed, those days are marked absent and will reach pay.") + "</p>"
	return subject, body


def _log_alert_failure(exc, findings, note=None):
	"""Error type and counts only. A traceback's local values hold counts, and a
	branch name for a scope this log may be read outside (OPS-50, OPS-57)."""
	try:
		frappe.log_error(title=FAILED_ALERT_TITLE, message=json.dumps({
			"error": type(exc).__name__ if exc is not None else None,
			"findings": cint(findings), "note": note}))
	except Exception:
		pass


def _queue(email, subject, body, name):
	"""The desk bell, and a real email.

	Both, because neither is enough on its own. A Notification Log of type
	"Alert" NEVER emails anybody: "Alert" is in Frappe's
	`notification_skip_email_types`, so `is_email_notifications_enabled_for_type`
	returns False before it reads the person's own settings. This module believed
	otherwise for one commit, which would have shipped an alarm that reached only
	HR Managers who happen to open Desk - and "Alvoraa Data Review Item" is not
	in `notices.NOTICE_DOCTYPES`, so the portal bell does not carry it either.
	`announcements.py` had already learned this and sends its own copy; so does
	this.

	The email goes only when email is switched on for the tenant. On every
	production site today it is muted, so the bell is all there is until it is
	unmuted - which is worth knowing rather than discovering.
	"""
	from alvoraa_portal.announcements import email_is_active

	frappe.enqueue(
		"frappe.desk.doctype.notification_log.notification_log.make_notification_logs",
		queue="short",
		doc={"type": "Alert", "subject": subject, "email_content": body,
		     "document_type": DOCTYPE, "document_name": name,
		     "from_user": frappe.session.user},
		users=[email],
		now=frappe.in_test,
		enqueue_after_commit=not frappe.in_test,
	)
	if email_is_active():
		frappe.sendmail(recipients=[email], subject=subject, message=body,
		                reference_doctype=DOCTYPE, reference_name=name,
		                add_unsubscribe_link=0,
		                now=frappe.in_test, queue_separately=False)


# ── Data to review: HR's page (US-4, US-6, SEC-7, SEC-13) ────────────────────

MAX_CONFIRM_ITEMS = 40
CONFIRMS_PER_HOUR = 30     # per user (OPS-40); Frappe's own limiter counts per IP address
# The read half of OPS-40. Opening the page re-checks leave and leavers and saves
# what changed, so it is a write as well as a read - it must not be callable in a
# loop. Generous on purpose: normal use is a handful of opens an hour.
READS_PER_HOUR = 120
STALE_HOURS = 26

ACTIONS = {
	# action -> (what the record says afterwards, the kinds of record it may confirm)
	"absence_real": ("Absence was real", {("Doubtful day", "D5")}),
	# D-2: of the leavers rules, only "nobody left in a year" can be right as it stands.
	"figure_right": ("Figure is right", {("Leave used", "D6"), ("Leavers", "D18-2")}),
}


def _require_system_manager(endpoint):
	from frappe import _

	from hrms.alvoraa_hr_core.access import refuse

	if not may_open_data_review():
		refuse(_("Only a System Manager can open Data to review."), "SEC-7", endpoint)
	try:
		frappe.local.response_headers.set("Cache-Control", "no-store")
	except Exception:
		pass


def _within_hourly_limit(endpoint, per_hour):
	"""A per-user counter in Frappe's cache, for one hour. Cache trouble never blocks HR."""
	from frappe import _

	bucket = now_datetime().strftime("%Y%m%d%H")
	try:
		key = frappe.cache.make_key(f"alvoraa:limit:{endpoint}:{frappe.session.user}:{bucket}")
		used = frappe.cache.incr(key)
		if used == 1:
			frappe.cache.expire(key, 3600)
	except Exception:
		return
	if used > per_hour:
		frappe.throw(_("Too many requests. Wait a minute and try again."),
		             frappe.exceptions.TooManyRequestsError)


def recheck(scope, as_of=None):
	"""OPS-49: re-run the leave and leavers rules for the caller's scope, and save what changed.

	Clears and updates records; never creates one (D-5) - new findings appear at
	06:30. Location HR re-checks only their branches' leavers. Saves go through
	the caller's own permissions.
	"""
	as_of = getdate(as_of or today())
	rules = DAILY_RULES if scope.branches is None else ("D18-1",)
	for company in scope.companies:
		existing = existing_items(company, as_of, rules=rules, branches=scope.branches)
		findings = company_findings(company, 0, as_of, rules=rules, branches=scope.branches,
		                            also_days=_open_day_rule_days(existing, as_of))
		apply_findings(existing, findings, allow_create=False)


def _figures_for_confirming(scope):
	"""The month's attendance without Open doubtful days, and what each one would add back.

	Three queries, however many records there are.
	"""
	from alvoraa_portal import org_figures as of

	period = of.period(scope)
	if not period:
		return None, dict(of.NO_ATTENDANCE), {}
	# Only the percentage is shown here, so the same cheap read as HR Analytics.
	return (period, of.attendance_figures(scope, *period, detail=False),
	        of.open_doubtful_counts(scope, *period))


@frappe.whitelist(methods=["POST"])
@requires_feature("analytics")
def data_review_items():
	"""Figures in the caller's scope that leaders see as "Needs review" or left out.

	Counts, dates, company and branch names only - never an employee (AC-36).
	"""
	import time

	from alvoraa_portal import org_figures as of

	started = time.monotonic()
	_require_system_manager("data_review.data_review_items")
	_within_hourly_limit("data_review.data_review_items", READS_PER_HOUR)
	scope = of.hr_scope()
	if scope.not_linked:
		return {"not_linked": True}

	try:
		recheck(scope)
	except Exception as e:
		# The re-check only clears records; if it fails, HR still gets the list as
		# the morning left it. Error type only, as for the job.
		frappe.log_error(title="Data to review re-check failed",
		                 message=json.dumps({"stage": "page re-check", "error": type(e).__name__}))

	rows = frappe.get_list(
		DOCTYPE, filters=item_filters(scope, status="Open"),
		fields=["name", "item_type", "rule", "company", "alvoraa_branch", "check_date", "first_found_on",
		        *COUNT_FIELDS],
		# NEWEST first, so that if MAX_ITEMS is ever reached in a wide outage the
		# days left out are the oldest, not the ones HR most needs to see. The
		# cards below sort their own days back into order, so nothing on screen
		# reads backwards.
		order_by="check_date desc", limit_page_length=MAX_ITEMS)
	rows.sort(key=lambda r: (str(r.get("check_date") or ""), r.rule,
	                         str(r.get("alvoraa_branch") or "")))

	period, base, left_out = _figures_for_confirming(scope)
	leave = of.leave_figures(scope) if any(r.rule == "D6" for r in rows) else {"by_company": {}}
	whole_company = scope.branches is None

	cards = []
	# Doubtful days: one card per company and set of dates, naming the branches.
	by_branch = {}
	for r in rows:
		if r.rule == "D5":
			by_branch.setdefault((r.company, r.alvoraa_branch), []).append(r)
	by_dates = {}
	for (company, branch), items in sorted(by_branch.items()):
		dates = tuple(str(i.check_date) for i in items)
		by_dates.setdefault((company, dates), []).append((branch, items))
	for (company, dates), groups in by_dates.items():
		items = [i for _branch, group in groups for i in group]
		absent = [100.0 * i.absent_count / i.expected_count for i in items if i.expected_count]
		checked = [100.0 * i.checked_in_count / i.expected_count for i in items if i.expected_count]
		cards.append({
			"kind": "doubtful", "company": company, "branches": [b for b, _group in groups],
			"dates": list(dates), "items": [i.name for i in items],
			"absent_pct": [flt(min(absent), 0), flt(max(absent), 0)] if absent else None,
			"checked_in_pct": flt(max(checked), 0) if checked else None,
			"found_on": str(min(i.first_found_on for i in items)),
			"figure_without": base["rate"],
			"figure_with": of.rate_with(base, [left_out[i.name] for i in items if i.name in left_out]),
			"can_confirm": True,
		})
	# ALV-440: one card per branch whose feed looks dead, naming its days.
	by_feed = {}
	for r in rows:
		if r.rule == "D20":
			by_feed.setdefault((r.company, r.alvoraa_branch), []).append(r)
	for (company, branch), items in sorted(by_feed.items()):
		items.sort(key=lambda i: i.check_date)
		cards.append({
			"kind": "feed", "company": company, "branch": branch,
			"dates": [str(i.check_date) for i in items], "items": [i.name for i in items],
			"punched": max(cint(i.checked_in_count) for i in items),
			"normal": max(cint(i.people_count) for i in items),
			"found_on": str(min(i.first_found_on for i in items)),
			"can_confirm": False,
		})

	# ALV-573: one card per company. Counts only; the days themselves are listed by
	# `flag_drift.preview`, which an administrator runs, because they name people.
	for r in rows:
		if r.rule == DRIFT_RULE:
			cards.append({
				"kind": "drift", "company": r.company, "items": [r.name], "days": r.affected_count,
				"people": r.people_count, "to_held": r.expected_count,
				"status_changes": r.absent_count, "from_held": r.checked_in_count,
				"found_on": str(r.first_found_on), "can_confirm": False,
			})

	for r in rows:
		if r.rule == "D6":
			cards.append({
				"kind": "leave", "company": r.company, "items": [r.name],
				"requests": r.affected_count, "people": r.people_count, "days_allocated": r.days_allocated,
				"used_pct": (leave["by_company"].get(r.company) or {}).get("used_pct"),
				"found_on": str(r.first_found_on), "can_confirm": whole_company,
			})
		elif r.rule in ("D18-1", "D18-2"):
			cards.append({
				"kind": "leavers", "rule": r.rule, "company": r.company, "branch": r.alvoraa_branch,
				"items": [r.name], "people": r.affected_count, "found_on": str(r.first_found_on),
				"can_confirm": r.rule == "D18-2" and whole_company,
			})

	last = frappe.db.get_single_value(SETTINGS, "last_checks_run_on", cache=False)
	stale = not last or (now_datetime() - frappe.utils.get_datetime(last)).total_seconds() > STALE_HOURS * 3600
	of.log_if_slow("data_review_items", scope, started)
	return {
		"not_linked": False,
		"scope": scope.kind,
		"whole_company": whole_company,
		"open_count": len(rows),
		"last_checked": str(last) if last else None,
		"stale": bool(stale),
		"period": {"from": str(period[0]), "to": str(period[1])} if period else None,
		"cards": cards,
	}


@frappe.whitelist(methods=["POST"])
@requires_feature("analytics")
def data_review_confirm(items=None, action=None):
	"""HR confirms that an absence was real, or that a figure is right (US-4, SEC-13).

	All or nothing: every record must be Open, in the caller's scope, writable by
	them and of the kind the action is for - otherwise nothing is saved. Rows are
	locked while they are checked, so two HR people confirming at once cannot both
	succeed. Each saved record keeps who, when, and the figure before and after.
	"""
	import time

	from frappe import _

	from alvoraa_portal import org_figures as of
	from hrms.alvoraa_hr_core.access import refuse

	endpoint = "data_review.data_review_confirm"
	started = time.monotonic()
	_require_system_manager(endpoint)

	if isinstance(items, str):
		items = frappe.parse_json(items) if items.strip().startswith("[") else [items]
	if (not isinstance(items, list) or not items or len(items) > MAX_CONFIRM_ITEMS
	        or not all(isinstance(i, str) and i for i in items) or action not in ACTIONS):
		frappe.throw(_("Choose what you are confirming, then try again."))
	_within_hourly_limit(endpoint, CONFIRMS_PER_HOUR)

	scope = of.hr_scope()

	def refused():
		# One message whether the record is missing, someone else's or the wrong
		# kind: the answer must not reveal what exists outside the caller's scope.
		refuse(_("You cannot confirm this item. It may belong to another branch or company."),
		       "SEC-13", endpoint, DOCTYPE)

	if scope.not_linked:
		refused()

	confirmation, kinds = ACTIONS[action]
	docs = []
	for name in sorted(set(items)):       # one lock order, so two requests cannot deadlock
		if not frappe.db.exists(DOCTYPE, name):
			refused()
		doc = frappe.get_doc(DOCTYPE, name, for_update=True)
		if doc.company not in scope.companies:
			refused()
		if scope.branches is not None and doc.alvoraa_branch not in scope.branches:
			# Location HR: their branches only, and never a company-wide record.
			refused()
		if (doc.item_type, doc.rule) not in kinds:
			refused()
		if doc.status != "Open":
			frappe.throw(_("This has already been confirmed, or the data was fixed. "
			               "Open Data to review again to see what is left."))
		docs.append(doc)

	figures = {}
	if action == "absence_real":
		_period, base, left_out = _figures_for_confirming(scope)
		with_all = of.rate_with(base, [left_out[d.name] for d in docs if d.name in left_out])
		figures = {d.name: (base["rate"], with_all) for d in docs}
	elif any(d.rule == "D6" for d in docs):
		by_company = of.leave_figures(scope)["by_company"]
		figures = {d.name: (None, (by_company.get(d.company) or {}).get("used_pct"))
		           for d in docs if d.rule == "D6"}

	now = now_datetime()
	for doc in docs:
		without, with_ = figures.get(doc.name, (None, None))
		doc.update({"status": "Confirmed", "confirmation": confirmation,
		            "confirmed_by": frappe.session.user, "confirmed_on": now,
		            "figure_without": without, "figure_with": with_})
		doc.flags.via_confirm = True
		_save_kept_record(doc)

	of.log_if_slow("data_review_confirm", scope, started, items=len(docs))
	return {"ok": True, "confirmed": len(docs)}
