"""Slice 177, review fixes round 1 (05-review, 06-security-review).

Each test names the finding it pins. Each was seen to fail on the unfixed code, for the reason it exists.
"""

import json
from unittest import mock

import frappe
import frappe.client
from frappe.utils import add_days, getdate, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import attendance_proof, inbox_api, punch_fix
from alvoraa_portal.tests.test_levels_177 import (
	HRONLY,
	REQUEST,
	LevelCase,
	setUpModule,
)
from alvoraa_portal.tests.test_levels_177_views import count_queries

setUpModule = setUpModule


class FinalDecline(LevelCase):
	"""B-1: a manager's decline is final. No door rewrites it as "Skipped"."""

	def declined(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Not on site.")
		return name

	def desk_submit(self, name):
		return lambda: frappe.get_doc(REQUEST, name).submit()

	def test_b1_desk_submit_of_a_manager_declined_draft_is_refused_and_the_decline_stays(self):
		name = self.declined()
		self.refused(self.hr, self.desk_submit(name), name=name)
		self.assertEqual(self.db(name, lv.STEP, lv.STEP_BY), {"alvoraa_mgr_step": "Declined",
		                                                      "alvoraa_mgr_step_by": self.mgr_user})

	def test_b1_the_refusal_says_the_decline_is_final_and_what_the_employee_can_do(self):
		name = self.declined()
		frappe.clear_messages()
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			self.as_user(self.hr, self.desk_submit(name))
		said = " ".join((m if isinstance(m, dict) else json.loads(m)).get("message", "") for m in frappe.local.message_log)
		self.assertIn("declined this", said)
		self.assertIn("raise the day again", said)

	def test_b1_frappe_client_submit_is_refused_too(self):
		name = self.declined()
		self.refused(self.hr, lambda: frappe.client.submit(frappe.get_doc(REQUEST, name).as_dict()), name=name)

	def test_b1_the_portal_decide_and_bulk_approve_refuse_it_too(self):
		name = self.declined()
		self.refused(self.hr, ac.decide, name, 1, name=name)
		out = self.as_user(self.hr, attendance_proof.approve_verified, [{"name": name}])
		self.assertFalse(any(r.get("ok") for r in out["results"]), out)
		self.assertEqual(self.db(name, "docstatus", lv.STEP), {"docstatus": 0, "alvoraa_mgr_step": "Declined"})

	def test_b1_a_withdrawn_stamped_draft_is_not_rewritten_as_skipped(self):
		name = self.raise_req()
		self.as_user(self.emp_user, ac.withdraw, name)
		self.refused(self.hr, self.desk_submit(name), name=name)
		self.assertEqual(self.db(name, "alvoraa_review_status"), "Withdrawn")

	def test_b1_an_hr_declined_stamped_draft_cannot_be_submitted_from_the_desk_either(self):
		name = self.raise_req()
		self.make_old(name)
		self.decide(name, 0, note="No proof.")
		self.assertEqual(self.db(name, "alvoraa_review_status"), "Declined")
		self.refused(self.hr, self.desk_submit(name), name=name)

	def test_b1_control_hr_can_still_submit_a_waiting_request_from_the_desk(self):
		name = self.raise_req()
		self.as_user(self.hr, self.desk_submit(name))
		self.assertEqual(self.db(name, "docstatus", lv.STEP), {"docstatus": 1, "alvoraa_mgr_step": "Skipped"})

	def test_f1_a_manager_cannot_decline_a_request_they_already_cleared(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		self.refused(self.mgr_user, lv.decline, name, "I changed my mind.", name=name)
		self.assertEqual(self.db(name, lv.STEP), "Cleared")


class WhoReadsWhat(LevelCase):
	def test_f2_the_employees_reply_never_names_the_hr_proof_verifier(self):
		name = self.raise_req(file=True)
		frappe.db.set_value(REQUEST, name, {"alvoraa_proof_verified_by": self.hr,
		                                    "alvoraa_proof_verified_on": frappe.utils.now()}, update_modified=False)
		self.as_user(self.mgr_user, lv.decline, name, "Not on site.")
		row = lambda: ac._shape(frappe.get_doc(REQUEST, name).as_dict())
		hr_name = lv._name_of_user(self.hr)
		mine = self.as_user(self.emp_user, row)
		self.assertNotIn(hr_name, json.dumps(mine["record"]))
		self.assertNotIn("Proof", [label for label, _ in mine["record"]])
		self.assertNotIn("alvoraa_proof_verified_by", mine)
		# control: HR's own read still carries the Proof line (AC-67)
		theirs = self.as_user(self.hr, row)
		self.assertIn("Proof", [label for label, _ in theirs["record"]])

	def test_f3_a_non_hr_reviewer_does_not_read_a_managers_decline_reason_in_a_month(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Zebra reason text.")
		day = getdate(self.db(name, "from_date"))

		def month_as(user):
			with mock.patch.object(ac, "_may_review", return_value=True):
				return json.dumps(self.as_user(user, ac.month, day.year, day.month, self.emp), default=str)

		self.assertNotIn("Zebra reason", month_as(self.col_user))
		for user in (self.emp_user, self.hr):
			self.assertIn("Zebra reason", month_as(user), user)
		# The live manager's month read needs the per-report User Permission `manager_scope` adds, which this
		# fixture does not have; the rule itself is asked directly.
		self.assertTrue(self.as_user(self.mgr_user, lv.may_read_reason, self.emp))
		self.assertFalse(self.as_user(self.col_user, lv.may_read_reason, self.emp))


class Flat(LevelCase):
	"""M-1: the employee's own lists do not grow with the number of waiting levelled requests."""

	def counts(self):
		day = getdate(self.day)
		return {
			"my_requests": count_queries(lambda: self.as_user(self.emp_user, ac.my_requests))[0],
			"month": count_queries(lambda: self.as_user(self.emp_user, ac.month, day.year, day.month))[0],
			"day_sheet": count_queries(lambda: self.as_user(self.emp_user, punch_fix.day_sheet, self.day))[0],
		}

	def test_m1_my_requests_month_and_day_sheet_cost_the_same_at_one_and_at_four_requests(self):
		self.raise_req()
		small = self.counts()
		for _ in range(3):
			self.raise_req()
		self.assertEqual(len(ac._my_requests_between(self.emp, add_days(self.day, -9), self.day)), 4)
		self.assertEqual(self.counts(), small)
		print("M-1 statements at 1 request then 4:", small)


class BellCost(LevelCase):
	def test_m5_the_manager_reader_adds_two_statements_to_the_bell_not_one(self):
		def bell():
			return count_queries(lambda: self.as_user(
				self.col_user, lambda: inbox_api._part_attendance_fixes(inbox_api._Who(self.col_user))[0].count()))[0]

		with_it = bell()
		with mock.patch.object(lv, "manager_rows", return_value={"rule": "x", "rows": [], "quiet": []}):
			without = bell()
		self.assertEqual(with_it - without, 2, (with_it, without))


class Overlap(LevelCase):
	def test_m2_a_person_who_is_hr_and_the_manager_sees_a_waiting_row_once_after_the_wait(self):
		name = self.raise_req()
		frappe.db.set_value("Employee", self.emp, "reports_to", self.h.hr_emp)
		listed = lambda: [r["name"] for r in self.as_user(self.hr, lv.manager_queue)["rows"]] + \
		                 [r["name"] for r in self.as_user(self.hr, ac.to_review)]
		self.assertEqual(listed().count(name), 1)          # in the wait: the manager's list only
		self.make_old(name)
		self.assertEqual(listed().count(name), 1)          # after the wait: HR's list only
		count, names = self.bell(self.hr)
		self.assertEqual(names.count(name), 1)
		self.assertEqual(count, len(names))                # the bell's number and its list agree

	def bell(self, user):
		def build():
			part = inbox_api._part_attendance_fixes(inbox_api._Who(user))[0]
			return part.count(), [r["name"] for r in part.rows(limit=None)]
		return self.as_user(user, build)


class DeskAndWords(LevelCase):
	def test_m3_a_non_hr_submit_of_an_hr_only_request_is_refused_on_the_desk(self):
		name = self.raise_req("hr_only")
		self.assertEqual(self.db(name, lv.F_RULE), HRONLY)

		def go():
			doc = frappe.get_doc(REQUEST, name)
			doc.flags.ignore_permissions = True
			doc.submit()
		self.refused(self.col_user, go, name=name)

	def test_m3_control_hr_submits_an_hr_only_request_as_before(self):
		name = self.raise_req("hr_only")
		self.as_user(self.hr, lambda: frappe.get_doc(REQUEST, name).submit())
		self.assertEqual(self.db(name, "docstatus"), 1)

	def test_ac66_b_the_declined_record_says_when_the_employee_raised_the_day_again(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Not on site.")
		row = lambda: frappe.get_doc(REQUEST, name).as_dict()
		result = lambda: dict(lv.record_lines(row()))["Result"]
		self.assertEqual(result(), "Not approved.")
		frappe.set_user(self.emp_user)
		try:
			again = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": row().from_date,
			                        "to_date": row().to_date, "reason": "Work From Home", "explanation": "x",
			                        "alvoraa_review_status": "Waiting"}).insert()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(result(), "Not approved. The employee raised the day again on {0} as a new request.".format(
			lv._day(again.creation)))

	def test_ac66_f_the_same_person_line_is_a_second_sentence(self):
		name = self.raise_req()
		frappe.db.set_value("Employee", self.emp, "reports_to", self.h.hr_emp)
		self.as_user(self.hr, lv.clear, name)
		with mock.patch.object(lv, "other_hr_exists", return_value=False):     # the tenant has no second HR person
			self.decide(name, 1)
		said = dict(lv.record_lines(frappe.get_doc(REQUEST, name).as_dict()))["HR step"]
		self.assertRegex(said, r"^Approved by .+, .+\. No other HR person was set, so the same person did both steps\.$")

	def test_item4_hr_sees_why_there_is_no_manager_step_on_a_request_the_manager_raised(self):
		self.rule("manager_then_hr")
		day = self.ord_day()
		frappe.set_user(self.mgr_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                      "reason": "Work From Home", "explanation": "x",
			                      "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(doc.get(lv.F_RULE), HRONLY)
		self.assertEqual(lv.trail(doc.as_dict(), self.hr),
		                 {"text": "Raised by this person’s manager. No manager step.", "kind": "plain"})
		# an employee's own request under the HR-only rule has no such line
		mine = self.raise_req("hr_only")
		self.assertIsNone(lv.trail(frappe.get_doc(REQUEST, mine).as_dict(), self.hr))
