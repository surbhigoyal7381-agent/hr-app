"""Slice 089: a manager reports a leaver; managers see a little more of their team.

"See" only. The "change" half (US-10, US-11) is deferred and there is no timeline
comment, so nothing here tests either.

Every refusal test has an ALLOWED case beside it, so a pass cannot mean "nobody
is allowed". The reporter acts in their OWN session (`frappe.set_user`), never as
Administrator, because `owner` is what the guard reads.

Synthetic people only, tagged S089. Test data is shared state on one site, so the
confirming role is a role of this file's own: a leftover HR Manager from another
suite cannot become a recipient.
"""

import json
import logging
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

import hrms.alvoraa_org_structure.people_fields as people_fields
import hrms.alvoraa_org_structure.settings as org_settings
from alvoraa_portal import hr_api, leaver_report, my_profile
from alvoraa_portal.tests.leave_fixtures import ensure_user
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from alvoraa_portal.tests.utils import ensure_warehouse_type

FIELD = leaver_report.FIELD
ROLE = "S089 Confirmer"
SEES = leaver_report.SEES_KEY
PERSONAL_KEYS = ("cell_number", "personal_email", "company_email", "gender", "current_address",
                 "person_to_be_contacted", "relation", "emergency_phone_number")


def _company(name, abbr):
	if not frappe.db.exists("Company", name):
		ensure_warehouse_type()
		frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": abbr,
		                "default_currency": "INR", "country": "India"}).insert()
	return name


def _login(local, roles):
	"""A user with exactly these roles; the Employee role needs an Employee, so
	callers make the Employee straight after."""
	return _user(f"089.{local}", roles)


