"""ALV-657: the old-balances workbook. One file, three sheets (Loans and advances, Loss recovery, Incentives), one batch.

Slice 174's own tests (`test_advance_opening_174`) keep proving the loans path with the new file shape. This module proves what
ALV-657 added: who a person is (device ID first, the name must agree), the checks of the two new sheets, the overlap refusals,
one bad row refusing the whole file, the grand total the second person types, what Confirm makes, the door on the Draft rows and the blank
template. It reuses that module's fixtures and helpers (`OpeningCase`, `xl`, `row`).
"""

import io
from datetime import date

import frappe
from frappe.utils import add_months, get_first_day, get_last_day, getdate
from openpyxl import load_workbook

from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal.tests import fixtures_043 as f43
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests import test_advance_opening_174 as m

AS = "Additional Salary"
FIRST, FIRST_DAY = m.FIRST, m.FIRST_DAY
EXTRA = (ao.LOSS_COMPONENT, ao.INC_COMPONENT)
DEVICES = ("6571", "6572", "6573", None, "6574", "6575")      # the attendance device ID of each person in the fixture pool


def loan_cells(name, device, empid, kind="Loan", emi=2000, left=5, paid=5, signed="Yes", started=date(2026, 8, 1), bal=None):
	"""A finished Loans and advances row with the person cells given as typed."""
	return [name, device, empid, kind, started, emi * (paid + left), emi, paid, left, bal if bal is not None else emi * left, signed, None, None]


