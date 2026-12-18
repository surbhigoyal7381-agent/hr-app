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
	def test_f2_an_approved_requests_verifier_is_not_in_what_the_employee_is_sent(self):
		"""An APPROVED request whose proof HR verified (the case the first test never reached), read by the employee
		through `punch_fix.confirm` and through `punch_fix.day_sheet`."""
		frappe.db.set_value("User", self.hr, "full_name", "Zulu Verifier")      # a name no other line contains
		name = self.fix(time="18:05", by=self.hr)
		self.decide(name, 1, by=self.h.hr2)
		frappe.db.set_value(REQUEST, name, {"alvoraa_proof_verified_by": self.hr,
		                                    "alvoraa_proof_verified_on": frappe.utils.now()}, update_modified=False)
		self.assertEqual(self.db(name, "docstatus"), 1)
		hr_name = lv._name_of_user(self.hr)
		self.assertEqual(hr_name, "Zulu Verifier")
		sheet = lambda: self.as_user(self.emp_user, punch_fix.day_sheet, self.day)
		answers = {"confirm": self.as_user(self.emp_user, punch_fix.confirm, name, 1)["record"],
		           "day_sheet": sheet()["request"]["record"]}
		for door, record in answers.items():
			self.assertTrue(record, door)
			self.assertNotIn(hr_name, json.dumps(record), door)
			self.assertNotIn("Proof", [label for label, _ in record], door)
		# control: HR reading the same request does get the Proof line, with the name
		theirs = self.as_user(self.hr, lambda: ac._shape(frappe.get_doc(REQUEST, name).as_dict()))
		self.assertIn(hr_name, dict(theirs["record"]).get("Proof", ""))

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
		self.assertFalse(self.as_user(self.col_user, lv.may_read_reason, self.emp))

	def test_f3_the_live_manager_reads_the_reason_in_the_month_screen_and_a_former_manager_is_refused(self):
		from alvoraa_portal import manager_scope

		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Zebra reason text.")
		day = getdate(self.db(name, "from_date"))
		manager_scope.grant(self.mgr, self.emp)          # the per-report User Permission a real manager holds
		manager_scope.grant(self.col, self.emp)
		month = lambda user: json.dumps(self.as_user(user, ac.month, day.year, day.month, self.emp), default=str)
		self.assertIn("Zebra reason", month(self.mgr_user))
		frappe.db.set_value("Employee", self.emp, "reports_to", self.col)      # the manager changed
		with self.assertRaises(frappe.PermissionError):       # no longer their report: the whole month is refused
			month(self.mgr_user)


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
	def test_m5_the_manager_reader_adds_one_statement_to_the_bell(self):
		def bell():
			return count_queries(lambda: self.as_user(
				self.col_user, lambda: inbox_api._part_attendance_fixes(inbox_api._Who(self.col_user))[0].count()))[0]

		with_it = bell()
		with mock.patch.object(lv, "manager_rows", return_value={"rule": "x", "rows": [], "quiet": []}):
			without = bell()
		# The direct reports. The caller's own Employee is not read again: the bell already holds it (15 Dec).
		self.assertEqual(with_it - without, 1, (with_it, without))


class HrWhoIsAlsoTheManager(LevelCase):
	"""r-1: HR plus line manager with waiting levelled requests. `_hr_will_see` must stay cheap and flat."""

	# Statements the hiding may add: the manager's page reads HR's boundary once (measured 15, flat), the bell
	# adds none because HR's own list is already read there.
	PAGE_COST, BELL_COST = 15, 0

	def measure(self):
		def both():
			return (count_queries(lambda: self.as_user(self.hr, lv.manager_queue))[0],
			        count_queries(lambda: self.as_user(self.hr, inbox_api.get_nav_counts))[0])
		with_it = both()
		with mock.patch.object(lv, "_hr_will_see", return_value=set()):
			without = both()
		return with_it, without

	def test_r1_the_hiding_costs_few_statements_and_the_same_at_one_and_at_four_requests(self):
		frappe.db.set_value("Employee", self.emp, "reports_to", self.h.hr_emp)
		for _ in range(4):
			self.make_old(self.raise_req())
		self.assertEqual(len(self.as_user(self.hr, lv.manager_queue)["rows"]), 0)   # HR's own list has them all
		four = self.measure()
		frappe.db.sql("delete from `tabAttendance Request` where name != %s and employee = %s and docstatus = 0",
		              (frappe.db.get_value(REQUEST, {"employee": self.emp}, "name"), self.emp))
		one = self.measure()
		print("r-1 statements (manager_queue, get_nav_counts) with the hiding / without it: 1 request", one, "4 requests", four)
		self.assertEqual(one[0], four[0])
		self.assertLessEqual(four[0][0] - four[1][0], self.PAGE_COST, four)
		self.assertLessEqual(four[0][1] - four[1][1], self.BELL_COST, four)


