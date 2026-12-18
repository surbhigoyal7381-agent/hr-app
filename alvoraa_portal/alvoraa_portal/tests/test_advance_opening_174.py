"""Slice 174: old loans and advances brought in with a balance.

One test for each acceptance criterion that code can prove (named `test_ac_<n>_...`), plus the pin tests that
keep each special case in the 095 code alive through other people's merges. Everything goes through the document
or the new module's own methods, as a given login, because a rule that only the page meets is a door the REST
call skips. The file travels as the real thing: bytes in `frappe.request.files`.

Dates: the first deduction month is always a month ahead of today (a loan brought in on 11 Dec starts in Jan),
and `nowdate` in `advance_loans` is patched when a test needs a different "today" for the card.
"""

import io
import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, cint, flt, get_first_day, get_last_day, getdate, nowdate
from openpyxl import Workbook, load_workbook

from alvoraa_portal import advance_access as aa
from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal.tests import fixtures_043 as f43
from alvoraa_portal.tests import fixtures_095 as fx

DT = "Employee Advance"
FIRST_DAY = get_first_day(add_months(nowdate(), 1))
FIRST = str(FIRST_DAY)[:7]


def loan_cells(r):
	"""One old-style loan tuple (Employee ID first) as a row of the Loans and advances sheet: the person's real name, no
	device ID, the Employee ID in its own column."""
	if isinstance(r, list):                                  # a finished sheet row: used as it is
		return r
	name = frappe.db.get_value("Employee", r[0], "employee_name") if isinstance(r[0], str) else None
	return [name or "Someone", None, r[0], *r[1:], None, None]


def xl(rows, loss=(), inc=(), drop=(), extra=None):
	"""The workbook as the template writes it: Read me, then the three sheets. `rows` are loan tuples (see `row`); `loss` and `inc`
	are finished sheet rows. `drop` leaves a sheet out, `extra` adds a header to a sheet: (sheet, header)."""
	wb = Workbook()
	wb.active.title = "Read me"
	for sheet, data in ((ao.S_LOANS, [loan_cells(r) for r in rows]), (ao.S_LOSS, list(loss)), (ao.S_INC, list(inc))):
		if sheet in drop:
			continue
		ws = wb.create_sheet(sheet)
		ws.append(list(ao.COLUMNS[sheet]) + ([extra[1]] if extra and extra[0] == sheet else []))
		for r in data:
			ws.append(list(r))
	buf = io.BytesIO()
	wb.save(buf)
	return buf.getvalue()


def loss_row(emp, device=None, what="Stock shortage", lost=date(2026, 10, 15), total=9000, recovered=3000, monthly=1500, left=4, bal=None, name=None):
	return [name or frappe.db.get_value("Employee", emp, "employee_name"), device, None if device else emp, what, lost, total, recovered,
	        monthly, left, bal if bal is not None else monthly * left, None, None]


def inc_row(emp, device=None, what="Fixed by contract", kind="Monthly", amount=2000, frm=FIRST, to=None, name=None):
	return [name or frappe.db.get_value("Employee", emp, "employee_name"), device, None if device else emp, what, kind, amount, frm,
	        to or frm, None]


def row(emp, kind="Loan", emi=2000, left=5, paid=5, signed="Yes", started=date(2026, 8, 1), bal=None, orig=None):
	return (emp, kind, started, orig if orig is not None else emi * (paid + left), emi, paid, left,
	        bal if bal is not None else emi * left, signed)


