"""Slice 086: a manager sends the missing times for their direct reports' held days to HR.

Four calls, and nothing else (the first two are 086, the last two are slice 096). `held_days` reads the Held days of the caller's direct reports that nobody
has asked HR about yet. `send_held` files up to 50 of them in one POST, one request per day, each through
`attendance_correction.raise_for_report` - the door that already owns the reason rule, the filing window,
the tenant switch and the stamp - so nothing about a request is decided here. HR decides each request as
before (087). No DocType, field, setting or job is added.

`bulk_days` and `send_bulk` (slice 096) do the same for Absent days: one request per person, over up to
7 days, up to 20 people in one POST, each row through the same `raise_for_report`.

What this file adds is only what was missing: the scope check on every row (SEC-1), two refusals for a
time that cannot be right (not yet happened; In/Out that disagrees with the time), and the lock that makes
a double send file one request (SEC-5).
"""

import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_datetime, get_first_day, getdate, now_datetime, nowdate

import alvoraa_portal.attendance_correction as ac
import alvoraa_portal.held_day as held_day
import alvoraa_portal.held_reminders as held_reminders
import alvoraa_portal.punch_fix as punch_fix
import hrms.alvoraa_hr_core.access as access
from alvoraa_portal.field_app_limits import SELF_KEY, _limited
from alvoraa_portal.payroll_rules_apply import aside_filter, fold_repeat_scans, shift_day  # the one day rule

REQUEST = "Attendance Request"
ATTENDANCE = "Attendance"
CHECKIN = "Employee Checkin"
MAX_ROWS = 50
# Slice 096's bulk fix never carries more than 20 in one send (Surbhi, 4 Dec 2026, kept on 13 Dec 2026).
# Slice 104 made the held-day send a per-company number (default 50). A company may lower both by lowering
# that number; it can never raise the bulk fix above this 20.
BULK_FIX_MAX = 20
REASON_MAX = 500
KEYS = ("employee", "date", "time", "in_or_out", "reason")   # the only five things a row may say

NOT_YOURS = _("Not sent. This person is not one of your direct reports.")


def _team():
	"""(manager's Employee, their direct reports) or (None, []) when this caller has no team to act for.
	One reading of the reporting line, used for the list and for every row of a send (SEC-1)."""
	me = ac._employee_for(frappe.session.user)
	if not me or not ac.manager_on_behalf_on():
		return None, []
	return me, ac._reports_to(me.name, deep=False)


def _open_filters(employee, date):
	"""A request that is still waiting for HR on this day: a draft that is not Declined or Withdrawn
	(087 lets a declined or withdrawn draft be replaced, so it does not hide the day)."""
	return {"employee": employee, "from_date": getdate(date), "docstatus": 0,
	        "alvoraa_review_status": ("not in", list(ac.DONE_STATES))}


@frappe.whitelist()
def held_days(day=None, start=0):
	"""The Held days of the caller's direct reports that have no open request, for this month.

	Opens on every day of the month together; the day box narrows it to one day.

	Read-only; nothing here is cached. Queries: attendance, open requests, shifts, punches - four, however
	many rows, and the Held filter runs on the Attendance query before any punch is read (OPS-53)."""
	me, direct = _team()
	if not me:
		return {"nobody": True, "rows": [], "days": [], "total": 0, "hold_on": False}
	if not direct:
		return {"nobody": True, "rows": [], "days": [], "total": 0, "hold_on": held_day._switch_on(me.company)}

	today = getdate(nowdate())
	month_start = getdate(get_first_day(today))   # this month only (Surbhi, 18 Dec 2026)
	held = frappe.get_all(
		ATTENDANCE,
		filters={"employee": ("in", direct), "status": held_day.HELD, "docstatus": 1,
		         "attendance_date": ("between", [month_start, today])},
		fields=["employee", "employee_name", "attendance_date", "shift", "company"],
		order_by="attendance_date desc, employee_name asc", limit_page_length=2000)
	waiting = {(r.employee, str(r.from_date)) for r in frappe.get_all(
		REQUEST, filters={"employee": ("in", direct), "docstatus": 0,
		                  "alvoraa_review_status": ("not in", list(ac.DONE_STATES))},
		fields=["employee", "from_date"], limit_page_length=5000)}
	held = [r for r in held if (r.employee, str(r.attendance_date)) not in waiting]

	counts = {}
	for r in held:
		counts[str(r.attendance_date)] = counts.get(str(r.attendance_date), 0) + 1
	days = [{"date": d, "count": n} for d, n in counts.items()]   # latest first, as read
	if day and day != "all":
		try:
			day = str(getdate(day))
		except Exception:
			frappe.throw(_("That day was not understood. Reload the page and try again."))
	# Opens on the whole month (Surbhi, 18 Dec 2026): the manager sees every held day at once and
	# narrows with the day box, rather than landing on one day and having to find the box.
	chosen = day if day else "all"
	scope = held if chosen == "all" else [r for r in held if str(r.attendance_date) == chosen]
	begin = max(0, cint(start))
	page = scope[begin:begin + MAX_ROWS]

	return {"nobody": False, "hold_on": held_day._switch_on(me.company), "day": chosen, "days": days,
	        "total": len(scope), "start": begin, "page_length": MAX_ROWS, "send_cap": held_day.bulk_cap(me.company),
	        "strip": held_reminders.strip_for(me.company, direct), "rows": _shaped(page),
	        "from": str(month_start), "to": str(today)}