class PreloadNothingToWalk(LevelCase):
	def test_nit_a_list_of_only_hr_only_requests_reads_no_holiday_boundary(self):
		from alvoraa_portal.call_cache import close_cache, open_cache

		rows = [frappe.get_doc(REQUEST, self.raise_req("hr_only")).as_dict()]
		real, seen = frappe.db.sql, []

		def spy(query, *a, **kw):
			seen.append(str(query))
			return real(query, *a, **kw)

		open_cache()
		try:
			with mock.patch.object(frappe.db, "sql", spy):
				lv.preload(rows)
		finally:
			close_cache()
		self.assertTrue(seen)                    # it did read (the managers), so the spy sees the calls
		self.assertFalse([q for q in seen if "Holiday List Assignment" in q or "tabHoliday`" in q], seen)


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

	def test_r3_the_day_sheet_says_the_employee_raised_the_day_again(self):
		self.rule("manager_then_hr")
		frappe.set_user(self.emp_user)
		try:
			fix = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                      "reason": "Forgot to Punch In", "explanation": "x", "alvoraa_missing_time": "18:05",
			                      "alvoraa_review_status": "Waiting"}).insert().name
		finally:
			frappe.set_user("Administrator")
		self.as_user(self.mgr_user, lv.decline, fix, "Not on site.")
		result = lambda: dict(self.as_user(self.emp_user, punch_fix.day_sheet, self.day)["request"]["record"])["Result"]
		self.assertEqual(result(), "Not approved.")
		frappe.set_user(self.emp_user)
		try:
			again = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                        "reason": "Work From Home", "explanation": "x",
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


class DevCiFailure15Dec(LevelCase):
	"""Dev CI, 15 Dec 2026: the hand-edit guard refused a document that was only OLDER than its stored row."""

	def test_ci_a_a_request_saved_again_in_memory_after_insert_is_not_a_hand_edit(self):
		# What test_attendance_request_shift_346 does, and what any code does that inserts and then submits
		# the same object. `alvoraa_mgr_wait_days` is an Int: None in memory, 0 once stored.
		for rule in ("", "manager_then_hr"):
			self.rule(rule)
			day = self.ord_day()
			frappe.set_user(self.emp_user)
			try:
				doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
				                      "reason": "Work From Home", "explanation": "x",
				                      "alvoraa_review_status": "Waiting"}).insert()
				doc.explanation = "y"
				doc.save()
			finally:
				frappe.set_user("Administrator")
			self.assertEqual(self.db(doc.name, "explanation"), "y", rule)

	def test_ci_a_a_form_opened_before_the_manager_cleared_does_not_wipe_or_refuse(self):
		# The manager's clear keeps `modified` on purpose, so Frappe's own "someone else saved it" check
		# does not fire. HR's form still shows the step empty.
		name = self.raise_req()
		frappe.set_user(self.hr)
		try:
			stale = frappe.get_doc(REQUEST, name)
		finally:
			frappe.set_user("Administrator")
		self.as_user(self.mgr_user, lv.clear, name)
		frappe.set_user(self.hr)
		try:
			stale.explanation = "edited by HR"
			stale.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		row = self.db(name, lv.STEP, lv.STEP_BY, "explanation")
		self.assertEqual((row[lv.STEP], row[lv.STEP_BY], row.explanation), ("Cleared", self.mgr_user, "edited by HR"))

	def test_ci_a_blanking_a_field_by_hand_is_put_back_and_a_different_value_is_put_back_too(self):
		# ALV-699 (17 Dec 2026): the stored value always wins. A blank or a different value is put back; the
		# save goes on; nothing a caller sends ever changes the stored stamp or step.
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		stored = self.db(name, *lv.FIELDS)
		for field, value in [(f, None) for f in lv.FIELDS] + [(lv.STEP, "Declined"), (lv.F_RULE, "HR only")]:
			frappe.set_user(self.hr)
			try:
				doc = frappe.get_doc(REQUEST, name)
				doc.set(field, value)
				doc.explanation = "edited " + field
				doc.save(ignore_permissions=True)
			finally:
				frappe.set_user("Administrator")
			self.assertEqual(self.db(name, *lv.FIELDS), stored, field)
			self.assertEqual(self.db(name, "explanation"), "edited " + field)


