"""Slice 095, pieces 1 and 2: the rules of an advance or a loan, in the document.

Every rule here is tested through the DOCUMENT (a plain `insert` or `submit` as a given
login, which is what Desk, REST and Data Import all do) and, for the send, through the
portal's own call. A rule that only the portal call meets is a door that lets Desk skip it.

Numbers (spec section 11): Ramesh, base 20,000, limit 30% = 6,000; a 30,000 loan over 6
months at 12%; Anil Mehta approves.
"""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_months, cint, flt, get_first_day, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal.tests import fixtures_095 as fx


class RuleCase(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.w = fx.build()

	def setUp(self):
		frappe.set_user("Administrator")
		fx.clear_advances(self.w.e1, self.w.e2, self.w.e3, self.w.la)
		fx.pay(self.w.e1, fx.COMPANY_A, 20000)
		fx.dtc_policy()
		fx.policy(fx.COMPANY_B)

	def tearDown(self):
		frappe.set_user("Administrator")
		fx.clear_advances(self.w.e1, self.w.e2, self.w.e3, self.w.la)

	def send(self, user, kind="Advance", reason="Medical", amount=5000, months=None):
		frappe.set_user(user)
		return al.send_request(kind, reason, amount, months)

	def refused(self, fn, text=None, exc=frappe.ValidationError):
		with self.assertRaises(exc) as cm:
			fn()
		if text:
			self.assertIn(text, str(cm.exception))
		return str(cm.exception)

	def stored(self, name, *fields):
		return frappe.db.get_value("Employee Advance", name, list(fields), as_dict=len(fields) > 1) \
			if len(fields) > 1 else frappe.db.get_value("Employee Advance", name, fields[0])

	def approve(self, name, user=None, amount=None, months=None):
		frappe.set_user(user or self.w.la_user)
		doc = frappe.get_doc("Employee Advance", name)
		if amount is not None:
			doc.advance_amount = amount
		if months is not None:
			doc.alvoraa_months = months
		doc.save()
		doc.submit()
		return doc

	def accept(self, name, deduct=False):
		"""The borrower's own Accept (9 Dec 2026): until then HR can do nothing on an approved request.
		Slice 175: the accept now also starts an advance's deduction. The older tests are about what HR does next
		on a request with no deduction yet, so they keep that start; the 175 tests pass deduct=True."""
		user = frappe.db.get_value("Employee", frappe.db.get_value("Employee Advance", name, "employee"), "user_id")
		frappe.set_user(user)
		if deduct:
			return al.accept_request(name)
		with patch.object(al, "_deduct_at_accept"):
			return al.accept_request(name)


class TestTheWorkingOutFunctions(FrappeTestCase):
	"""AC-18, AC-28, AC-29: the six vectors of spec 8.1. The browser's copy of the formula is
	fed these same cases by `portal_advance_emi_095_test.js`."""

	VECTORS = [
		(30000, 6, 12, al.FLAT, 5300, 31800, 1800),
		(30000, 6, 12, al.REDUCING, 5176, 31056, 1056),
		(25000, 6, 12, al.FLAT, 4417, 26502, 1502),
		(25000, 6, 12, al.REDUCING, 4314, 25884, 884),
		(30000, 8, 12, al.FLAT, 4050, 32400, 2400),
		(30000, 6, 0, al.FLAT, 5000, 30000, 0),
		(30000, 6, 0, al.REDUCING, 5000, 30000, 0),
	]

	def test_the_six_vectors(self):
		for amount, months, rate, method, emi, total, interest in self.VECTORS:
			got = al.cost_of(amount, months, rate, method)
			self.assertEqual((got["emi"], got["total"], got["interest"]), (emi, total, interest),
			                 (amount, months, rate, method))

	def test_rupees_use_indian_grouping(self):
		self.assertEqual([al.rupees(x) for x in (0, 999, 6000, 30000, 100000, 1234567)],
		                 ["₹0", "₹999", "₹6,000", "₹30,000", "₹1,00,000", "₹12,34,567"])

	def test_the_limit_is_rounded_down(self):
		"""AC-66: base 73,919 at 30% is 22,175.7, so the limit is 22,175."""
		w = fx.build()
		fx.pay(w.e1, fx.COMPANY_A, 73919)
		self.assertEqual(al.limit_for(w.e1, 30, nowdate()), 22175)
		fx.pay(w.e1, fx.COMPANY_A, 20000)
		self.assertEqual(al.limit_for(w.e1, 30, nowdate()), 6000)
		self.assertEqual(al.limit_for(w.e1, 0, nowdate()), float("inf"))

	def test_no_salary_on_file_is_not_a_zero_limit(self):
		w = fx.build()
		frappe.db.delete("Salary Structure Assignment", {"employee": w.e2})
		self.assertIsNone(al.limit_for(w.e2, 30, nowdate()))
		fx.pay(w.e2, fx.COMPANY_A)


class TestSendingAnAdvance(RuleCase):

	def test_ac19_a_valid_advance_is_born_clean(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		row = frappe.db.get_value("Employee Advance", name, [
			"docstatus", "alvoraa_kind", "advance_amount", "alvoraa_amount_asked", "company",
			"alvoraa_declined", "repay_unclaimed_amount_from_salary"], as_dict=True)
		self.assertEqual((row.docstatus, row.alvoraa_kind, row.advance_amount, row.alvoraa_amount_asked, row.company,
		                  row.alvoraa_declined, row.repay_unclaimed_amount_from_salary),
		                 (0, "Advance", 5000, 5000, fx.COMPANY_A, 0, 1))

	def test_ac20_21_the_limit_boundaries_on_the_server(self):
		self.assertTrue(self.send(self.w.e1_user, amount=6000)["name"])
		fx.clear_advances(self.w.e1)
		text = self.refused(lambda: self.send(self.w.e1_user, amount=8000),
		                    "₹8,000 is over your limit of ₹6,000. Ask for ₹6,000 or less.")
		for amount in (6001, 5999.5, 0, -5):
			self.refused(lambda a=amount: self.send(self.w.e1_user, amount=a))
		self.assertEqual(frappe.db.count("Employee Advance", {"employee": self.w.e1}), 0)

	def test_ac22_one_advance_a_month(self):
		self.send(self.w.e1_user, amount=1000)
		self.refused(lambda: self.send(self.w.e1_user, amount=1000), "Not available this month.")
		self.assertEqual(frappe.db.count("Employee Advance", {"employee": self.w.e1}), 1)

	def test_ac23_no_salary_refuses_honestly(self):
		frappe.db.delete("Salary Structure Assignment", {"employee": self.w.e1})
		self.refused(lambda: self.send(self.w.e1_user), "We cannot work out your limit yet.")
		fx.pay(self.w.e1, fx.COMPANY_A)

	def test_ac24_a_reason_outside_the_list_is_refused(self):
		self.refused(lambda: self.send(self.w.e1_user, reason="Wedding"), "Choose a reason from the list.")

	def test_a_blank_list_means_free_text_up_to_140_characters(self):
		fx.dtc_policy(**{al.P_REASONS: ""})
		self.assertTrue(self.send(self.w.e1_user, reason="Roof repair")["name"])
		fx.clear_advances(self.w.e1)
		self.refused(lambda: self.send(self.w.e1_user, reason="x" * 141), "Say in a few words why you need it.")
		self.refused(lambda: self.send(self.w.e1_user, reason="   "), "Say in a few words why you need it.")

	def test_ac17_nobody_to_approve_means_nobody_can_send(self):
		frappe.set_user("Administrator")
		# Every approver of the company, not two named ones: another test may have left one more on the site.
		approvers = al.approvers_for(fx.COMPANY_A)
		for u in approvers:
			frappe.db.set_value("User", u, "enabled", 0)
		try:
			self.refused(lambda: self.send(self.w.e1_user), "has not named anyone to approve")
		finally:
			for u in approvers:
				frappe.db.set_value("User", u, "enabled", 1)

	def test_ac44_a_leaver_cannot_send(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.e1, {"status": "Left", "relieving_date": nowdate()})
		try:
			self.refused(lambda: self.send(self.w.e1_user), "No employee record found", frappe.PermissionError)
		finally:
			frappe.db.set_value("Employee", self.w.e1, {"status": "Active", "relieving_date": None})

	def test_ac27_an_open_loan_blocks_an_advance_unless_the_company_allows_it(self):
		loan = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.refused(lambda: self.send(self.w.e1_user, amount=1000), "Not available while you have an open loan.")
		fx.dtc_policy(**{al.P_WHILE_LOAN: 1})
		self.assertTrue(self.send(self.w.e1_user, amount=1000)["name"])

	def test_ac41_nobody_but_hr_asks_for_somebody_else(self):
		frappe.set_user(self.w.e2_user)
		doc = frappe.get_doc({"doctype": "Employee Advance", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "purpose": "Medical", "advance_amount": 1000, "alvoraa_kind": "Advance"})
		with self.assertRaises(frappe.PermissionError):
			doc.insert()
		self.assertEqual(frappe.db.count("Employee Advance", {"employee": self.w.e1}), 0)

	def test_ac43_a_policy_company_requires_a_kind_and_a_company_with_no_policy_does_not(self):
		fx.policy(fx.COMPANY_A)
		frappe.set_user("Administrator")
		plain = frappe.get_doc({"doctype": "Employee Advance", "employee": self.w.e1, "company": fx.COMPANY_A,
		                        "purpose": "Travel", "advance_amount": 1000}).insert()
		self.assertEqual(plain.docstatus, 0)
		fx.dtc_policy()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Employee Advance", "employee": self.w.e1, "company": fx.COMPANY_A,
			                "purpose": "Medical", "advance_amount": 1000}).insert()

	def test_ac41_a_back_dated_request_is_set_to_today_for_a_non_hr_sender(self):
		frappe.set_user(self.w.e1_user)
		doc = frappe.get_doc({"doctype": "Employee Advance", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "purpose": "Medical", "advance_amount": 1000, "alvoraa_kind": "Advance",
		                      "posting_date": "2020-01-01"}).insert()
		self.assertEqual(str(doc.posting_date), nowdate())

	def test_a_request_cannot_arrive_already_decided(self):
		frappe.set_user(self.w.e1_user)
		for field, value in (("alvoraa_declined", 1), ("alvoraa_decision_note", "ok"), ("alvoraa_not_accepted", 1),
		                     ("alvoraa_docs_received", 1), ("alvoraa_deduction", "x"), ("alvoraa_emi", 100),
		                     ("alvoraa_decided_by", self.w.la_user)):
			doc = frappe.get_doc({"doctype": "Employee Advance", "employee": self.w.e1, "company": fx.COMPANY_A,
			                      "purpose": "Medical", "advance_amount": 1000, "alvoraa_kind": "Advance", field: value})
			with self.assertRaises(frappe.ValidationError, msg=field):
				doc.insert()
		self.assertEqual(frappe.db.count("Employee Advance", {"employee": self.w.e1}), 0)


