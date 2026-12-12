"""Slice 096 · test round 3: the edge cases the first two rounds left as gaps (04-test-report.md, "Coverage"),
written for `08-test-cases.md`. Each class names the AC it proves. Fixtures are the build file's
(`test_bulk_fix_096.BulkCase`, which is 086's): people are made the way the app makes them.

One test is still marked `expectedFailure` (the P3 blank-line defect). The other two defects found by this round
were fixed on 4 Dec 2026 and their markers are gone. A marked test states what the spec says, fails for the reason
written in its docstring, and turns into an "unexpected success" the day somebody fixes the code. They are not hidden: the
defect list is in `04-test-report.md` (round 3).
"""

import json
import threading
import unittest
from datetime import date
from unittest.mock import patch

import frappe
from frappe.utils import add_days, add_months, get_first_day, getdate, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_team, punch_fix
from alvoraa_portal.tests import test_bulk_fix_096 as b

REQUEST, ATT, FIX = b.REQUEST, b.ATT, b.FIX


def setUpModule():
	b.setUpModule()


def _rows(case, people, first, last, text="The reader was down"):
	return json.dumps([{"employee": p, "from_date": str(first), "to_date": str(last), "reason": FIX,
	                    "explanation": text} for p in people])


class EdgeCase(b.BulkCase):
	"""BulkCase plus the few helpers more than one class here needs."""

	def bulk(self, first, last, start=0, user=None):
		frappe.set_user(user or self.boss_email)
		try:
			return held_team.bulk_days(from_date=str(first), to_date=str(last), start=start)
		finally:
			frappe.set_user("Administrator")

	def send_rows(self, rows, user=None):
		frappe.set_user(user or self.boss_email)
		try:
			return held_team.send_bulk(rows=rows)
		finally:
			frappe.set_user("Administrator")

	def days(self, first, n):
		return [str(add_days(first, i)) for i in range(n)]

	def list_with_days_off(self, emp, name, offs, weekly=False):
		"""A Holiday List with these days off, assigned to the employee the v16 way (Holiday List Assignment)."""
		frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": name,
		                "from_date": add_days(nowdate(), -400), "to_date": add_days(nowdate(), 400),
		                "holidays": [{"holiday_date": d, "description": "096 edge day off", "weekly_off": 1 if weekly else 0}
		                             for d in offs]}).insert(ignore_permissions=True)
		return name

	def assign_list(self, emp, name):
		frappe.get_doc({"doctype": "Holiday List Assignment", "applicable_for": "Employee", "assigned_to": emp,
		                "holiday_list": name, "from_date": add_days(nowdate(), -300)}).insert(ignore_permissions=True).submit()

	def approve(self, name):
		frappe.set_user(self.hr)
		try:
			ac.decide(name, 1, None, punch_fix.seen_token(frappe.get_doc(REQUEST, name)))
		finally:
			frappe.set_user("Administrator")

	def status(self, emp, day):
		return frappe.db.get_value(ATT, {"employee": emp, "attendance_date": day, "docstatus": 1}, "status")


# ── AC-31: paging ─────────────────────────────────────────────────────────────

class TestThePagesOfTheList(EdgeCase):
	"""AC-31. The page size is 50, so the real thing is tested with a page of 2 (the constant is read when the call runs):
	five people, three pages, nobody twice, nobody lost, and a start outside the list is safe."""

	def test_every_person_is_on_exactly_one_page_and_a_start_outside_the_list_is_safe(self):
		people = [self.a, self.b] + [self.report(x) for x in ("C", "D", "E")]
		for p in people:
			self.absent(p, self.first)
		with patch.object(held_team, "MAX_ROWS", 2):
			pages = {s: self.bulk(self.first, self.first, start=s) for s in (0, 2, 4, 6)}
			odd = [self.bulk(self.first, self.first, start=s) for s in (-3, "abc", None)]
		self.assertEqual([len(pages[s]["rows"]) for s in (0, 2, 4, 6)], [2, 2, 1, 0])
		self.assertEqual({pages[s]["total"] for s in pages}, {5}, "the total is the same on every page")
		seen = [r["employee"] for s in (0, 2, 4) for r in pages[s]["rows"]]
		self.assertEqual(sorted(seen), sorted(people), "somebody was twice on the pages, or on none")
		self.assertEqual(pages[2]["start"], 2)
		for page in odd:             # a start below 0 or not a number is read as 0, never an error
			self.assertEqual([r["employee"] for r in page["rows"]], [r["employee"] for r in pages[0]["rows"]])


# ── AC-24: the words ──────────────────────────────────────────────────────────

