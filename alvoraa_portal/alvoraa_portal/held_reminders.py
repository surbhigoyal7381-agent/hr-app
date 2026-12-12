"""Slice 104, Part 1: one standing notice a day for a person who has held days they can still fix.

One row per person in Notification Log (type Alert, so Frappe never emails it), renewed in place each
morning and deleted when nothing is left. The words are fixed sentences with dates only: no name, amount,
reason or supervisor. A day is left out when the person cannot fix it any more: the scans already pair, a
request is waiting, approved leave covers it, or it is a holiday. Nothing here reads or writes money."""
import logging

import frappe
from frappe import _
from frappe.utils import add_days, add_months, get_first_day, getdate, nowdate

from alvoraa_portal import held_day
from alvoraa_portal.payroll_rules_apply import aside_filter, fold_repeat_scans, shift_day

ROW_DOCTYPE = "Attendance"                # a real DocType the link field accepts; not Employee or ToDo (Desk's own rows) and not Attendance Request (the inbox's)
MARKER = "held-days-employee"            # document_name: how a reminder row is told from Desk's own
SUP_MARKER = "held-days-supervisor"      # the supervisor's one row (Part 2): counts only, no names
MARKERS = (MARKER, SUP_MARKER)
LINK = "/hrms-employee?held=me"          # built here from constants, never taken from a row
SUP_LINK = "/hrms-employee?held=team"
WINDOW_DAYS = 92                         # the same look-back as the supervisor's list (held_team.PERIOD_DAYS)
CHUNK = 200
SHOWN_DATES = 3
JOB = "alvoraa_portal.held_reminders.run_company"


def _log():
	"""The job's logger, turned up to INFO so its one line is actually written (PRIV-7, ALV-391).

	Frappe starts every logger at ERROR in our images, so a bare `.info` is thrown away without a word.
	This is the fix `hrms.alvoraa_hr_core.access.security_logger` applies to the security log, here for
	this one logger. Built at call time, not at import: the logger is per site and cached in `frappe.loggers`."""
	logger = frappe.logger("held_reminders", allow_site=True)
	if logger.getEffectiveLevel() > logging.INFO:
		logger.setLevel(logging.INFO)
	return logger


def enqueue_daily():
	"""The cron entry (default queue): only queues one job per company on the long queue."""
	for company in frappe.get_all("Company", pluck="name"):
		frappe.enqueue(JOB, queue="long", timeout=900, job_id="held-reminders::" + company,
		               deduplicate=True, company=company)


def _settings(company):
	"""(on, since): read fresh from the database, never from the cached document. On needs both the
	hold switch and the reminder switch, and a start date."""
	row = frappe.db.get_value("Company", company,
	                          [held_day.SWITCH, held_day.REMIND, held_day.REMIND_FROM], as_dict=True)
	if not row or not row[held_day.SWITCH] or not row[held_day.REMIND] or not row[held_day.REMIND_FROM]:
		return False, None
	return True, getdate(row[held_day.REMIND_FROM])


def pay_date(day, pay_day):
	"""The day payroll runs for a held day: the payroll day of the next month. None when none is set."""
	if not pay_day:
		return None
	return add_days(get_first_day(add_months(getdate(day), 1)), pay_day - 1)


def hand_over(day, pay_day):
	"""The date a held day moves to the supervisor: 5 days before payroll. None when no payroll day is set.
	Dates only, never subtracting from a day number (AC-33)."""
	paid = pay_date(day, pay_day)
	return add_days(paid, -5) if paid else None


def _short(d):
	return "%d %s" % (d.day, d.strftime("%b"))


def handed_over(days_by_person, pay_day, today):
	"""{person: [days already past their hand-over date]}, people with none left out. Empty without a payroll day."""
	out = {}
	for who, days in days_by_person.items():
		late = [d for d in days if pay_day and hand_over(d, pay_day) <= today]
		if late:
			out[who] = late
	return out


def supervisor_line(people, days, first_day, pay_day, today):
	"""AC-34 and the D-1 default: 'Pay runs 8 Dec. 3 people, 4 days need a time from you.' and, once payroll has
	run, 'Pay ran 8 Dec. ... still need a time from you.'"""
	paid = pay_date(first_day, pay_day)
	who = _("1 person") if people == 1 else _("{0} people").format(people)
	what = _("1 day") if days == 1 else _("{0} days").format(days)
	if paid >= today:
		return _("Pay runs {0}. {1}, {2} need a time from you.").format(_short(paid), who, what)
	return _("Pay ran {0}. {1}, {2} still need a time from you.").format(_short(paid), who, what)