def _shaped(page):
	"""What the screen draws for each row, and nothing more (PRIV-3): the name, the day, the shift and the
	counted punches as a time and where it came from. No GPS, photo, login, email or reason."""
	if not page:
		return []
	emps = sorted({r.employee for r in page})
	dates = sorted(str(r.attendance_date) for r in page)
	punches = {}
	for p in frappe.get_all(
			CHECKIN,
			filters={"employee": ("in", emps), **aside_filter(),
			         "time": ("between", [f"{dates[0]} 00:00:00", f"{add_days(dates[-1], 1)} 23:59:59"])},
			fields=["employee", "time", "log_type", "device_id", "shift_start", punch_fix.ADDED],
			order_by="time asc", limit_page_length=20000):
		punches.setdefault((p.employee, shift_day(p)), []).append(p)

	shift_names = sorted({r.shift for r in page if r.shift})
	shifts = {s.name: s for s in frappe.get_all(
		"Shift Type", filters={"name": ("in", shift_names)}, fields=["name", "start_time", "end_time"])} \
		if shift_names else {}

	# PRIV-1 (ALV-490 r2): whether the "printed on the monthly notice" line is true for this row's company.
	from alvoraa_portal.register_notice import notices_are_on
	notice = {c: notices_are_on(c) for c in {r.company for r in page}}
	out = []
	for r in page:
		day = str(r.attendance_date)
		logs = fold_repeat_scans(punches.get((r.employee, day), []), day)  # ALV-355: as the engine counts
		sh = shifts.get(r.shift)
		out.append({
			"employee": r.employee, "employee_name": r.employee_name, "date": day,
			"notice_on": bool(notice.get(r.company)),
			"shift": {"start": held_day._as_time(sh.start_time).strftime("%H:%M"),
			          "end": held_day._as_time(sh.end_time).strftime("%H:%M")} if sh else None,
			"punches": [{"time": get_datetime(p.time).strftime("%H:%M"),
			             "m": punch_fix._mins(p.time, day), "source": punch_fix._source(p)} for p in logs],
			# The page's one guess, for the question only: a lone OUT means the arrival is missing. The
			# server never reads it - it works the kind out from the time (`send_held`).
			"single_is_out": len(logs) == 1 and logs[0].log_type == "OUT",
		})
	return out