class OldBalancesCase(m.OpeningCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		f43.salary_component(ao.LOSS_COMPONENT, "Deduction")
		f43.salary_component(ao.INC_COMPONENT, "Earning")
		for comp in EXTRA:
			frappe.db.set_value("Salary Component", comp, "depends_on_payment_days", 0)
		cls.names = {e: frappe.db.get_value("Employee", e, "employee_name") for e in cls.w.pool}
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		for e, n in cls.names.items():
			frappe.db.set_value("Employee", e, {"employee_name": n, "attendance_device_id": None}, update_modified=False)
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		super().setUp()
		p = self.w.pool
		for e in self.everyone:
			frappe.db.set_value("Employee", e, "attendance_device_id", None, update_modified=False)
		for i, dev in enumerate(DEVICES):
			frappe.db.set_value("Employee", p[i], "attendance_device_id", dev, update_modified=False)
		frappe.db.set_value("Employee", p[4], "employee_name", "Rohit Sharma", update_modified=False)
		frappe.db.set_value("Employee", p[5], "employee_name", "Rohit Sharma 2", update_modified=False)
		for e in p[:4]:
			frappe.db.set_value("Employee", e, "employee_name", self.names[e], update_modified=False)
		frappe.db.set_value("Employee", self.w.lab, "attendance_device_id", "6579", update_modified=False)
		frappe.db.commit()

	def wipe(self):
		super().wipe()
		frappe.db.delete(AS, {"employee": ["in", self.everyone], "salary_component": ["in", list(EXTRA)]})
		frappe.db.commit()

	# ── helpers ──
	def name(self, i):
		return frappe.db.get_value("Employee", self.w.pool[i], "employee_name")

	def reason(self, res, n=2, sheet=None):
		return next(r["reason"] for r in res["rows"] if r["n"] == n and (sheet is None or r["sheet"] == sheet))

	def message(self, res, n=2, sheet=None):
		return next(r["message"] for r in res["rows"] if r["n"] == n and (sheet is None or r["sheet"] == sheet))

	def loss(self, i, **kw):
		return m.loss_row(self.w.pool[i], device=DEVICES[i], name=self.name(i), **kw)

	def inc(self, i, **kw):
		return m.inc_row(self.w.pool[i], device=DEVICES[i], name=self.name(i), **kw)

	def drafts(self, batch=None):
		return frappe.get_all(AS, filters={"employee": ["in", self.everyone], "salary_component": ["in", list(EXTRA)],
		                                   **({al.O_BATCH: batch} if batch else {})}, fields=["*"], order_by="name")

	def sent_batch(self, loans=(), loss=(), inc=()):
		res = self.upload(list(loans), loss=loss, inc=inc)
		self.assertTrue(res["ok"], res.get("file_error"))
		self.assertIsNotNone(res["batch"], [r["message"] for r in res["rows"] if r["reason"]])
		frappe.db.commit()
		frappe.set_user(self.w.hr_user)
		self.assertTrue(ao.send_batch(res["batch"])["ok"])
		frappe.db.commit()
		return res["batch"], res


class TestWhoThePersonIs(OldBalancesCase):
	def test_a_device_id_and_the_matching_name_find_the_person(self):
		res = self.upload([loan_cells(self.name(0), "6571", None)])
		self.assertIsNone(res["rows"][0]["reason"])
		self.assertEqual(res["rows"][0]["id"], self.w.pool[0])

	def test_a_device_whose_name_differs_is_refused_and_says_who_it_belongs_to(self):
		res = self.upload([loan_cells("Somebody Else", "6571", None)])
		self.assertEqual(self.message(res), "Loans and advances · Row 2 · Somebody Else · device 6571: That device belongs to {0}. "
		                                    "Check the device ID or the name, then upload again.".format(self.name(0)))
		self.assertIsNone(res["batch"])

	def test_the_same_check_runs_on_the_loss_recovery_and_incentive_sheets(self):
		res = self.upload([], loss=[m.loss_row(self.w.pool[0], device="6571", name="Not Him")], inc=[m.inc_row(self.w.pool[1], device="6572", name="Not Her")])
		self.assertEqual(self.message(res, sheet="Loss recovery"), "Loss recovery · Row 2 · Not Him · device 6571: That device belongs to {0}. "
		                                                           "Check the device ID or the name, then upload again.".format(self.name(0)))
		self.assertIn("Incentives · Row 2 · Not Her · device 6572: That device belongs to", self.message(res, sheet="Incentives"))

	def test_a_device_nobody_holds_is_refused(self):
		res = self.upload([loan_cells(self.name(0), "9999", None)])
		self.assertEqual(self.message(res), "Loans and advances · Row 2 · {0} · device 9999: No employee in your companies has the attendance device ID 9999. "
		                                    "Check the device ID against the Employee record, or clear it and give the Employee ID, then upload again.".format(self.name(0)))

	def test_a_device_of_another_company_is_not_found_and_the_real_name_is_not_shown(self):
		res = self.upload([loan_cells(self.name(0), "6579", None)])
		self.assertIn("No employee in your companies has the attendance device ID 6579", self.message(res))
		self.assertNotIn(frappe.db.get_value("Employee", self.w.lab, "employee_name"), self.message(res))

	def test_a_device_held_by_two_people_is_refused(self):
		"""The database makes a device ID unique, so the two holders are handed to the picker directly."""
		a, b = frappe._dict(name="E1", employee_name="Ravi"), frappe._dict(name="E2", employee_name="Ravi")
		emp, why = ao._pick_person({"name": "Ravi", "device": "77", "empid": ""}, {"77": [a, b]}, {})
		self.assertIsNone(emp)
		self.assertIn("2 employees have the attendance device ID 77", why)

	def test_no_device_uses_the_employee_id_and_the_name_must_agree(self):
		ok = self.upload([loan_cells(self.name(3), None, self.w.pool[3])])
		self.assertIsNone(ok["rows"][0]["reason"])
		bad = self.upload([loan_cells("Wrong Name", None, self.w.pool[3])])
		self.assertEqual(self.message(bad), "Loans and advances · Row 2 · Wrong Name · device none: That Employee ID belongs to {0}. "
		                                    "Check the Employee ID or the name, then upload again.".format(self.name(3)))

	def test_an_employee_id_that_does_not_exist_is_refused(self):
		res = self.upload([loan_cells("Nobody", None, "NO-SUCH-ID")])
		self.assertIn("not found in the companies you manage", self.reason(res))

	def test_both_blank_is_refused_and_the_name_alone_never_finds_anybody(self):
		res = self.upload([loan_cells(self.name(0), None, None)])
		self.assertEqual(self.message(res), "Loans and advances · Row 2 · {0} · device none: Add the attendance device ID, or the Employee ID if "
		                                    "the person has no device, then upload again.".format(self.name(0)))

	def test_a_device_and_an_employee_id_that_point_to_different_people_are_refused(self):
		res = self.upload([loan_cells(self.name(0), "6571", self.w.pool[1])])
		self.assertEqual(self.reason(res), "The device ID 6571 belongs to {0}, but the Employee ID {1} belongs to {2}. "
		                                   "Keep the right one and clear the other, then upload again.".format(self.name(0), self.w.pool[1], self.name(1)))

	def test_a_device_and_an_employee_id_that_agree_are_accepted(self):
		res = self.upload([loan_cells(self.name(0), "6571", self.w.pool[0])])
		self.assertIsNone(res["rows"][0]["reason"])

	def test_two_people_with_one_name_are_told_apart_by_the_number(self):
		ok = self.upload([loan_cells("Rohit Sharma 2", "6575", None), loan_cells("Rohit Sharma", "6574", None)])
		self.assertEqual([r["reason"] for r in ok["rows"]], [None, None])
		bad = self.upload([loan_cells("Rohit Sharma", "6575", None)])
		self.assertIn("That device belongs to Rohit Sharma 2", self.reason(bad))
		bad = self.upload([loan_cells("Rohit Sharma 2", "6574", None)])
		self.assertIn("That device belongs to Rohit Sharma.", self.reason(bad))

	def test_the_name_is_compared_in_lowercase_letters_and_digits_only(self):
		self.assertEqual(ao._norm_name("Rohit  Sharma-2"), "rohitsharma2")
		self.assertNotEqual(ao._norm_name("Rohit Sharma 2"), ao._norm_name("Rohit Sharma"))
		self.assertEqual(ao._norm_name("ROHIT SHARMA 2"), ao._norm_name("rohit sharma 2"))
		self.assertNotEqual(ao._norm_name("राहुल"), ao._norm_name("मोहन"))         # a name with no a-z letters is not equal to every other one

	def test_a_formula_in_a_person_cell_is_refused_but_the_check_and_notes_columns_are_ignored(self):
		cells = loan_cells(self.name(0), "6571", None)
		cells[11], cells[12] = "=1+1", "=IF(A2=\"\",\"\",\"OK\")"
		self.assertIsNone(self.upload([cells])["rows"][0]["reason"])
		# text that only looks like a formula (stored as a string, not as a formula) is refused in each person column
		for i, col in ((0, "Employee name"), (1, "Attendance device ID"), (2, "Employee ID (only if no device ID)")):
			raw = ["Pia", "6571", "HR-EMP-1"]
			raw[i] = "=1+1"
			person, why = ao._person(raw)
			self.assertIsNone(person)
			self.assertIn("{0} column starts with =".format(col), why)
		# and through a real file: a string cell that starts with = is read back as text and refused
		wb = load_workbook(io.BytesIO(m.xl([loan_cells(self.name(0), "6571", None)])))
		cell = wb["Loans and advances"]["A2"]
		cell.value, cell.data_type = "=cmd|calc", "s"
		buf = io.BytesIO()
		wb.save(buf)
		self.assertIn("Employee name column starts with =", self.reason(self.upload(None, raw=buf.getvalue())))

	def test_the_rules_for_leavers_and_other_companies_are_unchanged(self):
		left, _u = fx.person("Lena", self.w.a, user=False)
		fx.pay(left, self.w.a)
		frappe.db.set_value("Employee", left, {"status": "Left", "relieving_date": "2026-11-30", "attendance_device_id": "6580"})
		frappe.db.commit()
		self.everyone = [*self.everyone, left]
		res = self.upload([loan_cells(frappe.db.get_value("Employee", left, "employee_name"), "6580", None)])
		self.assertEqual(self.reason(res), "Left on 30 Nov 2026. People who have left are not brought in. Remove the row.")


class TestTheTwoNewSheets(OldBalancesCase):
	def test_a_clean_loss_recovery_and_incentive_row_pass(self):
		res = self.upload([], loss=[self.loss(0)], inc=[self.inc(1)])
		self.assertEqual([r["reason"] for r in res["rows"]], [None, None])
		self.assertEqual(res["sheets"], {"Loans and advances": {"rows": 0, "ready": 0, "refused": 0},
		                                 "Loss recovery": {"rows": 1, "ready": 1, "refused": 0}, "Incentives": {"rows": 1, "ready": 1, "refused": 0}})
		self.assertEqual((res["loss_total"], res["incentive_total"], res["money_total"]), (6000, 2000, 6000))

	def test_loss_recovery_balance_must_equal_monthly_times_months_left(self):
		res = self.upload([], loss=[self.loss(0, monthly=1500, left=4, bal=5000)])
		self.assertEqual(self.reason(res), "4 months × ₹1,500 = ₹6,000, but the balance says ₹5,000. Correct the balance or the months left, then upload again.")

	def test_loss_recovery_total_minus_recovered_must_equal_the_balance(self):
		res = self.upload([], loss=[self.loss(0, total=9000, recovered=2000)])
		self.assertEqual(self.reason(res), "Total loss ₹9,000 − already recovered ₹2,000 = ₹7,000, but the balance says ₹6,000. Correct one of them, then upload again.")

	def test_loss_recovery_amounts_are_whole_rupees_above_zero_and_the_date_is_a_past_date(self):
		for kw, column in (({"monthly": 0, "bal": 0}, "Monthly amount"), ({"total": 0}, "Total loss"), ({"recovered": -1}, "Already recovered"),
		                   ({"left": 0, "bal": 0}, "Months left"), ({"lost": "15/10/2026"}, "Date of loss"), ({"what": ""}, "What for"),
		                   ({"lost": date(2999, 1, 1)}, "Date of loss")):
			res = self.upload([], loss=[self.loss(0, **kw)])
			self.assertIn(column, self.reason(res), kw)
		res = self.upload([], loss=[self.loss(0, monthly=500.5, bal=500.5 * 4)])
		self.assertIn("Monthly amount must be a whole number of rupees", self.reason(res))

	def test_an_incentive_needs_a_known_type_and_months_in_order(self):
		for kw, text in (({"kind": "Yearly"}, "Type must be Monthly or One-time"), ({"frm": "2027-13"}, "From month must be a month like 2027-01"),
		                 ({"frm": "2027-03", "to": "2027-01"}, "is after To month"), ({"amount": 0}, "Amount each month must be a whole number"),
		                 ({"kind": "One-time", "frm": "2027-01", "to": "2027-03"}, "A One-time incentive is paid in one month"),
		                 ({"frm": str(add_months(FIRST_DAY, -1))[:7], "to": FIRST}, "before the first deduction month"), ({"what": ""}, "Incentive for")):
			kw = dict(kw)
			if "frm" in kw and "to" not in kw:
				kw["to"] = FIRST
			res = self.upload([], inc=[self.inc(0, **kw)])
			self.assertIn(text, self.reason(res), kw)

	def test_a_month_typed_as_a_date_cell_is_read_as_that_month(self):
		res = self.upload([], inc=[self.inc(0, frm=FIRST_DAY, to=get_last_day(FIRST_DAY))])
		self.assertIsNone(res["rows"][0]["reason"])

	def test_a_missing_or_wrong_component_refuses_the_whole_file_with_a_reason(self):
		frappe.db.set_value("Salary Component", ao.LOSS_COMPONENT, "type", "Earning")
		res = self.upload([], loss=[self.loss(0)])
		self.assertFalse(res["ok"])
		self.assertIn("Loss Recovery", res["file_error"])
		frappe.db.set_value("Salary Component", ao.LOSS_COMPONENT, "type", "Deduction")
		frappe.db.set_value("Salary Component", ao.INC_COMPONENT, "depends_on_payment_days", 1)
		res = self.upload([], inc=[self.inc(0)])
		self.assertIn("Incentive", res["file_error"])
		frappe.db.set_value("Salary Component", ao.INC_COMPONENT, "depends_on_payment_days", 0)
		self.assertTrue(self.upload([], inc=[self.inc(0)])["ok"])

	def test_the_same_person_twice_for_the_same_months_in_one_file_is_refused(self):
		res = self.upload([], loss=[self.loss(0), self.loss(0, what="Damaged goods")])
		self.assertIn("already in this file at row 2 for the same months", self.reason(res, 3))
		res = self.upload([], inc=[self.inc(0, frm=FIRST, to=FIRST), self.inc(0, kind="One-time", frm=FIRST)])
		self.assertIn("already in this file at row 2 for the same months", self.reason(res, 3))

	def test_the_same_person_in_two_different_months_is_allowed(self):
		later = str(add_months(FIRST_DAY, 2))[:7]
		res = self.upload([], inc=[self.inc(0, frm=FIRST, to=FIRST), self.inc(0, frm=later, to=later)])
		self.assertEqual([r["reason"] for r in res["rows"]], [None, None])

	def test_a_person_can_have_a_loan_a_loss_recovery_and_an_incentive_in_one_file(self):
		res = self.upload([loan_cells(self.name(0), "6571", None)], loss=[self.loss(0)], inc=[self.inc(0)])
		self.assertEqual([r["reason"] for r in res["rows"]], [None, None, None])

	def test_nothing_to_bring_in_when_all_three_sheets_are_empty(self):
		res = self.upload([])
		self.assertFalse(res["ok"])
		self.assertIn("There is nothing to bring in", res["file_error"])

	def _live_row(self, comp, emp, start, end, recurring=1, **kw):
		frappe.set_user("Administrator")
		doc = frappe.get_doc({"doctype": AS, "employee": emp, "company": self.w.a, "salary_component": comp, "amount": 1000,
		                      "overwrite_salary_structure_amount": 0, "is_recurring": recurring, **kw,
		                      **({"from_date": start, "to_date": end} if recurring else {"payroll_date": end})})
		doc.insert(ignore_permissions=True)
		doc.submit()
		frappe.db.commit()
		return doc

	def test_a_live_loss_recovery_over_the_same_months_refuses_the_row_and_removes_nothing(self):
		live = self._live_row(ao.LOSS_COMPONENT, self.w.pool[0], add_months(FIRST_DAY, 2), get_last_day(add_months(FIRST_DAY, 6)))
		res = self.upload([], loss=[self.loss(0, left=4, monthly=1500)])
		self.assertIn("already has a Loss Recovery row, {0}".format(live.name), self.reason(res))
		self.assertIn("Cancel that one on its own page", self.reason(res))
		self.assertEqual(frappe.db.get_value(AS, live.name, "docstatus"), 1)

	def test_a_live_incentive_over_the_same_months_refuses_the_row_even_a_one_time_one(self):
		live = self._live_row(ao.INC_COMPONENT, self.w.pool[0], None, get_last_day(FIRST_DAY), recurring=0)
		res = self.upload([], inc=[self.inc(0, frm=FIRST, to=FIRST)])
		self.assertIn("already has a Incentive row, {0}".format(live.name), self.reason(res))

	def test_a_cancelled_a_disabled_and_a_later_row_do_not_block(self):
		a = self._live_row(ao.LOSS_COMPONENT, self.w.pool[0], FIRST_DAY, get_last_day(FIRST_DAY))
		frappe.set_user("Administrator")
		a.cancel()
		b = self._live_row(ao.LOSS_COMPONENT, self.w.pool[1], FIRST_DAY, get_last_day(FIRST_DAY))
		frappe.db.set_value(AS, b.name, "disabled", 1)
		self._live_row(ao.LOSS_COMPONENT, self.w.pool[2], add_months(FIRST_DAY, 10), get_last_day(add_months(FIRST_DAY, 12)))
		frappe.db.commit()
		res = self.upload([], loss=[self.loss(0, left=2, monthly=1000, total=2000, recovered=0), self.loss(1, left=2, monthly=1000, total=2000, recovered=0),
		                            self.loss(2, left=2, monthly=1000, total=2000, recovered=0)])
		self.assertEqual([r["reason"] for r in res["rows"]], [None, None, None])

	def test_a_pending_draft_of_another_batch_blocks_the_same_months(self):
		batch, _res = self.sent_batch(loss=[self.loss(0)])
		res = self.upload([], loss=[self.loss(0)])
		self.assertIn("already has a Loss Recovery row", self.reason(res))

	def test_one_refused_row_on_any_sheet_saves_nothing_on_any_sheet(self):
		res = self.upload([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)], inc=[self.inc(2, kind="Yearly")])
		self.assertEqual((res["ready"], res["refused"]), (2, 1))
		self.assertIsNone(res["batch"])
		self.assertEqual(self.drafts(), [])
		self.assertEqual(self.opening_count(), 0)