class _Base(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("Role", ROLE):
			frappe.get_doc({"doctype": "Role", "role_name": ROLE}).insert(ignore_permissions=True)
		cls.company_a = _company("S089 Company A", "S89A")
		cls.company_b = _company("S089 Company B", "S89B")

		cls.mgr_user = _login("mgr", ("Employee",))
		cls.rpt_user = _login("rpt", ("Employee",))
		cls.skip_user = _login("skip", ("Employee",))
		cls.col_user = _login("col", ("Employee",))
		cls.hr_a_user = _login("hra", (ROLE, "HR User", "Employee"))
		cls.hr_b_user = _login("hrb", (ROLE, "HR User", "Employee"))
		cls.hrm_user = _login("hrm", ("HR Manager", "Employee"))
		cls.skip = _employee("S089Skip", company=cls.company_a, user=cls.skip_user)
		cls.mgr = _employee("S089Mgr", company=cls.company_a, reports_to=cls.skip, user=cls.mgr_user)
		cls.rpt = _employee("S089Rpt", company=cls.company_a, reports_to=cls.mgr, user=cls.rpt_user)
		cls.col = _employee("S089Col", company=cls.company_a, user=cls.col_user)
		cls.hr_a = _employee("S089HrA", company=cls.company_a, user=cls.hr_a_user)
		cls.hr_b = _employee("S089HrB", company=cls.company_b, user=cls.hr_b_user)
		cls.hrm = _employee("S089Hrm", company=cls.company_a, user=cls.hrm_user)
		for emp in (cls.skip, cls.mgr, cls.rpt, cls.col, cls.hr_a, cls.hr_b, cls.hrm):
			frappe.db.set_value("Employee", emp, "date_of_joining", "2025-01-01", update_modified=False)
		frappe.db.set_value("Employee", cls.rpt, {
			"cell_number": "9876543210", "current_address": "14 Test Lane",
			"personal_email": "s089.rpt.private@example.com",
			"person_to_be_contacted": "Kamla", "relation": "Mother",
			"emergency_phone_number": "9810012345"}, update_modified=False)
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		frappe.db.set_default(leaver_report.org_settings.CONFIRM_ROLE_KEY, ROLE)
		frappe.db.delete("DefaultValue", {"defkey": SEES})
		self._clean()

	def tearDown(self):
		frappe.set_user("Administrator")
		self._clean()
		frappe.db.delete("DefaultValue", {"defkey": SEES})
		frappe.db.delete("DefaultValue", {"defkey": org_settings.CONFIRM_ROLE_KEY})
		for extra in ("hra2",):
			u = f"s010.089.{extra}@example.com"
			if frappe.db.exists("User", u):
				frappe.get_doc("User", u).remove_roles(ROLE)
		frappe.db.set_value("Employee", self.rpt, {"status": "Active", "relieving_date": None,
		                                           "reports_to": self.mgr}, update_modified=False)
		frappe.db.commit()
		super().tearDown()

	def _clean(self):
		frappe.db.delete("ToDo", {FIELD: ("is", "set")})
		# `_assign` is only ever written by Frappe's own ToDo code when a ToDo has
		# a reference, so a stale value here is left over from a run that broke
		# that rule on purpose (the break test). Start every test from empty.
		frappe.db.set_value("Employee", self.rpt, "_assign", None, update_modified=False)
		users = [self.mgr_user, self.hr_a_user, self.hr_b_user, self.skip_user]
		frappe.db.delete("Notification Log", {"for_user": ("in", users), "document_type": "ToDo"})
		frappe.db.commit()

	def _as(self, user):
		frappe.set_user(user)

	def _send(self, employee=None, day=None):
		return leaver_report.send_leaver_report(employee=employee or self.rpt,
		                                        last_working_day=day or nowdate())

	def _todos(self, employee=None):
		return frappe.get_all("ToDo", filters={FIELD: employee or self.rpt},
		                      fields=["name", "allocated_to", "assigned_by", "status", "date",
		                              "description", "reference_type", "reference_name"])

	def _as_admin_todos(self):
		user = frappe.session.user
		frappe.set_user("Administrator")
		try:
			return self._todos()
		finally:
			frappe.set_user(user)

	def _counts(self):
		return {t: frappe.db.count(t) for t in ("ToDo", "Comment", "DocShare", "Email Queue")}


class _Log:
	"""Reads the security log from its handler, not from a mock of `refuse`."""

	def __enter__(self):
		from hrms.alvoraa_hr_core.access import security_logger
		self.lines = []
		outer = self

		class H(logging.Handler):
			def emit(self, record):
				outer.lines.append(record.getMessage())

		self.h = H(level=logging.DEBUG)
		self.logger = security_logger()
		self.logger.addHandler(self.h)
		return self

	def __exit__(self, *a):
		self.logger.removeHandler(self.h)


class TestReport(_Base):
	def test_a_direct_manager_reports_and_only_todos_are_written(self):
		before = self._counts()
		emails = frappe.db.count("Email Queue")
		self._as(self.mgr_user)
		out = self._send(day=add_days(nowdate(), 3))
		frappe.set_user("Administrator")
		rows = self._todos()
		self.assertEqual([r.allocated_to for r in rows], [self.hr_a_user],
		                 "only the confirmer of the person's own company is told")
		r = rows[0]
		self.assertEqual((r.status, r.assigned_by, str(r.date)), ("Open", self.mgr_user, add_days(nowdate(), 3)))
		self.assertIn("Confirm that", r.description)
		self.assertFalse(r.reference_type or r.reference_name,
		                 "a reference would make Frappe write a Comment and `_assign` on the Employee")
		after = self._counts()
		self.assertEqual(after["ToDo"], before["ToDo"] + 1)
		for t in ("Comment", "DocShare", "Email Queue"):
			self.assertEqual(after[t], before[t], f"{t} must not change (AC-12, AC-26, decision 2)")
		self.assertFalse(frappe.db.get_value("Employee", self.rpt, "_assign"))
		self.assertEqual(frappe.db.count("Email Queue"), emails)
		emp = frappe.db.get_value("Employee", self.rpt, ["status", "relieving_date"], as_dict=True)
		self.assertEqual((emp.status, emp.relieving_date), ("Active", None))
		self.assertTrue(out["ok"])

	def test_the_name_is_escaped_and_nothing_personal_is_in_the_notice(self):
		frappe.db.set_value("Employee", self.rpt, "employee_name", "<b>x</b> Rpt", update_modified=False)
		try:
			self._as(self.mgr_user)
			self._send()
			frappe.set_user("Administrator")
			text = self._todos()[0].description
			self.assertNotIn("<b>x</b>", text)
			self.assertIn("&lt;b&gt;x&lt;/b&gt;", text)
			for secret in ("9876543210", "14 Test Lane", "Kamla", "9810012345", "private@"):
				self.assertNotIn(secret, text)
		finally:
			frappe.db.set_value("Employee", self.rpt, "employee_name", "S089Rpt S089", update_modified=False)

	def test_refusals_write_nothing_and_are_logged(self):
		left = _employee("S089Left", company=self.company_a, reports_to=self.mgr)
		frappe.db.set_value("Employee", left, {"status": "Left", "relieving_date": nowdate()})
		nobody = _employee("S089NoMgr", company=self.company_a)
		cases = (
			("skip-level", self.skip_user, self.rpt),
			("colleague", self.col_user, self.rpt),
			("self", self.mgr_user, self.mgr),
			("person with no manager", self.mgr_user, nobody),
			("left person", self.mgr_user, left),
			("no such person", self.mgr_user, "HR-EMP-NOPE-089"),
		)
		for label, user, person in cases:
			before = self._counts()
			self._as(user)
			with _Log() as log, self.assertRaises(frappe.PermissionError, msg=label):
				self._send(employee=person)
			frappe.set_user("Administrator")
			self.assertEqual(self._counts(), before, label)
			self.assertTrue(any("089-SEC-6" in ln for ln in log.lines), f"{label}: no security line")
			for ln in log.lines:
				for secret in ("9876543210", "14 Test Lane", "Kamla"):
					self.assertNotIn(secret, ln)
		# the allowed case beside them
		self._as(self.mgr_user)
		self.assertTrue(self._send()["ok"])

	def test_the_date_window(self):
		self._as(self.mgr_user)
		for bad, words in ((add_days(nowdate(), -32), "31 days ago"), (add_days(nowdate(), 61), "60 days ahead")):
			with self.assertRaises(frappe.PermissionError) as c:
				self._send(day=bad)
			self.assertIn(words, str(c.exception))
		self.assertEqual(len(self._as_admin_todos()), 0)
		self.assertTrue(self._send(day=add_days(nowdate(), -31))["ok"], "exactly 31 days ago is accepted")
		frappe.set_user("Administrator")
		self._clean()
		self._as(self.mgr_user)
		self.assertTrue(self._send(day=add_days(nowdate(), 60))["ok"], "exactly 60 days ahead is accepted")
		frappe.set_user("Administrator")
		self._clean()
		frappe.db.set_value("Employee", self.rpt, "date_of_joining", add_days(nowdate(), -5), update_modified=False)
		try:
			self._as(self.mgr_user)
			with self.assertRaises(frappe.PermissionError):
				self._send(day=add_days(nowdate(), -10))
		finally:
			frappe.db.set_value("Employee", self.rpt, "date_of_joining", "2025-01-01", update_modified=False)

	def test_a_second_report_is_refused_and_writes_nothing(self):
		self._as(self.mgr_user)
		self._send()
		before = self._counts()
		with self.assertRaises(frappe.PermissionError) as c:
			self._send()
		self.assertIn("already reported", str(c.exception))
		self.assertEqual(self._counts(), before)
		# a different manager, same person: the sentence names nobody
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.rpt, "reports_to", self.col, update_modified=False)
		self._as(self.col_user)
		with self.assertRaises(frappe.PermissionError) as c:
			self._send()
		self.assertIn("already has an open report", str(c.exception))
		self.assertNotIn(self.mgr_user, str(c.exception))

	def test_nobody_to_confirm_writes_nothing(self):
		frappe.db.set_default(org_settings.CONFIRM_ROLE_KEY, "S089 Empty Role")
		self._as(self.mgr_user)
		before = self._counts()
		with self.assertRaises(frappe.PermissionError) as c:
			self._send()
		self.assertIn("Nobody can confirm this yet", str(c.exception))
		self.assertEqual(self._counts(), before)

	def test_the_reporter_is_never_a_recipient(self):
		# the manager also holds the confirming role: still not told about their own report
		frappe.get_doc("User", self.mgr_user).add_roles(ROLE, "HR User")
		self._as(self.mgr_user)
		self._send()
		self.assertEqual([r.allocated_to for r in self._as_admin_todos()], [self.hr_a_user])

	def test_a_role_with_too_many_holders_is_refused_at_send_time(self):
		self._as(self.mgr_user)
		with patch.object(org_settings, "CONFIRMER_CAP", 0):
			with self.assertRaises(frappe.PermissionError):
				self._send()
		self.assertEqual(self._as_admin_todos(), [])

	def test_a_failed_insert_leaves_no_todo_for_anyone(self):
		# two recipients, the second insert fails
		hr_a2 = _login("hra2", (ROLE, "HR User", "Employee"))
		_employee("S089HrA2", company=self.company_a, user=hr_a2)
		real = frappe.get_doc
		calls = {"n": 0}

		def flaky(*a, **kw):
			doc = real(*a, **kw)
			if a and isinstance(a[0], dict) and a[0].get("doctype") == "ToDo":
				calls["n"] += 1
				if calls["n"] == 2:
					raise frappe.ValidationError("boom")
			return doc

		self._as(self.mgr_user)
		with patch.object(frappe, "get_doc", flaky):
			with self.assertRaises(Exception):
				self._send()
		self.assertEqual(calls["n"], 2, "the test must really have reached the second insert")
		self.assertEqual(self._as_admin_todos(), [])

	def test_the_open_state_is_one_query_whatever_the_number_of_reports(self):
		self._as(self.mgr_user)
		self._send()
		seen = []
		real = frappe.get_all

		def spy(doctype, *a, **kw):
			seen.append(doctype)
			return real(doctype, *a, **kw)

		with patch.object(frappe, "get_all", spy):
			few = leaver_report.open_reports_by([self.rpt])
			n_few = seen.count("ToDo")
			seen.clear()
			many = leaver_report.open_reports_by([self.rpt] + [f"X-{i}" for i in range(50)])
		self.assertEqual((n_few, seen.count("ToDo")), (1, 1))
		self.assertEqual(list(few), [self.rpt])
		self.assertEqual(list(many), [self.rpt])