def _refusal_of(error):
	"""The words an error already carries, with no markup."""
	frappe.clear_messages()
	# Only real tags (`<b>`, `</b>`): the sentence of ALV-436 holds a plain "< and >" that must stay.
	return re.sub(r"</?[a-zA-Z][^>]*>", "", str(error)).strip()


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30, window=3600, message=_("Too many sends. Please wait a while."))
def send_held(rows=None):
	"""File up to 50 held-day times for the caller's direct reports, one request per day.

	Each row says five things: `employee`, `date`, `time`, `in_or_out`, `reason`. Anything else on a row
	is not read. Each row runs in its own savepoint, so a refused row leaves no document and the others
	still go. The answer has one entry per row, with a sentence when it was not sent."""
	try:
		rows = frappe.parse_json(rows) if isinstance(rows, str) else rows
	except Exception:
		frappe.throw(_("The days could not be read. Reload the page and try again."))
	if not isinstance(rows, list) or not rows:
		frappe.throw(_("There is nothing to send. Type a time and a reason for at least one day."))
	me, direct = _team()
	if not me:
		frappe.throw(_("You cannot send held days for anybody. Your organisation may not let managers, "
		               "or you may not be an active employee. Ask HR to fix these days."), frappe.PermissionError)
	# The manager's own company sets the limit, read once, before any row is touched (slice 104).
	cap = held_day.bulk_cap(me.company)
	if len(rows) > cap:
		frappe.throw(_("{0} at most in one send.").format(cap))
	team = set(direct)

	clean = []
	for r in rows:
		r = r if isinstance(r, dict) else {}
		clean.append({k: (r.get(k) if isinstance(r.get(k), str) else "") for k in KEYS})
	# Sorted by person and day, so two sends that overlap take their locks in the same order.
	order = sorted(range(len(clean)), key=lambda i: (clean[i]["employee"], clean[i]["date"]))
	answers, seen, stopped = {}, set(), False
	faults = []
	for i in order:
		row = clean[i]
		answer = {"employee": row["employee"], "date": row["date"], "ok": False}
		answers[i] = answer
		if stopped:
			answer["sentence"] = _("Not sent. The office was busy with something else. Reload the page, then send again.")
			continue
		key = (row["employee"], row["date"])
		if key in seen:
			answer["sentence"] = _("Not sent. Already waiting with HR.")
			continue
		seen.add(key)
		if row["employee"] not in team:
			# One fixed sentence and no name, whoever the row names (SEC-1).
			access.log_refusal("SEC-1", "held_team.send_held", "Employee", row["employee"][:140])
			answer["sentence"] = NOT_YOURS
			continue
		# End the transaction BEFORE the day-row lock, so the plain duplicate read below starts a fresh
		# snapshot and sees any request another manager filed and committed while this send waited.
		frappe.db.commit()
		frappe.db.savepoint("held_row")
		try:
			answer["request"] = _file_one(row, len(clean))
			# Filed for good before the next row: a later deadlock cannot take it back, so the answer
			# may say "sent" (AC-32), and locks are held for one row only.
			frappe.db.commit()
			answer["ok"] = True
		except (frappe.ValidationError, frappe.PermissionError) as e:
			_undo_row()
			answer["sentence"] = _("Not sent.") + " " + _refusal_of(e)
		except (frappe.QueryTimeoutError, frappe.QueryDeadlockError) as e:
			# A lock wait: stop here, keep what already went, say so for the rest (OPS-56).
			_undo_row()
			frappe.clear_messages()
			answer["sentence"] = _("Not sent. The office was busy with something else. Reload the page, then send again.")
			faults.append(type(e).__name__)
			stopped = True
		except Exception as e:
			_undo_row()
			frappe.clear_messages()
			answer["sentence"] = _("Could not send this one. Nothing was filed for it. Try again.")
			faults.append(type(e).__name__)

	results = [answers[i] for i in range(len(clean))]
	sent = sum(1 for a in results if a["ok"])
	if faults:
		# One entry for the whole call: counts, the manager's id and the kind of fault. Never a reason,
		# a time or a name (PRIV-2, OPS-60).
		frappe.log_error(
			title="Held days send: a fault",
			message="manager %s, %d rows, %d sent, %d not sent, first fault %s" % (
				me.name, len(results), sent, len(results) - sent, faults[0]))
	return {"results": results, "sent": sent, "not_sent": len(results) - sent}


def _undo_row():
	"""Undo this row. After a deadlock InnoDB has already rolled the whole transaction back and the savepoint is
	gone (error 1305), so fall back to a plain rollback. Earlier rows were committed, so only this row is lost."""
	try:
		frappe.db.rollback(save_point="held_row")
	except Exception:
		frappe.db.rollback()


