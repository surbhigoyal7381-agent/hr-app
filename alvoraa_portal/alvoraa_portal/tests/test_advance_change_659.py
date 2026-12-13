"""ALV-659: HR changes the monthly amount of a running loan, advance or loss recovery.

Piece A is a deduction row nobody owns. Piece B is a request (portal loan or advance, or a live old loan), whose
page, one-loan rule, owed list and leaver balance must read the NEW schedule.
"""

from datetime import timedelta
from unittest.mock import patch

import frappe
from frappe.model.document import Document
from frappe.utils import add_months, flt, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_change as ac
from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal.tests import fixtures_043 as f43
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_hr_payroll_095 import HrCase

DT, AS = "Employee Advance", "Additional Salary"
LOSS = "A659 Loss Recovery"
NOTE = "Agreed by Mr Rao on 5 Dec"


class ChangeCase(HrCase):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Notification Log", {"document_type": DT})
		self.addCleanup(frappe.db.delete, "Notification Log", {"document_type": DT})
		f43.salary_component(LOSS, "Deduction")
		self.this = get_first_day(nowdate())
		self.nxt = add_months(self.this, 1)
		self.addCleanup(self._clean)

	def _clean(self):
		frappe.set_user("Administrator")
		frappe.db.delete(AS, {"employee": self.w.e1, "salary_component": LOSS})
		frappe.db.delete("Salary Slip", {"name": ["in", ["A659-SLIP-TEST", "A659-SLIP-OLD"]]})
		frappe.db.commit()

	# ── builders ──
	def running_loan(self, paid=2, method=al.REDUCING):
		"""Ravi's loan: 30,000 over 6 months, EMI 5,176 on the reducing balance, `paid` months already over."""
		fx.dtc_policy(**{al.P_METHOD: method})
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.approve(name)
		self.as_hr()
		self.docs_received(name)
		al.create_deduction(name, self.month)
		row = frappe.db.get_value(DT, name, al.DEDUCTION)
		first = add_months(self.this, -paid)
		frappe.db.set_value(AS, row, {"from_date": first, "to_date": get_last_day(add_months(first, 5))})
		return name, row

	def slip(self, month_start, docstatus=1, name="A659-SLIP-TEST"):
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "posting_date": get_last_day(month_start), "start_date": month_start,
		                      "end_date": get_last_day(month_start), "currency": "INR", "exchange_rate": 1})
		doc.name = name
		doc.db_insert()
		frappe.db.set_value("Salary Slip", doc.name, "docstatus", docstatus, update_modified=False)

	def plain_row(self, component=LOSS, amount=3000, months=6, back=2, **kw):
		"""A recurring deduction nobody owns, `back` months into its run."""
		frappe.set_user("Administrator")
		first = add_months(self.this, -back)
		row = frappe.get_doc({"doctype": AS, "employee": self.w.e1, "company": fx.COMPANY_A, "salary_component": component,
		                      "amount": amount, "is_recurring": 1, "from_date": first,
		                      "to_date": get_last_day(add_months(first, months - 1)),
		                      "overwrite_salary_structure_amount": 0, **kw}).insert()
		row.submit()
		self.as_hr()
		return row.name

	def live_rows(self, component="Loan EMI"):
		return frappe.get_all(AS, filters={"employee": self.w.e1, "salary_component": component, "docstatus": 1, "disabled": 0},
		                      fields=["name", "amount", "is_recurring", "from_date", "to_date", "payroll_date"],
		                      order_by="is_recurring desc, from_date")

	def request(self, name):
		return frappe.get_doc(DT, name)

	def loan_on(self, name, on):
		"""The loan row as the page, the one-loan rule and the owed list read it, on a chosen day."""
		doc = self.request(name)
		d = frappe.get_doc(AS, doc.get(al.DEDUCTION))
		return al._loan_row(doc, {d.name: d}, getdate(on))

	def change(self, doctype, name, **kw):
		kw.setdefault("note", NOTE)
		return ac.change(doctype, name, **kw)


