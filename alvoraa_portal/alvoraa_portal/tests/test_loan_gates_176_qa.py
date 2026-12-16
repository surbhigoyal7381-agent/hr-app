"""Slice 176, independent test pass (13 Dec 2026): the gaps the engineer's own two modules left.

Each test names the obligation it proves. Made-up people only. Each was broken on purpose (the guard it names switched
off in-process) and seen to fail; the record is in docs/slices/176-loan-counsel-gates/04-test-report.md.
"""

import json
from unittest.mock import patch

import frappe
from werkzeug.datastructures import Headers
from frappe.utils import add_days, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_loan_gates_176 import PayGate, _SecurityLog
from alvoraa_portal.tests.test_loan_hold_176 import DT, PDF, HoldCase

PLANTED = "SAMPLEUTR123456"


class QaPayment(PayGate):
	def test_ac117_the_same_bank_reference_in_another_company_is_allowed(self):
		"""US-15: a reference is unique inside one company, not across companies."""
		first = self.accepted()
		self.pay(first, mode="Bank transfer", ref="ICIC0098761")
		# a borrower of company B, through the real send / approve / accept route
		frappe.set_user("Administrator")
		fx.policy(fx.COMPANY_B, **{al.P_REASONS: "Medical"})
		second = self.send(self.w.e3_user, amount=2000)["name"]
		self.approve(second, user=self.w.lb_user, accept=False)
		self.accept(second)
		self.assertEqual(frappe.db.get_value(DT, second, "company"), fx.COMPANY_B)
		frappe.set_user(self.w.hrb_user)
		out = al.record_payment(second, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="icic0098761")
		self.assertEqual(frappe.db.get_value(DT, second, al.PAY_REF), "ICIC0098761")
		self.assertTrue(out["deduction"])

	def test_priv3_refusals_leave_the_planted_reference_out_of_every_log(self):
		"""PRIV-3 / AC-103: a refused call, and a recorded one, leave no bank reference in the security log, the Error
		Log or the Notification Log."""
		name = self.accepted()
		errors = frappe.db.count("Error Log")
		with _SecurityLog() as log:
			for user in (self.w.e1_user, self.w.la_user, self.w.hrb_user, self.w.sm_user):   # borrower, approver, other HR, no HR role
				frappe.set_user(user)
				with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
					al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref=PLANTED)
			self.pay(name, mode="Bank transfer", ref=PLANTED)                                  # the one that goes through
		self.assertTrue(log.lines, "the wrong callers must have left lines, or this proves nothing")
		frappe.set_user("Administrator")
		self.assertFalse([l for l in log.lines if PLANTED in l])
		self.assertEqual(frappe.db.count("Error Log"), errors)
		for dt, field in (("Error Log", "error"), ("Notification Log", "subject"), ("Notification Log", "email_content")):
			self.assertFalse(frappe.get_all(dt, filters={field: ["like", "%" + PLANTED + "%"]}), dt)

	def test_sec11_a_changed_payment_record_leaves_a_version_row_naming_who(self):
		"""SEC-11: the history keeps who changed the record, and the old and the new value."""
		name = self.accepted()
		self.pay(name)
		with patch.object(frappe, "in_test", False):        # a test run skips Version rows unless asked (Document._save)
			self.pay(name, mode="Bank transfer", ref="UTR000222")
		frappe.set_user("Administrator")
		rows = frappe.get_all("Version", filters={"ref_doctype": DT, "docname": name}, fields=["owner", "data"], order_by="creation desc")
		self.assertTrue(rows, "no Version row was written")
		self.assertEqual(rows[0].owner, self.w.hr_user)
		self.assertIn("UTR000222", rows[0].data)

	def test_ac108_no_proof_field_is_in_a_list_view_filter_or_report(self):
		"""AC-108 / PRIV-1: the new fields are never a list column, a standard filter or a report column."""
		meta = frappe.get_meta(DT)
		for fieldname in (al.PAY_REF, al.RECEIPT_HELD, al.RECEIPT_ON, al.SLIP_ON, al.SLIP_HOW, al.SLIP_WITNESS, al.SLIP_FILE,
		                  al.SLIP_CONF_ON, al.PAID_ON, al.PAID_BY):
			f = meta.get_field(fieldname)
			self.assertTrue(f, fieldname)
			self.assertEqual((f.in_list_view, f.in_standard_filter, f.in_preview, f.in_global_search), (0, 0, 0, 0), fieldname)


