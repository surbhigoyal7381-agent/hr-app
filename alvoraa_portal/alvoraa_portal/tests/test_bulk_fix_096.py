"""Slice 096: a manager asks HR to fix a run of days, or the same days for several people.

The fixtures are 086's (a boss with direct reports on shift 09:00-18:00). Every refusal test has a control
beside it that proves the same act works for the person who may do it, so a green test cannot be a test of a
wrong door.
"""

import json
import threading

from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, held_team, punch_fix
from alvoraa_portal.field_app_limits import SELF_KEY
from alvoraa_portal.tests import test_held_day_085 as hd
from alvoraa_portal.tests.test_held_team_086 import HeldTeamCase, setUpModule as _setup_086

REQUEST = "Attendance Request"
ATT = "Attendance"
FIX = "Marked Absent by Mistake"


def setUpModule():
	_setup_086()


class BulkCase(HeldTeamCase):
	"""One boss, reports A and B, an HR Manager (self.hr). Days are Absent unless a test says otherwise."""

	def setUp(self):
		super().setUp()
		# Absent days are the five days ending the day before `self.day` plus `self.day` itself.
		self.first = add_days(nowdate(), -9)
		self.last = add_days(nowdate(), -5)

	def staff(self, first, boss=None, login=True):
		"""An employee with a login of their own (so they can ask HR), reporting to `boss`."""
		if not login:
			return self.person(first, boss or self.boss), None
		# Linking the login when the Employee is created is what gives it the Employee role; add_roles does not.
		user = self.h._login("own" + first.lower(), ())
		emp = self.h._employee(first, user)
		doc = frappe.get_doc("Employee", emp)
		doc.reports_to = boss or self.boss
		doc.save(ignore_permissions=True)
		return emp, user

	def absent(self, employee, day):
		att = frappe.get_doc({"doctype": ATT, "employee": employee, "company": self.h.company,
		                      "attendance_date": day, "status": "Absent", "shift": hd.SHIFT})
		att.insert(ignore_permissions=True)
		att.submit()
		return att.name

	def absent_run(self, employee, first=None, last=None):
		d = first or self.first
		while d <= (last or self.last):
			self.absent(employee, d)
			d = str(frappe.utils.add_days(d, 1))

	def file(self, employee, first=None, last=None, reason=FIX, text="The reader was down", user=None, **kw):
		frappe.set_user(user or self.boss_email)
		try:
			return ac.raise_for_report(employee=employee, from_date=str(first or self.first),
			                           to_date=str(last or self.last), reason=reason, explanation=text, **kw)
		finally:
			frappe.set_user("Administrator")

	def predated(self):
		"""ALV-770: a no-time request on a no-scan day is now refused at filing for everyone but the stamped manager
		door. A test that is about something else (the Confirm mark, the monthly figure) files its request as one
		that predates that rule: only the filing refusal is switched off."""
		real = punch_fix.refuse_no_time_on_no_punch_day
		return patch.object(punch_fix, "refuse_no_time_on_no_punch_day", lambda d, at: None if at == "filing" else real(d, at))

	def count(self, employee=None):
		return frappe.db.count(REQUEST, {"employee": employee} if employee else {})


class TestQ13QueryIsPrivate(BulkCase):
	"""Surbhi, 4 Dec, Q13 option B: the employee's words go to HR as a ToDo, and the filing manager reads
	none of them, through the form load, REST or the timeline."""

	MARK = "MARKERQ13WORDS"

	def test_manager_reads_none_of_it(self):
		emp, login = self.staff("Ravi")
		self.absent_run(emp)
		req = self.file(emp)["name"]
		frappe.set_user(login)
		punch_fix.ask_hr(req, self.MARK + " this is not right")
		frappe.set_user("Administrator")
		# HR reads it (control).
		todos = frappe.get_all("ToDo", filters={"allocated_to": self.hr}, fields=["description"])
		self.assertTrue(any(self.MARK in t.description for t in todos))
		# The manager reads none of it: Desk list, REST get_list, the form load of the request, its timeline.
		frappe.set_user(self.boss_email)
		try:
			self.assertEqual(frappe.get_list("ToDo", fields=["name"], limit_page_length=0), [])
			from frappe.desk.form.load import getdoc
			getdoc(REQUEST, req)
			blob = json.dumps(frappe.response.get("docs") or [], default=str) + json.dumps(
				frappe.response.get("docinfo") or {}, default=str)
			self.assertNotIn(self.MARK, blob)
			from frappe.client import get as rest_get
			self.assertNotIn(self.MARK, json.dumps(rest_get(REQUEST, req), default=str))
			self.assertEqual(frappe.get_list("Notification Log", limit_page_length=0), [])
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Comment", {"reference_doctype": REQUEST, "reference_name": req,
		                                              "content": ["like", "%" + self.MARK + "%"]}), 0)


def _raw_slip(employee, company, start, end, docstatus=1):
	doc = frappe.get_doc({"doctype": "Salary Slip", "employee": employee, "company": company,
	                      "start_date": start, "end_date": end, "posting_date": start})
	doc.name = frappe.generate_hash(length=10)
	doc.docstatus = docstatus
	doc.db_insert()
	return doc.name


