"""ALV-657 QA: the whole journey with the real downloaded template, the second-person rules on a three-sheet batch, every door against
three kinds of wrong person, and what the server does with a file that lies (the Check column) or is extreme (Months left 99999).

Reuses `OldBalancesCase` of `test_old_balances_657` (same fixtures, same site, same helpers).
"""

import io
import unittest

import frappe
from frappe.utils import add_days, add_months, get_last_day, getdate, nowdate
from openpyxl import load_workbook

from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal.tests import test_old_balances_657 as t
from alvoraa_portal.tests.test_old_balances_657 import AS, DT_, FIRST, FIRST_DAY

LOAN_COLS, LOSS_COLS, INC_COLS = 13, 12, 9


class QaCase(t.OldBalancesCase):
	def download(self):
		frappe.set_user(self.w.hr_user)
		ao.template()
		return frappe.response["filecontent"]

	def fill(self, loans=(), loss=(), inc=(), check=None):
		"""The real download with rows typed into row 2 onwards, the way a person does it (the Check formulas stay in their cells).
		`check`: (sheet, column number, text) typed over the Check cell of row 2, as if the sheet had worked it out."""
		wb = load_workbook(io.BytesIO(self.download()))
		for sheet, rows in (("Loans and advances", loans), ("Loss recovery", loss), ("Incentives", inc)):
			for i, values in enumerate(rows, 2):
				for j, v in enumerate(values, 1):
					wb[sheet].cell(row=i, column=j, value=v)
		if check:
			wb[check[0]].cell(row=2, column=check[1], value=check[2])
		buf = io.BytesIO()
		wb.save(buf)
		return buf.getvalue()

	def dummy_rows(self):
		"""The five dummy rows of DTC-old-balances-DUMMY.xlsx, on made-up test people. The fourth person has no device ID, so
		the optional Employee ID column is used for them."""
		p = self.w.pool
		started = add_months(FIRST_DAY, -4)
		lost = getdate(add_days(nowdate(), -40))
		last = str(add_months(FIRST_DAY, 5))[:7]
		return dict(
			loans=[[self.name(0), 6571, None, "Loan", started, 50000, 5500, 5, 5, 27500, "Yes", "Dummy example"],
			       [self.name(1), 6572, None, "Advance", add_months(FIRST_DAY, -1), 12000, 3500, 1, 2, 7000, "Yes", "Dummy: management agreed 2 months"]],
			loss=[[self.name(2), 6573, None, "Stock shortage", lost, 9000, 3000, 1500, 4, 6000, "Dummy example"]],
			inc=[[self.name(3), None, p[3], "Fixed by contract", "Monthly", 2000, FIRST, last, "Dummy example"],
			     [self.name(4), 6574, None, "Festive sales target", "One-time", 7500, FIRST, FIRST, "Dummy: paid once"]])

	MONEY = 27500 + 7000 + 6000          # loans, advances and loss recovery
	PAY = 2000 * 6 + 7500                # incentives

	def sent_dummy(self, user=None):
		res = self.upload(None, user=user, raw=self.fill(**self.dummy_rows()))
		self.assertTrue(res["ok"], res)
		self.assertIsNotNone(res["batch"], [r["message"] for r in res["rows"] if r["reason"]])
		frappe.db.commit()
		frappe.set_user(user or self.w.hr_user)
		self.assertTrue(ao.send_batch(res["batch"])["ok"])
		frappe.db.commit()
		return res["batch"], res

	def state_of(self, batch):
		"""(docstatus, state) of every row of the batch, both doctypes, in one sorted list: the thing a refusal must not change."""
		out = []
		for dt in (DT_, AS):
			out += [(dt, r.name, r.docstatus, r.get(al.O_STATE)) for r in frappe.get_all(dt, filters={al.O_BATCH: batch}, fields=["name", "docstatus", al.O_STATE])]
		return sorted(out)

	def refused(self, fn):
		"""A door either throws PermissionError or answers ok: False. Anything else (it worked) is a failure."""
		try:
			res = fn()
		except frappe.PermissionError:
			return True
		return isinstance(res, dict) and res.get("ok") is False