class OpeningCase(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		w = cls.w = fx.build()
		A, B = w.a, w.b
		w.hr2, w.hr2_user = fx.person("Hema", A, "hr2", ("Employee", "HR Manager"))
		w.hrla, w.hrla_user = fx.person("Hira", A, "hrla", ("Employee", "HR Manager", al.ROLE))
		w.lab, w.lab_user = fx.person("Bimal", B, "lab", ("Employee", al.ROLE))
		w.acc, w.acc_user = fx.person("Asha", A, "acc", ("Employee", "Accounts Manager"))
		w.pool = []
		for first in ("Pia", "Qadir", "Rani", "Sana", "Tej", "Uma"):
			emp, _u = fx.person(first, A, user=False)
			w.pool.append(emp)
		for emp in (w.hr2, w.hrla, w.acc, *w.pool):
			fx.pay(emp, A)
		fx.pay(w.lab, B)
		frappe.db.commit()
		cls.everyone = [w.e1, w.e2, w.e3, w.la, w.la2, w.hr, w.hr2, w.hrla, w.lab, w.acc, *w.pool]

	@classmethod
	def tearDownClass(cls):
		# No Loan Approver of this module may outlive it (OPS-37): the 095 rules test "nobody to approve" disables
		# only the 095 approvers, so a leftover one would make it fail for the wrong reason. Roles are reset by setUpClass.
		frappe.set_user("Administrator")
		frappe.db.delete("Has Role", {"parent": ["in", [cls.w.la_user, cls.w.la2_user, cls.w.hrla_user, cls.w.lab_user]],
		                              "role": al.ROLE})
		frappe.clear_cache()
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		self.wipe()
		fx.dtc_policy()
		fx.policy(fx.COMPANY_B)
		for emp in self.w.pool:
			frappe.db.set_value("Employee", emp, {"status": "Active", "company": self.w.a, "relieving_date": None},
			                    update_modified=False)
		frappe.db.set_value("Company", self.w.a, "default_employee_advance_account",
		                    "A095 Employee Advances - A95A", update_modified=False)
		frappe.db.commit()

	def tearDown(self):
		frappe.local.request = None
		frappe.set_user("Administrator")
		self.wipe()

	def wipe(self):
		frappe.local.request = None
		fx.clear_advances(*self.everyone)
		frappe.db.delete("Access Log", {"export_from": DT})
		frappe.db.delete("Salary Slip", {"employee": ["in", self.everyone], "name": ["like", "T174-%"]})
		frappe.db.delete("Salary Detail", {"parent": ["like", "T174-%"]})
		frappe.db.commit()

	# ── helpers ──
	def upload(self, rows, user=None, first=FIRST, raw=None, loss=(), inc=()):
		frappe.set_user(user or self.w.hr_user)
		frappe.local.request = SimpleNamespace(files={"file": SimpleNamespace(stream=io.BytesIO(raw if raw is not None else xl(rows or [], loss, inc)),
		                                                                      filename="f.xlsx")})
		try:
			return ao.check_file(first)
		finally:
			frappe.local.request = None

	def batch_of(self, rows, user=None):
		res = self.upload(rows, user)
		self.assertTrue(res["ok"], res.get("file_error"))
		self.assertIsNotNone(res["batch"], [r["reason"] for r in res["rows"] if r["reason"]])
		frappe.db.commit()
		return res["batch"], res

	def sent(self, rows, user=None):
		batch, res = self.batch_of(rows, user)
		frappe.set_user(user or self.w.hr_user)
		self.assertTrue(ao.send_batch(batch)["ok"])
		frappe.db.commit()
		return batch, res

	def total(self, rows):
		return sum(r[4] * r[6] for r in rows)

	def confirm(self, batch, total, user=None, incentive=0):
		frappe.set_user(user or self.w.la_user)
		return ao.confirm_batch(batch, str(total), str(incentive))

	def live(self, rows, user=None, confirmer=None):
		batch, _res = self.sent(rows, user)
		res = self.confirm(batch, self.total(rows), confirmer)
		self.assertTrue(res["ok"], res)
		frappe.db.commit()
		return batch

	def names(self, batch):
		return frappe.get_all(DT, filters={al.O_BATCH: batch}, pluck="name", order_by="name")

	def count(self, doctype, **filters):
		return frappe.db.count(doctype, filters)

	def opening_count(self):
		"""Opening rows of the fixture people only, so rows left by another run on the same site cannot fail a test."""
		return frappe.db.count(DT, {"alvoraa_opening": 1, "employee": ["in", self.everyone]})

	def as_count(self):
		return frappe.db.count("Additional Salary", {"employee": ["in", self.everyone]})

	def plain(self, emp, amount=5500, component="Loan EMI", submit=True, **kw):
		frappe.set_user("Administrator")
		doc = frappe.get_doc({"doctype": "Additional Salary", "employee": emp, "company": self.w.a, "salary_component": component,
		                      "amount": amount, "is_recurring": 1, "from_date": FIRST_DAY,
		                      "to_date": get_last_day(add_months(FIRST_DAY, 4)), "overwrite_salary_structure_amount": 0, **kw})
		doc.insert(ignore_permissions=True)
		if submit:
			doc.submit()
		frappe.db.commit()
		return doc

	def slip(self, emp, start, end, additional=None, name="T174-1"):
		"""A submitted slip, written straight to the tables: only what the checks read."""
		frappe.set_user("Administrator")
		doc = frappe.get_doc({"doctype": "Salary Slip", "name": name, "employee": emp, "start_date": start, "end_date": end,
		                      "docstatus": 1, "company": self.w.a})
		doc.db_insert()
		if additional:
			frappe.get_doc({"doctype": "Salary Detail", "parent": name, "parenttype": "Salary Slip", "parentfield": "deductions",
			                "salary_component": "Loan EMI", "amount": 5500, "additional_salary": additional, "name": name + "-d"}).db_insert()
		frappe.db.commit()

	def reason_of(self, res, n=2):
		return next(r["reason"] for r in res["rows"] if r["n"] == n)


class TestCheck(OpeningCase):
	def test_ac_1_template_has_headers_only_and_is_logged(self):
		frappe.set_user(self.w.hr_user)
		before = self.count("Access Log", method=ao.A_TEMPLATE)
		ao.template()
		wb = load_workbook(io.BytesIO(frappe.response["filecontent"]))
		self.assertEqual(wb.sheetnames, ["Read me", *ao.SHEETS])
		for sheet in ao.SHEETS:
			ws = wb[sheet]
			self.assertEqual([c.value for c in ws[1]], list(ao.COLUMNS[sheet]), sheet)
			# no sample rows: every cell below the header holds only the Check formula, or nothing
			self.assertEqual([c.value for r in ws.iter_rows(min_row=2) for c in r if c.value is not None and not str(c.value).startswith("=IF(")], [], sheet)
		self.assertEqual(self.count("Access Log", method=ao.A_TEMPLATE), before + 1)

	def test_ac_2_other_roles_are_refused_on_every_method(self):
		for user in (self.w.hu_user, self.w.la_user, self.w.mgr_user, self.w.e1_user, self.w.sm_user, "Guest"):
			frappe.set_user(user)
			for fn in (ao.template, lambda: ao.check_file(FIRST), lambda: ao.send_batch("OB-x"), lambda: ao.delete_draft("OB-x")):
				with self.assertRaises(frappe.PermissionError, msg=user):
					fn()
		self.assertEqual(self.opening_count(), 0)

	def test_ac_3_a_wrong_shape_refuses_the_whole_file(self):
		rows = [row(self.w.pool[0])]
		cases = {
			"big": b"a," * 1_100_000,
			"rows": xl([row(self.w.pool[0])] * 1001),
			"html": b"<html><body>not a spreadsheet</body></html>",
			"extra column": xl(rows, extra=(ao.S_LOANS, "Extra")),
			"a sheet missing": xl(rows, drop=(ao.S_INC,)),
			"a csv": b"Employee name,Attendance device ID\nRavi,1\n",
		}
		for label, raw in cases.items():
			res = self.upload(None, raw=raw)
			self.assertFalse(res["ok"], label)
			self.assertTrue(res["file_error"], label)
		self.assertEqual(self.opening_count(), 0)

	def test_ac_4_each_bad_value_is_named_by_its_column(self):
		p = self.w.pool[0]
		tomorrow = add_days(getdate(nowdate()), 1)  # the site clock, as the code uses: the runner is on UTC
		cases = [
			(row(p, emi=-500, bal=-500 * 5, orig=10000), "Monthly amount"), (row(p, emi=500.5, bal=500.5 * 5), "Monthly amount"),
			(row("=1+1"), "Employee ID"), (row(p, kind="Loon"), "Kind"), (row(p, left=0, bal=1000), "Months left"),
			(row(p, started=tomorrow), "Started on"), (row(p, started="03/04/2026"), "Started on"),
			(row(p, signed="Maybe"), "Signed"),
		]
		for r, column in cases:
			res = self.upload([r])
			self.assertIn(column, self.reason_of(res), r)
		self.assertEqual(self.opening_count(), 0)

	def test_ac_5_the_balance_must_equal_monthly_times_months_left(self):
		p = self.w.pool[0]
		res = self.upload([row(p, emi=2000, left=2, bal=24000)])
		self.assertEqual(self.reason_of(res), "2 months × ₹2,000 = ₹4,000, but the balance says ₹24,000. Correct the balance or the months left, then upload again.")
		res = self.upload([row(p, emi=2000, left=2, bal=4500)])
		self.assertIn("Correct the balance or the months left", self.reason_of(res))

	def test_ac_6_a_person_who_cannot_be_brought_in_is_refused_with_a_reason(self):
		w = self.w
		left_emp, _u = fx.person("Lena", w.a, user=False)
		fx.pay(left_emp, w.a)
		frappe.db.set_value("Employee", left_emp, {"status": "Left", "relieving_date": "2026-11-30"})
		no_pay, _u = fx.person("Nils", w.a, user=False)
		frappe.db.delete("Salary Structure Assignment", {"employee": no_pay})
		late, _u = fx.person("Olga", w.a, user=False)
		fx.pay(late, w.a)
		frappe.db.set_value("Employee", late, "date_of_joining", add_months(FIRST_DAY, 6))
		frappe.db.commit()
		self.everyone += [left_emp, no_pay, late]
		res = self.upload([row("NO-SUCH-ID"), row(left_emp), row(no_pay), row(w.e3), row(late)])
		reasons = {r["n"]: r["reason"] for r in res["rows"]}
		self.assertIn("not found in the companies you manage", reasons[2])
		self.assertEqual(reasons[3], "Left on 30 Nov 2026. People who have left are not brought in. Remove the row.")
		self.assertIn("no salary structure", reasons[4])
		self.assertIn("not found in the companies you manage", reasons[5])      # company B: said the same, so nothing leaks
		self.assertIn("joined on", reasons[6])
		self.assertEqual(self.opening_count(), 0)

	def test_ac_7_one_person_twice_in_a_file(self):
		p = self.w.pool[0]
		res = self.upload([row(p), row(p, emi=1000)])
		self.assertEqual(self.reason_of(res, 3), "This Employee ID is already in this file at row 2. One open loan at a time. Remove one of the two rows, then upload again.")

	def test_ac_8_a_running_loan_or_a_draft_blocks_the_row_and_names_it(self):
		p, q = self.w.pool[0], self.w.pool[1]
		batch, _r = self.batch_of([row(p)])
		draft = self.names(batch)[0]
		fx.advance(q, kind="Loan", amount=6000, reason="Medical", months=6)
		waiting = frappe.get_all(DT, filters={"employee": q}, pluck="name")[0]
		res = self.upload([row(p), row(q)])
		self.assertIn(draft, self.reason_of(res, 2))
		self.assertIn(waiting, self.reason_of(res, 3))

	def test_ac_9_hr_cannot_bring_in_their_own_loan(self):
		res = self.upload([row(self.w.hr)])
		self.assertEqual(self.reason_of(res), "This is your own loan, so another HR Manager must bring it in. Remove the row and ask a colleague.")

	def test_ac_10_a_plain_deduction_is_listed_and_left_alone(self):
		p = self.w.pool[0]
		plain = self.plain(p)
		res = self.upload([row(p)])
		r = res["rows"][0]
		self.assertIsNone(r["reason"])
		self.assertIn(plain.name, r["plain"][0])
		self.assertIn("Will remove: Additional Salary " + plain.name, r["plain"][0])
		self.assertIn("is removed when the second person confirms", r["plain"][0])
		self.assertEqual(res["plain_count"], 1)
		self.assertEqual(frappe.db.get_value("Additional Salary", plain.name, "docstatus"), 1)

	def test_ac_11_a_plain_deduction_already_on_a_slip_refuses_the_row(self):
		p = self.w.pool[0]
		plain = self.plain(p)
		self.slip(p, add_months(FIRST_DAY, -1), get_last_day(add_months(FIRST_DAY, -1)), additional=plain.name)
		res = self.upload([row(p)])
		self.assertIn("was already taken in the", self.reason_of(res))
		self.assertIn("End it by hand on its own page", self.reason_of(res))
		self.assertEqual(frappe.db.get_value("Additional Salary", plain.name, "docstatus"), 1)

	def test_ac_12_a_month_a_slip_already_covers_refuses_the_row(self):
		p = self.w.pool[0]
		self.slip(p, FIRST_DAY, get_last_day(FIRST_DAY), name="T174-2")
		res = self.upload([row(p)])
		self.assertIn("Pick a later first month", self.reason_of(res))
		res = self.upload([row(self.w.pool[1])], first=str(add_months(FIRST_DAY, -3))[:7])
		self.assertFalse(res["ok"])                                              # a past month is refused for the page

	def test_ac_13_one_refused_row_saves_nothing(self):
		w = self.w
		rows = [row(w.pool[0]), row(w.pool[1]), row(w.pool[2], emi=2000, left=2, bal=1), row(w.hr), row("NOPE")]
		res = self.upload(rows)
		self.assertEqual((res["ready"], res["refused"]), (2, 3))
		self.assertIsNone(res["batch"])
		self.assertEqual(self.opening_count(), 0)

	def test_ac_15_a_company_with_no_advance_account_refuses_the_file(self):
		frappe.db.set_value("Company", self.w.a, "default_employee_advance_account", None, update_modified=False)
		res = self.upload([row(self.w.pool[0])])
		self.assertFalse(res["ok"])
		self.assertIn(self.w.a, res["file_error"])
		self.assertEqual(self.opening_count(), 0)


class TestDraft(OpeningCase):
	def test_ac_16_a_clean_file_is_saved_as_invisible_drafts_and_nothing_else(self):
		w = self.w
		files, as_n = self.count("File"), self.as_count()
		rows = [row(w.pool[i]) for i in range(3)]
		batch, res = self.batch_of(rows)
		self.assertRegex(batch, r"^OB-\d{4}-\d{2}-\d{3,}$")
		for name in self.names(batch):
			d = frappe.db.get_value(DT, name, ["docstatus", al.OPENING, al.O_STATE, al.O_FIRST, "owner"], as_dict=True)
			self.assertEqual((d.docstatus, d[al.OPENING], d[al.O_STATE], str(d[al.O_FIRST]), d.owner),
			                 (0, 1, "Draft", str(FIRST_DAY), w.hr_user))
		self.assertEqual((self.count("File"), self.as_count(), self.count("Payment Entry", docstatus=["<", 2], party=w.e1)),
		                 (files, as_n, 0))

	def test_ac_17_a_draft_is_inert_for_the_employee_and_the_rules(self):
		w = self.w
		self.batch_of([row(w.e1)])
		frappe.set_user(w.e1_user)
		page = al.page()
		self.assertEqual([h for h in page["history"] if h.get("opening")], [])
		self.assertIsNone(page["loan_closed"])
		self.assertEqual(al.open_loans(w.e1), [])
		self.assertEqual(al.counted_advances(w.e1, nowdate()), [])
		frappe.set_user("Administrator")
		self.assertEqual(self.owed_names(w.hr_user), [])

	def owed_names(self, user):
		frappe.set_user(user)
		return [r["id"] for r in ao.owed_today()["rows"]] if ao.owed_today()["view"] == "names" else []

	def test_ac_18_nobody_edits_or_submits_a_draft_or_sent_row(self):
		w = self.w
		batch, _r = self.batch_of([row(w.pool[0])])
		name = self.names(batch)[0]
		frappe.set_user(w.hr2_user)
		self.assertEqual(aa.advance_has_permission(frappe.get_doc(DT, name)), False)     # another HR cannot even read a draft
		for state in ("Draft", "Sent"):
			frappe.set_user("Administrator")
			frappe.db.set_value(DT, name, al.O_STATE, state)
			frappe.set_user(w.la_user)
			doc = frappe.get_doc(DT, name)
			with self.assertRaises(frappe.PermissionError, msg=state):
				doc.submit()
			doc = frappe.get_doc(DT, name)
			doc.advance_amount = 1
			with self.assertRaises(frappe.PermissionError, msg=state):
				doc.save()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DT, name, "docstatus"), 0)

	def test_ac_19_only_the_importer_sends_or_deletes_and_sending_twice_is_fine(self):
		w = self.w
		batch, _r = self.batch_of([row(w.pool[0])])
		frappe.set_user(w.hr2_user)
		for fn in (ao.send_batch, ao.delete_draft):
			with self.assertRaises(frappe.PermissionError):
				fn(batch)
		frappe.set_user(w.hr_user)
		self.assertTrue(ao.send_batch(batch)["ok"])
		self.assertTrue(ao.send_batch(batch)["ok"])
		d = frappe.db.get_value(DT, self.names(batch)[0], [al.O_STATE, al.O_SENT_ON], as_dict=True)
		self.assertEqual(d[al.O_STATE], "Sent")
		self.assertTrue(d[al.O_SENT_ON])
		frappe.db.commit()
		frappe.set_user(w.la_user)
		self.assertEqual([b["batch"] for b in ao.confirm_view()["batches"]], [batch])

	def test_ac_20_deleting_a_draft_touches_nothing_else(self):
		w = self.w
		self.plain(w.pool[0])
		before = self.as_count()
		deleted_before = self.count("Deleted Document", deleted_doctype=DT)
		batch, _r = self.batch_of([row(w.pool[0]), row(w.pool[1])])
		frappe.set_user(w.la_user)
		with self.assertRaises(frappe.PermissionError):
			ao.delete_draft(batch)
		frappe.set_user(w.hr_user)
		self.assertEqual(ao.delete_draft(batch)["deleted"], 2)
		self.assertEqual(self.names(batch), [])
		self.assertEqual(self.as_count(), before)
		self.assertEqual(self.count("Deleted Document", deleted_doctype=DT), deleted_before)          # no copy of a debt balance is kept
		live = self.live([row(w.pool[2])])
		frappe.set_user(w.hr_user)
		with self.assertRaises(frappe.PermissionError):
			ao.delete_draft(live)


