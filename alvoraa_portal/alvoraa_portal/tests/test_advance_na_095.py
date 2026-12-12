"""Slice 095, 9 Dec 2026: every approval waits for the employee (Accept, or Not accepting this), HR can do
nothing until then, an unanswered request lapses after the company's days, and the notices (01b section 10).

In process, as each person (frappe.set_user). The HTTP-only parts (POST only, CSRF, guest) are the same
wrapper the Decline test proves over real requests; one test here pins that the new doors carry it.
frappe.in_test is True, so a notice is written on the spot (`now=True`); one test turns that off and proves
the production call waits for the commit.
"""

import json
from unittest.mock import patch

import frappe
from frappe.utils import add_days, add_months, get_first_day, now_datetime, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal import hr_api, notices
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_hr_payroll_095 import HrCase

NOTE = "The amount is lower than I need ZEBRANOTE"
STOCK_PAY = "hrms.overrides.employee_payment_entry.get_payment_entry_for_employee"

SENT = "A request for an advance or a loan is waiting for your decision."
APPROVED = "Your advance or loan request was approved. Open it to accept it or choose Not accepting this within 7 days."
DECLINED = "Your advance or loan request was declined. Open it to read the note."
ACCEPTED = "An approved advance or loan was accepted. Please collect the documents and pay it."
NA_GROUP = "An approved advance or loan was marked not accepted. Nothing will be paid. Open it to read the note."
NA_SELF = "Your advance or loan request was marked not accepted. Nothing will be paid or taken from your salary."
LAPSED_SELF = "Your advance or loan request was not accepted in time. Nothing will be paid or taken from your salary."
LAPSED_GROUP = "An approved advance or loan was not accepted in time. Nothing will be paid."