class TestTwoCompanies(_Base):
	def test_only_the_confirmer_of_the_persons_company_is_told(self):
		self._as(self.mgr_user)
		self._send()
		got = {r.allocated_to for r in self._as_admin_todos()}
		self.assertEqual(got, {self.hr_a_user})
		self.assertNotIn(self.hr_b_user, got)
		# and the other company's confirmer sees nothing through the list API
		self._as(self.hr_b_user)
		self.assertEqual(frappe.get_list("ToDo", filters={FIELD: self.rpt}), [])
		self._as(self.hr_a_user)
		self.assertEqual(len(frappe.get_list("ToDo", filters={FIELD: self.rpt})), 1)


class TestGuard(_Base):
	"""SEC-9 and the forged insert, as the reporter's own session."""

	def setUp(self):
		super().setUp()
		self._as(self.mgr_user)
		self._send()
		self.todo = self._as_admin_todos()[0].name

	def test_the_reporter_cannot_edit_close_or_delete_it(self):
		self._as(self.mgr_user)
		for label, call in (
			("set_value status", lambda: frappe.client.set_value("ToDo", self.todo, "status", "Closed")),
			("set_value date", lambda: frappe.client.set_value("ToDo", self.todo, "date", add_days(nowdate(), 20))),
			("set_value marker", lambda: frappe.client.set_value("ToDo", self.todo, FIELD, "")),
			("save", lambda: _save(self.todo, status="Cancelled")),
			("delete", lambda: frappe.client.delete("ToDo", self.todo)),
		):
			with self.assertRaises(frappe.PermissionError, msg=label):
				call()
		frappe.set_user("Administrator")
		row = frappe.db.get_value("ToDo", self.todo, ["status", "date"], as_dict=True)
		self.assertEqual((row.status, str(row.date)), ("Open", nowdate()))

	def test_nobody_can_plant_a_marked_todo_by_hand(self):
		self._as(self.col_user)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({"doctype": "ToDo", "description": "fake", "allocated_to": self.hr_a_user,
			                "assigned_by": self.col_user, FIELD: self.mgr}).insert()
		# an ordinary ToDo is untouched by the guard
		frappe.get_doc({"doctype": "ToDo", "description": "an ordinary task",
		                "allocated_to": self.col_user}).insert()

	def test_a_confirmer_closes_it_and_the_reporter_is_told_once(self):
		self._as(self.hr_a_user)
		_save(self.todo, status="Closed")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("ToDo", self.todo, "status"), "Closed")
		bells = frappe.get_all("Notification Log", filters={"for_user": self.mgr_user, "document_type": "ToDo"},
		                       fields=["type", "subject"])
		self.assertEqual(len(bells), 1)
		self.assertEqual(bells[0].type, "Alert", "Alert is the type Frappe never emails")
		self.assertIn("closed without being confirmed", bells[0].subject)
		self.assertEqual(frappe.db.get_value("Employee", self.rpt, "status"), "Active")

	def test_the_hr_person_who_reported_can_still_save_left(self):
		"""The guard binds the reporter's ToDo edits, not the Employee save that
		closes the report. An HR person who is also the line manager reports, a
		different confirmer is told, and the reporter's own Left save closes it."""
		frappe.set_user("Administrator")
		hr2_user = _login("hra2", (ROLE, "HR User", "Employee"))
		_employee("S089HrA2", company=self.company_a, user=hr2_user)
		frappe.db.set_value("Employee", self.rpt, "reports_to", self.hr_a, update_modified=False)
		frappe.set_user("Administrator")
		self._clean()
		self._as(self.hr_a_user)
		self._send()
		frappe.set_user("Administrator")
		self.assertEqual({r.allocated_to for r in self._todos()}, {hr2_user})
		self._as(self.hr_a_user)
		emp = frappe.get_doc("Employee", self.rpt)
		emp.status, emp.relieving_date = "Left", nowdate()
		emp.save()
		frappe.set_user("Administrator")
		self.assertEqual({r.status for r in self._todos()}, {"Closed"})