class TestConfirmGate(OpeningCase):
	def test_ac_21_the_importer_cannot_confirm(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows, user=w.hrla_user)
		res = self.confirm(batch, self.total(rows), user=w.hrla_user)
		self.assertEqual(res["reason"], "You sent this batch, so you cannot confirm it, and nothing went live. A second person must confirm.")
		self.assertEqual(frappe.db.get_value(DT, self.names(batch)[0], "docstatus"), 0)
		self.assertEqual(self.count("Access Log", method=ao.A_REFUSED), 1)

	def test_ac_22_only_a_loan_approver_of_every_company_confirms(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows)
		for user in (w.acc_user, w.hr_user, w.hu_user, w.e1_user):
			with self.assertRaises(frappe.PermissionError, msg=user):
				self.confirm(batch, self.total(rows), user)
		res = self.confirm(batch, self.total(rows), w.lab_user)                          # Loan Approver of B only
		self.assertFalse(res["ok"])
		self.assertEqual(frappe.db.get_value(DT, self.names(batch)[0], "docstatus"), 0)

	def test_ac_23_a_person_in_the_batch_cannot_confirm_it(self):
		w = self.w
		rows = [row(w.la)]
		batch, _r = self.sent(rows)
		res = self.confirm(batch, self.total(rows), w.la_user)
		self.assertFalse(res["ok"])
		self.assertIn("You are in this batch", res["reason"])

	def test_ac_24_a_wrong_total_says_no_figure_and_no_direction(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows)
		res = self.confirm(batch, self.total(rows) + 1, w.la_user)
		self.assertEqual(res["reason"], "The total you typed does not match this batch, so nothing went live. Add up the old books again, "
		                                "or ask the HR Manager to check the file.")
		self.assertNotRegex(res["reason"], r"\d|more|less|₹")
		self.assertEqual(frappe.db.get_value(DT, self.names(batch)[0], "docstatus"), 0)
		self.assertGreaterEqual(self.count("Access Log", method=ao.A_WRONG), 1)

	def test_ac_25_the_confirm_screen_carries_no_batch_total(self):
		w = self.w
		batch, _r = self.sent([row(w.pool[0], emi=3000, left=4), row(w.pool[1], emi=1000, left=2)])
		frappe.set_user(w.la_user)
		v = ao.confirm_view(batch)
		b = v["batches"][0]
		self.assertEqual((b["count"], b["monthly"], b["first"]), (2, 4000, str(FIRST_DAY)))
		self.assertEqual(sorted(b), ["batch", "count", "counts", "first", "first_label", "in_it", "mine", "monthly",
		                             "plain_count", "sent_by", "sent_on", "state"])      # ALV-657: "counts" is how many rows of each sheet, no amount
		self.assertEqual(len(v["rows"]), 2)
		for r in v["rows"]:
			self.assertEqual(sorted(r), ["id", "kind", "name"])                      # no emi, months, balance or date at all
		self.assertNotIn("14000", json.dumps(v))
		self.assertFalse(any(x in json.dumps(v["rows"]) for x in ("3000", "1000", "emi", "left", "last")))

	def test_ac_26_three_wrong_totals_in_an_hour_lock_the_fourth(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows)
		for _i in range(3):
			self.confirm(batch, 1, w.la_user)
			frappe.db.commit()
		res = self.confirm(batch, self.total(rows), w.la_user)
		self.assertIn("locked for you for an hour", res["reason"])
		self.assertIn("Nothing went live", res["reason"])
		self.assertEqual(frappe.db.get_value(DT, self.names(batch)[0], "docstatus"), 0)

	def test_ac_27_nothing_waiting_shows_an_empty_list(self):
		frappe.set_user(self.w.la_user)
		self.assertEqual(ao.confirm_view()["batches"], [])


