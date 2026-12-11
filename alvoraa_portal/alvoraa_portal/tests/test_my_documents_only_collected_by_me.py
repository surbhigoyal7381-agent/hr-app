"""The employee's own profile hides the "waiting for HR" rows (9 Dec 2026).

A row of a type HR, a store admin or a manager collects is hidden from her while it has no
file. A row with a file stays, so she can still open her own copy. A row of a type she sends
herself always shows. The summary line counts only the documents she sends herself. HR's own
view of the same person must still show every type.
"""
import base64
from unittest.mock import patch

import frappe

from alvoraa_portal import employee_documents_read as edr
from alvoraa_portal import hr_api
from alvoraa_portal.tests.test_slice_100_documents import _Slice100
from hrms.alvoraa_employee_documents import employee_documents as ed

MINE_TYPE = "S100OnlyMineSendType"
HR_TYPE = "S100OnlyMineHrType"


class TestMyDocumentsOnlyCollectedByMe(_Slice100):
	def setUp(self):
		super().setUp()
		for name, who in ((MINE_TYPE, "Employee"), (HR_TYPE, "HR")):
			if not frappe.db.exists("Employee Document Type", name):
				frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": name,
				                "category": "Identity", "collect_from": who}).insert(ignore_permissions=True)
		# Registered first, so it runs last: the two types go, so no later Employee in this run
		# gains two extra Pending rows. Creating a type commits, so the delete must commit too.
		self.addCleanup(self._drop_types)
		self.addCleanup(self._clean)
		self._clean()

	def _clean(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Employee Document", {"parent": self.employee, "document_type": ["in", [MINE_TYPE, HR_TYPE]]})
		frappe.db.commit()

	def _drop_types(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Employee Document", {"document_type": ["in", [MINE_TYPE, HR_TYPE]]})
		frappe.db.delete("Employee Document Type", {"name": ["in", [MINE_TYPE, HR_TYPE]]})
		ed.refresh_summary(self.employee)
		frappe.db.commit()

	def _row(self, doc_type, status="Pending", attachment=None):
		frappe.get_doc({"doctype": "Employee Document", "parent": self.employee, "parenttype": "Employee",
		                "parentfield": "employee_documents", "document_type": doc_type, "status": status,
		                "attachment": attachment}).insert(ignore_permissions=True)

	def _as_employee(self):
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		frappe.set_user(own)
		try:
			return hr_api.get_my_documents()
		finally:
			frappe.set_user("Administrator")

	def _only_ours(self, out):
		return [r for r in out["rows"] if r["document_type"] in (MINE_TYPE, HR_TYPE)]

	def _counted(self, summary):
		return sum(int(p.split()[0]) for p in summary.split(" · ") if p)

	def test_mine_only_hr_row_without_a_file_is_hidden_and_not_counted(self):
		self._row(MINE_TYPE, "Pending")
		self._row(HR_TYPE, "Pending")
		ed.refresh_summary(self.employee)          # the stored line now counts BOTH rows
		out = self._as_employee()
		self.assertEqual([r["document_type"] for r in self._only_ours(out)], [MINE_TYPE])
		stored = frappe.db.get_value("Employee", self.employee, "documents_summary")
		self.assertIn("pending", stored)           # control: the stored field is untouched, still counts all
		self.assertEqual(self._counted(out["summary"]), len([r for r in out["rows"] if r["collect_from"] == "Employee"]))
		self.assertNotEqual(out["summary"], stored, "a summary read from the stored field would count the hidden row")

	def test_mine_only_hr_row_with_a_file_stays_so_she_can_open_it_but_is_not_counted(self):
		self._row(MINE_TYPE, "Pending")
		self._row(HR_TYPE, "Verified", attachment="/private/files/x.pdf")
		out = self._as_employee()
		ours = {r["document_type"]: r for r in self._only_ours(out)}
		self.assertEqual(set(ours), {MINE_TYPE, HR_TYPE})
		self.assertEqual(ours[HR_TYPE]["has_file"], 1, "the View button needs has_file")
		self.assertEqual(ours[HR_TYPE]["can_upload"], 0)
		# The number is her to-do count: the Verified HR row is not in it.
		self.assertEqual(self._counted(out["summary"]), len([r for r in out["rows"] if r["collect_from"] == "Employee"]))

	def test_mine_only_a_checklist_of_hr_rows_without_files_shows_none_of_them(self):
		self._row(HR_TYPE, "Received")
		ed.refresh_summary(self.employee)
		out = self._as_employee()
		self.assertEqual(self._only_ours(out), [])
		self.assertNotIn(HR_TYPE, str(out))
		self.assertEqual(self._counted(out["summary"]), len(out["rows"]), "every row left is hers, so all are counted")

	def test_mine_only_upload_rule_is_unchanged(self):
		"""Every row she can act on is shown, and every row shown agrees with employee_can_act."""
		self._row(MINE_TYPE, "Rejected")
		self._row(HR_TYPE, "Pending")
		self._row(HR_TYPE, "Verified", attachment="/private/files/x.pdf")
		out = self._as_employee()
		shown = {r["name"]: r for r in out["rows"]}
		emp_status = frappe.db.get_value("Employee", self.employee, "status")
		for r in frappe.get_all("Employee Document", filters={"parent": self.employee, "parenttype": "Employee"},
		                        fields=["name", "document_type", "status"]):
			who = frappe.db.get_value("Employee Document Type", r.document_type, "collect_from")
			may = ed.employee_can_act(emp_status, r.status, who)
			if may:
				self.assertIn(r.name, shown, "nothing she can upload is hidden")
			if r.name in shown:
				self.assertEqual(shown[r.name]["can_upload"], int(may))
		# And the newly shown HR row is refused by the sending door itself.
		hr_row = next(n for n, v in shown.items() if v["document_type"] == HR_TYPE)
		pdf = base64.b64encode(b"%PDF-1.4 x").decode()
		frappe.set_user(frappe.db.get_value("Employee", self.employee, "user_id"))
		try:
			with self.assertRaises(frappe.PermissionError):
				hr_api.send_my_document(row=hr_row, file=pdf)
		finally:
			frappe.set_user("Administrator")

	def test_mine_only_hr_still_sees_every_type_of_the_same_person(self):
		"""A guard, not evidence for this change: nothing here touches employee_documents_read."""
		self._row(MINE_TYPE, "Pending")
		self._row(HR_TYPE, "Received")
		frappe.db.set_value("Employee Document", {"parent": self.employee, "document_type": HR_TYPE}, "attachment",
		                    "/private/files/x.pdf")
		frappe.set_user(self.hr)
		try:
			with patch("alvoraa_portal.subscription.has_feature", return_value=True):
				seen = {d["document_type"] for d in edr.get_employee_documents(self.employee)["documents"]}
		finally:
			frappe.set_user("Administrator")
		self.assertIn(HR_TYPE, seen, "HR's view lists the type the employee no longer sees")