def _dates_text(dates):
	"""'4, 7 and 9 Nov' for up to three days; '4, 7, 9 Nov and 3 more' for more. A run across two
	months names the month on each date."""
	shown = dates[:SHOWN_DATES]
	one_month = len({(d.year, d.month) for d in shown}) == 1
	parts = [str(d.day) if one_month else "%d %s" % (d.day, d.strftime("%b")) for d in shown]
	tail = " " + shown[-1].strftime("%b") if one_month else ""
	if len(dates) > SHOWN_DATES:
		return ", ".join(parts) + tail + " " + _("and {0} more").format(len(dates) - SHOWN_DATES)
	if len(parts) == 1:
		return parts[0] + tail
	return ", ".join(parts[:-1]) + " " + _("and") + " " + parts[-1] + tail


def sentences(dates, pay_day=None, today=None, asked=0):
	"""(the one line, the sheet's two lines) for a person's fixable days. The date is named only while
	it is still ahead (or today); after it, or with no payroll day set, the sentence has none."""
	today = getdate(today or nowdate())
	text = _dates_text(dates)
	n = len(dates)
	line = (_("1 day not paid yet: {0}.") if n == 1 else _("{0} days not paid yet: {1}.")).format(*([text] if n == 1 else [n, text]))
	if asked:
		# After the hand-over date, with a supervisor who can be reached (AC-20): they are asked, and the person still may.
		line = (_("Your supervisor has been asked to help with 1 day not paid yet.") if asked == 1
		        else _("Your supervisor has been asked to help with {0} days not paid yet.").format(asked)) + " " + _("You can still add the time yourself.")
		return line, _('The machine has one scan for these days, so we cannot pay them yet. If the machine failed, '
		               'choose "Machine not working" when you send the time.') + "\n" + _("Days: {0}.").format(text)
	by = hand_over(dates[0], pay_day)
	if by and by >= today:
		line += " " + _("Add the missing time by {0}.").format("%d %s" % (by.day, by.strftime("%b")))
	else:
		line += " " + _("Add the missing time.")
	body = (_('The machine has one scan for these days, so we cannot pay them yet. If the machine failed, '
	          'choose "Machine not working" when you send the time.') + "\n" + _("Days: {0}.").format(text))
	return line, body


def fixable_days(company, employees, since, today=None):
	"""{employee: [date, ...]} oldest first, for the Held days these people can still fix. Everything is
	read in batches for the whole list, so the statement count follows the number of holiday lists and
	not the number of people. Each rule is the one the screens use (held_team, held_day)."""
	today = getdate(today or nowdate())
	if not employees:
		return {}
	start = max(getdate(since), add_days(today, -WINDOW_DAYS))
	held = frappe.get_all("Attendance", filters={"employee": ("in", employees), "company": company, "docstatus": 1,
	                      "status": held_day.HELD, "attendance_date": ("between", [start, today])},
	                      fields=["employee", "attendance_date", "shift"], order_by="attendance_date asc",
	                      limit_page_length=0)
	if not held:
		return {}
	who = {e.name: e for e in frappe.get_all("Employee", filters={"name": ("in", list({r.employee for r in held})),
	       "status": "Active", "user_id": ("is", "set")}, fields=["name", "user_id"])}
	held = [r for r in held if r.employee in who]
	if not held:
		return {}
	first, last = held[0].attendance_date, held[-1].attendance_date
	names = list(who)

	waiting = {(r.employee, getdate(r.from_date)) for r in frappe.get_all(
		"Attendance Request", filters={"employee": ("in", names), "docstatus": 0,
		                               "alvoraa_review_status": ("not in", ["Declined", "Withdrawn"])},
		fields=["employee", "from_date"], limit_page_length=0)}
	leave = frappe.get_all("Leave Application", filters={"employee": ("in", names), "docstatus": 1, "status": "Approved",
	                       "from_date": ("<=", last), "to_date": (">=", first)},
	                       fields=["employee", "from_date", "to_date"], limit_page_length=0)
	holidays = _holidays(company, names, first, last, today)

	scans = {}
	for p in frappe.get_all("Employee Checkin", filters={"employee": ("in", names), **aside_filter(),
	                        "time": ("between", [f"{first} 00:00:00", f"{add_days(last, 1)} 23:59:59"])},
	                        fields=["employee", "time", "log_type", "shift_start", "shift_end"], order_by="time asc",
	                        limit_page_length=0):
		scans.setdefault((p.employee, shift_day(p)), []).append(p)

	out = {}
	for r in held:
		day = getdate(r.attendance_date)
		if (r.employee, day) in waiting or str(day) in holidays.get(r.employee, ()):
			continue
		if any(l.employee == r.employee and getdate(l.from_date) <= day <= getdate(l.to_date) for l in leave):
			continue
		if r.shift:
			count = len(fold_repeat_scans(scans.get((r.employee, str(day)), []), day))
			if count >= 2 and count % 2 == 0:     # held_day.paired_already: nothing is missing
				continue
		out.setdefault(r.employee, []).append(day)
	return out