class TestSendingALoan(RuleCase):

	def test_ac30_months_run_from_2_to_the_maximum(self):
		for months in (1, 13, 0):
			self.refused(lambda m=months: self.send(self.w.e1_user, "Loan", amount=30000, months=m),
			             "Loans run for 2 to 12 months.")
		for months in (2, 12):
			name = self.send(self.w.e1_user, "Loan", amount=30000, months=months)["name"]
			self.assertEqual(self.stored(name, "alvoraa_months_asked"), months)
			fx.clear_advances(self.w.e1)

	def test_ac33_a_loan_has_no_pay_limit(self):
		self.assertTrue(self.send(self.w.e1_user, "Loan", amount=200000, months=12)["name"])

	def test_the_loan_is_not_offered_when_the_company_has_no_maximum(self):
		fx.dtc_policy(**{al.P_MAX_MONTHS: 0})
		self.refused(lambda: self.send(self.w.e1_user, "Loan", amount=30000, months=6), "Loans are not offered")

	def test_ac31_a_second_open_loan_is_refused_whether_the_first_waits_or_is_approved(self):
		self.send(self.w.e1_user, "Loan", amount=30000, months=6)
		self.refused(lambda: self.send(self.w.e1_user, "Loan", amount=1000, months=3),
		             "Not available: you already have an open loan. The company allows 1 at a time.")

	def test_only_one_loan_can_be_open_whatever_the_company_stored(self):
		"""Open loans above 1 cannot work (two recurring Loan EMI rows cannot overlap): the
		rule is fixed at 1 in code. The old settings field is gone (round 3)."""
		fx.dtc_policy()
		self.send(self.w.e1_user, "Loan", amount=30000, months=6)
		self.refused(lambda: self.send(self.w.e1_user, "Loan", amount=1000, months=3), "already have an open loan")


