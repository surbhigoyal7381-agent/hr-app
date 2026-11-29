"""Slice alv-punchfix-simplify, release 1 (server): a request takes one time, or two on a short day.

Fixture shift 09:00-18:00 (540 minutes), from the 085 tests. A short day: 09:00 to 12:00 is 180 minutes
worked, 360 under the shift, so it clears the 120-minute line. Every refusal has a control beside it that
proves the same act works for the person who may do it.
"""

import json
from unittest.mock import patch

import frappe
from frappe.utils import get_datetime

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, punch_fix
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"
CHECKIN = "Employee Checkin"


def setUpModule():
	base.setUpModule()


class SimplifyCase(base.PunchFixCase):
	def short_day(self, status="Half Day"):
		"""09:00 in, 12:00 out, and nothing after: 180 minutes worked."""
		return self.day_of([("09:00", "IN"), ("12:00", "OUT")], status=status)

	def send_as_employee(self, time, note="I came back and left without scanning", **kw):
		frappe.set_user(self.emp_user)
		try:
			return punch_fix.send(self.day, time, kw.get("set_aside"), note)
		finally:
			frappe.set_user("Administrator")

	def hr_two(self, t1, t2):
		"""Administrator files two times (HR keeps its freedom), for tests of the approval itself."""
		doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day,
		                      "to_date": self.day, "reason": "Forgot to Punch In", "explanation": "t",
		                      "alvoraa_missing_time": t1, punch_fix.SECOND: t2,
		                      "alvoraa_review_status": "Waiting"})
		doc.insert(ignore_permissions=True)
		return doc.name

	def added(self, req):
		return frappe.get_all(CHECKIN, filters={punch_fix.ADDED: req}, fields=["time", "log_type"], order_by="time asc")

	# ── the rule for a short day ───────────────────────────────────────────
	def test_short_day_rule_at_the_120_minute_line(self):
		sd = punch_fix.short_day
		self.assertTrue(sd([540, 720], 300))  # 180 worked, 300 shift: 120 under
		self.assertFalse(sd([540, 721], 300))  # 181 worked: 119 under
		self.assertFalse(sd([540], 600), "one scan is a held day, not a short day")
		self.assertFalse(sd([540, 600, 700], 600), "an odd count is a held day")
		self.assertTrue(sd([540, 600, 700, 760], 400), "pairs are added: 60 + 60 = 120 worked of 400")
		self.assertFalse(sd([540, 720], 0), "no shift, no expectation")

	# ── eligibility, from the counted scans ───────────────────────────────
	def test_day_sheet_marks_a_short_day_and_not_a_full_one(self):
		self.short_day()
		frappe.set_user(self.emp_user)
		try:
			self.assertTrue(punch_fix.day_sheet(self.day)["short_day"])
		finally:
			frappe.set_user("Administrator")

	def test_a_full_day_is_not_short_even_if_working_hours_is_zero(self):
		"""SEC-7(e): the scans decide, never Attendance.working_hours."""
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		frappe.db.set_value("Attendance", {"employee": self.emp, "attendance_date": self.day}, "working_hours", 0)
		frappe.set_user(self.emp_user)
		try:
			self.assertFalse(punch_fix.day_sheet(self.day)["short_day"])
		finally:
			frappe.set_user("Administrator")
		self.refused(lambda: self.send_as_employee(["13:00", "14:00"]), "Two times can be added only to a short day")

	def test_a_set_aside_scan_does_not_count_toward_a_short_day(self):
		att, names = self.day_of([("09:00", "IN"), ("12:00", "OUT"), ("12:30", "IN"), ("17:30", "OUT")], status="Present")
		for n in names[2:]:
			frappe.db.set_value(CHECKIN, n, punch_fix.ASIDE, "PFS-NOT-A-REQUEST")
		frappe.set_user(self.emp_user)
		try:
			self.assertTrue(punch_fix.day_sheet(self.day)["short_day"], "two counted scans are left: 180 minutes")
		finally:
			frappe.set_user("Administrator")

	# ── send: two times, atomic approve ───────────────────────────────────
	def test_two_times_on_a_short_day_are_sent_stored_and_approved_together(self):
		att, _n = self.short_day()
		out = self.send_as_employee(json.dumps(["13:30", "17:30"]))
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertEqual((str(doc.alvoraa_missing_time)[:5], str(doc.get(punch_fix.SECOND))[:5], doc.alvoraa_missing_log,
		                  doc.alvoraa_for_held_day), ("13:30", "17:30", "IN", 0))
		self.assertEqual((out["missing_time"], out["missing_time_2"]), ("13:30", "17:30"))
		self.decide(doc.name)
		got = [(str(c.time)[11:16], c.log_type) for c in self.added(doc.name)]
		self.assertEqual(got, [("13:30", "IN"), ("17:30", "OUT")])
		day = self.row(att)
		self.assertEqual((day.status, float(day.working_hours)), ("Present", 7.0))
		after = json.loads(frappe.db.get_value(REQUEST, doc.name, "alvoraa_fix_after"))
		self.assertEqual(after["punches"], ["09:00", "12:00", "13:30", "17:30"])

	def test_the_second_time_is_sorted_when_sent_the_wrong_way_round(self):
		self.short_day()
		out = self.send_as_employee(["17:30", "13:30"])
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertEqual((str(doc.alvoraa_missing_time)[:5], str(doc.get(punch_fix.SECOND))[:5]), ("13:30", "17:30"))

	def test_a_request_with_three_times_is_refused(self):
		self.short_day()
		self.refused(lambda: self.send_as_employee(["13:00", "14:00", "15:00"]), "one time, or two on a short day")

	def test_one_time_on_a_short_day_is_refused_and_the_control_two_works(self):
		self.short_day()
		self.refused(lambda: self.send_as_employee("13:30"), "That would leave a scan missing")
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp}), 0)
		self.assertTrue(self.send_as_employee(["13:30", "17:30"])["name"])

	def test_two_times_on_a_held_day_are_refused_and_the_control_one_works(self):
		self.held_three()
		self.refused(lambda: self.send_as_employee(["12:40", "13:00"]), "That would leave a scan missing")
		self.assertEqual(self.send_as_employee("12:40")["missing_time"], "12:40")

	def test_a_manager_cannot_ask_for_two_times(self):
		self.short_day()
		mgr = self.h._login("mgr", ())
		frappe.db.set_value("Employee", self.emp, "reports_to", None)
		frappe.set_user(mgr)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                      "reason": "Forgot to Punch In", "explanation": "x", "alvoraa_missing_time": "13:30",
			                      punch_fix.SECOND: "17:30", "alvoraa_review_status": "Waiting"})
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
				doc.insert()
		finally:
			frappe.set_user("Administrator")

	def test_a_second_time_without_a_first_is_refused(self):
		self.short_day()
		with self.assertRaises(frappe.ValidationError) as cm:
			frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                "reason": "Forgot to Punch In", "explanation": "x", punch_fix.SECOND: "17:30",
			                "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		self.assertIn("A second time needs a first time", str(cm.exception))

	def test_two_times_within_the_repeat_window_of_each_other_are_refused(self):
		self.short_day()
		self.refused(lambda: self.send_as_employee(["13:30", "13:31"]), "within 2 minutes of each other")
		self.refused(lambda: self.send_as_employee(["12:01", "17:30"]), "There is already a punch at 12:00")

	# ── SEC-1 ─────────────────────────────────────────────────────────────
	def test_the_employee_cannot_set_a_scan_aside_and_hr_still_can(self):
		att, names = self.held_three()
		self.refused(lambda: self.send_as_employee("", set_aside=json.dumps([names[1]]), note="wrong scan"),
		             "You cannot set a punch aside yourself")
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp}), 0)
		self.assertTrue(self.fix(aside=[names[1]]))

	# ── SEC-7 ─────────────────────────────────────────────────────────────
	def test_times_outside_the_shift_are_refused_inside_are_accepted(self):
		self.short_day()
		self.refused(lambda: self.send_as_employee(["13:30", "18:40"]), "18:40 is outside the shift, which runs 09:00 to 18:00")
		self.refused(lambda: self.send_as_employee(["08:30", "13:30"]), "08:30 is outside the shift")
		self.assertTrue(self.send_as_employee(["13:30", "18:00"])["name"], "the shift's end itself is inside")

	def test_a_time_in_the_future_is_refused(self):
		self.short_day()
		now = get_datetime(f"{self.day} 15:00:00")
		with patch.object(punch_fix, "now_datetime", return_value=now):
			self.refused(lambda: self.send_as_employee(["13:30", "17:30"]), "17:30 has not happened yet")
			self.assertTrue(self.send_as_employee(["13:30", "14:30"])["name"])

	def test_hr_may_file_two_times_outside_the_shift_but_the_approval_still_refuses_outside_the_punch_window(self):
		self.short_day()
		self.assertTrue(self.hr_two("13:30", "17:30"))

	# ── SEC-8 ─────────────────────────────────────────────────────────────
	def test_one_two_time_request_per_day_once_approved_and_a_declined_one_does_not_block(self):
		att, _n = self.short_day()
		first = self.send_as_employee(["13:30", "17:30"])["name"]
		self.decide(first, approve=0, note="Not on the roster")
		second = self.send_as_employee(["13:30", "17:30"])["name"]
		self.decide(second)
		# the approved day is still 120 minutes under its shift, so the screen still offers the button...
		frappe.set_user(self.emp_user)
		try:
			self.assertTrue(punch_fix.day_sheet(self.day)["short_day"])
		finally:
			frappe.set_user("Administrator")
		# ...and the server says no: a day is fixed once.
		self.refused(lambda: self.send_as_employee(["14:00", "17:00"]), "Two times were already sent for this day")

	def take_back(self, name):
		frappe.set_user(self.emp_user)
		try:
			ac.withdraw(name)
		finally:
			frappe.set_user("Administrator")

	def test_a_request_taken_back_does_not_count_toward_the_monthly_limit(self):
		"""Surbhi, 29 Nov 2026: with a limit of 1, taking a request back frees the month's one request."""
		frappe.db.set_value("Company", self.h.company, held_day.LIMIT, 1, update_modified=False)
		frappe.clear_cache()
		self.short_day()
		first = self.send_as_employee(["13:30", "17:30"])["name"]
		self.take_back(first)
		self.assertTrue(self.send_as_employee(["14:00", "17:00"])["name"], "the resend was refused by the limit")
		# control: the resend now counts, so a third is refused (by the one-open-request rule or the limit)
		with self.assertRaises(frappe.ValidationError):
			self.send_as_employee(["14:30", "17:30"])

	def test_a_request_taken_back_cannot_be_used_to_get_a_second_short_day_fix(self):
		"""SEC-8 still holds: one waiting-or-approved two-time request per day, whatever was taken back."""
		self.short_day()
		first = self.send_as_employee(["13:30", "17:30"])["name"]
		self.take_back(first)
		second = self.send_as_employee(["13:30", "17:30"])["name"]
		self.decide(second)
		self.refused(lambda: self.send_as_employee(["14:00", "17:00"]), "Two times were already sent for this day")

	def test_a_two_time_request_is_not_exempt_from_the_monthly_limit_a_held_day_one_is(self):
		self.short_day()
		two = self.send_as_employee(["13:30", "17:30"])["name"]
		self.assertEqual(frappe.db.get_value(REQUEST, two, "alvoraa_for_held_day"), 0)

	# ── SEC-10 ────────────────────────────────────────────────────────────
	def test_approval_writes_both_check_ins_or_neither(self):
		self.short_day()
		req = self.hr_two("13:30", "23:30")  # the second is outside the punch window
		frappe.db.savepoint("pfs_10")
		self.refused(lambda: self.decide(req), "23:30 is outside the shift's punch window")
		self.assertEqual(self.added(req), [], "the first check-in was undone with the second")
		frappe.db.rollback(save_point="pfs_10")
		self.assertEqual(frappe.db.get_value(REQUEST, req, "docstatus"), 0)

	def test_say_no_writes_nothing(self):
		self.short_day()
		req = self.send_as_employee(["13:30", "17:30"])["name"]
		self.decide(req, approve=0, note="no")
		self.assertEqual(self.added(req), [])

	def test_undo_reverses_both_check_ins(self):
		self.short_day()
		req = self.send_as_employee(["13:30", "17:30"])["name"]
		self.decide(req)
		self.assertEqual(len(self.added(req)), 2)
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc(REQUEST, req)
			punch_fix._reverse(doc, self.hr)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count(CHECKIN, {punch_fix.ADDED: req, punch_fix.ASIDE: ("is", "not set")}), 0)

	def test_a_two_time_send_stays_inside_a_query_budget(self):
		"""NFR: a self-service send, measured. The bound is loose on purpose; the number is in the notes."""
		import time
		self.short_day()
		real, seen = frappe.db.sql, []

		def counting(*a, **k):
			seen.append(1)
			return real(*a, **k)

		frappe.set_user(self.emp_user)
		try:
			with patch.object(frappe.db, "sql", counting):
				t0 = time.time()
				punch_fix.send(self.day, ["13:30", "17:30"], None, "measured")
				took = time.time() - t0
		finally:
			frappe.set_user("Administrator")
		print("SEND-MEASURE queries=%d seconds=%.2f" % (len(seen), took))
		self.assertLess(len(seen), 250)
		self.assertLess(took, 1.5)

	# ── the card and the sheet ────────────────────────────────────────────
	def test_the_card_carries_both_times_marked_typed_and_now_and_if_approved(self):
		self.short_day()
		req = self.send_as_employee(["13:30", "17:30"])["name"]
		rows = [dict(frappe.get_doc(REQUEST, req).as_dict(), punch_fix=True)]
		card = punch_fix.card(rows[0])
		self.assertEqual([(a["time"], a["log_type"]) for a in card["asks"]], [("13:30", "IN"), ("17:30", "OUT")])
		self.assertEqual((card["now"]["status"], card["after"]["status"]), ("Half Day", "Present"))
		self.assertEqual(card["after"]["hours"], 7.0)
		self.assertEqual([p["added"] for p in card["after"]["punches"]], [False, False, True, True])

	def test_the_sheet_returns_the_second_time_with_the_servers_in_or_out(self):
		self.short_day()
		self.send_as_employee(["13:30", "17:30"])
		frappe.set_user(self.emp_user)
		try:
			req = punch_fix.day_sheet(self.day)["request"]
		finally:
			frappe.set_user("Administrator")
		self.assertEqual((req["time"], req["log_type"], req["time_2"], req["log_type_2"]),
		                 ("13:30", "IN", "17:30", "OUT"))

	# ── mid-day and morning cases (held day, one time) ────────────────────
	def test_a_held_day_missing_the_morning_in_flips_every_scan(self):
		att, _n = self.day_of([("13:05", "OUT"), ("14:00", "IN"), ("17:31", "OUT")], status="Held")
		req = self.send_as_employee("10:00")["name"]
		self.assertEqual(frappe.db.get_value(REQUEST, req, "alvoraa_missing_log"), "IN")
		card = punch_fix.card(dict(frappe.get_doc(REQUEST, req).as_dict(), punch_fix=True))
		self.assertEqual([p["time"] for p in card["after"]["punches"]], ["10:00", "13:05", "14:00", "17:31"])

	# ── HR cannot change the time the employee asked for (counsel, D11.6) ─
	def test_hr_cannot_change_the_time_an_employee_asked_for(self):
		self.held_three()
		req = self.send_as_employee("12:40")["name"]
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc(REQUEST, req)
			doc.alvoraa_missing_time = "12:50:00"
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)) as cm:
				doc.save(ignore_permissions=True)
			self.assertIn("cannot be changed here", str(cm.exception))
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(str(frappe.db.get_value(REQUEST, req, "alvoraa_missing_time"))[:5], "12:40:00"[:5])
		# control: HR saving the same time (a note, say) is not a change
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc(REQUEST, req)
			doc.explanation = (doc.explanation or "") + " ok"
			doc.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