class TestOneBatchThreeSheets(OldBalancesCase):
	def test_the_check_lists_the_counts_of_each_sheet_and_the_draft_rows_are_saved(self):
		res = self.upload([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)], inc=[self.inc(2)])
		self.assertEqual([res["sheets"][s]["ready"] for s in ao.SHEETS], [1, 1, 1])
		self.assertEqual((res["owed"], res["loss_total"], res["incentive_total"], res["money_total"]), (10000, 6000, 2000, 16000))
		self.assertEqual(self.opening_count(), 1)
		drafts = self.drafts(res["batch"])
		self.assertEqual(sorted(d.salary_component for d in drafts), ["Incentive", "Loss Recovery"])
		for d in drafts:
			self.assertEqual((d.docstatus, d.get(al.O_STATE), str(d.get(al.O_FIRST))), (0, "Draft", str(FIRST_DAY)))
		self.assertIn("Loans and advances 1, loss recovery 1, incentives 1.", res["log"][0])

	def test_the_second_person_types_two_totals_and_a_wrong_value_in_either_changes_nothing(self):
		batch, _res = self.sent_batch([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)], inc=[self.inc(2, amount=2000, frm=FIRST, to=str(add_months(FIRST_DAY, 2))[:7])])
		self.assertEqual(self.drafts(batch)[0].get(al.O_STATE), "Sent")
		for money, pay in ((10000, 6000), (16000, 0)):          # two wrong tries only: the third wrong one locks the confirmer
			bad = self.confirm(batch, money, incentive=pay)
			self.assertFalse(bad["ok"])
			self.assertIn("does not match", bad["reason"])
		frappe.db.commit()
		self.assertEqual(sorted(d.docstatus for d in self.drafts(batch)), [0, 0])
		self.assertEqual(frappe.db.get_value(DT_, {al.O_BATCH: batch}, "docstatus"), 0)
		ok = self.confirm(batch, 10000 + 6000, incentive=2000 * 3)
		self.assertTrue(ok["ok"], ok)
		self.assertEqual(ok["counts"], {"loans": 1, "loss": 1, "incentives": 1})

	def test_confirm_makes_the_right_additional_salary_rows(self):
		later = str(add_months(FIRST_DAY, 2))[:7]
		batch, _res = self.sent_batch([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1, monthly=1500, left=4)],
		                              inc=[self.inc(2, amount=2000, frm=FIRST, to=later), self.inc(4, kind="One-time", amount=7500, frm=later)])
		res = self.confirm(batch, 2000 * 5 + 1500 * 4, incentive=2000 * 3 + 7500)
		self.assertTrue(res["ok"], res)
		frappe.db.commit()
		loss = frappe.get_doc(AS, {"employee": self.w.pool[1], "salary_component": ao.LOSS_COMPONENT})
		self.assertEqual((loss.docstatus, loss.amount, loss.is_recurring, str(loss.from_date), str(loss.to_date), loss.get(al.O_BATCH), loss.get(al.O_STATE)),
		                 (1, 1500, 1, str(FIRST_DAY), str(get_last_day(add_months(FIRST_DAY, 3))), batch, "Live"))
		monthly = frappe.get_doc(AS, {"employee": self.w.pool[2], "salary_component": ao.INC_COMPONENT})
		self.assertEqual((monthly.docstatus, monthly.amount, monthly.is_recurring, str(monthly.from_date), str(monthly.to_date)),
		                 (1, 2000, 1, str(FIRST_DAY), str(get_last_day(getdate(later + "-01")))))
		once = frappe.get_doc(AS, {"employee": self.w.pool[4], "salary_component": ao.INC_COMPONENT})
		self.assertEqual((once.docstatus, once.amount, once.is_recurring, str(once.payroll_date), once.from_date),
		                 (1, 7500, 0, str(get_last_day(getdate(later + "-01"))), None))
		loan_row = frappe.get_doc(AS, {"employee": self.w.pool[0], "salary_component": "Loan EMI"})
		self.assertEqual((loan_row.docstatus, loan_row.amount), (1, 2000))
		self.assertIn("Loans and advances 1, loss recovery 1, incentives 2.", ok_log(res))

	def test_a_batch_of_a_loss_recovery_alone_goes_through_send_and_confirm(self):
		batch, _res = self.sent_batch(loss=[self.loss(0)])
		res = self.confirm(batch, 6000)
		self.assertTrue(res["ok"], res)
		self.assertEqual(frappe.db.get_value(AS, {"employee": self.w.pool[0], "salary_component": ao.LOSS_COMPONENT}, "docstatus"), 1)

	def test_a_row_that_stops_passing_at_confirm_leaves_everything_pending(self):
		batch, _res = self.sent_batch([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)])
		frappe.set_user("Administrator")
		self._clash = frappe.get_doc({"doctype": AS, "employee": self.w.pool[1], "company": self.w.a, "salary_component": ao.LOSS_COMPONENT,
		                              "amount": 100, "overwrite_salary_structure_amount": 0, "is_recurring": 1, "from_date": FIRST_DAY,
		                              "to_date": get_last_day(FIRST_DAY)})
		self._clash.insert(ignore_permissions=True)
		self._clash.submit()
		frappe.db.commit()
		res = self.confirm(batch, 10000 + 6000)
		self.assertFalse(res["ok"])
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value(DT_, {al.O_BATCH: batch}, "docstatus"), 0)
		self.assertEqual([d.docstatus for d in self.drafts(batch) if d.name != self._clash.name], [0])

	def test_delete_draft_removes_the_additional_salary_drafts_too(self):
		res = self.upload([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)], inc=[self.inc(2)])
		frappe.db.commit()
		frappe.set_user(self.w.hr_user)
		out = ao.delete_draft(res["batch"])
		self.assertEqual(out["deleted"], 3)
		self.assertEqual(self.drafts(), [])
		self.assertEqual(self.opening_count(), 0)

	def test_the_access_log_holds_counts_only_no_name_and_no_amount_per_person(self):
		batch, _res = self.sent_batch([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)], inc=[self.inc(2)])
		self.confirm(batch, 16000, incentive=2000)
		blob = " ".join(frappe.get_all("Access Log", filters={"export_from": DT_, "reference_document": batch}, pluck="filters"))
		for word in (self.name(0), self.name(1), "Stock shortage", "6571", "6572"):
			self.assertNotIn(word, blob)
		self.assertIn('"loss": 1', blob)

	def test_a_loan_approver_who_is_also_a_system_manager_cannot_confirm(self):
		batch, _res = self.sent_batch([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)], inc=[self.inc(2)])
		frappe.set_user("Administrator")
		frappe.get_doc("User", self.w.la_user).add_roles("System Manager")
		try:
			res = self.confirm(batch, 16000, incentive=2000)
		finally:
			frappe.set_user("Administrator")
			frappe.get_doc("User", self.w.la_user).remove_roles("System Manager")
		self.assertFalse(res["ok"], res)
		self.assertIn("System Manager", res["reason"])
		states = frappe.get_all("Additional Salary", filters={al.O_BATCH: batch}, pluck="docstatus")
		self.assertTrue(states)
		self.assertEqual(set(states), {0})                                     # nothing went live
		self.assertTrue(self.confirm(batch, 16000, incentive=2000)["ok"])      # the same person, without the role, can

	def test_the_check_row_holds_no_total_the_confirmer_could_copy(self):
		batch, _res = self.sent_batch([loan_cells(self.name(0), "6571", None)], loss=[self.loss(1)], inc=[self.inc(2)])
		check = frappe.get_all("Access Log", filters={"export_from": DT_, "reference_document": batch, "method": ao.A_CHECK}, pluck="filters")
		self.assertTrue(check)
		blob = " ".join(check)
		for key in ('"total"', '"incentive_total"', '"money_total"'):
			self.assertNotIn(key, blob)


