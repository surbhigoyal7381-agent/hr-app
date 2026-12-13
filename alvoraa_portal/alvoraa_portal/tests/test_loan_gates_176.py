"""Slice 176: no deduction before the payment is on record, and an old loan with no signed sheet is on hold until a
signed slip is confirmed (counsel, 13 Dec 2026).

In process, as each person (frappe.set_user). Made-up people only (the fixtures of slice 095). The break-test for each
guard is listed in docs/slices/176-loan-counsel-gates/04-test-evidence.md; a guard here was written to fail with the guard
removed. `PayGate` is about advances and loans; the old-loan hold is in `test_loan_hold_176.py`.
"""

import logging
import threading
from datetime import timedelta

import frappe
from frappe.utils import add_months, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal import hr_api
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_payout_175 import DT, PayoutCase


class _SecurityLog:
	"""The security log, read from its real handler (not from a mock of `refuse`)."""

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


class PayGate(PayoutCase):
	def accepted(self, kind="Advance", amount=5000):
		"""An approved request the borrower accepted. Nothing is deducted by that."""
		if kind == "Loan":
			name = self.loan()
		else:
			name = self.send(self.w.e1_user, amount=amount)["name"]
			self.approve(name, accept=True)
		frappe.set_user("Administrator")
		return name

	def paid(self, name, **kw):
		return self.pay(name, **kw)

	def jan(self):
		return add_months(get_first_day(nowdate()), 1)

	def n_additional(self, name=None):
		return len(self.additional())


class TestNothingBeforeThePayment(PayGate):
	def test_ac1_accepting_an_advance_deducts_nothing(self):
		name = self.accepted()
		self.assertEqual(self.additional(), [])
		self.assertEqual(self.stored(name, al.DEDUCTION), None)
		self.assertEqual(self.row(self.w.e1_user, name)["payout_state"], "waiting_payment")

	def test_ac2_accepting_a_loan_deducts_nothing_even_with_no_documents_named(self):
		fx.dtc_policy(**{al.P_DOCS: "", al.P_PER_MONTH: 0})
		name = self.accepted("Loan")
		self.assertEqual(self.additional(), [])
		self.assertEqual(self.stored(name, al.DEDUCTION), None)

	def test_ac3_documents_received_writes_the_tick_and_nothing_else(self):
		name = self.accepted("Loan")
		self.as_hr()
		out = al.set_documents(name, received=1)
		self.assertEqual((out["received"], out["returned"]), (1, 0))
		self.assertNotIn("deduction", out)
		self.assertEqual(self.additional(), [])
		self.assertEqual(self.stored(name, al.DEDUCTION), None)
		self.assertEqual(self.stored(name, al.DOCS), 1)

	def test_ac4_create_deduction_with_no_payment_on_record_is_refused_and_makes_nothing(self):
		"""BREAK-TEST (SEC-1): take the payment test out of `_start_deduction` and this fails."""
		name = self.accepted()
		self.as_hr()
		msg = self.refused(lambda: al.create_deduction(name), "Record the payment first")
		self.assertIn("Nothing was saved.", msg)
		self.assertEqual(self.additional(), [])

	def test_ac4b_a_loan_with_documents_but_no_payment_is_refused_too(self):
		name = self.accepted("Loan")
		self.docs = al.set_documents
		self.as_hr()
		al.set_documents(name, received=1)
		self.refused(lambda: al.create_deduction(name), "Record the payment first")
		self.assertEqual(self.additional(), [])

	def test_ac5_a_draft_payment_entry_is_not_a_payment_and_a_submitted_one_is(self):
		name = self.accepted()
		self.payment_entry(name, 0)
		self.as_hr()
		self.refused(lambda: al.create_deduction(name), "Record the payment first")
		frappe.db.set_value("Payment Entry", "A175-PE-1", "docstatus", 1, update_modified=False)
		out = al.create_deduction(name)
		self.assertEqual(self.additional()[0].name, out["deduction"])

	def test_ac4c_the_gate_holds_even_when_the_request_carries_half_a_record(self):
		"""Paid on and Cash with no tick is not a payment: written straight in, it still does not open the gate."""
		name = self.accepted()
		frappe.db.set_value(DT, name, {al.PAID_ON: nowdate(), al.PAID_BY: "Cash"}, update_modified=False)
		self.as_hr()
		self.refused(lambda: al.create_deduction(name), "Record the payment first")
		self.assertEqual(self.additional(), [])

	def test_ac8_the_security_ceiling_for_ignore_permissions_in_advance_loans_is_three(self):
		"""The elevated insert at accept is gone, so the file holds one fewer (4 down to 3)."""
		import ast
		import os
		import re

		with open(os.path.join(os.path.dirname(al.__file__), "advance_loans.py"), encoding="utf-8-sig") as f:
			tree = ast.parse(f.read())
		for node in ast.walk(tree):
			if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
				first = node.body[0] if node.body else None
				if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
					first.value.value = ""
		self.assertEqual(len(re.findall(r"ignore_permissions", ast.unparse(tree))), 3)