def _holidays(company, employees, first, last, today):
	"""{employee: set of 'YYYY-MM-DD'}. The person's own list as of today, else the company's, which is
	what held_day._holidays reads, but with one read of the assignments and one read of each distinct
	list instead of about three statements per person."""
	from hrms.utils.holiday_list import get_holiday_dates_between

	rows = frappe.get_all("Holiday List Assignment", filters={"assigned_to": ("in", employees + [company]),
	                      "docstatus": 1, "from_date": ("<=", today)},
	                      fields=["assigned_to", "holiday_list"], order_by="from_date asc", limit_page_length=0)
	latest = {r.assigned_to: r.holiday_list for r in rows}     # the newest from_date wins
	lists = {}
	for emp in employees:
		name = latest.get(emp) or latest.get(company)
		if name and name not in lists:
			lists[name] = {str(d) for d in get_holiday_dates_between(name, first, last)}
	return {emp: lists.get(latest.get(emp) or latest.get(company), set()) for emp in employees}


D3_START = "Your supervisor added "      # the fixed start of the employee's notice; how our rows are told by their words
GROOMING_LINK = "/hrms-employee?grooming="   # opens the employee's own Attendance month at a day (portal.js, slice 066)


def _insert(user, line, body, document_name, link):
	"""The one place this module writes a notice. Type Alert, so Frappe never emails it. ignore_permissions because
	no role may create a Notification Log: the system writes it for the person."""
	frappe.get_doc({"doctype": "Notification Log", "type": "Alert", "for_user": user, "subject": line, "title": line,
	                "description": body, "document_type": ROW_DOCTYPE, "document_name": document_name,
	                "link": link}).insert(ignore_permissions=True)


def is_told_text(subject):
	return str(subject or "").startswith(D3_START)


def tell_employee(req):
	"""D3 (AC-43): one row for the employee when somebody else files a missing time for their held day. `req` has
	name, employee, owner, alvoraa_missing_time, from_date. The subject names nobody; the supervisor's name is
	only in the sheet. The row's document_name is the request, so a missing one can be found (AC-44). Safe to
	call twice: a request that already has a row gets none."""
	user = frappe.db.get_value("Employee", req["employee"], "user_id")
	if not user or frappe.db.exists("Notification Log", {"document_type": ROW_DOCTYPE, "document_name": req["name"]}):
		return False
	from frappe.utils import get_time
	when = get_time(req["alvoraa_missing_time"]).strftime("%I:%M %p").lstrip("0")
	day = getdate(req["from_date"])
	who = frappe.db.get_value("Employee", {"user_id": req["owner"]}, "employee_name") or _("Your supervisor")
	line = D3_START + _("{0} for {1}. HR will decide. Tell HR if this is wrong.").format(when, _short(day))
	body = _("{0} added {1} for {2}. If this is not right, say so on the day and HR will see it.").format(who, when, _short(day))
	_insert(user, line, body, req["name"], GROOMING_LINK + str(day))
	return True


def _repair_told(company, today):
	"""The morning job makes the D3 row a failed write left out (AC-44): requests of the last 3 days that carry a
	time somebody else added, with no row. HR's own filings are not told here (held_day._filed_by_hr)."""
	reqs = frappe.get_all("Attendance Request", filters={"company": company, "docstatus": ("<", 2),
	                      "alvoraa_missing_time": ("is", "set"), "creation": (">=", add_days(today, -3)),
	                      "alvoraa_review_status": ("not in", ["Declined", "Withdrawn"])},
	                      fields=["name", "employee", "owner", "alvoraa_missing_time", "from_date"], limit_page_length=0)
	if not reqs:
		return 0
	user_of = dict(frappe.get_all("Employee", filters={"name": ("in", list({r.employee for r in reqs}))},
	                              fields=["name", "user_id"], as_list=True))
	made = 0
	for r in reqs:
		if r.owner == user_of.get(r.employee) or held_day._filed_by_hr(r.owner, user_of.get(r.employee)):
			continue
		frappe.db.savepoint("held_told")
		try:
			made += 1 if tell_employee(r) else 0
		except Exception:
			frappe.db.rollback(save_point="held_told")
			frappe.log_error(title="Held notice repair failed", reference_doctype="Attendance Request", reference_name=r.name)
	return made