class TestTheWordsAreKeptWhole(EdgeCase):
	"""AC-24: 'blank lines are collapsed so 088 cannot cut it short'. The employee's card and the monthly notice read the
	words up to the first blank line (`punch_fix._reason_of`)."""

	def test_a_send_collapses_blank_lines_so_the_whole_reason_is_read(self):
		self.absent(self.a, self.first)
		self.absent(self.b, self.first)
		text = "First line\n\n\n   \nSecond line"
		out = self.send_rows(_rows(self, [self.a, self.b], self.first, self.first, text))
		self.assertEqual(out["sent"], 2, out)
		stored = frappe.db.get_value(REQUEST, {"employee": self.a}, "explanation")
		self.assertEqual(punch_fix._reason_of(stored), "First line\nSecond line")
		self.assertIn("\n\nOne of 2 sent together.", stored)

	def test_a_reason_of_only_blank_lines_is_refused_with_the_say_why_sentence(self):
		self.absent(self.a, self.first)
		self.absent(self.b, self.first)
		out = self.send_rows(_rows(self, [self.a, self.b], self.first, self.first, "  \n \n"))
		self.assertEqual(out["sent"], 0)
		self.assertTrue(all("Say why" in r["sentence"] for r in out["results"]), out)

	@unittest.expectedFailure
	def test_the_month_page_form_for_a_run_of_days_collapses_blank_lines_too(self):
		"""DEFECT (P3). `raise_for_report` stores the manager's words as typed, so a blank line in them ends what the
		employee's card (`_reason_of`, punch_fix.py:838) and the notice read: "Second line" is lost. Only `send_bulk`
		collapses blank lines (held_team.py:478). AC-24 says 'Given a range' and the month page's range goes this way."""
		self.absent_run(self.a, self.first, add_days(self.first, 2))
		req = self.file(self.a, self.first, add_days(self.first, 2), text="First line\n\nSecond line")["name"]
		stored = frappe.db.get_value(REQUEST, req, "explanation")
		self.assertIn("Second line", punch_fix._reason_of(stored) or "")


# ── AC-22, AC-17, AC-19, AC-14: month and year boundaries ─────────────────────

def _boundary(kind):
	"""A range of 6 days that crosses a month end, or a year end, wholly in the past whatever today is."""
	today = getdate(nowdate())
	if kind == "month":
		edge = get_first_day(add_months(today, -1))                    # the 1st of last month
	else:
		edge = date(today.year, 1, 1)                                  # the latest 1 Jan whose 3rd day is already past
		if add_days(edge, 2) >= today:
			edge = date(today.year - 1, 1, 1)
	return add_days(edge, -3), add_days(edge, 2), edge


class TestRangesThatCrossAMonthOrYearEnd(EdgeCase):
	def test_a_run_over_a_month_end_is_listed_filed_once_and_counts_in_the_month_it_starts(self):
		self.h.set_switch(1, limit=1)
		first, last, edge = _boundary("month")
		emp, _ = self.staff("Mth")
		self.absent_run(emp, str(first), str(last))
		self.absent(emp, str(add_days(edge, 3)))
		self.absent(emp, str(add_days(first, -2)))
		listed = {r["employee"]: r for r in self.bulk(first, last)["rows"]}
		self.assertEqual(listed[emp]["dates"], self.days(first, 6), "the list drops or doubles a day over the month end")
		out = self.send_rows(_rows(self, [emp], first, last))
		self.assertEqual(out["sent"], 1, out)
		req = frappe.get_doc(REQUEST, out["results"][0]["request"])
		self.assertEqual((str(req.from_date), str(req.to_date)), (str(first), str(last)))
		# AC-22: it counts ONCE, in the month of its first day. The next month is still free; the first month is used up.
		self.file(emp, add_days(edge, 3), add_days(edge, 3))
		self.refused(lambda: self.file(emp, add_days(first, -2), add_days(first, -2)), "has used the 1 requests a month")

	def test_a_run_over_a_year_end_is_filed_and_a_slip_that_ends_on_31_dec_refuses_only_its_own_days(self):
		first, last, edge = _boundary("year")                                   # 29 Dec to 3 Jan
		emp, _ = self.staff("Yr")
		self.absent_run(emp, str(first), str(last))
		b._raw_slip(emp, self.h.company, date(edge.year - 1, 12, 1), date(edge.year - 1, 12, 31))
		said = self.refused(lambda: self.file(emp, first, last), "is already on a final salary slip")
		self.assertIn(str(edge.year - 1), said, "the sentence names the first paid day, with its year")
		self.assertEqual(self.count(emp), 0)
		self.file(emp, edge, last)                                              # 1 to 3 Jan is after the slip: filed
		self.assertEqual(self.count(emp), 1)

	def test_a_run_of_days_off_over_a_year_end_is_said_in_words_with_both_months(self):
		first, last, edge = _boundary("year")
		emp, _ = self.staff("YrOff")
		name = self.list_with_days_off(emp, "ALV096 Edge Year " + self.h.tag, [str(add_days(edge, -1)), str(edge)])
		self.assign_list(emp, name)
		said = self.refused(lambda: self.file(emp, add_days(edge, -1), edge), "is a day off or leave, so there is nothing to fix")
		self.assertIn("Every day from 31 Dec to 1 Jan is a day off or leave", said)


