"""Slice 176: an old loan or advance whose signed sheet is not held goes live ON HOLD (nothing deducted) and starts only
when HR confirms a signed acknowledgment slip, with a private scan only HR of that company can open.

In process, as each person (frappe.set_user). Made-up people only. The scan travels as the real thing: bytes in
`frappe.request.files`. Every test that guards money, a file or a permission was written to fail with its guard
removed; the break-tests are listed in docs/slices/176-loan-counsel-gates/04-test-evidence.md.
"""

import io
import json
import os
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.utils import add_months, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal import hr_api
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_opening_174 import DT, FIRST_DAY, OpeningCase, row
from alvoraa_portal.tests.test_loan_gates_176 import _SecurityLog

def _made_up_pdf():
	"""A real, tiny PDF: Frappe opens a PDF to look for scripts, so a few made-up bytes would not do."""
	from pypdf import PdfWriter

	buf = io.BytesIO()
	writer = PdfWriter()
	writer.add_blank_page(width=100, height=100)
	writer.write(buf)
	return buf.getvalue()


def _made_up_png():
	from PIL import Image

	buf = io.BytesIO()
	Image.new("RGB", (8, 8), "white").save(buf, "PNG")
	return buf.getvalue()


PDF, PNG = _made_up_pdf(), _made_up_png()


