"""Slice 095, 9 Dec 2026: "Not accepting this" (01b section 9b) and the eight bell notices (section 10).

In process, as each person (frappe.set_user). The HTTP-only parts (POST only, CSRF, guest) are the
same wrapper the Decline test already proves over real requests; here one test pins that both new
doors carry it. Frappe.in_test is True here, so a notice is written on the spot (`now=True`); one test
turns that off and proves the production call waits for the commit.
"""

from unittest.mock import patch

import frappe
from frappe.utils import add_months, get_first_day, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal import hr_api
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_hr_payroll_095 import HrCase

NOTE = "The amount is lower than I need ZEBRANOTE"
SECRET = "PURPLEKITE"

SENT = "A request for an advance or a loan is waiting for your decision."
APPROVED = "Your advance or loan request was approved. Open it to see what happens next."
DECLINED = "Your advance or loan request was declined. Open it to read the note."
LOAN_APPROVED = "A loan was approved. Please collect the documents and pay it."
NA_GROUP = "An approved advance or loan was marked not accepted. Nothing will be paid. Open it to read the note."
NA_SELF = "Your advance or loan request was marked not accepted. Nothing will be paid or taken from your salary."
NA_HR_GROUP = "An approved advance or loan was marked not accepted by HR. Nothing will be paid. Open it to read the note."
NA_HR_SELF = ("HR marked your advance or loan request as not accepted. Nothing will be paid or taken from your salary. "
              "If this is wrong, tell an HR Manager.")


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

	def approved(self, kind="Advance"):
		name = self.send(self.w.e1_user, kind, amount=5000 if kind == "Advance" else 30000,
		                 months=6 if kind == "Loan" else None)["name"]
		self.approve(name)
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		return name

	def state(self, name):
		return frappe.db.get_value("Employee Advance", name, [al.NA, al.NA_BY, al.NA_ON, al.NA_NOTE], as_dict=True)