class TestGoLive(OpeningCase):
	def test_ac_28_29_every_row_goes_live_with_the_deduction_the_file_describes(self):
		w = self.w
		rows = [row(w.pool[0], "Loan", emi=5500, left=5, paid=5), row(w.pool[1], "Advance", emi=2000, left=3, paid=1)]
		batch = self.live(rows)
		loan, adv = [frappe.get_doc(DT, n) for n in self.names(batch)]
		for d in (loan, adv):
			self.assertEqual((d.docstatus, d.get(al.O_STATE), d.get(al.O_CONF_BY)), (1, "Live", w.la_user))
			self.assertTrue(d.get(al.O_CONF_ON) and d.get(al.DEDUCTION))
			self.assertEqual(flt(d.paid_amount), 0)
		a = frappe.get_doc("Additional Salary", loan.get(al.DEDUCTION))
		self.assertEqual((a.salary_component, a.amount, a.is_recurring, str(a.from_date), str(a.to_date), a.docstatus, a.ref_docname),
		                 ("Loan EMI", 5500, 1, str(FIRST_DAY), str(get_last_day(add_months(FIRST_DAY, 4))), 1, None))
		b = frappe.get_doc("Additional Salary", adv.get(al.DEDUCTION))
		self.assertEqual((b.salary_component, b.amount, b.is_recurring, str(b.to_date), b.ref_docname),
		                 ("Advance Recovery", 2000, 1, str(get_last_day(add_months(FIRST_DAY, 2))), None))
		self.assertEqual(al.loan_amount(w.pool[0], FIRST_DAY, get_last_day(FIRST_DAY)), 5500)
		self.assertEqual(al.loan_amount(w.pool[1], FIRST_DAY, get_last_day(FIRST_DAY)), 2000)

	def test_ac_30_plain_deductions_are_removed_first_and_recorded(self):
		w = self.w
		submitted = self.plain(w.pool[0])
		draft = self.plain(w.pool[1], submit=False)
		batch = self.live([row(w.pool[0]), row(w.pool[1])])
		self.assertEqual(frappe.db.get_value("Additional Salary", submitted.name, "docstatus"), 2)
		self.assertFalse(frappe.db.exists("Additional Salary", draft.name))
		texts = {frappe.db.get_value(DT, n, "employee"): frappe.db.get_value(DT, n, al.O_REMOVED) for n in self.names(batch)}
		self.assertIn(submitted.name, texts[w.pool[0]])
		self.assertTrue(texts[w.pool[0]].endswith("cancelled"))
		self.assertTrue(texts[w.pool[1]].endswith("deleted"))

	def test_ac_31_the_files_monthly_amount_stands_and_nobody_is_told(self):
		w = self.w
		fx.dtc_policy(**{al.P_INTEREST: 12})
		notices, mails = self.count("Notification Log"), self.count("Email Queue")
		batch = self.live([row(w.pool[0], "Loan", emi=2750, left=4, paid=2)])
		d = frappe.get_doc(DT, self.names(batch)[0])
		self.assertEqual((flt(d.get(al.EMI)), d.get(al.DECIDED_BY)), (2750, None))
		self.assertEqual((self.count("Notification Log"), self.count("Email Queue")), (notices, mails))

	def test_ac_32_a_failure_half_way_rolls_everything_back(self):
		w = self.w
		first, middle, last = w.pool[0], w.pool[1], w.pool[2]
		draft = self.plain(last, submit=False)
		rows = [row(first), row(middle), row(last)]
		batch, _r = self.sent(rows)
		as_n = self.as_count()
		real = frappe.delete_doc

		def boom(doctype, name, *a, **kw):
			if doctype == "Additional Salary" and name == draft.name:
				raise frappe.ValidationError("forced failure")
			return real(doctype, name, *a, **kw)

		with patch("alvoraa_portal.advance_opening.frappe.delete_doc", boom):
			res = self.confirm(batch, self.total(rows))
		self.assertFalse(res["ok"])
		self.assertIn(last, res["reason"])
		self.assertEqual(self.count(DT, **{al.O_BATCH: batch, "docstatus": 1}), 0)
		self.assertEqual(self.as_count(), as_n)
		self.assertTrue(frappe.db.exists("Additional Salary", draft.name))
		self.assertEqual(set(frappe.get_all(DT, filters={al.O_BATCH: batch}, pluck=al.O_STATE)), {"Sent"})
		self.assertEqual(self.count("Access Log", method=ao.A_REFUSED), 1)               # the attempt is still on record
		res = self.confirm(batch, self.total(rows))                                         # and it can go through afterwards
		self.assertTrue(res["ok"], res)

	def test_ac_33_a_second_confirm_changes_nothing(self):
		w = self.w
		rows = [row(w.pool[0]), row(w.pool[1])]
		batch, _r = self.sent(rows)
		self.assertTrue(self.confirm(batch, self.total(rows))["ok"])
		frappe.db.commit()
		as_n = self.as_count()
		res = self.confirm(batch, self.total(rows), w.la2_user)
		self.assertFalse(res["ok"])
		self.assertIn("already confirmed", res["reason"])
		self.assertEqual(self.as_count(), as_n)

	def test_ac_34_a_change_between_send_and_confirm_refuses_the_whole_confirm(self):
		w = self.w
		rows = [row(w.pool[0]), row(w.pool[1]), row(w.pool[2])]
		batch, _r = self.sent(rows)
		self.plain(w.pool[0])                                                             # a NEW plain deduction, not on the list
		res = self.confirm(batch, self.total(rows))
		self.assertFalse(res["ok"])
		self.assertIn(w.pool[0], res["reason"])
		frappe.set_user("Administrator")
		for a in frappe.get_all("Additional Salary", {"employee": w.pool[0]}, pluck="name"):
			frappe.db.set_value("Additional Salary", a, "disabled", 1)
		frappe.db.set_value("Employee", w.pool[1], "company", w.b)
		frappe.db.commit()
		res = self.confirm(batch, self.total(rows))
		self.assertFalse(res["ok"])
		self.assertIn(w.pool[1], res["reason"])
		self.assertEqual(self.count(DT, **{al.O_BATCH: batch, "docstatus": 1}), 0)

	def test_ac_35_no_money_moves_against_an_old_loan(self):
		w = self.w
		name = self.names(self.live([row(w.pool[0])]))[0]
		frappe.set_user(w.hr_user)
		with self.assertRaises(frappe.PermissionError):
			al._refuse_if_closed(name, "paid")
		with self.assertRaises(frappe.PermissionError):
			al.get_payment_entry_for_employee(DT, name)
		with self.assertRaises(frappe.PermissionError):
			al.refuse_payment_before_accept(frappe._dict(doctype="Payment Entry", payment_type="Pay",
			                                             references=[{"reference_doctype": DT, "reference_name": name}]))
		with self.assertRaises(frappe.PermissionError):
			al.refuse_payment_before_accept(frappe._dict(doctype="Journal Entry",
			                                             accounts=[{"reference_type": DT, "reference_name": name}]))
		with self.assertRaises(frappe.PermissionError):
			al.create_return_through_additional_salary(json.dumps({"name": name}))
		self.assertEqual(flt(frappe.db.get_value(DT, name, "paid_amount")), 0)

	def test_sec11_a_confirm_leaves_a_version_row_for_every_row_it_makes_live(self):
		w = self.w
		rows = [row(w.pool[0]), row(w.pool[1])]
		batch, _r = self.sent(rows)
		with patch("frappe.in_test", False):                       # Frappe writes no Version row while a test runs (ignore_version)
			self.assertTrue(self.confirm(batch, self.total(rows))["ok"])
		for name in self.names(batch):
			versions = frappe.get_all("Version", filters={"ref_doctype": DT, "docname": name}, fields=["data"])
			self.assertTrue(versions, name)
			self.assertIn(al.O_STATE, json.dumps([v.data for v in versions]))          # who and when is the row's own; what changed is here

	def test_ac_57_58_the_audit_can_be_rebuilt_and_holds_no_person(self):
		w = self.w
		rows = [row(w.pool[0], emi=3100)]
		batch = self.live(rows)
		d = frappe.db.get_value(DT, self.names(batch)[0], ["owner", "creation", al.O_BATCH, al.O_SENT_ON, al.O_CONF_BY, al.O_CONF_ON,
		                                                   al.O_FIRST], as_dict=True)
		self.assertTrue(all(d.values()), d)
		logs = frappe.get_all("Access Log", filters={"export_from": DT}, fields=["method", "reference_document", "filters"])
		self.assertEqual({x.method for x in logs}, {ao.A_CHECK, ao.A_SEND, ao.A_CONFIRM})
		blob = json.dumps(logs)
		for secret in (w.pool[0], "Pia", "3100"):
			self.assertNotIn(secret, blob)
		self.assertIn(str(3100 * 5), json.dumps([x.filters for x in logs if x.method == ao.A_CONFIRM]))     # the batch SUM only