class HoldCase(OpeningCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# The shared world has no `hrb_user` (it reads as None, which `release(user=None)` turns into HR of company A, and
		# `set_user(None)` into Guest). Build the real HR Manager of the other company, so "HR of another company" is tested.
		cls.w.hrb, cls.w.hrb_user = fx.person("Zubin", cls.w.b, "hrb", ("Employee", "HR Manager"))
		fx.pay(cls.w.hrb, cls.w.b)
		frappe.db.commit()

	def held(self, emp=None, kind="Loan", signed="No", rows=None):
		"""One old loan live ON HOLD (or deducted when signed Yes). Returns (request name, batch)."""
		emp = emp or self.w.e1
		batch = self.live(rows or [row(emp, kind=kind, emi=3000, left=6, paid=2, signed=signed)])
		return frappe.db.get_value(DT, {al.O_BATCH: batch, "employee": emp}, "name"), batch

	def scan(self, content=PDF, name="slip.pdf"):
		frappe.local.request = SimpleNamespace(host="localhost", scheme="http", headers={}, files={"file": SimpleNamespace(stream=io.BytesIO(content), filename=name)})

	def release(self, name, user=None, signed_on="today", how="Signature", witness=None, content=PDF):
		frappe.set_user(user or self.w.hr_user)
		self.scan(content)
		try:
			return al.release_hold(name, signed_on=nowdate() if signed_on == "today" else signed_on, how=how, witness=witness)
		finally:
			frappe.local.request = None

	def refuses(self, fn, text=None, exc=frappe.ValidationError):
		with self.assertRaises(exc) as cm:
			fn()
		if text:
			self.assertIn(text, str(cm.exception))
		return str(cm.exception)

	def deductions(self, emp=None):
		return frappe.get_all("Additional Salary", filters={"employee": emp or self.w.e1, "docstatus": 1,
		                      "salary_component": ["in", list(al.COMPONENTS)]},
		                      fields=["name", "amount", "from_date", "to_date", "salary_component", "is_recurring"])

	def n_files(self):
		return frappe.db.count("File"), len(os.listdir(frappe.get_site_path("private", "files")))

	def jan(self):
		return add_months(get_first_day(nowdate()), 1)

	def stored(self, name, *fields):
		out = frappe.db.get_value(DT, name, list(fields), as_dict=True)
		return out[fields[0]] if len(fields) == 1 else out


class TestOnHold(HoldCase):
	def test_ac37_ac38_a_no_row_goes_live_with_no_deduction_and_a_yes_row_is_deducted(self):
		w = self.w
		batch = self.live([row(w.e1, signed="No", emi=3000, left=6), row(w.e2, signed="Yes", emi=2000, left=5)])
		no, yes = (frappe.db.get_value(DT, {al.O_BATCH: batch, "employee": e}, "name") for e in (w.e1, w.e2))
		st = frappe.db.get_value(DT, no, ["docstatus", al.O_STATE, al.DEDUCTION, al.O_SIGNED], as_dict=True)
		self.assertEqual((st.docstatus, st[al.O_STATE], st[al.DEDUCTION], st[al.O_SIGNED]), (1, "Live", None, 0))
		self.assertEqual(self.deductions(w.e1), [])
		self.assertEqual(al.loan_amount(w.e1, self.jan(), get_last_day(self.jan())), 0)
		self.assertTrue(self.stored(yes, al.DEDUCTION))
		self.assertEqual(len(self.deductions(w.e2)), 1)
		self.assertTrue(al.is_on_hold(frappe.get_doc(DT, no)))
		self.assertFalse(al.is_on_hold(frappe.get_doc(DT, yes)))

	def test_q_h_an_old_advance_with_no_signed_sheet_is_held_too(self):
		name, _b = self.held(kind="Advance")
		self.assertEqual((self.stored(name, al.DEDUCTION), self.deductions()), (None, []))

	def test_ac39_a_plain_loan_emi_for_a_held_person_is_still_removed_at_confirm(self):
		plain = self.plain(self.w.e1)
		name, _b = self.held()
		self.assertNotEqual(frappe.db.get_value("Additional Salary", plain.name, "docstatus"), 1)
		self.assertIn(plain.name, self.stored(name, al.O_REMOVED))

	def test_ac40_the_change_screens_refuse_a_held_row(self):
		name, _b = self.held()
		from alvoraa_portal import advance_change

		frappe.set_user(self.w.hr_user)
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			advance_change.preview(DT, name, months=3)

	def test_ac97_the_owed_list_still_counts_a_held_loan_and_marks_it(self):
		name, _b = self.held()
		frappe.set_user(self.w.hr_user)
		out = ao.owed_today(company=self.w.a)
		mine = [r for r in out["rows"] if r["record"] == name]
		self.assertEqual(len(mine), 1)
		self.assertEqual((mine[0]["owed"], mine[0]["on_hold"], mine[0]["last"]), (3000 * 6, True, None))
		self.assertGreaterEqual(out["owed"], 18000)
		frappe.set_user("Administrator")
		self.assertGreaterEqual(sum(g["owed"] for g in ao._totals_view()["groups"]), 0)

	def test_ac96_the_import_preview_says_which_rows_will_be_on_hold(self):
		w = self.w
		res = self.upload([row(w.pool[0], signed="No"), row(w.pool[1], signed="Yes")])
		self.assertEqual(res["on_hold"], 1)
		self.assertEqual(sorted(r["after"] for r in res["rows"] if r.get("after")), ["Deducted", "On hold"])

	def test_ac80_the_borrower_sees_on_hold_and_never_the_proof(self):
		name, _b = self.held()
		frappe.set_user(self.w.e1_user)
		(r,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual((r["status"], r["on_hold"], r["payout_state"], r["slip_confirmed_on"]), ("On hold", True, "none", None))
		self.assertEqual(r["owed"], 18000)


class TestConfirmSignedSlip(HoldCase):
	def test_ac44_one_save_stores_the_scan_the_facts_and_the_deduction(self):
		name, _b = self.held()
		before = self.n_files()
		out = self.release(name, witness=None)
		(d,) = self.deductions()
		self.assertEqual((d.amount, d.salary_component, d.is_recurring), (3000, "Loan EMI", 1))
		self.assertEqual((getdate(d.from_date), getdate(d.to_date)), (self.jan(), get_last_day(add_months(self.jan(), 5))))
		self.assertEqual(out["first_month"], str(self.jan()))
		st = self.stored(name, al.SLIP_ON, al.SLIP_HOW, al.SLIP_CONF_ON, al.SLIP_FILE, al.DEDUCTION, al.O_SIGNED)
		self.assertEqual((str(st[al.SLIP_ON]), st[al.SLIP_HOW], str(st[al.SLIP_CONF_ON]), st[al.DEDUCTION], st[al.O_SIGNED]),
		                 (nowdate(), "Signature", nowdate(), d.name, 0))
		self.assertEqual(self.n_files()[0], before[0] + 1)
		self.assertFalse(al.is_on_hold(frappe.get_doc(DT, name)))
		comment = " ".join(frappe.get_all("Comment", filters={"reference_doctype": DT, "reference_name": name}, pluck="content"))
		self.assertIn("HR confirmed the signed slip", comment)

	def test_ac45_a_thumbprint_keeps_the_witness(self):
		name, _b = self.held()
		self.release(name, how="Thumbprint", witness="Rekha Devi")
		self.assertEqual(self.stored(name, al.SLIP_WITNESS), "Rekha Devi")

	def test_ac46_ac53_each_bad_input_is_refused_before_anything_is_written(self):
		name, _b = self.held()
		modified, files = self.stored(name, "modified"), self.n_files()
		tomorrow = str(getdate(nowdate()) + timedelta(days=1))
		cases = [
			(dict(signed_on=""), "Enter the date"),
			(dict(signed_on=tomorrow), "cannot be in the future"),
			(dict(signed_on=str(getdate(nowdate()) - timedelta(days=3))), "when the balance was confirmed in Alvora"),
			(dict(how=""), "Choose how"),
			(dict(how="Thumbprint", witness=""), "needs a witness"),
			(dict(witness="W" * 141), "at most 140 characters"),
			(dict(content=b""), "must be a PDF, JPG or PNG"),
			(dict(content=b"<html>not a pdf</html>"), "must be a PDF, JPG or PNG"),
			(dict(content=b"%PDF-1.4 but not a pdf at all"), "could not be read"),
		]
		for kw, text in cases:
			kw = {"signed_on": nowdate(), "how": "Signature", "witness": None, "content": PDF, **kw}
			msg = self.refuses(lambda kw=kw: self.release(name, **kw), text)
			if text in ("Attach a scan", "must be a PDF, JPG or PNG", "could not be read"):
				self.assertIn("The loan is still on hold.", msg)
			self.assertEqual((self.deductions(), self.stored(name, "modified"), self.stored(name, al.SLIP_FILE), self.n_files()),
			                 ([], modified, None, files), text)

	def test_ac57_a_scan_over_the_limit_is_refused_and_a_png_is_accepted(self):
		name, _b = self.held()
		with patch.object(al, "SCAN_MAX", len(PDF) - 1):
			self.refuses(lambda: self.release(name, content=PDF), "larger than")
		self.assertEqual(self.deductions(), [])
		with patch("frappe.utils.file_manager.get_max_file_size", return_value=len(PNG) - 1):      # the site's own limit is lower (OPS-11)
			self.refuses(lambda: self.release(name, content=PNG), "larger than 0.0 MB")
		self.release(name, content=PNG)
		self.assertEqual(len(self.deductions()), 1)

	def test_ac47_ac51_a_second_release_and_a_yes_row_are_refused(self):
		name, _b = self.held()
		self.release(name)
		self.refuses(lambda: self.release(name), "This loan is not on hold")
		self.assertEqual(len(self.deductions()), 1)
		yes, _b2 = self.held(emp=self.w.e2, signed="Yes")
		self.refuses(lambda: self.release(yes), "This loan is not on hold")

	def test_ac49_ac105_only_hr_of_the_company_who_is_not_the_borrower_may_release(self):
		name, _b = self.held()
		self.assertTrue(self.w.hrb_user)
		modified, files = self.stored(name, "modified"), self.n_files()
		with _SecurityLog() as log:
			# HR of another company (hrb) AND a Loan Approver of another company (lab) are both refused
			for user in (self.w.hrb_user, self.w.lab_user, self.w.la_user, self.w.sm_user, self.w.e1_user,
			             self.w.e2_user, "Guest"):
				self.refuses(lambda user=user: self.release(name, user=user), exc=frappe.PermissionError)
		self.assertTrue(log.lines)
		self.assertEqual((self.deductions(), self.stored(name, "modified"), self.n_files()), ([], modified, files))

	def test_ac49b_the_borrower_who_is_also_hr_cannot_release_their_own_loan(self):
		name, _b = self.held(emp=self.w.hr2)
		self.refuses(lambda: self.release(name, user=self.w.hr2_user), "your own request", frappe.PermissionError)
		self.assertEqual(self.deductions(self.w.hr2), [])

	def test_ac50_a_closed_month_moves_the_start_on(self):
		name, _b = self.held()
		self.slip(self.w.e1, self.jan(), get_last_day(self.jan()), name="T174-9")
		out = self.release(name)
		self.assertEqual(out["first_month"], str(add_months(self.jan(), 1)))

	def test_ac52_a_held_row_whose_deduction_was_cancelled_by_hand_is_held_again(self):
		"""A row that went live with a deduction and no slip (the unlawful legacy state) reads as on hold once HR cancels it."""
		name, _b = self.held(signed="Yes")
		self.assertFalse(al.is_on_hold(frappe.get_doc(DT, name)))
		frappe.db.set_value(DT, name, al.O_SIGNED, 0, update_modified=False)
		deduction = self.stored(name, al.DEDUCTION)
		frappe.set_user("Administrator")
		frappe.get_doc("Additional Salary", deduction).cancel()
		self.assertTrue(al.is_on_hold(frappe.get_doc(DT, name)))
		self.release(name)
		self.assertEqual(len(self.deductions()), 1)

	def test_ac100_a_leaver_cannot_be_released(self):
		name, _b = self.held()
		frappe.db.set_value("Employee", self.w.e1, "status", "Left")
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, "status", "Active")
		files = self.n_files()
		msg = self.refuses(lambda: self.release(name), "no longer active")
		self.assertIn("Full and Final settlement", msg)
		self.assertEqual((self.deductions(), self.n_files()), ([], files))

	def test_q_g_a_deduction_hr_made_by_hand_for_the_same_month_stops_the_release_and_leaves_no_file(self):
		"""BREAK-TEST (Q-G): remove the overlap check in `_start_deduction` and this releases a second deduction."""
		name, _b = self.held()
		hand = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e1, "company": self.w.a,
		                       "salary_component": "Loan EMI", "amount": 1000, "is_recurring": 1, "from_date": self.jan(),
		                       "to_date": get_last_day(add_months(self.jan(), 2)), "overwrite_salary_structure_amount": 0})
		hand.insert(ignore_permissions=True)
		hand.submit()
		frappe.db.commit()
		files = self.n_files()
		self.refuses(lambda: self.release(name), "A second one would take the money twice")
		self.assertEqual(self.n_files(), files, "the refused release left no File row and no file on disk")
		self.assertEqual(self.stored(name, al.DEDUCTION), None)
		self.assertTrue(al.is_on_hold(frappe.get_doc(DT, name)))

	def test_q_g_a_one_off_deduction_by_hand_in_the_same_month_stops_the_release_too(self):
		"""Round 3: a one-off (not recurring) by-hand deduction counts the same as a recurring one.
		BREAK-TEST: drop the `elif r.payroll_date` branch in `_manual_overlap` and this releases a second deduction."""
		name, _b = self.held()
		hand = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e1, "company": self.w.a,
		                       "salary_component": "Loan EMI", "amount": 1000, "is_recurring": 0, "payroll_date": self.jan(),
		                       "overwrite_salary_structure_amount": 0})
		hand.insert(ignore_permissions=True)
		hand.submit()
		frappe.db.commit()
		files = self.n_files()
		self.refuses(lambda: self.release(name), "A second one would take the money twice")
		self.assertEqual(self.n_files(), files)
		self.assertEqual(self.stored(name, al.DEDUCTION), None)

	def test_q_g_a_deduction_alvora_made_for_another_request_does_not_stop_the_release(self):
		"""Review M1: Q-G refuses only a deduction made by hand. An old advance on hold plus a NEW Alvora loan in the same
		month: the slip confirms and both deductions run. BREAK-TEST: make `_manual_overlap` count every row and this fails."""
		w = self.w
		fx.pay(w.e1, fx.COMPANY_A, 20000)
		name, _b = self.held(kind="Advance")
		frappe.set_user(w.e1_user)
		loan = al.send_request("Loan", "Medical", 30000, 6)["name"]
		frappe.set_user(w.la_user)
		doc = frappe.get_doc(DT, loan)
		doc.save()
		doc.submit()
		frappe.set_user(w.e1_user)
		al.accept_request(loan)
		frappe.set_user(w.hr_user)
		if al.policy(fx.COMPANY_A).get(al.P_DOCS):
			al.set_documents(loan, received=1)
		al.record_payment(loan, paid_on=nowdate(), paid_by="Bank transfer", bank_ref="ICIC0098761")
		self.assertEqual([d.salary_component for d in self.deductions()], ["Loan EMI"])
		out = self.release(name)
		self.assertTrue(out["deduction"])
		self.assertEqual(sorted(d.salary_component for d in self.deductions()), ["Advance Recovery", "Loan EMI"])

	def test_the_months_agree_on_the_slip_the_deduction_and_the_card(self):
		"""Found on screen 13 Dec: the slip said x 6, the Desk bar and the card said 8 (the plan, 6 left + 2 paid). Months left
		is `alvoraa_open_left`. BREAK-TEST: let the deduction use paid + left and this fails."""
		import re

		name, _b = self.held()          # row(): emi 3000, 6 months left, 2 already paid
		self.assertEqual((self.stored(name, al.O_LEFT), self.stored(name, al.O_PAID)), (6, 2))
		html = frappe.render_template(frappe.get_doc("Print Format", "Loan acknowledgment slip").html,
		                              {"doc": frappe.get_doc(DT, name), "frappe": frappe})
		self.assertTrue(re.search(r"\u00d7\s*6\b|&times;\s*6\b|x\s*6\b", html), "the slip shows 6 instalments")
		self.release(name)
		(row,) = self.deductions()
		span = (getdate(row.to_date).year - getdate(row.from_date).year) * 12 + getdate(row.to_date).month - getdate(row.from_date).month + 1
		self.assertEqual(span, 6, "the deduction runs the months LEFT")
		frappe.set_user(self.w.e1_user)
		(card,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual(card["months"] - card["paid_before"], 6, "the card's months minus the months paid before is the months left")

	def test_ac20_a_failure_after_the_file_is_written_leaves_no_file_row_and_no_file_on_disk(self):
		name, _b = self.held()
		files = self.n_files()
		unique = PDF + b"\n%" + os.urandom(8).hex().encode()       # bytes no earlier test stored, so a real file is written
		with patch.object(al, "_write", side_effect=RuntimeError("forced")):
			with self.assertRaises(RuntimeError):
				self.release(name, content=unique)
		self.assertEqual(self.n_files(), files)
		self.assertEqual(self.deductions(), [])

	def test_ac55_no_other_door_writes_the_slip_fields(self):
		name, _b = self.held()
		for user in (self.w.hr_user, self.w.la_user, self.w.sm_user):
			frappe.set_user(user)
			doc = frappe.get_doc(DT, name)
			doc.set(al.SLIP_ON, nowdate())
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
				doc.save()
		self.assertEqual(self.stored(name, al.SLIP_ON), None)


class TestTheScan(HoldCase):
	def released(self):
		name, _b = self.held()
		self.release(name)
		return name, self.stored(name, al.SLIP_FILE)

	def test_ac56_ac58_ac65_the_scan_is_private_unattached_owned_by_administrator_with_a_random_name(self):
		name, file = self.released()
		f = frappe.db.get_value("File", file, ["is_private", "attached_to_doctype", "attached_to_name", "owner", "file_name", "file_url"],
		                        as_dict=True)
		self.assertEqual((f.is_private, f.attached_to_doctype, f.attached_to_name, f.owner), (1, None, None, "Administrator"))
		for text in ("Ramesh", "Harpal", self.w.e1, name):
			self.assertNotIn(text, f.file_name + f.file_url)
		self.assertEqual(frappe.db.count("File", {"attached_to_name": name}), 0)

	def test_ac59_ac62_nobody_but_administrator_can_read_the_file_directly(self):
		_name, file = self.released()
		doc = frappe.get_doc("File", file)
		for user in (self.w.e1_user, self.w.la_user, self.w.lab_user, self.w.mgr_user, self.w.sm_user, self.w.hr_user,
		             self.w.hr2_user, "Guest"):
			self.assertFalse(frappe.has_permission("File", "read", doc=doc, user=user), user)
		self.assertTrue(frappe.has_permission("File", "read", doc=doc, user="Administrator"))
		frappe.set_user(self.w.e1_user)
		self.assertNotIn(file, frappe.get_list("File", pluck="name", limit_page_length=0))

	def test_ac60_ac61_hr_of_the_company_opens_it_through_the_reader_and_nobody_else_does(self):
		name, file = self.released()
		frappe.set_user(self.w.hr2_user)
		logs = frappe.db.count("Access Log", {"reference_document": file})
		al.open_slip_scan(name)
		self.assertEqual(frappe.response["filecontent"], PDF)
		self.assertEqual(frappe.db.count("Access Log", {"reference_document": file}), logs + 1)
		headers = getattr(frappe.local, "response_headers", None)
		if headers is not None:
			self.assertEqual(headers.get("Cache-Control"), "no-store")
		with _SecurityLog() as log:
			for user in (self.w.e1_user, self.w.la_user, self.w.lab_user, self.w.hrb_user, self.w.sm_user, self.w.e2_user, "Guest"):
				frappe.set_user(user)
				self.refuses(lambda: al.open_slip_scan(name), exc=(frappe.PermissionError, frappe.ValidationError))
		self.assertTrue(log.lines)
		frappe.set_user(self.w.e1_user)
		self.assertEqual(frappe.db.count("Access Log", {"reference_document": file}), logs + 1)

	def test_ac60b_the_borrower_who_is_hr_cannot_open_their_own_scan(self):
		name, _b = self.held(emp=self.w.hr2)
		frappe.db.set_value(DT, name, al.SLIP_FILE, "x", update_modified=False)
		frappe.set_user(self.w.hr2_user)
		self.refuses(lambda: al.open_slip_scan(name), exc=frappe.PermissionError)

	def test_ac64_ac102_the_borrower_payloads_never_carry_the_scan_or_the_witness(self):
		name, _b = self.held()
		self.release(name, how="Thumbprint", witness="SAMPLE WITNESS")
		file = self.stored(name, al.SLIP_FILE)
		frappe.set_user(self.w.e1_user)
		blob = json.dumps(al.page(), default=str)
		for text in ("SAMPLE WITNESS", file, al.SLIP_FILE, al.SLIP_WITNESS, al.SLIP_HOW, "Thumbprint"):
			self.assertNotIn(text, blob)
		(r,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual((r["status"], r["on_hold"], r["slip_confirmed_on"]), ("Repaying", False, nowdate()))
		frappe.set_user(self.w.hr_user)
		self.assertNotIn(file, json.dumps(ao.owed_today(), default=str))
		self.assertNotIn("SAMPLE WITNESS", json.dumps(al.hr_home_rows(self.w.hr_user), default=str))


class TestHomeForHeldLoans(HoldCase):
	def test_ac92_ac95_one_row_for_a_batch_with_a_count_and_no_names(self):
		w = self.w
		batch = self.live([row(w.e1, signed="No", emi=3000, left=6), row(w.e2, signed="No", emi=2000, left=5)])
		frappe.set_user(self.w.hr_user)
		mine = [r for r in al.hr_home_rows(w.hr_user) if r["kind"] == "old_loans_on_hold" and r["detail"]["batch"] == batch]
		self.assertEqual(len(mine), 1)
		self.assertEqual(mine[0]["detail"]["count"], 2)
		self.assertIn("2 old loans are on hold until the signed slip is back. Nothing is being deducted from them.", mine[0]["title"])
		self.assertNotIn("Ramesh", json.dumps(mine[0]))
		self.assertNotIn("Meena", json.dumps(mine[0]))
		first = frappe.db.get_value(DT, {al.O_BATCH: batch, "employee": w.e1}, "name")
		self.release(first)
		mine = [r for r in al.hr_home_rows(w.hr_user) if r["kind"] == "old_loans_on_hold" and r["detail"]["batch"] == batch]
		self.assertEqual(mine[0]["detail"]["count"], 1)
		self.assertIn("1 old loan is on hold", mine[0]["title"])
		self.assertEqual([r for r in al.hr_home_rows(w.hu_user) if r["kind"] == "old_loans_on_hold"], [])
		self.release(frappe.db.get_value(DT, {al.O_BATCH: batch, "employee": w.e2}, "name"))
		self.assertEqual([r for r in al.hr_home_rows(w.hr_user) if r["kind"] == "old_loans_on_hold" and r["detail"]["batch"] == batch], [])


class TestPrintAndRights(HoldCase):
	def test_ac70_hr_manager_has_the_print_right_and_nobody_else_gains_it(self):
		name, _b = self.held()
		doc = frappe.get_doc(DT, name)
		self.assertTrue(frappe.has_permission(DT, "print", doc=doc, user=self.w.hr_user))
		for user in (self.w.e1_user, self.w.la_user, self.w.lab_user, self.w.hrb_user if hasattr(self.w, "hrb_user") else self.w.lab_user):
			self.assertFalse(frappe.has_permission(DT, "print", doc=doc, user=user), user)

	def test_ac66_to_74_the_slip_is_bilingual_one_page_of_figures_and_holds_nothing_private(self):
		name, _b = self.held()
		frappe.set_user(self.w.hr_user)
		files = frappe.db.count("File")
		comms = frappe.db.count("Communication")
		doc = frappe.get_doc(DT, name)
		html = frappe.render_template(frappe.get_doc("Print Format", "Loan acknowledgment slip").html, {"doc": doc, "frappe": frappe})
		self.assertIn("Legacy Loan Balance &amp; Instalment Acknowledgment Slip", html)
		self.assertIn("पुराने ऋण की शेष राशि", html)                                       # the Hindi title
		self.assertIn("I may check the figures before I sign", html)                      # AC-72, English
		self.assertIn("हस्ताक्षर करने से पहले मैं इन आँकड़ों की जाँच कर सकता/सकती हूँ", html)    # AC-72, the Hindi has the same sentence
		self.assertIn("from the next salary month after HR confirms this slip", html)
		self.assertIn("Read out to the employee in", html)
		self.assertIn(name, html)
		self.assertIn(doc.employee_name, html)
		# AC-67: nothing private. The borrower's phone, bank and ID numbers are not fields the format reads.
		for private in ("aadhaar", "bank_ac_no", "cell_number", "personal_email", "purpose"):
			self.assertNotIn(private, html.lower())
		# AC-69: body text at least 12 pt. AC-74: no month name is printed, only the words above.
		import re
		sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)pt", html)]
		self.assertTrue(sizes and min(sizes) >= 12, sizes)
		for month in ("Jan ", "Feb ", "Mar ", "Apr ", "May ", "Jun ", "Jul ", "Aug ", "Sep ", "Oct ", "Nov ", "Dec "):
			self.assertNotIn(month + str(getdate(nowdate()).year + 1), html)
		# AC-71: a print stores nothing
		self.assertEqual((frappe.db.count("File"), frappe.db.count("Communication")), (files, comms))
		# AC-70: the borrower cannot print their own slip
		self.assertFalse(frappe.has_permission(DT, "print", doc=doc, user=self.w.e1_user))