class TestWorkedExample(ChangeCase):
	def test_ravi_30000_over_6_months_two_paid_spread_over_8(self):
		"""The assessment's example: owed 20,704 over 8 months is 2,588; the page says 2 of 10; the loan stays open."""
		name, old = self.running_loan(paid=2)
		before = self.loan_on(name, nowdate())
		self.assertEqual((before["paid"], before["owed"], before["emi"]), (2, 4 * 5176, 5176))
		out = self.change(DT, name, months=8)
		self.assertEqual((out["owed"], out["emi"], out["months"], out["final"]), (20704, 2588, 8, 0))
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 1)
		(new,) = self.live_rows()
		self.assertEqual((new.name, new.amount, new.is_recurring), (out["new_row"], 2588, 1))
		self.assertEqual(getdate(new.from_date), self.nxt)
		self.assertEqual(getdate(new.to_date), get_last_day(add_months(self.nxt, 7)))
		s = self.request(name)
		self.assertEqual((s.get(al.DEDUCTION), flt(s.get(al.EMI)), s.get(al.MONTHS), s.get(al.O_PAID), flt(s.get(al.FINAL))),
		                 (new.name, 2588, 10, 2, 0))
		self.assertEqual(str(s.get(al.CHANGED_ON)), nowdate())
		# the page, as Ravi reads it
		frappe.set_user(self.w.e1_user)
		(card,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual((card["paid_months"], card["months"], card["emi"], card["owed"], card["changed"]), (2, 10, 2588, 20704, True))
		self.assertEqual(card["last_month"], str(get_last_day(add_months(self.nxt, 7))))
		self.as_hr()
		# the one-loan rule: open on the old last month's next day, closed only after the new end
		old_end = get_last_day(add_months(self.this, 3))
		self.assertEqual([x["name"] for x in al.open_loans(self.w.e1, today=add_months(old_end, 1))], [name])
		self.assertEqual(al.open_loans(self.w.e1, today=add_months(get_last_day(add_months(self.nxt, 7)), 1)), [])
		# the owed-today list and the leaver balance read the same row
		(row,) = [r for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name]
		self.assertEqual((row.loan["paid"], row.loan["owed"]), (2, 20704))

	def test_preview_writes_nothing_and_says_the_same_numbers(self):
		name, old = self.running_loan(paid=2)
		out = ac.preview(DT, name, months=8)
		self.assertEqual((out["owed"], out["emi"], out["months"], out["paid"]), (20704, 2588, 8, 2))
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.assertEqual(len(self.live_rows()), 1)
		self.assertFalse(self.request(name).get(al.CHANGED_ON))

	def test_the_bell_notice_goes_to_the_employee_only_and_the_portal_bell_finds_it(self):
		name, _old = self.running_loan(paid=2)
		out = self.change(DT, name, months=8)
		text = "Your monthly amount is now ₹2,588, ending in %s." % al._month_label(out["last_month"])
		mine = [(r.for_user, r.subject) for r in frappe.get_all("Notification Log", filters={"document_type": DT, "document_name": name},
		                                                         fields=["for_user", "subject"])
		        if r.subject.startswith(al.N_CHANGED_PREFIX)]
		self.assertEqual(mine, [(self.w.e1_user, text)])
		self.assertTrue(al.is_notice_text(text) and al.is_employee_notice(text))
		self.assertFalse(al.is_notice_text("Your monthly salary is now higher."))


class TestSplit(ChangeCase):
	def test_an_uneven_split_puts_the_rest_in_a_one_time_row_in_the_last_month(self):
		name, _old = self.running_loan(paid=2)
		out = self.change(DT, name, months=7)          # 20,704 / 7 = 2,957.7: 6 months of 2,958, then 2,956
		self.assertEqual((out["emi"], out["months"], out["final"]), (2958, 7, 20704 - 2958 * 6))
		recurring, one_time = self.live_rows()
		self.assertEqual((recurring.amount, getdate(recurring.to_date)), (2958, get_last_day(add_months(self.nxt, 5))))
		self.assertEqual((one_time.amount, getdate(one_time.payroll_date)), (2956, add_months(self.nxt, 6)))
		self.assertEqual(one_time.name, out["last_month_row"])
		s = self.request(name)
		self.assertEqual((s.get(al.MONTHS), flt(s.get(al.FINAL))), (9, 2956))
		# every rupee is on the page and on the slips
		self.assertEqual(self.loan_on(name, nowdate())["owed"], 20704)
		self.assertEqual(sum(flt(r.amount) * (6 if r.is_recurring else 1) for r in self.live_rows()), 20704)
		# the last month is the one-time row's month: still open, still owing 2,956, then fully paid
		last = get_last_day(add_months(self.nxt, 6))
		on_last = self.loan_on(name, last)
		self.assertEqual((on_last["owed"], on_last["closed"], getdate(on_last["last_month"])), (2956, False, last))
		after = self.loan_on(name, last + timedelta(days=1))
		self.assertEqual((after["owed"], after["paid"], after["closed"]), (0, 9, True))

	def test_the_owed_list_still_shows_a_loan_in_its_odd_last_month(self):
		"""The recurring row ended last month, but 2,956 is still owed in the last month: the list must not drop it."""
		name, _old = self.running_loan(paid=2)
		self.change(DT, name, months=7)
		in_last_month = add_months(self.nxt, 6).replace(day=10)
		with patch.object(ao, "nowdate", return_value=str(in_last_month)):
			(row,) = [r for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name]
		self.assertEqual((row.loan["owed"], row.loan["closed"]), (2956, False))
		with patch.object(ao, "nowdate", return_value=str(add_months(in_last_month, 1))):
			self.assertEqual([r for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name], [])

	def test_an_amount_gives_whole_months_and_the_rest_in_one_more(self):
		name, _old = self.running_loan(paid=2)
		out = self.change(DT, name, amount=3000)       # 20,704 = 6 x 3,000 + 2,704
		self.assertEqual((out["emi"], out["months"], out["final"]), (3000, 7, 2704))
		self.assertEqual([flt(r.amount) for r in self.live_rows()], [3000, 2704])

	def test_the_amount_can_go_up(self):
		name, _old = self.running_loan(paid=2)
		out = self.change(DT, name, amount=5176)       # the same amount is allowed: 4 x 5,176 exactly
		self.assertEqual((out["emi"], out["months"], out["final"]), (5176, 4, 0))
		self.assertEqual(self.loan_on(name, nowdate())["owed"], 20704)

	def test_one_month_clears_the_balance_and_too_many_months_is_refused(self):
		name, _old = self.running_loan(paid=2)
		self.refused(lambda: ac.preview(DT, name, months=1), "more than the")      # one month is a big rise: refused (F4)
		self.refused(lambda: ac.preview(DT, name, months=30000), "must be from 1 to")
		self.refused(lambda: ac.preview(DT, name), "not both and not neither")
		self.refused(lambda: ac.preview(DT, name, months=3, amount=100), "not both and not neither")
		self.refused(lambda: ac.preview(DT, name, amount=100.5), "whole number of rupees")


class TestStartMonth(ChangeCase):
	def test_this_month_is_allowed_when_no_slip_covers_it(self):
		name, _old = self.running_loan(paid=2)
		out = self.change(DT, name, months=8, start=str(self.this)[:7])
		(new,) = self.live_rows()
		self.assertEqual(getdate(new.from_date), self.this)
		self.assertEqual(getdate(out["last_month"]), get_last_day(add_months(self.this, 7)))

	def test_this_month_is_refused_when_a_slip_covers_it(self):
		name, old = self.running_loan(paid=2)
		self.slip(add_months(self.this, -1), name="A659-SLIP-OLD")
		self.slip(self.this)
		msg = self.refused(lambda: self.change(DT, name, months=8, start=str(self.this)[:7]), "already submitted")
		self.assertIn("Choose next month", msg)
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.assertEqual(len(self.live_rows()), 1)

	def test_next_month_after_this_months_slip_counts_this_month_as_paid(self):
		name, _old = self.running_loan(paid=2)
		self.slip(add_months(self.this, -1), name="A659-SLIP-OLD")
		self.slip(self.this)
		out = self.change(DT, name, months=3)          # Oct, Nov over, this month's slip made: 3 paid, 3 x 5,176 left
		self.assertEqual((out["paid"], out["owed"], out["emi"]), (3, 3 * 5176, 5176))
		self.assertEqual(self.request(name).get(al.O_PAID), 3)

	def test_only_this_month_or_next(self):
		name, _old = self.running_loan(paid=2)
		self.refused(lambda: ac.preview(DT, name, months=3, start=str(add_months(self.this, -1))[:7]), "this month or next month")
		self.refused(lambda: ac.preview(DT, name, months=3, start=str(add_months(self.this, 2))[:7]), "this month or next month")


class TestDraftSlip(ChangeCase):
	def test_a_draft_slip_for_this_month_stops_the_change_and_the_preview(self):
		name, old = self.running_loan(paid=2)
		self.slip(self.this, docstatus=0)
		for fn in (lambda: self.change(DT, name, months=8), lambda: ac.preview(DT, name, months=8)):
			msg = self.refused(fn, "A draft salary slip for")
			self.assertIn("Submit it or delete it first", msg)
			self.assertIn("Ramesh", msg)
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.assertEqual([r.name for r in self.live_rows()], [old])

	def test_a_draft_slip_for_another_month_does_not_stop_it(self):
		name, _old = self.running_loan(paid=2)
		self.slip(add_months(self.this, -1), docstatus=0)
		self.assertEqual(ac.preview(DT, name, months=8)["emi"], 2588)


class TestSmallNumbers(ChangeCase):
	def test_a_month_count_that_does_not_work_is_not_given_a_wrong_cure(self):
		row = self.plain_row(LOSS, amount=2, months=3, back=0)       # 6 owed: 5 months would need 2 x 4 = 8
		msg = self.refused(lambda: ac.preview(AS, row, months=5), "does not work for")
		self.assertIn("Choose fewer months", msg)
		self.assertNotIn("or fewer", msg)

	def test_nan_and_inf_are_refused_in_plain_words(self):
		name, _old = self.running_loan(paid=2)
		for bad in ("nan", "inf", "-inf"):
			self.refused(lambda: ac.preview(DT, name, amount=bad), "whole number of rupees")


class TestRefusals(ChangeCase):
	def test_only_an_hr_manager_of_the_company_and_the_refusal_is_logged(self):
		name, old = self.running_loan(paid=2)
		for user in (self.w.hu_user, self.w.la_user, self.w.e1_user, self.w.e2_user):
			frappe.set_user(user)
			self.refused(lambda: self.change(DT, name, months=8), "you are not the HR Manager", frappe.PermissionError)
			self.refused(lambda: ac.preview(DT, name, months=8), "you are not the HR Manager", frappe.PermissionError)
		self.as_hr()
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.assertFalse(self.request(name).get(al.CHANGED_ON))
		with patch.object(ac.access, "log_refusal") as log:
			frappe.set_user(self.w.hu_user)
			self.refused(lambda: self.change(DT, name, months=8), exc=frappe.PermissionError)
		self.assertEqual(log.call_args.args[:2], ("ALV-659", "change_monthly_amount"))

	def test_a_person_of_another_company_is_refused(self):
		name, _old = self.running_loan(paid=2)
		frappe.set_user(self.w.e3_user)
		self.refused(lambda: self.change(DT, name, months=8), exc=frappe.PermissionError)

	def test_the_note_is_required_and_nothing_is_written_without_it(self):
		name, old = self.running_loan(paid=2)
		for bad in ("", "   ", None, "x" * 141):
			self.refused(lambda: ac.change(DT, name, bad, months=8), "Write who in management agreed")
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)

	def test_a_finished_loan_a_switched_off_row_and_a_second_press_are_refused(self):
		name, old = self.running_loan(paid=6)           # every month is over
		self.refused(lambda: self.change(DT, name, months=3), "Nothing is left to collect")
		name2, old2 = self.running_loan(paid=2)
		self.change(DT, name2, months=8)
		self.assertEqual(frappe.db.get_value(AS, old2, "disabled"), 1)
		self.refused(lambda: self.change(AS, old2, months=3), "not a running deduction")
		self.assertEqual(self.request(name2).get(al.DEDUCTION) in [r.name for r in self.live_rows()], True)
		self.assertNotIn(old2, [r.name for r in self.live_rows()])

	def test_your_own_loan_is_for_another_hr_manager(self):
		frappe.set_user(self.w.hr_user)
		name = al.send_request("Loan", "Medical", 30000, 6)["name"]
		self.approve(name)
		self.as_hr()
		frappe.db.set_value("Employee Advance", name, al.DEDUCTION, None)
		self.refused(lambda: self.change(DT, name, months=3), "your own", frappe.PermissionError)

	def test_a_leaver_is_refused_and_a_schedule_past_the_relieving_date_is_refused(self):
		name, old = self.running_loan(paid=2)
		relieving = get_last_day(add_months(self.this, 4))
		frappe.db.set_value("Employee", self.w.e1, "relieving_date", relieving)
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, "relieving_date", None)
		msg = self.refused(lambda: self.change(DT, name, months=8), "leaves on")
		self.assertIn("Choose fewer months", msg)
		ac.preview(DT, name, months=4)                  # ends inside the notice period: fine
		frappe.db.set_value("Employee", self.w.e1, "status", "Left")
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, "status", "Active")
		self.refused(lambda: self.change(DT, name, months=3), "no longer an active employee")
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)

	def test_a_declined_or_unaccepted_request_has_nothing_to_change(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.as_hr()
		self.refused(lambda: ac.preview(DT, name, months=3), "not an approved, accepted")

	def test_the_fields_are_the_systems_alone(self):
		for f in (al.FINAL, al.CHANGED_ON, al.O_PAID):
			self.assertIn(f, al.SERVER_FIELDS)
		name, _old = self.running_loan(paid=2)
		doc = self.request(name)
		frappe.set_user(self.w.la_user)
		doc.set(al.FINAL, 1)
		self.refused(doc.save, "filled in by the system")


class TestTheDocumentsReminder(ChangeCase):
	def test_hr_is_not_told_to_return_the_documents_before_the_odd_last_month_is_paid(self):
		name, _old = self.running_loan(paid=2)
		frappe.db.set_value(DT, name, {al.DOCS: 1, al.DOCS_ON: nowdate()})
		self.change(DT, name, months=7)                # recurring row ends in month 6; 2,956 is still due in month 7
		reminder = "loan_repaid_" + name

		def ids_on(day):
			with patch.object(al, "nowdate", return_value=str(day)):
				return [r["id"] for r in al.hr_home_rows(self.w.hr_user)]
		in_odd_month = add_months(self.nxt, 6).replace(day=10)
		self.assertNotIn(reminder, ids_on(add_months(self.nxt, 5).replace(day=10)))
		self.assertNotIn(reminder, ids_on(in_odd_month))
		self.assertIn(reminder, ids_on(add_months(in_odd_month, 1)))


class TestPieceA(ChangeCase):
	def test_a_loss_recovery_row_is_changed_and_commented(self):
		row = self.plain_row(LOSS, amount=3000, months=6, back=2)    # 6 x 3,000, 2 over: 12,000 owed
		out = self.change(AS, row, months=4)
		self.assertEqual((out["owed"], out["emi"], out["months"]), (12000, 3000, 4))
		self.assertEqual(frappe.db.get_value(AS, row, "disabled"), 1)
		(new,) = self.live_rows(LOSS)
		self.assertEqual((new.amount, getdate(new.from_date)), (3000, self.nxt))
		self.assertEqual(getdate(new.to_date), get_last_day(add_months(self.nxt, 3)))
		for name in (row, new.name):
			text = " ".join(c.content for c in frappe.get_all("Comment", filters={"reference_doctype": AS, "reference_name": name}, fields=["content"]))
			self.assertIn(NOTE, text)
			self.assertIn(self.w.hr_user, text)
		self.assertFalse(frappe.get_all("Notification Log", filters={"document_type": DT}))     # no request, no bell

	def test_a_smaller_amount_on_a_loss_recovery_with_a_remainder_and_a_second_change(self):
		row = self.plain_row(LOSS, amount=3000, months=6, back=2)
		self.change(AS, row, amount=2500)               # 12,000 = 4 x 2,500 + 2,000
		recurring, one_time = self.live_rows(LOSS)
		self.assertEqual((recurring.amount, one_time.amount), (2500, 2000))
		# a second change takes the closing row with it and still owes every rupee
		out = self.change(AS, recurring.name, months=6)
		self.assertEqual((out["owed"], out["emi"]), (12000, 2000))
		self.assertEqual([flt(r.amount) for r in self.live_rows(LOSS)], [2000])

	def test_a_plain_loan_emi_row_made_by_hand_is_changed(self):
		row = self.plain_row("Loan EMI", amount=5000, months=4, back=1)
		out = self.change(AS, row, months=3)
		self.assertEqual((out["owed"], out["emi"], out["final"]), (15000, 5000, 0))

	def test_a_row_that_a_request_owns_is_changed_on_the_request(self):
		name, old = self.running_loan(paid=2)
		msg = self.refused(lambda: self.change(AS, old, months=8), "belongs to the request")
		self.assertIn(name, msg)

	def test_a_one_time_row_has_no_monthly_amount(self):
		frappe.set_user("Administrator")
		row = frappe.get_doc({"doctype": AS, "employee": self.w.e1, "company": fx.COMPANY_A, "salary_component": LOSS,
		                      "amount": 900, "payroll_date": self.nxt, "overwrite_salary_structure_amount": 0}).insert()
		row.submit()
		self.as_hr()
		self.refused(lambda: ac.preview(AS, row.name, months=3), "one-time deduction")

	def test_an_earning_is_not_changed_here(self):
		frappe.set_user("Administrator")
		first = add_months(self.this, -1)
		row = frappe.get_doc({"doctype": AS, "employee": self.w.e1, "company": fx.COMPANY_A, "salary_component": fx.EARNING,
		                      "amount": 100, "is_recurring": 1, "from_date": first, "to_date": get_last_day(add_months(first, 3)),
		                      "overwrite_salary_structure_amount": 0}).insert()
		row.submit()
		self.addCleanup(lambda: frappe.db.delete(AS, {"name": row.name}))
		self.as_hr()
		self.refused(lambda: ac.preview(AS, row.name, months=2), "not a deduction")

	def test_a_wrong_doctype_is_refused_and_never_picks_code(self):
		self.refused(lambda: ac.preview("User", "Administrator", months=2), "cannot be changed here", frappe.PermissionError)


class TestOldLoan174(ChangeCase):
	def live_old_loan(self, row_months=6):
		"""A live old loan, 6 months left of 10, EMI 3,000, deduction from 2 months back (so 2 of the 6 are over)."""
		frappe.set_user("Administrator")
		first = add_months(self.this, -2)
		row = frappe.get_doc({"doctype": AS, "employee": self.w.e1, "company": fx.COMPANY_A, "salary_component": "Loan EMI",
		                      "amount": 3000, "is_recurring": 1, "from_date": first, "to_date": get_last_day(add_months(first, row_months - 1)),
		                      "overwrite_salary_structure_amount": 0}).insert()
		row.submit()
		doc = frappe.get_doc({"doctype": DT, "employee": self.w.e1, "company": fx.COMPANY_A, "posting_date": "2026-01-05",
		                      "purpose": "Old loan", "advance_amount": 30000, "repay_unclaimed_amount_from_salary": 0,
		                      al.KIND: "Loan", al.EMI: 3000, al.MONTHS: 4 + row_months, al.OPENING: 1, al.O_BATCH: "OB-T659",
		                      al.O_STATE: al.DRAFT, al.O_PAID: 4, al.O_LEFT: row_months, al.O_FIRST: first})
		doc.flags.alvoraa_opening_import = True
		doc.insert()
		doc.flags.alvoraa_opening_confirm = True
		doc.set(al.DEDUCTION, row.name)
		doc.set(al.O_STATE, al.LIVE)
		doc.flags.ignore_permissions = True
		doc.submit()
		self.as_hr()
		return doc.name, row.name

	def test_an_old_loan_gets_the_new_schedule_and_keeps_its_paid_months(self):
		name, old = self.live_old_loan()
		before = self.loan_on(name, nowdate())
		self.assertEqual((before["paid"], before["owed"], before["months"]), (6, 12000, 10))
		out = self.change(DT, name, months=6)          # 12,000 over 6 = 2,000
		self.assertEqual((out["emi"], out["months"], out["paid"]), (2000, 6, 6))
		s = self.request(name)
		self.assertEqual((s.get(al.O_PAID), s.get(al.O_LEFT), s.get(al.MONTHS), flt(s.get(al.EMI))), (6, 6, 12, 2000))
		after = self.loan_on(name, nowdate())
		self.assertEqual((after["paid"], after["months"], after["owed"]), (6, 12, 12000))
		self.assertEqual(getdate(after["last_month"]), get_last_day(add_months(self.nxt, 5)))
		(row,) = [r for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name]
		self.assertEqual(row.loan["owed"], 12000)
		frappe.set_user(self.w.e1_user)
		(card,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertTrue(card["opening"] and card["changed"])
		self.assertEqual((card["paid_months"], card["months"], card["emi"]), (6, 12, 2000))

	def test_an_old_loan_that_is_not_live_is_refused(self):
		name, _row = self.live_old_loan()
		frappe.db.set_value(DT, name, al.O_STATE, al.SENT)
		self.refused(lambda: ac.preview(DT, name, months=3), "not live yet")


class TestPortalAdvance(ChangeCase):
	def test_an_advance_taken_in_one_go_can_be_spread_over_months(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		self.as_hr()
		al.create_deduction(name, self.month)           # a one-off Advance Recovery row, this month
		(old,) = self.live_rows("Advance Recovery")
		out = self.change(DT, name, months=3)          # no slip yet: nothing is taken yet, so 5,000 is all still owed
		self.assertEqual((out["owed"], out["emi"], out["months"], out["final"]), (5000, 1667, 3, 5000 - 1667 * 2))
		self.assertEqual(frappe.db.get_value(AS, old.name, "disabled"), 1)
		rows = self.live_rows("Advance Recovery")
		self.assertEqual([flt(r.amount) for r in rows], [1667, 1666])
		s = self.request(name)
		self.assertEqual((s.get(al.MONTHS), flt(s.get(al.FINAL)), s.get(al.KIND)), (3, 1666, "Advance"))
		frappe.set_user(self.w.e1_user)
		(card,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual((card["months"], card["paid_months"], card["owed"], card["changed"]), (3, 0, 5000, True))
		self.as_hr()
		# an advance never blocks a loan: only a Loan is an "open loan"
		self.assertEqual(al.open_loans(self.w.e1), [])

	def test_a_one_time_advance_whose_month_is_over_has_nothing_left(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		self.as_hr()
		al.create_deduction(name, self.month)
		(old,) = self.live_rows("Advance Recovery")
		frappe.db.set_value(AS, old.name, "payroll_date", add_months(self.this, -2))
		self.refused(lambda: self.change(DT, name, months=3), "Nothing is left to collect")


class TestTheRulesOf095StillHold(ChangeCase):
	def test_cancelling_the_new_row_lets_go_of_the_request_and_create_deduction_will_not_remake_the_old_schedule(self):
		name, _old = self.running_loan(paid=2)
		out = self.change(DT, name, months=8)
		frappe.set_user("Administrator")
		frappe.get_doc(AS, out["new_row"]).cancel()      # release_deduction clears the link
		self.as_hr()
		self.assertFalse(self.request(name).get(al.DEDUCTION))
		msg = self.refused(lambda: al.create_deduction(name, self.month), "changed this request's monthly amount")
		self.assertIn("Nothing was changed", msg)
		self.assertEqual(len(self.live_rows()), 0)

	def test_the_new_row_cannot_be_amended(self):
		name, _old = self.running_loan(paid=2)
		out = self.change(DT, name, months=8)
		frappe.set_user("Administrator")
		frappe.get_doc(AS, out["new_row"]).cancel()
		amended = frappe.copy_doc(frappe.get_doc(AS, out["new_row"]))
		amended.docstatus, amended.amended_from = 0, out["new_row"]
		self.refused(amended.insert, "cannot be amended")

	def test_the_slip_and_the_report_still_read_one_set_of_rows(self):
		name, _old = self.running_loan(paid=2)
		self.change(DT, name, months=7)
		start, end = self.nxt, get_last_day(self.nxt)
		self.assertEqual(al.loan_amount(self.w.e1, start, end), 2958)
		last = add_months(self.nxt, 6)
		self.assertEqual(al.loan_amount(self.w.e1, last, get_last_day(last)), 2956)
		self.assertEqual(al.loan_amount(self.w.e1, self.this, get_last_day(self.this)), 0)   # the old row no longer counts


class TestAllOrNothing(ChangeCase):
	def test_when_the_request_cannot_be_updated_the_old_row_is_still_running_and_nothing_new_exists(self):
		name, old = self.running_loan(paid=2)
		with patch.object(ac, "_point_request", side_effect=frappe.ValidationError("boom")):
			self.refused(lambda: self.change(DT, name, months=7))
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.assertEqual([r.name for r in self.live_rows()], [old])
		s = self.request(name)
		self.assertEqual((s.get(al.DEDUCTION), flt(s.get(al.EMI)), s.get(al.MONTHS)), (old, 5176, 6))
		subjects = frappe.get_all("Notification Log", filters={"document_type": DT, "document_name": name}, pluck="subject")
		self.assertEqual([x for x in subjects if x.startswith(al.N_CHANGED_PREFIX)], [])

	def test_when_the_closing_row_fails_the_first_new_row_is_gone_too(self):
		name, old = self.running_loan(paid=2)
		submitted = []
		real = Document.submit

		def submit(doc, *a, **kw):
			if doc.doctype == AS and not doc.is_recurring:      # the closing one-time row, made after the recurring one
				raise frappe.ValidationError("closing row failed")
			out = real(doc, *a, **kw)
			if doc.doctype == AS:
				submitted.append(doc.name)
			return out
		with patch.object(Document, "submit", submit):
			self.refused(lambda: self.change(DT, name, months=7), "closing row failed")
		self.assertEqual(len(submitted), 1)                     # the recurring row WAS made before the closing one failed
		self.assertEqual([r.name for r in self.live_rows()], [old])
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.assertFalse(frappe.db.exists(AS, submitted[0]))


class TestFixRound2(ChangeCase):
	"""The 12 Dec 2026 decisions and the review fixes."""

	# R1: last month's slip
	def test_r1_a_person_with_slips_but_none_for_last_month_is_refused_until_it_is_submitted(self):
		name, old = self.running_loan(paid=2)
		self.slip(add_months(self.this, -3), name="A659-SLIP-OLD")                # has had slips, but not last month's
		for fn in (lambda: self.change(DT, name, months=8), lambda: ac.preview(DT, name, months=8)):
			msg = self.refused(fn, "is not submitted yet")
			self.assertIn("Ramesh", msg)
			self.assertIn(add_months(self.this, -1).strftime("%B %Y"), msg)
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.slip(add_months(self.this, -1))                                       # last month's slip is now submitted
		self.assertEqual(ac.preview(DT, name, months=8)["emi"], 2588)

	def test_r1_a_person_who_never_had_a_slip_is_not_blocked(self):
		name, _old = self.running_loan(paid=2)
		self.assertFalse(frappe.db.exists("Salary Slip", {"employee": self.w.e1, "docstatus": 1}))
		self.assertEqual(ac.preview(DT, name, months=8)["emi"], 2588)

	# R7 and F1: the most months
	def test_r7_the_total_months_cannot_pass_the_company_maximum_by_months_or_by_amount(self):
		name, _old = self.running_loan(paid=2)                                    # the company maximum is 12
		self.assertEqual(ac.preview(DT, name, months=12)["months"], 12)
		self.refused(lambda: ac.preview(DT, name, months=13), "from 1 to 12")
		msg = self.refused(lambda: ac.preview(DT, name, amount=1), "most allowed here is 12")   # F1: 20,704 months
		self.assertIn("Nothing was changed", msg)
		self.assertEqual(ac.preview(DT, name, amount=1900)["months"], 11)                                # 10 x 1,900 + 1,704 fits

	def test_r7_with_no_company_maximum_the_ceiling_is_120(self):
		name, _old = self.running_loan(paid=2)
		fx.policy(**{al.P_METHOD: al.REDUCING, al.P_MAX_MONTHS: 0})
		self.assertEqual(ac.preview(DT, name, months=120)["months"], 120)
		self.refused(lambda: ac.preview(DT, name, months=121), "from 1 to 120")
		self.refused(lambda: ac.preview(DT, name, amount=1), "most allowed here is 120")

	# F4: not above what was agreed
	def test_f4_the_new_amount_cannot_pass_the_agreed_emi_but_the_same_one_can(self):
		name, old = self.running_loan(paid=2)
		msg = self.refused(lambda: ac.preview(DT, name, months=3), "more than the")           # 6,902 > 5,176
		self.assertIn("Choose more months or a smaller amount", msg)
		self.refused(lambda: self.change(DT, name, amount=6000), "more than the")
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		self.assertEqual(ac.preview(DT, name, months=4)["emi"], 5176)

	def test_f4_a_plain_deduction_cannot_rise_above_its_own_amount(self):
		row = self.plain_row(LOSS, amount=3000, months=6, back=2)
		self.refused(lambda: ac.preview(AS, row, months=3), "more than the")
		self.assertEqual(ac.preview(AS, row, months=6)["emi"], 2000)

	# the bell to the other HR Managers
	def test_the_other_hr_managers_are_told_without_the_amount_and_the_actor_and_borrower_are_not(self):
		other = self.w.hu_user
		frappe.get_doc("User", other).add_roles("HR Manager")
		self.addCleanup(lambda: frappe.get_doc("User", other).remove_roles("HR Manager"))
		name, _old = self.running_loan(paid=2)
		self.change(DT, name, months=8)
		who, borrower = frappe.utils.get_fullname(self.w.hr_user), frappe.db.get_value("Employee", self.w.e1, "employee_name")
		text = "%s changed the monthly amount of %s's loan." % (who, borrower)
		got = [(r.for_user, r.subject) for r in frappe.get_all(
			"Notification Log", filters={"document_type": DT, "document_name": name, "subject": ["like", "%changed the monthly amount%"]},
			fields=["for_user", "subject"])]
		users = {u for u, _s in got}
		self.assertEqual({s for _u, s in got}, {text})
		self.assertIn(other, users)
		self.assertNotIn(self.w.hr_user, users)               # the one who changed it
		self.assertNotIn(self.w.e1_user, users)               # the borrower
		self.assertIn(self.w.la_user, users)                  # a Loan Approver of the company (decision 13 Dec 2026)
		self.assertNotIn(self.w.e3_user, users)               # someone from another company
		self.assertEqual(users, (set(al.hr_managers_for(fx.COMPANY_A)) | set(al.approvers_for(fx.COMPANY_A)))
		                 - {self.w.hr_user, self.w.e1_user, "Administrator"})
		self.assertNotIn("₹", text)

	def test_a_plain_deduction_notice_names_the_component_and_links_to_the_row(self):
		other = self.w.hu_user
		frappe.get_doc("User", other).add_roles("HR Manager")
		self.addCleanup(lambda: frappe.get_doc("User", other).remove_roles("HR Manager"))
		row = self.plain_row(LOSS, amount=3000, months=6, back=2)
		since = frappe.utils.now_datetime()       # rows from earlier runs on a reused site are not this test's
		self.change(AS, row, months=6)
		got = frappe.get_all("Notification Log", filters={"document_type": AS, "document_name": row}, fields=["for_user", "subject"])
		who, borrower = frappe.utils.get_fullname(self.w.hr_user), frappe.db.get_value("Employee", self.w.e1, "employee_name")
		self.assertEqual({r.subject for r in got}, {"%s changed the monthly amount of the %s deduction for %s." % (who, LOSS, borrower)})
		self.assertIn(other, {r.for_user for r in got})
		self.assertNotIn(self.w.hr_user, {r.for_user for r in got})
		# A Loan Approver may not open the deduction, so their copy links to no record (decision 13 Dec 2026).
		self.assertNotIn(self.w.la_user, {r.for_user for r in got})
		text = "%s changed the monthly amount of the %s deduction for %s." % (who, LOSS, borrower)
		bare = frappe.get_all("Notification Log", filters={"subject": text, "document_type": ["is", "not set"],
		                                                            "creation": [">=", since]},
		                      fields=["for_user", "document_name"])
		self.assertIn(self.w.la_user, {r.for_user for r in bare})
		self.assertEqual({r.document_name for r in bare}, {None})
		self.assertFalse(frappe.has_permission(AS, "read", row, user=self.w.la_user), "the reason for the bare copy")
		self.assertNotIn(self.w.hr_user, {r.for_user for r in bare})
		self.assertNotIn(self.w.e1_user, {r.for_user for r in bare})

	def test_a_loan_approver_who_is_also_hr_manager_gets_one_linked_deduction_notice(self):
		both = self.w.la2_user
		frappe.get_doc("User", both).add_roles("HR Manager")
		self.addCleanup(lambda: frappe.get_doc("User", both).remove_roles("HR Manager"))
		row = self.plain_row(LOSS, amount=3000, months=6, back=2)
		since = frappe.utils.now_datetime()       # rows from earlier runs on a reused site are not this test's
		self.change(AS, row, months=6)
		mine = frappe.get_all("Notification Log", filters={"for_user": both, "subject": ["like", "%changed the monthly amount%"],
		                                                   "creation": [">=", since]},
		                      fields=["document_type", "document_name"])
		self.assertEqual([(r.document_type, r.document_name) for r in mine], [(AS, row)])

	# R2: a portal advance that was changed is on the owed list
	def test_r2_a_changed_portal_advance_is_on_the_owed_list(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		self.as_hr()
		al.create_deduction(name, self.month)
		self.assertEqual([r.name for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name], [])
		self.change(DT, name, months=3)
		(row,) = [r for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name]
		self.assertEqual(row.loan["owed"], 5000)

	# R4, F2, R5: the history says the old figures and the closing row
	def test_r4_the_history_comment_holds_the_old_and_new_figures_and_the_closing_row(self):
		name, old = self.running_loan(paid=2)
		first = self.change(DT, name, months=7)                                   # closing row 2,956 in Mar of next-year-ish
		self.change(DT, name, months=8)                                           # the second change: old closing row is read
		comments = [c.content for c in frappe.get_all("Comment", filters={"reference_doctype": DT, "reference_name": name,
		            "comment_type": "Info"}, fields=["content"], order_by="creation") if "Monthly amount changed" in c.content]
		self.assertEqual(len(comments), 2)
		one = comments[0]
		for part in ("₹5,176 a month", "6 months in all", "0 already paid", "closing row none", "₹2,958 a month"):
			self.assertIn(part, one)
		two = comments[1]
		closing_month = add_months(self.nxt, 6).strftime("%b %Y")
		for part in ("₹2,958 a month", "9 months in all", "2 already paid", "closing row ₹2,956 in %s (%s)" % (closing_month, first["last_month_row"]),
		             "₹2,588 a month"):
			self.assertIn(part, two)

	def test_r5_the_preview_shows_the_old_closing_row_that_will_be_switched_off(self):
		name, _old = self.running_loan(paid=2)
		first = self.change(DT, name, months=7)
		p = ac.preview(DT, name, months=8)
		self.assertEqual((p["old_final_row"], p["old_final"], p["old_final_on"]),
		                 (first["last_month_row"], 2956, str(add_months(self.nxt, 6))))

	# F5: one message
	def test_f5_a_missing_name_and_someone_elses_name_get_the_same_words_and_no_lock(self):
		name, _old = self.running_loan(paid=2)
		frappe.set_user(self.w.e2_user)
		with patch.object(frappe.db, "get_value", wraps=frappe.db.get_value) as gv:
			mine = self.refused(lambda: ac.preview(DT, name, months=8), exc=frappe.PermissionError)
			self.assertFalse([c for c in gv.call_args_list if c.kwargs.get("for_update")])
		missing = self.refused(lambda: ac.preview(DT, "EMP-ADV-NOPE", months=8), exc=frappe.PermissionError)
		self.assertEqual(mine, missing)

	# R6 and F6: read the row again under the lock
	def test_r6_the_rows_are_read_under_the_lock(self):
		name, old = self.running_loan(paid=2)
		seen = []
		real = frappe.get_doc

		def spy(*a, **kw):
			seen.append((a[0] if a else None, kw.get("for_update")))
			return real(*a, **kw)
		with patch.object(frappe, "get_doc", spy):
			ac.preview(DT, name, months=8)
		self.assertIn((DT, True), seen)
		self.assertIn((AS, True), seen)

	# N1: a second press on a schedule somebody else has just changed
	def test_n1_the_preview_names_the_running_deduction_and_a_press_on_an_old_one_is_refused(self):
		name, old = self.running_loan(paid=2)
		self.assertEqual(ac.preview(DT, name, months=8)["row"], old)
		first = self.change(DT, name, months=8, shown=old)
		msg = self.refused(lambda: self.change(DT, name, months=8, shown=old), "Someone changed this amount a moment ago")
		self.assertIn("Nothing was changed", msg)
		self.assertEqual([r.name for r in self.live_rows()], [first["new_row"]])
		self.assertEqual(ac.preview(DT, name, months=8)["row"], first["new_row"])
		row = self.plain_row(LOSS, amount=3000, months=6, back=2)
		self.assertEqual(ac.preview(AS, row, months=6)["row"], row)

	# Round 3: a row that already runs longer than the company maximum may still be changed, within its own months left
	def test_r3_an_old_loan_longer_than_the_company_maximum_can_change_within_its_months_left(self):
		fx.dtc_policy()                                                     # the company maximum is 12
		name, _row = TestOldLoan174.live_old_loan(self, row_months=17)      # 2 months over: 15 left, 45,000 at 3,000
		p = ac.preview(DT, name, months=15)
		self.assertEqual((p["emi"], p["months"]), (3000, 15))               # 15 is above 12 and still allowed
		self.refused(lambda: ac.preview(DT, name, months=16), "from 1 to 15")
		msg = self.refused(lambda: ac.preview(DT, name, amount=2999), "most allowed here is 15")   # 16 months
		self.assertIn("Nothing was changed", msg)

	def test_r3_a_loan_that_is_not_longer_than_the_maximum_keeps_the_company_maximum(self):
		name, _old = self.running_loan(paid=2)
		self.refused(lambda: ac.preview(DT, name, months=13), "from 1 to 12")
