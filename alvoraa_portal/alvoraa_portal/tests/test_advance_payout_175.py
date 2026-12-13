"""Slice 175, as slice 176 changed it: nothing is deducted at the tick or at the accept. HR writes down when and how
the employee was paid, WITH its proof, and that save starts the deduction (the new rule is tested in
test_loan_gates_176 and test_loan_hold_176). Home reminds HR of what only HR can do.

In process, as each person (frappe.set_user). Made-up people only (the fixtures of slice 095). Every test that
guards money or a permission was written to fail with its guard removed; the break-test is listed in
docs/slices/175-loan-one-click-payout/03-implementation-notes.md.
"""

import inspect
import json
import threading
from unittest.mock import patch

import frappe
from frappe.utils import add_months, get_first_day, get_last_day, getdate, nowdate

import hrms.alvoraa_hr_core.access as access
from alvoraa_portal import advance_loans as al
from alvoraa_portal import hr_api
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_na_095 import NaCase

DT = "Employee Advance"


class PayoutCase(NaCase):
	def setUp(self):
		super().setUp()
		fx.dtc_policy(**{al.P_PER_MONTH: 0})
		self.this_month = get_first_day(nowdate())
		self.next_month = add_months(self.this_month, 1)
		self.addCleanup(self._clean_extras)

	def _clean_extras(self):
		frappe.set_user("Administrator")
		# by parent only: the request names are HR-EAD-..., so the old `reference_name like HR-ADV%` term matched nothing
		# and orphan rows piled up, then attached to a later Payment Entry of the same name (AC-59 flaked on 12 Dec 2026)
		frappe.db.delete("Payment Entry Reference", {"parent": ["like", "A175-PE%"]})
		frappe.db.delete("Payment Entry", {"name": ["like", "A175-PE%"]})
		frappe.db.delete("Salary Slip", {"name": ["like", "A175-SLIP%"]})
		frappe.db.commit()

	# ── small helpers ─────────────────────────────────────────────────────────
	def advance_accepted(self, amount=5000):
		name = self.send(self.w.e1_user, amount=amount)["name"]
		self.approve(name, accept=False)
		self.accept(name)
		frappe.set_user("Administrator")
		return name

	def loan_ready(self):
		"""An accepted loan whose documents are in and whose payment is NOT recorded: the state HR works from."""
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		return name

	def paid_row(self, name, mode="Cash"):
		"""Record the payment with its proof (what starts the deduction) and return the result."""
		return self.pay(name, mode)

	def additional(self, name=None, employee=None):
		return frappe.get_all("Additional Salary", filters={"employee": employee or self.w.e1, "docstatus": 1,
		                      "salary_component": ["in", list(al.COMPONENTS)]},
		                      fields=["name", "amount", "salary_component", "is_recurring", "from_date", "to_date",
		                              "payroll_date", "ref_docname"])

	def slip(self, month_start, name="A175-SLIP-1", employee=None):
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": employee or self.w.e1, "company": fx.COMPANY_A,
		                      "posting_date": get_last_day(month_start), "start_date": month_start,
		                      "end_date": get_last_day(month_start), "currency": "INR", "exchange_rate": 1})
		doc.name = name
		doc.db_insert()
		frappe.db.set_value("Salary Slip", name, "docstatus", 1, update_modified=False)
		return name

	def payment_entry(self, request, docstatus, posting="2026-12-05", mode="Cash", name="A175-PE-1"):
		"""A bare Payment Entry and its reference row, written straight in (only the columns read here)."""
		pe = frappe.get_doc({"doctype": "Payment Entry", "company": fx.COMPANY_A, "posting_date": posting,
		                     "mode_of_payment": mode})
		pe.name = name
		pe.db_insert()
		frappe.db.set_value("Payment Entry", name, "docstatus", docstatus, update_modified=False)
		ref = frappe.get_doc({"doctype": "Payment Entry Reference", "parent": name, "parenttype": "Payment Entry",
		                      "parentfield": "references", "reference_doctype": DT, "reference_name": request})
		ref.db_insert()
		return name

	def stored_all(self, name):
		return frappe.db.get_value(DT, name, [al.DOCS, al.DOCS_ON, al.DEDUCTION, al.PAID_ON, al.PAID_BY], as_dict=True)


