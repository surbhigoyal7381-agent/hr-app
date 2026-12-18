"""Slice 177: approval levels for attendance requests.

Every refusal test also asserts nothing was written. The fixtures are slice 103's: one employee with a
login, HR Manager `self.hr` and a second `self.h.hr2`; a line manager holding only the Employee role.
"""

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import expense_evidence, hr_api
from alvoraa_portal.tests import test_attendance_proof_103 as p103
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"
THEN, ONLY, HRONLY = "Manager then HR", "Manager only", "HR only"


def setUpModule():
	base.setUpModule()
	lv.install_fields()
	frappe.clear_cache(doctype=REQUEST)


class LevelCase(p103.ProofCase):
	def setUp(self):
		# Existing code on this path commits (proof bulk-approve, evidence files, settings save). A commit takes the
		# test's employees, users and requests out of the rollback and leaves them for the next file: 13 drafts a
		# run were seen left behind. Stub it for the whole test, as test_attendance_correction does for one.
		from unittest.mock import patch

		stub = patch("frappe.db.commit")
		stub.start()
		self.addCleanup(stub.stop)
		super().setUp()
		self.switches(0, 0)           # proof is not asked unless a test asks for it
		self.mgr_user = self.h._login("mgr", ())
		self.mgr = self.h._employee("Mgr", self.mgr_user)
		frappe.db.set_value("Employee", self.emp, "reports_to", self.mgr)
		self.col_user = self.h._login("col", ())
		self.col = self.h._employee("Col", self.col_user)
		self.addCleanup(self.put_settings_back)
		frappe.db.set_default(lv.WAIT_KEY, "")

	def put_settings_back(self):
		"""Inside the test's own transaction, so the rollback keeps it. Nothing here commits: `Settings.save`
		stubs out the commit in `set_org_setting`, as test_attendance_correction does, because a commit would
		keep every employee, user and request this test made on the site for the next file to trip over."""
		frappe.db.set_default(lv.RULE_KEY, "")
		frappe.db.set_default(lv.WAIT_KEY, "")
		frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, "")

	def rule(self, value):
		frappe.db.set_default(lv.RULE_KEY, value or "")

	def raise_req(self, rule="manager_then_hr", file=False, as_user=None):
		self.rule(rule)
		day = self.ord_day()
		frappe.set_user(as_user or self.emp_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                      "reason": "Work From Home", "explanation": "x",
			                      "alvoraa_review_status": "Waiting"}).insert()
		finally:
			frappe.set_user("Administrator")
		if file:
			self.attach(doc.name)
		return doc.name

	def db(self, name, *fields):
		return frappe.db.get_value(REQUEST, name, list(fields) if len(fields) > 1 else fields[0], as_dict=len(fields) > 1)

	def as_user(self, user, fn, *a, **kw):
		frappe.set_user(user)
		try:
			return fn(*a, **kw)
		finally:
			frappe.set_user("Administrator")

	def refused(self, user, fn, *a, name=None, **kw):
		"""The call is refused and the request's stored values did not move."""
		before = frappe.db.get_value(REQUEST, name, ["docstatus", "alvoraa_review_status", *lv.FIELDS]) if name else None
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			self.as_user(user, fn, *a, **kw)
		if name:
			self.assertEqual(frappe.db.get_value(REQUEST, name, ["docstatus", "alvoraa_review_status", *lv.FIELDS]), before)

	def open_proof(self, user, name):
		frappe.set_user(user)
		try:
			expense_evidence.open_evidence(kind="dayfix", parent=name)
		finally:
			frappe.set_user("Administrator")

	def make_old(self, name, days=30):
		frappe.db.set_value(REQUEST, name, "creation", f"{add_days(nowdate(), -days)} 09:00:00", update_modified=False)