class TestTheDoorOnThePendingRows(OldBalancesCase):
	def pending(self):
		res = self.upload([], loss=[self.loss(0)])
		frappe.db.commit()
		return frappe.get_doc(AS, self.drafts(res["batch"])[0].name), res["batch"]

	def test_nobody_can_submit_change_or_delete_a_pending_row_by_hand(self):
		doc, batch = self.pending()
		frappe.set_user(self.w.hr_user)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(AS, doc.name).submit()
		d = frappe.get_doc(AS, doc.name)
		d.amount = 1
		with self.assertRaises(frappe.PermissionError):
			d.save()
		frappe.set_user(self.w.sm_user)             # a System Manager has the delete right, so only the door can refuse
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc(AS, doc.name)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(AS, doc.name, ["docstatus", "amount"]), (0, 1500))

	def test_clearing_the_batch_id_does_not_turn_it_into_an_ordinary_draft(self):
		doc, batch = self.pending()
		frappe.set_user(self.w.hr_user)
		d = frappe.get_doc(AS, doc.name)
		d.set(al.O_BATCH, "")
		with self.assertRaises(frappe.PermissionError):
			d.submit()

	def test_a_new_row_that_carries_a_batch_id_is_refused_from_outside(self):
		frappe.set_user(self.w.hr_user)
		doc = frappe.get_doc({"doctype": AS, "employee": self.w.pool[0], "company": self.w.a, "salary_component": ao.LOSS_COMPONENT, "amount": 5,
		                      "overwrite_salary_structure_amount": 0, "is_recurring": 1, "from_date": FIRST_DAY, "to_date": get_last_day(FIRST_DAY),
		                      al.O_BATCH: "OB-FAKE-001"})
		with self.assertRaises(frappe.PermissionError):
			doc.insert()

	def test_an_ordinary_loss_recovery_row_is_not_touched_by_the_door(self):
		frappe.set_user(self.w.hr_user)
		doc = frappe.get_doc({"doctype": AS, "employee": self.w.pool[0], "company": self.w.a, "salary_component": ao.LOSS_COMPONENT, "amount": 5,
		                      "overwrite_salary_structure_amount": 0, "is_recurring": 1, "from_date": FIRST_DAY, "to_date": get_last_day(FIRST_DAY)})
		doc.insert()
		self.assertTrue(doc.name)

	def test_the_loan_approver_sees_no_amounts_of_a_batch_that_is_not_theirs(self):
		batch, _res = self.sent_batch(loss=[self.loss(0)])
		frappe.set_user(self.w.la_user)
		view = ao.confirm_view()
		mine = next(b for b in view["batches"] if b["batch"] == batch)
		self.assertNotIn("owed", mine)
		self.assertEqual(mine["counts"], {"loans": 0, "loss": 1, "incentives": 0})


