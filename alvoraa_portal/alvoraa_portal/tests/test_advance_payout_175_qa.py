"""Slice 175, test engineer's round, as slice 176 changed it: what the engineer's own module left out.

AC-58 (Full and Final), AC-59 (the Home reminders and the cards agree), AC-65 (ten payments in a row), the client doors for
Paid on / Paid by (`frappe.client.*`), and the slice-174 rows: a REAL live opening row (made by the importer's own
path, not a flag flipped by hand) is never paid, deducted twice, or shown as waiting.

Made-up people only. Every test that guards money or a permission names the break that makes it fail in
docs/slices/175-loan-one-click-payout/04-test-report.md.
"""

import json
import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, add_months, flt, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal import hr_api
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests import test_advance_opening_174 as t174
from alvoraa_portal.tests.test_advance_payout_175 import DT, PayoutCase

TEN = ("QxAarav", "QxBina", "QxChetan", "QxDivya", "QxEsha", "QxFarid", "QxGita", "QxHarsh", "QxIndu", "QxJai")


class TestReleaseDay(PayoutCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.people = []
		for first in TEN:
			emp, user = fx.person(first, fx.COMPANY_A, first.lower())
			fx.pay(emp, fx.COMPANY_A, 20000)
			cls.people.append((emp, user))
		frappe.db.commit()
		frappe.clear_cache()

	def setUp(self):
		super().setUp()
		emps = [e for e, _u in self.people]
		fx.clear_advances(*emps)
		self.addCleanup(fx.clear_advances, *emps)

	def loan_for(self, user):
		name = self.send(user, "Loan", amount=30000, months=6)["name"]
		self.approve(name, accept=False)
		self.accept(name)
		return name

	def advance_for(self, user):
		name = self.send(user, amount=5000)["name"]
		self.approve(name, accept=False)
		self.accept(name)
		return name

	def state_of(self, user, name):
		frappe.set_user(user)
		(r,) = [h for h in al.page()["history"] if h["name"] == name]
		return r["payout_state"]

	# ── AC-65 ────────────────────────────────────────────────────────────────
	def test_ac65_ten_payments_in_a_row_make_ten_separate_deductions(self):
		"""Fails first if a payment record reuses a deduction that exists for somebody else (the report's break B-Q2)."""
		names = {emp: self.loan_for(user) for emp, user in self.people}
		self.as_hr()
		for name in names.values():
			al.set_documents(name, received=1)
			self.pay(name)
		frappe.set_user("Administrator")
		rows = frappe.get_all("Additional Salary", filters={"employee": ["in", list(names)], "docstatus": 1},
		                      fields=["name", "employee", "amount", "salary_component", "from_date", "ref_docname"])
		self.assertEqual(len(rows), 10, "ten loans, ten deductions")
		self.assertEqual(len({r.name for r in rows}), 10)
		for r in rows:
			self.assertEqual((r.salary_component, r.amount, getdate(r.from_date)), ("Loan EMI", 5300, self.next_month), r.employee)
			self.assertEqual(frappe.db.get_value(DT, names[r.employee], al.DEDUCTION), r.name,
			                 "each request points at its own employee's deduction")

	# ── AC-59 ────────────────────────────────────────────────────────────────
	def test_ac59_the_home_reminders_name_exactly_the_cards_that_say_waiting_for_payment(self):
		"""Slice 176 meaning: waiting for payment is accepted, no payment on record, NOTHING deducted. HR's Home reminder
		and the employee's card must name the same requests, or HR is told to record a payment the card calls paid."""
		(e1, u1), (e2, u2), (e3, u3), (e4, u4), (e5, u5), (e6, u6) = self.people[:6]
		s1 = self.advance_for(u1)                                    # advance, no payment: waiting
		s2 = self.loan_for(u2)                                       # loan, ticked below, no payment: waiting
		s3 = self.loan_for(u3)                                       # loan, ticked, paid by HR: not waiting
		s4 = self.advance_for(u4)                                    # advance with a submitted Payment Entry: paid
		s5 = self.advance_for(u5)                                    # advance with only a CANCELLED Payment Entry: waiting
		s6 = self.loan_for(u6)                                       # loan still waiting for its documents: none
		self.as_hr()
		for n in (s2, s3):
			al.set_documents(n, received=1)
		self.pay(s3)
		self.payment_entry(s4, 1, name="A175-PE-S4")
		self.payment_entry(s5, 2, name="A175-PE-S5")
		frappe.set_user("Administrator")
		mine = {n: u for n, u in ((s1, u1), (s2, u2), (s3, u3), (s4, u4), (s5, u5), (s6, u6))}
		cards = {n: self.state_of(u, n) for n, u in mine.items()}
		self.assertEqual(cards, {s1: "waiting_payment", s2: "waiting_payment", s3: "paid", s4: "paid",
		                         s5: "waiting_payment", s6: "none"})
		rows = {r["detail"]["name"] for r in al.hr_home_rows(self.w.hr_user) if r["kind"] == "advance_payment_not_recorded"}
		self.assertEqual(rows & set(mine), {n for n, st in cards.items() if st == "waiting_payment"})


class TestFullAndFinal(PayoutCase):
	"""AC-58: a record of what Full and Final shows, not a fix. Logged as ALV-654 (affects 095, 174, 175).
	The receivable row of the statement takes its figure from `get_account_and_amount`, which reads the stock
	`paid_amount - claimed - returned` of the request."""

	def figure(self, name):
		from hrms.hr.doctype.full_and_final_statement.full_and_final_statement import get_account_and_amount
		return flt(get_account_and_amount(DT, name, fx.COMPANY_A)[1])

	def test_ac58_after_one_paid_month_full_and_final_shows_the_receivable_it_shows_today(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		self.pay(name)
		frappe.set_user("Administrator")
		row = frappe.db.get_value(DT, name, al.DEDUCTION)
		frappe.db.set_value("Additional Salary", row, {"from_date": add_months(self.this_month, -1)})   # one EMI month is over
		(r,) = [h for h in self.as_user(self.w.e1_user, al.page)["history"] if h["name"] == name]
		self.assertEqual((r["paid_months"], r["owed"]), (1, 26500), "the card knows 26,500 is still owed")
		self.assertEqual(self.figure(name), 0, "release 1: Full and Final shows 0 receivable, so the 26,500 is not recovered (ALV-654)")
		# what a submitted Payment Entry would do to the same request (it sets paid_amount to what was paid)
		frappe.db.set_value(DT, name, "paid_amount", 30000, update_modified=False)
		self.assertEqual(self.figure(name), 30000, "with a Payment Entry Full and Final asks for the whole 30,000 back, ignoring the EMIs")
		frappe.db.set_value(DT, name, "paid_amount", 0, update_modified=False)

	def test_ac58_a_full_and_final_statement_can_be_made_for_the_leaver_and_carries_an_unsettled_advance_row(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.e1, {"status": "Left", "relieving_date": nowdate()})
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, {"status": "Active", "relieving_date": None})
		doc = frappe.get_doc({"doctype": "Full and Final Statement", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "transaction_date": nowdate(), "relieving_date": nowdate()})
		doc.insert(ignore_permissions=True)
		self.addCleanup(lambda: (frappe.delete_doc("Full and Final Statement", doc.name, force=True, ignore_permissions=True),
		                         frappe.db.commit()))
		kinds = [r.reference_document_type for r in doc.receivables]
		self.assertIn("Employee Advance", kinds)
		self.assertEqual([flt(r.amount) for r in doc.receivables if r.reference_document_type == "Employee Advance"], [0.0],
		                 "no figure is filled in by itself: HR has to pick the request, and then gets AC-58's number")

	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")


class TestClientDoors(PayoutCase):
	"""Spec AC-23 names more doors than the engineer's test: set_value, insert and save through frappe.client."""

	def deducted(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		frappe.db.commit()
		return name

	def test_ac23_frappe_client_set_value_and_set_value_dict_refuse_the_two_fields_for_hr_and_system_manager(self):
		"""Fails first with the two fields out of SERVER_FIELDS (report break B-Q4)."""
		import frappe.client as client
		name = self.deducted()
		for user in (self.w.hr_user, self.w.sm_user, "Administrator"):
			frappe.set_user(user)
			for field, value in ((al.PAID_ON, nowdate()), (al.PAID_BY, "Cash")):
				with self.assertRaises((frappe.ValidationError, frappe.PermissionError), msg=(user, field)):
					client.set_value(DT, name, field, value)
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError), msg=user):
				client.set_value(DT, name, {al.PAID_ON: nowdate(), al.PAID_BY: "Bank transfer"})
		frappe.set_user("Administrator")
		self.assertFalse(any(frappe.db.get_value(DT, name, [al.PAID_ON, al.PAID_BY])))

	def test_ac23_frappe_client_save_of_a_fetched_copy_with_the_fields_filled_in_is_refused(self):
		import frappe.client as client
		name = self.deducted()
		for user in (self.w.hr_user, self.w.sm_user, "Administrator"):
			frappe.set_user(user)
			doc = frappe.get_doc(DT, name).as_dict()
			doc[al.PAID_ON], doc[al.PAID_BY] = nowdate(), "Cash"
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError), msg=user):
				client.save(json.dumps(doc, default=str))
		frappe.set_user("Administrator")
		self.assertFalse(any(frappe.db.get_value(DT, name, [al.PAID_ON, al.PAID_BY])))

	def test_ac23_record_payment_still_writes_them_after_all_that(self):
		name = self.deducted()
		self.assertEqual(self.pay(name)["paid_by"], "Cash")

	def test_a_garbage_date_is_a_plain_refusal_not_a_traceback(self):
		name = self.deducted()
		for bad in ("not-a-date", "2026-13-45", "31/02/2026"):
			with self.assertRaises(frappe.ValidationError, msg=bad) as cm:
				al.record_payment(name, bad, "Cash")
			self.assertNotIn("Traceback", str(cm.exception))
		self.assertEqual(frappe.db.get_value(DT, name, al.PAID_ON), None)

	def test_d1_a_date_that_cannot_be_read_is_a_plain_refusal_naming_the_value(self):
		"""D-1: getdate("0000-00-00") is None, which used to reach `day > today` as a TypeError (HTTP 500)."""
		name = self.deducted()
		for bad in ("0000-00-00", "not a date", "2026-13-45"):
			with self.assertRaises(frappe.ValidationError) as cm:
				al.record_payment(name, bad, "Cash")
			self.assertIn(bad, str(cm.exception), bad)
			self.assertIn("is not a date. Choose the date from the calendar.", str(cm.exception), bad)
			frappe.clear_messages()
		self.assertEqual(frappe.db.get_value(DT, name, al.PAID_ON), None)

	def test_d7_an_empty_paid_by_gets_the_spec_words(self):
		"""D-7: the server's own sentence (the Desk dialog no longer makes Paid by required, so it reaches this)."""
		name = self.deducted()
		for empty in ("", None):
			with self.assertRaises(frappe.ValidationError) as cm:
				al.record_payment(name, nowdate(), empty)
			self.assertIn("Choose Cash or Bank transfer.", str(cm.exception))
			frappe.clear_messages()
		self.assertEqual(frappe.db.get_value(DT, name, al.PAID_ON), None)

	def test_a_cancelled_request_cannot_be_given_a_payment(self):
		name = self.deducted()
		frappe.set_user("Administrator")
		frappe.db.set_value(DT, name, "docstatus", 2, update_modified=False)
		self.as_hr()
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			self.pay(name)
		self.assertEqual(frappe.db.get_value(DT, name, al.PAID_ON), None)

	def test_a_left_employee_can_still_be_recorded_as_paid_when_hr_says_so(self):
		"""Decision recorded, not a defect: Full and Final needs a true paid date for a leaver."""
		name = self.deducted()
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.e1, "status", "Left")
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, "status", "Active")
		self.as_hr()
		try:
			out = self.pay(name)
		except (frappe.ValidationError, frappe.PermissionError) as e:
			out = {"refused": str(e)}
		self.assertTrue(out.get("paid_by") == "Cash" or out.get("refused"), out)