def _save(name, **values):
	doc = frappe.get_doc("ToDo", name)
	doc.update(values)
	doc.save()


class TestEmployeeSave(_Base):
	def _report(self):
		self._as(self.mgr_user)
		self._send()
		frappe.set_user("Administrator")

	def test_left_closes_the_reports_and_tells_the_reporter(self):
		self._report()
		self._as(self.hr_a_user)
		emp = frappe.get_doc("Employee", self.rpt)
		emp.status, emp.relieving_date = "Left", add_days(nowdate(), 2)
		emp.save()
		frappe.set_user("Administrator")
		self.assertEqual({r.status for r in self._todos()}, {"Closed"})
		bells = frappe.get_all("Notification Log", filters={"for_user": self.mgr_user, "document_type": "ToDo"},
		                       fields=["subject", "type"])
		self.assertEqual(len(bells), 1)
		self.assertIn("Confirmed:", bells[0].subject)
		self.assertEqual(bells[0].type, "Alert")
		self.assertEqual(str(frappe.db.get_value("Employee", self.rpt, "relieving_date")), add_days(nowdate(), 2))

	def test_an_ordinary_save_costs_no_todo_query(self):
		self._report()
		seen = []
		real = frappe.get_all

		def spy(doctype, *a, **kw):
			seen.append(doctype)
			return real(doctype, *a, **kw)

		emp = frappe.get_doc("Employee", self.rpt)
		emp.designation = emp.designation
		emp.cell_number = "9876543210"
		with patch.object(frappe, "get_all", spy):
			emp.save()
		self.assertNotIn("ToDo", seen)
		self.assertEqual({r.status for r in self._todos()}, {"Open"}, "an Active save leaves the report open")

	def test_left_is_refused_while_active_people_report_to_them_and_the_report_stays_open(self):
		self._report()
		sub = _employee("S089Sub", company=self.company_a, reports_to=self.rpt)
		emp = frappe.get_doc("Employee", self.rpt)
		emp.status, emp.relieving_date = "Left", nowdate()
		with self.assertRaises(frappe.ValidationError):
			emp.save()
		frappe.db.rollback()
		self.assertEqual({r.status for r in self._todos()}, {"Open"})
		frappe.db.set_value("Employee", sub, "status", "Inactive")

	def test_deleting_the_employee_removes_the_report(self):
		person = _employee("S089Gone", company=self.company_a, reports_to=self.mgr)
		self._as(self.mgr_user)
		self._send(employee=person)
		frappe.set_user("Administrator")
		self.assertEqual(len(self._todos(person)), 1)
		frappe.delete_doc("Employee", person, force=True)
		self.assertEqual(self._todos(person), [])