class TestTick(PayoutCase):
	def test_ac7_a_second_tick_is_refused_and_the_tick_started_no_deduction(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		self.refused(lambda: al.set_documents(name, received=1), "already marked as received")
		self.assertEqual(self.additional(), [])

	def test_ac5_a_missing_component_refuses_the_payment_and_records_nothing(self):
		name = self.loan_ready()
		with patch.object(al, "LOAN_COMPONENT", "No Such Component 175"):
			msg = self.refused(lambda: self.pay(name), "No Such Component 175 is missing")
		self.assertIn("Nothing was saved.", msg)
		self.assertEqual(self.stored_all(name)[al.PAID_ON], None)
		self.assertEqual(self.additional(), [])

	def test_documents_returned_still_works_as_before(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		self.refused(lambda: al.set_documents(name, returned=1), "after the last EMI month is over")


class TestAccept(PayoutCase):
	def test_a_loan_with_documents_waits_for_hrs_tick_on_accept(self):
		name = self.loan()
		self.assertEqual(self.additional(), [])
		self.assertEqual(self.stored_all(name)[al.DEDUCTION], None)

	def test_ac14_the_accept_takes_nothing_from_the_caller_but_the_name(self):
		self.assertEqual(list(inspect.signature(al.accept_request).parameters), ["name"])
		self.assertEqual(list(inspect.signature(hr_api.accept_my_advance).parameters), ["name"])

	def test_ac15_the_borrower_has_no_right_to_create_either_document(self):
		for dt in ("Additional Salary", "Payment Entry"):
			self.assertFalse(frappe.has_permission(dt, "create", user=self.w.e1_user), dt)

	def test_ac16_accepting_twice_is_refused_and_no_deduction_exists(self):
		name = self.advance_accepted()
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.accept_request(name), "already accepted")
		self.assertEqual(self.additional(), [])


class TestRecordPayment(PayoutCase):
	def deducted_loan(self):
		return self.loan_ready()

	def test_the_date_floor_for_an_advance_is_the_day_the_employee_accepted(self):
		name = self.advance_accepted()
		self.as_hr()
		self.refused(lambda: al.record_payment(name, frappe.utils.add_days(nowdate(), -3), "Cash", receipt_held=1, receipt_on=nowdate()),
		             "when Ramesh accepted")
		self.assertEqual(self.pay(name)["paid_by"], "Cash")

	def test_ac24_post_only_and_a_refusal_really_writes_a_line_to_the_security_log_file(self):
		"""SEC-12 (fix round 2, review F3): read from the log FILE, not from a patched logger. Every refused caller of
		the two HR steps leaves one line with the rule, the request and the login, and no money."""
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[hr_api.record_advance_payment], ["POST"])
		name = self.deducted_loan()
		handler = next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))
		handler.doRollover()      # a rotation in the middle of the test would move the file under `start`
		with open(handler.baseFilename, "a+") as f:
			f.seek(0, 2)
			start = f.tell()
		callers = (self.w.hrb_user, self.w.la_user, self.w.sm_user, self.w.hu_user)
		for user in callers:
			frappe.set_user(user)
			self.refused(lambda: al.record_payment(name, nowdate(), "Cash", receipt_held=1, receipt_on=nowdate()), exc=frappe.PermissionError)
			self.refused(lambda: al.set_documents(name, received=1), exc=frappe.PermissionError)
		with open(handler.baseFilename) as f:
			f.seek(start)
			lines = [json.loads(l[l.index("{"):]) for l in f.read().splitlines() if '"rule": "SEC-12"' in l]
		self.assertEqual(sorted({(l["user"]) for l in lines}), sorted(callers), "one refusal line for each caller")
		self.assertEqual(len(lines), 2 * len(callers), "one per refused call, both HR steps")
		for l in lines:
			self.assertEqual((l["event"], l["doctype"], l["name"]), ("refused", DT, name))
			self.assertNotIn("30000", json.dumps(l))

	def test_ac25_nobody_else_may_record_it(self):
		name = self.deducted_loan()
		for user in (self.w.hrb_user, self.w.la_user, self.w.sm_user, self.w.hu_user, self.w.e1_user, self.w.e2_user):
			frappe.set_user(user)
			self.refused(lambda: al.record_payment(name, nowdate(), "Cash", receipt_held=1, receipt_on=nowdate()), exc=frappe.PermissionError)
		# the borrower who is also an HR Manager
		frappe.set_user("Administrator")
		frappe.get_doc("User", self.w.e1_user).add_roles("HR Manager")
		self.addCleanup(lambda: (frappe.get_doc("User", self.w.e1_user).remove_roles("HR Manager"), frappe.db.commit()))
		frappe.clear_cache(user=self.w.e1_user)
		frappe.set_user(self.w.e1_user)
		handler = next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))
		handler.doRollover()      # a rotation in the middle of the test would move the file under `start`
		with open(handler.baseFilename, "a+") as f:
			f.seek(0, 2)
			start = f.tell()
		self.refused(lambda: al.record_payment(name, nowdate(), "Cash", receipt_held=1, receipt_on=nowdate()), "own request", frappe.PermissionError)
		self.assertEqual(self.stored_all(name)[al.PAID_ON], None)
		with open(handler.baseFilename) as f:
			f.seek(start)
			self.assertIn('"rule": "SEC-12"', f.read(), "the borrower-HR refusal is logged too")

	def test_the_company_setting_decides_who_records(self):
		name = self.deducted_loan()
		frappe.db.set_value("Company", fx.COMPANY_A, al.PAYOUT_MODE, "Make a draft payment for accounts", update_modified=False)
		self.addCleanup(frappe.db.set_value, "Company", fx.COMPANY_A, al.PAYOUT_MODE, al.HR_RECORDS, update_modified=False)
		self.refused(lambda: al.record_payment(name, nowdate(), "Cash", receipt_held=1, receipt_on=nowdate()), "does not record payments by hand")