class TestNotAcceptedByTheEmployee(NaCase):
	def test_the_borrower_marks_an_approved_advance_and_it_is_recorded_with_who_when_and_the_note(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		out = al.mark_not_accepted_by_employee(name, "  " + NOTE + "  ")
		self.assertEqual(out["status"], "Not accepted")
		st = self.state(name)
		self.assertEqual((st[al.NA], st[al.NA_BY], st[al.NA_NOTE]), (1, self.w.e1_user, NOTE))
		self.assertTrue(st[al.NA_ON])
		frappe.set_user(self.w.e1_user)
		(row,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual((row["status"], row["note"], row["na_by_hr"], row["can_not_accept"]), ("Not accepted", NOTE, False, False))
		self.assertEqual(row["na_by"], frappe.db.get_value("User", self.w.e1_user, "full_name"))

	def test_the_page_offers_the_button_only_on_an_approved_request_nothing_has_happened_to(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		row = lambda: [h for h in al.page()["history"] if h["name"] == name][0]
		self.assertTrue(row()["can_not_accept"])
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee Advance", name, "paid_amount", 5000)
		frappe.set_user(self.w.e1_user)
		self.assertFalse(row()["can_not_accept"], "paid")

	def test_nobody_else_may_mark_it_and_the_refusal_is_the_same_as_for_a_request_that_is_not_there(self):
		name = self.approved()
		for user in (self.w.e2_user, self.w.la_user, self.w.mgr_user, self.w.hu_user, self.w.e3_user, self.w.hrb_user):
			frappe.set_user(user)
			self.refused(lambda: al.mark_not_accepted_by_employee(name, NOTE), exc=frappe.PermissionError)
		self.assertEqual(self.state(name)[al.NA], 0)
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.mark_not_accepted_by_employee("EMP-ADV-NOPE", NOTE), exc=frappe.PermissionError)

	def test_only_an_approved_request_and_only_before_it_is_paid_or_deducted(self):
		fx.dtc_policy(**{al.P_PER_MONTH: 0})
		waiting = self.send(self.w.e1_user, amount=5000)["name"]
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.mark_not_accepted_by_employee(waiting, NOTE), "has not been approved yet")
		frappe.set_user(self.w.la_user)
		al.decline_request(waiting, "No")
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.mark_not_accepted_by_employee(waiting, NOTE), "declined")
		paid = self.approved()
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee Advance", paid, "paid_amount", 5000)
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.mark_not_accepted_by_employee(paid, NOTE), "This was paid, so it can no longer be marked not accepted. Tell an HR Manager.")
		self.assertEqual(self.state(paid)[al.NA], 0)
		deducted = self.send(self.w.e1_user, amount=1000)["name"]
		self.approve(deducted)
		frappe.set_user(self.w.hr_user)
		al.create_deduction(deducted, str(add_months(get_first_day(nowdate()), 1))[:7])
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.mark_not_accepted_by_employee(deducted, NOTE), "A deduction already exists for this request")
		self.refused(lambda: al.mark_not_accepted_by_employee(deducted, NOTE), "Tell an HR Manager")      # not "this was paid": nothing was
		self.assertEqual(self.state(deducted)[al.NA], 0)

	def test_a_second_tap_says_so_and_changes_nothing(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(name, "First")
		self.refused(lambda: al.mark_not_accepted_by_employee(name, "Second"), "This has already been marked not accepted.")
		self.assertEqual(self.state(name)[al.NA_NOTE], "First")

	def test_the_note_is_required_and_at_most_140_characters(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		for bad, words in (("", "Write a note"), ("   ", "Write a note"), ("x" * 141, "too long"), (None, "Write a note")):
			self.refused(lambda: al.mark_not_accepted_by_employee(name, bad), words)
		self.assertEqual(self.state(name)[al.NA], 0)
		al.mark_not_accepted_by_employee(name, "x" * 140)
		self.assertEqual(self.state(name)[al.NA], 1)

	def test_create_deduction_and_documents_are_refused_afterwards_and_the_request_stops_counting(self):
		name = self.approved("Loan")
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(name, NOTE)
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.create_deduction(name, self.month), "marked not accepted")
		self.refused(lambda: al.set_documents(name, received=1), "marked not accepted")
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

	def test_both_doors_are_post_only_and_carry_the_limiter(self):
		for fn in ("mark_my_advance_not_accepted", "mark_advance_not_accepted_for_employee"):
			f = getattr(hr_api, fn)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[f], ["POST"])
			self.assertNotIn(f, frappe.guest_methods)
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		self.assertEqual(hr_api.mark_my_advance_not_accepted(name, NOTE)["status"], "Not accepted")


class TestNotAcceptedByHr(NaCase):
	def test_hr_is_refused_when_the_company_has_not_allowed_it_and_nothing_changes(self):
		fx.dtc_policy(**{al.P_HR_MARK: 0})
		name = self.approved()
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.mark_not_accepted_by_hr(name, NOTE), "Only the employee can mark this", frappe.PermissionError)
		self.assertEqual(self.state(name)[al.NA], 0)

	def test_hr_may_when_the_company_allows_it_and_it_names_hr_as_the_one_who_marked(self):
		fx.dtc_policy(**{al.P_HR_MARK: 1})
		name = self.approved()
		frappe.set_user(self.w.hr_user)
		al.mark_not_accepted_by_hr(name, "Ramesh phoned HR")
		st = self.state(name)
		self.assertEqual((st[al.NA], st[al.NA_BY]), (1, self.w.hr_user))
		frappe.set_user(self.w.e1_user)
		(row,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual((row["status"], row["na_by_hr"], row["na_by"]), ("Not accepted", True, frappe.db.get_value("User", self.w.hr_user, "full_name")))

	def test_only_an_hr_manager_of_that_company_and_never_on_their_own_request(self):
		fx.dtc_policy(**{al.P_HR_MARK: 1})
		name = self.approved()
		for user in (self.w.hu_user, self.w.la_user, self.w.e2_user, self.w.e1_user, self.w.hrb_user):
			frappe.set_user(user)
			self.refused(lambda: al.mark_not_accepted_by_hr(name, NOTE), exc=frappe.PermissionError)
		self.assertEqual(self.state(name)[al.NA], 0)
		frappe.set_user(self.w.hr_user)
		own = al.send_request("Advance", "Medical", 1000)["name"]
		self.approve(own)
		frappe.set_user(self.w.hr2_user)
		al.mark_not_accepted_by_hr(own, "Phoned")           # another HR Manager may
		frappe.set_user(self.w.hr_user)
		own2 = al.send_request("Loan", "Medical", 30000, 6)["name"]
		self.approve(own2)
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.mark_not_accepted_by_hr(own2, NOTE), "your own request", frappe.PermissionError)

	def test_the_same_state_and_note_rules_apply(self):
		fx.dtc_policy(**{al.P_HR_MARK: 1})
		name = self.approved()
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.mark_not_accepted_by_hr(name, ""), "Say how you were told")
		self.refused(lambda: al.mark_not_accepted_by_hr(name, "x" * 141), "too long")
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee Advance", name, "paid_amount", 5000)
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.mark_not_accepted_by_hr(name, NOTE), "This was paid")