class TestWhatAManagerSees(_Base):
	def _both(self, who, person=None):
		self._as(who)
		person = person or self.rpt
		return (hr_api.get_employee_scorecard(person), hr_api.get_employee_detail_for_manager(person))

	def _tick(self, fields):
		frappe.set_user("Administrator")
		org_settings.set_cover_setting(SEES, ",".join(fields))

	def test_nothing_personal_is_sent_by_default(self):
		for call in self._both(self.mgr_user):
			blob = json.dumps(call, default=str)
			for key in PERSONAL_KEYS:
				self.assertNotIn(f'"{key}"', blob, key)
			for secret in ("9876543210", "14 Test Lane", "private@"):
				self.assertNotIn(secret, blob)

	def test_a_ticked_field_appears_and_an_untick_hides_it_without_a_restart(self):
		self._tick(["cell_number"])
		for call in self._both(self.mgr_user):
			self.assertEqual(set(call["personal"]), {"cell_number"})
			self.assertNotIn('"personal_email"', json.dumps(call, default=str))
		self._tick([])
		for call in self._both(self.mgr_user):
			self.assertEqual(call["personal"], {})

	def test_the_emergency_contact_and_address_come_with_their_ticks(self):
		self._tick(["current_address", "person_to_be_contacted", "relation", "emergency_phone_number"])
		sc, _ = self._both(self.mgr_user)
		self.assertEqual(set(sc["personal"]), {"current_address", "person_to_be_contacted", "relation",
		                                        "emergency_phone_number"})
		self.assertEqual(sc["personal"]["relation"], "Mother")

	def test_who_gets_the_fields(self):
		self._tick(list(("cell_number", "current_address")))
		# allowed: the direct manager
		sc, _ = self._both(self.mgr_user)
		self.assertTrue(sc["personal"])
		# not allowed: skip-level and colleague are refused outright, and logged
		for who in (self.skip_user, self.col_user):
			self._as(who)
			with _Log() as log, self.assertRaises(frappe.PermissionError):
				hr_api.get_employee_scorecard(self.rpt)
			with self.assertRaises(frappe.PermissionError):
				hr_api.get_employee_detail_for_manager(self.rpt)
			self.assertTrue(any("089-SEC-5" in ln for ln in log.lines), "the old bare throw left no trace")
		# HR of the same company opens the page but receives none of the ticked fields (Q3)
		sc, det = self._both(self.hr_a_user)
		self.assertEqual((sc["personal"], det["personal"]), ({}, {}))
		# HR of another company is refused as before
		self._as(self.hr_b_user)
		with self.assertRaises(frappe.PermissionError):
			hr_api.get_employee_scorecard(self.rpt)

	def test_a_left_person_gives_no_personal_fields(self):
		self._tick(["cell_number"])
		frappe.db.set_value("Employee", self.rpt, {"status": "Left", "relieving_date": nowdate()},
		                    update_modified=False)
		sc, _ = self._both(self.mgr_user)
		self.assertEqual(sc["personal"], {})
		self.assertFalse(sc["can_report"])

	def test_can_report_is_true_only_for_an_active_direct_report_with_no_open_report(self):
		sc, _ = self._both(self.mgr_user)
		self.assertTrue(sc["can_report"])
		self._as(self.mgr_user)
		self._send()
		sc, _ = self._both(self.mgr_user)
		self.assertFalse(sc["can_report"])
		self.assertTrue(sc["open_report"])
		# the colleague's call is refused, so they cannot even ask
		self._as(self.col_user)
		with self.assertRaises(frappe.PermissionError):
			hr_api.get_employee_scorecard(self.rpt)

	def test_the_team_list_says_who_this_manager_reported(self):
		self._as(self.mgr_user)
		self._send()
		self.assertIn(self.rpt, hr_api.get_manager_dashboard()["reported"])
		self._as(self.skip_user)
		self.assertNotIn(self.rpt, hr_api.get_manager_dashboard()["reported"])

	def test_the_person_sees_one_line_and_a_colleague_sees_none(self):
		self._as(self.mgr_user)
		self._send(day=add_days(nowdate(), 4))
		self._as(self.rpt_user)
		mine = my_profile.get_my_profile()["leaver_report"]
		self.assertEqual(str(mine["last_day"]), add_days(nowdate(), 4))
		self.assertTrue(mine["by"])
		self.assertNotIn(self.hr_a_user, json.dumps(mine, default=str), "never the confirmers")
		self._as(self.col_user)
		self.assertIsNone(my_profile.get_my_profile()["leaver_report"])