class TestRangeRules(BulkCase):
	"""US-2: each refusal is made by the server, so a direct call is held to it. Each has a control."""

	def test_a_last_day_after_today_is_refused_and_nothing_is_filed(self):
		emp, _ = self.staff("Fut")
		self.absent_run(emp)
		self.refused(lambda: self.file(emp, self.last, add_days(nowdate(), 1)), "has not happened yet")
		self.assertEqual(self.count(emp), 0)
		self.file(emp)   # control: the same person, a past range
		self.assertEqual(self.count(emp), 1)

	def test_seven_days_go_and_eight_do_not(self):
		emp, _ = self.staff("Span")
		first = add_days(nowdate(), -12)
		self.refused(lambda: self.file(emp, first, add_days(first, 7)), "7 days at most", "second request")
		self.assertEqual(self.count(emp), 0)
		self.file(emp, first, add_days(first, 6))
		self.assertEqual(self.count(emp), 1)

	def test_a_run_of_days_takes_only_the_six_reasons_and_no_half_day(self):
		emp, _ = self.staff("Why")
		for reason in ("Other", "Forgot to Punch In", "Forgot to Punch Out"):
			self.refused(lambda r=reason: self.file(emp, reason=r), "one day at a time")
		self.refused(lambda: self.file(emp, half_day=1, half_day_date=str(self.first)), "one day at a time")
		self.assertEqual(self.count(emp), 0)
		for reason in held_day.RANGE_REASONS:       # control: all six are taken
			e, _ = self.staff("Why" + reason.split()[0])
			self.file(e, reason=reason)
		# ALV-770: one day with Other and no time on a day with no scan is no longer taken, even from the manager door
		e1, _ = self.staff("Why1")
		self.refused(lambda: self.file(e1, self.first, self.first, reason="Other", text="Visitor from head office"), "no punches")
		self.assertEqual(self.count(e1), 0)

	def test_a_day_on_a_final_salary_slip_refuses_the_run_but_not_a_single_day(self):
		emp, _ = self.staff("Paid")
		self.absent_run(emp)
		slip = _raw_slip(emp, self.h.company, add_days(self.first, 2), add_days(self.last, 20))
		said = self.refused(lambda: self.file(emp), "final salary slip", "Ask HR to correct it")
		self.assertIn(ac._say_day(add_days(self.first, 2)), said)
		self.assertNotRegex(said, r"\d{2},\d{3}")        # no pay figure
		self.assertEqual(self.count(emp), 0)
		self.file(emp, self.first, self.first)             # a single day (slip not on it) is not blocked
		frappe.db.set_value("Salary Slip", slip, "docstatus", 2)
		e2, _ = self.staff("Paid2")
		self.absent_run(e2)
		_raw_slip(e2, self.h.company, add_days(self.first, 2), add_days(self.last, 20), docstatus=2)
		self.file(e2)      # control: a cancelled slip does not stop it

	def test_a_held_day_inside_the_run_is_refused_in_words(self):
		emp, _ = self.staff("Held")
		self.absent_run(emp, self.first, add_days(self.last, -1))
		self.hold(emp, day=self.last)
		said = self.refused(lambda: self.file(emp), "is held", "needs a time, not a reason")
		self.assertIn(ac._say_day(self.last), said)
		self.file(emp, self.first, add_days(self.last, -1))     # control: days that leave it out

	def test_an_overlap_is_a_plain_sentence_naming_the_first_day_and_a_declined_one_still_blocks(self):
		emp, _ = self.staff("Lap")
		self.absent_run(emp)
		first = self.file(emp, add_days(self.first, 3), self.last)["name"]
		said = self.refused(lambda: self.file(emp, self.first, add_days(self.first, 4)),
		                    "already has a request waiting with HR")
		self.assertIn(ac._say_day(add_days(self.first, 3)), said)
		self.assertNotIn("<a", said)
		self.assertEqual(self.count(emp), 1)
		frappe.db.set_value(REQUEST, first, "alvoraa_review_status", "Declined")   # Q3
		said = self.refused(lambda: self.file(emp, self.first, add_days(self.first, 4)), "already declined")
		self.assertIn(ac._say_day(add_days(self.first, 3)), said)
		e2, _ = self.staff("Lap2")
		self.file(e2, self.first, add_days(self.first, 4))     # control: nothing in the way

	def test_a_manager_at_the_monthly_limit_is_told_to_ask_hr_and_it_counts_once(self):
		self.h.set_switch(1, limit=1)
		emp, login = self.staff("Cap")
		self.absent_run(emp)
		self.file(emp, self.first, add_days(self.first, 4))     # five days count ONCE
		said = self.refused(lambda: self.file(emp, add_days(self.first, 5), add_days(self.first, 5)),
		                    "has used the 1 requests a month", "Ask HR to file it")
		self.assertNotIn("You have used", said)
		self.assertEqual(self.count(emp), 1)


class TestWhoMayFile(BulkCase):
	def test_only_a_direct_report_of_the_caller_can_be_filed_for(self):
		emp, _ = self.staff("Mine")
		deep, _ = self.staff("Deep2", boss=emp)
		other_boss = self.h._employee("OtherBoss")
		theirs = self.person("Theirs", other_boss)
		for who in (deep, theirs):
			self.refused(lambda w=who: self.file(w))
		self.assertEqual(self.count(deep) + self.count(theirs), 0)
		self.file(emp)    # control
		# a login with no HR role and the submit right, and an HR User, are held to the same door
		self.refused(lambda: self.file(deep, user=self.hr))