class TestTheEightNotices(NaCase):
	def check_clean(self, name):
		"""No amount, no reason, no name and never the note, in any notice written for this request."""
		for subjects in self.bell(name).values():
			for text in subjects:
				for leak in ("5000", "5,000", "30,000", "30000", SECRET, "Medical", "Ramesh", "ZEBRANOTE", "Kavita", "Anil"):
					self.assertNotIn(leak, text)

	def test_1_a_request_sent_goes_to_the_approvers_of_that_company_only(self):
		queue = frappe.db.count("Email Queue")
		name = self.send(self.w.e1_user, amount=5000)["name"]
		got = self.who(name, SENT)
		self.assertTrue({self.w.la_user, self.w.la2_user} <= got)
		self.assertNotIn(self.w.lb_user, got, "an approver of another company")
		self.assertNotIn(self.w.e1_user, got, "the employee is never told about their own request")
		self.assertTrue(all(al.ROLE in frappe.get_roles(u) for u in got))
		self.assertEqual(set(self.bell(name)), got, "nothing else is sent")
		self.assertEqual(frappe.db.count("Email Queue"), queue, "the bell only, no email")
		self.check_clean(name)

	def test_2_approved_goes_to_the_employee_and_a_loan_also_to_the_hr_managers_of_the_company(self):
		adv = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(adv)
		self.assertEqual(self.who(adv, APPROVED), {self.w.e1_user})
		self.assertEqual(self.who(adv, LOAN_APPROVED), set(), "an advance tells HR nothing")
		loan = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.approve(loan)
		self.assertEqual(self.who(loan, APPROVED), {self.w.e1_user})
		hr = self.who(loan, LOAN_APPROVED)
		self.assertTrue({self.w.hr_user, self.w.hr2_user} <= hr)
		self.assertNotIn(self.w.hrb_user, hr, "an HR Manager of another company")
		self.assertNotIn(self.w.la_user, hr)
		self.assertTrue(all("HR Manager" in frappe.get_roles(u) for u in hr))
		self.check_clean(loan)

	def test_3_declined_goes_to_the_employee_only(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		frappe.db.delete("Notification Log", {"document_type": "Employee Advance"})
		frappe.set_user(self.w.la_user)
		al.decline_request(name, "No " + NOTE)
		self.assertEqual(self.bell(name), {self.w.e1_user: [DECLINED]})
		self.check_clean(name)

	def test_4_5_not_accepted_by_the_employee_tells_approvers_and_hr_managers_and_the_employee(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(name, NOTE)
		group = self.who(name, NA_GROUP)
		self.assertTrue({self.w.la_user, self.w.la2_user, self.w.hr_user, self.w.hr2_user} <= group)
		self.assertFalse({self.w.lb_user, self.w.hrb_user, self.w.e1_user, self.w.e2_user} & group)
		self.assertEqual(self.who(name, NA_SELF), {self.w.e1_user})
		self.assertEqual(set(self.bell(name)), group | {self.w.e1_user})
		self.check_clean(name)

	def test_6_not_accepted_by_hr_tells_everyone_but_the_person_who_marked_it_and_the_employee_in_other_words(self):
		fx.dtc_policy(**{al.P_HR_MARK: 1})
		name = self.approved()
		frappe.set_user(self.w.hr_user)
		al.mark_not_accepted_by_hr(name, NOTE)
		group = self.who(name, NA_HR_GROUP)
		self.assertTrue({self.w.la_user, self.w.la2_user, self.w.hr2_user} <= group)
		self.assertFalse({self.w.hr_user, self.w.lb_user, self.w.hrb_user, self.w.e1_user} & group, "not the actor, not another company")
		self.assertEqual(self.who(name, NA_HR_SELF), {self.w.e1_user})
		self.assertEqual(self.who(name, NA_GROUP) | self.who(name, NA_SELF), set(), "the HR words, not the employee's")
		self.check_clean(name)

	def test_a_refused_action_sends_nothing(self):
		name = self.approved()
		frappe.set_user(self.w.e2_user)
		self.refused(lambda: al.mark_not_accepted_by_employee(name, NOTE), exc=frappe.PermissionError)
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.mark_not_accepted_by_employee(name, ""), "Write a note")
		fx.dtc_policy(**{al.P_HR_MARK: 0})
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.mark_not_accepted_by_hr(name, NOTE), exc=frappe.PermissionError)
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
			al.mark_not_accepted_by_employee(other, NOTE)
		self.assertEqual(self.state(other)[al.NA], 1, "the action stands when the notice fails")


