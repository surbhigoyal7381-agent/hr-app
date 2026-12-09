"""The employee's own profile lists only the document types she sends herself (9 Dec 2026).

Types HR, a store admin or a manager collect are not sent to her browser at all, and the
summary line is built from the rows she can see, not read from the stored field that counts
every row. HR's own view of the same person must still show every type.
"""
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
		self.addCleanup(self._clean)
		self._clean()

	def _clean(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Employee Document", {"parent": self.employee, "document_type": ["in", [MINE_TYPE, HR_TYPE]]})
		frappe.db.commit()

	def _row(self, doc_type, status="Pending"):
		frappe.get_doc({"doctype": "Employee Document", "parent": self.employee, "parenttype": "Employee",
		                "parentfield": "employee_documents", "document_type": doc_type, "status": status}
		               ).insert(ignore_permissions=True)

	def _as_employee(self):
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		frappe.set_user(own)
		try:
			return hr_api.get_my_documents()
		finally:
			frappe.set_user("Administrator")

	def _only_ours(self, out):
		return [r for r in out["rows"] if r["document_type"] in (MINE_TYPE, HR_TYPE)]

	def test_mine_only_a_mixed_checklist_shows_only_what_she_sends_and_the_summary_matches(self):
		self._row(MINE_TYPE, "Pending")
		self._row(HR_TYPE, "Pending")
		ed.refresh_summary(self.employee)          # the stored line now counts BOTH rows
		out = self._as_employee()
		self.assertEqual([r["document_type"] for r in self._only_ours(out)], [MINE_TYPE])
		self.assertTrue(all(r["collect_from"] == "Employee" for r in out["rows"]), out["rows"])
		stored = frappe.db.get_value("Employee", self.employee, "documents_summary")
		self.assertIn("pending", stored)           # control: the stored field is untouched, still counts all
		shown = sum(int(p.split()[0]) for p in out["summary"].split(" · ") if p)
		self.assertEqual(shown, len(out["rows"]), "the summary counts exactly the rows she is shown")
		self.assertNotEqual(out["summary"], stored, "a summary read from the stored field would count the hidden row")

	def test_mine_only_a_checklist_of_hr_types_gives_an_empty_list_and_an_empty_summary(self):
		self._row(HR_TYPE, "Received")
		ed.refresh_summary(self.employee)
		out = self._as_employee()
		self.assertEqual(out["rows"], [])
		self.assertEqual(out["summary"], "")
		self.assertNotIn(HR_TYPE, str(out))

	def test_mine_only_hr_still_sees_every_type_of_the_same_person(self):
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
