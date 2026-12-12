"""ALV-625 and ALV-626: the warning before a deduction goes onto a month whose slip is already submitted,
and one owner for the link between an advance and its deduction.

What each test is for (and what it is not):

* The MONEY tests are the point. `confirmed` must never get past a slip for an EARLIER month, and the
  warning path must write NOTHING. "Nothing" is proved by counting Additional Salary rows, comments and the
  request's own `modified`, not by reading the reply.
* The slip is written straight into the table, as the existing `_slip` fixture does. A real slip is made by
  the payroll run; `create_deduction` reads only `employee`, `docstatus`, `start_date` and `end_date`. That
  is a fixture shaped differently from the app's own write, said here so nobody copies it as if it were
  not. A slip made by the payroll run was tried as a control and dropped (it needs a fiscal year, a holiday
  list and a structure assignment from 2020 that this fixture company does not have): it is on the hand-test list.
* Both refusals go to the security log; the log is read from its handler, not from a mock of `refuse`.
"""

import json
import logging
import re

import frappe
from frappe.utils import add_months, get_first_day, get_last_day, getdate
from werkzeug.test import Client
from frappe.app import application

from alvoraa_portal import advance_loans as al
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_hr_payroll_095 import HrCase
from alvoraa_portal.tests import test_advance_qa_095 as qa
from alvoraa_portal.tests.test_leaver_report_089 import _Log

STOCK = "/api/method/hrms.hr.doctype.employee_advance.employee_advance.create_return_through_additional_salary"
OVERRIDE = "alvoraa_portal.advance_loans.create_return_through_additional_salary"


def legacy(w, amount=5000):
	"""A request with no kind: one made on Desk before the feature existed (the app now refuses to insert one in a
	company with a policy, so the kind is cleared after the insert)."""
	name = fx.advance(w.e1, amount=amount, reason="Medical").name
	frappe.db.set_value("Employee Advance", name, al.KIND, None)
	# Marked accepted on purpose. This is the control for ALV-626: it must isolate the KIND and
	# nothing else. RULE-F (`_refuse_if_closed`) is a separate gate, and it covers a kindless
	# request too whenever the company has a policy, so an unaccepted control would be refused
	# for a reason that has nothing to do with the kind. RULE-F has its own tests.
	frappe.db.set_value("Employee Advance", name, al.ACCEPTED, 1)
	frappe.db.commit()
	return name


class _Deduction(HrCase):
	def setUp(self):
		super().setUp()
		fx.dtc_policy(**{al.P_PER_MONTH: 0})        # several requests for one person in one month, as the tests below need
	def slip(self, month_start, employee=None, docstatus=1):
		name = "A625-" + frappe.generate_hash(length=8)
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": employee or self.w.e1, "company": fx.COMPANY_A,
		                      "posting_date": get_last_day(month_start), "start_date": month_start,
		                      "end_date": get_last_day(month_start), "currency": "INR", "exchange_rate": 1})
		doc.name = name
		doc.db_insert()
		frappe.db.set_value("Salary Slip", name, "docstatus", docstatus, update_modified=False)
		self.addCleanup(lambda: (frappe.db.delete("Salary Slip", {"name": name}), frappe.db.commit()))
		return name

	def deductions(self, **filters):
		"""Only the two deduction components: the existing amend test leaves three plain rows behind on this employee."""
		return frappe.db.count("Additional Salary", {"employee": self.w.e1, "salary_component": ["in", list(al.COMPONENTS)], **filters})

	def advance(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		self.as_hr()
		return name

	def the_loan(self):
		name = self.loan()
		self.as_hr()
		self.docs_received(name)       # slice 175: the tick would also make the deduction, and these tests start before it
		return name

	def state(self, name):
		"""Everything the warning path must leave exactly as it found it."""
		return {
			"rows": self.deductions(),
			"comments": frappe.db.count("Comment", {"reference_doctype": "Employee Advance", "reference_name": name}),
			"modified": str(frappe.db.get_value("Employee Advance", name, "modified")),
			"deduction": self.stored(name, al.DEDUCTION),
		}

	def stock_row(self, name, docstatus=1, **over):
		"""An Additional Salary of the shape hrms' own "Deduction from Salary" button produces, saved by HR."""
		frappe.set_user("Administrator")
		row = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "salary_component": "Advance Recovery", "amount": 5000, "currency": "INR",
		                      "payroll_date": self.start, "overwrite_salary_structure_amount": 0,
		                      "ref_doctype": "Employee Advance", "ref_docname": name, **over}).insert()
		if docstatus >= 1:
			row.submit()
		if docstatus == 2:
			row.cancel()
		self.as_hr()
		return row.name