class TestTheDeskDefaultMonth(NaCase):
	"""9 Dec 2026: Create deduction opens on NEXT month. The pop-up lives in the Desk script, so the
	test reads the one line that sets it, and proves the server still takes last month, this month and later."""

	def test_the_create_deduction_pop_up_starts_next_month(self):
		import os
		path = os.path.join(os.path.dirname(__file__), "..", "public", "js", "employee_advance_loans.js")
		src = open(path).read()
		self.assertIn("default: frappe.datetime.add_months(frappe.datetime.get_today(), 1).slice(0, 7)", src)
		self.assertNotIn("default: frappe.datetime.get_today().slice(0, 7)", src)

	def test_the_server_still_takes_this_month_and_next_month(self):
		fx.dtc_policy(**{al.P_PER_MONTH: 0})
		for offset in (0, 1):
			fx.clear_advances(self.w.e1)
			name = self.approved()
			frappe.set_user(self.w.hr_user)
			month = str(add_months(get_first_day(nowdate()), offset))[:7]
			self.assertEqual(al.create_deduction(name, month)["name"], name)


class TestNoPaymentAfterNotAccepted(NaCase):
	"""RULE-F F4 and F6: a not-accepted request is neither paid nor deducted."""
	STOCK = "hrms.overrides.employee_payment_entry.get_payment_entry_for_employee"

	def not_accepted(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		al.mark_not_accepted_by_employee(name, NOTE)
		frappe.set_user(self.w.hr_user)
		return name

	def test_the_stock_payment_method_is_wrapped_in_the_hooks(self):
		self.assertEqual(frappe.get_hooks("override_whitelisted_methods").get(self.STOCK),
		                 ["alvoraa_portal.advance_loans.get_payment_entry_for_employee"])

	def test_make_payment_is_refused_for_a_not_accepted_request_and_the_stock_function_never_runs(self):
		name = self.not_accepted()
		with patch(self.STOCK, return_value="stock") as stock:
			self.refused(lambda: al.get_payment_entry_for_employee("Employee Advance", name), "marked not accepted, so it cannot be paid")
		stock.assert_not_called()

	def test_a_declined_request_cannot_be_paid_either(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		frappe.set_user(self.w.la_user)
		al.decline_request(name, "No")
		frappe.set_user(self.w.hr_user)
		self.refused(lambda: al.get_payment_entry_for_employee("Employee Advance", name), "declined, so it cannot be paid")

	def test_an_ordinary_request_and_other_documents_still_go_straight_to_the_stock_function(self):
		name = self.approved()
		frappe.set_user(self.w.hr_user)
		with patch(self.STOCK, return_value="stock") as stock:
			self.assertEqual(al.get_payment_entry_for_employee("Employee Advance", name), "stock")
			self.assertEqual(al.get_payment_entry_for_employee("Expense Claim", "EXP-NOT-OURS"), "stock")
		self.assertEqual(stock.call_count, 2)

	def test_the_stock_deduction_from_salary_is_refused_for_a_not_accepted_advance(self):
		import json
		name = self.not_accepted()
		self.refused(lambda: al.create_return_through_additional_salary(json.dumps({"name": name})), "marked not accepted, so it cannot be deducted")
		self.assertEqual(frappe.db.count("Additional Salary", {"ref_doctype": "Employee Advance", "ref_docname": name}), 0)


class TestTheLoosEnds(NaCase):
	def test_next_month_comes_from_the_site_date_and_crosses_the_year(self):
		frappe.set_user(self.w.e1_user)
		with patch("alvoraa_portal.advance_loans.nowdate", return_value="2026-12-15"):
			self.assertEqual(al.page()["next_month"], "January 2027")
		with patch("alvoraa_portal.advance_loans.nowdate", return_value="2027-01-31"):
			self.assertEqual(al.page()["next_month"], "February 2027")

	def test_a_disabled_user_is_never_notified(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("User", self.w.hr2_user, "enabled", 0)
		self.addCleanup(frappe.db.set_value, "User", self.w.hr2_user, "enabled", 1)
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.approve(name)
		got = self.who(name, LOAN_APPROVED)
		self.assertIn(self.w.hr_user, got)
		self.assertNotIn(self.w.hr2_user, got)

	def test_a_not_accepted_advance_stops_counting_toward_one_a_month(self):
		name = self.approved()
		frappe.set_user(self.w.e1_user)
		self.refused(lambda: al.send_request("Advance", "Medical", 1000), "Not available this month")      # control: it does count
		al.mark_not_accepted_by_employee(name, NOTE)
		self.assertEqual(al.counted_advances(self.w.e1, nowdate()), [])
		self.assertTrue(al.send_request("Advance", "Medical", 1000)["name"], "he can ask again straight away")


class TestTheEmployeesOwnBell(NaCase):
	"""The portal bell (notices.notices_feed) shows the employee's own four notices, linked to the request."""

	def feed(self, user, **kw):
		from alvoraa_portal import notices
		frappe.set_user(user)
		return notices.notices_feed(**kw)

	def test_the_employee_sees_the_approved_notice_with_a_link_to_the_request(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		d = self.feed(self.w.e1_user)
		(item,) = [i for i in d["items"] if i["text"] == APPROVED]
		self.assertEqual((item["kind"], item["link"], item["read"]), ("alert", "/hrms-employee?advance=" + name, 0))
		self.assertGreaterEqual(d["unread"], 1)

	def test_nobody_else_sees_it_and_an_approver_gets_the_text_without_a_link(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.assertEqual([i for i in self.feed(self.w.e2_user, see_all=1)["items"] if "advance" in i["text"].lower()], [])
		(mine,) = [i for i in self.feed(self.w.la_user)["items"] if i["text"] == SENT]
		self.assertIsNone(mine["link"])

	def test_only_our_rows_show_never_another_notification_about_an_advance(self):
		name = self.approved()
		for t, subject in (("Alert", "Somebody else's alert about an advance"), ("Assignment", APPROVED)):
			frappe.get_doc({"doctype": "Notification Log", "for_user": self.w.e1_user, "type": t, "subject": subject,
			                "document_type": "Employee Advance", "document_name": name}).insert(ignore_permissions=True)
		d = self.feed(self.w.e1_user, see_all=1)
		self.assertEqual([i["text"] for i in d["items"]], [])      # setUp-level rows were cleared by approved()
		self.assertEqual(d["unread"], 0)

	def test_mark_all_read_clears_ours_and_leaves_the_other_advance_rows_alone(self):
		from alvoraa_portal import notices
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		foreign = frappe.get_doc({"doctype": "Notification Log", "for_user": self.w.e1_user, "type": "Assignment",
		                          "subject": "A Desk assignment", "document_type": "Employee Advance",
		                          "document_name": name}).insert(ignore_permissions=True).name
		frappe.set_user(self.w.e1_user)
		notices.mark_all_seen()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Notification Log", {"for_user": self.w.e1_user, "subject": APPROVED}, "read"), 1)
		self.assertEqual(frappe.db.get_value("Notification Log", foreign, "read"), 0)
		self.assertEqual(self.feed(self.w.e1_user)["unread"], 0)