class TestRecordPayment(PayGate):
	def test_ac9_a_bank_payment_with_no_reference_is_refused_and_nothing_is_saved(self):
		name = self.accepted()
		self.as_hr()
		before = self.stored(name, "modified")
		msg = self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer"), "Enter the bank reference (UTR)")
		self.assertIn("A bank payment cannot be recorded without it.", msg)
		self.assertEqual((self.stored(name, "modified"), self.additional()), (before, []))

	def test_ac10_ac11_cash_needs_the_tick_and_the_receipt_date(self):
		name = self.accepted()
		self.as_hr()
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash"), "Tick that you hold the signed cash receipt")
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash", receipt_held=1), "Enter the date on the signed cash receipt")
		self.assertEqual(self.additional(), [])

	def test_ac12_the_date_rules_and_the_mode(self):
		name = self.accepted()
		self.as_hr()
		self.refused(lambda: al.record_payment(name, paid_by="Cash"), "Choose the date you paid")
		self.refused(lambda: al.record_payment(name, paid_on=str(add_months(nowdate(), 1)), paid_by="Cash", receipt_held=1,
		                                       receipt_on=nowdate()), "The date cannot be in the future")
		yesterday = str(getdate(nowdate()).replace(day=1) - timedelta(days=1))
		self.refused(lambda: al.record_payment(name, paid_on=yesterday, paid_by="Cash", receipt_held=1, receipt_on=nowdate()),
		             "The date cannot be before")
		self.refused(lambda: al.record_payment(name, paid_on=nowdate()), "Choose Cash or Bank transfer")
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash", receipt_held=1,
		                                       receipt_on=str(add_months(nowdate(), 1))), "The date cannot be in the future")
		self.assertEqual(self.additional(), [])

	def test_ac13_a_loan_payment_cannot_be_dated_before_the_documents_came(self):
		name = self.accepted("Loan")
		self.as_hr()
		al.set_documents(name, received=1)
		frappe.db.set_value(DT, name, al.DOCS_ON, nowdate(), update_modified=False)
		yesterday = str(getdate(nowdate()) - timedelta(days=1))
		self.refused(lambda: al.record_payment(name, paid_on=yesterday, paid_by="Bank transfer", bank_ref="ICIC0098761"),
		             "when the documents were received")

	def test_ac14_the_bank_reference_is_checked_and_stored_in_capitals(self):
		name = self.accepted()
		self.as_hr()
		for bad in ("<b>x</b>", "12 34", "AB12", "A" * 31, "ICIC00987१२"):
			self.refused(lambda bad=bad: al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref=bad),
			             "only letters and digits, 6 to 30")
		self.assertEqual(self.additional(), [])
		al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref=" icic0098761 ")
		self.assertEqual(self.stored(name, al.PAY_REF), "ICIC0098761")

	def test_ac15_ac25_one_save_stores_the_proof_and_makes_the_deduction_next_month(self):
		name = self.accepted()
		out = self.pay(name, mode="Bank transfer")
		st = self.stored(name, al.PAID_ON, al.PAID_BY, al.PAY_REF, al.DEDUCTION)
		self.assertEqual((str(st[al.PAID_ON]), st[al.PAID_BY], st[al.PAY_REF]), (nowdate(), "Bank transfer", "ICIC0098761"))
		(row,) = self.additional()
		self.assertEqual((row.salary_component, row.amount, str(row.payroll_date), row.name),
		                 ("Advance Recovery", 5000, str(self.jan()), st[al.DEDUCTION]))
		self.assertEqual(out["first_month"], str(self.jan()))
		self.assertNotIn("needs_confirm", out)

	def test_ac16_cash_keeps_the_receipt_and_no_reference(self):
		name = self.accepted()
		self.pay(name)
		st = self.stored(name, al.RECEIPT_HELD, al.RECEIPT_ON, al.PAY_REF)
		self.assertEqual((st[al.RECEIPT_HELD], str(st[al.RECEIPT_ON]), st[al.PAY_REF]), (1, nowdate(), None))

	def test_ac25_a_loan_starts_next_month_and_runs_its_months(self):
		name = self.accepted("Loan")
		self.as_hr()
		al.set_documents(name, received=1)
		self.pay(name)
		(row,) = self.additional()
		self.assertEqual((row.salary_component, row.amount, row.is_recurring), ("Loan EMI", 5300, 1))
		self.assertEqual((getdate(row.from_date), getdate(row.to_date)), (self.jan(), get_last_day(add_months(self.jan(), 5))))

	def test_ac26_ac27_a_closed_month_is_skipped_and_nobody_can_choose_otherwise(self):
		name = self.accepted()
		self.slip(self.jan(), name="A175-SLIP-1")
		self.slip(add_months(self.jan(), 1), name="A175-SLIP-2")
		self.pay(name)
		self.assertEqual(str(self.additional()[0].payroll_date), str(add_months(self.jan(), 2)))

	def test_ac28_a_slip_for_this_month_does_not_move_the_start(self):
		name = self.accepted()
		self.slip(get_first_day(nowdate()), name="A175-SLIP-1")
		self.pay(name)
		self.assertEqual(str(self.additional()[0].payroll_date), str(self.jan()))

	def test_a_draft_a_cancelled_and_another_persons_slip_do_not_move_the_start(self):
		"""Review m6. BREAK-TEST: drop `docstatus == 1` or the employee filter from `first_open_month` and this fails."""
		name = self.accepted()
		draft = self.slip(self.jan(), name="A175-SLIP-D")
		frappe.db.set_value("Salary Slip", draft, "docstatus", 0, update_modified=False)
		cancelled = self.slip(self.jan(), name="A175-SLIP-C")
		frappe.db.set_value("Salary Slip", cancelled, "docstatus", 2, update_modified=False)
		self.slip(self.jan(), name="A175-SLIP-O", employee=self.w.e2)
		self.pay(name)
		self.assertEqual(str(self.additional()[0].payroll_date), str(self.jan()))

	def test_ac19_the_old_arguments_are_gone(self):
		import inspect

		self.assertEqual(list(inspect.signature(al.create_deduction).parameters), ["name"])
		self.assertNotIn("confirmed", inspect.signature(al.set_documents).parameters)
		self.assertNotIn("confirmed", inspect.signature(hr_api.create_advance_deduction).parameters)
		self.assertNotIn("salary_month", inspect.signature(hr_api.create_advance_deduction).parameters)
		self.assertNotIn("confirmed", inspect.signature(hr_api.set_advance_documents).parameters)

	def test_ac20_one_transaction_a_failure_after_the_deduction_leaves_no_proof(self):
		from unittest.mock import patch

		name = self.accepted()
		self.as_hr()
		frappe.db.commit()
		with patch.object(al, "_write", side_effect=RuntimeError("forced")):
			with self.assertRaises(RuntimeError):
				al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="ICIC0098761")
		frappe.db.rollback()
		self.assertEqual(self.stored(name, al.PAID_ON), None)
		self.assertEqual(self.stored(name, al.PAY_REF), None)
		self.assertEqual(self.additional(), [])

	def test_ac21_a_second_identical_call_makes_no_second_deduction(self):
		name = self.accepted()
		self.pay(name)
		self.pay(name)
		self.assertEqual(len(self.additional()), 1)

	def test_ac22_a_live_payment_entry_still_stops_record_payment(self):
		name = self.accepted()
		self.payment_entry(name, 1)
		self.as_hr()
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash", receipt_held=1, receipt_on=nowdate()),
		             "A payment already exists")
		self.assertEqual(self.additional(), [])

	def test_ac23_only_hr_of_the_company_who_is_not_the_borrower_may_record(self):
		name = self.accepted()
		callers = (self.w.e1_user, self.w.la_user, self.w.hrb_user, self.w.sm_user, self.w.e2_user, "Guest")
		with _SecurityLog() as log:
			for user in callers:
				frappe.set_user(user)
				self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash", receipt_held=1, receipt_on=nowdate()),
				             exc=(frappe.PermissionError, frappe.ValidationError))
		self.assertGreaterEqual(len(log.lines), 3, "a refusal leaves a line in the security log")
		self.assertEqual((self.additional(), self.stored(name, al.PAID_ON)), ([], None))

	def test_ac23b_hr_cannot_record_on_their_own_request(self):
		frappe.set_user(self.w.hr_user)
		name = al.send_request("Advance", "Medical", 3000)["name"]
		self.approve(name)
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash", receipt_held=1, receipt_on=nowdate()),
		             "own request", frappe.PermissionError)

	def test_ac24_the_wrappers_are_post_only(self):
		for fn in (hr_api.record_advance_payment, hr_api.create_advance_deduction, hr_api.set_advance_documents,
		           hr_api.release_advance_hold, hr_api.open_advance_slip):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"], fn.__name__)

	def test_ac99_a_leaver_cannot_be_recorded_and_nothing_is_deducted(self):
		name = self.accepted()
		frappe.db.set_value("Employee", self.w.e1, "status", "Left")
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, "status", "Active")
		self.as_hr()
		msg = self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash", receipt_held=1, receipt_on=nowdate()),
		                   "no longer active")
		self.assertIn("Full and Final settlement", msg)
		self.assertEqual(self.additional(), [])

	def test_ac106_company_comes_from_the_request_not_the_employee(self):
		name = self.accepted()
		frappe.db.set_value("Employee", self.w.e1, "company", self.w.b, update_modified=False)
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, "company", self.w.a, update_modified=False)
		self.pay(name)         # HR of the request's company A can still record (AC-107)
		self.assertEqual(len(self.additional()), 1)
		frappe.set_user(self.w.hrb_user)
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Cash", receipt_held=1, receipt_on=nowdate()),
		             exc=frappe.PermissionError)

	def test_ac117_a_bank_reference_already_used_in_the_company_is_refused(self):
		first = self.accepted()
		self.pay(first, mode="Bank transfer", ref="ICIC0098761")
		frappe.set_user("Administrator")
		second = self.send(self.w.e2_user, amount=2000)["name"]
		self.approve(second, accept=True)
		self.as_hr()
		msg = self.refused(lambda: al.record_payment(second, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="icic0098761"),
		                   "already recorded on another request of this company")
		self.assertNotIn(first, msg)
		self.assertNotIn("Ramesh", msg)
		self.pay(first, mode="Bank transfer", ref="ICIC0098761")      # a change of its own record to the same value is allowed
		self.assertEqual(len(self.additional()), 1)