class Settings(LevelCase):
	def save(self, key, value, user=None):
		from unittest.mock import patch

		with patch("frappe.db.commit"):
			return self.as_user(user or self.hr, hr_api.set_org_setting, key, value)

	def test_defaults_read_as_unchanged_and_two(self):
		frappe.db.set_default(lv.RULE_KEY, "")
		self.assertEqual((lv.approval_rule(), lv.hr_wait_days()), ("unchanged", 2))

	def test_the_rule_saves_and_one_version_row_per_real_change(self):
		n = frappe.db.count("Version", {"docname": lv.RULE_KEY})
		self.assertEqual(self.save(lv.RULE_KEY, "hr_only"), {"ok": True})
		self.assertEqual(frappe.db.get_default(lv.RULE_KEY), "hr_only")
		self.save(lv.RULE_KEY, "hr_only")
		self.assertEqual(frappe.db.count("Version", {"docname": lv.RULE_KEY}), n + 1)
		self.save(lv.RULE_KEY, "manager_only")
		self.assertEqual(frappe.db.get_default(lv.RULE_KEY), "manager_only")

	def test_bad_rule_values_are_refused_and_nothing_stored(self):
		self.save(lv.RULE_KEY, "hr_only")
		for bad in ("", "Manager, then HR", "manager-then-hr", "5"):
			with self.assertRaises(frappe.PermissionError):
				self.save(lv.RULE_KEY, bad)
		self.assertEqual(frappe.db.get_default(lv.RULE_KEY), "hr_only")

	def test_only_hr_manager_with_company_wide_reach_saves(self):
		hr_user = self.h._login("hruser", ("HR User",))
		for who in (hr_user, self.emp_user):
			with self.assertRaises(frappe.PermissionError):
				self.save(lv.WAIT_KEY, "3", user=who)
		self.assertFalse(frappe.db.get_default(lv.WAIT_KEY))

	def test_wait_range_is_one_to_ten(self):
		for ok in ("1", "10"):
			self.save(lv.WAIT_KEY, ok)
			self.assertEqual(lv.hr_wait_days(), int(ok))
		for bad in ("0", "11", "2.5", " 2", "-1", "", "abc"):
			with self.assertRaises(frappe.PermissionError):
				self.save(lv.WAIT_KEY, bad)
		self.assertEqual(lv.hr_wait_days(), 10)

	def test_wait_cannot_exceed_the_window_under_a_manager_rule(self):
		self.save(lv.RULE_KEY, "manager_then_hr")
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "3")
		with self.assertRaises(frappe.ValidationError) as cm:
			self.save(lv.WAIT_KEY, "4")
		self.assertIn("at most 3", str(cm.exception))
		self.save(lv.WAIT_KEY, "3")
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "")
		self.save(lv.WAIT_KEY, "10")

	def test_window_cannot_go_below_the_wait_or_to_zero_under_a_manager_rule(self):
		self.save(lv.RULE_KEY, "manager_then_hr")
		self.save(lv.WAIT_KEY, "4")
		with self.assertRaises(frappe.ValidationError) as cm:
			self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "3")
		self.assertIn("4", str(cm.exception))
		with self.assertRaises(frappe.ValidationError) as cm:
			self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "0")
		self.assertIn("at least 1", str(cm.exception))
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "4")
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "")

	def test_window_zero_is_allowed_while_the_rule_is_unchanged(self):
		self.save(lv.RULE_KEY, "unchanged")
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "0")
		self.assertEqual(frappe.db.get_default(ac.EMPLOYEE_FILING_WINDOW_KEY), "0")
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "")

	def test_rule_refused_when_window_is_zero_or_below_the_wait(self):
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "0")
		for rule in ("manager_then_hr", "manager_only"):
			with self.assertRaises(frappe.ValidationError):
				self.save(lv.RULE_KEY, rule)
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "1")
		with self.assertRaises(frappe.ValidationError) as cm:
			self.save(lv.RULE_KEY, "manager_then_hr")      # no stored wait, so 2 applies
		self.assertIn("at most 1", str(cm.exception))
		self.assertNotEqual(frappe.db.get_default(lv.RULE_KEY), "manager_then_hr")
		self.save(ac.EMPLOYEE_FILING_WINDOW_KEY, "")


