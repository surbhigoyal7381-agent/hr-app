"""Slice 010 (Wave 0a): pin tests for the portal security and privacy fixes.

One class per requirement in
docs/slices/010-portal-security-fixes/01c-security-privacy-requirements.md.
Each test is named after the rule it keeps closed, so a merge that drops a fix
fails CI here instead of in front of a user. The refusal is always tested, not
only the allowed case.

These live in alvoraa_portal because CI runs only the alvoraa_portal and
alvoraa_goals suites; tests in our hrms modules never run there.

Synthetic people only, all carrying the S010 tag.
"""

import json
import os
import re
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from alvoraa_goals.tests.utils import _ensure_erpnext_company_prerequisites, ensure_company, ensure_gender
from alvoraa_portal.tests.leave_fixtures import (
	WEEK_MON,
	ensure_employee_with_leave,
	ensure_leave_type,
	ensure_user,
	link_user_to_employee,
	reset_leave_applications,
)

TAG = "S010"
SECOND_COMPANY = "S010 Second Company"


# ── fixtures ────────────────────────────────────────────────────────────────


def _user(local, roles):
	user = ensure_user(f"s010.{local}@example.com", roles=roles)
	# module_access points every new user at the site's plan profile. On a test
	# site with no plan that profile blocks every Alvoraa module, so a test about
	# OUR rules would pass or fail because of the plan. Take it off these users.
	frappe.db.set_value("User", user, "module_profile", None, update_modified=False)
	frappe.db.delete("Block Module", {"parent": user, "parenttype": "User"})
	frappe.clear_cache(user=user)
	frappe.db.commit()
	return user


def _employee(first, company=None, reports_to=None, user=None):
	"""A test employee, reset to the given company, manager and login.

	Saved through the document so Employee's nested set (lft/rgt) follows
	reports_to - the people-search scope reads it.
	"""
	name = frappe.db.get_value("Employee", {"first_name": first, "last_name": TAG}, "name")
	if name:
		doc = frappe.get_doc("Employee", name)
	else:
		doc = frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": first,
				"last_name": TAG,
				"gender": ensure_gender(),
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2025-01-01",
			}
		)
	doc.company = company or ensure_company()
	doc.status = "Active"
	doc.reports_to = reports_to
	doc.user_id = user
	# No automatic "Employee = self" User Permission. It narrows every list the
	# user sees, so a test about OUR rules would pass or fail because of it.
	doc.create_user_permission = 0
	doc.flags.ignore_permissions = True
	doc.save(ignore_permissions=True)
	if user:
		frappe.db.delete("User Permission", {"user": user})
		frappe.clear_cache(user=user)
	frappe.db.commit()
	return doc.name


def _second_company():
	"""A second company, kept the OLDEST company on the site.

	ensure_company() hands every other test the newest company. A company
	created here would quietly become every other test's company - one with no
	holiday list or fiscal year - so its creation date is set far back.
	Call this BEFORE ensure_company().
	"""
	if not frappe.db.exists("Company", SECOND_COMPANY):
		ensure_company()   # on a fresh site the ordinary test company must exist first
		_ensure_erpnext_company_prerequisites()
		doc = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": SECOND_COMPANY,
				"abbr": "S10SC",
				"default_currency": "INR",
				"country": "India",
			}
		)
		doc.insert(ignore_permissions=True)
	frappe.db.set_value("Company", SECOND_COMPANY, "creation", "2000-01-01 00:00:00", update_modified=False)
	frappe.db.commit()
	return SECOND_COMPANY


def _goal(employee, suffix=""):
	doc = frappe.get_doc(
		{
			"doctype": "Individual Goal",
			"employee": employee,
			"goal_name": f"{TAG} Goal {suffix}",
			"target_value": 100,
			"start_date": add_days(nowdate(), -10),
			"end_date": add_days(nowdate(), 50),
		}
	)
	doc.append("progress_updates", {"log_date": nowdate(), "value": 5, "approval_status": "Pending"})
	doc.append(
		"evidence_items",
		{"evidence_type": "Manual Entry", "value": 5, "validation_status": "Pending", "uploaded_by": "Administrator"},
	)
	doc.insert(ignore_permissions=True)
	return doc


def _kpi(employee, suffix=""):
	doc = frappe.get_doc(
		{"doctype": "KPI", "kpi_name": f"{TAG} KPI {suffix}", "employee": employee, "target_value": 10}
	)
	doc.append("progress_log", {"log_date": nowdate(), "value": 1, "approval_status": "Pending"})
	doc.insert(ignore_permissions=True)
	return doc


def _all_keys(value):
	"""Every dict key anywhere inside a JSON-like value."""
	if isinstance(value, dict):
		keys = set(value)
		for v in value.values():
			keys |= _all_keys(v)
		return keys
	if isinstance(value, (list, tuple)):
		keys = set()
		for v in value:
			keys |= _all_keys(v)
		return keys
	return set()


def _portal_page():
	"""The page, with its Jinja includes expanded (slice 034 US-10, AC-37)."""
	from alvoraa_portal.tests import portal_source

	return portal_source.read_page(encoding="utf-8")