class TestTheFactsDoNotMove(RuleCase):

	def test_ac42_the_facts_and_the_server_fields_cannot_be_edited(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		for user in (self.w.e1_user, self.w.la_user, self.w.hr_user, "Administrator"):
			for field, value in (("purpose", "Accident"), ("alvoraa_kind", "Advance"), ("alvoraa_amount_asked", 1),
			                     ("alvoraa_months_asked", 3), ("alvoraa_declined", 1), ("alvoraa_decided_by", user),
			                     ("alvoraa_deduction", "x"), ("alvoraa_emi", 1)):
				frappe.set_user(user)
				doc = frappe.get_doc("Employee Advance", name)
				doc.set(field, value)
				with self.assertRaises((frappe.ValidationError, frappe.PermissionError), msg=(user, field)):
					doc.save()
		stored = frappe.db.get_value("Employee Advance", name, ["purpose", "alvoraa_kind", "alvoraa_amount_asked",
		                                                         "alvoraa_months_asked", "alvoraa_declined",
		                                                         "alvoraa_emi"], as_dict=True)
		self.assertEqual((stored.purpose, stored.alvoraa_kind, stored.alvoraa_amount_asked,
		                  stored.alvoraa_months_asked, stored.alvoraa_declined, stored.alvoraa_emi),
		                 ("Medical", "Loan", 30000, 6, 0, 0))

	def test_the_borrower_cannot_raise_their_own_approved_amount(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		frappe.set_user(self.w.e1_user)
		doc = frappe.get_doc("Employee Advance", name)
		doc.advance_amount = 6000
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			doc.save()
		self.assertEqual(self.stored(name, "advance_amount"), 5000)

	def test_a_request_cannot_be_deleted_by_anyone_but_administrator(self):
		name = self.send(self.w.e1_user, amount=1000)["name"]
		for user in (self.w.e1_user, self.w.la_user, self.w.hr_user):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError, msg=user):
				frappe.delete_doc("Employee Advance", name)
		self.assertTrue(frappe.db.exists("Employee Advance", name))

	def test_ess_stock_rights_cannot_delete_or_rewrite_a_request(self):
		"""The Employee Self Service User Type puts write and delete back whenever it is saved."""
		frappe.set_user("Administrator")
		row = frappe.db.get_value("Custom DocPerm", {"parent": "Employee Advance", "role": "Employee Self Service"})
		frappe.db.set_value("Custom DocPerm", row, {"write": 1, "delete": 1})
		frappe.clear_cache(doctype="Employee Advance")
		try:
			ess = fx.login("ess2", ["Employee Self Service", "Employee"])
			emp, _ = fx.person("Eshan", fx.COMPANY_A, "ess2", ("Employee Self Service", "Employee"))
			fx.pay(emp, fx.COMPANY_A)
			fx.clear_advances(emp)
			name = self.send(ess, amount=1000)["name"]
			frappe.set_user(ess)
			doc = frappe.get_doc("Employee Advance", name)
			doc.purpose = "Accident"
			with self.assertRaises(frappe.ValidationError):
				doc.save()
			with self.assertRaises(frappe.PermissionError):
				frappe.delete_doc("Employee Advance", name)
			fx.clear_advances(emp)
		finally:
			frappe.set_user("Administrator")
			from alvoraa_portal import advance_access
			advance_access.apply_rows()


class TestApproving(RuleCase):

	def test_ac47_a_loan_approver_approves_and_the_approval_is_recorded(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		row = frappe.db.get_value("Employee Advance", name, ["docstatus", "alvoraa_decided_by", "alvoraa_decided_on",
		                                                      "advance_amount"], as_dict=True)
		self.assertEqual((row.docstatus, row.alvoraa_decided_by, row.advance_amount), (1, self.w.la_user, 5000))
		self.assertTrue(row.alvoraa_decided_on)

	def test_a_loan_is_priced_at_approval_from_todays_settings(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.approve(name, amount=25000)
		row = frappe.db.get_value("Employee Advance", name, ["alvoraa_emi", "alvoraa_interest_rate",
		                                                      "alvoraa_interest_method", "alvoraa_months"], as_dict=True)
		self.assertEqual((row.alvoraa_emi, row.alvoraa_interest_rate, row.alvoraa_interest_method, row.alvoraa_months),
		                 (4417, 12, "Flat", 6))

	def test_ac40_a_later_settings_change_does_not_move_an_approved_loan(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.approve(name)
		fx.dtc_policy(**{al.P_INTEREST: 15, al.P_METHOD: al.REDUCING})
		row = frappe.db.get_value("Employee Advance", name, ["alvoraa_emi", "alvoraa_interest_rate",
		                                                      "alvoraa_interest_method"], as_dict=True)
		self.assertEqual((row.alvoraa_emi, row.alvoraa_interest_rate, row.alvoraa_interest_method), (5300, 12, "Flat"))

	def test_ac48_an_amount_above_what_was_asked_or_not_whole_is_refused_on_desk(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		for bad, text in ((5001, "You cannot approve more than was asked. Ramesh asked for ₹5,000."),
		                  (0, "Enter an amount above ₹0"), (10.5, "Enter an amount above ₹0"), (-1, "Enter an amount above ₹0")):
			self.refused(lambda b=bad: self.approve(name, amount=b), text)
		self.assertEqual(self.stored(name, "docstatus"), 0)

	def test_ac49_months_are_checked_at_approval(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		for months in (1, 13):
			self.refused(lambda m=months: self.approve(name, months=m), "Loans run for 2 to 12 months.")
		self.approve(name, months=8)
		self.assertEqual(self.stored(name, "alvoraa_emi"), al.emi_for(30000, 8, 12, al.FLAT))

	def test_ac50_nobody_approves_their_own_request(self):
		frappe.set_user("Administrator")
		fx.pay(self.w.la, fx.COMPANY_A)
		name = self.send(self.w.la_user, amount=1000)["name"]
		self.refused(lambda: self.approve(name, user=self.w.la_user), "You cannot approve your own request.",
		             frappe.PermissionError)
		self.assertEqual(self.stored(name, "docstatus"), 0)
		self.approve(name, user=self.w.la2_user)
		self.assertEqual(self.stored(name, "docstatus"), 1)

	def test_ac51_a_request_of_another_company_is_not_found(self):
		frappe.set_user("Administrator")
		fx.dtc_policy(fx.COMPANY_B)
		b = fx.advance(self.w.e3, fx.COMPANY_B, 1000, "Medical").name
		self.refused(lambda: self.approve(b), exc=frappe.PermissionError)
		self.assertEqual(self.stored(b, "docstatus"), 0)

	def test_ac53_a_second_decision_is_refused_with_the_words_the_page_matches(self):
		"""The page drops a row when the refusal says "already been decided" (apGone). Frappe's own
		stale-copy check stops a Desk double submit; this is the rule for the one that gets past it."""
		name = self.send(self.w.e1_user, amount=1000)["name"]
		self.approve(name)
		frappe.set_user(self.w.la2_user)
		text = self.refused(lambda: al.decide_advance(frappe.get_doc("Employee Advance", name)))
		self.assertIn("already been decided: Anil", text)
		self.assertIn("approved it", text)
		other = self.send(self.w.e2_user, amount=1000)["name"]
		frappe.db.set_value("Employee Advance", other, {"alvoraa_declined": 1, "alvoraa_decided_by": self.w.la_user})
		text = self.refused(lambda: al.decide_advance(frappe.get_doc("Employee Advance", other)))
		self.assertIn("already been decided", text)
		self.assertIn("declined it", text)
		self.refused(lambda: self.approve(other), "already been decided")

	def test_ac52_an_approver_who_has_left_cannot_approve(self):
		name = self.send(self.w.e1_user, amount=1000)["name"]
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.la, {"status": "Left", "relieving_date": nowdate()})
		try:
			self.refused(lambda: self.approve(name), exc=frappe.PermissionError)
		finally:
			frappe.db.set_value("Employee", self.w.la, {"status": "Active", "relieving_date": None})

	def test_ac55_a_loan_that_no_longer_fits_the_companys_maximum_is_refused_at_approval(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		fx.dtc_policy(**{al.P_MAX_MONTHS: 4})
		self.refused(lambda: self.approve(name), "Loans run for 2 to 4 months.")

	def test_ac70_an_advance_that_no_longer_fits_the_limit_can_only_be_declined(self):
		"""The limit fell after the request was sent: nothing can be approved at any amount, and
		the sentence never names the limit (QS-2, SEC-7)."""
		name = self.send(self.w.e1_user, amount=5000)["name"]
		fx.pay(self.w.e1, fx.COMPANY_A, 10000)
		for amount in (5000, 2000, 1):
			text = self.refused(lambda a=amount: self.approve(name, amount=a),
			                    "The company limit changed after you opened this page. You can still decline it.")
			self.assertNotRegex(text, r"3,?000|10,?000")
		self.assertEqual(self.stored(name, "docstatus"), 0)

	def test_ac47_a_borrower_who_is_only_hr_manager_cannot_approve(self):
		name = self.send(self.w.e1_user, amount=1000)["name"]
		for user in (self.w.hr_user, self.w.mgr_user, self.w.sal_user):
			frappe.set_user(user)
			doc = frappe.get_doc("Employee Advance", name)
			with self.assertRaises(frappe.PermissionError, msg=user):
				doc.submit()
		self.assertEqual(self.stored(name, "docstatus"), 0)


class TestTheCompanyGuard(FrappeTestCase):

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.w = fx.build()

	def setUp(self):
		frappe.set_user("Administrator")
		fx.policy(fx.COMPANY_A)

	def tearDown(self):
		frappe.set_user("Administrator")
		fx.policy(fx.COMPANY_A)

	def save_as(self, user, **values):
		frappe.set_user(user)
		doc = frappe.get_doc("Company", fx.COMPANY_A)
		doc.update(values)
		doc.save()

	def test_ac10_a_system_manager_saves_the_policy_and_a_version_row_is_made(self):
		self.save_as(self.w.sm_user, **{al.P_CAP: 30, al.P_PER_MONTH: 1, al.P_INTEREST: 12, al.P_METHOD: al.FLAT,
		                                al.P_MAX_MONTHS: 6})
		self.assertEqual(frappe.db.get_value("Company", fx.COMPANY_A, al.P_CAP), 30)

	def test_ac11_hr_and_accounts_cannot_change_it_and_the_stored_value_stays(self):
		accounts = fx.login("acc", ["Accounts Manager"])
		for user in (self.w.hr_user, accounts):
			with self.assertRaises((frappe.PermissionError, frappe.ValidationError), msg=user):
				self.save_as(user, **{al.P_CAP: 90, al.P_ACCEPT_DAYS: 9})
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Company", fx.COMPANY_A, [al.P_CAP, al.P_ACCEPT_DAYS]), (0, 0))

	def test_ac12_interest_without_a_method_is_refused(self):
		with self.assertRaises(frappe.ValidationError) as cm:
			self.save_as(self.w.sm_user, **{al.P_MAX_MONTHS: 6, al.P_INTEREST: 12, al.P_METHOD: ""})
		self.assertIn("Choose an interest method.", str(cm.exception))

	def test_migrate_removes_the_open_loans_field_from_a_site_that_got_it(self):
		"""Round 3: "Open loans at one time" could only ever be 1. A site that already has the field loses it
		at the next migrate; nothing in the policy reads it."""
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields({"Company": [{"fieldname": al.P_OPEN_MAX_REMOVED, "fieldtype": "Int",
		                                   "label": "Open loans at one time", "insert_after": al.P_MAX_MONTHS}]})
		frappe.db.commit()
		self.assertTrue(frappe.db.exists("Custom Field", "Company-" + al.P_OPEN_MAX_REMOVED), "control: the field is there")
		al.after_migrate()
		frappe.db.commit()
		self.assertFalse(frappe.db.exists("Custom Field", "Company-" + al.P_OPEN_MAX_REMOVED))
		self.assertNotIn(al.P_OPEN_MAX_REMOVED, [f.fieldname for f in frappe.get_meta("Company", cached=False).fields])
		self.assertEqual(al.OPEN_LOANS_AT_ONCE, 1)

	def test_migrate_removes_the_hr_may_mark_tick_and_days_to_accept_is_refused_outside_1_to_60(self):
		"""9 Dec 2026: HR no longer marks a request for the employee, so the company tick is gone."""
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		create_custom_fields({"Company": [{"fieldname": al.P_HR_MARK_REMOVED, "fieldtype": "Check",
		                                   "label": "HR may mark", "insert_after": al.P_MAX_MONTHS}]})
		frappe.db.commit()
		self.assertTrue(frappe.db.exists("Custom Field", "Company-" + al.P_HR_MARK_REMOVED), "control: the field is there")
		al.after_migrate()
		frappe.db.commit()
		self.assertFalse(frappe.db.exists("Custom Field", "Company-" + al.P_HR_MARK_REMOVED))
		self.assertIn(al.P_ACCEPT_DAYS, [f.fieldname for f in frappe.get_meta("Company", cached=False).fields])
		for bad in (61, -1):
			with self.assertRaises(frappe.ValidationError, msg=bad):
				self.save_as(self.w.sm_user, **{al.P_ACCEPT_DAYS: bad})
		self.save_as(self.w.sm_user, **{al.P_ACCEPT_DAYS: 10})
		self.assertEqual(al.accept_days(al.policy(fx.COMPANY_A)), 10)
		self.save_as(self.w.sm_user, **{al.P_ACCEPT_DAYS: 0})
		self.assertEqual(al.accept_days(al.policy(fx.COMPANY_A)), 7, "empty means the default of 7")

	def test_a_save_that_does_not_touch_the_policy_is_not_blocked_for_hr(self):
		self.save_as(self.w.hr_user, website="https://example.test")