class Stamp(LevelCase):
	def test_unchanged_stamps_nothing(self):
		name = self.raise_req(rule=None)
		self.assertEqual([self.db(name, f) or None for f in lv.FIELDS], [None] * 8)

	def test_employee_raised_requests_take_the_tenant_rule(self):
		for rule, word in (("hr_only", HRONLY), ("manager_then_hr", THEN), ("manager_only", ONLY)):
			self.assertEqual(self.db(self.raise_req(rule=rule), lv.F_RULE), word)

	def test_manager_and_hr_raised_requests_are_hr_only(self):
		self.rule("manager_then_hr")
		day = self.ord_day()
		frappe.set_user(self.mgr_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                      "reason": "Work From Home", "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.db(doc.name, lv.F_RULE), HRONLY)
		self.assertEqual(self.db(self.fix(time="18:05", by=self.hr), lv.F_RULE), HRONLY)

	def test_a_typed_time_punch_fix_by_the_employee_follows_the_manager_route_in_both_rules(self):
		for rule in ("manager_then_hr", "manager_only"):
			self.rule(rule)
			frappe.set_user(self.emp_user)
			try:
				name = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
				                       "reason": "Forgot to Punch In", "explanation": "x", "alvoraa_missing_time": "18:05",
				                       "alvoraa_review_status": "Waiting"}).insert().name
			finally:
				frappe.set_user("Administrator")
			self.assertEqual(self.db(name, lv.F_RULE), THEN)
			frappe.delete_doc(REQUEST, name, force=1)

	def test_what_the_caller_sent_in_the_eight_fields_is_thrown_away(self):
		self.rule("manager_then_hr")
		day = self.ord_day()
		frappe.set_user(self.emp_user)
		try:
			name = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                       "reason": "Work From Home", "alvoraa_review_status": "Waiting",
			                       lv.F_RULE: HRONLY, lv.STEP: "Cleared", lv.STEP_BY: self.mgr_user,
			                       lv.P_BY: self.mgr_user}).insert().name
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.db(name, lv.F_RULE), THEN)
		self.assertEqual([self.db(name, f) or None for f in lv.FIELDS[1:]], [None] * 7)

	def test_an_unknown_stored_rule_is_stamped_the_stricter_one(self):
		self.assertEqual(self.db(self.raise_req(rule="banana"), lv.F_RULE), THEN)

	def test_nobody_edits_the_fields_by_hand(self):
		name = self.raise_req()
		for user in (self.emp_user, self.mgr_user, self.hr):
			def edit(user=user):
				frappe.set_user(user)
				try:
					doc = frappe.get_doc(REQUEST, name)
					doc.set(lv.F_RULE, HRONLY)
					doc.save(ignore_permissions=True)
				finally:
					frappe.set_user("Administrator")
			edit()      # ALV-699: not refused; the stored value is put back
		self.assertEqual(self.db(name, lv.F_RULE), THEN)


class ManagerStep(LevelCase):
	def test_the_live_manager_clears_and_hr_then_approves(self):
		name = self.raise_req()
		out = self.as_user(self.mgr_user, lv.clear, name)
		self.assertEqual(out["message"], "Cleared. It is now with HR.")
		row = self.db(name, "docstatus", "alvoraa_review_status", lv.STEP, lv.STEP_BY)
		self.assertEqual((row.docstatus, row.alvoraa_review_status, row[lv.STEP], row[lv.STEP_BY]),
		                 (0, "Waiting", "Cleared", self.mgr_user))
		self.assertFalse(frappe.db.exists("Attendance", {"attendance_request": name}))
		self.decide(name, 1, by=self.hr)
		self.assertEqual(self.db(name, "docstatus"), 1)
		self.assertEqual(self.db(name, "alvoraa_decided_as"), "HR")
		self.assertEqual(self.db(name, lv.STEP), "Cleared")

	def test_everybody_else_is_refused_and_nothing_is_written(self):
		name = self.raise_req()
		skip = self.h._login("skip", ())
		boss = self.h._employee("Boss", skip)
		frappe.db.set_value("Employee", self.mgr, "reports_to", boss)
		for user in (self.col_user, skip, self.emp_user, self.h.hr2, self.hr):
			self.refused(user, lv.clear, name, name=name)
		self.refused(self.mgr_user, lv.clear, "NOPE-0001")

	def test_a_former_manager_is_refused_and_the_new_one_may_clear(self):
		name = self.raise_req()
		frappe.db.set_value("Employee", self.emp, "reports_to", self.col)
		self.refused(self.mgr_user, lv.clear, name, name=name)
		self.as_user(self.col_user, lv.clear, name)
		self.assertEqual(self.db(name, lv.STEP_BY), self.col_user)

	def test_a_left_manager_or_a_disabled_login_counts_as_no_manager(self):
		name = self.raise_req()
		frappe.db.set_value("Employee", self.mgr, "status", "Left")
		self.refused(self.mgr_user, lv.clear, name, name=name)
		self.decide(name, 1, by=self.hr)                  # HR may decide at once
		self.assertEqual(self.db(name, lv.STEP), "No manager")
		frappe.db.set_value("Employee", self.mgr, "status", "Active")
		name = self.raise_req()
		frappe.db.set_value("User", self.mgr_user, "enabled", 0)
		self.refused(self.mgr_user, lv.clear, name, name=name)

	def test_requests_not_stamped_for_a_manager_are_refused(self):
		for rule in (None, "hr_only"):
			name = self.raise_req(rule=rule)
			self.refused(self.mgr_user, lv.clear, name, name=name)

	def test_a_request_cleared_twice_or_already_decided(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		self.refused(self.mgr_user, lv.clear, name, name=name)
		self.decide(name, 1, by=self.hr)
		self.refused(self.mgr_user, lv.decline, name, "no", name=name)

	def test_decline_needs_a_reason_of_one_to_140_characters(self):
		name = self.raise_req()
		for bad in ("", "   ", "x" * 141, None):
			self.refused(self.mgr_user, lv.decline, name, bad, name=name)
		self.as_user(self.mgr_user, lv.decline, name, "  You were on the early shift.  ")
		row = self.db(name, "docstatus", "alvoraa_review_status", "alvoraa_review_note", "alvoraa_decided_as", lv.STEP)
		self.assertEqual((row.docstatus, row.alvoraa_review_status, row.alvoraa_review_note, row.alvoraa_decided_as, row[lv.STEP]),
		                 (0, "Declined", "You were on the early shift.", "Manager", "Declined"))

	def test_after_a_manager_decline_hr_cannot_decide_and_the_employee_cannot_withdraw_but_can_raise_again(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "No")
		self.refused(self.hr, ac.decide, name, 1, name=name)
		with self.assertRaises(frappe.ValidationError) as cm:
			self.as_user(self.emp_user, ac.withdraw, name)
		self.assertIn("Your manager has already declined", str(cm.exception))
		again = self.raise_req(rule="manager_then_hr")
		self.assertNotEqual(again, name)

	def test_raise_again_after_withdraw_but_not_after_an_hr_decline(self):
		self.rule("manager_then_hr")
		name = self.raise_req()
		self.as_user(self.emp_user, ac.withdraw, name)
		day = frappe.db.get_value(REQUEST, name, "from_date")
		def again():
			frappe.set_user(self.emp_user)
			try:
				return frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
				                       "reason": "Work From Home", "alvoraa_review_status": "Waiting"}).insert().name
			finally:
				frappe.set_user("Administrator")
		second = again()
		self.assertNotEqual(second, name)
		self.make_old(second)
		self.decide(second, 0, by=self.hr, note="no")
		with self.assertRaises(frappe.ValidationError):
			again()

	def test_workflow_refusal_stands(self):
		from unittest import mock
		name = self.raise_req()
		with mock.patch("frappe.model.workflow.get_workflow_name", return_value="X"):
			self.refused(self.mgr_user, lv.clear, name, name=name)

	def test_the_manager_endpoints_are_post_only(self):
		for fn in (lv.clear, lv.decline, lv.approve, lv.verify_manager_proof):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])