class _Base(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Start from the shipped permissions. test_module_access and
		# test_subscription_access apply plan restrictions and never release
		# them; on CI's fresh site that left the Employee role without Individual
		# Goal and Attendance Deduction, and six tests here failed for a reason
		# that is not ours. test_access_control starts the same way.
		from alvoraa_portal import module_access

		module_access.release_permissions()
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		self._cleanup = []

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		# Some endpoints commit, so rollback alone does not remove what they wrote.
		for doctype, name in reversed(self._cleanup):
			if frappe.db.exists(doctype, name):
				frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
		frappe.db.commit()


# ── SEC-9 · Nobody decides their own request (S7) ───────────────────────────


class TestSec9NobodyDecidesTheirOwnRequest(_Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		from alvoraa_portal import attendance_correction as ac

		ac.after_migrate()
		frappe.clear_cache(doctype=ac.REQUEST)
		cls.hr_self = _user("hr.self", ("HR Manager", "Employee"))
		cls.hr_other = _user("hr.other", ("HR Manager", "Employee"))
		cls.emp_self = _employee("HrSelf", user=cls.hr_self)
		cls.emp_other = _employee("HrOther", user=cls.hr_other)

	def _correction(self, employee):
		doc = frappe.get_doc(
			{
				"doctype": "Attendance Request",
				"employee": employee,
				"company": ensure_company(),
				"from_date": add_days(nowdate(), -3),
				"to_date": add_days(nowdate(), -3),
				"reason": "On Duty",
				"alvoraa_review_status": "Waiting",
			}
		)
		# Frappe HR's own date and holiday checks are not what is under test.
		doc.flags.ignore_validate = True
		doc.insert(ignore_permissions=True)
		return doc

	def test_sec9_decide_refuses_own_attendance_correction(self):
		from alvoraa_portal import attendance_correction as ac

		doc = self._correction(self.emp_self)
		frappe.set_user(self.hr_self)
		with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
			ac.decide(doc.name, approve=1)
		with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
			ac.decide(doc.name, approve=0, note="declining my own")
		frappe.set_user("Administrator")
		row = frappe.db.get_value(ac.REQUEST, doc.name, ["docstatus", "alvoraa_review_status"], as_dict=True)
		self.assertEqual(row.docstatus, 0)
		self.assertEqual(row.alvoraa_review_status, "Waiting")

	def test_sec9_to_review_leaves_out_own_requests(self):
		from alvoraa_portal import attendance_correction as ac

		doc = self._correction(self.emp_self)
		frappe.set_user(self.hr_self)
		self.assertNotIn(doc.name, [r["name"] for r in ac.to_review(limit=500)])
		frappe.set_user(self.hr_other)
		self.assertIn(doc.name, [r["name"] for r in ac.to_review(limit=500)])

	def test_sec9_desk_submit_of_own_attendance_request_is_refused(self):
		hooks = frappe.get_hooks("doc_events").get("Attendance Request", {}).get("before_submit", [])
		self.assertIn("hrms.alvoraa_hr_core.access.refuse_own_submit", hooks)
		doc = self._correction(self.emp_self)
		frappe.set_user(self.hr_self)
		with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
			doc.run_method("before_submit")
		frappe.set_user(self.hr_other)
		doc.run_method("before_submit")  # someone else: allowed

	def test_sec9_desk_submit_of_own_leave_is_refused_even_when_hr_settings_allow_it(self):
		lt = ensure_leave_type("Alvoraa Casual")
		emp = ensure_employee_with_leave("S010Leave", lt, days=10, last_name="Self")
		link_user_to_employee(emp, self.hr_self)
		frappe.db.set_value("Employee", self.emp_self, "user_id", None)
		frappe.db.delete("User Permission", {"user": ["in", [self.hr_self, self.hr_other]]})
		frappe.clear_cache(user=self.hr_self)
		frappe.clear_cache(user=self.hr_other)
		reset_leave_applications(emp)
		was = frappe.db.get_single_value("HR Settings", "prevent_self_leave_approval")
		frappe.db.set_single_value("HR Settings", "prevent_self_leave_approval", 0)
		try:
			la = frappe.get_doc(
				{
					"doctype": "Leave Application",
					"employee": emp,
					"leave_type": lt,
					"from_date": WEEK_MON,
					"to_date": WEEK_MON,
					"status": "Open",
					"company": frappe.db.get_value("Employee", emp, "company"),
				}
			)
			la.insert(ignore_permissions=True)
			la.status = "Approved"
			frappe.set_user(self.hr_self)
			with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
				la.submit()
			frappe.set_user("Administrator")
			self.assertEqual(frappe.db.get_value("Leave Application", la.name, "docstatus"), 0)

			# HR submitting SOMEONE ELSE's leave is still allowed.
			la.reload()
			la.status = "Approved"
			frappe.set_user(self.hr_other)
			la.submit()
			frappe.set_user("Administrator")
			self.assertEqual(frappe.db.get_value("Leave Application", la.name, "docstatus"), 1)
		finally:
			frappe.set_user("Administrator")
			frappe.db.rollback()
			frappe.db.set_single_value("HR Settings", "prevent_self_leave_approval", was)
			frappe.db.set_value("Employee", emp, "user_id", None)
			_employee("HrSelf", user=self.hr_self)
			reset_leave_applications(emp)

	def test_sec9_action_leave_refuses_own_even_as_named_approver(self):
		from alvoraa_portal import hr_api

		lt = ensure_leave_type("Alvoraa Casual")
		emp = ensure_employee_with_leave("S010Leave", lt, days=10, last_name="Self")
		link_user_to_employee(emp, self.hr_self)
		frappe.db.set_value("Employee", self.emp_self, "user_id", None)
		reset_leave_applications(emp)
		try:
			la = frappe.get_doc(
				{
					"doctype": "Leave Application",
					"employee": emp,
					"leave_type": lt,
					"from_date": WEEK_MON,
					"to_date": WEEK_MON,
					"status": "Open",
					"leave_approver": self.hr_self,
					"company": frappe.db.get_value("Employee", emp, "company"),
				}
			)
			la.insert(ignore_permissions=True)
			frappe.set_user(self.hr_self)
			self.assertFalse(hr_api._can_action_leave(la.name))
			with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
				hr_api.action_leave(la.name, "approve")
			frappe.set_user("Administrator")
			row = frappe.db.get_value("Leave Application", la.name, ["docstatus", "status"], as_dict=True)
			self.assertEqual((row.docstatus, row.status), (0, "Open"))
		finally:
			frappe.set_user("Administrator")
			frappe.db.rollback()
			frappe.db.set_value("Employee", emp, "user_id", None)
			_employee("HrSelf", user=self.hr_self)
			reset_leave_applications(emp)

	def test_sec9_approve_kpi_update_refuses_own(self):
		from alvoraa_portal import performance_api

		kpi = _kpi(self.emp_self, "own")
		frappe.db.commit()
		self._cleanup.append(("KPI", kpi.name))
		row = kpi.progress_log[0].name
		frappe.set_user(self.hr_self)
		with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
			performance_api.approve_kpi_update(kpi.name, row, "Approved")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("KPI Progress Log", row, "approval_status"), "Pending")

		frappe.set_user(self.hr_other)
		performance_api.approve_kpi_update(kpi.name, row, "Approved")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("KPI Progress Log", row, "approval_status"), "Approved")

	def test_sec9_approve_goal_update_refuses_own_and_the_flag_agrees(self):
		from alvoraa_portal import goals_api

		goal = _goal(self.emp_self, "own-update")
		frappe.db.commit()
		self._cleanup.append(("Individual Goal", goal.name))
		row = goal.progress_updates[0].name
		frappe.set_user(self.hr_self)
		self.assertFalse(any(r["can_action"] for r in goals_api.get_goal_update_log(goal.name)))
		with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
			goals_api.approve_goal_update(goal.name, row, "Approved")
		pending = goals_api.get_pending_approvals()
		self.assertNotIn(goal.name, [g["goal"] for g in pending["goal_updates"]])
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Goal Progress Update", row, "approval_status"), "Pending")

		frappe.set_user(self.hr_other)
		self.assertTrue(all(r["can_action"] for r in goals_api.get_goal_update_log(goal.name)))

	def test_sec9_evidence_approve_and_reject_refuse_own(self):
		from alvoraa_goals.controllers import evidence

		goal = _goal(self.emp_self, "own-evidence")
		row = goal.evidence_items[0].name
		frappe.set_user(self.hr_self)
		self.assertFalse(evidence.can_validate_evidence(goal.name))
		with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
			evidence.approve_evidence(goal.name, 0)
		with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
			evidence.reject_evidence(goal.name, 0, "no")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Goal Evidence", row, "validation_status"), "Pending")

	def test_sec17_a_refusal_is_logged_without_field_values(self):
		import hrms.alvoraa_hr_core.access as access

		logger = MagicMock()
		frappe.set_user(self.hr_self)
		with patch("frappe.logger", return_value=logger):
			with self.assertRaisesRegex(frappe.PermissionError, "cannot decide your own request"):
				access.refuse_own_decision(self.emp_self, "KPI", "KPI-X", "test.endpoint")
		line = json.loads(logger.warning.call_args[0][0])
		self.assertEqual(
			{k: line[k] for k in ("user", "endpoint", "doctype", "name", "rule")},
			{"user": self.hr_self, "endpoint": "test.endpoint", "doctype": "KPI", "name": "KPI-X", "rule": "SEC-9"},
		)
		self.assertEqual(set(line), {"event", "at", "user", "endpoint", "doctype", "name", "rule"})


# ── SEC-13 / PRIV-6 · HR acts only for their companies (S10) ────────────────