class TestTheWholeJourney(QaCase):
	def test_a_filled_copy_of_the_real_template_goes_check_send_confirm_and_every_row_is_right(self):
		batch, res = self.sent_dummy()
		self.assertEqual([res["sheets"][s]["ready"] for s in ao.SHEETS], [2, 1, 2])
		self.assertEqual((res["money_total"], res["incentive_total"]), (self.MONEY, self.PAY))
		ok = self.confirm(batch, self.MONEY, incentive=self.PAY)
		self.assertTrue(ok["ok"], ok)
		self.assertEqual(ok["counts"], {"loans": 2, "loss": 1, "incentives": 2})
		frappe.db.commit()
		p, last_loan = self.w.pool, lambda left: str(get_last_day(add_months(FIRST_DAY, left - 1)))
		loan, adv = (frappe.get_doc(DT_, {"employee": p[i], al.O_BATCH: batch}) for i in (0, 1))
		self.assertEqual((loan.docstatus, loan.advance_amount, loan.get(al.KIND), loan.get(al.EMI), loan.get(al.O_PAID), loan.get(al.O_LEFT), loan.get(al.O_STATE), loan.get(al.O_CONF_BY)),
		                 (1, 50000, "Loan", 5500, 5, 5, "Live", self.w.la_user))
		self.assertEqual((adv.docstatus, adv.advance_amount, adv.get(al.KIND), adv.get(al.EMI), adv.get(al.O_PAID), adv.get(al.O_LEFT), adv.get(al.O_STATE)),
		                 (1, 12000, "Advance", 3500, 1, 2, "Live"))
		for d, comp, emi, left in ((loan, "Loan EMI", 5500, 5), (adv, "Advance Recovery", 3500, 2)):
			a = frappe.get_doc(AS, d.get(al.DEDUCTION))
			self.assertEqual((a.docstatus, a.salary_component, a.amount, a.is_recurring, str(a.from_date), str(a.to_date)),
			                 (1, comp, emi, 1, str(FIRST_DAY), last_loan(left)))
		loss = frappe.get_doc(AS, {"employee": p[2], "salary_component": ao.LOSS_COMPONENT})
		self.assertEqual((loss.docstatus, loss.amount, loss.is_recurring, str(loss.from_date), str(loss.to_date), loss.get(al.O_BATCH), loss.get(al.O_STATE)),
		                 (1, 1500, 1, str(FIRST_DAY), last_loan(4), batch, "Live"))
		monthly = frappe.get_doc(AS, {"employee": p[3], "salary_component": ao.INC_COMPONENT})
		self.assertEqual((monthly.docstatus, monthly.amount, monthly.is_recurring, str(monthly.from_date), str(monthly.to_date), monthly.get(al.O_STATE)),
		                 (1, 2000, 1, str(FIRST_DAY), last_loan(6), "Live"))
		once = frappe.get_doc(AS, {"employee": p[4], "salary_component": ao.INC_COMPONENT})
		self.assertEqual((once.docstatus, once.amount, once.is_recurring, str(once.payroll_date), once.from_date, once.get(al.O_STATE)),
		                 (1, 7500, 0, last_loan(1), None, "Live"))
		self.assertEqual(frappe.db.count(AS, {"employee": ["in", self.everyone], "docstatus": 1}), 5)       # nothing else was made live
		self.assertEqual(frappe.db.count(DT_, {"employee": ["in", self.everyone], "docstatus": 1}), 2)

	def test_a_wrong_total_changes_nothing_on_any_sheet(self):
		batch, _res = self.sent_dummy()
		before = self.state_of(batch)
		self.assertEqual(len(before), 5)
		for typed in ((self.MONEY - 1, self.PAY), (self.MONEY + 1, self.PAY), (self.MONEY, self.PAY - 1), (self.MONEY, self.PAY + 1),
		              (self.MONEY + self.PAY, 0), (self.MONEY, 0), (27500 + 7000, self.PAY)):       # off by one in either box, one box carrying both, a box left at 0
			res = self.confirm(batch, typed[0], incentive=typed[1])
			self.assertFalse(res["ok"], typed)
			self.assertIn("does not match", res["reason"])
			frappe.db.rollback()
			self.assertEqual(self.state_of(batch), before, typed)
		self.assertEqual({(d, s) for _dt, _n, d, s in before}, {(0, "Sent")})
		self.assertEqual(frappe.db.count(AS, {"employee": ["in", self.everyone], "docstatus": 1}), 0)

	def test_the_importer_cannot_confirm_their_own_three_sheet_batch_even_with_the_right_total(self):
		batch, _res = self.sent_dummy(user=self.w.hrla_user)      # HR Manager and Loan Approver of the company: the one person with both keys
		before = self.state_of(batch)
		res = self.confirm(batch, self.MONEY, user=self.w.hrla_user, incentive=self.PAY)
		self.assertFalse(res["ok"])
		self.assertIn("You sent this batch, so you cannot confirm it", res["reason"])
		frappe.db.rollback()
		self.assertEqual(self.state_of(batch), before)
		self.assertEqual({(d, s) for _dt, _n, d, s in before}, {(0, "Sent")})