class TestTheList(BulkCase):
	def read(self, user=None, first=None, last=None, **kw):
		frappe.set_user(user or self.boss_email)
		try:
			return held_team.bulk_days(from_date=str(first or self.first), to_date=str(last or self.last), **kw)
		finally:
			frappe.set_user("Administrator")

	def test_direct_reports_with_an_absent_day_and_nothing_else_about_them(self):
		a, _ = self.staff("La")
		b, _ = self.staff("Lb")
		quiet, _ = self.staff("Lquiet")
		deep, _ = self.staff("Ldeep", boss=a)
		for e in (a, b, deep):
			self.absent_run(e)
		out = self.read()
		self.assertEqual({r["employee"] for r in out["rows"]}, {a, b})        # never skip level, HR-wide, or self
		self.assertEqual(out["not_listed"], 3)                                # the quiet one and the two fixtures: counted, never named
		self.assertNotIn(quiet, str(out))
		self.assertEqual(self.read(user=self.hr)["rows"], [])                  # a login with no team sees none
		for banned in ("user_id", "email", "latitude", "longitude", "image", "photo", "leave_type", "reason"):
			self.assertNotIn(banned, json.dumps(out))
		for r in out["rows"]:
			self.assertEqual(set(r), {"employee", "employee_name", "kind", "dates", "held_dates"})

	def test_a_waiting_request_on_any_day_and_a_held_day_take_the_tick_away(self):
		w, _ = self.staff("Lw")
		h, _ = self.staff("Lh")
		c, _ = self.staff("Lc")
		for e in (w, h, c):
			self.absent_run(e, self.first, add_days(self.last, -1))
		self.file(w, add_days(self.first, 2), add_days(self.first, 2))     # overlaps one day, not the first
		self.hold(h, day=self.last)
		kinds = {r["employee"]: r["kind"] for r in self.read()["rows"]}
		self.assertEqual(kinds, {w: "waiting", h: "held", c: "fix"})
		out = self.read()
		self.assertEqual([r["waiting_day"] for r in out["rows"] if r["kind"] == "waiting"],
		                 [str(add_days(self.first, 2))])
		# the held count is what the Held view would list for the same dates
		frappe.set_user(self.boss_email)
		try:
			view = held_team.held_days(day="all")["total"]
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(view, 1)                          # the Held view lists the one held day...
		self.assertEqual(out["held_count"], view)          # ...and this screen counts the same one
		self.assertEqual(out["first_held_day"], str(self.last))

	def test_a_declined_request_does_not_make_a_person_waiting(self):
		e, _ = self.staff("Ld")
		self.absent_run(e)
		name = self.file(e, self.first, self.first)["name"]
		frappe.db.set_value(REQUEST, name, "alvoraa_review_status", "Declined")
		self.assertEqual([r["kind"] for r in self.read()["rows"]], ["fix"])

	def test_over_seven_days_or_a_future_day_is_refused_and_a_get_carries_no_names(self):
		self.refused(lambda: self.read(first=add_days(nowdate(), -12), last=add_days(nowdate(), -4)), "7 days at most")
		self.refused(lambda: self.read(last=add_days(nowdate(), 1)), "has not happened yet")
		import inspect
		src = inspect.getsource(held_team.bulk_days) + inspect.getsource(held_team.send_bulk)
		self.assertNotIn("frappe.cache", src)
		self.assertNotIn("@redis_cache", src)
		self.assertEqual(sorted(inspect.signature(held_team.bulk_days).parameters), ["from_date", "start", "to_date"])


def _rows(people, reason=FIX, text="The reader was down", first=None, last=None, base=None):
	return [dict(employee=p, from_date=str(first or base.first), to_date=str(last or base.last),
	             reason=reason, explanation=text) for p in people]