class TestSec13HrActsOnlyForTheirCompanies(_Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company_b = _second_company()
		cls.company_a = ensure_company()
		assert cls.company_a != cls.company_b
		cls.lt = ensure_leave_type("Alvoraa Casual")
		cls.hr_a = _user("hr.companya", ("HR User", "Employee"))
		cls.hr_a_emp = _employee("HrCompanyA", company=cls.company_a, user=cls.hr_a)
		cls.emp_a = _employee("StaffA", company=cls.company_a)
		cls.emp_b = _employee("StaffB", company=cls.company_b)
		cls.hr_nowhere = _user("hr.nowhere", ("HR Manager",))
		cls.sysman = _user("sysman", ("System Manager",))

	def test_sec13_apply_leave_for_another_company_is_refused(self):
		from alvoraa_portal import hr_api

		before = frappe.db.count("Leave Application", {"employee": self.emp_b})
		frappe.set_user(self.hr_a)
		with self.assertRaises(frappe.PermissionError):
			hr_api.apply_leave(self.lt, WEEK_MON, WEEK_MON, on_behalf_of=self.emp_b)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Leave Application", {"employee": self.emp_b}), before)

	def test_sec13_preview_and_summary_for_another_company_are_refused(self):
		from alvoraa_portal import hr_api

		frappe.set_user(self.hr_a)
		with self.assertRaises(frappe.PermissionError):
			hr_api.preview_leave_request(self.lt, WEEK_MON, WEEK_MON, on_behalf_of=self.emp_b)
		with self.assertRaises(frappe.PermissionError):
			hr_api.get_leave_summary(employee_id=self.emp_b)

	def test_sec13_unknown_employee_gets_the_same_refusal(self):
		from alvoraa_portal import hr_api

		frappe.set_user(self.hr_a)
		with self.assertRaises(frappe.PermissionError) as unknown:
			hr_api.get_leave_summary(employee_id="S010-NOBODY")
		with self.assertRaises(frappe.PermissionError) as elsewhere:
			hr_api.get_leave_summary(employee_id=self.emp_b)
		self.assertEqual(str(unknown.exception), str(elsewhere.exception))

	def test_sec13_employee_picker_lists_only_own_company_without_permissions(self):
		from alvoraa_portal import hr_api

		frappe.set_user(self.hr_a)
		names = [e.name for e in hr_api.get_all_active_employees()["employees"]]
		self.assertIn(self.emp_a, names)
		self.assertNotIn(self.emp_b, names)

	def test_sec13_company_user_permission_decides_the_scope(self):
		from alvoraa_portal import hr_api
		from hrms.alvoraa_hr_core.access import permitted_companies

		up = frappe.get_doc(
			{"doctype": "User Permission", "user": self.hr_a, "allow": "Company", "for_value": self.company_b,
			 "apply_to_all_doctypes": 1}
		)
		up.insert(ignore_permissions=True)
		frappe.db.commit()
		try:
			self.assertEqual(permitted_companies(self.hr_a), [self.company_b])
			frappe.set_user(self.hr_a)
			names = [e.name for e in hr_api.get_all_active_employees()["employees"]]
			self.assertIn(self.emp_b, names)
			self.assertNotIn(self.emp_a, names)
		finally:
			frappe.set_user("Administrator")
			frappe.delete_doc("User Permission", up.name, force=True, ignore_permissions=True)
			frappe.db.commit()

	def test_sec13_hr_with_no_company_and_no_employee_gets_nobody(self):
		from alvoraa_portal import hr_api
		from hrms.alvoraa_hr_core.access import permitted_companies

		self.assertEqual(permitted_companies(self.hr_nowhere), [])
		frappe.set_user(self.hr_nowhere)
		self.assertEqual(hr_api.get_all_active_employees()["employees"], [])
		with self.assertRaises(frappe.PermissionError):
			hr_api.get_leave_summary(employee_id=self.emp_a)

	def test_sec13_system_manager_covers_every_company(self):
		from hrms.alvoraa_hr_core.access import permitted_companies

		companies = permitted_companies(self.sysman)
		self.assertIn(self.company_a, companies)
		self.assertIn(self.company_b, companies)

	def test_priv6_leave_summary_returns_only_the_fields_the_screen_uses(self):
		from alvoraa_portal import hr_api

		allowed = {"name", "employee_name", "company", "department"}
		frappe.set_user(self.hr_a)
		for_other = hr_api.get_leave_summary(employee_id=self.emp_a)
		own = hr_api.get_leave_summary()
		for res in (for_other, own):
			self.assertEqual(set(res["employee"]), allowed)
		self.assertEqual(for_other["employee"]["name"], self.emp_a)


# ── PRIV-3 / PRIV-4 · Managers get days, never the amount (S5) ──────────────


class TestPriv3ManagersNeverReceiveTheLossOfPayAmount(_Base):
	RULE = frappe._dict(
		name="S010 Rule", late_threshold_minutes=60, early_exit_threshold_minutes=0, count_early_exit=0,
		free_violations_per_week=1, deduction_per_violation_days=0.25, round_up_from_days=0, round_up_to_days=0,
	)
	PROJECTION = {"week_start": "2026-09-14", "violations": [], "counted": 0, "projected_days": 0}

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.mgr_user = _user("late.manager", ("Employee",))
		cls.mgr = _employee("LateManager", user=cls.mgr_user)
		cls.rep_user = _user("late.report", ("Employee",))
		cls.rep = _employee("LateReport", reports_to=cls.mgr, user=cls.rep_user)

	def _deduction(self):
		doc = frappe.get_doc(
			{
				"doctype": "Attendance Deduction",
				"employee": self.rep,
				"employee_name": f"LateReport {TAG}",
				"rule": "S010 Rule",
				"week_start": add_days(nowdate(), -7),
				"week_end": add_days(nowdate(), -1),
			}
		)
		doc.flags.ignore_validate = True
		doc.flags.ignore_links = True
		doc.insert(ignore_permissions=True)
		frappe.db.set_value(
			"Attendance Deduction", doc.name,
			{"docstatus": 1, "deduction_days": 1, "lwp_days": 0.5, "lwp_amount": 548.39,
			 "explanation": "Taken: 0.5 from Casual Leave, 0.5 as loss of pay."},
		)
		return doc.name

	def test_priv3_manager_late_list_has_days_but_no_amount_or_explanation(self):
		from alvoraa_portal import hr_api

		self._deduction()
		frappe.set_user(self.mgr_user)
		with patch("alvoraa_portal.hr_api._late_rule_for", return_value=self.RULE), patch(
			"hrms.alvoraa_late_rules.late_rules.current_week_projection", return_value=self.PROJECTION
		):
			res = hr_api.get_team_late_list(weeks=4)
		self.assertTrue(res["recent"])
		keys = _all_keys(res)
		self.assertNotIn("lwp_amount", keys)
		self.assertNotIn("explanation", keys)
		self.assertNotIn("548", json.dumps(res, default=str))
		self.assertEqual(res["recent"][0]["lwp_days"], 0.5)

	def test_priv3_employee_still_sees_their_own_amount(self):
		from alvoraa_portal import hr_api

		self._deduction()
		frappe.set_user(self.rep_user)
		with patch("alvoraa_portal.hr_api._late_rule_for", return_value=self.RULE), patch(
			"hrms.alvoraa_late_rules.late_rules.current_week_projection", return_value=dict(self.PROJECTION)
		):
			res = hr_api.get_my_attendance_deductions()
		self.assertEqual(res["rows"][0]["lwp_amount"], 548.39)

	def test_priv3_the_deduction_emails_carry_no_money_figure_to_anybody(self):
		"""**Rewritten for slice 043's change, not left red — 045.**

		What this test used to assert: *"the email to employee and manager keeps
		the leave type and the days, and never carries a money figure"*
		(decision 9, 2026-09-14). One `sendmail`, one body, both recipients.

		**Slice 043 / ALV-113 deliberately stopped the MANAGER'S copy naming the
		leave type**, and split the one send into two so a later change to one
		body cannot reach the other person. The stored explanation reads
		"Taken: 0.5 from Sick Leave, 0.5 as loss of pay" — so a manager whose
		report had half a day taken from Sick Leave was reading, in his inbox, a
		leave type the product hides on every screen.

		This test then failed for a reason that looked like a defect and was
		not: it read `sendmail.call_args`, which is the **last** call, and the
		last call is now the manager's. It was asserting a leak we removed on
		purpose.

		**So it is updated rather than deleted, and the update is stricter than
		the original.** PRIV-3's actual promise — no money figure, to anybody —
		is now asserted per recipient, and the leave type is asserted present
		for the employee (whose own leave it is) and absent for the manager.

		`hrms/alvoraa_late_rules/tests/test_deduction_email_043.py` is the fuller
		coverage of the split; this keeps PRIV-3's own check where the rest of
		PRIV-3 lives.
		"""
		rule = frappe.get_doc(
			{"doctype": "Attendance Deduction Rule", "rule_name": "S010 Email Rule", "company": ensure_company(),
			 "enabled": 0, "week_start_day": "Monday", "late_threshold_minutes": 60, "free_violations_per_week": 0,
			 "deduction_per_violation_days": 0.5, "notify_employee": 1, "notify_manager": 1}
		)
		rule.flags.ignore_validate = True
		rule.flags.ignore_links = True
		rule.flags.ignore_mandatory = True
		rule.insert(ignore_permissions=True)
		doc = frappe.get_doc(
			{
				"doctype": "Attendance Deduction", "employee": self.rep, "employee_name": f"LateReport {TAG}",
				"rule": rule.name, "week_start": "2026-09-07", "week_end": "2026-09-13",
				"total_violations": 2, "counted_violations": 2, "computed_days": 1, "deduction_days": 1,
				"lwp_days": 0.5, "lwp_amount": 548.39,
				"leave_deductions": [{"leave_type": "Casual Leave", "days": 0.5}],
			}
		)
		doc.docstatus = 1
		doc.explanation = doc.build_explanation()
		with patch("frappe.sendmail") as sendmail:
			doc.notify()

		# One send per recipient, so each body can be checked on its own terms.
		# `call_args` alone is the LAST call, which is how this test came to be
		# asserting the manager's body against the employee's rule.
		bodies = {}
		for call in sendmail.call_args_list:
			for who in call.kwargs["recipients"]:
				bodies[who] = call.kwargs
		self.assertIn(self.rep_user, bodies, "the employee was not written to")
		self.assertIn(self.mgr_user, bodies, "the manager was not written to")
		self.assertEqual(2, len(sendmail.call_args_list),
		                 "two people on one recipients list share a body by "
		                 "construction, which is what ALV-113 was about")

		# The employee: their own leave type and their own days. It is their
		# leave, and withholding it from them would be a second harm.
		self.assertIn("Casual Leave", bodies[self.rep_user]["message"])
		self.assertIn("0.5", bodies[self.rep_user]["message"])

		# The manager: the days, and nothing that names a leave type.
		self.assertNotIn("Casual Leave", bodies[self.mgr_user]["message"])
		self.assertIn("1", bodies[self.mgr_user]["message"])

		# PRIV-3 itself, for everybody: no money figure in any body or subject.
		for kwargs in bodies.values():
			for text in (kwargs["message"], kwargs["subject"]):
				self.assertNotIn("548", text)

	def test_priv4_amount_fields_are_hr_only_in_the_shipped_doctype(self):
		import hrms

		path = os.path.join(
			os.path.dirname(hrms.__file__),
			"alvoraa_late_rules", "doctype", "attendance_deduction", "attendance_deduction.json",
		)
		with open(path) as f:
			meta = json.load(f)
		fields = {d["fieldname"]: d for d in meta["fields"]}
		for fieldname in ("lwp_amount", "additional_salary"):
			self.assertGreaterEqual(fields[fieldname].get("permlevel", 0), 1, fieldname)
		level1_readers = {p["role"] for p in meta["permissions"] if p.get("permlevel", 0) >= 1 and p.get("read")}
		self.assertEqual(level1_readers, {"HR Manager", "HR User", "System Manager"})

	def test_priv4_manager_desk_read_does_not_return_the_amount(self):
		if not frappe.get_meta("Attendance Deduction").get_field("lwp_amount").permlevel:
			self.skipTest("test_site has not been migrated to the permlevel change yet")
		name = self._deduction()
		frappe.set_user(self.mgr_user)
		doc = frappe.get_doc("Attendance Deduction", name)
		doc.apply_fieldlevel_read_permissions()
		self.assertFalse(doc.get("lwp_amount"))
		rows = frappe.get_list("Attendance Deduction", filters={"name": name}, fields=["name", "lwp_amount"])
		self.assertTrue(all(not r.get("lwp_amount") for r in rows))


# ── SEC-12 · The server never pushes script to a browser (S9) ───────────────


class TestSec12NoScriptPush(_Base):
	NEEDLE = "eval" + "_js"

	def test_sec12_no_script_push_event_in_our_apps(self):
		import alvoraa_goals
		import alvoraa_portal
		import hrms

		roots = [os.path.dirname(alvoraa_portal.__file__), os.path.dirname(alvoraa_goals.__file__)]
		hrms_root = os.path.dirname(hrms.__file__)
		roots += [os.path.join(hrms_root, d) for d in os.listdir(hrms_root) if d.startswith("alvoraa_")]
		hits = []
		for root in roots:
			for folder, _dirs, files in os.walk(root):
				for fname in files:
					if fname.endswith((".py", ".js", ".html")):
						path = os.path.join(folder, fname)
						with open(path, encoding="utf-8", errors="ignore") as f:
							if self.NEEDLE in f.read():
								hits.append(path)
		self.assertEqual(hits, [])

	def test_sec12_notification_sends_email_only_and_logs_failure_without_names(self):
		from alvoraa_portal import performance_api

		with patch("frappe.sendmail") as sendmail, patch("frappe.publish_realtime") as realtime:
			performance_api._send_notification("someone@example.com", "Review for Asha", "<p>Hi Asha</p>")
		sendmail.assert_called_once()
		realtime.assert_not_called()

		with patch("frappe.sendmail", side_effect=Exception("smtp down")), patch("frappe.log_error") as log_error:
			performance_api._send_notification("someone@example.com", "Review for Asha", "<p>Hi Asha</p>")
		log_error.assert_called_once()
		logged = json.dumps(log_error.call_args.kwargs) + json.dumps(log_error.call_args.args)
		for secret in ("someone@example.com", "Asha"):
			self.assertNotIn(secret, logged)


# ── SEC-16 · ignore_permissions does not grow in the files this slice touches ─


class TestSec16IgnorePermissionsCeiling(FrappeTestCase):
	# Counts at 4e3ba28, lowered whenever a use is removed. Never raised.
	CEILINGS = {
		# 88 at 4e3ba28; 68 after slice 010 group D phase 2 moved review writes
		# to the one review-record save in review_items.py; 64 after phase 3's HR
		# cycle screens stopped reading live KPIs around permissions.
		# 64 -> 63 on 17 Oct 2026: counted in code rather than prose.
		("alvoraa_portal", "performance_api.py"): 63,
		# 77 until slice 012 G1 moved HR Analytics' two name lists to get_list.
		# 75 -> 69 on 17 Oct 2026: three of the six were only mentioned in
		# comments, so the ceiling had been carrying prose as headroom.
		# 69 -> 70 in slice 063 (SEC-8, decided by Surbhi 21 Oct 2026):
		# `cancel_leave` cancels an employee's OWN approved leave before it
		# starts. The Employee role has no cancel; the bypass is set on that one
		# document after the own-record and future-date checks.
		# 70 -> 67 in slice 076 (AC-109): Home's Activity endpoint, which read
		# three people's records around permissions, is gone.
		("alvoraa_portal", "hr_api.py"): 67,
		# Slice 076 (new file): the caller's own notices through get_list; none.
		("alvoraa_portal", "notices.py"): 0,
		# Slice 063 (new file): DTC's leave rules read and notify; none needed.
		("alvoraa_portal", "leave_rules.py"): 0,
		# Slice 181 (fix round 1, B1): one. `_log_failure` writes the Error Log row itself, so a failed
		# check keeps the slip name only (frappe.log_error would store the whole request form).
		# Fix round 2 (P3): two words. One is the bypass above; the other is `ignore_permissions=False` on the Payroll
		# Entry subquery, which asks for the reader's scope. The slice's own pin test allows only one bypass.
		("alvoraa_portal", "recovery_limit.py"): 2,
		# Slice 085: one deliberate bypass, the slip re-save after a release (F6).
		("alvoraa_portal", "held_day.py"): 1,
		# Slice 177 (review round 1): two. The manager's own approval (`_approve_as_manager`, after the live-manager
		# gate) and the Version row a changed approval setting leaves (`record_change`, reached only through
		# `set_org_setting`'s HR Manager check).
		("alvoraa_portal", "attendance_levels.py"): 2,
		# Slice 175 (review F1), counted by this test's own method on 12 Dec 2026: four. Two make the role and the
		# salary component once, one is `_write` (the narrow save of a request's own fields), one is the Additional
		# Salary made when the employee accepts. A fifth needs a deliberate bump and a line in the register in
		# docs/slices/175-loan-one-click-payout/03-implementation-notes.md.
		# Slice 176 (13 Dec 2026): three. The Additional Salary is no longer made when the employee accepts, so that
		# one is gone; the deduction is made inside the payment or slip gate with HR's own rights, never this bypass.
		("alvoraa_portal", "advance_loans.py"): 3,
		# Slice 088c (new file): the one insert of the append-only punch-change record,
		# which has no create right for anybody (the controller refuses a hand-made row).
		("alvoraa_portal", "punch_change.py"): 1,
		("alvoraa_portal", "day_change.py"): 1,
		# Slice 088 / 088c: the notice's own reads of requests, employees and the record.
		("alvoraa_portal", "register_notice.py"): 14,
		# Slice 089 (new file, OPS-24). ONE: the "Alert" bell line written FOR
		# another person (the reporter), whom the confirmer's save acts on
		# behalf of. A user cannot create a Notification Log for somebody else.
		# The ToDos themselves are plain inserts, and the auto-close is one
		# `frappe.db.set_value` (listed in 03-implementation-notes).
		("alvoraa_portal", "leaver_report.py"): 1,
		# Slice 012 (OPS-75): new files start at zero, so "no new ignore_permissions"
		# is proven for them too, not only for files already listed.
		("alvoraa_portal", "org_figures.py"): 0,
		("alvoraa_portal", "data_review.py"): 0,
		("alvoraa_portal", "attendance_analytics.py"): 0,
		("alvoraa_portal", "alvoraa_portal/doctype/alvoraa_data_review_item/alvoraa_data_review_item.py"): 0,
		("alvoraa_portal", "alvoraa_portal/doctype/alvoraa_leader_view_settings/alvoraa_leader_view_settings.py"): 0,
		# 15 -> 13 on 17 Oct 2026: counted in code rather than prose.
		# 13 -> 11 in slice 176: the old one-goal check-in write and its history read were removed.
		# 11 -> 12 in ALV-692 fix round 2: set_goal_progress now saves with ignore_permissions, one use, after
		# refuse_unless_approver (the same gate as approve_goal_update). A manager who did not create the goal
		# has no Frappe write right on it, and the screen offers them the box.
		("alvoraa_portal", "goals_api.py"): 12,
		# Slice 176 (new file). THREE, each a write the person has no role for:
		#   1. the check-in insert (Goal Check-In is closed to everyone below Administrator since ALV-663;
		#      the endpoint has checked the caller is the subject, an Active employee, with the lock held).
		#   2. the Photo Access Log insert for an HR history read (no role holds create on it).
		#   3. the bell insert into Notification Log (the system writes it for the person).
		("alvoraa_portal", "goal_checkins.py"): 3,
		# 2 -> 0 on 17 Oct 2026. This module bypasses permissions NOWHERE, and
		# the ceiling now says so. It was failing CI on four prose mentions
		# while containing no bypass at all; 0 is both the truth and the
		# tightest the gate can be, so a future use has to be argued for here.
		("alvoraa_portal", "attendance_correction.py"): 0,
		# Slice 104 (new file): ONE, the reminder row's own insert into Notification Log, which no role may
		# create (the system writes it for the person). The duplicate clean-up and the renewals use no flag.
		("alvoraa_portal", "held_reminders.py"): 1,
		# ALV-291 (new file): a one-time fix run from bench as Administrator; none.
		("alvoraa_portal", "alv291_attendance_fix.py"): 0,
		# Slice 081 (new file). TWO, both on `Alvoraa Photo Access Log`, which
		# grants read to System Manager and HR Manager and nothing at all to
		# anybody else - no role holds `create` on it, the way Frappe treats
		# every record the system keeps about a person.
		#   1. the log INSERT, after the endpoint has checked the reader's
		#      permission on the parent document. `employee_documents_read`
		#      carries exactly one for exactly this reason.
		#   2. the log READ in `who_opened_mine`, pinned to the caller's own
		#      employee record, in a function that takes no argument. Without
		#      it an employee asking "who opened my bill" gets an empty list
		#      presented as an answer, which 081-PRIV-3 exists to prevent. The
		#      alternative was a query condition on the doctype, which would
		#      also change what HR sees in Desk - a wider change than one
		#      endpoint earns.
		# Everything else in that module goes through the framework's own gate:
		# the `File` insert and the bind need no bypass (the role `All` holds
		# create and write on File, and File.has_permission answers True on
		# `owner == user`), and the retention deletes run from the scheduler as
		# Administrator.
		("alvoraa_portal", "expense_evidence.py"): 2,
		# Slice 082 (new file, SEC-3). ONE: the guest insert of a CRM Lead from a
		# public event form. A guest has no right on CRM Lead and must not get one
		# (that would open the whole lead list); the save writes only the open
		# form's own fields, after the open check, under a per-event limit.
		("alvoraa_portal", "event_form.py"): 1,
		("alvoraa_portal", "www/event_form.py"): 0,
		("alvoraa_goals", "api/goal_api.py"): 0,
		("alvoraa_goals", "controllers/evidence.py"): 0,
		# 2 at 4e3ba28; +1 on purpose in slice 010: recalculate_progress saves a
		# derived value after its callers have checked their own callers.
		("alvoraa_goals", "controllers/goal.py"): 3,
		# Slice 178 (new file, 178-OPS strategy 4.3). ONE: `recalculate_objective` saves a measured objective's
		# figure after the manager's approval was checked elsewhere. It saves through the document with
		# slice 179's flag, so 179's guard sees a server write. No other bypass in this file.
		("alvoraa_goals", "kra_scoring.py"): 1,
		("hrms", "alvoraa_org_structure/api.py"): 2,
		("hrms", "alvoraa_hr_core/access.py"): 0,
		# Slice 010 group D (new file): the one save of a review record, made after
		# the endpoint has checked the person. Employees have no role on it (SEC-5).
		# +1 in phase 2: the completion write-back saves an agreed definition change
		# to the live record after HR's completion was checked (R15). Whoever
		# completes may not have write on that employee's KPI.
		("alvoraa_goals", "review_items.py"): 2,
		# Slice 010 group D phase 3 (new file): the copy of existing reviews writes
		# as the patch's Administrator and needs none.
		("alvoraa_goals", "review_backfill.py"): 0,
		# Slice 012 F1: the one Version record written when a System Manager
		# changes who may see the org chart. Nobody has create on Version.
		("hrms", "alvoraa_org_structure/settings.py"): 1,
		# Slice 013 step 2 (new file): the field app's settings. Reads only, and
		# every count is an aggregate with no names, so none is needed.
		("alvoraa_portal", "field_app_settings.py"): 0,
		# Slice 013 step 3 (new files). The join module writes as the server on
		# guest paths that have no session: the new phone, the used code, the
		# replaced or removed phone, the acknowledgement, the cancelled code, the
		# code HR makes (HR has no create on it by design), the withdrawal, and
		# one read of today's punches. Each is after the caller was checked.
		# 7 at step 3; 6 at step 4, when the read of today's punches moved to
		# field_checkin.py so the punch and the start screen share it.
		("alvoraa_portal", "field_app_join.py"): 6,
		("alvoraa_portal", "field_app_alerts.py"): 0,
		("alvoraa_portal", "alvoraa_portal/doctype/alvoraa_app_invite/alvoraa_app_invite.py"): 1,
		("alvoraa_portal", "alvoraa_portal/doctype/alvoraa_notice_acknowledgement/alvoraa_notice_acknowledgement.py"): 1,
		# Slice 013 step 4 (new files). The phone removing itself is one save as
		# the server on a guest path with no session, after the secret was
		# checked; the limiter writes nothing.
		# 2 from ALV-128 (26 Sep 2026): the server blocks a person's password
		# phones when their login is disabled or unlinked - a hook run by whoever
		# edits the User or Employee, who holds no write on phone records.
		("alvoraa_portal", "field_app_device.py"): 2,
		("alvoraa_portal", "field_app_limits.py"): 0,
		# Slice 013 step 5 (new file): the Employee form's section reads for one
		# employee after Frappe's own read check on that employee; nothing here
		# writes. HR blocks a phone (field_app_device) as the signed-in user,
		# through Frappe's write permission and the company hook - no bypass.
		("alvoraa_portal", "field_app_desk.py"): 0,
		# Slice 013 step 6 (new files). The clean-up job runs with no session:
		# it saves a code as "Ran out", deletes an old code, and writes a day's
		# count row - three writes as the server, none about a request. The
		# access-request endpoint reads the caller's own rows and needs none.
		("alvoraa_portal", "field_app_housekeeping.py"): 3,
		("alvoraa_portal", "field_app_records.py"): 0,
		("alvoraa_portal", "alvoraa_portal/doctype/alvoraa_field_app_daily_count/alvoraa_field_app_daily_count.py"): 0,
		# Slice 064 (SEC-7). register.py had 4 and no ceiling, so a fifth would
		# have passed. hiring.py (new) holds the ONE bypass of the hire hook: the
		# assignment insert, for an HR User who may hire but may not place people
		# by hand; every assignment rule still runs. The opening is closed as the
		# user, with none. The rest of the org-structure code is held at 0.
		# Slice 208 (ALV-793): 5. The fifth is in `free_seats`: deleting a link that
		# began after a Left person's last day (they never held it), done by the
		# Employee save for an HR User who has no right on positions. Reached
		# only for a person whose status is Left. The delete goes to Deleted Documents.
		("hrms", "alvoraa_org_structure/register.py"): 5,
		("hrms", "alvoraa_org_structure/hiring.py"): 1,
		("hrms", "alvoraa_org_structure/metrics.py"): 0,
		("hrms", "alvoraa_org_structure/doctype/alvoraa_position/alvoraa_position.py"): 0,
		("hrms", "alvoraa_org_structure/doctype/alvoraa_position_assignment/alvoraa_position_assignment.py"): 0,
		("alvoraa_portal", "org_job_link.py"): 0,
		# Slice 066 (SEC-12): the grooming red adds no bypass anywhere. The mark is
		# made, submitted, cancelled and updated as the signed-in user.
		("alvoraa_portal", "grooming.py"): 0,
		("alvoraa_portal", "alvoraa_portal/doctype/grooming_mark/grooming_mark.py"): 0,
		# Slice 066 steps 8-11: the review record and the pay files. payroll_slip.py
		# had 2 (its engine-line writes) and no ceiling, so a third could have
		# slipped in unseen (01c SEC-12). It stays at 2.
		("alvoraa_portal", "alvoraa_portal/doctype/grooming_review/grooming_review.py"): 0,
		("alvoraa_portal", "payroll_slip.py"): 2,
		("alvoraa_portal", "payroll_month.py"): 0,
		("alvoraa_portal", "alvoraa_portal/report/salary_components_and_workings/salary_components_and_workings.py"): 0,
		("alvoraa_portal", "alvoraa_portal/report/grooming_review_pending/grooming_review_pending.py"): 0,
		# Slice 065 (SEC-7). Replacement plans: set, confirm and remove run as
		# the HR Manager, the daily erase as the scheduler. No bypass anywhere.
		("hrms", "alvoraa_org_structure/plans.py"): 0,
		("hrms", "alvoraa_org_structure/doctype/replacement_plan/replacement_plan.py"): 0,
		# Slice 076 Part B: writing one Notification Log row per recipient is
		# writing other people's rows - the one bypass. The scope, the send and
		# the cancel run as the sender; the scope code in access.py has none.
		("alvoraa_portal", "announcements.py"): 1,
		("alvoraa_portal", "alvoraa_portal/doctype/announcement/announcement.py"): 0,
		("alvoraa_portal", "patches/v1_0/notice_sender_role.py"): 0,
		# Slice 076 Part C (new files): none. The birthdays read in home_people
		# is the one deliberate bypass - a query-builder query no word counter
		# sees - and it returns a fixed key list only (name, kind, day, month,
		# years). The backfill runs as Administrator in a migrate.
		("alvoraa_portal", "home_people.py"): 0,
		("alvoraa_portal", "patches/v1_0/expense_claim_approver_backfill.py"): 0,
		# ALV-249 (new file): add and remove one own-record User Permission.
		# Only System Manager may write User Permission, and these run when HR
		# saves an Employee or a User. Nothing else in the file bypasses.
		# 3 from 1 Nov 2026: removing the old approver's DocShare when HR changes
		# an approver (an HR Manager may not delete a DocShare).
		("alvoraa_portal", "own_record_permission.py"): 3,
		# ALV-249 doors 1 and 2 (new file): drops the words from requests; the
		# word appears only as a string to drop, never as a bypass.
		("alvoraa_portal", "request_guard.py"): 1,
		# Slice 078 (078-SEC-16). Four new files, each argued rather than
		# rounded up.
		#
		# employee_photo.py: THREE, all about `File`, on which an employee holds
		# no permission at all. The insert of their own picture; the read of
		# their File rows so the old one can be found; the delete of the old one,
		# bytes included. Each runs only after the endpoint has established the
		# record is the caller's own, and there is no employee argument to post.
		("alvoraa_portal", "employee_photo.py"): 3,
		# my_profile.py: ONE - the Version row. Nobody holds create on Version;
		# Frappe writes its own the same way. `db.set_value` writes no history,
		# and "who changed my emergency contact" has to have an answer.
		("alvoraa_portal", "my_profile.py"): 1,
		# positions_profile.py: ONE (D41, 8 Dec 2026) - the audit row for a private-detail read:
		# an audit row a reader must be able to write but not read or edit. The reader
		# holds no create right on Alvoraa Photo Access Log. Every other read runs as
		# the caller, after may_view() and employee_in_scope().
		("alvoraa_portal", "positions_profile.py"): 1,
		# employee_documents_read.py: ONE - the access-record insert. Nobody
		# holds create on that doctype (read is System Manager and HR Manager
		# only), and the row is written after the five ordered checks have
		# passed. It is the only way an employee who cannot open the Positions
		# page can ask "who looked at my Aadhaar" and get an answer.
		# 1 -> 3 (slice 100, D41). Two more, both in `remove_employee_document`, which only an
		# HR Manager or System Manager inside the row's company scope can reach (checked first):
		#   the removal audit row - Alvoraa Photo Access Log has no create right for anybody, so an
		#     ordinary check always refuses it; the reason must live there, HR-only to read, and the
		#     row is written first so a failure removes nothing;
		#   `delete_doc("File", ...)` of our own copy - HR holds no delete right on File, and the
		#     bytes must go with the row (AC-114).
		# The File lookup beside them needs no flag: `frappe.get_all` already ignores permissions,
		# and the same goes for the two retention-count reads in joiner_housekeeping.py, so that
		# file's ceiling does not move.
		("alvoraa_portal", "employee_documents_read.py"): 3,
		# people_settings.py: NONE. The card reads as the System Manager asking;
		# saving hands over to the access-granting path in hrms, which already
		# holds the one Version bypass in its own ceiling above.
		("alvoraa_portal", "people_settings.py"): 0,
		# Slice 078 step 6, pre-onboarding, re-baselined by slice 079.
		#
		# **079-SEC-7 asked for these numbers to go DOWN rather than sideways**,
		# because a ceiling that merely moves sideways means the rewrite kept a
		# Guest-shaped design behind a login. For the two modules the
		# requirement names they do: **9 to 6.** The other two are unchanged.
		#
		# joiner_invite.py: FOUR to THREE. The Web Form anchor and the Web Form
		# Request row went with the token. The ROLE moved to the patch, because
		# making it needed a bypass on HR's own button and a role is a
		# schema-shaped object. What is left: the `User` insert (an HR Manager
		# holds no create on User, and the whole point of decision 1 is that HR
		# invites a joiner rather than an administrator); the duplicate-guard
		# read, which has to see rows the caller may not, or an HR Manager's own
		# query is narrowed to their own row and the guard passes silently every
		# time; and the File listing behind Export, which reads names and dates
		# and no bytes. Each runs after _require_hr().
		#
		# ALV-353: THREE to FOUR. The audit row for an export or a purge, on
		# `Alvoraa Photo Access Log`, where no role holds create, write or
		# delete (HR and System Manager read only), so the insert needs the
		# bypass by design. It runs after _require_hr() and stores a submission
		# name, never a value.
		#
		# ALV-396: FOUR to FIVE, decided by Surbhi 20 Nov 2026. The
		# duplicate-guard read above is now TWO reads of the same question,
		# because asking it of `User` alone could not answer it. An email
		# invite is written to no `User` column - `make_sign_in` fills
		# `mobile_no` only for a number - so two live invites could share one
		# address, the second took the account, and the first joiner was told
		# their correct password was wrong for ever with nothing reaching HR.
		# The second read asks the submission row, on `login_id`.
		#
		# It needs the bypass for the SAME reason already recorded for the
		# first: the guard has to see rows the caller may not. An HR Manager's
		# own query is narrowed by any User Permission the tenant has set -
		# DTC sets several - and a narrowed query finds nothing, so the guard
		# would pass silently and let HR create the duplicate it exists to
		# prevent. Failing open here means two people on one credential.
		#
		# It returns a boolean and never a name, status or row to the caller,
		# and it runs after `_require_hr()`, like the other four.
		("alvoraa_portal", "joiner_invite.py"): 5,
		# ALV-319: auth.py holds the joiner gate and the cache-forget that
		# releases an account when its roles change. **ZERO**, and pinned here so
		# that a bypass in the one file every single request passes through has
		# to be argued for in this dict first.
		#
		# ALV-394: ZERO to ONE, and this is that argument. The `before_login`
		# hook reads `Alvoraa Joiner Submission.login_id` to turn what HR gave
		# the joiner into the opaque login id their account actually carries.
		# The caller is **Guest** - there is no session yet, by definition, so
		# there is no permission to check and nothing to scope the read to.
		#
		# What makes it narrow enough to allow:
		#   * two fields, `user` and `status`, on an exact match of a value the
		#     visitor typed themselves. No name, no contact detail, no document.
		#   * nothing reaches the browser. The return value is used to rewrite
		#     `form_dict["usr"]` and is never rendered or returned, so this
		#     cannot answer "is this address invited" any more than the old
		#     refusal already did (079-SEC-1, US-4: not an oracle).
		#   * it is not even reached unless what was typed is NOT an existing
		#     `User`, so no member of staff signing in ever touches it.
		#   * on more than one match it refuses and logs, rather than choosing.
		#
		# **The honest alternative was worse.** A raw `frappe.db.sql` or
		# `frappe.qb` read bypasses permissions just the same and does not
		# contain the word, so it would pass this gate while giving up the one
		# thing the gate is for: a bypass you can find by grepping. This dict
		# exists to make bypasses argued, not hidden. One, stated, beats one
		# disguised.
		("alvoraa_portal", "auth.py"): 1,
		# joiner_public.py: FIVE to THREE, and this is the file 079-SEC-7 was
		# written about. Four of the five existed only because the caller was
		# **Guest** and held no permission on anything; with a session and a
		# bound row most could be argued away rather than re-ceilinged.
		#
		# The three that remain, each after `_mine()` has resolved the row from
		# `frappe.session.user` - and there is still no submission, row, name or
		# id argument anywhere in the module, so there is nothing a caller can
		# post that reaches a row other than their own:
		#
		#   `_keep`  - ONE write for both the draft and the send, funnelled so
		#              the bypass is counted once. A joiner holds no write right
		#              on the doctype at any level, deliberately: the role
		#              appears in no permission row anywhere, which is what makes
		#              "a joiner can list nothing" a property of the account
		#              rather than of our queries.
		#   `_my_files` - the read of the files on their own row, for the count,
		#              the byte total and the "2 of 4 sent" strip. A Website User
		#              holds no File permission whatsoever.
		#   the File insert - same reason, the other direction.
		# Slice 189: 3 -> 4. The one added is `delete_doc(..., ignore_permissions=as_hr)` in `store_a_file`, which
		# replaces HR's own earlier CV or offer letter. It is False for a joiner (their own rights, as before) and
		# True only for HR attaching a file, after `_hr_row` has checked their role and company. A File owned by the
		# joiner's account cannot be deleted by HR's own rights.
		("alvoraa_portal", "joiner_public.py"): 4,
		# joiner_housekeeping.py: SIX, unchanged, although the module gained a
		# whole second retention pass. The daily job runs with no session: the
		# reads that find what is due, the status save that expires a dead
		# sign-in, and the `Notification Log` row that tells HR. 079 added a
		# second message - the one that says the documents have gone - and both
		# messages now go through ONE `_tell()` helper, so the count stayed where
		# it was instead of drifting up. It deletes nothing a user asked about.
		("alvoraa_portal", "joiner_housekeeping.py"): 6,
		# Slice 082 (new file), 082-SEC-3: the prefill and the link both run with
		# HR's own rights, on the row and on the Employee. ZERO, and it must
		# stay zero - a bypass here would be a bypass on a personnel record.
		("alvoraa_portal", "joiner_to_employee.py"): 0,
		# Slice 182 (new file): ONE. Removing the joiner role from the account that
		# has just become an employee's login. HR holds no write on `User`, and the
		# whole point is that HR, not an administrator, hands a login over. It runs
		# after the row, the Employee and the HR role are checked, on an account
		# that is proved to be the joiner's. Everything else in the file runs with
		# HR's own rights.
		# Slice 189: 1 -> 2. The second is `person.save(ignore_permissions=press)`: the manager's Joined press
		# removes the joiner role from the account, and the manager holds no write on `User`. It is True only when
		# `joiner_joined.joined` calls it, after it has proved the caller is the row's current reporting manager.
		("alvoraa_portal", "joiner_login.py"): 2,
		# Slice 189 (new file): SIX, each one named. (1) `make_the_hr_only_types` inserts the three HR-only document
		# types at migrate, with no session. (2) The Employee insert in `_make_the_employee`: the manager holds no
		# create on Employee, and it runs only after `_row_for_the_manager` proved they are this row's reporting
		# manager now. (3) The joiner row's save in `_finish`, stamping who pressed and when: the manager holds no
		# write on the row. (4) `_slips_cover`: which days an HR or payroll person's company already has slips for,
		# dates only. (5) and (6) the reads that build Home's rows, `_manager_rows` (the caller's own reports-to rows
		# only) and `_hr_rows` (the caller's own HR companies, or the payroll role's company, only).
		# 6 -> 8 for the counsel delta (C8b, C8a-adjacent Home line): (7) `undo_the_press` deletes the Employee the
		# press made; it runs only after the caller is proved HR Manager or System Manager of that row's company,
		# inside 7 days of the joining date, under the row lock, and it refuses when the Employee has records.
		# (8) `_undone_lines` reads the last 7 days' undone rows (limit 20) for Leadership and payroll of the
		# caller's own company only, ids and names, nothing else.
		("alvoraa_portal", "joiner_joined.py"): 8,
		# Slice 189 delta C3/C9 (new file): TWO. The daily job runs with no session. (1) It deletes the File row and
		# bytes of a document whose keep period has passed. (2) It writes the audit row that says so.
		("alvoraa_portal", "employee_document_retention.py"): 2,
		# The controller: FOUR, unchanged. The erase - the File deletes and the
		# save that clears the fields - which is a retention duty rather than a
		# request, and runs from the scheduler as well as from HR. 079 added the
		# `User` delete (079-PRIV-2 clause 4: Frappe's `Deleted Document` must
		# not keep a JSON copy of the person's name) and took away a redundant
		# `flags.ignore_permissions` that said the same thing as the `save` on the
		# next line, so the number held.
		("alvoraa_portal",
		 "alvoraa_portal/doctype/alvoraa_joiner_submission/alvoraa_joiner_submission.py"): 4,
		# The page itself: NONE, still. It reads no submission at all - every
		# fact on the screen comes from the endpoint, which is where the session
		# check provably runs. It is `www/joining.py` since 079; `/joiner` and
		# its bearer link are gone.
		("alvoraa_portal", "www/joining.py"): 0,
		# people_fields.py (hrms): ONE - the batched thumbnail read. Frappe's
		# own File query condition narrows a Website User to `owner = me`, so a
		# scoped read here would hide every colleague's thumbnail and the one
		# chart a frontline employee can open would lose its faces. The row
		# returns a URL and nothing else, and fetching the BYTES behind it still
		# asks the parent Employee's read permission - so this grants nothing.
		("hrms", "alvoraa_org_structure/people_fields.py"): 1,
	}

	def test_sec16_ignore_permissions_does_not_grow(self):
		"""Counted in CODE, not in prose.

		This used to search the whole file for the word, comments and docstrings
		included - so a module that documented "no bypass here" was accused of
		doing exactly that. `attendance_correction.py` has NO bypass anywhere in
		it and was failing on four mentions, three of which promise not to use
		one and the fourth of which describes a call that was removed.

		A comment cannot bypass a permission. So the docstrings are blanked and
		the tree is unparsed, which drops comments entirely - the same method
		`NoQuietBypass` in test_attendance_correction already uses, for the same
		reason. The ceilings were re-baselined to the code counts at the same
		time, so no gate became looser in the move: the prose was inflating four
		of them.
		"""
		import ast
		import importlib

		for (app, rel), ceiling in self.CEILINGS.items():
			root = os.path.dirname(importlib.import_module(app).__file__)
			# utf-8-sig: performance_api.py carries a byte-order mark, and
			# ast.parse refuses it as a non-printable character.
			with open(os.path.join(root, rel), encoding="utf-8-sig") as f:
				tree = ast.parse(f.read())
			for node in ast.walk(tree):
				if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
				                     ast.AsyncFunctionDef)):
					first = node.body[0] if node.body else None
					if (isinstance(first, ast.Expr)
							and isinstance(first.value, ast.Constant)
							and isinstance(first.value.value, str)):
						first.value.value = ""
			count = len(re.findall(r"ignore_permissions", ast.unparse(tree)))
			self.assertLessEqual(count, ceiling, f"{app}/{rel}")