class Alv699StaleForm(LevelCase):
	"""ALV-699: HR opens the request, the manager acts (db_set, `modified` kept), HR saves or submits the old form.
	A NON-EMPTY old value used to be refused as a hand edit. The stored value now wins and the save goes on."""

	def stale_form(self, name):
		"""HR's copy, loaded while the stored step says "Not acted"; then the stored step moves to "Cleared"."""
		lv.write_step(frappe.get_doc(REQUEST, name), "Not acted", self.hr, 2)
		frappe.set_user(self.hr)
		try:
			stale = frappe.get_doc(REQUEST, name)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(stale.get(lv.STEP), "Not acted")
		lv.write_step(frappe.get_doc(REQUEST, name), "Cleared", self.mgr_user)
		return stale

	def test_alv699_a_form_holding_an_older_non_empty_step_saves_and_the_stored_step_stays(self):
		name = self.raise_req()
		stale = self.stale_form(name)
		frappe.set_user(self.hr)
		try:
			stale.explanation = "edited by HR"
			stale.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		row = self.db(name, lv.STEP, lv.STEP_BY, "explanation")
		self.assertEqual((row[lv.STEP], row[lv.STEP_BY], row.explanation), ("Cleared", self.mgr_user, "edited by HR"))

	def test_alv699_hr_submits_the_stale_form_and_the_submit_judges_the_stored_step(self):
		name = self.raise_req()
		stale = self.stale_form(name)
		frappe.set_user(self.hr)
		try:
			stale.submit()
		finally:
			frappe.set_user("Administrator")
		row = self.db(name, "docstatus", lv.STEP, lv.STEP_BY)
		self.assertEqual((row.docstatus, row[lv.STEP], row[lv.STEP_BY]), (1, "Cleared", self.mgr_user))

	def test_alv699_a_stale_form_cannot_undo_a_decline(self):
		name = self.raise_req()
		frappe.set_user(self.hr)
		try:
			stale = frappe.get_doc(REQUEST, name)
		finally:
			frappe.set_user("Administrator")
		self.as_user(self.mgr_user, lv.decline, name, "Not on site.")
		self.refused(self.hr, lambda: stale.submit(), name=name)
		self.assertEqual(self.db(name, lv.STEP), "Declined")


	def test_alv699_r1_a_cancel_sent_with_a_forged_step_leaves_the_stored_step(self):
		# Review R1: a REST PUT with docstatus 2 runs before_cancel, not validate.
		name = self.raise_req()
		self.as_user(self.hr, lambda: frappe.get_doc(REQUEST, name).submit())
		stored = self.db(name, *lv.FIELDS)
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.update({"docstatus": 2, lv.STEP: "Cleared", lv.STEP_BY: self.mgr_user})
			doc.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.db(name, "docstatus"), 2)            # it really was a cancel
		self.assertEqual(self.db(name, *lv.FIELDS), stored)


