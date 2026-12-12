"""Slice 104, Part 1: one standing notice a day for a person who has held days they can still fix.

One row per person in Notification Log (type Alert, so Frappe never emails it), renewed in place each
morning and deleted when nothing is left. The words are fixed sentences with dates only: no name, amount,
reason or supervisor. A day is left out when the person cannot fix it any more: the scans already pair, a
request is waiting, approved leave covers it, or it is a holiday. Nothing here reads or writes money."""
import frappe
from frappe import _
from frappe.utils import add_days, add_months, get_first_day, getdate, nowdate

from alvoraa_portal import held_day
from alvoraa_portal.payroll_rules_apply import aside_filter, fold_repeat_scans, shift_day

ROW_DOCTYPE = "Attendance"                # a real DocType the link field accepts; not Employee or ToDo (Desk's own rows) and not Attendance Request (the inbox's)
MARKER = "held-days-employee"            # document_name: how a reminder row is told from Desk's own
LINK = "/hrms-employee?held=me"          # built here from a constant, never taken from a row
WINDOW_DAYS = 92                         # the same look-back as the supervisor's list (held_team.PERIOD_DAYS)
CHUNK = 200
SHOWN_DATES = 3
JOB = "alvoraa_portal.held_reminders.run_company"
log = frappe.logger("held_reminders", allow_site=True)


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


def hand_over(day, pay_day):
	"""The date a held day moves to the supervisor: the payroll day of the next month, minus 5 days. None
	when no payroll day is set. Dates only, never subtracting from a day number (AC-33)."""
	if not pay_day:
		return None
	return add_days(add_days(get_first_day(add_months(getdate(day), 1)), pay_day - 1), -5)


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


def sentences(dates, pay_day=None, today=None):
	"""(the one line, the sheet's two lines) for a person's fixable days. The date is named only while
	it is still ahead (or today); after it, or with no payroll day set, the sentence has none."""
	today = getdate(today or nowdate())
	text = _dates_text(dates)
	n = len(dates)
	line = (_("1 day not paid yet: {0}.") if n == 1 else _("{0} days not paid yet: {1}.")).format(*([text] if n == 1 else [n, text]))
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


def _rows_for(users):
	"""{user: [Notification Log rows, newest first]} for our marker only."""
	out = {}
	for r in frappe.get_all("Notification Log", filters={"for_user": ("in", users), "document_type": ROW_DOCTYPE,
	                        "document_name": MARKER}, fields=["name", "for_user", "subject", "description", "creation"],
	                        order_by="creation desc", limit_page_length=0):
		out.setdefault(r.for_user, []).append(r)
	return out


def _put(user, dates, pay_day, rows, today):
	"""Write, renew or leave one person's row. Returns 'written', 'renewed' or 'kept'. A second run on the same
	day, with nothing changed, writes nothing."""
	line, body = sentences(dates, pay_day, today)
	mine = rows.get(user) or []
	for extra in mine[1:]:                      # a duplicate (a race, a hand edit): keep the newest only
		frappe.db.delete("Notification Log", {"name": extra.name})
	if not mine:
		frappe.get_doc({"doctype": "Notification Log", "type": "Alert", "for_user": user, "subject": line,
		                "title": line, "description": body, "document_type": ROW_DOCTYPE, "document_name": MARKER,
		                "link": LINK}).insert(ignore_permissions=True)
		return "written"
	row = mine[0]
	if row.subject == line and row.description == body and getdate(row.creation) == today:
		return "kept"
	now = frappe.utils.now()
	# creation moves too: the feed sorts by it and the Home card prints "Today" from it, and Frappe clears
	# rows older than 180 days. set_value with a dict writes any column.
	frappe.db.set_value("Notification Log", row.name, {"subject": line, "title": line, "description": body,
	                    "link": LINK, "read": 0, "creation": now, "modified": now}, update_modified=False)
	return "renewed"


def _delete_rows(users):
	if users:
		frappe.db.delete("Notification Log", {"for_user": ("in", users), "document_type": ROW_DOCTYPE,
		                                      "document_name": MARKER})


def run_company(company):
	"""One company's morning pass. Safe to run twice and safe to kill: the end state is the same."""
	today = getdate(nowdate())
	on, since = _settings(company)
	people = frappe.get_all("Employee", filters={"company": company, "user_id": ("is", "set")},
	                        fields=["name", "user_id", "status"], limit_page_length=0)
	users = [p.user_id for p in people]
	if not on:
		_delete_rows(users)         # AC-26: a switched-off company has no reminders left
		frappe.db.commit()
		return
	pay_day = held_day.payroll_day(company)
	counts = dict(written=0, renewed=0, kept=0, deleted=0, failed=0)
	for i in range(0, len(people), CHUNK):
		if not _settings(company)[0]:         # the switch is read again before every chunk
			break
		chunk = people[i:i + CHUNK]
		days = fixable_days(company, [p.name for p in chunk], since, today)
		rows = _rows_for([p.user_id for p in chunk])
		for p in chunk:
			frappe.db.savepoint("held_person")      # one person's error must not undo the others in this chunk
			try:
				mine = days.get(p.name)
				if mine:
					counts[_put(p.user_id, mine, pay_day, rows, today)] += 1
				elif rows.get(p.user_id):
					_delete_rows([p.user_id])
					counts["deleted"] += 1
			except Exception:
				counts["failed"] += 1
				frappe.db.rollback(save_point="held_person")
				frappe.log_error(title="Held reminder failed", reference_doctype="Employee", reference_name=p.name)
		frappe.db.commit()
	log.info("held_reminders company=%s written %d, renewed %d, kept %d, deleted %d, failed %d",
	         company, counts["written"], counts["renewed"], counts["kept"], counts["deleted"], counts["failed"])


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
			_put(company.user_id, mine, held_day.payroll_day(company.company), rows, today)
		elif rows.get(company.user_id):
			_delete_rows([company.user_id])
	except Exception:
		frappe.db.rollback(save_point="held_refresh")
		frappe.log_error(title="Held reminder refresh failed", reference_doctype="Attendance Request", reference_name=doc.name)