class TestAlv625TheWarning(_Deduction):
	def test_a_slip_for_this_month_asks_first_and_writes_nothing_at_all(self):
		name = self.advance()
		slip = self.slip(self.start)
		before = self.state(name)
		out = al.create_deduction(name, self.month)
		self.assertEqual(set(out), {"needs_confirm", "slip", "message"})
		self.assertEqual((out["needs_confirm"], out["slip"]), (1, slip))
		for words in (self.start.strftime("%B %Y"), slip, "cancel that slip and make it again", "choose next month",
		              "nothing will be taken from pay for that month"):
			self.assertIn(words, out["message"])
		self.assertNotIn("EMI", out["message"], "the advance wording, not the loan one")
		self.assertEqual(self.state(name), before, "the warning wrote something")

	def test_for_a_loan_the_message_also_says_one_emi_short_and_the_page_still_says_paid(self):
		name = self.the_loan()
		self.slip(self.start)
		before = self.state(name)
		out = al.create_deduction(name, self.month)
		self.assertEqual(out["needs_confirm"], 1)
		self.assertIn("one EMI short", out["message"])
		self.assertIn("still show that month as paid", out["message"])
		self.assertEqual(self.state(name), before)

	def test_a_slip_for_next_month_warns_too(self):
		name = self.advance()
		nxt = add_months(self.start, 1)
		self.slip(nxt)
		self.assertEqual(al.create_deduction(name, str(nxt)[:7])["needs_confirm"], 1)
		self.assertFalse(self.stored(name, al.DEDUCTION))

	def test_confirmed_makes_exactly_one_row_and_one_note_that_names_no_person_and_no_amount(self):
		name = self.advance()
		slip = self.slip(self.start)
		out = al.create_deduction(name, self.month, confirmed=1)
		self.assertNotIn("needs_confirm", out)
		(row,) = frappe.get_all("Additional Salary", filters={"employee": self.w.e1, "docstatus": 1},
		                        fields=["name", "amount", "ref_docname"])
		self.assertEqual((row.name, row.amount, row.ref_docname), (out["deduction"], 5000, name))
		self.assertEqual(self.stored(name, al.DEDUCTION), row.name)
		notes = [c for c in frappe.get_all("Comment", filters={"reference_doctype": "Employee Advance", "reference_name": name,
		                                                       "comment_type": "Info"}, pluck="content") if slip in c]
		self.assertEqual(len(notes), 1, notes)
		self.assertIn(slip, notes[0])
		self.assertIn(self.start.strftime("%B %Y"), notes[0])
		for private in ("5000", "Ramesh", self.w.e1):
			self.assertNotIn(private, notes[0])

	def test_confirming_twice_makes_one_row_and_the_second_call_is_refused(self):
		name = self.advance()
		self.slip(self.start)
		al.create_deduction(name, self.month, confirmed=1)
		self.refused(lambda: al.create_deduction(name, self.month, confirmed=1), "already exists")
		self.assertEqual(self.deductions(), 1)

	def test_the_flag_never_gets_past_a_slip_for_an_earlier_month(self):
		"""The money test. last month's slip is submitted; every spelling of 'confirmed' is refused and nothing is written."""
		name = self.advance()
		last = add_months(self.start, -1)
		self.slip(last)
		before = self.state(name)
		for flag in (1, "1", True, 5):
			msg = self.refused(lambda: al.create_deduction(name, str(last)[:7], confirmed=flag),
			                   "A salary slip for last month has already been made")
			self.assertIn("Choose this month or a later one", msg)
			self.assertEqual(self.state(name), before, "confirmed=%r wrote something" % (flag,))
		al.create_deduction(name, self.month, confirmed=0)      # control: this month, no slip, still fine
		self.assertEqual(self.deductions(), 1)

	def test_no_slip_a_draft_a_cancelled_one_and_somebody_elses_do_not_warn(self):
		for kind, make in (("none", lambda: None),
		                   ("draft", lambda: self.slip(self.start, docstatus=0)),
		                   ("cancelled", lambda: self.slip(self.start, docstatus=2)),
		                   ("colleague's", lambda: self.slip(self.start, employee=self.w.e2))):
			with self.subTest(kind):
				fx.clear_advances(self.w.e1)
				name = self.advance()
				make()
				out = al.create_deduction(name, self.month)
				self.assertNotIn("needs_confirm", out)
				self.assertEqual(self.deductions(), 1)
				self.as_hr()

	def test_the_confirmed_call_runs_every_check_again(self):
		name = self.advance()
		self.slip(self.start)
		before = self.state(name)
		# somebody who is not this company's HR Manager
		for user in (self.w.hu_user, self.w.la_user, self.w.e2_user, self.w.e1_user):
			frappe.set_user(user)
			self.refused(lambda: al.create_deduction(name, self.month, confirmed=1), exc=frappe.PermissionError)
		self.as_hr()
		# a request that is not yet approved
		fresh = fx.advance(self.w.e1, amount=1000, reason="Medical").name
		self.as_hr()
		self.refused(lambda: al.create_deduction(fresh, self.month, confirmed=1), "declined")
		# a loan whose documents were never ticked
		loan = self.loan()
		self.as_hr()
		self.refused(lambda: al.create_deduction(loan, self.month, confirmed=1), "Tick the")
		self.assertEqual(self.state(name), before)
		self.assertEqual(self.deductions(), 0)