class TestCard(OpeningCase):
	def page_on(self, user, day):
		frappe.set_user(user)
		with patch("alvoraa_portal.advance_loans.nowdate", return_value=str(day)):
			return al.page()

	def test_ac_37_38_the_card_counts_months_paid_before_and_since(self):
		w = self.w
		self.live([row(w.e1, "Loan", emi=5500, left=5, paid=5, started=date(2026, 8, 1), orig=55000)])
		h = self.page_on(w.e1_user, FIRST_DAY)["history"]
		h = [x for x in h if x.get("opening")][0]
		self.assertEqual((h["kind"], h["started"], h["paid_months"], h["owed"], h["months"], h["status"]),
		                 ("Loan", "2026-08-01", 5, 27500, 10, "Repaying"))
		self.assertEqual(h["last_month"], str(get_last_day(add_months(FIRST_DAY, 4))))
		for k in h:
			if k == "slip_confirmed_on":        # slice 176: the date HR confirmed the signed slip is the one allowed key
				continue
			self.assertFalse(any(x in k for x in ("signed", "scan", "batch", "owner", "confirm", "removed", "importer")), k)
		h = [x for x in self.page_on(w.e1_user, add_months(FIRST_DAY, 1))["history"] if x.get("opening")][0]
		self.assertEqual((h["paid_months"], h["owed"]), (6, 22000))
		h = [x for x in self.page_on(w.e1_user, add_months(FIRST_DAY, 5))["history"] if x.get("opening")][0]
		self.assertEqual(h["status"], "Fully paid")

	def test_ac_38_an_old_advance_shows_what_is_owed_too(self):
		w = self.w
		self.live([row(w.e1, "Advance", emi=2000, left=3, paid=1, orig=8000)])
		h = [x for x in self.page_on(w.e1_user, FIRST_DAY)["history"] if x.get("opening")][0]
		self.assertEqual((h["kind"], h["paid_months"], h["months"], h["owed"], h["status"]), ("Advance", 1, 4, 6000, "Repaying"))

	def test_ac_39_a_second_loan_is_refused_with_what_is_still_owed(self):
		w = self.w
		self.live([row(w.e1, "Loan", emi=5500, left=5, paid=5, orig=55000)])
		p = self.page_on(w.e1_user, FIRST_DAY)
		last = getdate(add_months(FIRST_DAY, 4)).strftime("%b %Y")
		self.assertTrue(p["loan_closed"].startswith("Not available: you already have an open loan."))
		self.assertIn("The company allows 1 at a time.", p["loan_closed"])
		self.assertTrue(p["loan_closed"].endswith("You still owe ₹27,500. The last EMI is in {0}.".format(last)))
		frappe.set_user(w.e1_user)
		with patch("alvoraa_portal.advance_loans.nowdate", return_value=str(FIRST_DAY)):
			with self.assertRaises(frappe.ValidationError):
				al.send_request("Loan", "Medical", 3000, 3)

	def test_ac_40_an_advance_while_a_loan_is_open_follows_the_company_setting(self):
		w = self.w
		self.live([row(w.e1, "Loan", emi=5500, left=5, paid=5, orig=55000)])
		p = self.page_on(w.e1_user, FIRST_DAY)
		self.assertTrue(p["advance_closed"].startswith("Not available while you have an open loan."))
		fx.dtc_policy(**{al.P_WHILE_LOAN: 1})
		self.assertIsNone(self.page_on(w.e1_user, FIRST_DAY)["advance_closed"])

	def test_ac_41_an_old_advance_does_not_use_up_this_months_limit(self):
		w = self.w
		# ALV-684: the site clock, as the code uses. The runner is on UTC, so date.today() is a day
		# behind India time from 18:30 to 24:00 UTC, and across a month boundary this row would imply
		# a different month from the one the code reads.
		self.live([row(w.e1, "Advance", emi=2000, left=3, paid=1, orig=8000, started=getdate(nowdate()))])
		self.assertEqual(al.counted_advances(w.e1, nowdate()), [])
		self.assertIsNone(self.page_on(w.e1_user, FIRST_DAY)["advance_closed"])

	def test_ac_43_a_colleague_cannot_read_the_row(self):
		w = self.w
		name = self.names(self.live([row(w.e1)]))[0]
		frappe.set_user(w.e2_user)
		self.assertFalse(aa.advance_has_permission(frappe.get_doc(DT, name)))
		self.assertEqual(frappe.get_list(DT, filters={"name": name}, pluck="name"), [])
		frappe.set_user(w.e1_user)
		self.assertEqual(frappe.get_list(DT, filters={"name": name}, pluck="name"), [name])

	def test_the_employees_own_list_never_returns_a_draft_or_sent_row(self):
		from alvoraa_portal import hr_api

		w = self.w
		batch, _r = self.batch_of([row(w.e1)])
		frappe.set_user(w.e1_user)
		self.assertEqual(hr_api.get_requests_history()["advances"], [])
		frappe.set_user(w.hr_user)
		ao.send_batch(batch)
		frappe.db.commit()
		frappe.set_user(w.e1_user)
		self.assertEqual(hr_api.get_requests_history()["advances"], [])
		self.assertEqual(frappe.get_list(DT, filters={"employee": w.e1}, pluck="name"), [])