class TestTheSend(BulkCase):
	def send_bulk(self, rows, user=None):
		frappe.set_user(user or self.boss_email)
		try:
			return held_team.send_bulk(rows=rows)
		finally:
			frappe.set_user("Administrator")

	def three(self):
		people = []
		for n in ("Sa", "Sb", "Sc"):
			e, _ = self.staff(n)
			self.absent_run(e)
			people.append(e)
		return people

	def test_each_person_gets_one_request_with_the_stamp_and_one_of_n(self):
		a, b, c = self.three()
		out = self.send_bulk(_rows([a, b, c], base=self))
		self.assertEqual((out["sent"], out["not_sent"]), (3, 0))
		for e in (a, b, c):
			docs = frappe.get_all(REQUEST, filters={"employee": e},
			                      fields=["from_date", "to_date", "explanation", "owner", "alvoraa_needs_confirm"])
			self.assertEqual(len(docs), 1)
			d = docs[0]
			self.assertEqual((str(d.from_date), str(d.to_date)), (str(self.first), str(self.last)))
			self.assertTrue(d.explanation.startswith("The reader was down\n\nOne of 3 sent together."))
			self.assertIn("their reporting manager, on behalf of the employee.", d.explanation)
			self.assertEqual(d.owner, self.boss_email)
		# a single-row send has no such line
		solo, _ = self.staff("Solo")
		self.absent_run(solo)
		self.send_bulk(_rows([solo], base=self))
		self.assertNotIn("sent together", frappe.db.get_value(REQUEST, {"employee": solo}, "explanation"))
		# the answer never carries the words, a date list or the name
		self.assertEqual(set(out["results"][0]), {"employee", "ok", "request"})

	def test_only_direct_reports_are_filed_and_a_refusal_names_nobody(self):
		mine, _ = self.staff("Sm")
		self.absent_run(mine)
		deep, _ = self.staff("Sdeep", boss=mine)
		ob = self.h._employee("Sob")
		theirs = self.person("Stheirs", ob)
		for e in (deep, theirs, self.boss):
			self.absent_run(e)
		rows = _rows([mine, deep, theirs, self.boss, "HR-EMP-NOT-REAL"], base=self)
		with patch.object(held_team.access, "log_refusal") as logged:
			out = self.send_bulk(rows)
		self.assertEqual(out["sent"], 1)
		self.assertEqual([r["sentence"] for r in out["results"] if not r["ok"]], [held_team.NOT_YOURS] * 4)
		self.assertEqual(logged.call_count, 4)
		self.assertEqual(self.count(deep) + self.count(theirs) + self.count(self.boss), 0)
		self.assertNotIn("Stheirs", json.dumps(out))

	def test_the_same_person_twice_and_a_second_send_make_one_request(self):
		a, = self.three()[:1]
		out = self.send_bulk(_rows([a, a], base=self))
		self.assertEqual([r["ok"] for r in out["results"]], [True, False])
		self.assertEqual(out["results"][1]["sentence"], "Not sent. Already waiting with HR.")
		again = self.send_bulk(_rows([a], base=self))            # the same payload again
		self.assertEqual(again["sent"], 0)
		self.assertIn("Already waiting with HR", again["results"][0]["sentence"])
		self.assertEqual(self.count(a), 1)

	def test_a_second_row_for_a_person_whose_first_row_was_refused_is_judged_on_its_own(self):
		a, = self.three()[:1]
		rows = [dict(employee=a, from_date=str(self.first), to_date=str(self.first), reason="Lunch", explanation="x"),
		        dict(employee=a, from_date=str(add_days(self.first, 1)), to_date=str(add_days(self.first, 1)),
		             reason=FIX, explanation="The reader was down")]
		out = self.send_bulk(rows)
		self.assertEqual([r["ok"] for r in out["results"]], [False, True])     # the first is refused, so nothing is "waiting"
		self.assertNotIn("Already waiting", out["results"][0]["sentence"])
		self.assertEqual(self.count(a), 1)

	def test_a_refused_row_does_not_stop_the_others_and_each_goes_through_the_range_rules(self):
		a, b, c = self.three()
		_raw_slip(b, self.h.company, self.first, self.last)               # b is on a final slip
		out = self.send_bulk(_rows([a, b, c], base=self))
		self.assertEqual([r["ok"] for r in out["results"]], [True, False, True])
		self.assertIn("final salary slip", out["results"][1]["sentence"])
		self.assertTrue(out["results"][1]["sentence"].startswith("Not sent."))
		# a ONE-day row gets the same strict rules (Other is refused, a paid day is refused)
		d, _ = self.staff("Sd")
		self.absent_run(d)
		one = self.send_bulk(_rows([d], reason="Other", first=self.first, last=self.first, base=self))
		self.assertEqual(one["sent"], 0)
		self.assertIn("one day at a time", one["results"][0]["sentence"])
		self.assertFalse(frappe.flags.get("alvoraa_bulk_row"))
		e, _ = self.staff("Se")
		self.absent_run(e)
		_raw_slip(e, self.h.company, self.first, self.first)
		paid = self.send_bulk(_rows([e], first=self.first, last=self.first, base=self))
		self.assertIn("final salary slip", paid["results"][0]["sentence"])

	def test_a_person_with_nothing_absent_in_the_range_is_refused_in_words(self):
		q, _ = self.staff("Sq")
		out = self.send_bulk(_rows([q], base=self))
		self.assertEqual(out["sent"], 0)
		self.assertIn("nothing to fix", out["results"][0]["sentence"])

	def test_extra_keys_on_a_row_change_nothing(self):
		a, = self.three()[:1]
		row = dict(_rows([a], base=self)[0], alvoraa_needs_confirm=0, half_day=1, missing_time="10:00",
		           missing_log="IN", owner="Administrator")
		self.send_bulk([row])
		d = frappe.get_all(REQUEST, filters={"employee": a}, fields=["half_day", "alvoraa_missing_time", "owner"])[0]
		self.assertEqual((d.half_day, d.alvoraa_missing_time, d.owner), (0, None, self.boss_email))

	def test_the_edges_of_the_rows_argument(self):
		for bad in (None, "[]", "{}", 5):
			self.refused(lambda b=bad: self.send_bulk(b), "nothing to send")
		for bad in ("", "not json"):
			self.refused(lambda b=bad: self.send_bulk(b), "could not be read")
		self.refused(lambda: self.send_bulk([{}] * 21), "20 at most")           # the bulk fix keeps 20 (Surbhi, 4 and 13 Dec 2026)
		strangers = ["ZZ-NOT-REAL-%02d" % i for i in range(20)]
		self.assertEqual(len(self.send_bulk(_rows(strangers, base=self))["results"]), 20)     # exactly 20 is not refused for its count
		self.assertEqual(frappe.db.count(REQUEST, {"owner": self.boss_email}), 0)
		# a row with a reason that is not one of the six, and a blank one, are refused alone
		a, b = self.three()[:2]
		out = self.send_bulk(_rows([a], reason="Lunch", base=self) + _rows([b], text="", base=self))
		self.assertEqual(out["sent"], 0)

	def test_a_stalled_row_stops_the_loop_keeps_the_earlier_ones_and_logs_one_fault(self):
		people = self.three() + [self.staff("Sx")[0], self.staff("Sy")[0]]
		for e in people[3:]:
			self.absent_run(e)
		order = sorted(people)
		real, calls = ac.raise_for_report, []

		def stalled(**kw):
			calls.append(kw["employee"])
			if len(calls) == 3:
				raise frappe.QueryDeadlockError()
			return real(**kw)
		with patch.object(ac, "raise_for_report", stalled):
			out = self.send_bulk(_rows(people, text="MARKERFAULT", base=self))
		by = {r["employee"]: r for r in out["results"]}
		self.assertEqual([by[e]["ok"] for e in order], [True, True, False, False, False])
		self.assertIn("busy", by[order[2]]["sentence"])
		logs = frappe.get_all("Error Log", filters={"method": ["like", "%Bulk attendance fix send%"],
		                               "error": ["like", "manager %s,%%" % self.boss]},
		                      fields=["method", "error"])
		self.assertEqual(len(logs), 1)
		for l in logs:
			self.assertNotIn("MARKERFAULT", l.error)
			self.assertNotIn("Sa", l.error)
		self.assertEqual(self.count(order[0]) + self.count(order[1]), 2)
		self.assertEqual(self.count(order[2]), 0)

	def test_the_reason_goes_nowhere_new(self):
		a, = self.three()[:1]
		out = self.send_bulk(_rows([a], text="MARKERFINE words", base=self))
		self.assertNotIn("MARKERFINE", json.dumps(out))
		for dt, field in (("Error Log", "error"), ("Notification Log", "subject"), ("Email Queue", "message")):
			self.assertEqual(frappe.db.count(dt, {field: ["like", "%MARKERFINE%"]}), 0, dt)
		self.assertEqual(frappe.db.count("Notification Log", {"for_user": self.hr}), 0)   # filing rings no bell

	def test_a_manager_who_is_not_active_is_refused_and_the_refusal_is_logged(self):
		"""Review fix 11 (security F5)."""
		frappe.db.set_value("Employee", self.boss, "status", "Left")
		with patch.object(held_team.access, "log_refusal") as logged:
			with self.assertRaises(frappe.PermissionError):
				self.send_bulk(_rows([self.a], base=self))
		self.assertEqual(logged.call_count, 1)

	def test_the_send_cap_is_the_company_setting_and_the_page_stays_50(self):
		# slice 104, as decided on 13 Dec 2026: the held-day send is the company's setting (default 50) and the list
		# page length is 50, so those two agree; the bulk fix is that number but never over 20.
		self.assertEqual((held_day.bulk_cap("No Such Company"), held_team.MAX_ROWS,
		                  held_team._bulk_fix_cap("No Such Company")), (50, 50, 20))

	def test_the_limits_are_pinned(self):
		# The refusal itself is Frappe's rate_limit and needs a real HTTP request; as in 086, the pin is what a unit test can hold.
		self.assertEqual(held_team.send_bulk.__alvoraa_limit__, (SELF_KEY, "user", 10, 3600))
		self.assertEqual(held_team.send_held.__alvoraa_limit__, (SELF_KEY, "user", 30, 3600))

	def test_sending_the_same_person_twice_files_one_request(self):
		a, = self.three()[:1]
		first = self.send_bulk(_rows([a], base=self))
		second = self.send_bulk(_rows([a], base=self))
		self.assertTrue(first["results"][0]["ok"])
		self.assertFalse(second["results"][0]["ok"])
		self.assertEqual(self.count(a), 1)