# ── AC-19, AC-4: where the weekly off comes from ──────────────────────────────

class TestWhereTheWeeklyOffComesFrom(EdgeCase):
	"""AC-19 (second half), AC-4 (the weekly-off line). Approval skips a day by stock's `is_holiday`, which reads the
	employee's Holiday List Assignment and nothing else (erpnext employee.py `is_holiday`); the month page reads the same
	list. A shift's own holiday list is read by neither."""

	def setUp(self):
		super().setUp()
		frappe.db.set_value("Company", self.h.company, punch_fix.CONFIRM_SWITCH, 1)
		frappe.clear_cache(doctype="Company")
		self.emp, _ = self.staff("Wk")
		self.d = self.days(add_days(nowdate(), -9), 7)

	def month_flag(self, day):
		frappe.set_user(self.boss_email)
		try:
			out = ac.month(year=getdate(day).year, month=getdate(day).month, employee=self.emp)
		finally:
			frappe.set_user("Administrator")
		return {x["date"]: x["weekly_off"] for x in out["days"]}[day]

	def test_a_weekly_off_on_the_employees_own_list_is_skipped_and_the_month_page_agrees(self):
		d = self.d
		self.assign_list(self.emp, self.list_with_days_off(self.emp, "ALV096 Own Weekly " + self.h.tag, [d[3]], weekly=True))
		for i in (0, 1, 3):                 # Absent on the weekly off too, as a wrong shift list leaves it (ALV-354)
			self.absent(self.emp, d[i])
		self.assertTrue(self.month_flag(d[3]), "the month page does not call it a weekly off")
		self.assertFalse(self.month_flag(d[2]))
		req = self.file(self.emp, d[0], d[5])["name"]
		self.approve(req)
		self.assertEqual([self.status(self.emp, d[i]) for i in (0, 1, 2, 4, 5)], ["Present"] * 5)
		self.assertEqual(self.status(self.emp, d[3]), "Absent", "approval changed the weekly off the page named")

	def test_a_weekly_off_that_only_the_shifts_list_names_is_not_written_as_present(self):
		"""WAS A DEFECT (P2), fixed 4 Dec 2026 (`_is_day_off` in the override). The employee's own list has no day off; the shift's list
		(`Shift Type.holiday_list`) has d[3] as a weekly off. Approval reads only the employee's list, so it writes
		Present on d[3], which AC-19 forbids ('no weekly off, holiday or leave day becomes Present'). The month page does
		not call d[3] a weekly off either, so the form's line 'is a weekly off. It is left as it is.' is absent. The code is
		stock: hrms attendance_request.py:225, erpnext employee.py `is_holiday`. Whether any live tenant keeps a weekly
		off ONLY on a shift's list is not checked."""
		d = self.d
		shift_list = self.list_with_days_off(self.emp, "ALV096 Shift Weekly " + self.h.tag, [d[3]], weekly=True)
		shift = "ALV096 Listed Shift " + self.h.tag
		frappe.get_doc({"doctype": "Shift Type", "name": shift, "start_time": "09:00:00", "end_time": "18:00:00",
		                "holiday_list": shift_list}).insert(ignore_permissions=True)
		frappe.db.set_value("Employee", self.emp, "default_shift", shift)
		self.absent(self.emp, d[2])
		self.absent(self.emp, d[4])
		req = self.file(self.emp, d[2], d[4])["name"]
		self.approve(req)
		self.assertNotEqual(self.status(self.emp, d[3]), "Present", "a weekly off named by the shift's list was written as Present")


# ── E2: a range that starts before the joining day ────────────────────────────