class QaHold(HoldCase):
	def test_ac61_the_scan_reader_sends_no_store_and_names_the_file_in_the_access_log(self):
		"""AC-61 / SEC-6: the engineer's test only checks the header `if` the response has headers, and a test run has
		none, so the header was never proven. Here the headers exist."""
		name, _b = self.held()
		self.release(name)
		file = self.stored(name, al.SLIP_FILE)
		frappe.set_user(self.w.hr2_user)
		before = frappe.db.count("Access Log", {"reference_document": file})
		old = getattr(frappe.local, "response_headers", None)
		frappe.local.response_headers = Headers()
		try:
			al.open_slip_scan(name)
			self.assertEqual(frappe.local.response_headers.get("Cache-Control"), "no-store")
		finally:
			frappe.local.response_headers = old
		frappe.set_user("Administrator")
		rows = frappe.get_all("Access Log", filters={"reference_document": file}, fields=["export_from", "file_type"])
		self.assertEqual(len(rows), before + 1)
		self.assertEqual(rows[-1].export_from, "File")

	def test_ac64_the_borrower_cannot_find_the_scan_in_the_history_of_their_own_request(self):
		"""AC-64: Version rows are readable with the request. They may name the witness; they must never hold the
		scan's URL or the name it was saved under."""
		name, _b = self.held()
		with patch.object(frappe, "in_test", False):
			self.release(name, how="Thumbprint", witness="SAMPLE WITNESS")
		file = frappe.db.get_value(DT, name, al.SLIP_FILE)
		url, fname = frappe.db.get_value("File", file, ["file_url", "file_name"])
		frappe.set_user(self.w.e1_user)
		blob = json.dumps(frappe.get_all("Version", filters={"ref_doctype": DT, "docname": name}, fields=["data"]), default=str)
		blob += json.dumps(frappe.get_all("Comment", filters={"reference_doctype": DT, "reference_name": name}, fields=["content"]), default=str)
		self.assertIn(al.SLIP_ON, blob, "no Version row of the release was read, so this proves nothing")
		self.assertNotIn(url, blob)
		self.assertNotIn(fname, blob)

	def test_ac38_a_real_salary_slip_has_no_loan_emi_for_a_held_loan_and_has_one_after_the_release(self):
		"""AC-38: the engineer proved this with `loan_amount` only. Slice 174's real-slip test cannot run on this site
		(a Fiscal Year clash in its own fixture), so here is a real Salary Slip, made the way payroll makes it."""
		name, _b = self.held(emp=self.w.pool[0])
		emp, comp = self.w.pool[0], self.w.a
		month = al.first_open_month(emp)
		start, end = month, get_last_day(month)
		made = []

		def cleanup():
			frappe.set_user("Administrator")
			for dt, n in reversed(made):
				frappe.db.delete(dt, {"name": n})
			for left in frappe.get_all("Salary Slip", filters={"employee": emp, "start_date": start}, pluck="name"):
				frappe.db.delete("Salary Detail", {"parent": left})
				frappe.db.delete("Salary Slip", {"name": left})
			frappe.db.commit()

		self.addCleanup(cleanup)
		frappe.set_user("Administrator")
		if not frappe.db.sql("select name from `tabFiscal Year` where %s between year_start_date and year_end_date "
		                     "and %s between year_start_date and year_end_date", (start, end)):
			fy = frappe.get_doc({"doctype": "Fiscal Year", "year": "T176-FY", "year_start_date": start, "year_end_date": add_days(start, 364)})
			fy.insert(ignore_permissions=True)
			made.append(("Fiscal Year", fy.name))
		hl = frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": "T176 no holidays", "from_date": add_days(start, -400),
		                     "to_date": add_days(start, 400)}).insert(ignore_permissions=True)
		made.append(("Holiday List", hl.name))
		hla = frappe.get_doc({"doctype": "Holiday List Assignment", "applicable_for": "Company", "assigned_to": comp,
		                      "holiday_list": hl.name, "from_date": add_days(start, -400)}).insert(ignore_permissions=True)
		hla.submit() if hla.meta.is_submittable else None
		made.append(("Holiday List Assignment", hla.name))
		fx.pay(emp, comp, from_date=str(get_first_day(nowdate())))
		frappe.db.commit()

		def slip(n):
			s = frappe.get_doc({"doctype": "Salary Slip", "employee": emp, "company": comp, "start_date": start, "end_date": end,
			                    "posting_date": start, "salary_structure": fx.STRUCTURE_A, "payroll_frequency": "Monthly"})
			s.insert(ignore_permissions=True)
			return s

		before = slip(1)
		self.assertEqual([d for d in before.deductions if d.salary_component == "Loan EMI"], [], "a held loan reached a real slip")
		frappe.db.delete("Salary Detail", {"parent": before.name})
		frappe.db.delete("Salary Slip", {"name": before.name})
		self.release(name)
		after = slip(2)
		got = [d.amount for d in after.deductions if d.salary_component == "Loan EMI"]
		self.assertEqual(got, [3000], "the control: after the release the same loan does reach the slip")
		frappe.db.delete("Salary Detail", {"parent": after.name})
		frappe.db.delete("Salary Slip", {"name": after.name})