def _rows_for(users, marker=MARKER):
	"""{user: [Notification Log rows, newest first]} for one of our markers."""
	out = {}
	for r in frappe.get_all("Notification Log", filters={"for_user": ("in", users), "document_type": ROW_DOCTYPE,
	                        "document_name": marker}, fields=["name", "for_user", "subject", "description", "creation"],
	                        order_by="creation desc", limit_page_length=0):
		out.setdefault(r.for_user, []).append(r)
	return out


def _put(user, line, body, rows, today, marker=MARKER):
	"""Write, renew or leave one person's row. Returns 'written', 'renewed' or 'kept'. A second run on the same
	day, with nothing changed, writes nothing."""
	link = LINK if marker == MARKER else SUP_LINK
	mine = rows.get(user) or []
	for extra in mine[1:]:                      # a duplicate (a race, a hand edit): keep the newest only
		frappe.db.delete("Notification Log", {"name": extra.name})
	if not mine:
		_insert(user, line, body, marker, link)
		return "written"
	row = mine[0]
	if row.subject == line and row.description == body and getdate(row.creation) == today:
		return "kept"
	now = frappe.utils.now()
	# creation moves too: the feed sorts by it and the Home card prints "Today" from it, and Frappe clears
	# rows older than 180 days. set_value with a dict writes any column.
	frappe.db.set_value("Notification Log", row.name, {"subject": line, "title": line, "description": body,
	                    "link": link, "read": 0, "creation": now, "modified": now}, update_modified=False)
	return "renewed"


def _delete_rows(users, markers=MARKERS):
	if users:
		frappe.db.delete("Notification Log", {"for_user": ("in", users), "document_type": ROW_DOCTYPE,
		                                      "document_name": ("in", list(markers))})


def run_company(company):
	"""One company's morning pass. Safe to run twice and safe to kill: the end state is the same."""
	from alvoraa_portal.attendance_correction import manager_on_behalf_on

	today = getdate(nowdate())
	on, since = _settings(company)
	people = frappe.get_all("Employee", filters={"company": company, "user_id": ("is", "set")},
	                        fields=["name", "user_id", "status", "reports_to"], limit_page_length=0)
	users = [p.user_id for p in people]
	if not on:
		_delete_rows(users)         # AC-26: a switched-off company has no reminders left
		frappe.db.commit()
		return
	pay_day = held_day.payroll_day(company)
	handing = bool(pay_day) and manager_on_behalf_on()      # no payroll day, or managers switched off: nobody is handed anything
	boss = {p.name: p.user_id for p in people if p.status == "Active"}
	counts = dict(written=0, renewed=0, kept=0, deleted=0, failed=0)
	handed = {}                  # {supervisor employee: {report: [days]}}, built from the same pass
	complete = True
	for i in range(0, len(people), CHUNK):
		if not _settings(company)[0]:         # the switch is read again before every chunk
			complete = False
			break
		chunk = people[i:i + CHUNK]
		days = fixable_days(company, [p.name for p in chunk], since, today)
		rows = _rows_for([p.user_id for p in chunk])
		late = handed_over(days, pay_day, today) if handing else {}
		for p in chunk:
			frappe.db.savepoint("held_person")      # one person's error must not undo the others in this chunk
			try:
				mine = days.get(p.name)
				if mine:
					reachable = p.name in late and p.reports_to in boss
					if reachable:
						handed.setdefault(p.reports_to, {})[p.name] = late[p.name]
					line, body = sentences(mine, pay_day, today, asked=len(late[p.name]) if reachable else 0)
					counts[_put(p.user_id, line, body, rows, today)] += 1
				elif rows.get(p.user_id):
					_delete_rows([p.user_id], (MARKER,))
					counts["deleted"] += 1
			except Exception:
				counts["failed"] += 1
				frappe.db.rollback(save_point="held_person")
				frappe.log_error(title="Held reminder failed", reference_doctype="Employee", reference_name=p.name)
		frappe.db.commit()
	if complete:
		_supervisor_rows(people, boss, handed, pay_day, today, counts)
		counts["told"] = _repair_told(company, today)
		frappe.db.commit()
	_log().info("held_reminders company=%s written %d, renewed %d, kept %d, deleted %d, failed %d, told %d",
	         company, counts["written"], counts["renewed"], counts["kept"], counts["deleted"], counts["failed"], counts.get("told", 0))