class Alv702Monitor(LevelCase):
	"""ALV-702 / AC-91: the two read-only counts, run on seeded data. Differences, so rows already on the site do not matter."""

	def test_alv702_waiting_past_the_wait_counts_old_open_requests_and_gives_the_oldest_age(self):
		before = lv.monitor_waiting()
		old, older, cleared, declined, withdrawn, inside = (self.raise_req() for _ in range(6))
		hr_only = self.raise_req("hr_only")
		unstamped = self.raise_req("")
		for name, days in ((old, 5), (older, 40), (cleared, 6), (declined, 7), (withdrawn, 8), (hr_only, 9), (unstamped, 10),
		                   (inside, 1)):                    # 1 day old: inside the 2-day wait
			self.make_old(name, days)
		self.raise_req()                                    # raised today: inside the wait
		self.as_user(self.mgr_user, lv.clear, cleared)
		self.as_user(self.mgr_user, lv.decline, declined, "No.")
		self.as_user(self.emp_user, ac.withdraw, withdrawn)
		after = lv.monitor_waiting()
		self.assertEqual(after["waiting_past_wait"] - before["waiting_past_wait"], 2)
		self.assertGreaterEqual(after["oldest_days"], 40)

	def test_alv702_the_oldest_age_is_the_oldest_not_the_newest(self):
		name = self.raise_req()
		self.make_old(name, 400)
		self.assertGreaterEqual(lv.monitor_waiting()["oldest_days"], 400)

	def test_alv702_hr_decisions_without_a_manager_step_are_counted_by_the_stored_word(self):
		before = lv.monitor_hr_without_manager_step()
		quick, waited, no_mgr, stale, cleared = (self.raise_req() for _ in range(5))
		self.as_user(self.hr, lambda: frappe.get_doc(REQUEST, quick).submit())          # Desk, inside the wait: Skipped
		for name in (waited, no_mgr, stale):
			self.make_old(name)
			self.as_user(self.hr, lambda n=name: frappe.get_doc(REQUEST, n).submit())   # the wait ran out: Not acted
		frappe.db.set_value(REQUEST, no_mgr, lv.STEP, "No manager", update_modified=False)
		frappe.db.set_value(REQUEST, stale, lv.STEP_ON, f"{add_days(nowdate(), -20)} 09:00:00", update_modified=False)
		self.as_user(self.mgr_user, lv.clear, cleared)
		self.decide(cleared, 1, by=self.hr)                                              # a manager step WAS done
		after = lv.monitor_hr_without_manager_step()
		self.assertEqual(after["Skipped"] - before["Skipped"], 1)
		self.assertEqual(after["Not acted"] - before["Not acted"], 1)      # `stale` is 20 days old: outside the 14 days
		self.assertEqual(after["No manager"] - before["No manager"], 1)

	def test_alv702_the_answers_hold_counts_only_no_name_login_or_request(self):
		self.raise_req()
		for out in (lv.monitor_waiting(), lv.monitor_hr_without_manager_step()):
			self.assertTrue(all(isinstance(v, int) for v in out.values()), out)
		self.assertEqual(set(lv.monitor_waiting()), {"waiting_past_wait", "oldest_days"})
		self.assertEqual(set(lv.monitor_hr_without_manager_step()), {"Skipped", "Not acted", "No manager"})


class DevCiBudgets15Dec(LevelCase):
	"""Dev CI, 15 Dec 2026: the bell's manager read must not ask for the caller's Employee a second time."""

	def test_ci_b_the_bell_passes_the_employee_it_already_holds(self):
		self.raise_req()
		with mock.patch("alvoraa_portal.attendance_correction._employee_for") as asked:
			frappe.set_user(self.mgr_user)
			try:
				out = lv.manager_rows(self.mgr_user, with_quiet=False, hide_hr_seen=False, employee=self.mgr)
			finally:
				frappe.set_user("Administrator")
		asked.assert_not_called()
		self.assertEqual(len(out["rows"]), 1)

	def test_ci_b_the_month_asks_who_may_read_a_reason_only_when_a_manager_declined(self):
		name = self.raise_req()
		day = str(self.db(name, "from_date"))
		asked = mock.Mock(return_value=True)
		self.as_user(self.hr, ac._my_requests_between, self.emp, day, day, asked)
		asked.assert_not_called()
		self.as_user(self.mgr_user, lv.decline, name, "Not on site.")
		self.as_user(self.hr, ac._my_requests_between, self.emp, day, day, asked)
		asked.assert_called_once()