class TestChangeThePaymentRecord(PayGate):
	def test_ac17_ac32_changing_the_mode_clears_the_other_proof_and_leaves_the_deduction_alone(self):
		name = self.accepted()
		self.pay(name)
		(before,) = self.additional()
		self.pay(name, mode="Bank transfer", ref="UTR000111")
		st = self.stored(name, al.PAID_BY, al.PAY_REF, al.RECEIPT_HELD, al.RECEIPT_ON)
		self.assertEqual((st[al.PAID_BY], st[al.PAY_REF], st[al.RECEIPT_HELD], st[al.RECEIPT_ON]), ("Bank transfer", "UTR000111", 0, None))
		(after,) = self.additional()
		self.assertEqual((after.name, str(after.payroll_date), after.amount), (before.name, str(before.payroll_date), before.amount))
		self.pay(name)
		st = self.stored(name, al.PAID_BY, al.PAY_REF, al.RECEIPT_HELD)
		self.assertEqual((st[al.PAID_BY], st[al.PAY_REF], st[al.RECEIPT_HELD]), ("Cash", None, 1))

	def test_ac34_once_a_submitted_slip_has_taken_the_deduction_the_record_is_locked(self):
		"""BREAK-TEST (SEC-8): remove the `_slip_took` refusal and the locked change goes through."""
		name = self.accepted()
		self.pay(name)
		deduction = self.stored(name, al.DEDUCTION)
		slip = self.slip(self.jan(), name="A175-SLIP-9")
		self.addCleanup(frappe.db.delete, "Salary Detail", {"parent": slip})
		frappe.get_doc({"doctype": "Salary Detail", "parent": slip, "parenttype": "Salary Slip", "parentfield": "deductions",
		                "salary_component": "Advance Recovery", "amount": 5000, "additional_salary": deduction,
		                "name": slip + "-d" + frappe.generate_hash(length=4)}).db_insert()
		self.as_hr()
		with _SecurityLog() as log:
			msg = self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="UTR000222"),
			                   exc=frappe.PermissionError)
		self.assertIn("already taken this deduction", msg)
		self.assertTrue(log.lines)
		self.assertEqual(self.stored(name, al.PAY_REF), None)
		frappe.db.set_value("Salary Slip", slip, "docstatus", 0, update_modified=False)      # control: a draft slip allows it
		al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="UTR000222")
		self.assertEqual(self.stored(name, al.PAY_REF), "UTR000222")

	def test_m1_the_first_payment_record_on_a_row_a_slip_already_took_is_allowed(self):
		"""Review m1 / spec 7.2 rule 5: the lock is for a record that exists. A row made before slice 176 has a deduction a
		slip has taken and no record; HR must be able to write the first one down. BREAK-TEST: drop `doc.get(PAID_ON) and`."""
		name = self.accepted()
		frappe.set_user("Administrator")
		row = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "salary_component": "Advance Recovery", "amount": 5000, "payroll_date": self.jan(),
		                      "overwrite_salary_structure_amount": 0})
		row.insert(ignore_permissions=True)
		row.submit()
		frappe.db.set_value(DT, name, al.DEDUCTION, row.name, update_modified=False)
		slip = self.slip(self.jan(), name="A175-SLIP-L1")
		self.addCleanup(frappe.db.delete, "Salary Detail", {"parent": slip})
		frappe.get_doc({"doctype": "Salary Detail", "parent": slip, "parenttype": "Salary Slip", "parentfield": "deductions",
		                "salary_component": "Advance Recovery", "amount": 5000, "additional_salary": row.name,
		                "name": slip + "-d" + frappe.generate_hash(length=4)}).db_insert()
		self.as_hr()
		al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="UTR000333")
		self.assertEqual((self.stored(name, al.PAY_REF), self.stored(name, al.DEDUCTION)), ("UTR000333", row.name))
		self.assertEqual(len(self.additional()), 1, "no second deduction")
		# and now a record exists, so the lock applies
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="UTR000444"),
		             "already taken this deduction", frappe.PermissionError)

	def test_ac21_a_second_connection_that_waited_makes_no_second_deduction(self):
		"""AC-21, AC-48, OPS-9, ported from the 175 thread test. This connection takes its snapshot first; another connection
		records the payment and commits; this one records too. It is refused (Frappe's "modified after you opened it", or "already
		exists") and must not make another deduction.
		It proves the OUTCOME (one deduction, the first record stands). It does not pin `_fresh`: with DEDUCTION and PROOF_FIELDS
		taken out of `_fresh` it still passes, because Frappe's own "modified after you opened it" check refuses the second save
		first (break test B10, 13 Dec). `_fresh` is a second line behind that check."""
		name = self.accepted()
		self.as_hr()
		frappe.db.commit()
		site, hr_user = frappe.local.site, self.w.hr_user
		frappe.db.get_value(DT, name, al.DEDUCTION)             # this connection's snapshot, taken before the other commits
		errors = []

		def other():
			try:
				frappe.init(site=site)
				frappe.connect()
				frappe.set_user(hr_user)
				al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="UTR000111")
				frappe.db.commit()
			except Exception as e:           # pragma: no cover - reported below
				errors.append(repr(e))
			finally:
				frappe.destroy()

		t = threading.Thread(target=other)
		t.start()
		t.join()
		self.assertEqual(errors, [])
		with self.assertRaises((frappe.ValidationError, frappe.TimestampMismatchError)):
			al.record_payment(name, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="UTR000222")
		frappe.db.rollback()            # leave this connection's old snapshot, so the other one's rows are visible
		self.assertEqual(len(self.additional()), 1, "one deduction, not two")
		self.assertEqual(self.stored(name, al.PAY_REF), "UTR000111", "the first connection's record stands")

	def test_ac35_an_empty_change_never_clears_the_record(self):
		name = self.accepted()
		self.pay(name)
		self.as_hr()
		self.refused(lambda: al.record_payment(name, paid_on=None, paid_by="Cash"), "Choose the date you paid")
		self.refused(lambda: al.record_payment(name, paid_on=nowdate(), paid_by=None), "Choose Cash or Bank transfer")
		self.assertEqual(str(self.stored(name, al.PAID_ON)), nowdate())

	def test_ac18_no_other_door_writes_the_proof_fields(self):
		name = self.accepted()
		self.pay(name)
		for user in (self.w.hr_user, self.w.la_user, self.w.sm_user):
			frappe.set_user(user)
			for field, value in ((al.PAY_REF, "FORGED123"), (al.RECEIPT_HELD, 0), (al.SLIP_ON, nowdate()), (al.PAID_ON, nowdate())):
				doc = frappe.get_doc(DT, name)
				doc.set(field, value if field != al.PAID_ON else add_months(nowdate(), 0))
				try:
					doc.flags.ignore_permissions = False
					doc.save()
				except (frappe.ValidationError, frappe.PermissionError):
					continue
				if field == al.PAID_ON:
					continue            # unchanged value: not a change
				self.fail("{0} could write {1}".format(user, field))
		frappe.set_user("Administrator")
		self.assertEqual(self.stored(name, al.PAY_REF), None)

	def test_ac18b_the_field_guard_itself_refuses_every_proof_field(self):
		"""Review m6: the loop above accepts any refusal, and for some callers the role speaks first. Call the guard itself:
		each of the 8 proof fields, changed, is refused with the system's own sentence. BREAK-TEST: drop PROOF_FIELDS from
		SERVER_FIELDS and this fails."""
		name = self.accepted()
		self.pay(name)
		frappe.set_user("Administrator")
		before = frappe.get_doc(DT, name)
		meta = frappe.get_meta(DT)
		for field in al.PROOF_FIELDS:
			doc = frappe.get_doc(DT, name)
			kind = meta.get_field(field).fieldtype
			current = doc.get(field)
			doc.set(field, (1 - int(current or 0)) if kind == "Check" else ("2030-01-01" if kind == "Date" else "ZZ9999"))
			with self.assertRaises(frappe.ValidationError) as cm:
				al.guard_server_fields(doc, before)
			self.assertIn("filled in by the system", str(cm.exception), field)

	def test_ac102_the_card_never_carries_the_proof(self):
		name = self.accepted()
		self.pay(name, mode="Bank transfer", ref="SAMPLEUTR123456")
		r = self.row(self.w.e1_user, name)
		self.assertEqual((r["payout_state"], r["paid_by"], r["on_hold"]), ("paid", "Bank transfer", False))
		import json

		self.assertNotIn("SAMPLEUTR123456", json.dumps(al.page(), default=str))
		self.assertNotIn(al.PAY_REF, json.dumps(al.page(), default=str))