class TestSetting(PayoutCase):
	def company(self, new_value):
		doc = frappe.get_doc("Company", fx.COMPANY_A)
		doc.load_doc_before_save()
		doc.set(al.PAYOUT_MODE, new_value)
		return doc

	def test_ac32_only_a_system_manager_changes_it_and_a_new_company_with_the_default_is_not_refused(self):
		"""Fails first with the payout check taken out of guard_company_settings."""
		other = "Make a draft payment for accounts"
		for user in (self.w.hr_user, self.w.la_user, self.w.hu_user):
			frappe.set_user(user)
			self.refused(lambda: al.guard_company_settings(self.company(other)), "Only a System Manager can change how a loan payout is recorded",
			             frappe.PermissionError)
		frappe.set_user(self.w.sm_user)
		al.guard_company_settings(self.company(other))
		frappe.set_user(self.w.hr_user)
		new = frappe.new_doc("Company")
		new.set(al.PAYOUT_MODE, al.HR_RECORDS)
		al.guard_company_settings(new)            # a company made with the default is not a change
		al.guard_company_settings(self.company(al.HR_RECORDS))

	def test_ac33_the_default_does_not_put_a_company_in_scope(self):
		self.assertNotIn(al.PAYOUT_MODE, al.POLICY_FIELDS)
		fx.policy(fx.COMPANY_B)
		doc = frappe.get_doc({"doctype": DT, "employee": self.w.e3, "company": fx.COMPANY_B, "advance_amount": 100})
		self.assertFalse(al.in_scope(doc, al.policy(fx.COMPANY_B)))

	def test_ac57_the_fields_exist_and_stay_out_of_lists_and_filters(self):
		for f in (al.PAID_ON, al.PAID_BY):
			df = frappe.get_meta(DT).get_field(f)
			self.assertEqual((df.in_list_view, df.in_standard_filter, df.read_only, df.allow_on_submit), (0, 0, 1, 1), f)
		mode = frappe.get_meta("Company").get_field(al.PAYOUT_MODE)
		self.assertEqual((mode.fieldtype, mode.default), ("Select", al.HR_RECORDS))
		order = [f.fieldname for f in frappe.get_meta(DT).fields]
		self.assertEqual(order[order.index(al.DEDUCTION): order.index(al.DEDUCTION) + 3],
		                 [al.DEDUCTION, al.PAID_ON, al.PAID_BY], "OPS-17: order after the migrate")