class TestSettings(_Base):
	def test_fresh_defaults(self):
		frappe.db.delete("DefaultValue", {"defkey": org_settings.CONFIRM_ROLE_KEY})
		self.assertEqual(org_settings.confirm_role(), "HR Manager")
		self.assertEqual(people_fields.allowed(SEES, frappe.db.get_default(SEES)), ())
		self.assertEqual(set(people_fields.MANAGER_SEES_FIELDS),
		                 {"cell_number", "current_address", "person_to_be_contacted", "relation",
		                  "emergency_phone_number",
		                  # slice 100: tickable behind a warning
		                  "date_of_birth", "personal_email", "permanent_address"})

	def test_an_hr_manager_may_set_what_managers_see_but_not_the_leaver_role_and_both_leave_a_version_row(self):
		"""MOVED ON PURPOSE by D25 (7 Dec 2026). It used to say an HR Manager is refused on the
		manager-visibility key. The owner opened that key (and the Positions fields key) to HR Manager,
		so the pin now says: she may set it and the record carries her name; she is still refused the
		other access-granting key this slice owns (who confirms a leaver), and that refusal is logged."""
		self._as(self.hrm_user)
		org_settings.set_cover_setting(SEES, "cell_number")
		self.assertEqual(frappe.db.get_default(SEES), "cell_number")
		owner = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": SEES},
		                       fields=["owner"], order_by="creation desc", limit=1)[0].owner
		self.assertEqual(owner, self.hrm_user, "the record must carry the HR Manager's own login")
		with _Log() as log, self.assertRaises(frappe.PermissionError):
			org_settings.set_cover_setting(org_settings.CONFIRM_ROLE_KEY, "HR Manager")
		self.assertTrue(any("089-SEC-8" in ln for ln in log.lines), "the refusal is logged under the confirm-role rule")
		frappe.set_user("Administrator")
		before = frappe.db.count("Version", {"ref_doctype": "DefaultValue", "docname": SEES})
		org_settings.set_cover_setting(SEES, "")
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": "DefaultValue", "docname": SEES}), before + 1)

	def test_the_list_is_closed(self):
		for bad in ("marital_status", "company_email", "cell_number,bank_ac_no", "ctc"):
			with self.assertRaises(frappe.PermissionError, msg=bad):
				org_settings.set_cover_setting(SEES, bad)
		self.assertFalse(frappe.db.get_default(SEES))
		# a value written straight into DefaultValue produces nothing at the reader
		frappe.db.set_default(SEES, "bank_ac_no,cell_number")
		self.assertEqual(set(people_fields.allowed(SEES, frappe.db.get_default(SEES))), {"cell_number"})

	def test_the_confirming_role_is_checked(self):
		for role in ("Guest", "All", "Administrator", "Desk User", "Employee", "Employee Self Service",
		             "S089 Role Nobody Holds", ""):
			with self.assertRaises(frappe.PermissionError, msg=role):
				org_settings.set_cover_setting(org_settings.CONFIRM_ROLE_KEY, role)
		# a role held only by a disabled user
		frappe.get_doc({"doctype": "Role", "role_name": "S089 Disabled Only"}).insert(ignore_permissions=True) \
			if not frappe.db.exists("Role", "S089 Disabled Only") else None
		dis = _login("dis", ("S089 Disabled Only", "HR User"))
		frappe.db.set_value("User", dis, "enabled", 0)
		with self.assertRaises(frappe.PermissionError):
			org_settings.set_cover_setting(org_settings.CONFIRM_ROLE_KEY, "S089 Disabled Only")
		# a role whose holders cannot save Left
		self.assertTrue(frappe.db.exists("User", self.col_user))
		frappe.get_doc({"doctype": "Role", "role_name": "S089 No Writer"}).insert(ignore_permissions=True) \
			if not frappe.db.exists("Role", "S089 No Writer") else None
		_login("nowriter", ("S089 No Writer", "Employee"))
		with self.assertRaises(frappe.PermissionError):
			org_settings.set_cover_setting(org_settings.CONFIRM_ROLE_KEY, "S089 No Writer")
		# the allowed case, with its Version row
		org_settings.set_cover_setting(org_settings.CONFIRM_ROLE_KEY, ROLE)
		self.assertEqual(org_settings.confirm_role(), ROLE)
		with patch.object(org_settings, "CONFIRMER_CAP", 1):
			with self.assertRaises(frappe.PermissionError):
				org_settings.set_cover_setting(org_settings.CONFIRM_ROLE_KEY, ROLE)

	def test_the_card_payload_is_system_manager_only_and_carries_the_real_count(self):
		from alvoraa_portal import people_settings
		self._as(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			people_settings.get_people_settings()
		frappe.set_user("Administrator")
		d = people_settings.get_people_settings()
		self.assertEqual(d["manager_sees_fields"], [])
		self.assertEqual(d["leaver_confirm_role"], ROLE)
		self.assertGreaterEqual(d["manager_sees_people"], 1)
		self.assertEqual(d["leaver_confirm_holders"], len(org_settings.eligible_confirmers(ROLE)))
		self.assertGreaterEqual(d["leaver_confirm_holders"], 2)
		self.assertNotIn("Guest", d["leaver_confirm_roles"])


class TestPins(_Base):
	def test_the_three_todo_validate_handlers_all_still_run(self):
		"""Slice 089 pin. A bad merge that drops the guard, or either of the two
		side-record rules it sits beside, fails here."""
		hooks = frappe.get_hooks("doc_events")["ToDo"]
		validate = hooks["validate"]
		for h in ("alvoraa_portal.grooming.refuse_side_record",
		          "hrms.alvoraa_org_structure.plans.refuse_side_record",
		          "alvoraa_portal.leaver_report.guard_todo"):
			self.assertIn(h, validate)
		self.assertIn("alvoraa_portal.leaver_report.guard_todo", hooks["on_trash"])
		self.assertIn("alvoraa_portal.leaver_report.on_todo_update", hooks["on_update"])
		emp = frappe.get_hooks("doc_events")["Employee"]
		self.assertIn("alvoraa_portal.leaver_report.on_employee_update", emp["on_update"])
		self.assertIn("alvoraa_portal.leaver_report.on_employee_trash", emp["on_trash"])
		for event in ("after_migrate", "after_install"):
			self.assertIn("alvoraa_portal.leaver_report.after_migrate", frappe.get_hooks(event))

	def test_manager_editable_is_still_empty_and_the_writer_lists_agree(self):
		from alvoraa_portal import employee_field_rights as efr
		self.assertEqual(efr.MANAGER_EDITABLE, ())
		self.assertEqual(org_settings.LEAVER_WRITERS, efr.LEVEL_2_WRITERS)

	def test_the_custom_field_exists_once_and_is_indexed(self):
		self.assertEqual(frappe.db.count("Custom Field", {"dt": "ToDo", "fieldname": FIELD}), 1)
		self.assertTrue(leaver_report.after_migrate())
		self.assertEqual(frappe.db.count("Custom Field", {"dt": "ToDo", "fieldname": FIELD}), 1)
		self.assertTrue(frappe.db.get_value("Custom Field", f"ToDo-{FIELD}", "search_index"))

	def test_the_endpoint_is_post_only_and_rate_limited(self):
		fn = leaver_report.send_leaver_report
		self.assertEqual(getattr(fn, "__alvoraa_limit__", None)[1:3], ("user", 10)) \
			if hasattr(fn, "__alvoraa_limit__") else None
		self.assertIn(fn, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])