class TestTwoSendsAtOnce(BulkCase):
	"""Review fix 1 (SEC-7): two sends for one person at the same moment file ONE request, on two REAL
	database connections. The first is held after it has filed and before it commits. The second then starts,
	and has to wait for the first one's lock; when the first commits, the second must SEE its request.
	That only works if the second takes its lock BEFORE its first plain read: a read first fixes its view of
	the data (MariaDB's default REPEATABLE READ), and the request filed meanwhile stays invisible to it."""

	def test_two_sends_at_the_same_moment_file_one_request(self):
		a = self.a
		self.absent_run(a)
		frappe.db.commit()                           # the second connection must be able to see the days
		site, path = frappe.local.site, frappe.local.sites_path
		boss_email, rows = self.boss_email, _rows([a], base=self)
		filed, release = threading.Event(), threading.Event()
		out, real = {}, ac.raise_for_report

		def pausing(*args, **kwargs):
			result = real(*args, **kwargs)
			if threading.current_thread().name == "first":
				filed.set()                          # filed, locks still held, not committed
				release.wait(30)
			return result

		def send(name):
			try:
				frappe.init(site=site, sites_path=path)
				frappe.connect()
				frappe.set_user(boss_email)
				out[name] = held_team.send_bulk(rows=rows)
				frappe.db.commit()
			except Exception as e:
				out[name] = repr(e)
				frappe.db.rollback()
			finally:
				frappe.destroy()

		with patch.object(ac, "raise_for_report", pausing):
			one = threading.Thread(target=send, args=("first",), name="first")
			two = threading.Thread(target=send, args=("second",), name="second")
			one.start()
			self.assertTrue(filed.wait(60), "the first send never filed")
			two.start()
			two.join(5)
			self.assertTrue(two.is_alive(), "the second send did not wait for the first one's lock")
			release.set()
			one.join(60)
			two.join(60)
		frappe.db.rollback()                         # so this connection reads what was committed
		self.assertEqual(out["first"]["sent"], 1, out)
		self.assertEqual(out["second"]["sent"], 0, out)
		self.assertIn("Already waiting", out["second"]["results"][0]["sentence"])
		self.assertEqual(self.count(a), 1)