def _file_one(row, n):
	"""One row, inside its savepoint. Returns the request's name or throws the sentence."""
	employee, date = row["employee"], row["date"]
	try:
		day = getdate(date)
	except Exception:
		frappe.throw(_("That day was not understood. Reload the page and try again."))
	if day > getdate(nowdate()):
		frappe.throw(_("You cannot send a time for a day that has not happened yet."))
	if not row["time"]:
		frappe.throw(_("Enter the time first."))
	if len(row["reason"]) > REASON_MAX:
		frappe.throw(_("Keep the reason to {0} characters.").format(REASON_MAX))
	if row["in_or_out"] not in ("IN", "OUT"):
		frappe.throw(_("Say whether the missing punch was in or out."))

	# THE LOCK (SEC-5). Two sends at once for one day: the second waits on the day row until the first has
	# filed. `send_held` committed just before this row, so the plain duplicate read below starts a fresh
	# snapshot after the lock and SEES the first one's request. It is not a locking read: on a table with no
	# index on `employee` a locking read would lock every request on the site and deadlock two managers (M-1).
	# The person's own lock first (the same one `send_bulk` and the one-person filing take), so the order is
	# always Employee, then the day row, and a one-person filing of this Held day waits for this send.
	frappe.db.get_value("Employee", employee, "name", for_update=True)
	att = punch_fix.day_row(employee, date, for_update=True)
	if not att or att.status != held_day.HELD:
		frappe.throw(_("This day is no longer held. A machine punch or HR may have fixed it. "
		               "Reload the page to see where it stands."))
	if frappe.db.get_value(REQUEST, _open_filters(employee, date), "name"):
		frappe.throw(_("Already waiting with HR."))

	try:
		log_type, _label, when = punch_fix.derive(employee, date, row["time"])
	except Exception:
		frappe.throw(_("That time was not understood. Enter it like 18:30."))
	shown = punch_fix.say_time(when)
	if when > now_datetime():
		frappe.throw(_("It is only {0} now, so {1} has not happened yet. Enter the time the person really left.").format(
			punch_fix.say_time(now_datetime()), shown))
	if log_type != row["in_or_out"]:
		now_is, sent_is = (_("an arrival") if log_type == "IN" else _("a leaving"),
		                   _("an arrival") if row["in_or_out"] == "IN" else _("a leaving"))
		frappe.throw(_("{0} fits as {1}, not {2}, next to the punches already on this day. Pick the time "
		               "again and check it.").format(shown, now_is, sent_is))

	# Blank lines are collapsed: 088 prints only the text before the first blank line, so a blank line
	# in the manager's reason would cut it short on the employee's notice (security F1).
	reason = re.sub(r"\s*\n\s*", "\n", row["reason"]).strip()
	# The "One of n" line goes AFTER a blank line, so it is never part of the reason that 088 prints.
	# A blank reason is passed on as it is: `raise_for_report` refuses it with its own sentence.
	explanation = (reason + "\n\n" + _("One of {0} days sent together.").format(n)) if reason and n > 1 else reason
	# Slice 191: inside `bulk_row()` so a no-login row is refused with the several-people sentence. A held row
	# skips the range rules that flag also switches on (`not held` at attendance_correction 3072).
	with ac.bulk_row():
		out = ac.raise_for_report(employee=employee, from_date=date, explanation=explanation,
		                          missing_time=row["time"], missing_log=log_type)
	return out["name"]


# ── slice 096: the same days for several people ──────────────────────────────

BULK_MAX_DAYS = ac.RANGE_MAX_DAYS
BULK_KEYS = ("employee", "from_date", "to_date", "reason", "explanation")   # the only five things a row may say
FAULT_TITLE = "Bulk attendance fix send: a fault"
BUSY = _("Not sent. The office was busy with something else. Reload the page, then send again.")


def _bulk_dates(from_date, to_date):
	"""The two days, checked the same way the form checks them, or a plain sentence."""
	try:
		first, last = getdate(from_date), getdate(to_date or from_date)
	except Exception:
		frappe.throw(_("That day was not understood. Reload the page and try again."))
	if last < first:
		frappe.throw(_("The last day cannot be before the first day."))
	if last > getdate(nowdate()):
		frappe.throw(_("You cannot raise a correction for a day that has not happened yet."))
	if (last - first).days + 1 > BULK_MAX_DAYS:
		frappe.throw(_("{0} days at most in one request. The last day you can pick is {1}. "
		               "For more days, send a second request.").format(
			BULK_MAX_DAYS, ac._say_day(add_days(first, BULK_MAX_DAYS - 1))))
	return first, last


def _bulk_fix_cap(company):
	"""Slice 096's bulk fix: the company's number, but never more than 20 (Surbhi, 4 and 13 Dec 2026).
	The held-day send above uses the company's number as it stands (default 50). One function, so the list
	and the send can never offer different numbers."""
	return min(held_day.bulk_cap(company), BULK_FIX_MAX)