class TestCard(PayoutCase):
	def row(self, name):
		frappe.set_user(self.w.e1_user)
		(r,) = [h for h in al.page()["history"] if h["name"] == name]
		return r

	def test_ac43_ac44_the_card_goes_none_waiting_paid_and_only_then_repaying(self):
		name = self.loan()
		self.assertEqual(self.row(name)["payout_state"], "none")
		self.as_hr()
		al.set_documents(name, received=1)
		r = self.row(name)
		# slice 176: waiting for payment means NOTHING is deducted, so the status is still Approved
		self.assertEqual((r["payout_state"], r["paid_on"], r["paid_by"], r["status"]), ("waiting_payment", None, None, "Approved"))
		self.paid_row(name, "Bank transfer")
		r = self.row(name)
		self.assertEqual((r["payout_state"], r["paid_on"], r["paid_by"], r["paid"]), ("paid", nowdate(), "Bank transfer", True))

	def test_ac45_an_accepted_advance_is_waiting_for_payment_until_hr_writes_it_down(self):
		name = self.advance_accepted()
		self.assertEqual(self.row(name)["payout_state"], "waiting_payment")

	def test_ac26_a_submitted_payment_entry_wins_a_draft_one_does_not(self):
		name = self.advance_accepted()
		self.paid_row(name)
		self.payment_entry(name, 0, posting="2026-12-09", mode="Bank Draft")
		self.assertEqual((self.row(name)["paid_on"], self.row(name)["paid_by"]), (nowdate(), "Cash"), "a draft decides nothing")
		frappe.db.set_value("Payment Entry", "A175-PE-1", "docstatus", 1, update_modified=False)
		r = self.row(name)
		self.assertEqual((r["payout_state"], r["paid_on"], r["paid_by"]), ("paid", "2026-12-09", "Bank Draft"))

	def test_ac48_a_closed_loan_with_no_payment_shows_no_waiting_and_an_old_row_none(self):
		closed = {"closed": True}
		r = frappe._dict({al.DEDUCTION: "HR-ADD-1", al.OPENING: 0})
		self.assertEqual(al._payout(r, closed, None)["payout_state"], "none")
		self.assertEqual(al._payout(frappe._dict({al.DEDUCTION: "HR-ADD-1", al.OPENING: 1}), None, None)["payout_state"], "none")

	def test_ac48_the_card_never_carries_the_payment_entry_name(self):
		name = self.advance_accepted()
		self.payment_entry(name, 1, name="A175-PE-SECRET")
		frappe.set_user(self.w.e1_user)
		self.assertNotIn("A175-PE-SECRET", json.dumps(al.page(), default=str))
		for key in ("payment_entry", "account", "mode_of_payment"):
			self.assertNotIn(key, al.page()["history"][0])

	def test_ac62_a_colleague_cannot_read_the_request(self):
		name = self.advance_accepted()
		frappe.set_user(self.w.e2_user)
		self.assertEqual([h["name"] for h in al.page()["history"] if h["name"] == name], [])