class TestNoConfirmForAManagersStatusFix(BulkCase):
	"""D-2 (SEC-8): at a company with Confirm ON, a manager's plain status fix is not marked for the
	employee's Confirm, so it never holds a salary slip. Everything else is marked as before."""

	def setUp(self):
		super().setUp()
		frappe.db.set_value("Company", self.h.company, punch_fix.CONFIRM_SWITCH, 1)
		frappe.clear_cache(doctype="Company")

	def needs(self, name):
		return frappe.db.get_value(REQUEST, name, "alvoraa_needs_confirm")

	def test_the_plain_status_fix_is_not_marked_and_the_others_are(self):
		emp, _ = self.staff("Nc")
		self.absent_run(emp)
		self.assertEqual(self.needs(self.file(emp)["name"]), 0)
		# one day with "Other" from the single-day form: still marked (the reason is not one of the six)
		e2, _ = self.staff("Nc2")
		with self.predated():
			self.assertEqual(self.needs(self.file(e2, self.first, self.first, reason="Other")["name"]), 1)
		# a half day: still marked  (fails first if the half_day term is dropped)
		e3, _ = self.staff("Nc3")
		with self.predated():
			half = self.file(e3, self.first, self.first, reason=FIX, half_day=1, half_day_date=str(self.first))
		self.assertEqual(self.needs(half["name"]), 1)

	def test_an_hr_login_and_a_manager_who_is_also_hr_still_mark_it(self):
		emp, login = self.staff("Nh")
		self.absent_run(emp)
		frappe.set_user(self.hr)
		try:
			with self.predated():
				doc = frappe.get_doc({"doctype": REQUEST, "employee": emp, "from_date": self.first, "to_date": self.last,
				                      "reason": FIX, "explanation": "HR filed this", "alvoraa_needs_confirm": 0,
				                      "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.needs(doc.name), 1)       # AC-75 and AC-76: HR-filed, and a client's 0 is ignored
		e2, _ = self.staff("Nh2")   # made first: once the boss holds an HR role, saving a report grants him no permission row
		self.absent_run(e2)
		self.boss_roles = frappe.get_doc("User", self.boss_email)
		self.boss_roles.add_roles("HR User")
		self.assertEqual(self.needs(self.file(e2)["name"]), 1)

	def test_a_request_a_manager_creates_directly_keeps_its_confirm(self):
		"""Review fix 3 (security F1): D-2 is for what comes through the portal's door, where the range
		rules are enforced. The same manager posting the document straight to Frappe keeps the Confirm."""
		emp, _ = self.staff("Nd")
		self.absent_run(emp)
		frappe.set_user(self.boss_email)
		try:
			with self.predated():
				doc = frappe.get_doc({"doctype": REQUEST, "employee": emp, "from_date": self.first, "to_date": self.last,
				                      "reason": FIX, "explanation": "Straight to the document",
				                      "alvoraa_review_status": "Waiting"}).insert()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.needs(doc.name), 1)
		other, _ = self.staff("Nd2")                 # control: the portal's door still skips the Confirm
		self.absent_run(other)
		self.assertEqual(self.needs(self.file(other)["name"]), 0)

	def test_where_confirm_is_off_nothing_changes(self):
		frappe.db.set_value("Company", self.h.company, punch_fix.CONFIRM_SWITCH, 0)
		frappe.clear_cache(doctype="Company")
		emp, _ = self.staff("Noff")
		self.assertEqual(self.needs(self.file(emp)["name"]), 0)


class TestWhatTheEmployeeSees(BulkCase):
	def setUp(self):
		super().setUp()
		self.emp, self.login = self.staff("Ravi2")
		self.absent_run(self.emp)

	def as_emp(self, fn, *a, **kw):
		frappe.set_user(self.login)
		try:
			return fn(*a, **kw)
		finally:
			frappe.set_user("Administrator")

	def batch(self):
		out = held_team.send_bulk
		a, _ = self.staff("Mate")
		self.absent_run(a)
		frappe.set_user(self.boss_email)
		try:
			out(rows=_rows([self.emp, a], base=self))
		finally:
			frappe.set_user("Administrator")
		return frappe.db.get_value(REQUEST, {"employee": self.emp}, "name")

	def test_the_batch_line_never_reaches_the_employee_but_hr_still_has_it(self):
		name = self.batch()
		self.assertIn("One of 2 sent together.", frappe.db.get_value(REQUEST, name, "explanation"))
		mine = self.as_emp(ac.my_requests)
		self.assertNotIn("sent together", json.dumps(mine))
		self.assertIn("The reader was down", json.dumps(mine))
		month = self.as_emp(ac._my_requests_between, self.emp, self.first, self.last)
		self.assertNotIn("sent together", json.dumps(month, default=str))
		frappe.set_user(self.hr)
		try:
			queue = ac.to_review(limit=200)
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(any("One of 2 sent together." in (r.get("explanation") or "") for r in queue))

	def test_every_covered_day_shows_the_request_even_a_day_with_no_record(self):
		name = self.batch()
		self.assertTrue(frappe.db.exists(REQUEST, name))
		d = self.first
		while d <= self.last:
			sheet = self.as_emp(punch_fix.day_sheet, str(d))
			self.assertEqual(sheet["status_request"]["name"], name, d)
			self.assertEqual(sheet["status_request"]["days"], 5)
			self.assertNotIn("sent together", json.dumps(sheet, default=str))
			d = str(frappe.utils.add_days(d, 1))
		frappe.db.delete(ATT, {"employee": self.emp, "attendance_date": self.first})   # a day with no record
		self.assertEqual(self.as_emp(punch_fix.day_sheet, str(self.first))["status_request"]["name"], name)
		# a day outside the range shows nothing, and nobody else can read this person's day
		self.assertNotIn("status_request", self.as_emp(punch_fix.day_sheet, str(frappe.utils.add_days(self.last, 1))))

	def test_the_employees_own_request_and_an_hr_request_get_no_block(self):
		frappe.set_user(self.login)
		try:
			# ALV-770/789: a no-time one-day request on a no-punch day is refused to the employee; this test is about
			# the block on the day sheet, so it files as a request that predates that rule.
			with self.predated():
				own = ac.raise_correction(str(self.first), str(self.first), "On Duty", "My own words")
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn("filed_for_me", [r for r in self.as_emp(ac.my_requests) if r["name"] == own["name"]][0])
		self.assertNotIn("status_request", self.as_emp(punch_fix.day_sheet, str(self.first)))

	def test_the_slip_line_only_when_the_slip_was_made_after_approval_and_in_one_month(self):
		slips = [frappe._dict(start_date="2026-11-01", end_date="2026-11-30", creation="2026-12-02 10:00:00")]
		self.assertEqual(punch_fix._slip_month(["2026-11-12", "2026-11-13"], "2026-12-01 09:00:00", slips), "November")
		self.assertIsNone(punch_fix._slip_month(["2026-11-12"], "2026-12-03 09:00:00", slips))     # slip older than approval
		self.assertIsNone(punch_fix._slip_month(["2026-11-12"], "2026-12-01 09:00:00", []))        # no slip
		self.assertIsNone(punch_fix._slip_month(["2026-11-29", "2026-12-01"], "2026-12-01 09:00:00", slips))  # two months
		self.assertIsNone(punch_fix._slip_month([], "2026-12-01 09:00:00", slips))


class TestAskHr(BulkCase):
	"""US-13: one private question to HR, once per request, changing nothing."""

	def setUp(self):
		super().setUp()
		self.emp, self.login = self.staff("Asker")
		self.absent_run(self.emp)
		self.req = self.file(self.emp)["name"]

	def ask(self, text="Not right: I was in", name=None, user=None):
		frappe.set_user(user or self.login)
		try:
			return punch_fix.ask_hr(name or self.req, text)
		finally:
			frappe.set_user("Administrator")

	def snapshot(self):
		return (frappe.db.get_value(REQUEST, self.req, ["docstatus", "alvoraa_review_status", "from_date", "to_date",
		                                                "alvoraa_disputed_on", "alvoraa_dispute_reason"]),
		        sorted(frappe.get_all(ATT, filters={"employee": self.emp}, fields=["name", "status", "modified"],
		                              as_list=True)))

	def test_it_changes_nothing_on_the_request_or_the_days_and_writes_no_field(self):
		before = self.snapshot()
		self.assertEqual(self.ask(), {"ok": True})
		self.assertEqual(self.snapshot(), before)
		self.assertIsNone(frappe.db.get_value(REQUEST, self.req, "alvoraa_disputed_on"))

	def test_once_per_request_and_then_the_card_says_so(self):
		self.ask()
		self.refused(lambda: self.ask(), "already sent HR a message")
		card = [r for r in self.as_list() if r["name"] == self.req][0]["filed_for_me"]
		self.assertTrue(card["asked"])
		self.assertFalse(card["can_ask_hr"])

	def test_a_todo_the_filing_manager_makes_does_not_close_the_employees_link(self):
		"""Review fix 4 (security F2, review m1): only a ToDo the employee's own login made counts as
		"asked". The manager knows the request's name and makes himself a ToDo that starts with it."""
		frappe.set_user(self.boss_email)
		try:
			frappe.get_doc({"doctype": "ToDo", "allocated_to": self.boss_email, "assigned_by": self.boss_email,
			                "description": self.req + " not a query"}).insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		card = [r for r in self.as_list() if r["name"] == self.req][0]["filed_for_me"]
		self.assertFalse(card["asked"])
		self.assertTrue(card["can_ask_hr"])
		self.assertEqual(self.ask(), {"ok": True})        # control: the real question still goes and still counts
		card = [r for r in self.as_list() if r["name"] == self.req][0]["filed_for_me"]
		self.assertTrue(card["asked"])

	def test_with_nobody_in_hr_to_receive_it_the_employee_is_told_and_nothing_is_said_to_be_sent(self):
		"""Review fix 2 (review M2, security F3): no HR login has this employee in scope."""
		with patch.object(punch_fix, "_hr_in_scope", return_value=[]):
			self.refused(lambda: self.ask(), "Nobody in HR")
		self.assertEqual(frappe.db.count("ToDo", {"description": ["like", self.req + " %"]}), 0)
		card = [r for r in self.as_list() if r["name"] == self.req][0]["filed_for_me"]
		self.assertTrue(card["can_ask_hr"])               # the link stays, since nothing was sent

	def as_list(self):
		frappe.set_user(self.login)
		try:
			return ac.my_requests()
		finally:
			frappe.set_user("Administrator")

	def test_who_may_not_ask_and_what_is_written_when_refused(self):
		other, other_login = self.staff("Other")
		self.refused(lambda: self.ask(user=other_login), "not about you")
		self.refused(lambda: self.ask(user=self.boss_email), "not about you")
		self.refused(lambda: self.ask(text=""), "Write what is not right")
		self.refused(lambda: self.ask(text="x" * 501), "500 characters")
		own = self.as_emp_own()
		self.refused(lambda: self.ask(name=own), "cannot send HR a message")
		with self.predated():
			hr_filed = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": add_days(self.first, -30),
			                           "to_date": add_days(self.first, -30), "reason": FIX, "explanation": "HR filed",
			                           "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True).name
		self.refused(lambda: self.ask(name=hr_filed), "cannot send HR a message")
		frappe.db.set_value(REQUEST, self.req, "alvoraa_review_status", "Declined")
		self.refused(lambda: self.ask(), "closed")
		self.assertEqual(frappe.db.count("ToDo", {"description": ["like", self.req + " %"]}), 0)

	def as_emp_own(self):
		frappe.set_user(self.login)
		try:
			with self.predated():
				return ac.raise_correction(str(add_days(self.first, -20)), str(add_days(self.first, -20)), FIX, "mine")["name"]
		finally:
			frappe.set_user("Administrator")

	def test_one_bell_for_each_hr_user_in_scope_and_nobody_else_and_no_words_in_it(self):
		hr3 = self.h._login("hr3", ("HR Manager",))
		self.h._employee("Hrthree", hr3)
		out1 = self.h._login("out1", ("HR User",))
		out2 = self.h._login("out2", ("HR Manager",))
		self.h._employee("Outone", out1, company=self.h.other_company)
		self.h._employee("Outtwo", out2, company=self.h.other_company)
		frappe.db.delete("Notification Log", {"for_user": ["in", [self.hr, self.hr2_login(), hr3, out1, out2, self.boss_email, self.login]]})
		self.ask("MARKERBELL words")
		inside = [self.hr, self.hr2_login(), hr3]
		for u in inside:
			bells = frappe.get_all("Notification Log", filters={"for_user": u}, fields=["subject", "email_content", "type"])
			self.assertEqual(len(bells), 1, u)
			self.assertIn("sent HR a query about a request filed by", bells[0].subject)
			self.assertNotIn("MARKERBELL", json.dumps(bells[0]))
			self.assertTrue(frappe.get_all("ToDo", filters={"allocated_to": u, "description": ["like", "%MARKERBELL%"]}))
		for u in (out1, out2, self.boss_email, self.login):
			self.assertEqual(frappe.db.count("Notification Log", {"for_user": u}), 0, u)
			self.assertEqual(frappe.db.count("ToDo", {"allocated_to": u}), 0, u)
		self.assertEqual(frappe.db.count("Email Queue", {"message": ["like", "%MARKERBELL%"]}), 0)

	def hr2_login(self):
		return frappe.db.get_value("User", {"email": ["like", self.h.tag.lower() + ".hr2.%"]}, "name")

	def test_hr_sees_one_line_on_the_card_and_the_manager_never_does(self):
		self.ask("MARKERCARD words")
		frappe.set_user(self.hr)
		try:
			card = [r for r in ac.to_review(limit=200) if r["name"] == self.req][0]
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(card["query_in_todo"])
		self.assertNotIn("MARKERCARD", json.dumps(card, default=str))
		other = self.h._login("hrx", ("HR Manager",))
		self.h._employee("Hrx", other, company=self.h.other_company)       # HR out of scope: no flag
		self.assertEqual(frappe.get_all("ToDo", filters={"allocated_to": other}), [])
		# nothing about a query reaches the manager's month or lists
		frappe.set_user(self.boss_email)
		try:
			seen = json.dumps(ac._my_requests_between(self.emp, self.first, self.last), default=str)
			self.assertNotIn("query", seen.lower())
			self.assertNotIn("MARKERCARD", seen)
		finally:
			frappe.set_user("Administrator")


class TestHrCount(BulkCase):
	"""AC-121: manager-filed requests still waiting for this month, among the people this HR looks after."""

	def count(self, user=None, month=None):
		frappe.set_user(user or self.hr)
		try:
			return punch_fix.before_payroll(month=month or str(self.first))["manager_waiting"]
		finally:
			frappe.set_user("Administrator")

	def test_only_waiting_manager_filed_requests_of_the_month_count_and_nothing_names_anyone(self):
		a, _ = self.staff("Ca")
		b, _ = self.staff("Cb")
		c, _ = self.staff("Cc")
		for e in (a, b, c):
			self.absent_run(e)
		base = self.count()
		self.file(a)
		self.file(b)
		declined = self.file(c)["name"]
		self.assertEqual(self.count(), base + 3)
		frappe.db.set_value(REQUEST, declined, "alvoraa_review_status", "Declined")
		self.assertEqual(self.count(), base + 2)
		# HR-filed, and an employee's own request, do not count
		frappe.set_user(self.hr)
		with self.predated():
			frappe.get_doc({"doctype": REQUEST, "employee": a, "from_date": add_days(self.first, -2), "to_date": add_days(self.first, -2),
			                "reason": FIX, "explanation": "HR", "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		frappe.set_user("Administrator")
		self.assertEqual(self.count(), base + 2)
		# another month does not count
		self.assertEqual(self.count(month=str(add_days(self.first, 62))), 0)
		# the figure is a bare number: it names nobody (the card's older rows list the HR-filed one, which is not this figure)
		self.assertIs(type(punch_fix.before_payroll(month=str(self.first))["manager_waiting"]), int)
		# not for a manager
		self.refused(lambda: self.count(user=self.boss_email), "Only HR")