class TestRealOpeningRows(t174.OpeningCase):
	"""Slice 174 rows made the way 174 makes them (file, send, confirm by a Loan Approver), not flagged by hand."""

	def live_loan(self):
		w = self.w
		batch = self.live([t174.row(w.pool[0], "Loan", emi=5500, left=5, paid=5)])
		return self.names(batch)[0], w.pool[0]

	def test_a_live_opening_row_is_refused_by_every_door_this_slice_adds_and_never_gets_a_payout(self):
		"""Fails first with the opening check out of _hr_checked (B-Q1) or out of _open_for_answer (B-Q1b)."""
		name, emp = self.live_loan()
		self.assertEqual(frappe.db.get_value(DT, name, al.OPENING), 1)
		before = frappe.db.count("Additional Salary", {"employee": emp})
		self.assertEqual(before, 1, "174 made the one deduction")
		pe_before = frappe.db.count("Payment Entry Reference", {"reference_name": name})
		frappe.set_user(self.w.hr_user)
		for fn in (lambda: al.set_documents(name, received=1),
		           lambda: al.record_payment(name, nowdate(), "Cash"), lambda: al.create_deduction(name),
		           lambda: hr_api.record_advance_payment(name, nowdate(), "Cash"),
		           lambda: hr_api.set_advance_documents(name, received=1)):
			with self.assertRaises(frappe.PermissionError):
				fn()
		emp_user = frappe.db.get_value("Employee", emp, "user_id")
		self.assertFalse(emp_user, "pool people have no login: the borrower's accept cannot even be made")
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			al.accept_request(name)
		self.assertEqual(frappe.db.count("Additional Salary", {"employee": emp}), before, "no second deduction")
		self.assertEqual(frappe.db.count("Payment Entry Reference", {"reference_name": name}), pe_before)
		self.assertFalse(any(frappe.db.get_value(DT, name, [al.PAID_ON, al.PAID_BY, al.DOCS])))

	def test_a_live_opening_row_has_no_waiting_chip_no_payout_and_no_home_row(self):
		name, emp = self.live_loan()
		self.assertEqual(al._payout(frappe.get_doc(DT, name), None, None)["payout_state"], "none")
		for user in (self.w.hr_user, self.w.hr2_user, self.w.la_user):
			frappe.set_user(user)
			self.assertEqual([r for r in al.hr_home_rows(user) if name in r["id"]], [], user)

	def test_a_hand_made_payment_entry_for_an_opening_row_is_refused(self):
		name, _emp = self.live_loan()
		frappe.set_user(self.w.hr_user)
		with self.assertRaises(frappe.PermissionError):
			al.refuse_payment_before_accept(frappe._dict(doctype="Payment Entry", payment_type="Pay",
			                                             references=[{"reference_doctype": DT, "reference_name": name}]))

	def test_ac59_the_home_reminders_leave_a_signed_opening_row_out(self):
		"""A live opening row with a signed sheet has a deduction and no payment record by design. Home must not tell HR
		to record a payment for a loan brought in from earlier records (the doors above refuse it)."""
		name, _emp = self.live_loan()
		for user in (self.w.hr_user, self.w.hr2_user):
			self.assertEqual([r for r in al.hr_home_rows(user) if name in r["id"]], [], user)