# ── PRIV-5 · People search finds only what the searcher may see (S6) ────────


class _OrgBase(_Base):
	"""Person-mode org chart with the shipped reach defaults."""

	REACH = {"alvoraa_org_reach_up": 2, "alvoraa_org_reach_down": 2,
	         "alvoraa_org_full_reach_roles": "HR Manager,HR User,System Manager",
	         "alvoraa_org_managers_see_all": 1}

	def setUp(self):
		super().setUp()
		self._saved = {k: frappe.db.get_default(k) for k in self.REACH}
		for k, v in self.REACH.items():
			frappe.db.set_default(k, v)
		# Positions are a paid layer; these tests are about people.
		self._positions = patch("hrms.alvoraa_org_structure.api._enabled", return_value=False)
		self._positions.start()
		frappe.local._alvoraa_leads = {}

	def tearDown(self):
		self._positions.stop()
		frappe.set_user("Administrator")
		for k, v in self._saved.items():
			frappe.db.set_default(k, v if v is not None else "")
		frappe.db.commit()
		frappe.local._alvoraa_leads = {}
		super().tearDown()

	def _as(self, user):
		frappe.set_user(user)
		frappe.local._alvoraa_leads = {}


class TestPriv5PeopleSearchScope(_OrgBase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company_b = _second_company()
		cls.company_a = ensure_company()
		assert cls.company_a != cls.company_b
		cls.boss_user = _user("search.boss", ("Employee",))
		cls.boss = _employee("SearchBoss", user=cls.boss_user)
		cls.mid = _employee("SearchMid", reports_to=cls.boss)
		cls.leaf_user = _user("search.leaf", ("Employee",))
		cls.leaf = _employee("SearchLeaf", reports_to=cls.mid, user=cls.leaf_user)
		cls.stranger = _employee("SearchStranger")
		cls.other_co = _employee("SearchOtherCo", company=cls.company_b)
		cls.hr_user = _user("search.hr", ("HR User", "Employee"))
		cls.hr_emp = _employee("SearchHr", user=cls.hr_user)
		cls.sysman = _user("search.sysman", ("System Manager",))
		cls.nobody = _user("search.nobody", ("Employee",))

	def _found(self, user):
		import hrms.alvoraa_org_structure.api as api

		self._as(user)
		return {r["employee"] for r in api.search_people("Search", limit=50)}

	def test_priv5_someone_with_no_reports_finds_only_themselves(self):
		self.assertEqual(self._found(self.leaf_user), {self.leaf})

	def test_priv5_a_manager_finds_their_whole_line_and_nobody_else(self):
		found = self._found(self.boss_user)
		self.assertTrue({self.boss, self.mid, self.leaf} <= found)
		self.assertNotIn(self.stranger, found)
		self.assertNotIn(self.other_co, found)

	def test_priv5_hr_without_company_permission_finds_only_their_company(self):
		found = self._found(self.hr_user)
		self.assertIn(self.stranger, found)
		self.assertNotIn(self.other_co, found)

	def test_priv5_system_manager_finds_every_company(self):
		found = self._found(self.sysman)
		self.assertIn(self.stranger, found)
		self.assertIn(self.other_co, found)

	def test_priv5_a_login_with_no_employee_finds_nobody(self):
		self.assertEqual(self._found(self.nobody), set())


# ── SEC-8 · Every org-chart endpoint obeys reach (S6) ───────────────────────


class TestSec8OrgChartObeysReach(_OrgBase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.top = _employee("ReachTop")
		cls.l1 = _employee("ReachL1", reports_to=cls.top)
		cls.l2 = _employee("ReachL2", reports_to=cls.l1)
		cls.leaf_user = _user("reach.leaf", ("Employee",))
		cls.leaf = _employee("ReachLeaf", reports_to=cls.l2, user=cls.leaf_user)
		cls.side = _employee("ReachSide")
		cls.hr_user = _user("reach.hr", ("HR Manager", "Employee"))
		cls.hr_emp = _employee("ReachHr", user=cls.hr_user)
		cls.nobody = _user("reach.nobody", ("Employee",))

	def test_sec8_my_view_of_someone_out_of_reach_is_refused(self):
		import hrms.alvoraa_org_structure.api as api

		self._as(self.leaf_user)
		with self.assertRaises(frappe.PermissionError):
			api.my_view(employee=self.top)          # three levels up
		with self.assertRaises(frappe.PermissionError):
			api.my_view(employee=self.side)         # another branch
		self.assertEqual(api.my_view(employee=self.l1)["me"]["employee"], self.l1)   # two up: fine
		self.assertEqual(api.my_view()["me"]["employee"], self.leaf)

	def test_sec8_chain_to_top_of_someone_out_of_reach_is_refused(self):
		import hrms.alvoraa_org_structure.api as api

		self._as(self.leaf_user)
		with self.assertRaises(frappe.PermissionError):
			api.chain_to_top(node=self.side)
		self.assertTrue(api.chain_to_top())

	def test_sec8_get_children_checks_reach_too(self):
		import hrms.alvoraa_org_structure.api as api

		self._as(self.leaf_user)
		with self.assertRaises(frappe.PermissionError):
			api.get_children(parent=self.top)
		with self.assertRaises(frappe.PermissionError):
			api.get_children()                      # the top of the company

	def test_sec8_a_login_with_no_employee_sees_nothing(self):
		import hrms.alvoraa_org_structure.api as api

		self._as(self.nobody)
		self.assertFalse(api._within_reach(self.leaf, nowdate()))
		with self.assertRaises(frappe.PermissionError):
			api.subtree(root=self.leaf)
		with self.assertRaises(frappe.PermissionError):
			api.my_view(employee=self.leaf)

	def test_sec8_hr_still_roams(self):
		import hrms.alvoraa_org_structure.api as api

		self._as(self.hr_user)
		self.assertEqual(api.my_view(employee=self.top)["me"]["employee"], self.top)
		api.chain_to_top(node=self.leaf)
		api.get_children(parent=self.top)


# ── SEC-3 / SEC-14 / decision 5 · Evidence waits for a person (S2) ──────────


class _GoalTeam(_Base):
	"""A manager, their report with a goal the report created, HR, and a stranger."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.mgr_user = _user("ev.manager", ("Employee",))
		cls.mgr = _employee("EvManager", user=cls.mgr_user)
		cls.rep_user = _user("ev.report", ("Employee",))
		cls.rep = _employee("EvReport", reports_to=cls.mgr, user=cls.rep_user)
		cls.stranger_user = _user("ev.stranger", ("Employee",))
		cls.stranger = _employee("EvStranger", user=cls.stranger_user)
		cls.hr_user = _user("ev.hr", ("HR Manager", "Employee"))
		cls.hr_emp = _employee("EvHr", user=cls.hr_user)

	def _report_goal(self, pending_values=()):
		goal = frappe.get_doc(
			{
				"doctype": "Individual Goal",
				"employee": self.rep,
				"goal_name": f"{TAG} Evidence Goal",
				"target_value": 100,
				"start_date": add_days(nowdate(), -10),
				"end_date": add_days(nowdate(), 50),
			}
		)
		for v in pending_values:
			goal.append("evidence_items", {"evidence_type": "Manual Entry", "value": v,
			                               "validation_status": "Pending", "uploaded_by": self.rep_user})
		goal.insert(ignore_permissions=True)
		# The report created it, so the report may save it - the usual portal case.
		frappe.db.set_value("Individual Goal", goal.name, "owner", self.rep_user)
		frappe.db.commit()
		self._cleanup.append(("Individual Goal", goal.name))
		return frappe.get_doc("Individual Goal", goal.name)

	def _file(self, owner, private=True, attached=None):
		tag = frappe.generate_hash(length=8)
		f = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"s010-{tag}.txt",
				# Different content each time: Frappe re-uses one file on disk for
				# identical uploads, which would blur whose file is whose.
				"content": f"s010 evidence {tag}".encode(),
				"is_private": 1 if private else 0,
			}
		)
		f.insert(ignore_permissions=True)
		frappe.db.set_value("File", f.name, "owner", owner)
		if attached:
			frappe.db.set_value("File", f.name, {"attached_to_doctype": attached[0], "attached_to_name": attached[1]})
		frappe.db.commit()
		self._cleanup.insert(0, ("File", f.name))   # deleted after the goal
		return f.file_url


class TestSec3EvidenceWaitsForApproval(_GoalTeam):
	def test_sec3_new_evidence_is_pending_and_progress_does_not_move(self):
		from alvoraa_goals.api import goal_api

		goal = self._report_goal()
		debug_logs = frappe.db.count("Error Log", {"method": ["like", "[DEBUG]%"]})
		frappe.set_user(self.rep_user)
		res = goal_api.submit_goal_evidence(goal.name, "Manual Entry", value=40)
		frappe.set_user("Administrator")
		self.assertEqual(res["status"], "Pending")
		self.assertEqual(frappe.db.get_value("Goal Evidence", res["evidence_row"], "validation_status"), "Pending")
		self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "actual_progress"), 0)
		self.assertEqual(frappe.db.count("Error Log", {"method": ["like", "[DEBUG]%"]}), debug_logs)

	def test_sec3_manager_approves_by_row_name_and_only_then_progress_moves(self):
		from alvoraa_goals.controllers import evidence

		goal = self._report_goal(pending_values=(10, 30))
		first, second = goal.evidence_items[0].name, goal.evidence_items[1].name
		frappe.set_user(self.mgr_user)                       # did not create the goal
		evidence.approve_evidence(goal.name, second)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Goal Evidence", second, "validation_status"), "Approved")
		self.assertEqual(frappe.db.get_value("Goal Evidence", first, "validation_status"), "Pending")
		self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "actual_progress"), 30)
		self.assertTrue(frappe.db.exists("Goal Progress Audit Log", {"goal_id": goal.name, "event_type": "Evidence Approved"}))

		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.ValidationError):
			evidence.approve_evidence(goal.name, second)   # already decided
		with self.assertRaises(frappe.DoesNotExistError):
			evidence.approve_evidence(goal.name, "not-a-row")
		evidence.reject_evidence(goal.name, first, "wrong month")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Goal Evidence", first, "validation_status"), "Rejected")
		self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "actual_progress"), 30)

	def test_sec3_a_colleague_outside_the_line_cannot_decide(self):
		from alvoraa_goals.controllers import evidence

		goal = self._report_goal(pending_values=(10,))
		frappe.set_user(self.stranger_user)
		with self.assertRaises(frappe.PermissionError):
			evidence.approve_evidence(goal.name, goal.evidence_items[0].name)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Goal Evidence", goal.evidence_items[0].name, "validation_status"), "Pending")

	def setUp(self):
		super().setUp()
		# The evidence endpoints sit behind the Goals plan gate; test_site has no plan.
		self._goals_plan = patch("alvoraa_portal.subscription.has_feature", return_value=True)
		self._goals_plan.start()

	def tearDown(self):
		self._goals_plan.stop()
		super().tearDown()

	def test_decision5_approval_list_shows_what_this_user_may_decide(self):
		from alvoraa_portal import hr_api

		goal = self._report_goal(pending_values=(10,))
		row = goal.evidence_items[0].name
		frappe.set_user(self.mgr_user)
		self.assertIn(row, [g["evidence"]["row"] for g in hr_api.get_pending_approvals()["goals"]])
		frappe.set_user(self.hr_user)
		self.assertIn(row, [g["evidence"]["row"] for g in hr_api.get_pending_approvals()["goals"]])
		frappe.set_user(self.rep_user)                      # the owner: never their own
		self.assertNotIn(row, [g["evidence"]["row"] for g in hr_api.get_pending_approvals()["goals"]])
		frappe.set_user(self.stranger_user)
		self.assertNotIn(row, [g["evidence"]["row"] for g in hr_api.get_pending_approvals()["goals"]])

		frappe.set_user(self.mgr_user)
		hr_api.approve_goal_evidence(goal.name, row)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Goal Evidence", row, "validation_status"), "Approved")

	def test_decision5_hr_can_list_old_self_approved_evidence_read_only(self):
		from alvoraa_portal import hr_api

		goal = self._report_goal(pending_values=(10,))
		row = goal.evidence_items[0].name
		frappe.db.set_value("Goal Evidence", row, {"validation_status": "Approved", "approved_by": self.rep_user})
		frappe.db.commit()
		frappe.set_user(self.hr_user)
		self.assertIn(row, [r["evidence_row"] for r in hr_api.get_self_approved_evidence()])
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			hr_api.get_self_approved_evidence()

	def test_sec14_get_employee_goals_checks_the_person_not_the_doctype(self):
		from alvoraa_goals.api import goal_api

		goal = self._report_goal()
		frappe.db.set_value("Individual Goal", goal.name, "docstatus", 1)
		frappe.set_user(self.stranger_user)
		with self.assertRaises(frappe.PermissionError):
			goal_api.get_employee_goals(employee_id=self.rep)
		frappe.set_user(self.mgr_user)
		self.assertIn(goal.name, [g["name"] for g in goal_api.get_employee_goals(employee_id=self.rep)])
		frappe.set_user(self.rep_user)
		self.assertIn(goal.name, [g["name"] for g in goal_api.get_employee_goals()])


# ── SEC-4 · Evidence files are private, the caller's own, and attached (S2) ─


class TestSec4EvidenceFilesArePrivate(_GoalTeam):
	def test_sec4_bad_file_links_are_refused_and_nothing_is_written(self):
		from alvoraa_goals.api import goal_api

		goal = self._report_goal()
		public = self._file(self.rep_user, private=False)
		someone_elses = self._file(self.stranger_user)
		frappe.set_user(self.rep_user)
		for bad in (public, "https://evil.example/x.pdf", "javascript:alert(1)", someone_elses):
			with self.assertRaises(frappe.PermissionError, msg=bad):
				goal_api.submit_goal_evidence(goal.name, "Manual Entry", value=1, evidence_file=bad)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Goal Evidence", {"parent": goal.name}), 0)

	def test_sec4_own_private_file_is_accepted_and_readable_only_along_the_line(self):
		from alvoraa_goals.api import goal_api

		goal = self._report_goal()
		url = self._file(self.rep_user)
		frappe.set_user(self.rep_user)
		res = goal_api.submit_goal_evidence(goal.name, "Manual Entry", value=1, evidence_file=url)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Goal Evidence", res["evidence_row"], "evidence_file"), url)
		f = frappe.get_doc("File", {"file_url": url, "owner": self.rep_user})
		self.assertEqual((f.attached_to_doctype, f.attached_to_name), ("Individual Goal", goal.name))
		self.assertTrue(frappe.has_permission("File", "read", doc=f, user=self.mgr_user))
		self.assertTrue(frappe.has_permission("File", "read", doc=f, user=self.hr_user))
		self.assertFalse(frappe.has_permission("File", "read", doc=f, user=self.stranger_user))

	def test_sec4_goal_update_and_kpi_progress_use_the_same_check(self):
		from alvoraa_portal import goals_api, performance_api

		goal = self._report_goal()
		kpi = _kpi(self.rep, "files")
		frappe.db.commit()
		self._cleanup.append(("KPI", kpi.name))
		public = self._file(self.rep_user, private=False)
		frappe.set_user(self.rep_user)
		with self.assertRaises(frappe.PermissionError):
			goals_api.submit_goal_update(goal.name, 5, evidence_url="javascript:alert(1)")
		with self.assertRaises(frappe.PermissionError):
			performance_api.log_kpi_progress(kpi.name, 2, evidence_url=public)
		url = self._file(self.rep_user)
		frappe.set_user(self.rep_user)
		performance_api.log_kpi_progress(kpi.name, 2, evidence_url=url)
		frappe.set_user("Administrator")
		f = frappe.get_doc("File", {"file_url": url, "owner": self.rep_user})
		self.assertEqual((f.attached_to_doctype, f.attached_to_name), ("KPI", kpi.name))

	def test_sec4_the_portal_never_uploads_evidence_publicly(self):
		self.assertNotIn('"is_private", "0"', _portal_page())


# ── PRIV-7 · Old public evidence files are made private (S2) ────────────────


class TestPriv7PatchMakesOldEvidenceFilesPrivate(_GoalTeam):
	def test_priv7_patch_moves_public_evidence_files_and_is_safe_to_run_twice(self):
		from alvoraa_goals.patches.v1_0 import make_evidence_files_private as patch_module

		goal = self._report_goal(pending_values=(1,))
		goal.append("progress_updates", {"log_date": nowdate(), "value": 1, "approval_status": "Pending"})
		goal.save(ignore_permissions=True)
		kpi = _kpi(self.rep, "patch")
		frappe.db.commit()
		self._cleanup.append(("KPI", kpi.name))
		rows = (
			("Goal Evidence", goal.evidence_items[0].name),
			("Goal Progress Update", goal.progress_updates[0].name),
			("KPI Progress Log", kpi.progress_log[0].name),
		)
		# The goal evidence and the KPI log share one public link - Frappe does
		# that for identical uploads - and the goal update has its own.
		shared = self._file(self.rep_user, private=False)
		own = self._file(self.rep_user, private=False)
		urls = {rows[0]: shared, rows[1]: own, rows[2]: shared}
		for (doctype, name), url in urls.items():
			frappe.db.set_value(doctype, name, "evidence_file", url)
		frappe.db.commit()

		with patch("builtins.print"):
			patch_module.execute()
			patch_module.execute()

		for (doctype, name), old in urls.items():
			new = frappe.db.get_value(doctype, name, "evidence_file")
			self.assertTrue(new.startswith("/private/files/"), (doctype, new))
			f = frappe.get_doc("File", {"file_url": new})
			self.assertEqual(f.is_private, 1)
			self.assertTrue(f.attached_to_name)
			self.assertFalse(os.path.exists(frappe.get_site_path("public", "files", old.split("/")[-1])))


# ── SEC-11 / PRIV-8 · Escaped drawer, no debug logging (S8) ─────────────────


class TestSec11GoalDrawerEscapesWhatPeopleTyped(FrappeTestCase):
	FIELDS = ("g.goal_name", "g.employee_name", "g.unit", "tLabel", "ev.evidence_type", "ev.validation_notes",
	          "ev.raw_extracted_data", "ev.evidence_file", "casc.cascade_name", "c.content")

	def _between(self, start, end):
		page = _portal_page()
		i = page.index(start)
		return page[i:page.index(end, i)]

	def test_sec11_no_raw_field_is_concatenated_into_the_goal_drawer(self):
		body = self._between("function renderGoalDrawer(", "\nfunction loadGoalUpdateHistory")
		for field in self.FIELDS:
			raw = re.findall(r"\+\s*\(?\s*" + re.escape(field) + r"\b(?!\s*\?)(?!\s*\|\|\s*\"Evidence\"\))", body)
			self.assertEqual(raw, [], f"{field} is put into the drawer HTML without esc()")

	def test_sec11_file_links_are_drawn_only_for_private_files(self):
		body = self._between("function _safeFileUrl(", "\nfunction loadGoalUpdateHistory")
		self.assertIn('indexOf("/private/files/") === 0', body)
		self.assertIn("_safeFileUrl(ev.evidence_file)", body)
		self.assertNotIn("href=\"' + ev.evidence_file", body)

	def test_sec11_team_goal_card_escapes_the_goal_name(self):
		page = _portal_page()
		self.assertNotIn("white-space:nowrap\">' + g.goal_name +", page)

	def test_priv8_no_debug_logging_of_evidence_values(self):
		import inspect

		from alvoraa_goals.controllers import evidence

		self.assertNotIn("[DEBUG]", inspect.getsource(evidence))