class TestOwedList(OpeningCase):
	def test_ac_45_48_names_for_hr_and_a_loan_approver_and_nothing_for_others(self):
		w = self.w
		rows = [row(w.pool[i], emi=1000 + i) for i in range(6)] + [row(w.e1, "Advance", emi=500, left=2, paid=1)]
		self.live(rows)
		frappe.set_user(w.hr_user)
		v = ao.owed_today()
		self.assertEqual((v["view"], v["count"], len(v["rows"])), ("names", 7, 7))
		self.assertEqual([r["name"] for r in v["rows"]], sorted(r["name"] for r in v["rows"]))
		self.assertTrue(all(r["opening"] for r in v["rows"]))
		self.assertEqual(v["owed"], sum(r[4] * r[6] for r in rows))
		frappe.set_user(w.lab_user)
		self.assertEqual(ao.owed_today()["count"], 0)                                      # the other company's approver sees none of A
		frappe.set_user(w.la_user)
		self.assertEqual(ao.owed_today()["count"], 7)
		for user in (w.mgr_user, w.hu_user, w.acc_user, w.e1_user, "Guest"):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError, msg=user):
				ao.owed_today()

	def test_ac_45_pages_are_fifteen_and_a_leaver_still_shows_with_a_grey_flag(self):
		w = self.w
		self.live([row(w.pool[0]), row(w.pool[1])])
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", w.pool[1], {"status": "Left", "relieving_date": nowdate()})
		frappe.db.commit()
		frappe.set_user(w.hr_user)
		v = ao.owed_today()
		self.assertEqual(v["per_page"], 15)
		self.assertEqual(sorted(r["left"] for r in v["rows"]), [False, True])

	def test_m1_a_leaver_is_not_counted_as_paying_after_the_relieving_month(self):
		"""Five months left at 5,500 from month 1; relieved on the 15th of month 2; checked on the 10th of month 4.
		Months 1 and 2 were deducted (a slip is made for the relieving month). Month 3 was not: 3 months, 16,500 owed.
		A person still working has 3 months over by then, so owes 2 months (11,000)."""
		w = self.w
		self.live([row(w.pool[0], emi=5500, left=5, paid=5), row(w.pool[1], emi=5500, left=5, paid=5)])
		relieved, today = add_months(FIRST_DAY, 1).replace(day=15), add_months(FIRST_DAY, 3).replace(day=10)
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", w.pool[0], {"status": "Left", "relieving_date": relieved})
		frappe.db.commit()
		frappe.set_user(w.hr_user)
		with patch("alvoraa_portal.advance_opening.nowdate", return_value=str(today)):
			v = ao.owed_today()
		owed = {r["id"]: r["owed"] for r in v["rows"]}
		self.assertEqual(owed[w.pool[0]], 16500)
		self.assertEqual(owed[w.pool[1]], 11000)

	def test_m1_a_095_loan_of_a_leaver_counts_months_only_up_to_the_relieving_date(self):
		"""Round 3, item 2. The same Ravi case as above, for a plain 095 loan: 5 EMIs of 5,500 from month 1; relieved on the
		15th of month 2; checked on the 10th of month 4. Months 1 and 2 were deducted, month 3 was not: 3 months owed."""
		first = FIRST_DAY
		today = add_months(first, 3).replace(day=10)
		loan = frappe._dict(name="X", docstatus=1, relieved=add_months(first, 1).replace(day=15))
		loan.update({al.MONTHS: 5, al.EMI: 5500, al.DEDUCTION: "D", al.OPENING: 0})
		d = {"D": frappe._dict(docstatus=1, from_date=first, to_date=get_last_day(add_months(first, 4)))}
		self.assertEqual(al._loan_row(loan, d, today)["owed"], 16500)
		loan.relieved = None                                                    # still working: 3 months over, 2 owed
		self.assertEqual(al._loan_row(loan, d, today)["owed"], 11000)

	def test_m1_a_leaver_who_still_owes_stays_on_the_owed_list_after_the_end_month(self):
		"""Round 3, item 3. Two months at 5,500 from month 1; relieved on the 15th of month 1; checked in month 4, after
		the deduction ended. The leaver owes month 2 and stays on the list. A person still working, finished, is gone."""
		w = self.w
		self.live([row(w.pool[0], emi=5500, left=2, paid=5), row(w.pool[1], emi=5500, left=2, paid=5)])
		relieved, today = FIRST_DAY.replace(day=15), add_months(FIRST_DAY, 3).replace(day=10)
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", w.pool[0], {"status": "Left", "relieving_date": relieved})
		frappe.db.commit()
		frappe.set_user(w.hr_user)
		with patch("alvoraa_portal.advance_opening.nowdate", return_value=str(today)):
			v = ao.owed_today(page=0)
			ids = {r["id"]: r["owed"] for r in v["rows"]}
		self.assertEqual(ids.get(w.pool[0]), 5500)
		self.assertNotIn(w.pool[1], ids)

	def test_ac_47_the_ceo_sees_totals_with_small_groups_joined(self):
		w = self.w
		frappe.db.set_single_value("Alvoraa Leader View Settings", "min_group_size", 3)
		frappe.db.commit()
		self.live([row(w.pool[0]), row(w.pool[1]), row(w.pool[2]), row(w.pool[3], "Advance", emi=700, left=2, paid=1)])
		frappe.set_user(w.sm_user)
		v = ao.owed_today()
		self.assertEqual(v["view"], "totals")
		self.assertNotIn("rows", v)
		self.assertTrue(all(g["people"] >= 3 for g in v["groups"]))
		self.assertEqual(v["owed"], 3 * 2000 * 5 + 700 * 2)
		self.assertTrue(any(g["together"] for g in v["groups"]))                           # the one advance is never alone
		blob = json.dumps(v)
		for name in ("Pia", "Qadir", w.pool[0]):
			self.assertNotIn(name, blob)