class TestCardAndHome(PayGate):
	def test_ac76_ac82_the_card_states(self):
		name = self.accepted()
		self.assertEqual(self.row(self.w.e1_user, name)["payout_state"], "waiting_payment")
		# a row made before slice 176: a deduction and no payment on record keeps its old words (AC-82)
		other = self.send(self.w.e2_user, amount=1000)["name"]
		self.approve(other, accept=True)
		frappe.set_user("Administrator")
		row = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e2, "company": fx.COMPANY_A,
		                      "salary_component": "Advance Recovery", "amount": 1000, "payroll_date": self.jan(),
		                      "overwrite_salary_structure_amount": 0})
		row.insert(ignore_permissions=True)
		row.submit()
		frappe.db.set_value(DT, other, al.DEDUCTION, row.name, update_modified=False)
		self.assertEqual(self.row(self.w.e2_user, other)["payout_state"], "deducted_unpaid")
		self.pay(name)
		self.assertEqual(self.row(self.w.e1_user, name)["payout_state"], "paid")

	def test_ac89_ac90_ac91_home_asks_hr_to_record_and_the_row_goes_when_recorded(self):
		name = self.accepted()
		titles = lambda user: [r for r in al.hr_home_rows(user) if r["detail"].get("name") == name]  # noqa: E731
		(row,) = titles(self.w.hr_user)
		self.assertIn("but payment is not recorded. Nothing is deducted until you record it.", row["title"])
		self.assertEqual(titles(self.w.hu_user), [])
		self.assertEqual(titles(self.w.hrb_user), [])
		self.pay(name)
		self.assertEqual(titles(self.w.hr_user), [])

	def test_ac91b_hr_is_not_reminded_about_their_own_request(self):
		frappe.set_user(self.w.hr_user)
		name = al.send_request("Advance", "Medical", 3000)["name"]
		self.approve(name)
		self.assertEqual([r for r in al.hr_home_rows(self.w.hr_user) if r["detail"].get("name") == name], [])

	def test_ac93_a_recorded_payment_with_its_deduction_cancelled_asks_hr_to_decide(self):
		name = self.accepted()
		self.pay(name)
		deduction = self.stored(name, al.DEDUCTION)
		frappe.set_user("Administrator")
		frappe.get_doc("Additional Salary", deduction).cancel()
		rows = [r for r in al.hr_home_rows(self.w.hr_user) if r["detail"].get("name") == name]
		self.assertEqual(len(rows), 1)
		self.assertIn("but no deduction was made. Open the request to decide.", rows[0]["title"])
		self.assertNotIn("salary slip", rows[0]["title"])
		self.as_hr()
		self.assertTrue(al.create_deduction(name)["deduction"])         # the repair door works with a payment on record

	def test_ac91c_a_loan_still_waiting_for_documents_makes_no_row(self):
		name = self.accepted("Loan")
		self.assertEqual([r for r in al.hr_home_rows(self.w.hr_user) if r["detail"].get("name") == name], [])
		self.as_hr()
		al.set_documents(name, received=1)
		self.assertEqual(len([r for r in al.hr_home_rows(self.w.hr_user) if r["detail"].get("name") == name]), 1)