class TestRowsPayrollCannotTake(OldBalancesCase):
	"""Review P2: a row that runs past the day a person leaves, or starts before their salary structure does, is refused at Check."""

	def test_an_active_person_serving_notice_cannot_have_a_row_that_runs_past_the_last_day(self):
		leave = add_months(FIRST_DAY, 1)                                    # the second month: a 4-month row runs past it
		frappe.db.set_value("Employee", self.w.pool[0], "relieving_date", leave, update_modified=False)
		try:
			res = self.upload([], loss=[self.loss(0)])
			self.assertIn("This person leaves on", self.reason(res))
			self.assertIn("Shorten the months", self.reason(res))
			self.assertIsNone(res["batch"])
			self.assertIsNone(self.upload([], loss=[self.loss(0, total=4000, monthly=1000, left=1)])["rows"][0]["reason"])      # a row inside the notice is fine
		finally:
			frappe.db.set_value("Employee", self.w.pool[0], "relieving_date", None, update_modified=False)

	def test_a_salary_structure_that_starts_after_the_first_month_refuses_the_row(self):
		fx.pay(self.w.pool[1], self.w.a, from_date=add_months(FIRST_DAY, 2))
		try:
			res = self.upload([], inc=[self.inc(1)])
			self.assertIn("starts on", self.reason(res))
			self.assertIn("so Payroll cannot take it", self.reason(res))
			self.assertIsNone(res["batch"])
		finally:
			fx.pay(self.w.pool[1], self.w.a)
			frappe.db.commit()