class TestTheDoors(OpeningCase):
	"""The 095 code taught about the marker: each special case has a test that names it, so a bad merge that drops one fails."""

	def test_ac_53_the_marker_cannot_be_forged_by_anyone(self):
		w = self.w
		fx.policy(w.a)                                                                      # no policy: the old hole
		for user in (w.e1_user, w.hr_user, w.la_user):
			frappe.set_user(user)
			for extra in ({al.OPENING: 1}, {al.OPENING: 1, al.KIND: "Loan"}, {al.OPENING: 1, al.O_STATE: "Live"}):
				doc = frappe.get_doc({"doctype": DT, "employee": w.e1 if user == w.e1_user else w.pool[0], "company": w.a,
				                      "posting_date": nowdate(), "purpose": "x", "advance_amount": 100, **extra})
				with self.assertRaises((frappe.PermissionError, frappe.ValidationError), msg=(user, extra)):
					doc.insert()
		frappe.set_user("Administrator")
		self.assertEqual(self.opening_count(), 0)

	def test_ac_54_56_a_live_row_cannot_be_edited_or_deleted(self):
		w = self.w
		name = self.names(self.live([row(w.pool[0])]))[0]
		for user in (w.hr_user, w.la_user):
			frappe.set_user(user)
			for field, value in ((al.EMI, 1), (al.MONTHS, 2), (al.KIND, "Advance"), ("advance_amount", 5)):
				doc = frappe.get_doc(DT, name)
				doc.set(field, value)
				with self.assertRaises((frappe.ValidationError, frappe.PermissionError), msg=(user, field)):
					doc.save()
		frappe.set_user("Administrator")          # even the all-powerful user cannot edit a live row
		for field, value in ((al.EMI, 1), (al.MONTHS, 2), ("advance_amount", 5)):
			doc = frappe.get_doc(DT, name)
			doc.set(field, value)
			with self.assertRaises(frappe.ValidationError, msg=("Administrator", field)):
				doc.save()
		frappe.set_user(w.hr_user)
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc(DT, name)
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			frappe.delete_doc(DT, name, ignore_permissions=True)

	def test_a_loan_approver_cannot_decline_a_sent_batch_row_or_the_employee_answer_it(self):
		w = self.w
		batch, _r = self.sent([row(w.pool[0])])
		frappe.set_user(w.la_user)
		with self.assertRaises(frappe.PermissionError):
			al.decline_request(self.names(batch)[0], "no")
		live = self.names(self.live([row(w.e1)]))[0]
		frappe.set_user(w.e1_user)
		for fn in (lambda: al.accept_request(live), lambda: al.mark_not_accepted_by_employee(live, "no")):
			with self.assertRaises(frappe.PermissionError):
				fn()
		frappe.set_user(w.hr_user)
		with self.assertRaises(frappe.PermissionError):
			al.create_deduction(live)

	def test_the_nightly_lapse_job_never_closes_an_old_row(self):
		w = self.w
		name = self.names(self.live([row(w.pool[0])]))[0]
		frappe.set_user("Administrator")
		frappe.db.set_value(DT, name, al.DEDUCTION, None)                                     # what release_deduction leaves behind
		frappe.db.commit()
		al.lapse_unanswered()
		self.assertEqual(cint(frappe.db.get_value(DT, name, al.NA)), 0)

	def test_a_request_the_employee_sends_still_works_and_is_untouched(self):
		w = self.w
		frappe.set_user(w.e1_user)
		out = al.send_request("Advance", "Medical", 3000)
		d = frappe.get_doc(DT, out["name"])
		self.assertEqual((cint(d.get(al.OPENING)), d.get(al.O_STATE) or ""), (0, ""))
		self.assertNotIn("opening", [k for h in al.page()["history"] for k in h])