class TestEveryDoorRefusesTheWrongPerson(QaCase):
	def test_hr_user_employee_and_a_loan_approver_of_another_company_are_refused_on_every_door(self):
		w = self.w
		batch, _res = self.sent_dummy()
		before = self.state_of(batch)
		raw = self.fill(**self.dummy_rows())
		for who, user in (("HR User", w.hu_user), ("Employee", w.e1_user), ("Loan Approver of company B", w.lab_user)):
			frappe.set_user(user)
			doors = {"template": ao.template, "send": lambda: ao.send_batch(batch), "confirm": lambda: ao.confirm_batch(batch, str(self.MONEY), str(self.PAY)),
			         "delete": lambda: ao.delete_draft(batch)}
			for door, fn in doors.items():
				self.assertTrue(self.refused(fn), "{0} was let through the {1} door".format(who, door))
				frappe.db.rollback()
			with self.assertRaises(frappe.PermissionError, msg="{0}: check door".format(who)):
				self.upload(None, user=user, raw=raw)
			frappe.set_user("Administrator")
			self.assertEqual(self.state_of(batch), before, who)
		self.assertEqual(len(self.state_of(batch)), 5)

	def test_a_loan_approver_of_another_company_cannot_confirm_even_with_the_right_total(self):
		batch, _res = self.sent_dummy()
		res = self.confirm(batch, self.MONEY, user=self.w.lab_user, incentive=self.PAY)
		self.assertFalse(res["ok"])
		self.assertEqual({(d, s) for _dt, _n, d, s in self.state_of(batch)}, {(0, "Sent")})


class TestTheServerNeverTrustsTheFile(QaCase):
	def row_of(self, **kw):
		return [self.name(0), 6571, None, "Loan", add_months(FIRST_DAY, -4), 20000, 2000, 5, 5, 10000, "Yes", None]

	def test_a_good_row_is_accepted_whatever_the_check_column_says(self):
		raw = self.fill(loans=[self.row_of()], check=("Loans and advances", 13, "FIX"))
		res = self.upload(None, raw=raw)
		self.assertTrue(res["ok"], res)
		self.assertEqual([r["reason"] for r in res["rows"]], [None])
		self.assertIsNotNone(res["batch"])

	def test_a_bad_row_is_refused_by_the_server_though_the_check_column_says_ok(self):
		bad = self.row_of()
		bad[9] = 9999                                              # balance is not 2000 x 5
		raw = self.fill(loans=[bad], check=("Loans and advances", 13, "OK"))
		res = self.upload(None, raw=raw)
		self.assertTrue(res["ok"])
		self.assertIsNone(res["batch"])
		self.assertIn("5 months", self.reason(res))
		self.assertEqual(self.opening_count(), 0)

	def test_a_bad_row_with_the_unworked_template_formula_is_refused_too(self):
		bad = self.row_of()
		bad[9] = 9999                                              # the formula is in its cell, never worked out: the file has no cached value
		res = self.upload(None, raw=self.fill(loans=[bad]))
		self.assertIsNone(res["batch"])
		self.assertEqual(self.opening_count(), 0)

	def test_a_loans_row_with_a_huge_months_left_gets_a_sentence_not_a_server_error(self):
		"""Reported, not fixed (ALV-657 QA). A whole number of up to 15 digits passes the cell checks; add_months then cannot build the
		last month. The refusal sentence the new sheets give (more than 120 months) is missing on the Loans sheet."""
		row = [self.name(0), 6571, None, "Loan", add_months(FIRST_DAY, -4), 99999, 1, 0, 99999, 99999, "Yes", None]
		res = self.upload(None, raw=self.fill(loans=[row]))
		self.assertIsNone(res["batch"])
		self.assertEqual(self.opening_count(), 0)