class TestARangeThatStartsBeforeTheJoiningDay(EdgeCase):
	def test_a_run_that_starts_before_the_joining_day_is_refused_at_filing_and_one_from_that_day_is_filed(self):
		"""E2. Stock `validate_dates` refuses it when the request is made (nothing is filed, nothing waits for HR to find
		out at approval). The sentence is stock's own, plain."""
		emp, _ = self.staff("Join")
		d = self.days(add_days(nowdate(), -9), 4)
		frappe.db.set_value("Employee", emp, "date_of_joining", d[2])      # joined on the third day of the run
		self.absent(emp, d[2])
		self.absent(emp, d[3])
		said = self.refused(lambda: self.file(emp, d[0], d[3]), "joining date")
		self.assertNotIn("<", said, "the sentence holds markup")
		self.assertEqual(self.count(emp), 0)
		self.file(emp, d[2], d[3])                                           # control: from the joining day it is filed
		self.assertEqual(self.count(emp), 1)


# ── AC-105 / E11: a cancelled range ───────────────────────────────────────────

class TestACancelledRange(EdgeCase):
	def test_a_cancelled_request_no_longer_blocks_a_new_one_and_the_person_is_not_offered_for_days_with_no_record(self):
		frappe.db.set_value("Company", self.h.company, punch_fix.CONFIRM_SWITCH, 1)
		frappe.clear_cache(doctype="Company")
		emp, _ = self.staff("Cnc")
		d = self.days(add_days(nowdate(), -9), 3)
		self.absent_run(emp, d[0], d[2])
		req = self.file(emp, d[0], d[2])["name"]
		self.approve(req)
		self.assertEqual([self.status(emp, x) for x in d], ["Present"] * 3)
		frappe.set_user(self.hr)
		try:
			frappe.get_doc(REQUEST, req).cancel()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual([self.status(emp, x) for x in d], [None] * 3, "AC-105: cancelling leaves no record, not Absent")
		listed = [r["employee"] for r in self.bulk(d[0], d[2])["rows"]]
		self.assertNotIn(emp, listed, "with no Absent row, the several-people list cannot offer the person again")
		self.file(emp, d[0], d[2])                     # the single-person form is not blocked by a cancelled request
		self.assertEqual(frappe.db.count(REQUEST, {"employee": emp, "docstatus": ("<", 2)}), 1)


# ── AC-61 (the other half): the one-person form against the several-people send ──

class TestTheOnePersonFormAgainstTheSend(EdgeCase):

	def test_a_one_person_filing_and_a_several_people_send_for_the_same_person_file_one_request(self):
		"""WAS A DEFECT (P2), fixed 4 Dec 2026. `send_bulk` locks the person's Employee row
		(held_team.py:467), but `raise_for_report` (the month page and Whole team forms) takes no lock, so it does not wait
		for the send, cannot see the send's uncommitted request, and files its own: two overlapping requests for one
		person and the same days. Two sends at once ARE safe (TestTwoSendsAtOnce)."""
		a = self.a
		self.absent_run(a)
		frappe.db.commit()
		site, path = frappe.local.site, frappe.local.sites_path
		boss_email, first, last = self.boss_email, self.first, self.last
		rows = _rows(self, [a], first, last)
		filed, release, out, real = threading.Event(), threading.Event(), {}, ac.raise_for_report

		def pausing(*args, **kwargs):
			result = real(*args, **kwargs)
			if threading.current_thread().name == "send":
				filed.set()                              # filed, the person's lock still held, not committed
				release.wait(30)
			return result

		def run(name):
			try:
				frappe.init(site=site, sites_path=path)
				frappe.connect()
				frappe.set_user(boss_email)
				if name == "send":
					out[name] = held_team.send_bulk(rows=rows)
				else:
					out[name] = ac.raise_for_report(employee=a, from_date=str(first), to_date=str(last),
					                                reason=FIX, explanation="Filed from the month page")
				frappe.db.commit()
			except Exception as e:
				out[name] = repr(e)
				frappe.db.rollback()
			finally:
				frappe.destroy()

		with patch.object(ac, "raise_for_report", pausing):
			one = threading.Thread(target=run, args=("send",), name="send")
			two = threading.Thread(target=run, args=("form",), name="form")
			one.start()
			try:
				self.assertTrue(filed.wait(60), "the send never filed")
				two.start()
				two.join(8)
			finally:
				release.set()
				one.join(60)
				two.join(60)
		frappe.db.rollback()
		self.assertEqual(self.count(a), 1, out)


# ── AC-118 and the ToDo owner ─────────────────────────────────────────────────