@frappe.whitelist()
def bulk_days(from_date=None, to_date=None, start=0):
	"""Who among the caller's direct reports has an Absent day in these dates, and what stands in the way.

	Read-only, never cached, no name in the arguments. One response carries the held count too (AC-30).
	Queries: team, attendance, open requests (three, however many people). Nothing but id, name, kind and
	dates goes out (AC-28): no leave type, login, email, location, photo or reason."""
	me, direct = _team()
	if not me or not direct:
		return {"nobody": True, "rows": [], "total": 0, "not_listed": 0, "held_count": 0, "first_held_day": None}
	first, last = _bulk_dates(from_date, to_date)

	days = frappe.get_all(
		ATTENDANCE,
		filters={"employee": ("in", direct), "docstatus": 1, "status": ("in", ["Absent", held_day.HELD]),
		         "attendance_date": ("between", [first, last])},
		fields=["employee", "employee_name", "attendance_date", "status"],
		order_by="employee_name asc, attendance_date asc", limit_page_length=0)
	waiting = frappe.get_all(
		REQUEST, filters={"employee": ("in", direct), "docstatus": 0,
		                  "alvoraa_review_status": ("not in", list(ac.DONE_STATES)),
		                  "from_date": ("<=", last), "to_date": (">=", first)},
		fields=["employee", "from_date"], order_by="from_date asc", limit_page_length=0)
	waiting_from = {}
	for w in waiting:
		waiting_from.setdefault(w.employee, w.from_date)
	# Held days the Held view would list: no open request STARTING on that day (the 086 rule), AC-70.
	open_held_day = {(w.employee, str(w.from_date)) for w in waiting}

	people, held_count, first_held = {}, 0, None
	for r in days:
		p = people.setdefault(r.employee, {"employee": r.employee, "employee_name": r.employee_name,
		                                   "absent": [], "held": []})
		day = str(r.attendance_date)
		if r.status == "Absent":
			p["absent"].append(day)
		else:
			p["held"].append(day)
			if (r.employee, day) not in open_held_day:
				held_count += 1
				first_held = day if not first_held or day < first_held else first_held
	listed = []
	for p in people.values():
		if not p["absent"]:
			continue          # held only: not listed here, but counted above
		kind = "held" if p["held"] else "waiting" if p["employee"] in waiting_from else "fix"
		row = {"employee": p["employee"], "employee_name": p["employee_name"], "kind": kind,
		       "dates": p["absent"], "held_dates": p["held"]}
		if kind == "waiting":
			row["waiting_day"] = str(max(first, getdate(waiting_from[p["employee"]])))
		listed.append(row)
	begin = max(0, cint(start))
	return {"nobody": False, "from": str(first), "to": str(last), "total": len(listed), "start": begin,
	        "page_length": MAX_ROWS, "send_cap": _bulk_fix_cap(me.company),
	        "rows": listed[begin:begin + MAX_ROWS],
	        "not_listed": len(direct) - len(listed), "held_count": held_count, "first_held_day": first_held}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10, window=3600, message=_("Too many sends. Please wait a while."))