class TestPlainMessages(OpeningCase):
	"""The user's rule of 11 Dec 2026: every refusal and every log line says what happened and what to do next."""

	def name_of(self, emp):
		return frappe.db.get_value("Employee", emp, "employee_name")

	def test_a_refused_row_names_the_row_the_person_the_values_and_the_fix(self):
		p = self.w.pool[0]
		res = self.upload([row(p, emi=2000, left=2, bal=24000)])
		msg = next(r["message"] for r in res["rows"] if r["n"] == 2)
		self.assertEqual(msg, "Loans and advances · Row 2 · {0} · device none: 2 months × ₹2,000 = ₹4,000, but the balance says ₹24,000. "
		                      "Correct the balance or the months left, then upload again.".format(self.name_of(p)))
		bad = self.upload([row(p, emi=-500, bal=-2500, orig=10000)])
		self.assertIn('but the file has "-500"', bad["rows"][0]["message"])
		self.assertIn("then upload again", bad["rows"][0]["message"])
		self.assertTrue(bad["rows"][0]["message"].startswith("Loans and advances · Row 2 · {0} · device none: ".format(self.name_of(p))))

	def test_a_person_outside_the_callers_companies_is_not_named(self):
		res = self.upload([row(self.w.lab)])
		msg = res["rows"][0]["message"]
		self.assertIn("not found in the companies you manage", msg)
		self.assertTrue(msg.startswith("Loans and advances · Row 2 · "), msg)

	def test_a_running_loan_is_named_with_its_date_and_what_is_still_to_pay(self):
		p = self.w.pool[0]
		self.live([row(p, emi=2000, left=5, paid=5)])
		res = self.upload([row(p)])
		msg = res["rows"][0]["message"]
		live = self.names(frappe.db.get_value(DT, {"employee": p, al.OPENING: 1}, al.O_BATCH))[0]
		self.assertIn("{0} already has an open loan in Alvora ({1}, brought in on {2}, ₹10,000 still to pay). One open loan at a time."
		              .format(self.name_of(p), live, getdate(nowdate()).strftime("%-d %b %Y")), msg)
		self.assertIn("then upload again", msg)

	def test_a_plain_deduction_to_remove_is_named_on_the_preview(self):
		p = self.w.pool[0]
		plain = self.plain(p)
		line = self.upload([row(p)])["rows"][0]["plain"][0]
		self.assertTrue(line.startswith("Will remove: Additional Salary {0}, Loan EMI ₹5,500 a month for {1}, ".format(plain.name, self.name_of(p))), line)

	def test_the_batch_history_tells_each_step_in_plain_words_and_never_the_total(self):
		w = self.w
		rows = [row(w.pool[0], emi=3100), row(w.pool[1], emi=3100)]
		self.plain(w.pool[0])
		res = self.upload(rows)
		self.assertIn("uploaded the file. 2 rows checked, 2 accepted, 0 refused.", res["log"][0])
		self.assertIn(frappe.db.get_value("User", w.hr_user, "full_name"), res["log"][0])
		batch = res["batch"]
		frappe.db.commit()
		frappe.set_user(w.hr_user)
		self.assertIn("sent the batch (2 rows) to a second person", ao.send_batch(batch)["log"][-1])
		frappe.db.commit()
		wrong = self.confirm(batch, 1)
		self.assertIn("typed a total that did not match. Nothing went live.", wrong["log"][-1])
		frappe.db.commit()
		ok = self.confirm(batch, self.total(rows))
		last = ok["log"][-1]
		self.assertIn("confirmed the batch. 2 rows went live, 1 plain deductions were removed, the first deduction month is {0}."
		              .format(FIRST_DAY.strftime("%b %Y")), last)
		blob = " ".join(ok["log"])
		self.assertNotIn(str(self.total(rows)), blob)
		self.assertNotIn("31,000", blob)
		for emp in (w.pool[0], w.pool[1], "Pia", "Qadir"):
			self.assertNotIn(emp, blob)

	def test_a_refused_check_says_nothing_was_saved(self):
		res = self.upload([row(self.w.pool[0], left=2, bal=24000)])
		self.assertIn("1 rows checked, 0 accepted, 1 refused. Nothing was saved", res["log"][0])

	def test_a_failed_confirm_says_nothing_went_live_and_why(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows)
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", w.pool[0], "company", w.b)
		frappe.db.commit()
		res = self.confirm(batch, self.total(rows))
		self.assertFalse(res["ok"])
		self.assertIn("Nothing went live", res["reason"])
		self.assertIn(self.name_of(w.pool[0]), res["reason"])
		self.assertIn("Nothing went live", res["log"][-1])

	def test_m4_a_failed_confirm_shows_a_plain_sentence_and_logs_the_technical_error_only_on_the_server(self):
		w = self.w
		rows = [row(w.pool[0])]
		draft = self.plain(w.pool[0], submit=False)
		batch, _r = self.sent(rows)
		real = frappe.delete_doc

		def boom(doctype, name, *a, **kw):
			if doctype == "Additional Salary" and name == draft.name:
				raise frappe.ValidationError("internal detail tabEmployee Advance deadlock xyz")
			return real(doctype, name, *a, **kw)

		with patch("alvoraa_portal.advance_opening.frappe.delete_doc", boom):
			res = self.confirm(batch, self.total(rows))
		self.assertFalse(res["ok"])
		self.assertIn("Nothing went live. Something went wrong while saving; no row was changed. "
		              "Try again, or tell the Alvora team with batch " + batch + ".", res["reason"])
		self.assertNotIn("xyz", json.dumps(res))
		self.assertTrue(frappe.get_all("Error Log", filters={"method": "Old loans: confirm failed", "error": ["like", "%xyz%"]}))

	def test_the_audit_rows_hold_fixed_words_and_counts_never_a_person(self):
		w = self.w
		rows = [row(w.pool[0])]
		batch, _r = self.sent(rows, user=w.hrla_user)
		self.confirm(batch, self.total(rows), user=w.hrla_user)                  # refused: the importer
		frappe.db.commit()
		logs = frappe.get_all("Access Log", filters={"export_from": DT, "method": ao.A_REFUSED}, fields=["filters"])
		self.assertEqual(len(logs), 1)
		self.assertEqual(json.loads(logs[0].filters)["why"], "importer")
		self.assertNotIn(w.pool[0], logs[0].filters)
		self.assertIn("tried to confirm it", ao._batch_log(batch)[-1])
