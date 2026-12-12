"""Slice 174, the test engineer's additions: permissions, the all-or-nothing confirm, and what the pay slip shows.

The engineer's own module (`test_advance_opening_174`) has one test per acceptance criterion. This one asks what that
module does not: who can read a Draft or Sent row by every door, a batch that spans two companies, a failure late in a
batch with plain deductions already cancelled, what a real salary slip shows and whether the payroll report agrees,
and that the methods that change money are POST only. It reuses that module's fixtures and helpers (`OpeningCase`).
"""

import json
import time
import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_months, cint, flt, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal.payroll_month import MonthSummary
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests import test_advance_opening_174 as m

DT = m.DT
row = m.row


class TestQA(m.OpeningCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		w, A, B = cls.w, cls.w.a, cls.w.b
		w.smhr, w.smhr_user = fx.person("Sasha", A, "smhr", ("Employee", "HR Manager", "System Manager"))
		fx.pay(w.smhr, A)
		# one HR Manager and one Loan Approver who each cover BOTH companies (Company User Permissions, as DTC does it)
		w.hrab, w.hrab_user = fx.person("Harsh", A, "hrab", ("Employee", "HR Manager"))
		w.lab2, w.lab2_user = fx.person("Lata", A, "lab2", ("Employee", al.ROLE))
		fx.pay(w.hrab, A)
		fx.pay(w.lab2, A)
		for user in (w.hrab_user, w.lab2_user):
			for company in (A, B):
				frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company,
				                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.clear_cache()
		cls.extra_users = [w.smhr_user, w.hrab_user, w.lab2_user]
		cls.everyone = [*cls.everyone, w.smhr, w.hrab, w.lab2]

	@classmethod
	def tearDownClass(cls):
		# Put back what this class added: the roles that widen anybody's reach, and the Company permissions.
		frappe.set_user("Administrator")
		frappe.db.delete("User Permission", {"user": ["in", cls.extra_users]})
		frappe.db.delete("Has Role", {"parent": ["in", cls.extra_users], "role": ["in", ["System Manager", "HR Manager", al.ROLE]]})
		frappe.clear_cache()
		frappe.db.commit()
		super().tearDownClass()

	# ── who can read a Draft or Sent row (SEC-3), through every door ──
	def readers(self, name):
		"""Everybody in the fixture who can read the row by each door the Desk and REST use. {door: set(users)}."""
		w = self.w
		users = {"e1": w.e1_user, "e2": w.e2_user, "mgr": w.mgr_user, "la": w.la_user, "la2": w.la2_user, "hr": w.hr_user,
		         "hr2": w.hr2_user, "hu": w.hu_user, "acc": w.acc_user, "lab": w.lab_user, "sm": w.sm_user, "hrla": w.hrla_user}
		out = {"has_permission": set(), "get_list": set(), "client_get": set(), "client_count": set(), "getdoc": set()}
		for tag, user in users.items():
			frappe.set_user(user)
			from frappe.desk.form.load import getdoc

			doors = {"has_permission": lambda: frappe.has_permission(DT, "read", doc=name),
			         "get_list": lambda: frappe.get_list(DT, filters={"name": name}, pluck="name"),
			         "client_get": lambda: frappe.client.get(DT, name),
			         "client_count": lambda: frappe.client.get_count(DT, filters={"name": name}),
			         "getdoc": lambda: getdoc(DT, name)}
			for door, call in doors.items():
				try:
					if call() or door == "getdoc":                          # getdoc returns nothing: not refusing is reading
						out[door].add(tag)
				except (frappe.PermissionError, frappe.DoesNotExistError):
					pass                                                       # a refusal is "cannot read"
			frappe.response.pop("docs", None)
		frappe.set_user("Administrator")
		return out

	def test_sec3_a_draft_row_is_read_by_its_maker_and_nobody_else_by_any_door(self):
		w = self.w
		batch, _r = self.batch_of([row(w.e1), row(w.la)])
		for name in self.names(batch):
			for door, who in self.readers(name).items():
				self.assertEqual(who, {"hr"}, "Draft row, door {0}: {1}".format(door, who))

	def test_sec3_a_sent_row_is_read_by_its_maker_only_not_by_a_loan_approver_by_any_door(self):
		"""SEC-4, round 3: a Loan Approver must not open a Sent row in Desk or over REST, where the monthly amount and
		months left would show. The confirm submits with system rights instead."""
		w = self.w
		batch, _r = self.sent([row(w.e1), row(w.la)])
		for name in self.names(batch):
			for door, who in self.readers(name).items():
				self.assertEqual(who, {"hr"}, "Sent row, door {0}: {1}".format(door, who))

	def test_sec4_what_a_loan_approver_is_refused_would_have_carried_the_figures(self):
		"""The refusal is worth something only if the record holds the two figures: it does, for its maker."""
		w = self.w
		batch, _r = self.sent([row(w.e1, emi=2000, left=5)])
		name = self.names(batch)[0]
		frappe.set_user(w.hr_user)
		got = frappe.client.get(DT, name)
		self.assertEqual((flt(got.get(al.EMI)), cint(got.get(al.O_LEFT))), (2000, 5))
		frappe.set_user(w.la_user)
		for call in (lambda: frappe.client.get(DT, name), lambda: frappe.get_doc(DT, name).check_permission("read")):
			with self.assertRaises(frappe.PermissionError):
				call()
		from frappe.desk.form.load import getdoc
		with self.assertRaises(frappe.PermissionError):
			getdoc(DT, name)
		self.assertEqual(frappe.get_list(DT, filters={"name": name}, pluck="name"), [])
		frappe.set_user("Administrator")

	def test_sec3_a_live_row_is_read_by_its_owner_and_hr_but_not_a_colleague(self):
		w = self.w
		name = self.names(self.live([row(w.e1)]))[0]
		who = self.readers(name)["get_list"]
		self.assertIn("e1", who)
		self.assertIn("hr", who)
		self.assertNotIn("e2", who)
		self.assertNotIn("mgr", who)                                           # the line manager does not read a colleague's debt

	# ── who may import and who may confirm (D-B, D-C) ──
	def test_sec1_a_system_manager_who_also_holds_hr_manager_may_import_but_not_confirm(self):
		w = self.w
		res = self.upload([row(w.pool[0])], user=w.smhr_user)
		self.assertTrue(res["ok"] and res["batch"], res)
		frappe.db.commit()
		frappe.set_user(w.smhr_user)
		self.assertTrue(ao.send_batch(res["batch"])["ok"])
		with self.assertRaises(frappe.PermissionError):                        # not a Loan Approver: cannot confirm what they sent
			ao.confirm_batch(res["batch"], str(self.total([row(w.pool[0])])), "0")

	def test_sec4_a_batch_that_spans_two_companies_needs_a_loan_approver_of_both(self):
		w = self.w
		rows = [row(w.pool[0]), row(w.e3)]                                      # e3 is in company B
		res = self.upload(rows, user=w.hrab_user)
		self.assertTrue(res["ok"] and res["batch"], [r["reason"] for r in res["rows"]])
		batch = res["batch"]
		frappe.db.commit()
		frappe.set_user(w.hrab_user)
		self.assertTrue(ao.send_batch(batch)["ok"])
		frappe.db.commit()
		for user in (w.la_user, w.lab_user):                                    # one company each: refused, nothing live
			res = self.confirm(batch, self.total(rows), user)
			self.assertFalse(res["ok"], user)
			self.assertEqual(res["reason"], "This batch has people from a company you are not a Loan Approver for.")
		self.assertEqual(self.count(DT, **{al.O_BATCH: batch, "docstatus": 1}), 0)
		res = self.confirm(batch, self.total(rows), w.lab2_user)               # a Loan Approver of both: through
		self.assertTrue(res["ok"], res)
		self.assertEqual(self.count(DT, **{al.O_BATCH: batch, "docstatus": 1}), 2)

	def test_d3_a_missing_batch_and_another_companys_batch_get_the_same_answer(self):
		w = self.w
		rows = [row(w.e3)]                                                      # a batch of company B only
		res = self.upload(rows, user=w.hrab_user)
		batch = res["batch"]
		frappe.db.commit()
		frappe.set_user(w.hrab_user)
		self.assertTrue(ao.send_batch(batch)["ok"])
		frappe.db.commit()
		other = self.confirm(batch, self.total(rows), w.la_user)               # A-only approver: none of its companies is theirs
		missing = self.confirm("OB-2026-12-999999", 1000, w.la_user)
		self.assertFalse(other["ok"])
		self.assertEqual(other["reason"], missing["reason"])
		self.assertEqual(other["log"], [])                                      # and no history of the real batch leaks
		self.assertEqual(missing["log"], [])

	def test_m2_a_batch_with_a_company_the_approver_does_not_cover_shows_no_figures_and_no_confirm(self):
		w = self.w
		rows = [row(w.pool[0], emi=3000, left=4), row(w.e3, emi=1000, left=2)]            # company A and company B
		res = self.upload(rows, user=w.hrab_user)
		batch = res["batch"]
		frappe.db.commit()
		frappe.set_user(w.hrab_user)
		self.assertTrue(ao.send_batch(batch)["ok"])
		frappe.db.commit()
		frappe.set_user(w.la_user)
		v = ao.confirm_view(batch)
		mine = [b for b in v["batches"] if b["batch"] == batch]
		self.assertEqual(len(mine), 1)
		self.assertTrue(mine[0]["blocked"])
		self.assertEqual(sorted(mine[0]), ["batch", "blocked", "mine", "sent_by", "sent_on", "state"])   # no count, no amount
		self.assertEqual(v["rows"], [])                                                                  # and no rows, even when asked
		frappe.set_user(w.lab2_user)                                                                     # covers both: the normal card
		b = [b for b in ao.confirm_view(batch)["batches"] if b["batch"] == batch][0]
		self.assertEqual((b["count"], b["monthly"], b.get("blocked")), (2, 4000, None))

	def test_sec4_the_importer_who_is_also_a_loan_approver_is_still_refused(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows, user=w.hrla_user)
		res = self.confirm(batch, self.total(rows), w.hrla_user)
		self.assertFalse(res["ok"])
		self.assertEqual(self.count(DT, **{al.O_BATCH: batch, "docstatus": 1}), 0)

	def test_sec4_a_wrong_total_leaves_no_amount_in_the_log_and_locks_one_approver_not_the_next(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows)
		for _i in range(3):
			self.confirm(batch, 987654, w.la_user)
			frappe.db.commit()
		blob = json.dumps(frappe.get_all("Access Log", filters={"export_from": DT}, fields=["method", "reference_document", "filters", "page"]))
		for secret in ("987654", w.pool[0], "Pia"):
			self.assertNotIn(secret, blob)
		self.assertIn("locked", self.confirm(batch, self.total(rows), w.la_user)["reason"])
		self.assertTrue(self.confirm(batch, self.total(rows), w.la2_user)["ok"])      # the lock is the person's, not the batch's

	# ── all or nothing (SEC-5, OPS-10, OPS-15) ──
	def test_ops15_a_failure_on_a_late_row_undoes_the_rows_before_it_including_the_cancelled_plain_deductions(self):
		w = self.w
		a, b = self.plain(w.pool[0]), self.plain(w.pool[1])
		rows = [row(p) for p in w.pool]                                         # six people, the fifth is made to fail
		batch, _r = self.sent(rows)
		names = self.names(batch)
		target, as_n, real = names[4], self.as_count(), frappe.get_doc

		def boom(*args, **kw):
			if args[:2] == (DT, target):
				raise frappe.ValidationError("forced failure at row five")
			return real(*args, **kw)

		with patch("frappe.get_doc", boom):
			res = self.confirm(batch, self.total(rows))
		self.assertFalse(res["ok"])
		self.assertTrue(res.get("failed"))
		self.assertEqual(self.count(DT, **{al.O_BATCH: batch, "docstatus": 1}), 0)
		self.assertEqual(set(frappe.get_all(DT, filters={al.O_BATCH: batch}, pluck=al.O_STATE)), {"Sent"})
		self.assertEqual(self.as_count(), as_n)                                  # no Additional Salary was left behind
		for plain in (a, b):                                                      # the plain rows that were cancelled before the failure are back
			self.assertEqual(frappe.db.get_value("Additional Salary", plain.name, "docstatus"), 1)
		for n in names:
			self.assertFalse(frappe.db.get_value(DT, n, al.DEDUCTION))
		# the error log holds the batch and the kind of error, never a person or an amount (PRIV, SEC-11)
		logs = frappe.get_all("Error Log", filters={"method": "Old loans: confirm failed"}, fields=["error"])
		self.assertTrue(logs)
		blob = json.dumps(logs)
		for secret in (*w.pool, "Pia", "Qadir", "Rani"):
			self.assertNotIn(secret, blob)
		self.assertTrue(self.confirm(batch, self.total(rows))["ok"])           # and the same batch can still go through

	# ── the slip and the payroll report (AC-29, AC-49) ──
	def holiday_list_for(self, company):
		"""An empty holiday list for the company, so hrms can build a slip. Returns what to delete afterwards."""
		frappe.set_user("Administrator")
		hl = frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": "T174 no holidays", "from_date": add_months(m.FIRST_DAY, -12),
		                     "to_date": add_months(m.FIRST_DAY, 12)}).insert(ignore_permissions=True)
		hla = frappe.get_doc({"doctype": "Holiday List Assignment", "applicable_for": "Company", "assigned_to": company,
		                      "holiday_list": hl.name, "from_date": add_months(m.FIRST_DAY, -12)}).insert(ignore_permissions=True)
		hla.submit() if hla.meta.is_submittable else None
		made = [("Holiday List Assignment", hla.name), ("Holiday List", hl.name)]
		for year in sorted({getdate(nowdate()).year, getdate(m.FIRST_DAY).year}):
			if not frappe.db.exists("Fiscal Year", {"year_start_date": ["<=", "%s-06-01" % year], "year_end_date": [">=", "%s-06-01" % year]}):
				fy = frappe.get_doc({"doctype": "Fiscal Year", "year": "T174-%s" % year, "year_start_date": "%s-01-01" % year,
				                     "year_end_date": "%s-12-31" % year}).insert(ignore_permissions=True)
				made.append(("Fiscal Year", fy.name))
		frappe.db.commit()
		return made

	def test_ac_29_49_a_real_slip_shows_loan_emi_and_advance_recovery_and_the_report_agrees(self):
		w = self.w
		self.live([row(w.pool[0], "Loan", emi=5500, left=5, paid=5), row(w.pool[1], "Advance", emi=2000, left=3, paid=1)])
		start, end = m.FIRST_DAY, get_last_day(m.FIRST_DAY)
		from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import salary_components_and_workings as rep

		made = []
		holidays = self.holiday_list_for(w.a)
		for emp in (w.pool[0], w.pool[1]):                                        # the fixture's pay starts in 2020, which has no fiscal year here
			fx.pay(emp, w.a, from_date=str(get_first_day(nowdate())))
		try:
			for emp, component, amount in ((w.pool[0], "Loan EMI", 5500), (w.pool[1], "Advance Recovery", 2000)):
				frappe.set_user("Administrator")
				slip = frappe.get_doc({"doctype": "Salary Slip", "employee": emp, "company": w.a, "start_date": start, "end_date": end,
				                       "posting_date": start, "salary_structure": fx.STRUCTURE_A, "payroll_frequency": "Monthly"})
				slip.insert(ignore_permissions=True)
				made.append(slip.name)
				got = [d for d in slip.deductions if d.salary_component == component]
				self.assertEqual([flt(d.amount) for d in got], [amount], "{0} on the slip of {1}".format(component, emp))
				self.assertTrue(got[0].additional_salary)                         # it came from the deduction row, not a typed line
				s = MonthSummary(gross=20000.0, net=20000.0)
				rep._feed_loans(emp, s, start, end)
				self.assertEqual(s.other_deductions, amount, "the report's Other deductions for {0}".format(emp))
				self.assertEqual(al.loan_amount(emp, start, end), amount)
				with patch("alvoraa_portal.payroll_rules_apply.rule_set_for", return_value=object()):
					al.check_slip_matches_report(slip)                              # does not refuse: slip and report agree
		finally:
			frappe.set_user("Administrator")
			for name in made:
				frappe.db.delete("Salary Detail", {"parent": name})
				frappe.db.delete("Salary Slip", {"name": name})
			for emp in (w.pool[0], w.pool[1]):
				fx.pay(emp, w.a)
			for doctype, name in holidays:
				frappe.db.delete(doctype, {"name": name})
			frappe.db.commit()

	# ── the rest of the spec's lists ──
	def test_ac_51_a_row_with_no_signed_sheet_passes_check_and_confirm_and_is_counted(self):
		w = self.w
		rows = [row(w.pool[0], signed="No"), row(w.pool[1], signed="Yes")]
		res = self.upload(rows)
		self.assertTrue(res["ok"] and res["batch"], res)
		self.assertEqual((res["signed"], len(res["rows"])), (1, 2))
		frappe.db.commit()
		frappe.set_user(w.hr_user)
		self.assertTrue(ao.send_batch(res["batch"])["ok"])
		frappe.db.commit()
		self.assertTrue(self.confirm(res["batch"], self.total(rows))["ok"])

	def test_ac_60_running_the_setup_again_changes_no_existing_advance_and_adds_no_field(self):
		w = self.w
		frappe.set_user("Administrator")
		plain = fx.advance(w.e1, w.a, amount=3000, reason="Medical")
		frappe.db.commit()
		fields = lambda: sorted(frappe.get_all("Custom Field", filters={"dt": DT}, pluck="name"))  # noqa: E731
		before_fields, before = fields(), frappe.get_doc(DT, plain if isinstance(plain, str) else plain.name).as_dict()
		al.after_migrate()
		al.after_migrate()
		after = frappe.get_doc(DT, before.name).as_dict()
		self.assertEqual(fields(), before_fields)
		for key in ("advance_amount", "status", "docstatus", "purpose", al.OPENING, al.O_STATE, al.EMI, al.KIND):
			self.assertEqual(after.get(key), before.get(key), key)
		self.assertEqual(cint(after.get(al.OPENING)), 0)

	def test_sec10_the_owed_page_is_open_to_exactly_the_three_roles(self):
		page = frappe.get_doc("Page", "old-loans-and-advances")
		self.assertEqual(sorted(r.role for r in page.roles), ["HR Manager", "Loan Approver", "System Manager"])
		self.assertEqual(frappe.get_all("Report", filters={"name": ["like", "%old%loan%"]}, pluck="name"), [])   # no report: no export

	def test_sec1_every_method_that_changes_something_accepts_post_only(self):
		for fn in (ao.template, ao.check_file, ao.send_batch, ao.delete_draft, ao.confirm_batch):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func.get(fn), ["POST"], fn.__name__)

	def test_defect_a_typed_total_with_a_huge_exponent_is_refused_at_once(self):
		"""D1 (fixed): `_whole` refuses long or exponent text before any number is built from it."""
		for text in ("1e100000", "1e400000", "1e1000000", "9" * 40, "1E5", "0x10", "1,0e9"):
			started = time.time()
			self.assertIsNone(ao._whole(text), text)
			self.assertLess(time.time() - started, 0.2, text)
		self.assertEqual(ao._whole("33,500"), 33500)
		self.assertEqual(ao._whole("5000.0"), 5000)
		self.assertIsNone(ao._whole(float("1e400000")))        # a float cell that overflows to infinity

	def test_d1_a_huge_total_is_refused_with_a_plain_sentence_and_a_huge_file_cell_names_its_column(self):
		batch, _r = self.sent([row(self.w.pool[0])])
		started = time.time()
		res = self.confirm(batch, "1e400000")
		self.assertLess(time.time() - started, 2)
		self.assertFalse(res["ok"])
		self.assertIn("Type the total as a whole number of rupees, digits only", res["reason"])
		started = time.time()
		parsed, why = ao._parse(["Rani", None, self.w.pool[1], "Loan", "2026-08-01", "1e400000", 5500, 5, 4, 20000, "Yes"])
		self.assertLess(time.time() - started, 0.2)
		self.assertIsNone(parsed)
		self.assertIn("Original amount must be a whole number of rupees above 0", why)