def send_bulk(rows=None):
	"""File one request per person, up to 20 people, each over up to 7 days.

	A row says five things: `employee`, `from_date`, `to_date`, `reason`, `explanation`; anything else is
	not read. Every row goes through `raise_for_report` (inside `ac.bulk_row()`, so a one-day row gets
	the same strict rules as a range) after the scope check and the day-row lock. Each row commits alone."""
	try:
		rows = frappe.parse_json(rows) if isinstance(rows, str) else rows
	except Exception:
		frappe.throw(_("The people could not be read. Reload the page and try again."))
	if not isinstance(rows, list) or not rows:
		frappe.throw(_("There is nothing to send. Tick at least one person and give a reason."))
	me, direct = _team()
	if not me:
		access.log_refusal("SEC-1", "held_team.send_bulk")    # a manager who has left, or an organisation that switched this off
		frappe.throw(_("You cannot send for anybody. Your organisation may not let managers, "
		               "or you may not be an active employee. Ask HR to fix these days."), frappe.PermissionError)
	cap = _bulk_fix_cap(me.company)
	if len(rows) > cap:
		frappe.throw(_("{0} at most in one send.").format(cap))
	team = set(direct)

	clean = []
	for r in rows:
		r = r if isinstance(r, dict) else {}
		clean.append({k: (r.get(k) if isinstance(r.get(k), str) else "") for k in BULK_KEYS})
	order = sorted(range(len(clean)), key=lambda i: (clean[i]["employee"], clean[i]["from_date"]))
	answers, seen, stopped, faults = {}, set(), False, []
	for i in order:
		row = clean[i]
		answer = {"employee": row["employee"], "ok": False}
		answers[i] = answer
		if stopped:
			answer["sentence"] = BUSY
			continue
		if row["employee"] in seen:
			answer["sentence"] = _("Not sent. Already waiting with HR.")
			continue
		if row["employee"] not in team:
			access.log_refusal("SEC-1", "held_team.send_bulk", "Employee", row["employee"][:140])
			answer["sentence"] = NOT_YOURS
			continue
		frappe.db.commit()
		frappe.db.savepoint("held_row")
		try:
			answer["request"] = _file_bulk_row(row, len(clean))
			frappe.db.commit()
			answer["ok"] = True
			seen.add(row["employee"])       # only a filed row makes the person "waiting"; a refused one does not
		except (frappe.ValidationError, frappe.PermissionError) as e:
			_undo_row()
			answer["sentence"] = _("Not sent.") + " " + _refusal_of(e)
		except (frappe.QueryTimeoutError, frappe.QueryDeadlockError) as e:
			_undo_row()
			frappe.clear_messages()
			answer["sentence"] = BUSY
			faults.append(type(e).__name__)
			stopped = True
		except Exception as e:
			_undo_row()
			frappe.clear_messages()
			answer["sentence"] = _("Could not send this one. Nothing was filed for it. Try again.")
			faults.append(type(e).__name__)

	results = [answers[i] for i in range(len(clean))]
	sent = sum(1 for a in results if a["ok"])
	if faults:
		# Counts, the manager's id and the kind of fault. Never a reason, a date or a name (PRIV-2).
		frappe.log_error(
			title=FAULT_TITLE,
			message="manager %s, %d rows, %d sent, %d not sent, first fault %s" % (
				me.name, len(results), sent, len(results) - sent, faults[0]))
	return {"results": results, "sent": sent, "not_sent": len(results) - sent}


def _file_bulk_row(row, n):
	"""One person, inside its savepoint. Returns the request's name or throws the sentence."""
	employee = row["employee"]
	first, last = _bulk_dates(row["from_date"], row["to_date"])
	if len(row["reason"]) > REASON_MAX or len(row["explanation"]) > REASON_MAX:
		frappe.throw(_("Keep the reason to {0} characters.").format(REASON_MAX))
	# THE LOCK, taken BEFORE any plain read: the person's Employee row. A second send for the same person
	# waits here until the first has committed, and only then reads anything, so the duplicate read below
	# starts a fresh snapshot and SEES the first one's request. A plain read first would fix an older
	# snapshot (REPEATABLE READ) that cannot see it. One lock per person, whatever the days. Not a locking
	# read on Attendance Request (no index on `employee`, so it would lock the whole table).
	frappe.db.get_value("Employee", employee, "name", for_update=True)
	absent = frappe.get_all(
		ATTENDANCE, filters={"employee": employee, "docstatus": 1, "status": "Absent",
		                     "attendance_date": ("between", [first, last])},
		fields=["attendance_date"], order_by="attendance_date asc", limit_page_length=1)
	if not absent:
		frappe.throw(_("There is nothing to fix for this person on these days."))
	if frappe.db.get_value(REQUEST, {**_open_filters(employee, first), "from_date": ("<=", last),
	                                 "to_date": (">=", first)}, "name"):
		frappe.throw(_("Already waiting with HR. Someone sent a request for this day a moment ago, "
		               "so nothing more is needed."))
	reason = re.sub(r"\s*\n\s*", "\n", row["explanation"]).strip()
	explanation = (reason + "\n\n" + ac.batch_line(n)) if reason and n > 1 else reason
	with ac.bulk_row():
		out = ac.raise_for_report(employee=employee, from_date=str(first), to_date=str(last),
		                          reason=row["reason"], explanation=explanation)
	return out["name"]