class TestAlv626OneOwner(_Deduction):
	def test_the_stock_button_is_refused_for_an_advance_and_a_loan_but_not_for_a_request_with_no_kind(self):
		blank = legacy(self.w, 500)
		adv = self.advance()
		loan = self.the_loan()
		frappe.set_user(self.w.hr_user)
		payload = lambda n: json.dumps({"name": n, "employee": self.w.e1, "company": fx.COMPANY_A, "currency": "INR",
		                                "paid_amount": 100, "claimed_amount": 0, "doctype": "Employee Advance"})
		with _Log() as log:
			self.refused(lambda: al.create_return_through_additional_salary(payload(adv)), "Create deduction", frappe.PermissionError)
		lines = [json.loads(x) for x in log.lines if "ALV-626" in x]
		self.assertEqual(len(lines), 1, log.lines)
		self.assertEqual((lines[0]["name"], lines[0]["user"], lines[0]["rule"], lines[0]["doctype"]),
		                 (adv, self.w.hr_user, "ALV-626", "Employee Advance"))
		self.assertEqual(set(lines[0]), {"event", "at", "user", "endpoint", "doctype", "name", "rule"})
		self.assertNotIn("5000", json.dumps(lines[0]))
		self.refused(lambda: al.create_return_through_additional_salary(payload(loan)), "monthly parts")   # the loan refusal is unchanged
		before = frappe.db.count("Additional Salary")
		made = al.create_return_through_additional_salary(payload(blank))              # control: no kind keeps the stock behaviour
		self.assertEqual((made.doctype, made.ref_docname, made.amount), ("Additional Salary", blank, 100))
		self.assertTrue(made.is_new())
		self.assertEqual(frappe.db.count("Additional Salary"), before, "the stock call only builds, it must not save")

	def test_a_browser_cannot_talk_its_way_round_by_leaving_out_or_changing_the_kind(self):
		adv = self.advance()
		for lie in ({}, {"alvoraa_kind": ""}, {"alvoraa_kind": None}, {"alvoraa_kind": "Other"}):
			with self.subTest(lie=lie):
				doc = json.dumps({"name": adv, "employee": self.w.e1, "company": fx.COMPANY_A, "currency": "INR",
				                  "paid_amount": 100, "claimed_amount": 0, "doctype": "Employee Advance", **lie})
				self.refused(lambda: al.create_return_through_additional_salary(doc), exc=frappe.PermissionError)

	def test_a_live_row_that_points_at_the_request_stops_a_second_one_and_is_logged(self):
		name = self.advance()
		row = self.stock_row(name)
		before = self.state(name)
		with _Log() as log:
			msg = self.refused(lambda: al.create_deduction(name, self.month), row, frappe.PermissionError)
		self.assertIn("A second one would take the money twice", msg)
		self.assertEqual(len([x for x in log.lines if "ALV-626" in x and name in x]), 1, log.lines)
		self.assertEqual(self.state(name), before)
		# the same with the confirmed flag and a slip: the flag does not get past it either
		self.slip(self.start)
		self.refused(lambda: al.create_deduction(name, self.month, confirmed=1), row, frappe.PermissionError)
		self.assertEqual(self.state(name), before)

	def test_a_draft_row_blocks_a_cancelled_and_a_disabled_row_and_another_requests_row_do_not(self):
		name, other = self.advance(), None
		draft = self.stock_row(name, docstatus=0)
		msg = self.refused(lambda: al.create_deduction(name, self.month), draft, frappe.PermissionError)
		# the row that blocks here is a DRAFT, and a draft cannot be cancelled - only deleted. The
		# refusal must say both ways out, or HR is sent to look for a Cancel button that is not there.
		self.assertIn("cancel it if it is submitted", msg)
		self.assertIn("delete it if it is still a draft", msg)
		frappe.set_user("Administrator")
		frappe.db.delete("Additional Salary", {"name": draft})
		self.as_hr()
		dead = self.stock_row(name, docstatus=2)
		off = self.stock_row(name)
		frappe.db.set_value("Additional Salary", off, "disabled", 1)
		other = fx.advance(self.w.e1, amount=700, reason="Medical").name
		self.stock_row(other)
		out = al.create_deduction(name, self.month)       # none of those three may block
		self.assertEqual(set(out), {"name", "deduction"})
		self.assertTrue(dead and off)

	def test_the_other_direction_is_NOT_closed_hr_can_still_type_a_second_row_by_hand(self):
		"""Recorded, not wished away: after Create deduction, HR can insert an Additional Salary that points at the
		request, because nothing validates the Additional Salary side. The impact analysis calls this by design."""
		name = self.advance()
		al.create_deduction(name, self.month)
		frappe.set_user(self.w.hr_user)
		second = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e1, "company": fx.COMPANY_A,
		                         "salary_component": "Advance Recovery", "amount": 5000, "currency": "INR",
		                         "payroll_date": self.start, "overwrite_salary_structure_amount": 0,
		                         "ref_doctype": "Employee Advance", "ref_docname": name}).insert()
		self.assertTrue(second.name)
		self.assertEqual(self.deductions(docstatus=["<", 2]), 2)