class TestARealRequest(_Base):
	"""SEC-12 and OPS-12 over real HTTP, through `frappe.app.application`.

	A direct Python call skips the CSRF check, the method check and the rate
	limit, which are exactly what these assert. The request tears down the
	connection this test holds, so the context is rebuilt afterwards.
	"""

	# Made fresh each run, so no password is written in the repository (the CI
	# secret scan flagged the fixed one on 22 Nov 2026).
	PASSWORD = "S089-" + __import__("secrets").token_hex(8)
	URL = "/api/method/alvoraa_portal.leaver_report.send_leaver_report"

	def _session(self):
		from werkzeug.test import Client

		from frappe.app import application
		from frappe.utils.password import update_password

		update_password(self.mgr_user, self.PASSWORD)
		# a member of staff who has chosen their own password (ALV-242 first-use lock)
		frappe.db.set_value("User", self.mgr_user, "last_password_reset_date", nowdate())
		frappe.cache.hdel("alvoraa_password_chosen", self.mgr_user)
		frappe.db.commit()
		self.site = frappe.local.site
		self.client = Client(application)
		r = self.client.post("/api/method/login", json={"usr": self.mgr_user, "pwd": self.PASSWORD},
		                     headers={"Host": self.site})
		self.assertEqual(r.status_code, 200, "the test login must work or nothing below means anything")
		import re
		# Frappe does not SAVE a minted token while `frappe.in_test` is set
		# (`sessions.generate_csrf_token`), so without this the session carries no
		# token, the check is skipped, and a "refused" assertion could never pass.
		# A real portal session has the token saved; this makes this one so.
		with patch.object(frappe, "in_test", False):
			page = self.client.get("/hrms-employee", headers={"Host": self.site}).get_data(as_text=True)
		found = re.search(r'frappe\.csrf_token\s*=\s*"([^"]+)"', page)
		self.assertTrue(found, "the portal page carries the session's token")
		self.token = found.group(1)

	def _post(self, token=None, employee=None, method="POST"):
		headers = {"Host": self.site}
		if token:
			headers["X-Frappe-CSRF-Token"] = token
		body = {"employee": employee or self.rpt, "last_working_day": nowdate()}
		if method == "GET":
			return self.client.get(self.URL, query_string=body, headers=headers)
		return self.client.post(self.URL, json=body, headers=headers)

	def _rebuild(self):
		site = self.site
		frappe.destroy()
		frappe.init(site=site)
		frappe.connect()
		frappe.set_user("Administrator")

	def test_without_the_token_nothing_is_written_and_with_it_the_report_works(self):
		self._session()
		try:
			no_token = self._post(token=None)
			wrong = self._post(token="not-the-token")
			self.assertEqual(no_token.status_code, 400, no_token.get_data(as_text=True)[:200])
			self.assertEqual(wrong.status_code, 400)
			self._rebuild()
			self.assertEqual(self._todos(), [], "a forged POST wrote something")
			ok = self._post(token=self.token)
			self.assertEqual(ok.status_code, 200, ok.get_data(as_text=True)[:300])
		finally:
			self._rebuild()
		self.assertEqual(len(self._todos()), 1)

	def test_a_get_is_refused(self):
		"""Break test 3: make the method GET-able and this fails."""
		self._session()
		try:
			r = self._post(token=self.token, method="GET")
			self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:200])
		finally:
			self._rebuild()
		self.assertEqual(self._todos(), [])

	def test_the_eleventh_report_in_an_hour_is_refused(self):
		self._session()
		try:
			codes = [self._post(token=self.token, employee="HR-EMP-NOPE-089").status_code for _ in range(10)]
			self.assertNotIn(200, codes)
			last = self._post(token=self.token, employee="HR-EMP-NOPE-089")
			self.assertIn("Too many tries", last.get_data(as_text=True))
		finally:
			self._rebuild()
			# the counter lives in Redis; leave nothing behind for the next run
			for k in frappe.cache.get_keys("rl:*send_leaver_report*"):
				frappe.cache.delete(k)


# ── fix round 2 (05-review M-1, M-2; 06-security-review F1, F2) ──────────────