class TestWordingAndLimits(OldBalancesCase):
	def test_a_wrong_incentive_component_is_called_an_earning_not_a_deduction(self):
		frappe.db.set_value("Salary Component", ao.INC_COMPONENT, "type", "Deduction")
		try:
			res = self.upload([], inc=[self.inc(0)])
			self.assertIn("is not an Earning", res["file_error"])
			self.assertNotIn("not a Deduction", res["file_error"])
		finally:
			frappe.db.set_value("Salary Component", ao.INC_COMPONENT, "type", "Earning")

	def test_months_left_on_the_loans_sheet_stops_at_a_hundred_and_twenty(self):
		res = self.upload([loan_cells(self.name(0), "6571", None, left=121)])
		self.assertIn("Months left is 121, which is more than 120", self.reason(res))
		self.assertIsNone(self.upload([loan_cells(self.name(0), "6571", None, left=120)])["rows"][0]["reason"])

	def test_a_site_without_the_new_fields_refuses_a_loss_or_incentive_file_in_plain_words(self):
		from unittest import mock
		with mock.patch.object(ao, "_fields_ready", return_value=False):
			res = self.upload([], loss=[self.loss(0)])
			self.assertFalse(res["ok"])
			self.assertIn("the system update that adds their fields has not been run", res["file_error"])
			self.assertIn("Nothing was saved", res["file_error"])
			self.assertTrue(self.upload([loan_cells(self.name(0), "6571", None)])["ok"])       # loans alone do not need them

	def test_an_hr_managers_own_loss_or_incentive_row_is_refused(self):
		res = self.upload([], loss=[m.loss_row(self.w.hr)], inc=[m.inc_row(self.w.hr)])
		self.assertIn("This is your own record", self.reason(res, sheet="Loss recovery"))
		self.assertIn("This is your own record", self.reason(res, sheet="Incentives"))
		self.assertIsNone(res["batch"])

	def test_a_confirmer_named_only_in_an_incentive_row_cannot_confirm(self):
		batch, _res = self.sent_batch(inc=[m.inc_row(self.w.hrla)])
		res = self.confirm(batch, 0, user=self.w.hrla_user, incentive=2000)
		self.assertFalse(res["ok"])
		self.assertIn("You are in this batch", res["reason"])
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value(AS, {al.O_BATCH: batch}, "docstatus"), 0)