class TestAlv625Alv626OverHttp(qa.TestTheDoorsOverHttp):
	"""A browser's own request: POST, CSRF token, the reply's `message`. Every inherited test of the parent class is
	switched off below, so this class runs only its own."""

	def setUp(self):
		super().setUp()
		fx.dtc_policy(**{al.P_PER_MONTH: 0})
		self.nm = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(self.nm)
		frappe.set_user("Administrator")
		self.addCleanup(lambda: fx.clear_advances(self.w.e1))

	def slip(self, month_start, employee=None):
		name = "A625H-" + frappe.generate_hash(length=8)
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": employee or self.w.e1, "company": fx.COMPANY_A,
		                      "posting_date": get_last_day(month_start), "start_date": month_start,
		                      "end_date": get_last_day(month_start), "currency": "INR", "exchange_rate": 1})
		doc.name = name
		doc.db_insert()
		frappe.db.set_value("Salary Slip", name, "docstatus", 1, update_modified=False)
		frappe.db.commit()
		self.addCleanup(lambda: (frappe.db.delete("Salary Slip", {"name": name}), frappe.db.commit()))
		return name

	def rows(self):
		return frappe.db.count("Additional Salary", {"employee": self.w.e1, "salary_component": ["in", list(al.COMPONENTS)]})

	def test_625_over_http_the_reply_is_needs_confirm_and_nothing_is_written_until_confirmed_is_sent(self):
		slip = self.slip(get_first_day(frappe.utils.nowdate()))
		hr, head = self.session(self.w.hr_user)
		r = self.call(hr, "post", qa.DEDUCT, head, {"name": self.nm, "salary_month": self.month})
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(r.headers.get("Cache-Control"), "no-store")
		body = json.loads(r.get_data(as_text=True))["message"]
		self.assertEqual((body["needs_confirm"], body["slip"]), (1, slip))
		self.assertEqual(self.rows(), 0)
		self.assertFalse(frappe.db.get_value("Employee Advance", self.nm, al.DEDUCTION))
		for flag in ("0", "", "true", "yes", "abc"):          # only a number that reads as 1 is a confirmation
			r = self.call(hr, "post", qa.DEDUCT, head, {"name": self.nm, "salary_month": self.month, "confirmed": flag})
			self.assertEqual(json.loads(r.get_data(as_text=True))["message"].get("needs_confirm"), 1, flag)
			self.assertEqual(self.rows(), 0, "confirmed=%r wrote a row" % flag)
		r = self.call(hr, "post", qa.DEDUCT, head, {"name": self.nm, "salary_month": self.month, "confirmed": "1"})
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(self.rows(), 1)
		self.assertTrue(frappe.db.get_value("Employee Advance", self.nm, al.DEDUCTION))

	def test_625_over_http_the_flag_cannot_override_a_past_month(self):
		self.slip(add_months(get_first_day(frappe.utils.nowdate()), -1))
		hr, head = self.session(self.w.hr_user)
		last = str(add_months(get_first_day(frappe.utils.nowdate()), -1))[:7]
		r = self.call(hr, "post", qa.DEDUCT, head, {"name": self.nm, "salary_month": last, "confirmed": "1"})
		self.assertNotEqual(r.status_code, 200)
		self.assertIn("A salary slip for last month has already been made", r.get_data(as_text=True))
		self.assertEqual(self.rows(), 0)

	def test_625_over_http_only_this_companys_hr_manager_may_call_it_so_the_flag_adds_no_power(self):
		self.slip(get_first_day(frappe.utils.nowdate()))
		hrb_emp, hrb_user = fx.person("Ravi", fx.COMPANY_B, "a625hrb", ("Employee", "HR Manager"))
		self.login_ready(hrb_user)
		self.login_ready(self.w.hu_user)
		for who, user in (("the borrower", self.w.e1_user), ("a colleague", self.w.e2_user), ("HR User", self.w.hu_user),
		                  ("the line manager", self.w.mgr_user), ("the loan approver", self.w.la_user),
		                  ("another company's HR Manager", hrb_user)):
			client, head = self.session(user)
			for flag in ("0", "1"):
				r = self.call(client, "post", qa.DEDUCT, head, {"name": self.nm, "salary_month": self.month, "confirmed": flag})
				self.assertNotEqual(r.status_code, 200, "%s with confirmed=%s" % (who, flag))
				self.assertNotIn("needs_confirm", r.get_data(as_text=True), who)
		self.assertNotEqual(self.call(Client(application), "post", qa.DEDUCT, data={"name": self.nm, "salary_month": self.month, "confirmed": "1"}).status_code, 200, "guest")
		self.assertEqual(self.rows(), 0)
		# What the flag does NOT add: the one person who can send it can already write an Additional Salary by hand.
		frappe.set_user(self.w.hr_user)
		by_hand = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e1, "company": fx.COMPANY_A,
		                          "salary_component": "Advance Recovery", "amount": 5000, "currency": "INR",
		                          "payroll_date": get_first_day(frappe.utils.nowdate()), "overwrite_salary_structure_amount": 0}).insert()
		self.assertTrue(by_hand.name)
		frappe.db.delete("Additional Salary", {"name": by_hand.name})
		frappe.set_user("Administrator")

	def test_626_over_http_the_stock_route_is_refused_for_a_request_with_a_kind_and_logged(self):
		hr, head = self.session(self.w.hr_user)
		doc = json.dumps({"name": self.nm, "employee": self.w.e1, "company": fx.COMPANY_A, "currency": "INR",
		                  "paid_amount": 100, "claimed_amount": 0, "doctype": "Employee Advance"})
		with _Log() as log:
			r = self.call(hr, "post", STOCK, head, {"doc": doc})
		self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
		self.assertIn("Create deduction", r.get_data(as_text=True))
		self.assertEqual(len([x for x in log.lines if "ALV-626" in x and self.nm in x]), 1, log.lines)
		self.assertEqual(self.rows(), 0)
		blank = legacy(self.w, 700)        # control: the same door, no kind
		doc = json.dumps({"name": blank, "employee": self.w.e1, "company": fx.COMPANY_A, "currency": "INR",
		                  "paid_amount": 700, "claimed_amount": 0, "doctype": "Employee Advance"})
		r = self.call(hr, "post", STOCK, head, {"doc": doc})
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(json.loads(r.get_data(as_text=True))["message"]["ref_docname"], blank)
		self.assertEqual(self.rows(), 0, "the stock route only builds a row")
		e1, e1_head = self.session(self.w.e1_user)
		r = self.call(e1, "post", STOCK, e1_head, {"doc": json.dumps({"name": self.nm, "employee": self.w.e1, "company": fx.COMPANY_A, "currency": "INR", "paid_amount": 1, "claimed_amount": 0, "doctype": "Employee Advance"})})
		self.assertEqual(r.status_code, 403, "the borrower")
		self.assertNotEqual(self.call(Client(application), "post", STOCK, data={"doc": doc}).status_code, 200, "guest")

	def test_626_the_override_is_the_registered_one(self):
		"""If hooks.py stops pointing the stock path at our wrapper, the HTTP test above fails; this names why."""
		hooks = frappe.get_hooks("override_whitelisted_methods")
		self.assertEqual(hooks.get("hrms.hr.doctype.employee_advance.employee_advance.create_return_through_additional_salary"), [OVERRIDE])


for _name in [n for n in dir(qa.TestTheDoorsOverHttp) if n.startswith("test_")]:
	setattr(TestAlv625Alv626OverHttp, _name, None)       # only this class's own tests run here