def _supervisor_rows(people, boss, handed, pay_day, today, counts):
	"""One row per supervisor, counts only. A supervisor with nothing handed over has any old row deleted."""
	sups = [p.user_id for p in people if p.status == "Active"]
	rows = _rows_for(sups, SUP_MARKER)
	for emp, reports in handed.items():
		try:
			earliest = min(d for days in reports.values() for d in days)
			line = supervisor_line(len(reports), sum(len(d) for d in reports.values()), earliest, pay_day, today)
			counts[_put(boss[emp], line, "", rows, today, SUP_MARKER)] += 1
		except Exception:
			counts["failed"] += 1
			frappe.log_error(title="Held reminder failed", reference_doctype="Employee", reference_name=emp)
	keep = {boss[e] for e in handed}
	stale = [u for u in rows if u not in keep]
	if stale:
		_delete_rows(stale, (SUP_MARKER,))
		counts["deleted"] += len(stale)


def strip_for(company, direct):
	"""The line above a supervisor's held list (AC-36): their direct reports' handed-over days, the same rule as the
	notice. None when there is no payroll day, nothing is handed over, or the reminder is off."""
	on, since = _settings(company)
	pay_day = held_day.payroll_day(company)
	if not (on and pay_day and direct):
		return None
	today = getdate(nowdate())
	late = handed_over(fixable_days(company, list(direct), since, today), pay_day, today)
	if not late:
		return None
	line = supervisor_line(len(late), sum(len(d) for d in late.values()), min(d for ds in late.values() for d in ds), pay_day, today)
	return line + " " + _("Each time goes to HR to decide.")


def close_counts(company, people, today=None):
	"""(days, people, with_hr, with_supervisor, not_sent) for HR's one line (AC-46), counts only. `people` are the
	company's Employee rows (name, reports_to, status, user_id) that HR looks after. The three buckets are
	disjoint: an open request is with HR; no request, hand-over reached and a reachable supervisor is with the
	supervisor; every other held day is not sent (no supervisor, before hand-over, or no payroll day)."""
	from alvoraa_portal.attendance_correction import manager_on_behalf_on

	today = getdate(today or nowdate())
	since = add_days(today, -WINDOW_DAYS)
	pay_day = held_day.payroll_day(company)
	handing = bool(pay_day) and manager_on_behalf_on()
	active = {p.name for p in people if p.status == "Active" and p.user_id}
	hr = sup = rest = 0
	seen = set()
	for i in range(0, len(people), CHUNK):
		chunk = people[i:i + CHUNK]
		names = [p.name for p in chunk]
		waiting = frappe.get_all("Attendance Request", filters={"employee": ("in", names), "docstatus": 0,
		                         "alvoraa_review_status": ("not in", ["Declined", "Withdrawn"]),
		                         "alvoraa_missing_time": ("is", "set"), "from_date": ("between", [since, today])},
		                         fields=["employee"], limit_page_length=0)
		hr += len(waiting)
		seen.update(w.employee for w in waiting)
		days = fixable_days(company, names, since, today)
		late = handed_over(days, pay_day, today) if handing else {}
		boss = {p.name: p.reports_to for p in chunk}
		for who, mine in days.items():
			seen.add(who)
			reachable = who in late and boss.get(who) in active
			n = len(late[who]) if reachable else 0
			sup += n
			rest += len(mine) - n
	return hr + sup + rest, len(seen), hr, sup, rest


def refresh_after_filing(doc, method=None):
	"""Attendance Request after_insert. Fixing the last fixable day changes the person's row in the same
	request. It never blocks the filing: a failure is logged by request name and swallowed."""
	if not doc.get("alvoraa_for_held_day"):
		return
	try:
		frappe.db.savepoint("held_refresh")
		company = frappe.db.get_value("Employee", doc.employee, ["company", "user_id"], as_dict=True)
		on, since = _settings(company.company) if company else (False, None)
		if not (on and company.user_id):
			return
		today = getdate(nowdate())
		mine = fixable_days(company.company, [doc.employee], since, today).get(doc.employee)
		rows = _rows_for([company.user_id])
		if mine:
			line, body = sentences(mine, held_day.payroll_day(company.company), today)
			_put(company.user_id, line, body, rows, today)
		elif rows.get(company.user_id):
			_delete_rows([company.user_id])
	except Exception:
		frappe.db.rollback(save_point="held_refresh")
		frappe.log_error(title="Held reminder refresh failed", reference_doctype="Attendance Request", reference_name=doc.name)
