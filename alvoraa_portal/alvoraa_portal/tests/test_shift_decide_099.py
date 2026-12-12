"""Slice 099 (US-13): the one new write, `hr_api.decide_shift_request`.

The named approver approves or declines a shift request. Approve makes Frappe HR
create a Shift Assignment, so the shift changes from the start date and pay
follows it: every rule here guards that.

Rules, by spec number: AC-72 POST only, AC-73 approve and the reply keys, AC-74
not the approver, AC-75 the raiser, AC-76 / AC-112 who decided it, AC-77 the
reason, AC-78 start date, AC-79 the lock, AC-80 overlap, AC-81 the history row,
AC-92 company, ALV-391 the real security log. Synthetic people only (S099).
"""
import json
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from alvoraa_portal import hr_api
from alvoraa_portal.tests import fixtures_099 as fx

NOT_YOURS = "Only the approver named on this request can decide it."


class _ShiftWorld(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.w = fx.people()
		fx.shift_type()

	def setUp(self):
		super().setUp()
		fx.clear(self.w)
		self.future = add_days(nowdate(), 5)

	def tearDown(self):
		fx.clear(self.w)
		super().tearDown()

	def _as(self, login):
		frappe.set_user(login)
		frappe.clear_cache(user=login)

	def decide(self, name, action="approve", reason=None, login=None):
		self._as(login or self.w.boss)
		try:
			out = hr_api.decide_shift_request(name, action, reason)
			frappe.db.commit()   # a request commits when it ends; the next one starts from here
			return out
		finally:
			frappe.set_user("Administrator")

	def set(self, name, **values):
		frappe.db.set_value("Shift Request", name, values, update_modified=False)
		frappe.db.commit()

	def refused(self, name, action="approve", reason=None, login=None, kind=frappe.ValidationError):
		with self.assertRaises(kind) as ctx:
			self.decide(name, action, reason, login)
		frappe.db.rollback()
		return str(ctx.exception)

	def assignments(self, name):
		return frappe.get_all("Shift Assignment", filters={"shift_request": name, "docstatus": 1},
		                      fields=["name", "start_date", "company", "employee"])


class TestOnlyPost(_ShiftWorld):
	def test_a_get_cannot_decide(self):
		# AC-72 (registry level; a real HTTP GET is not run here, see the notes).
		# Break-check: remove `methods=["POST"]`.
		self.assertEqual(
			frappe.allowed_http_methods_for_whitelisted_func.get(hr_api.decide_shift_request), ["POST"])


class TestApprove(_ShiftWorld):
	def test_approve_makes_one_assignment_and_replies_with_two_keys(self):
		name = fx.shift_request(self.w, self.future)
		out = self.decide(name)
		self.assertEqual(out, {"name": name, "status": "Approved"})
		self.assertEqual(frappe.db.get_value("Shift Request", name, "docstatus"), 1)
		made = self.assignments(name)
		self.assertEqual(len(made), 1)
		self.assertEqual(str(made[0].start_date), self.future)
		# PRIV-5: Frappe's "Shift Assignment: X created for Employee: Y" never reaches the browser.
		self.assertFalse(frappe.local.message_log)
		self.assertNotIn(made[0].name, json.dumps(out))

	def test_the_assignment_gets_the_employees_company_not_the_requests(self):
		# AC-92. Break-check: remove the company line in `decide_shift_request`.
		name = fx.shift_request(self.w, self.future)
		self.set(name, company="No Such Company Ltd")
		self.decide(name)
		made = self.assignments(name)
		self.assertEqual(made[0].company, frappe.db.get_value("Employee", self.w.emp, "company"))

	def test_a_request_starting_today_can_be_decided(self):
		# AC-78 boundary: exactly today is allowed.
		name = fx.shift_request(self.w, nowdate())
		self.assertEqual(self.decide(name)["status"], "Approved")

	def test_approving_today_leaves_a_punch_and_a_marked_day_alone(self):
		# OPS-33 / AC-82: what approving a shift that starts TODAY does to a punch the person
		# already made and a day already marked. The page warns about it before the tap. This
		# test records what really happens, so the warning text cannot drift from the truth.
		stamp = frappe.utils.now_datetime().replace(hour=9, minute=5, second=0, microsecond=0)
		checkin = frappe.get_doc({"doctype": "Employee Checkin", "employee": self.w.emp,
		                          "time": stamp, "log_type": "IN"}).insert(ignore_permissions=True)
		att = frappe.get_doc({"doctype": "Attendance", "employee": self.w.emp, "attendance_date": nowdate(),
		                      "status": "Present", "company": frappe.db.get_value("Employee", self.w.emp, "company")})
		att.flags.ignore_validate = True
		att.insert(ignore_permissions=True)
		att.submit()
		frappe.db.commit()
		try:
			name = fx.shift_request(self.w, nowdate())
			self.decide(name)
			after = frappe.db.get_value("Attendance", att.name, ["status", "docstatus", "shift"], as_dict=True)
			punch = frappe.db.get_value("Employee Checkin", checkin.name, ["time", "shift", "skip_auto_attendance"], as_dict=True)
			print("\n099 OPS-33 attendance after approving today's shift:", dict(after), "| punch:", dict(punch))
			self.assertEqual((after.status, after.docstatus), ("Present", 1))
			self.assertEqual(punch.time, stamp)
		finally:
			frappe.db.delete("Employee Checkin", {"name": checkin.name})
			frappe.db.sql("update `tabAttendance` set docstatus=2 where name=%s", att.name)
			frappe.db.delete("Attendance", {"name": att.name})
			frappe.db.commit()

	def test_a_request_that_started_in_the_past_is_refused_and_stays_draft(self):
		# AC-78. Break-check: remove the date line.
		name = fx.shift_request(self.w, self.future)
		self.set(name, from_date=add_days(nowdate(), -3), to_date=add_days(nowdate(), -3))
		for action in ("approve", "decline"):
			said = self.refused(name, action, reason="no")
			self.assertIn("starts in the past", said)
		self.assertEqual(frappe.db.get_value("Shift Request", name, "docstatus"), 0)
		self.assertFalse(self.assignments(name))

	def test_an_overlap_shows_frappes_sentence_and_leaves_the_request_draft(self):
		# AC-80.
		first = fx.shift_request(self.w, self.future, add_days(self.future, 3))
		second = fx.shift_request(self.w, add_days(self.future, 8), add_days(self.future, 10))
		self.decide(first)
		# An approved request whose dates now overlap another draft is Frappe's call.
		self.set(second, from_date=add_days(self.future, 2), to_date=add_days(self.future, 6))
		said = self.refused(second)
		self.assertTrue(said)
		self.assertEqual(frappe.db.get_value("Shift Request", second, "docstatus"), 0)
		self.assertEqual(len(self.assignments(second)), 0)

	def test_the_history_row_names_the_approver(self):
		# AC-81 / SEC-14. Tests write no Version rows unless asked.
		name = fx.shift_request(self.w, self.future)
		with mock.patch.object(frappe, "in_test", False):
			self.decide(name)
		self.assertEqual(frappe.db.get_value("Shift Request", name, "modified_by"), self.w.boss)
		versions = frappe.get_all("Version", filters={"ref_doctype": "Shift Request", "docname": name},
		                          fields=["owner", "data"])
		self.assertTrue([v for v in versions if v.owner == self.w.boss and "Approved" in v.data])


class TestDecline(_ShiftWorld):
	def test_decline_needs_a_reason_of_one_to_140_letters(self):
		# AC-77.
		name = fx.shift_request(self.w, self.future)
		self.assertIn("Write a short reason first.", self.refused(name, "decline", ""))
		self.assertIn("140", self.refused(name, "decline", "x" * 141))
		self.assertEqual(frappe.db.get_value("Shift Request", name, "docstatus"), 0)

	def test_decline_stores_the_reason_escaped_and_makes_no_assignment(self):
		name = fx.shift_request(self.w, self.future)
		hostile = "<img src=x onerror=alert(1)>"
		out = self.decide(name, "decline", hostile)
		self.assertEqual(out["status"], "Rejected")
		self.assertFalse(self.assignments(name))
		note = frappe.get_all("Comment", filters={"reference_doctype": "Shift Request",
		                                          "reference_name": name,
		                                          "subject": hr_api.DECLINE_REASON_SUBJECT},
		                      fields=["content", "owner"])
		self.assertEqual(len(note), 1)
		self.assertNotIn("<img", note[0].content)
		self.assertEqual(note[0].owner, self.w.boss)

	def test_approve_ignores_a_reason(self):
		name = fx.shift_request(self.w, self.future)
		self.assertEqual(self.decide(name, "approve", "ignored")["status"], "Approved")
		self.assertFalse(frappe.get_all("Comment", filters={"reference_doctype": "Shift Request",
		                                                    "reference_name": name,
		                                                    "subject": hr_api.DECLINE_REASON_SUBJECT}))

	def test_a_word_that_is_not_approve_or_decline_changes_nothing(self):
		name = fx.shift_request(self.w, self.future)
		self.assertIn("Choose Approve or Decline", self.refused(name, "reject"))
		self.assertEqual(frappe.db.get_value("Shift Request", name, "docstatus"), 0)


class TestWhoMayDecide(_ShiftWorld):
	def test_hr_who_is_not_the_named_approver_is_refused_with_the_same_words_as_an_unknown_name(self):
		# AC-74 / 01c Q5. Break-check: delete the approver check.
		name = fx.shift_request(self.w, self.future)
		real = self.refused(name, login=self.w.hr, kind=frappe.PermissionError)
		unknown = self.refused("SFT-REQ-NO-SUCH", login=self.w.hr, kind=frappe.PermissionError)
		self.assertIn(NOT_YOURS, real)
		self.assertEqual(real, unknown)
		self.assertEqual(frappe.db.get_value("Shift Request", name, "docstatus"), 0)
		self.assertFalse(self.assignments(name))

	def test_an_approver_whose_employee_has_left_is_refused(self):
		name = fx.shift_request(self.w, self.future)
		frappe.db.set_value("Employee", self.w.boss_emp, {"status": "Left", "relieving_date": nowdate()})
		try:
			self.assertIn(NOT_YOURS, self.refused(name, kind=frappe.PermissionError))
		finally:
			frappe.db.set_value("Employee", self.w.boss_emp, {"status": "Active", "relieving_date": None})

	def test_the_raiser_cannot_decide_their_own_request(self):
		# AC-75. Frappe has no hook here, so this is the only guard on the door.
		# Break-check: delete the `owner == user` check.
		name = fx.shift_request(self.w, self.future)
		self.set(name, owner=self.w.boss)
		said = self.refused(name, kind=frappe.PermissionError)
		self.assertIn("own request", said)
		self.assertEqual(frappe.db.get_value("Shift Request", name, "docstatus"), 0)

	def test_the_employee_cannot_decide_their_own_request_even_as_approver(self):
		# AC-75, the other half: the person the request is about.
		frappe.db.set_value("Employee", self.w.boss_emp, "shift_request_approver", self.w.boss)
		mine = fx.shift_request(self.w, self.future, employee=self.w.boss_emp)
		self.assertIn("own request", self.refused(mine, kind=frappe.PermissionError))
		self.assertEqual(frappe.db.get_value("Shift Request", mine, "docstatus"), 0)

	def test_a_refusal_writes_one_line_to_the_real_security_log(self):
		# AC-56 / ALV-391: a mocked logger can pass while the file stays empty.
		from hrms.alvoraa_hr_core.access import security_logger

		name = fx.shift_request(self.w, self.future)
		logger = security_logger()
		files = [h.baseFilename for h in logger.handlers if getattr(h, "baseFilename", None)]
		self.assertTrue(files, "the security logger has no file handler on this site")
		for h in logger.handlers:
			if hasattr(h, "doRollover"):
				h.doRollover()      # # a rotation in the middle of the test would move the file under the saved position (ALV-658)
			h.flush()
		before = open(files[0]).read().count("decide_shift_request")
		self.refused(name, login=self.w.hr, kind=frappe.PermissionError)
		for h in logger.handlers:
			h.flush()
		self.assertEqual(open(files[0]).read().count("decide_shift_request"), before + 1)


class TestAlreadyDecided(_ShiftWorld):
	def test_the_approver_is_told_who_decided_it_and_nothing_changes_twice(self):
		# AC-76 / AC-112 / AC-79.
		name = fx.shift_request(self.w, self.future)
		self.decide(name)
		boss_name = frappe.db.get_value("User", self.w.boss, "full_name")
		said = self.refused(name)
		self.assertIn("Already approved by %s." % boss_name, said)
		self.assertEqual(len(self.assignments(name)), 1)
		declined = fx.shift_request(self.w, add_days(self.future, 9))
		self.decide(declined, "decline", "no")
		self.assertIn("Already declined by", self.refused(declined, "approve"))

	def test_a_stranger_learns_nothing_from_a_decided_request(self):
		# AC-76 / AC-108.
		name = fx.shift_request(self.w, self.future)
		self.decide(name)
		said = self.refused(name, login=self.w.stranger, kind=frappe.PermissionError)
		self.assertIn(NOT_YOURS, said)
		self.assertNotIn("Already", said)
		self.assertNotIn("approved", said.replace("Only the approver", ""))

	def test_the_name_is_left_out_when_it_cannot_be_said_reliably(self):
		# AC-113: the request was last changed by somebody who is not the named approver.
		name = fx.shift_request(self.w, self.future)
		self.decide(name)
		self.set(name, modified_by=self.w.hr)
		self.assertEqual(self.refused(name).split(" - ")[0].strip().split("\n")[0][:17], "Already approved.")

	def test_a_cancelled_request_is_named_to_the_approver_only(self):
		name = fx.shift_request(self.w, self.future)
		self.set(name, docstatus=2, status="Cancelled")
		self.assertIn("cancelled this request", self.refused(name))
		self.assertNotIn("cancelled", self.refused(name, login=self.w.stranger,
		                                           kind=frappe.PermissionError))

	def test_two_taps_make_one_assignment(self):
		# AC-79. Break-check: remove `for_update=True` in the function.
		name = fx.shift_request(self.w, self.future)
		real = frappe.get_doc
		seen = []

		def spy(*args, **kwargs):
			if args and args[0] == "Shift Request":
				seen.append(kwargs.get("for_update"))
			return real(*args, **kwargs)

		with mock.patch.object(frappe, "get_doc", side_effect=spy):
			self.decide(name)
		self.assertTrue(seen and seen[0], "the request was read without a row lock")
		self.refused(name)
		self.assertEqual(len(self.assignments(name)), 1)