class TestHome(PayoutCase):
	def titles(self, user):
		frappe.set_user(user)
		return [r["title"] for r in al.hr_home_rows(user)]

	def test_ac49_ac52_an_accepted_advance_with_no_payment_shows_to_hr_of_that_company_only(self):
		name = self.advance_accepted()
		(title,) = self.titles(self.w.hr_user)
		self.assertIn("Ramesh", title)
		self.assertIn("accepted an advance of ₹5,000", title)
		self.assertIn("but payment is not recorded. Nothing is deducted until you record it.", title)
		rows = al.hr_home_rows(self.w.hr_user)
		self.assertEqual((rows[0]["route"], rows[0]["kind"]), ("/app/employee-advance/" + name, "advance_payment_not_recorded"))
		for user in (self.w.hrb_user, self.w.la_user, self.w.e1_user, self.w.e2_user, self.w.sm_user):
			self.assertEqual(self.titles(user), [], user)
		self.paid_row(name)
		self.assertEqual(self.titles(self.w.hr_user), [], "it goes once the payment is recorded")

	def test_ac49c_the_borrower_who_is_hr_never_sees_their_own_row(self):
		name = self.advance_accepted()
		frappe.set_user("Administrator")
		frappe.get_doc("User", self.w.e1_user).add_roles("HR Manager")
		self.addCleanup(lambda: (frappe.get_doc("User", self.w.e1_user).remove_roles("HR Manager"), frappe.db.commit()))
		frappe.clear_cache(user=self.w.e1_user)
		self.assertEqual(self.titles(self.w.e1_user), [], name)

	def test_ac50_a_fully_repaid_loan_shows_once_the_last_month_is_over_and_goes_when_returned(self):
		name = self.loan_ready()
		self.paid_row(name)
		self.assertEqual(self.titles(self.w.hr_user), [], "the last EMI month is not over")
		row = self.additional()[0].name
		frappe.db.set_value("Additional Salary", row, {"from_date": add_months(self.this_month, -7),
		                                               "to_date": get_last_day(add_months(self.this_month, -2))})
		(title,) = self.titles(self.w.hr_user)
		self.assertIn("loan of ₹30,000 is fully repaid (last EMI", title)
		self.assertIn("tick Documents returned", title)
		frappe.set_user("Administrator")
		frappe.db.set_value(DT, name, al.RETURNED, 1)
		self.assertEqual(self.titles(self.w.hr_user), [])

	def test_a_leaver_has_no_row(self):
		self.advance_accepted()
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.e1, "status", "Left")
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, "status", "Active")
		self.assertEqual(self.titles(self.w.hr_user), [])

	def test_the_home_list_carries_the_rows_for_hr_and_a_failure_does_not_break_it(self):
		from alvoraa_portal import home_api
		self.advance_accepted()
		frappe.set_user(self.w.hr_user)
		me, me_row = {"employee": self.w.hr}, {"date_of_joining": None}
		with patch.object(home_api, "_gap_days", return_value=[]):
			kinds = [n["kind"] for n in home_api._needs(me, me_row, {}, nowdate())]
			self.assertIn("advance_payment_not_recorded", kinds)
			with patch.object(al, "hr_home_rows", side_effect=RuntimeError("boom")):
				home_api._needs(me, me_row, {}, nowdate())            # does not raise


class TestOpeningRowsAreNeverPaid(PayoutCase):
	"""Slice 174 rows: one refusal test for each entry point this slice adds (OPS-21)."""

	def opening(self, accepted=True):
		name = self.advance_accepted() if accepted else self.send(self.w.e1_user, amount=5000)["name"]
		frappe.set_user("Administrator")
		frappe.db.set_value(DT, name, al.OPENING, 1)
		return name

	def test_ac55_the_tick_the_payment_and_the_accept_refuse_and_the_home_row_stays_away(self):
		name = self.loan()
		frappe.db.set_value(DT, name, al.OPENING, 1)
		self.as_hr()
		self.refused(lambda: al.set_documents(name, received=1), "brought in from earlier records", frappe.PermissionError)
		self.refused(lambda: al.record_payment(name, nowdate(), "Cash", receipt_held=1, receipt_on=nowdate()), "brought in from earlier records", frappe.PermissionError)
		self.assertEqual(self.additional(), [])
		self.assertEqual(self.stored_all(name)[al.PAID_ON], None)
		other = self.advance_accepted()
		frappe.db.set_value(DT, other, al.OPENING, 1)
		self.assertEqual([r for r in al.hr_home_rows(self.w.hr_user) if other in r["id"]], [])
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.accept_request(other), exc=frappe.PermissionError)
		self.assertEqual(al._payout(frappe._dict({al.DEDUCTION: "X", al.OPENING: 1}), None, None)["payout_state"], "none")


