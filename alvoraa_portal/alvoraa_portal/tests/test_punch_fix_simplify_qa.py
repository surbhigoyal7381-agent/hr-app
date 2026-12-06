"""Slice alv-punchfix-simplify, release 1: independent checks by the test engineer (not the builder).

Fills the places the builder's module does not reach: the exact numbers of D11 (a), the mid-day and
morning-IN cases through approval, a night shift (SEC-7 f), an edit of a waiting request, the REST and
Desk doors for SEC-1, SEC-8 and the HR-cannot-change-the-time rule, a forced failure of the second
check-in (SEC-10), the monthly limit, who may decide, and what the security log carries (SEC-1, PRIV).
Same fixtures as the 087 suite: shift 09:00-18:00, no real person.
"""

import json
from unittest.mock import patch

import frappe
from frappe.model.document import Document

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import punch_fix
from alvoraa_portal.tests import test_held_day_085 as hd
from alvoraa_portal.tests import test_punch_fix_087 as base
from alvoraa_portal.tests import test_punch_fix_simplify as _simp  # the module, so its tests are not collected twice

REQUEST = "Attendance Request"
CHECKIN = "Employee Checkin"


def setUpModule():
	base.setUpModule()


class QACase(base.PunchFixCase):
	short_day = _simp.SimplifyCase.short_day
	send_as_employee = _simp.SimplifyCase.send_as_employee
	hr_two = _simp.SimplifyCase.hr_two
	added = _simp.SimplifyCase.added

	def set_shift(self, start, end):
		was = frappe.db.get_value("Shift Type", hd.SHIFT, ["start_time", "end_time"], as_dict=True)
		self.addCleanup(self._restore_shift, was)
		frappe.db.set_value("Shift Type", hd.SHIFT, {"start_time": start, "end_time": end})
		frappe.clear_document_cache("Shift Type", hd.SHIFT)

	def _restore_shift(self, was):
		frappe.db.set_value("Shift Type", hd.SHIFT, {"start_time": was.start_time, "end_time": was.end_time})
		frappe.clear_document_cache("Shift Type", hd.SHIFT)

	def types_on_the_day(self):
		return [(str(c.time)[11:16], c.log_type) for c in frappe.get_all(
			CHECKIN, filters={"employee": self.emp}, fields=["time", "log_type"], order_by="time asc")]

	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	# ── D11 (a), with the numbers of the spec ─────────────────────────────
	def test_d11_a_scans_10_00_and_13_01_times_14_00_and_20_30_become_two_pairs(self):
		self.set_shift("10:00:00", "20:30:00")
		att, _n = self.day_of([("10:00", "IN"), ("13:01", "OUT")], status="Half Day")
		out = self.send_as_employee(json.dumps(["14:00", "20:30"]))
		self.assertEqual((out["missing_time"], out["missing_time_2"]), ("14:00", "20:30"))
		self.decide(out["name"])
		self.assertEqual(self.types_on_the_day(), [("10:00", "IN"), ("13:01", "OUT"), ("14:00", "IN"), ("20:30", "OUT")])
		day = self.row(att)
		self.assertEqual((day.status, round(float(day.working_hours), 2)), ("Present", 9.52))
		after = json.loads(frappe.db.get_value(REQUEST, out["name"], "alvoraa_fix_after"))
		self.assertEqual(after["punches"], ["10:00", "13:01", "14:00", "20:30"])

	# ── the new cases, through approval ───────────────────────────────────
	def test_mid_day_missing_10_02_13_05_20_31_add_14_00_makes_two_pairs(self):
		att, _n = self.day_of([("10:02", "IN"), ("13:05", "OUT"), ("20:31", "IN")], status="Held")
		out = self.send_as_employee("14:00")
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "alvoraa_missing_log"), "IN")
		self.decide(out["name"])
		day = self.row(att)
		self.assertEqual((day.status, round(float(day.working_hours), 2)), ("Present", round(3 + 3 / 60 + 6 + 31 / 60, 2)))
		after = json.loads(frappe.db.get_value(REQUEST, out["name"], "alvoraa_fix_after"))
		self.assertEqual(after["punches"], ["10:02", "13:05", "14:00", "20:31"])
		self.assertIn(("14:00", "IN"), self.types_on_the_day())

	def test_morning_in_missing_13_05_14_00_20_31_add_10_00_flips_all_three_scans(self):
		att, _n = self.day_of([("13:05", "IN"), ("14:00", "OUT"), ("20:31", "IN")], status="Held")
		out = self.send_as_employee("10:00")
		self.decide(out["name"])
		self.assertIn(("10:00", "IN"), self.types_on_the_day())
		day = self.row(att)
		self.assertEqual((day.status, round(float(day.working_hours), 2)), ("Present", round(3 + 5 / 60 + 6 + 31 / 60, 2)))

	# ── SEC-7 (f): a night shift, an added time after midnight, inside the shift ──
	def test_sec7_f_a_night_shift_time_after_midnight_inside_the_shift_is_accepted(self):
		self.set_shift("21:00:00", "06:00:00")
		self.day_of([("21:00", "IN"), ("23:00", "OUT")], status="Half Day")
		out = self.send_as_employee(["00:30", "05:30"])
		self.assertTrue(out["name"])

	# ── an edit of a waiting request is held to the same rules (SEC-7 on every door) ──
	def test_the_employee_cannot_widen_a_waiting_request_by_editing_it(self):
		self.short_day()
		name = self.send_as_employee(["13:30", "17:30"])["name"]

		def edit():
			doc = frappe.get_doc(REQUEST, name)
			doc.set(punch_fix.SECOND, "21:30:00")  # outside the shift, which ends 18:00
			doc.save()
		self.refused(lambda: self.as_user(self.emp_user, edit), "cannot be changed here")

	def test_the_employee_cannot_turn_a_one_time_request_into_two_by_editing_it(self):
		self.held_three()
		name = self.send_as_employee("12:40")["name"]

		def edit():
			doc = frappe.get_doc(REQUEST, name)
			doc.set(punch_fix.SECOND, "13:10:00")
			doc.save()
		self.refused(lambda: self.as_user(self.emp_user, edit))

	def test_sec1_the_employee_cannot_add_a_set_aside_to_their_own_waiting_request_by_editing_it(self):
		att, names = self.held_three()
		name = self.send_as_employee("12:40")["name"]

		def edit():
			doc = frappe.get_doc(REQUEST, name)
			doc.alvoraa_set_aside = names[1]
			doc.save()
		# Fix round 1 chose "no edit once sent" over re-running the creation checks, so the sentence is the edit one.
		self.refused(lambda: self.as_user(self.emp_user, edit), "cannot be changed here")

	# ── SEC-1 through the REST insert (AC-35) ─────────────────────────────
	def test_sec1_rest_insert_by_the_employee_with_a_set_aside_is_refused_and_creates_nothing(self):
		att, names = self.held_three()
		payload = {"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
		           "reason": "Other", "explanation": "wrong scan", "alvoraa_set_aside": names[1],
		           "alvoraa_review_status": "Waiting"}
		self.refused(lambda: self.as_user(self.emp_user, lambda: frappe.client.insert(payload)),
		             "You cannot set a punch aside yourself")
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp}), 0)
		# control: the same insert with no set-aside and a time that completes the day is accepted
		ok = dict(payload, alvoraa_set_aside=None, alvoraa_missing_time="12:40:00", alvoraa_missing_log="IN")
		self.assertTrue(self.as_user(self.emp_user, lambda: frappe.client.insert(ok)))

	def test_sec1_the_refusal_is_logged_without_the_time_or_the_reason(self):
		att, names = self.held_three()
		secret = "zz-private-reason-qa"
		lines = base.security_lines_from_a_fresh_process(lambda: self.refused(
			lambda: self.send_as_employee("", set_aside=json.dumps([names[1]]), note=secret), "cannot set a punch aside"))
		mine = [x for x in lines if "SEC-1" in x]
		self.assertTrue(mine, "no SEC-1 line was written: %r" % lines)
		self.assertFalse([x for x in lines if secret in x or "12:00" in x], "the log carries the reason or a time")

	# ── SEC-8 through the REST insert ─────────────────────────────────────
	def test_sec8_a_second_two_time_request_by_rest_insert_is_refused_once_the_first_is_approved(self):
		self.short_day()
		first = self.send_as_employee(["13:30", "17:30"])["name"]
		self.decide(first)
		payload = {"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day, "reason": "Other",
		           "explanation": "again", "alvoraa_missing_time": "14:00:00", punch_fix.SECOND: "16:00:00",
		           "alvoraa_review_status": "Waiting"}
		self.refused(lambda: self.as_user(self.emp_user, lambda: frappe.client.insert(payload)), "Two times were already sent")

	# ── counsel D11.6: HR cannot change the employee's time, on the Desk and on REST ──
	def waiting_pair(self):
		self.short_day()
		return self.send_as_employee(["13:30", "17:30"])["name"]

	def test_d11_6_hr_cannot_change_either_time_through_the_rest_set_value(self):
		name = self.waiting_pair()
		for field, value in (("alvoraa_missing_time", "13:40:00"), (punch_fix.SECOND, "17:40:00")):
			self.refused(lambda: self.as_user(self.hr, lambda: frappe.client.set_value(REQUEST, name, field, value)),
			             "cannot be changed here")
		doc = frappe.get_doc(REQUEST, name)
		self.assertEqual((str(doc.alvoraa_missing_time)[:5], str(doc.get(punch_fix.SECOND))[:5]), ("13:30", "17:30"))
		# control: HR can still write something that is neither a time nor the employee's reason (the reason is
		# locked too since security m2, 29 Nov)
		self.assertTrue(self.as_user(self.hr, lambda: frappe.client.set_value(REQUEST, name, "alvoraa_review_note", "HR note ok")))

	def test_d11_6_hr_cannot_change_the_time_through_the_desk_save(self):
		name = self.waiting_pair()

		def desk_save():
			doc = frappe.get_doc(REQUEST, name)
			doc.alvoraa_missing_time = "13:45:00"
			from frappe.desk.form.save import savedocs
			savedocs(json.dumps(doc.as_dict(), default=str), "Save")
		self.refused(lambda: self.as_user(self.hr, desk_save), "cannot be changed here")
		self.assertEqual(str(frappe.db.get_value(REQUEST, name, "alvoraa_missing_time"))[:5], "13:30")

	def test_d11_6_hr_cannot_add_or_remove_the_second_time_and_administrator_is_no_exception(self):
		self.held_three()
		one = self.send_as_employee("12:40")["name"]
		self.refused(lambda: self.as_user(self.hr, lambda: frappe.client.set_value(REQUEST, one, punch_fix.SECOND, "13:10:00")),
		             "cannot be changed here")
		self.refused(lambda: self.as_user("Administrator", lambda: frappe.client.set_value(REQUEST, one, "alvoraa_missing_time", "12:45:00")),
		             "cannot be changed here")

	def test_d11_6_hr_may_approve_unchanged_and_the_stored_times_are_the_employees(self):
		name = self.waiting_pair()
		self.decide(name)
		self.assertEqual([(str(c.time)[11:16]) for c in self.added(name)], ["13:30", "17:30"])

	# ── SEC-10: force the SECOND insert to fail ───────────────────────────
	def test_sec10_a_failed_second_check_in_leaves_no_first_check_in_and_the_request_waiting(self):
		att, _n = self.short_day()
		name = self.send_as_employee(["13:30", "17:30"])["name"]
		before = self.row(att)
		real, seen = Document.insert, []

		def flaky(doc, *a, **k):
			if doc.doctype == CHECKIN and doc.get(punch_fix.ADDED):
				seen.append(1)
				if len(seen) == 2:
					raise frappe.ValidationError("forced failure of the second check-in")
			return real(doc, *a, **k)

		frappe.db.savepoint("qa_sec10")
		with patch.object(Document, "insert", flaky):
			self.refused(lambda: self.decide(name), "forced failure")
		self.assertEqual(len(seen), 2, "the test never reached the second insert")
		self.assertEqual(self.added(name), [], "the first check-in survived the failure of the second")
		after = self.row(att)
		self.assertEqual((after.status, after.working_hours), (before.status, before.working_hours))
		frappe.db.rollback(save_point="qa_sec10")
		self.assertEqual((frappe.db.get_value(REQUEST, name, "docstatus"), frappe.db.get_value(REQUEST, name, "alvoraa_review_status")), (0, "Waiting"))

	# ── the monthly limit ─────────────────────────────────────────────────
	def ordinary_request_on_another_day(self):
		# The limit counts one calendar month, so the other day must be in the same month as
		# `self.day` (five days before today). The day before crossed into the month before on
		# the 6th of every month and the limit never fired (CI #585, 6 Dec 2026, ALV-586).
		other = frappe.utils.add_days(self.day, -1)
		if frappe.utils.getdate(other).month != frappe.utils.getdate(self.day).month:
			other = frappe.utils.add_days(self.day, 1)

		def go():
			return frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": other,
			                       "to_date": other, "reason": "Other", "explanation": "qa",
			                       "alvoraa_review_status": "Waiting"}).insert()
		return self.as_user(self.emp_user, go)

	def test_a_short_day_request_counts_toward_the_monthly_limit(self):
		self.short_day()
		self.h.set_switch(1, limit=1)
		self.send_as_employee(["13:30", "17:30"])
		self.refused(self.ordinary_request_on_another_day, "You have used your 1 requests")

	def test_a_held_day_request_does_not_count_toward_the_monthly_limit_control(self):
		self.held_three()
		self.h.set_switch(1, limit=1)
		self.send_as_employee("12:40")
		self.assertTrue(self.ordinary_request_on_another_day().name)

	# ── who may decide a two-time request ─────────────────────────────────
	def test_hr_of_another_company_a_peer_and_the_raiser_cannot_decide_it_and_nothing_is_written(self):
		name = self.waiting_pair()
		other = self.h._login("ohr", ("HR Manager",))
		self.h._employee("Ohr", other, company=self.h.other_company)
		peer = self.h._login("peer", ())
		self.h._employee("Peer", peer)
		for who in (other, peer, self.emp_user):
			frappe.db.savepoint("qa_decide")
			self.refused(lambda who=who: self.decide(name, by=who), )
			frappe.db.rollback(save_point="qa_decide")
			self.assertEqual(self.added(name), [])
			self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 0)

	# ── PRIV: a refusal never quotes the reason ───────────────────────────
	def test_a_refusal_sentence_does_not_quote_the_reason(self):
		self.short_day()
		secret = "zz-private-reason-qa2"
		text = self.refused(lambda: self.send_as_employee(["13:30", "18:40"], note=secret), "outside the shift")
		self.assertNotIn(secret, text)

	# ── SEC-2: an extra log_type in the call changes nothing ──────────────
	def test_sec2_a_log_type_in_the_call_is_not_read(self):
		self.held_three()
		frappe.set_user(self.emp_user)
		try:
			# 18:00 OUT is the last scan; 08:30 must be an IN whatever the caller says
			out = frappe.call(punch_fix.send, date=self.day, time="08:30", set_aside=None, note="x", log_type="OUT")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "alvoraa_missing_log"), "IN")