class NaCase(HrCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		w = cls.w
		w.lb, w.lb_user = fx.person("Zed", w.b, "lb", ("Employee", al.ROLE))
		w.hrb, w.hrb_user = fx.person("Zubin", w.b, "hrb", ("Employee", "HR Manager"))
		w.hr2, w.hr2_user = fx.person("Hema", w.a, "hr2", ("Employee", "HR Manager"))
		fx.pay(w.hr2, fx.COMPANY_A)
		if not frappe.db.exists("User Permission", {"user": w.lb_user, "allow": "Company", "for_value": w.b}):
			frappe.get_doc({"doctype": "User Permission", "user": w.lb_user, "allow": "Company", "for_value": w.b,
			                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.clear_cache()

	def setUp(self):
		super().setUp()
		fx.dtc_policy(**{al.P_PER_MONTH: 0})        # many small requests in one test; the counting tests turn it back on
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		self.addCleanup(frappe.db.delete, "Notification Log", {"document_type": "Employee Advance"})

	def bell(self, name=None):
		"""{user: [subject, ...]} for the notices written for one request, or for all of them."""
		filters = {"document_type": "Employee Advance"}
		if name:
			filters["document_name"] = name
		out = {}
		for r in frappe.get_all("Notification Log", filters=filters, fields=["for_user", "subject"]):
			out.setdefault(r.for_user, []).append(r.subject)
		return out

	def who(self, name, text):
		return {u for u, subjects in self.bell(name).items() if text in subjects}

	def approved(self, kind="Advance", accept=False):
		"""An approved request. Not accepted yet, unless asked: that is the state the new rule is about."""
		name = self.send(self.w.e1_user, kind, amount=1000 if kind == "Advance" else 30000,
		                 months=6 if kind == "Loan" else None)["name"]
		self.approve(name, accept=accept)
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		return name

	def state(self, name):
		return frappe.db.get_value("Employee Advance", name, [al.NA, al.NA_BY, al.NA_ON, al.NA_NOTE, al.ACCEPTED,
		                                                      al.ACCEPTED_BY, al.ACCEPTED_ON], as_dict=True)

	def age(self, name, days):
		"""Make the approval `days` days old."""
		frappe.db.set_value("Employee Advance", name, al.DECIDED_ON, add_days(now_datetime(), -days), update_modified=False)

	def row(self, user, name):
		frappe.set_user(user)
		(r,) = [h for h in al.page()["history"] if h["name"] == name]
		return r


class TestTheEmployeeAccepts(NaCase):
	def test_the_borrower_accepts_and_it_is_recorded_with_who_and_when(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		self.assertEqual(al.accept_request(name)["status"], "Accepted")
		st = self.state(name)
		self.assertEqual((st[al.ACCEPTED], st[al.ACCEPTED_BY], st[al.NA]), (1, self.w.e1_user, 0))
		self.assertTrue(st[al.ACCEPTED_ON])
		r = self.row(self.w.e1_user, name)
		# Slice 175: an advance's accept also starts its deduction, so it is "Deducted", waiting for HR to write down the payment.
		self.assertEqual((r["status"], r["can_answer"], r["payout_state"]), ("Deducted", False, "waiting_payment"))

	def test_the_page_says_it_needs_an_answer_and_by_when(self):
		name = self.approved()
		r = self.row(self.w.e1_user, name)
		self.assertEqual((r["status"], r["can_answer"]), ("Needs your answer", True))
		self.assertEqual(r["answer_by"], str(add_days(nowdate(), 7)))

	def test_only_the_borrower_accepts_hr_cannot_accept_or_decline_for_them(self):
		name = self.approved()
		for user in (self.w.e2_user, self.w.la_user, self.w.mgr_user, self.w.hu_user, self.w.e3_user,
		             self.w.hrb_user, self.w.hr_user, self.w.hr2_user, "Administrator"):
			frappe.set_user(user)
			self.refused(lambda: al.accept_request(name), exc=frappe.PermissionError)
			self.refused(lambda: al.mark_not_accepted_by_employee(name, NOTE), exc=frappe.PermissionError)
		self.assertEqual(self.state(name)[al.ACCEPTED], 0)
		self.assertEqual(self.state(name)[al.NA], 0)
		self.assertFalse(hasattr(al, "mark_not_accepted_by_hr"), "the HR door is gone")
		self.assertFalse(hasattr(hr_api, "mark_advance_not_accepted_for_employee"))

	def test_a_second_tap_an_answered_request_and_a_request_that_is_not_approved_are_refused(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		al.accept_request(name)
		self.refused(lambda: al.accept_request(name), "already accepted")
		self.refused(lambda: al.mark_not_accepted_by_employee(name, NOTE), "can no longer be changed")
		waiting = self.send(self.w.e1_user, amount=1000)["name"]
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.accept_request(waiting), "has not been approved yet")
		frappe.set_user(self.w.la_user)
		al.decline_request(waiting, "No")
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.accept_request(waiting), "declined")

	def test_the_last_day_is_the_approval_date_plus_the_days_and_after_it_both_answers_are_refused(self):
		name = self.approved()
		self.age(name, 7)                                          # today is the last day
		frappe.set_user(self.w.e1_user)
		self.assertEqual(self.row(self.w.e1_user, name)["can_answer"], True)
		late = self.approved()
		self.age(late, 8)
		frappe.set_user(self.w.e1_user)
		self.assertEqual(self.row(self.w.e1_user, late)["can_answer"], False)
		self.refused(lambda: al.accept_request(late), "The time to answer ended on")
		self.refused(lambda: al.mark_not_accepted_by_employee(late, NOTE), "The time to answer ended on")
		self.assertEqual(self.state(late)[al.ACCEPTED], 0)
		al.accept_request(name)                                     # on the last day it still works
		self.assertEqual(self.state(name)[al.ACCEPTED], 1)

	def test_the_company_sets_the_days(self):
		fx.dtc_policy(**{al.P_ACCEPT_DAYS: 3})
		name = self.approved()
		self.assertEqual(self.row(self.w.e1_user, name)["answer_by"], str(add_days(nowdate(), 3)))

	def test_a_payment_already_made_outside_the_system_closes_the_answer(self):
		name = self.approved()
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee Advance", name, "paid_amount", 5000)
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.accept_request(name), "already paid")
		self.refused(lambda: al.mark_not_accepted_by_employee(name, NOTE), "already paid")

	def test_both_new_doors_are_post_only_and_carry_the_limiter(self):
		for fn in ("mark_my_advance_not_accepted", "accept_my_advance"):
			f = getattr(hr_api, fn)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[f], ["POST"])
			self.assertNotIn(f, frappe.guest_methods)
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		self.assertEqual(hr_api.accept_my_advance(name)["status"], "Accepted")


class TestNotAcceptingThis(NaCase):
	def test_the_borrower_says_no_and_it_is_recorded_with_who_when_and_the_note(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		self.assertEqual(al.mark_not_accepted_by_employee(name, "  " + NOTE + "  ")["status"], "Not accepted")
		st = self.state(name)
		self.assertEqual((st[al.NA], st[al.NA_BY], st[al.NA_NOTE], st[al.ACCEPTED]), (1, self.w.e1_user, NOTE, 0))
		self.assertTrue(st[al.NA_ON])
		r = self.row(self.w.e1_user, name)
		self.assertEqual((r["status"], r["note"], r["lapsed"], r["can_answer"]), ("Not accepted", NOTE, False, False))
		self.assertEqual(r["na_by"], frappe.db.get_value("User", self.w.e1_user, "full_name"))

	def test_a_second_tap_changes_nothing_and_accept_after_it_is_refused(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(name, "First")
		self.refused(lambda: al.mark_not_accepted_by_employee(name, "Second"), "This has already been marked not accepted.")
		self.refused(lambda: al.accept_request(name), "This has already been marked not accepted.")
		self.assertEqual(self.state(name)[al.NA_NOTE], "First")

	def test_the_note_is_required_and_at_most_140_characters(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		for bad, words in (("", "Write a note"), ("   ", "Write a note"), ("x" * 141, "too long"), (None, "Write a note")):
			self.refused(lambda: al.mark_not_accepted_by_employee(name, bad), words)
		self.assertEqual(self.state(name)[al.NA], 0)
		al.mark_not_accepted_by_employee(name, "x" * 140)
		self.assertEqual(self.state(name)[al.NA], 1)

	def test_hr_cannot_collect_documents_or_make_a_deduction_after_it(self):
		name = self.approved("Loan")
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(name, NOTE)
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.create_deduction(name, self.month), "marked not accepted")
		self.refused(lambda: al.set_documents(name, received=1), "not accepted")
		self.assertEqual(al.open_loans(self.w.e1), [], "a loan nobody accepted is not an open loan")

	def test_the_history_is_kept_as_a_version_row(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		with patch.object(frappe, "in_test", False), patch.object(frappe, "enqueue", lambda *a, **k: None):   # Frappe writes no Version row in a test run
			al.mark_not_accepted_by_employee(name, NOTE)
		frappe.set_user("Administrator")
		changed = [f for v in frappe.get_all("Version", filters={"ref_doctype": "Employee Advance", "docname": name}, pluck="data")
		           for f in (frappe.parse_json(v).get("changed") or [])]
		self.assertIn(al.NA, [c[0] for c in changed])


class TestHrWaitsForTheEmployee(NaCase):
	"""RULE-F: until the employee accepts, HR can do nothing, on the server and not only on the screen."""

	def refuse_all(self, name, kind):
		frappe.set_user(self.w.hr_user)
		if kind == "Loan":
			self.refused(lambda: al.set_documents(name, received=1), "has not accepted this request yet")
		self.refused(lambda: al.create_deduction(name, self.month), "has not accepted this request yet")
		with patch(STOCK_PAY, return_value="stock") as stock:
			self.refused(lambda: al.get_payment_entry_for_employee("Employee Advance", name), "has not accepted this request yet")
		stock.assert_not_called()
		self.refused(lambda: al.create_return_through_additional_salary(json.dumps({"name": name})), "has not accepted this request yet")

	def test_a_loan_nobody_has_accepted_cannot_be_touched(self):
		name = self.approved("Loan")
		self.refuse_all(name, "Loan")
		self.assertEqual((self.state(name)[al.ACCEPTED], frappe.db.get_value("Employee Advance", name, al.DOCS)), (0, 0))

	def test_an_advance_nobody_has_accepted_cannot_be_paid_or_deducted(self):
		name = self.approved("Advance")
		self.refuse_all(name, "Advance")
		self.assertFalse(frappe.db.get_value("Employee Advance", name, al.DEDUCTION))

	def test_after_the_employee_accepts_every_step_works(self):
		name = self.approved("Loan", accept=True)
		frappe.set_user(self.w.hr_user)
		out = al.set_documents(name, received=1)
		self.assertEqual(out["received"], 1)
		self.assertTrue(out["deduction"], "slice 175: the tick also makes the deduction")
		with patch(STOCK_PAY, return_value="stock"):
			self.assertEqual(al.get_payment_entry_for_employee("Employee Advance", name), "stock")

	def test_a_stock_advance_outside_the_rules_is_paid_and_deducted_as_before(self):
		"""P1 of review round 6: no Kind and a company with no policy is not this slice's request."""
		name = self.approved()
		frappe.db.set_value("Employee Advance", name, {al.KIND: None, al.ACCEPTED: 0}, update_modified=False)
		fx.policy()                                   # the company has no rule set
		frappe.set_user(self.w.hr_user)
		with patch(STOCK_PAY, return_value="stock") as pay:
			self.assertEqual(al.get_payment_entry_for_employee("Employee Advance", name), "stock")
		self.assertEqual(pay.call_count, 1)
		with patch("hrms.hr.doctype.employee_advance.employee_advance.create_return_through_additional_salary",
		           return_value="stock") as ret:
			self.assertEqual(al.create_return_through_additional_salary(json.dumps({"name": name})), "stock")
		self.assertEqual(ret.call_count, 1)

	def test_a_loan_cannot_be_paid_until_the_documents_are_received_when_the_company_names_them(self):
		"""F4. The company's documents are named by dtc_policy; Create deduction already waited for them."""
		name = self.approved("Loan", accept=True)
		frappe.set_user(self.w.hr_user)
		with patch(STOCK_PAY, return_value="stock") as pay:
			self.refused(lambda: al.get_payment_entry_for_employee("Employee Advance", name), "documents for this loan have not been received")
			pay.assert_not_called()
			al.set_documents(name, received=1)
			self.assertEqual(al.get_payment_entry_for_employee("Employee Advance", name), "stock")
		fx.clear_advances(self.w.e1)
		fx.policy(**{al.P_CAP: 30, al.P_INTEREST: 12, al.P_METHOD: al.FLAT, al.P_MAX_MONTHS: 12})   # a rule set, but no documents named
		other = self.approved("Loan", accept=True)
		frappe.set_user(self.w.hr_user)
		with patch(STOCK_PAY, return_value="stock"):
			self.assertEqual(al.get_payment_entry_for_employee("Employee Advance", other), "stock")

	def entry(self, doctype, name, payment_type="Pay"):
		"""An unsaved Payment Entry or Journal Entry that points at the advance (the hook reads rows in memory)."""
		if doctype == "Payment Entry":
			return frappe.get_doc({"doctype": doctype, "payment_type": payment_type,
			                       "references": [{"reference_doctype": "Employee Advance", "reference_name": name}]})
		return frappe.get_doc({"doctype": doctype, "accounts": [{"reference_type": "Employee Advance", "reference_name": name}]})

	def test_a_payment_or_journal_entry_made_from_its_own_list_waits_for_the_employee_too(self):
		hooks = frappe.get_hooks("doc_events")
		for dt in ("Payment Entry", "Journal Entry"):
			self.assertIn("alvoraa_portal.advance_loans.refuse_payment_before_accept", hooks[dt]["validate"])
		name = self.approved("Loan")
		frappe.set_user(self.w.hr_user)
		for dt in ("Payment Entry", "Journal Entry"):
			self.refused(lambda: al.refuse_payment_before_accept(self.entry(dt, name)), "has not accepted this request yet")
		frappe.set_user(self.w.e1_user)
		al.accept_request(name)
		frappe.set_user(self.w.hr_user)
		for dt in ("Payment Entry", "Journal Entry"):
			self.refused(lambda: al.refuse_payment_before_accept(self.entry(dt, name)), "documents for this loan have not been received")
		al.refuse_payment_before_accept(self.entry("Payment Entry", name, "Receive"))      # money coming back is not held
		al.set_documents(name, received=1)
		for dt in ("Payment Entry", "Journal Entry"):
			al.refuse_payment_before_accept(self.entry(dt, name))

	def test_a_payment_entry_against_a_closed_request_is_refused(self):
		no = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(no, NOTE)
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.refuse_payment_before_accept(self.entry("Payment Entry", no)), "marked not accepted")
		fx.clear_advances(self.w.e1)
		lapsed = self.approved()
		self.age(lapsed, 9)
		frappe.set_user("Administrator")
		al.lapse_unanswered()
		self.refused(lambda: al.refuse_payment_before_accept(self.entry("Payment Entry", lapsed)), "marked not accepted")

	def test_a_plain_payment_and_an_out_of_scope_advance_are_untouched_and_cost_no_query(self):
		frappe.set_user(self.w.hr_user)
		plain = frappe.get_doc({"doctype": "Payment Entry", "payment_type": "Pay",
		                        "references": [{"reference_doctype": "Purchase Invoice", "reference_name": "PINV-X"}]})
		with patch.object(al, "_refuse_if_closed") as guard:
			al.refuse_payment_before_accept(plain)
			al.refuse_payment_before_accept(frappe.get_doc({"doctype": "Payment Entry", "payment_type": "Pay"}))
		guard.assert_not_called()
		name = self.approved()
		frappe.db.set_value("Employee Advance", name, {al.KIND: None, al.ACCEPTED: 0}, update_modified=False)
		fx.policy()
		al.refuse_payment_before_accept(self.entry("Payment Entry", name))     # outside the rules: not ours to refuse

	def test_the_stock_payment_method_is_wrapped_in_the_hooks_and_other_documents_pass_straight_through(self):
		self.assertEqual(frappe.get_hooks("override_whitelisted_methods").get(STOCK_PAY),
		                 ["alvoraa_portal.advance_loans.get_payment_entry_for_employee"])
		frappe.set_user(self.w.hr_user)
		with patch(STOCK_PAY, return_value="stock") as stock:
			self.assertEqual(al.get_payment_entry_for_employee("Expense Claim", "EXP-NOT-OURS"), "stock")
		self.assertEqual(stock.call_count, 1)

	def test_a_declined_or_not_accepted_request_cannot_be_paid_either(self):
		declined = self.send(self.w.e1_user, amount=1000)["name"]
		frappe.set_user(self.w.la_user)
		al.decline_request(declined, "No")
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.get_payment_entry_for_employee("Employee Advance", declined), "declined, so it cannot be paid")
		no = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(no, NOTE)
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.get_payment_entry_for_employee("Employee Advance", no), "marked not accepted, so it cannot be paid")
		self.refused(lambda: al.create_return_through_additional_salary(json.dumps({"name": no})), "marked not accepted, so it cannot be deducted")

	def test_the_desk_default_month_is_this_month_for_an_advance_and_the_server_takes_this_month_and_next(self):
		import os
		src = open(os.path.join(os.path.dirname(__file__), "..", "public", "js", "employee_advance_loans.js")).read()
		# ALV-644: an advance opens on this month, a loan on next month.
		self.assertIn('frm.doc.alvoraa_kind === "Loan"', src)
		self.assertIn(": frappe.datetime.get_today()).slice(0, 7)", src)
		fx.dtc_policy(**{al.P_PER_MONTH: 0})
		for offset in (0, 1):
			fx.clear_advances(self.w.e1)
			name = self.approved(accept=True)
			frappe.set_user(self.w.hr_user)
			self.assertEqual(al.create_deduction(name, str(add_months(get_first_day(nowdate()), offset))[:7])["name"], name)


class TestTheLapse(NaCase):
	def run_job(self):
		frappe.set_user("Administrator")
		return al.lapse_unanswered()

	def test_an_overdue_unanswered_request_is_closed_as_the_systems_doing(self):
		name = self.approved()
		self.age(name, 8)
		self.run_job()
		st = self.state(name)
		self.assertEqual((st[al.NA], st[al.NA_BY], st[al.NA_NOTE] or "", st[al.ACCEPTED]), (1, None, "", 0))
		self.assertTrue(st[al.NA_ON])
		r = self.row(self.w.e1_user, name)
		self.assertEqual((r["status"], r["lapsed"], r["can_answer"]), ("Not accepted", True, False))

	def test_only_the_overdue_unanswered_ones_are_touched_and_only_once(self):
		fresh = self.approved()
		old_accepted = self.approved(accept=True)
		self.age(old_accepted, 30)
		old_no = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(old_no, "No")
		self.age(old_no, 30)
		old_paid = self.approved()
		self.age(old_paid, 30)
		frappe.db.set_value("Employee Advance", old_paid, "paid_amount", 5000)
		old_declined = self.send(self.w.e1_user, amount=1000)["name"]
		frappe.set_user(self.w.la_user)
		al.decline_request(old_declined, "No")
		self.age(old_declined, 30)
		overdue = self.approved()
		self.age(overdue, 9)
		on_last_day = self.approved()
		self.age(on_last_day, 7)
		self.run_job()
		for name, want in ((fresh, 0), (old_accepted, 0), (on_last_day, 0), (old_paid, 0), (old_declined, 0), (overdue, 1)):
			self.assertEqual(self.state(name)[al.NA], want, name)
		self.assertEqual(self.state(old_no)[al.NA_BY], self.w.e1_user, "an answered request keeps its own record")
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		self.run_job()
		self.assertEqual(self.bell(), {}, "the second run writes and sends nothing")

	def test_the_companys_days_decide(self):
		name = self.approved()
		self.age(name, 4)
		self.run_job()
		self.assertEqual(self.state(name)[al.NA], 0, "4 days is inside the default 7")
		fx.dtc_policy(**{al.P_ACCEPT_DAYS: 3})
		self.run_job()
		self.assertEqual(self.state(name)[al.NA], 1, "and past this company's 3")

	def test_a_company_without_a_rule_set_is_left_alone(self):
		name = self.approved()
		self.age(name, 30)
		fx.policy(fx.COMPANY_A)                                   # no rule set at all
		self.run_job()
		self.assertEqual(self.state(name)[al.NA], 0)

	def test_one_bad_row_is_logged_and_the_rest_still_close(self):
		bad, good = self.approved(), self.approved()
		self.age(bad, 9)
		self.age(good, 9)
		real = al._lapse_one
		with patch.object(al, "_lapse_one", lambda n: (_ for _ in ()).throw(RuntimeError("boom")) if n == bad else real(n)):
			with patch.object(frappe, "log_error") as log:
				self.run_job()
		self.assertEqual((self.state(bad)[al.NA], self.state(good)[al.NA]), (0, 1))
		self.assertTrue(log.called)

	def test_an_answer_that_came_in_after_the_list_was_read_wins(self):
		name = self.approved()
		self.age(name, 9)
		frappe.set_user(self.w.e1_user)
		frappe.db.set_value("Employee Advance", name, {al.ACCEPTED: 1})
		frappe.set_user("Administrator")
		self.assertFalse(al._lapse_one(name))
		self.assertEqual(self.state(name)[al.NA], 0)

	def test_a_waiting_request_counts_and_a_lapsed_one_does_not(self):
		fx.dtc_policy()                                           # one advance a month, one open loan
		loan = self.approved("Loan")
		frappe.set_user(self.w.e1_user)
		self.assertEqual([x["name"] for x in al.open_loans(self.w.e1)], [loan], "waiting for the employee counts as open")
		self.refused(lambda: al.send_request("Loan", "Medical", 10000, 6), "open loan")
		self.age(loan, 9)
		self.run_job()
		frappe.set_user(self.w.e1_user)
		self.assertEqual(al.open_loans(self.w.e1), [])
		adv = self.approved()
		self.assertEqual([r.name for r in al.counted_advances(self.w.e1, nowdate())], [adv])
		self.age(adv, 9)
		self.run_job()
		self.assertEqual(al.counted_advances(self.w.e1, nowdate()), [])
		frappe.set_user(self.w.e1_user)
		self.assertTrue(al.send_request("Advance", "Medical", 1000)["name"], "he can ask again straight away")


class TestTheNotices(NaCase):
	def check_clean(self, name):
		"""No amount, no reason, no name and never the note, in any notice written for this request."""
		for subjects in self.bell(name).values():
			for text in subjects:
				for leak in ("5000", "5,000", "30,000", "30000", "PURPLEKITE", "Medical", "Ramesh", "ZEBRANOTE", "Kavita", "Anil"):
					self.assertNotIn(leak, text)

	def test_1_a_request_sent_goes_to_the_approvers_of_that_company_only(self):
		queue = frappe.db.count("Email Queue")
		name = self.send(self.w.e1_user, amount=5000)["name"]
		got = self.who(name, SENT)
		self.assertTrue({self.w.la_user, self.w.la2_user} <= got)
		self.assertNotIn(self.w.lb_user, got, "an approver of another company")
		self.assertNotIn(self.w.e1_user, got)
		self.assertTrue(all(al.ROLE in frappe.get_roles(u) for u in got))
		self.assertEqual(set(self.bell(name)), got, "nothing else is sent")
		self.assertEqual(frappe.db.count("Email Queue"), queue, "the bell only, no email")
		self.check_clean(name)

	def test_2_approval_tells_the_employee_to_answer_and_nobody_in_hr_yet(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		self.approve(name, accept=False)
		self.assertEqual(self.bell(name), {self.w.e1_user: [APPROVED]})
		fx.clear_advances(self.w.e1)
		fx.dtc_policy(**{al.P_ACCEPT_DAYS: 3})
		other = self.send(self.w.e1_user, amount=500)["name"]
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		self.approve(other, accept=False)
		self.assertEqual(self.bell(other), {self.w.e1_user: ["Your advance or loan request was approved. Open it to accept it or choose Not accepting this within 3 days."]})
		self.check_clean(name)

	def test_3_declined_goes_to_the_employee_only(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		frappe.set_user(self.w.la_user)
		al.decline_request(name, "No " + NOTE)
		self.assertEqual(self.bell(name), {self.w.e1_user: [DECLINED]})
		self.check_clean(name)

	def test_4_accepting_tells_the_hr_managers_of_the_company_for_a_loan_and_for_an_advance(self):
		for kind in ("Advance", "Loan"):
			fx.clear_advances(self.w.e1)
			name = self.approved(kind)
			frappe.set_user(self.w.e1_user)
			al.accept_request(name)
			got = self.who(name, ACCEPTED)
			self.assertTrue({self.w.hr_user, self.w.hr2_user} <= got, kind)
			self.assertFalse({self.w.hrb_user, self.w.la_user, self.w.e1_user} & got, kind)
			self.assertTrue(all("HR Manager" in frappe.get_roles(u) for u in got))
			self.assertEqual(set(self.bell(name)), got, "the employee is not told about their own tap")
			self.check_clean(name)

	def test_5_6_not_accepting_tells_approvers_hr_managers_and_the_employee(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(name, NOTE)
		group = self.who(name, NA_GROUP)
		self.assertTrue({self.w.la_user, self.w.la2_user, self.w.hr_user, self.w.hr2_user} <= group)
		self.assertFalse({self.w.lb_user, self.w.hrb_user, self.w.e1_user, self.w.e2_user} & group)
		self.assertEqual(self.who(name, NA_SELF), {self.w.e1_user})
		self.assertEqual(set(self.bell(name)), group | {self.w.e1_user})
		self.check_clean(name)

	def test_7_8_a_lapse_tells_the_employee_and_the_approvers_and_hr_managers_of_that_company(self):
		name = self.approved()
		self.age(name, 9)
		frappe.set_user("Administrator")
		al.lapse_unanswered()
		group = self.who(name, LAPSED_GROUP)
		self.assertTrue({self.w.la_user, self.w.la2_user, self.w.hr_user, self.w.hr2_user} <= group)
		self.assertFalse({self.w.lb_user, self.w.hrb_user, self.w.e1_user} & group)
		self.assertEqual(self.who(name, LAPSED_SELF), {self.w.e1_user})
		self.assertEqual(set(self.bell(name)), group | {self.w.e1_user})
		self.check_clean(name)

	def test_a_borrower_who_is_also_an_hr_manager_gets_only_their_own_notice(self):
		frappe.set_user("Administrator")
		user = frappe.get_doc("User", self.w.e1_user)
		user.add_roles("HR Manager")
		self.addCleanup(lambda: frappe.get_doc("User", self.w.e1_user).remove_roles("HR Manager"))
		name = self.approved()
		self.age(name, 9)
		al.lapse_unanswered()
		self.assertEqual(self.bell(name)[self.w.e1_user], [LAPSED_SELF], "never in the group notice as well")

	def test_a_disabled_user_is_never_notified(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("User", self.w.hr2_user, "enabled", 0)
		self.addCleanup(frappe.db.set_value, "User", self.w.hr2_user, "enabled", 1)
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		al.accept_request(name)
		got = self.who(name, ACCEPTED)
		self.assertIn(self.w.hr_user, got)
		self.assertNotIn(self.w.hr2_user, got)

	def test_a_refused_action_sends_nothing(self):
		name = self.approved()
		frappe.set_user(self.w.e2_user)
		self.refused(lambda: al.accept_request(name), exc=frappe.PermissionError)
		self.refused(lambda: al.mark_not_accepted_by_employee(name, NOTE), exc=frappe.PermissionError)
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.mark_not_accepted_by_employee(name, ""), "Write a note")
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.accept_request(name), exc=frappe.PermissionError)
		self.assertEqual(self.bell(), {})

	def test_in_production_the_notice_waits_for_the_commit_and_a_failure_never_stops_the_action(self):
		name = self.approved()
		calls = []
		with patch.object(frappe, "in_test", False), patch.object(frappe, "enqueue", lambda *a, **k: calls.append(k)):
			frappe.set_user(self.w.e1_user)
			al.mark_not_accepted_by_employee(name, NOTE)
		self.assertEqual(len(calls), 2)
		self.assertTrue(all(c["enqueue_after_commit"] is True and not c["now"] for c in calls), calls)
		self.assertEqual(self.bell(name), {}, "nothing is written before the commit")
		other = self.approved()
		with patch.object(frappe, "enqueue", side_effect=RuntimeError("queue down")):
			frappe.set_user(self.w.e1_user)
			al.accept_request(other)
		self.assertEqual(self.state(other)[al.ACCEPTED], 1, "the action stands when the notice fails")


class TestTheLooseEnds(NaCase):
	def test_next_month_comes_from_the_site_date_and_crosses_the_year(self):
		frappe.set_user(self.w.e1_user)
		with patch("alvoraa_portal.advance_loans.nowdate", return_value="2026-12-15"):
			self.assertEqual(al.page()["next_month"], "January 2027")
		with patch("alvoraa_portal.advance_loans.nowdate", return_value="2027-01-31"):
			self.assertEqual(al.page()["next_month"], "February 2027")

	def test_this_month_comes_from_the_site_date_alv644(self):
		frappe.set_user(self.w.e1_user)
		with patch("alvoraa_portal.advance_loans.nowdate", return_value="2026-12-31"):
			self.assertEqual(al.page()["this_month"], "December 2026")
		with patch("alvoraa_portal.advance_loans.nowdate", return_value="2027-01-01"):
			self.assertEqual(al.page()["this_month"], "January 2027")


class TestTheEmployeesOwnBell(NaCase):
	"""The portal bell (notices.notices_feed) shows the employee's own notices, linked to the request."""

	def feed(self, user, **kw):
		frappe.set_user(user)
		return notices.notices_feed(**kw)

	def test_the_employee_sees_the_approved_notice_with_a_link_to_the_request(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name, accept=False)
		d = self.feed(self.w.e1_user)
		(item,) = [i for i in d["items"] if i["text"] == APPROVED]
		self.assertEqual((item["kind"], item["link"], item["read"]), ("alert", "/hrms-employee?advance=" + name, 0))
		self.assertGreaterEqual(d["unread"], 1)

	def test_nobody_else_sees_it_and_an_approver_gets_the_text_without_a_link(self):
		self.send(self.w.e1_user, amount=5000)
		self.assertEqual([i for i in self.feed(self.w.e2_user, see_all=1)["items"] if "advance" in i["text"].lower()], [])
		(mine,) = [i for i in self.feed(self.w.la_user)["items"] if i["text"] == SENT]
		self.assertIsNone(mine["link"])

	def test_only_our_rows_show_never_another_notification_about_an_advance(self):
		name = self.approved()
		for t, subject in (("Alert", "Somebody else's alert about an advance"), ("Assignment", APPROVED)):
			frappe.get_doc({"doctype": "Notification Log", "for_user": self.w.e1_user, "type": t, "subject": subject,
			                "document_type": "Employee Advance", "document_name": name}).insert(ignore_permissions=True)
		d = self.feed(self.w.e1_user, see_all=1)
		self.assertEqual([i["text"] for i in d["items"]], [])
		self.assertEqual(d["unread"], 0)

	def test_mark_all_read_clears_ours_and_leaves_the_other_advance_rows_alone(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name, accept=False)
		foreign = frappe.get_doc({"doctype": "Notification Log", "for_user": self.w.e1_user, "type": "Assignment",
		                          "subject": "A Desk assignment", "document_type": "Employee Advance",
		                          "document_name": name}).insert(ignore_permissions=True).name
		frappe.set_user(self.w.e1_user)
		notices.mark_all_seen()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Notification Log", {"for_user": self.w.e1_user, "subject": APPROVED}, "read"), 1)
		self.assertEqual(frappe.db.get_value("Notification Log", foreign, "read"), 0)
		self.assertEqual(self.feed(self.w.e1_user)["unread"], 0)


class TestTheGrandfatherPatch(NaCase):
	"""Requests approved before this release have nothing to wait for: the patch marks them accepted."""

	def test_an_approved_request_with_no_answer_is_marked_accepted_and_the_rest_are_left_alone(self):
		from alvoraa_portal.patches.v1_0 import advance_accept_existing_095 as patch_mod

		old = self.approved()
		no = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(no, "No")
		waiting = self.send(self.w.e1_user, amount=500)["name"]
		frappe.set_user("Administrator")
		patch_mod.execute()
		self.assertEqual(self.state(old)[al.ACCEPTED], 1)
		self.assertEqual(frappe.db.get_value("Employee Advance", old, al.ACCEPTED_ON), frappe.db.get_value("Employee Advance", old, al.DECIDED_ON))
		self.assertEqual(self.state(no)[al.ACCEPTED], 0, "a request the employee refused is not accepted by the patch")
		self.assertEqual(self.state(waiting)[al.ACCEPTED], 0, "a request still waiting for approval is not either")
		patch_mod.execute()                                  # twice is safe
		self.assertEqual(self.state(old)[al.ACCEPTED], 1)
		self.assertEqual(frappe.db.get_value("Employee Advance", old, al.ACCEPTED_ON), frappe.db.get_value("Employee Advance", old, al.DECIDED_ON))

	def test_the_patch_leaves_an_ordinary_advance_with_no_kind_alone(self):
		from alvoraa_portal.patches.v1_0 import advance_accept_existing_095 as patch_mod

		name = self.approved()
		frappe.db.set_value("Employee Advance", name, al.KIND, None, update_modified=False)
		frappe.set_user("Administrator")
		patch_mod.execute()
		self.assertEqual(self.state(name)[al.ACCEPTED], 0)