class TestRoundTwo(_Base):

	def _rate_reset(self):
		for k in frappe.cache.get_keys("rl:*send_leaver_report*"):
			frappe.cache.delete(k)

	def tearDown(self):
		self._rate_reset()
		super().tearDown()

	# F1: the reporter cannot share the notice with one login or with everyone.
	def test_the_reporter_cannot_share_the_notice(self):
		self._as(self.mgr_user)
		self._send()
		todo = self._as_admin_todos()[0].name
		self._as(self.mgr_user)
		import frappe.share
		for label, kw in (("one login", {"user": self.col_user, "write": 1}),
		                  ("everyone", {"everyone": 1})):
			with self.assertRaises(frappe.PermissionError, msg=label):
				frappe.share.add("ToDo", todo, **kw)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("DocShare", {"share_doctype": "ToDo", "share_name": todo}), 0)
		# an ordinary ToDo can still be shared: the guard looks only at the marker
		plain = frappe.get_doc({"doctype": "ToDo", "description": "S089 plain task",
		                        "allocated_to": self.mgr_user}).insert(ignore_permissions=True)
		try:
			frappe.share.add("ToDo", plain.name, user=self.col_user)
			self.assertEqual(frappe.db.count("DocShare", {"share_doctype": "ToDo",
			                                               "share_name": plain.name}), 1)
		finally:
			frappe.db.delete("DocShare", {"share_doctype": "ToDo", "share_name": plain.name})
			frappe.delete_doc("ToDo", plain.name, force=True, ignore_permissions=True)
			frappe.db.commit()

	# F2: a confirmer whose branch scope does not cover the person is not told.
	def test_a_branch_limited_confirmer_from_another_branch_is_not_a_confirmer(self):
		branches = []
		for b in ("S089 Branch X", "S089 Branch Y"):
			if not frappe.db.exists("Branch", b):
				frappe.get_doc({"doctype": "Branch", "branch": b}).insert()
			branches.append(b)
		x, y = branches
		hra2_user = _login("hra2", (ROLE, "HR User", "Employee"))
		hra2 = _employee("S089HrA2", company=self.company_a, user=hra2_user)
		frappe.db.set_value("Employee", self.rpt, "branch", x, update_modified=False)
		perm = frappe.get_doc({"doctype": "User Permission", "user": self.hr_a_user,
		                       "allow": "Branch", "for_value": y}).insert(ignore_permissions=True)
		frappe.db.commit()
		try:
			self._as(self.mgr_user)
			self._send()
			got = {r.allocated_to for r in self._as_admin_todos()}
			self.assertEqual(got, {hra2_user}, "the other-branch HR must not be a confirmer")
			self._as(self.hr_a_user)
			self.assertEqual(frappe.get_list("ToDo", filters={FIELD: self.rpt}), [])
			self._as(hra2_user)
			self.assertEqual(len(frappe.get_list("ToDo", filters={FIELD: self.rpt})), 1)
		finally:
			frappe.set_user("Administrator")
			frappe.delete_doc("User Permission", perm.name, force=True, ignore_permissions=True)
			frappe.db.set_value("Employee", self.rpt, "branch", None, update_modified=False)
			frappe.get_doc("User", hra2_user).remove_roles(ROLE)
			frappe.db.commit()

	# M-1: the manager's portal bell lists the outcome line; nobody else's does.
	def test_the_portal_bell_lists_the_outcome_for_the_reporter_only(self):
		from alvoraa_portal import notices
		self._as(self.mgr_user)
		self._send()
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Employee", self.rpt)
		doc.status, doc.relieving_date = "Left", nowdate()
		doc.save()
		frappe.db.commit()
		self._as(self.mgr_user)
		feed = notices.notices_feed(see_all=1)
		lines = [i["text"] for i in feed["items"] if "Confirmed:" in i["text"]]
		self.assertEqual(len(lines), 1)
		self.assertNotIn("&lt;", lines[0])
		self.assertEqual(feed["unread"], 1)
		for who in (self.col_user, self.skip_user, self.hr_a_user, self.hr_b_user):
			self._as(who)
			self.assertEqual([i for i in notices.notices_feed(see_all=1)["items"]
			                  if "Confirmed:" in i["text"]], [], who)
		# and "mark all seen" clears it, like every other portal notice
		self._as(self.mgr_user)
		notices.mark_all_seen()
		self.assertEqual(notices.notices_feed()["unread"], 0)

	# r2-1: deleting the Employee leaves no outcome line in the reporter's bell.
	def test_deleting_the_employee_removes_the_outcome_line(self):
		person = _employee("S089Gone2", company=self.company_a, reports_to=self.mgr)
		self._as(self.mgr_user)
		self._send(employee=person)
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Employee", person)
		doc.status, doc.relieving_date = "Left", nowdate()
		doc.save()
		self.assertEqual(frappe.db.count("Notification Log", {"for_user": self.mgr_user, "document_type": "ToDo"}), 1)
		frappe.delete_doc("Employee", person, force=True)
		self.assertEqual(frappe.db.count("Notification Log", {"for_user": self.mgr_user, "document_type": "ToDo"}), 0)

	# r2-2: Desk's bell opens /app/todo/<document_name>, so that must be a real ToDo of the reporter's.
	def test_the_outcome_line_points_at_a_real_todo_the_reporter_can_open(self):
		self._as(self.mgr_user)
		self._send()
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Employee", self.rpt)
		doc.status, doc.relieving_date = "Left", nowdate()
		doc.save()
		name = frappe.db.get_value("Notification Log", {"for_user": self.mgr_user, "document_type": "ToDo"},
		                           "document_name")
		self.assertTrue(frappe.db.get_value("ToDo", name, FIELD), "it is a leaver ToDo, not an employee id")
		self._as(self.mgr_user)
		self.assertTrue(frappe.has_permission("ToDo", "read", doc=name))

	# r2-3: only a leaver outcome line is listed; a ToDo mention or share is not.
	def test_a_mention_or_share_about_a_todo_is_not_in_the_portal_bell(self):
		from alvoraa_portal import notices
		frappe.set_user("Administrator")
		todo = frappe.get_doc({"doctype": "ToDo", "description": "S089 plain task",
		                       "allocated_to": self.mgr_user}).insert(ignore_permissions=True)
		for kind in ("Mention", "Share", "Alert"):
			frappe.get_doc({"doctype": "Notification Log", "type": kind, "for_user": self.mgr_user,
			                "document_type": "ToDo", "document_name": todo.name,
			                "subject": f"S089 {kind} <strong>x</strong>"}).insert(ignore_permissions=True)
		self._as(self.mgr_user)
		feed = notices.notices_feed(see_all=1)
		self.assertEqual([i for i in feed["items"] if "S089" in i["text"]], [])
		self.assertEqual(feed["unread"], 0)

	# M-2: two requests that overlap: the second must find the first one's rows,
	# although it took its read snapshot before the first committed.
	def test_an_overlapping_second_report_is_refused(self):
		import threading
		site = frappe.local.site

		def first():
			frappe.init(site=site)
			frappe.connect()
			try:
				frappe.set_user(self.mgr_user)
				self._send()
				frappe.db.commit()
			finally:
				frappe.destroy()

		self._as(self.mgr_user)
		frappe.db.commit()
		# fix this connection's snapshot BEFORE the first request commits
		frappe.db.get_value("ToDo", {FIELD: self.rpt, "status": "Open"}, "name")
		t = threading.Thread(target=first)
		t.start()
		t.join(60)
		self.assertFalse(t.is_alive())
		with self.assertRaises(frappe.PermissionError):
			self._send()
		frappe.db.rollback()
		frappe.set_user("Administrator")
		self.assertEqual(len(self._todos()), 1, "exactly one report, one confirmer")

	# r3-1: "mark all seen" clears the leaver line but not a Desk Mention the page never showed.
	def test_mark_all_seen_leaves_a_todo_mention_unread(self):
		from alvoraa_portal import notices
		self._as(self.mgr_user)
		self._send()
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Employee", self.rpt)
		doc.status, doc.relieving_date = "Left", nowdate()
		doc.save()
		todo = frappe.get_doc({"doctype": "ToDo", "description": "S089 plain task",
		                       "allocated_to": self.mgr_user}).insert(ignore_permissions=True)
		mention = frappe.get_doc({"doctype": "Notification Log", "type": "Mention", "for_user": self.mgr_user,
		                          "document_type": "ToDo", "document_name": todo.name,
		                          "subject": "S089 Mention"}).insert(ignore_permissions=True)
		frappe.db.commit()
		self._as(self.mgr_user)
		notices.mark_all_seen()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Notification Log", mention.name, "read"), 0)
		line = frappe.db.get_value("Notification Log", {"for_user": self.mgr_user, "type": "Alert",
		                                                "document_type": "ToDo"}, "read")
		self.assertEqual(line, 1)
		frappe.db.delete("Notification Log", {"name": mention.name})
		frappe.delete_doc("ToDo", todo.name, force=True, ignore_permissions=True)
		frappe.db.commit()