class TestAttachOnAnOpeningRow(PayGate):
	def test_ac63_the_sidebar_attach_is_refused_on_an_old_loan_and_allowed_on_a_plain_advance(self):
		from hrms.alvoraa_employee_documents.employee_documents import file_has_permission

		plain = self.accepted()
		old = fx.advance(self.w.e2, fx.COMPANY_A, amount=1000, reason=al.reasons_of(al.policy(fx.COMPANY_A))[0], kind="Advance").name
		frappe.db.set_value(DT, old, al.OPENING, 1, update_modified=False)
		for user in ("Administrator", self.w.hr_user):
			doc = frappe._dict(attached_to_doctype=DT, attached_to_name=old, name=None)
			self.assertFalse(file_has_permission(doc, "create", user), user)
			doc = frappe._dict(attached_to_doctype=DT, attached_to_name=plain, name=None)
			self.assertTrue(file_has_permission(doc, "create", user), user)

	def test_ac63b_moving_an_uploaded_file_onto_an_old_loan_in_a_second_step_is_refused_too(self):
		"""Security review M3, through the real save path (not the hook function): an unattached upload is allowed, then
		attaching it to an old loan is a write, and it is refused. A plain advance is the control.
		BREAK-TEST: put the clause back to `ptype == "create"` and this fails."""
		plain = self.accepted()
		old = fx.advance(self.w.e2, fx.COMPANY_A, amount=1000, reason=al.reasons_of(al.policy(fx.COMPANY_A))[0], kind="Advance").name
		frappe.db.set_value(DT, old, al.OPENING, 1, update_modified=False)
		frappe.set_user(self.w.hr_user)
		made = frappe.get_doc({"doctype": "File", "file_name": "a176-m3.txt", "content": "made up", "is_private": 1}).insert()
		self.addCleanup(lambda: (frappe.set_user("Administrator"), frappe.delete_doc("File", made.name, force=True, ignore_permissions=True)))
		made.attached_to_doctype, made.attached_to_name = DT, old
		with self.assertRaises(frappe.PermissionError):
			made.save()
		made = frappe.get_doc("File", made.name)
		self.assertFalse(made.attached_to_name)
		made.attached_to_doctype, made.attached_to_name = DT, plain
		made.save()
		self.assertEqual(frappe.db.get_value("File", made.name, "attached_to_name"), plain)


	def test_m4_add_attachments_and_save_url_cannot_attach_a_file_to_an_old_loan(self):
		"""Security review M4: `add_attachments` / `save_url` insert with ignore_permissions, so the has_permission hook never
		runs. The File validate check does. A plain advance is the control.
		BREAK-TEST: take `refuse_attach_to_opening_advance` out of hooks.py File validate and the old-loan half fails."""
		from frappe.utils.file_manager import add_attachments, save_url

		plain = self.accepted()
		old = fx.advance(self.w.e2, fx.COMPANY_A, amount=1000, reason=al.reasons_of(al.policy(fx.COMPANY_A))[0], kind="Advance").name
		frappe.db.set_value(DT, old, al.OPENING, 1, update_modified=False)
		frappe.set_user(self.w.hr_user)
		made = frappe.get_doc({"doctype": "File", "file_name": "a176-m4.txt", "content": "made up m4", "is_private": 1}).insert()
		self.addCleanup(lambda: (frappe.set_user("Administrator"), frappe.db.delete("File", {"file_name": "a176-m4.txt"})))
		with self.assertRaises(frappe.PermissionError):
			add_attachments(DT, old, [made.name])
		with self.assertRaises(frappe.PermissionError):
			save_url(made.file_url, "a176-m4.txt", DT, old, "Home/Attachments", 1)
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": DT, "attached_to_name": old}), 0)
		add_attachments(DT, plain, [made.name])
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": DT, "attached_to_name": plain}), 1)
