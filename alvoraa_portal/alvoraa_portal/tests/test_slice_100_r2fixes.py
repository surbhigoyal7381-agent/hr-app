"""Slice 100: the fixes for the test engineer's round-2 findings, with the cases the engineer's file could not run.

AC-50 (who a manager is), AC-105 and AC-119 (those two need the plan feature switched on, which the same checks
in test_slice_100_round2 do not do, so they are refused by the plan gate before reaching the code under test)
and PRIV-1 (a blank category counts as sensitive)."""
from unittest import mock

import frappe
from frappe.utils import cstr

from hrms.alvoraa_employee_documents import employee_documents as ed
import hrms.alvoraa_org_structure.settings as org
from alvoraa_portal import employee_documents_read as docs
from alvoraa_portal import people_settings
from alvoraa_portal.tests.fixtures_045 import own_employee, own_user
from alvoraa_portal.tests.test_slice_100_documents import TYPE, _Slice100


class TestWhoIsAManager(_Slice100):
	def test_slice100_ac50_a_left_manager_a_disabled_login_and_a_manager_with_only_a_left_report_do_not_count(self):
		"""M1 Active+login, 5 Active reports; M2 login DISABLED, 2; M3 Left, 3; M4 only report Left; M5 Active+login, 2.
		Spec 7.5: A = 2, R = 7 more than before."""
		def mk(tag, status="Active", enabled=1, reports=()):
			user = own_user(f"s100fx{tag}", ("Employee",))
			emp = own_employee(f"S100fx{tag}", user=user)
			# After the employee is saved: saving an Active Employee switches its login back on
			# (ERPNext update_user_status), so a disabled login set earlier is undone on a re-run.
			frappe.db.set_value("User", user, "enabled", enabled)
			frappe.db.set_value("Employee", emp, "status", status)
			made = []
			for i, st in enumerate(reports):
				r = own_employee(f"S100fx{tag}R{i}", reports_to=emp)
				frappe.db.set_value("Employee", r, "status", st)
				made.append(r)
			return [emp] + made

		made = []

		def clean():
			frappe.set_user("Administrator")
			for n in made:
				frappe.db.set_value("Employee", n, {"reports_to": None, "status": "Left"})
			frappe.db.commit()
		self.addCleanup(clean)
		for tag in ("M1", "M2", "M3", "M4", "M5"):     # none left over from an earlier run
			for e in frappe.get_all("Employee", filters={"first_name": ["like", f"S100fx{tag}%"]}, pluck="name"):
				frappe.db.set_value("Employee", e, {"reports_to": None, "status": "Left"})
		frappe.db.commit()
		before = org.manager_audience()
		for tag, kw in (("M1", dict(reports=("Active",) * 5)), ("M2", dict(enabled=0, reports=("Active",) * 2)),
		                ("M3", dict(status="Left", reports=("Active",) * 3)), ("M4", dict(reports=("Left",))),
		                ("M5", dict(reports=("Active",) * 2))):
			made += mk(tag, **kw)
		frappe.db.commit()
		after = org.manager_audience()
		self.assertEqual((after["managers"] - before["managers"], after["reports"] - before["reports"]), (2, 7))
		# the Managers dialog line reads the same function (AC-50), so the two screens cannot disagree
		self.assertEqual(org.manager_audience()["reports"], after["reports"])


class TestTheChaseAndTheOpenLineWithThePlanOn(_Slice100):
	def setUp(self):
		super().setUp()
		old = frappe.conf.get("features")
		frappe.conf.features = list(old or []) + ["employee_documents"]
		self.addCleanup(lambda: setattr(frappe.conf, "features", old))

	def test_slice100_ac105_the_chase_list_is_the_spec_s_seven_people(self):
		hr_type = "S100fx HR paper"
		for n, who in ((TYPE, "Employee"), (hr_type, "HR")):
			if not frappe.db.exists("Employee Document Type", n):
				frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": n, "category": "Identity",
				                "collect_from": who}).insert(ignore_permissions=True)
		spec = (("a", "Pending", TYPE, "Active", True), ("b", "Pending", hr_type, "Active", True),
		        ("c", "Pending", TYPE, "Left", True), ("d", "Pending", TYPE, "Active", False),
		        ("e", "Received", TYPE, "Active", True), ("f", "Verified", TYPE, "Active", True),
		        ("g", "Rejected", TYPE, "Active", True), ("h", "Expired", TYPE, "Active", True))
		users, rows = {}, {}
		for tag, status, dtype, emp_status, login in spec:
			user = own_user(f"s100fxc{tag}", ("Employee",)) if login else None
			emp = own_employee(f"S100fxC{tag}", user=user)
			frappe.db.set_value("Employee", emp, "status", emp_status)
			frappe.db.delete("Employee Document", {"parent": emp})
			row = frappe.get_doc({"doctype": "Employee Document", "parent": emp, "parenttype": "Employee",
			                      "parentfield": "employee_documents", "document_type": dtype, "status": status}
			                     ).insert(ignore_permissions=True)
			users[tag], rows[tag] = user, row.name
		was = frappe.db.get_default(ed.CHASE_KEY)
		self.addCleanup(lambda: frappe.db.set_default(ed.CHASE_KEY, was or "0"))
		frappe.db.set_default(ed.CHASE_KEY, "1")
		frappe.db.commit()
		with mock.patch("frappe.sendmail") as mail:
			ed.chase_documents()
		told = {r for c in mail.call_args_list for r in c.kwargs["recipients"]}
		chased = {t for t, n in rows.items() if frappe.db.get_value("Employee Document", n, "last_chased_on")}
		self.assertEqual(chased, {"a", "g", "h"})
		self.assertEqual({t for t, u in users.items() if u and u in told}, {"a", "g", "h"})

	def test_slice100_ac119_the_open_log_line_carries_the_row_and_the_employee_and_nothing_about_the_file(self):
		self._a_row("Pending")
		sub, _inv = self._invite_with_file()
		self._link(sub)
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		frappe.db.set_value("Employee Document", row, "document_number", "S100FXDOCNUM")
		frappe.db.commit()
		lines = []

		class _Cap:
			def info(self, m, *a, **k): lines.append(cstr(m))
			warning = error = debug = info

		frappe.set_user(self.hr)
		before = frappe.local.response
		frappe.local.response = frappe._dict()
		try:
			with mock.patch("frappe.logger", return_value=_Cap()):
				docs.open_employee_document(row=row)
		finally:
			frappe.local.response = before
			frappe.set_user("Administrator")
		line = " ".join(lines)
		self.assertIn(row, line)
		self.assertIn(self.employee, line)
		for forbidden in ("S100FXDOCNUM", TYPE, "/private/files", ".pdf", frappe.db.get_value("Employee", self.employee, "employee_name")):
			self.assertNotIn(forbidden, line)


class TestABlankCategoryIsSensitive(_Slice100):
	def test_slice100_priv1_a_type_with_no_category_is_listed_as_sensitive(self):
		"""The spec: a blank category counts as sensitive. (A new type cannot be saved blank: the Select
		starts on 'Identity', itself sensitive. This is for a row an import or a direct write left blank.)"""
		frappe.db.set_value("Employee Document Type", TYPE, "category", "")
		self.addCleanup(lambda: (frappe.db.set_value("Employee Document Type", TYPE, "category", "Identity"), frappe.db.commit()))
		frappe.set_user("Administrator")
		out = people_settings.get_document_type_choices()
		mine = next(t for t in out["types"] if t["name"] == TYPE)
		self.assertTrue(mine["sensitive"])