class HRTurn(LevelCase):
	def test_hr_cannot_decide_before_the_clear_and_nothing_is_written(self):
		name = self.raise_req()
		self.refused(self.hr, ac.decide, name, 1, name=name)
		self.refused(self.hr, ac.decide, name, 0, "no", name=name)

	def test_hr_may_decide_after_n_working_days_and_the_record_says_so(self):
		name = self.raise_req()
		self.make_old(name)
		self.decide(name, 1, by=self.hr)
		row = self.db(name, lv.STEP, lv.STEP_N, lv.STEP_BY)
		self.assertEqual((row[lv.STEP], row[lv.STEP_N], row[lv.STEP_BY]), ("Not acted", 2, self.hr))

	def test_the_wait_reads_the_setting_and_a_later_change_does_not_alter_the_record(self):
		frappe.db.set_default(lv.WAIT_KEY, "5")
		name = self.raise_req()
		self.make_old(name, 3)       # 3 calendar days is under five working days
		self.refused(self.hr, ac.decide, name, 1, name=name)
		self.make_old(name, 30)
		self.decide(name, 1, by=self.hr)
		frappe.db.set_default(lv.WAIT_KEY, "1")
		self.assertEqual(self.db(name, lv.STEP_N), 5)

	def test_a_shift_supervisor_is_refused_on_a_levelled_request(self):
		name = self.raise_req()
		self.make_old(name)
		sup = self.h._login("sup", ("Employee",))
		self.assertEqual(lv.turn_sentence(frappe.get_doc(REQUEST, name), THEN, sup)[:15], "Only HR decides")

	def test_desk_submit_by_hr_before_the_manager_acts_is_recorded_as_skipped(self):
		name = self.raise_req()
		self.as_user(self.hr, lambda: frappe.get_doc(REQUEST, name).submit())
		self.assertEqual(self.db(name, lv.STEP), "Skipped")

	def test_a_non_hr_submit_is_refused_on_every_door(self):
		name = self.raise_req()
		def go():
			doc = frappe.get_doc(REQUEST, name)
			doc.flags.ignore_permissions = True
			doc.submit()
		self.refused(self.col_user, go, name=name)

	def test_the_clearer_may_not_take_the_hr_step_when_another_hr_person_exists(self):
		name = self.raise_req()
		frappe.db.set_value("Employee", self.emp, "reports_to", self.h.hr_emp)
		self.as_user(self.hr, lv.clear, name)
		self.refused(self.hr, ac.decide, name, 1, name=name)
		self.decide(name, 1, by=self.h.hr2)
		self.assertEqual(self.db(name, "docstatus"), 1)

	def test_a_clear_goes_stale_when_the_request_is_saved_after_it(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		frappe.db.set_value(REQUEST, name, "explanation", "changed")          # bumps modified
		self.refused(self.hr, ac.decide, name, 1, name=name)

	def test_a_clear_goes_stale_when_a_file_is_attached_after_it(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		self.attach(name)
		self.refused(self.hr, ac.decide, name, 1, name=name)

	def test_hr_approval_of_a_cleared_request_with_a_file_needs_its_own_proof_check(self):
		self.switches(1, 1)
		name = self.raise_req(file=True)
		self.refused(self.mgr_user, lv.clear, name, name=name)            # no check yet
		self.refused(self.mgr_user, lv.verify_manager_proof, name, name=name)   # not opened yet
		self.open_proof(self.mgr_user, name)
		self.as_user(self.mgr_user, lv.verify_manager_proof, name)
		self.assertTrue(self.db(name, lv.P_BY))
		self.assertFalse(self.db(name, "alvoraa_proof_verified_by"))     # slice 103's fields untouched
		self.as_user(self.mgr_user, lv.clear, name)
		self.refused(self.hr, ac.decide, name, 1, name=name)             # HR has not looked
		self.open_proof(self.hr, name)
		self.as_user(self.hr, __import__("alvoraa_portal.attendance_proof", fromlist=["x"]).verify_proof, name)
		self.decide(name, 1, by=self.hr)
		self.assertEqual(self.db(name, "docstatus"), 1)

	def test_a_request_that_needs_proof_and_has_none_cannot_be_cleared(self):
		name = self.raise_req()
		frappe.db.set_value(REQUEST, name, "alvoraa_proof_required", 1, update_modified=False)
		self.refused(self.mgr_user, lv.clear, name, name=name)
		self.as_user(self.mgr_user, lv.decline, name, "No proof")        # decline stays available


class ManagerOnly(LevelCase):
	def test_the_manager_approves_and_the_day_is_corrected(self):
		name = self.raise_req(rule="manager_only")
		self.refused(self.mgr_user, lv.clear, name, name=name)
		self.as_user(self.mgr_user, lv.approve, name)
		row = self.db(name, "docstatus", "alvoraa_decided_as", "alvoraa_reviewed_by", lv.STEP)
		self.assertEqual((row.docstatus, row.alvoraa_decided_as, row.alvoraa_reviewed_by, row[lv.STEP]),
		                 (1, "Manager", self.mgr_user, "Cleared"))
		self.assertTrue(frappe.db.exists("Attendance", {"attendance_request": name, "docstatus": 1}))

	def test_approve_is_refused_on_a_manager_then_hr_request_and_for_everybody_else(self):
		name = self.raise_req(rule="manager_then_hr")
		self.refused(self.mgr_user, lv.approve, name, name=name)
		name = self.raise_req(rule="manager_only")
		for user in (self.col_user, self.hr, self.emp_user):
			self.refused(user, lv.approve, name, name=name)

	def test_a_punch_fix_by_the_employee_is_cleared_not_approved_in_manager_only(self):
		self.rule("manager_only")
		frappe.set_user(self.emp_user)
		try:
			name = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                       "reason": "Forgot to Punch In", "explanation": "x", "alvoraa_missing_time": "18:05",
			                       "alvoraa_review_status": "Waiting"}).insert().name
		finally:
			frappe.set_user("Administrator")
		self.refused(self.mgr_user, lv.approve, name, name=name)
		self.as_user(self.mgr_user, lv.clear, name)

	def test_hr_may_decide_a_manager_only_request_after_n_days(self):
		name = self.raise_req(rule="manager_only")
		self.refused(self.hr, ac.decide, name, 1, name=name)
		self.make_old(name)
		self.decide(name, 1, by=self.hr)
		self.assertEqual(self.db(name, lv.STEP), "Not acted")

	def test_the_permission_skip_lives_in_one_named_function_only(self):
		import ast
		import inspect

		for module in (lv, ac):
			tree = ast.parse(inspect.getsource(module))
			for fn in ast.walk(tree):
				if isinstance(fn, ast.FunctionDef):
					body = ast.dump(fn)
					uses = "ignore_permissions" in body
					if module is ac:
						self.assertFalse(uses, fn.name)
					elif uses:
						# the Version row for a setting change is written the way Frappe writes its own
						self.assertIn(fn.name, ("_approve_as_manager", "record_change"))