class TestPendingRowsAreHiddenFromEveryone(OldBalancesCase):
	"""User decision 12 Dec: a pending row is read by nobody but the Administrator, even an HR Manager who is also a Loan Approver."""

	def setUp(self):
		super().setUp()
		res = self.upload([], loss=[self.loss(0)])
		frappe.db.commit()
		self.pending = self.drafts(res["batch"])[0].name
		frappe.set_user("Administrator")
		self.ordinary = frappe.get_doc({"doctype": AS, "employee": self.w.pool[1], "company": self.w.a, "salary_component": ao.LOSS_COMPONENT,
		                                "amount": 5, "overwrite_salary_structure_amount": 0, "is_recurring": 1, "from_date": FIRST_DAY,
		                                "to_date": get_last_day(FIRST_DAY)}).insert(ignore_permissions=True).name
		frappe.db.commit()
		frappe.set_user(self.w.hrla_user)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete(AS, {"name": self.ordinary})
		frappe.db.commit()
		super().tearDown()

	def test_the_list_does_not_show_it_and_still_shows_an_ordinary_row(self):
		names = frappe.get_list(AS, filters={"employee": ["in", self.everyone]}, pluck="name")
		self.assertNotIn(self.pending, names)
		self.assertIn(self.ordinary, names)

	def test_opening_it_by_name_is_refused_and_an_ordinary_row_opens(self):
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(AS, self.pending).check_permission("read")
		frappe.get_doc(AS, self.ordinary).check_permission("read")

	def test_the_rest_read_is_refused(self):
		import frappe.client
		with self.assertRaises(frappe.PermissionError):
			frappe.client.get(AS, name=self.pending)
		self.assertEqual(frappe.client.get(AS, name=self.ordinary)["name"], self.ordinary)

	def test_the_count_leaves_it_out(self):
		import frappe.client
		self.assertEqual(frappe.client.get_count(AS, filters={"name": self.pending}), 0)
		self.assertEqual(frappe.client.get_count(AS, filters={"name": self.ordinary}), 1)

	def test_the_report_view_leaves_it_out(self):
		import json
		from frappe.desk import reportview
		for name, want in ((self.pending, 0), (self.ordinary, 1)):
			frappe.local.form_dict = frappe._dict(doctype=AS, fields=json.dumps(["name", "amount"]), filters=json.dumps([["name", "=", name]]))
			got = reportview.get()
			self.assertEqual(len(got["values"]) if got else 0, want)

	def test_the_administrator_and_the_import_page_still_see_it(self):
		frappe.set_user("Administrator")
		self.assertIn(self.pending, frappe.get_list(AS, filters={"name": self.pending}, pluck="name"))
		frappe.set_user(self.w.hr_user)
		self.assertEqual(len(ao._batch_rows(frappe.db.get_value(AS, self.pending, al.O_BATCH))), 1)

	def test_once_live_it_is_an_ordinary_row_again(self):
		batch = frappe.db.get_value(AS, self.pending, al.O_BATCH)
		frappe.set_user(self.w.hr_user)
		self.assertTrue(ao.send_batch(batch)["ok"])
		frappe.db.commit()
		self.assertTrue(self.confirm(batch, 6000)["ok"])
		frappe.set_user(self.w.hrla_user)
		self.assertIn(self.pending, frappe.get_list(AS, filters={"name": self.pending}, pluck="name"))

	def test_a_version_of_the_submit_holds_no_amount(self):
		from unittest import mock
		batch = frappe.db.get_value(AS, self.pending, al.O_BATCH)
		with mock.patch.object(frappe, "in_test", False):           # the test runner switches Version rows off; production does not
			frappe.set_user(self.w.hr_user)
			ao.send_batch(batch)
			frappe.db.commit()
			self.assertTrue(self.confirm(batch, 6000)["ok"])
			frappe.db.commit()
		changed = set()
		for data in frappe.get_all("Version", filters={"ref_doctype": AS, "docname": self.pending}, pluck="data"):
			changed |= {c[0] for c in frappe.parse_json(data).get("changed", [])}
		self.assertTrue(changed, "the submit should have left a Version, or this test proves nothing")
		self.assertNotIn("amount", changed)