class TestTheEmployeesQuestionCannotBeForgedOrCounted(EdgeCase):
	MARK = "MARKERAC119WORDS"

	def request_for(self, name="Qry"):
		emp, login = self.staff(name)
		self.absent_run(emp)
		return emp, login, self.file(emp)["name"]

	def test_a_manager_who_makes_a_todo_and_tries_to_hand_it_to_the_employee_does_not_close_the_link(self):
		"""The manager makes himself a ToDo that starts with the request's name (so it looks like a question), then tries
		to change its `owner` to the employee's login through the REST door. Only a ToDo the EMPLOYEE made counts as
		asked (`_query_todos`, punch_fix.py:1253), so the employee must still be allowed to ask."""
		emp, login, req = self.request_for()
		frappe.set_user(self.boss_email)
		try:
			todo = frappe.get_doc({"doctype": "ToDo", "allocated_to": self.boss_email, "assigned_by": self.boss_email,
			                       "description": req + " forged question"}).insert(ignore_permissions=True)
			from frappe.client import set_value
			try:
				set_value("ToDo", todo.name, "owner", login)
			except Exception:
				pass                       # a refusal is a good answer; what matters is the result below
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn(req, punch_fix._query_todos([req]), "a manager's ToDo closed the employee's link")
		frappe.set_user(login)
		try:
			self.assertEqual(punch_fix.ask_hr(req, "Real question")["ok"], True)
		finally:
			frappe.set_user("Administrator")
		self.assertIn(req, punch_fix._query_todos([req]), "control: the employee's own question does count")

	def test_the_security_log_line_has_the_request_and_the_employee_and_none_of_the_words(self):
		"""AC-119, read from the log FILE after the call."""
		import hrms.alvoraa_hr_core.access as access
		emp, login, req = self.request_for("Log")
		handler = next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))
		handler.doRollover()      # # a rotation in the middle of the test would move the file under the saved position (ALV-658)
		with open(handler.baseFilename, "a+") as f:
			f.seek(0, 2)
			start = f.tell()
		frappe.set_user(login)
		try:
			punch_fix.ask_hr(req, self.MARK + " I was at work")
		finally:
			frappe.set_user("Administrator")
		with open(handler.baseFilename) as f:
			f.seek(start)
			new = f.read()
		self.assertIn("punch_fix ask_hr request=%s employee=%s" % (req, emp), new)
		self.assertNotIn(self.MARK, new, "the employee's words are in the security log")

	def test_nothing_the_manager_or_hr_can_read_carries_a_count_of_queries(self):
		"""AC-120. Keys of what a manager's screens read, and of HR's before-payroll card, after a query exists."""
		emp, login, req = self.request_for("Cnt")
		frappe.set_user(login)
		punch_fix.ask_hr(req, "Not right")
		frappe.set_user(self.boss_email)
		try:
			mine = {"bulk_days": held_team.bulk_days(from_date=str(self.first), to_date=str(self.last)),
			        "held_days": held_team.held_days(),
			        "month": ac.month(year=getdate(self.first).year, month=getdate(self.first).month, employee=emp)}
		finally:
			frappe.set_user("Administrator")
		frappe.set_user(self.hr)
		try:
			hr = punch_fix.before_payroll()
		finally:
			frappe.set_user("Administrator")

		def keys(x):
			if isinstance(x, dict):
				return set(x) | set().union(*[keys(v) for v in x.values()]) if x else set()
			if isinstance(x, (list, tuple)):
				return set().union(*[keys(v) for v in x]) if x else set()
			return set()
		for where, payload in mine.items():
			bad = {k for k in keys(payload) if any(w in str(k).lower() for w in ("quer", "asked", "dispute", "todo"))}
			self.assertEqual(bad, set(), "%s tells the manager about a query" % where)
		self.assertEqual(set(hr), {"month", "rows", "manager_waiting"}, "HR's card grew a count")


# ── AC-90 ─────────────────────────────────────────────────────────────────────

class TestTheDaySheetIsOwnRecordOnly(EdgeCase):
	def test_another_employee_asking_for_the_day_gets_their_own_day_and_never_the_request(self):
		ravi, ravi_login = self.staff("Peeked")
		other, other_login = self.staff("Peeker")
		self.absent_run(ravi, self.first, add_days(self.first, 2))
		self.file(ravi, self.first, add_days(self.first, 2))
		import inspect
		self.assertEqual(list(inspect.signature(punch_fix.day_sheet).parameters), ["date"], "day_sheet takes a name")
		sheets = {}
		for who, login in (("ravi", ravi_login), ("other", other_login)):
			frappe.set_user(login)
			try:
				sheets[who] = punch_fix.day_sheet(str(add_days(self.first, 1)))
			finally:
				frappe.set_user("Administrator")
		self.assertIn("status_request", sheets["ravi"], "control: Ravi sees his own request")
		mine = sheets["other"]
		self.assertNotIn("status_request", mine, "another employee read Ravi's request")