class TestFixRound2(PayoutCase):
	"""Fix round 2 (reviews 05 and 06): the words of a failed accept, the card that promises nothing, no dead end
	after a policy change, one Payment Entry query, and PRIV-2 proven by planting a purpose."""

	def test_m4_a_policy_that_starts_naming_documents_mid_loan_asks_for_the_documents_first(self):
		fx.dtc_policy(**{al.P_DOCS: ""})
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.approve(name, accept=False)
		self.accept(name)
		fx.dtc_policy()                                           # the company now names documents
		self.as_hr()
		self.refused(lambda: self.pay(name), "documents for this loan have not been received")
		al.set_documents(name, received=1)
		self.assertEqual(self.pay(name)["paid_by"], "Cash")

	def test_m4_control_documents_still_come_first_when_there_is_no_deduction(self):
		name = self.loan()
		self.as_hr()
		self.refused(lambda: self.pay(name), "documents for this loan have not been received")

	def test_m7_the_payment_entry_lookup_is_one_query_and_the_answer_is_unchanged(self):
		a, b = self.advance_accepted(amount=2000), self.advance_accepted(amount=2000)
		self.payment_entry(a, 1, name="A175-PE-Q1")
		self.payment_entry(b, 2, name="A175-PE-Q2")              # cancelled: left out
		calls = []
		real = frappe.db.sql
		def counting(query, *args, **kw):
			if "tabPayment Entry" in str(query):
				calls.append(1)
			return real(query, *args, **kw)
		with patch.object(frappe.db, "sql", counting):
			got = al._payments_of([a, b])
		self.assertEqual(len(calls), 1, "one query, however many requests")
		self.assertEqual(list(got), [a])
		self.assertEqual((got[a][0][0], got[a][0][1]), ("A175-PE-Q1", 1))

	PURPOSE = "SAMPLE-PURPOSE-XYZ"

	def test_f2_priv2_a_planted_purpose_is_in_no_comment_log_deduction_home_row_or_reply(self):
		"""The purpose can be medical. It stays on the request (PRIV-2). It is planted as free text, then the tick, the
		accept (success and refusal), the payment and Home are run, and the string is looked for everywhere new."""
		fx.dtc_policy(**{al.P_REASONS: "", al.P_PER_MONTH: 0})
		sink = []
		# a loan: tick and payment
		frappe.set_user(self.w.e1_user)
		loan = al.send_request("Loan", self.PURPOSE, 30000, 6)["name"]
		self.approve(loan, accept=False)
		self.accept(loan)
		self.as_hr()
		sink.append(al.set_documents(loan, received=1))
		sink.append(self.pay(loan))
		# an advance that is accepted and paid
		frappe.set_user(self.w.e2_user)
		ok = al.send_request("Advance", self.PURPOSE, 2000)["name"]
		self.approve(ok, accept=False)
		self.accept(ok)
		self.as_hr()
		sink.append(self.pay(ok))
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DT, ok, "purpose"), self.PURPOSE, "control: the purpose is on the request")
		sink.append(frappe.get_all("Comment", filters={"reference_doctype": DT}, fields=["content"]))
		sink.append(frappe.get_all("Additional Salary", filters={"ref_docname": ["in", [loan, ok]]}, fields=["*"]))
		sink.append(al.hr_home_rows(self.w.hr_user))
		self.assertNotIn(self.PURPOSE, json.dumps(sink, default=str))

	def test_f3_a_loan_approver_of_the_company_reads_paid_on_and_paid_by_and_outsiders_do_not(self):
		"""Spec section 8: the Loan Approver reads the two new fields (decided 11 Dec); a colleague and HR of another
		company get nothing. Reading is not writing: the approver still cannot write them (AC-23 covers the doors)."""
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		self.pay(name, "Bank transfer")
		frappe.set_user(self.w.la_user)
		row = frappe.get_list(DT, filters={"name": name}, fields=["name", al.PAID_ON, al.PAID_BY])
		self.assertEqual([(r.name, str(r[al.PAID_ON]), r[al.PAID_BY]) for r in row], [(name, nowdate(), "Bank transfer")])
		doc = frappe.get_doc(DT, name)
		self.assertEqual((str(doc.get(al.PAID_ON)), doc.get(al.PAID_BY)), (nowdate(), "Bank transfer"))
		for user in (self.w.e2_user, self.w.hrb_user):
			frappe.set_user(user)
			self.assertEqual(frappe.get_list(DT, filters={"name": name}, fields=["name", al.PAID_ON]), [], user)
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc(DT, name).check_permission("read")