class TestTheTemplate(OldBalancesCase):
	def download(self):
		frappe.set_user(self.w.hr_user)
		ao.template()
		return frappe.response["filecontent"]

	def test_the_template_has_the_read_me_the_lists_the_date_checks_and_the_check_formulas_and_no_rows(self):
		wb = load_workbook(io.BytesIO(self.download()))
		self.assertEqual(wb.sheetnames, ["Read me", "Loans and advances", "Loss recovery", "Incentives"])
		read_me = " ".join(str(c.value) for r in wb["Read me"].iter_rows() for c in r if c.value)
		self.assertIn("Incentives paid out: the Amount each month x the number of months of every incentive", read_me)
		loans = wb["Loans and advances"]
		self.assertEqual(loans["C1"].value, "Employee ID (only if no device ID)")
		self.assertEqual(loans["D1"].value, "Kind\n(Loan / Advance)")
		lists = {str(v.sqref): v.formula1 for v in loans.data_validations.dataValidation if v.type == "list"}
		self.assertEqual(lists["D2:D1001"], '"Loan,Advance"')
		self.assertEqual(lists["K2:K1001"], '"Yes,No"')
		self.assertTrue(any(v.type == "date" for v in loans.data_validations.dataValidation))
		self.assertIn("G2*I2=J2", loans["M2"].value)
		self.assertIn("F2-G2=J2", wb["Loss recovery"]["L2"].value)
		self.assertEqual(wb["Incentives"]["I1"].value, "Notes")
		for ws in wb.worksheets[1:]:
			self.assertIsNone(ws["A2"].value, ws.title)

	def test_the_blank_template_comes_back_as_nothing_to_bring_in(self):
		res = self.upload(None, raw=self.download())
		self.assertFalse(res["ok"])
		self.assertIn("There is nothing to bring in", res["file_error"])

	def test_the_real_template_filled_in_by_hand_is_read(self):
		"""The reader and the writer share one list of headers; this fills the real download to prove they agree."""
		wb = load_workbook(io.BytesIO(self.download()))
		for sheet, values in (("Loans and advances", [self.name(0), 6571, None, "Loan", date(2026, 8, 1), 20000, 2000, 5, 5, 10000, "Yes"]),
		                      ("Loss recovery", [self.name(1), 6572, None, "Stock shortage", date(2026, 10, 15), 9000, 3000, 1500, 4, 6000]),
		                      ("Incentives", [self.name(2), 6573, None, "Fixed by contract", "Monthly", 2000, FIRST, FIRST])):
			for j, v in enumerate(values, 1):                    # row 2: the Check formulas fill the rows below, so append() would land at the end
				wb[sheet].cell(row=2, column=j, value=v)
		buf = io.BytesIO()
		wb.save(buf)
		res = self.upload(None, raw=buf.getvalue())
		self.assertTrue(res["ok"], res)
		self.assertEqual([r["reason"] for r in res["rows"]], [None, None, None])
		self.assertIsNotNone(res["batch"])

	def test_only_an_hr_manager_may_download_it(self):
		for user in (self.w.la_user, self.w.e1_user, "Guest"):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError):
				ao.template()


DT_ = "Employee Advance"


def ok_log(res):
	return " ".join(res["log"])
