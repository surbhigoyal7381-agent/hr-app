"""Slice 103 (ALV-635), the test engineer's gap fillers: the ACs and SEC/PRIV items that Part A and
Part B did not name. Fixtures and helpers are Part A's (`ProofCase`)."""

from unittest.mock import patch

import frappe
from frappe.utils import add_months, getdate, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_proof, expense_evidence, held_day
from alvoraa_portal.tests import test_punch_fix_087 as base
from alvoraa_portal.tests.test_attendance_proof_103 import MISSING, NEEDS, REQUEST, STAMP, ProofCase
from alvoraa_portal.tests.test_attendance_proof_103_b import Part


def setUpModule():
	base.setUpModule()


class Rules(ProofCase):
	def test_ac32_a_change_of_company_does_not_change_the_stamp_or_the_rule(self):
		self.switches(1, 1)
		name = self.own()
		frappe.db.set_value("Employee", self.emp, "company", self.h.other_company)
		self.switches(0, 0, self.h.other_company)
		self.assertEqual(self.stamp(name), 1)
		self.refused(lambda: self.decide(name, by="Administrator"), NEEDS)

	def test_oq8_a_held_day_fix_turned_into_an_ordinary_one_is_stamped_and_a_one_never_goes_down(self):
		"""Mixed switches: held fixes need no proof, ordinary ones do. The employee may turn a held-day fix
		into an ordinary request (085 F4). The ordinary rule then applies: the stamp is raised to 1."""
		self.switches(1, 0)
		name = self.own("12:40")
		self.assertEqual(self.stamp(name), 0)
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.alvoraa_missing_time = None
			doc.reason = "Marked Absent by Mistake"
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value(REQUEST, name, "alvoraa_missing_time"))
		self.assertEqual(self.stamp(name), 1)
		self.refused(lambda: self.decide(name), NEEDS)
		# a one is never lowered, even if the company unticks the box afterwards and the request is saved again
		self.switches(0, 0)
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.explanation = "changed my words"
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.stamp(name), 1)

	def test_oq8_with_the_ordinary_box_off_the_same_edit_stays_zero(self):
		self.switches(0, 0)
		name = self.own("12:40")
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.alvoraa_missing_time = None
			doc.reason = "Marked Absent by Mistake"
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.stamp(name), 0)

	def test_ac33_a_leaver_can_still_be_declined_or_approved_with_proof_and_the_day_stays_held(self):
		self.switches(1, 1)
		name = self.own("12:40")
		frappe.db.set_value("Employee", self.emp, "relieving_date", frappe.utils.add_days(nowdate(), 30))
		self.refused(lambda: self.decide(name), NEEDS)
		self.assertEqual(self.row(self.att).status, "Held")      # not cut while proof is missing
		self.attach(name)
		self.assertEqual(self.decide(name)["state"], "approved")
		other = self.own()                                        # and a decline needs no proof
		self.decide(other, approve=0, note="no")
		self.assertEqual(frappe.db.get_value(REQUEST, other, "alvoraa_review_status"), "Declined")

	def test_ac39_ac41_a_report_raised_for_somebody_is_stamped_zero_and_for_oneself_is_refused(self):
		self.switches(1, 1)
		boss = frappe.get_doc("Employee", self.emp)               # slice 086: HR files only for a direct report
		boss.reports_to = self.h.hr_emp
		boss.save(ignore_permissions=True)
		frappe.set_user(self.hr)
		try:
			with patch.object(ac, "manager_on_behalf_on", return_value=True):
				out = ac.raise_for_report(self.emp, self.day, explanation="He told me",
				                          missing_time="12:40", missing_log="IN")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.stamp(out["name"]), 0)              # no file asked of the person raising for somebody else
		# the HR person's OWN record falls into raise_correction and meets the same refusal as an employee
		hr_emp = self.h.hr_emp
		frappe.set_user(self.hr)
		try:
			with patch.object(ac, "manager_on_behalf_on", return_value=True):
				self.refused(lambda: ac.raise_for_report(hr_emp, self.ord_day(), reason="Marked Absent by Mistake",
				                                         explanation="x"), MISSING)
		finally:
			frappe.set_user("Administrator")


class Privacy(Part):
	def _open(self, user, name):
		frappe.set_user(user)
		try:
			expense_evidence.open_evidence(kind="dayfix", parent=name)
		finally:
			frappe.set_user("Administrator")

	def test_ac43_ac45_a_colleague_cannot_open_a_proof_the_employee_can_and_no_view_row_for_them(self):
		self.switches(1, 1)
		name = self.own("12:40")
		fid = self.attach(name)
		self.assertEqual(frappe.db.get_value("File", fid, "is_private"), 1)
		colleague = self.h._login("coll103", ())
		self.h._employee("Coll103", colleague)
		self.refused(lambda: self._open(colleague, name), "You cannot open that file.")
		self._open(self.emp_user, name)                           # control: the employee opens their own
		self.assertEqual(frappe.db.count(attendance_proof.ACCESS_LOG, {"reference_name": name,
		                                                                 "viewed_by": self.emp_user}), 0)
		self._open(self.hr, name)                                 # control: HR of the company opens it
		self.assertEqual(frappe.db.count(attendance_proof.ACCESS_LOG, {"reference_name": name, "viewed_by": self.hr}), 1)

	def test_ac46_the_leavers_proof_is_erased_after_six_months_and_a_legal_hold_survives(self):
		name, held = self.own(), self.own()
		fid, fid_held = self.attach(name), self.attach(held)
		frappe.db.set_value(REQUEST, held, "alvoraa_legal_hold", 1)
		frappe.db.set_value("Employee", self.emp, "relieving_date", add_months(getdate(nowdate()), -7))
		old = frappe.conf.get(expense_evidence.DAYFIX_ERASE_KEY)
		frappe.conf[expense_evidence.DAYFIX_ERASE_KEY] = 1
		try:
			expense_evidence.erase_due_dayfix_files()
		finally:
			if old is None:
				frappe.conf.pop(expense_evidence.DAYFIX_ERASE_KEY, None)
			else:
				frappe.conf[expense_evidence.DAYFIX_ERASE_KEY] = old
		self.assertFalse(frappe.db.exists("File", fid))
		self.assertTrue(frappe.db.exists("File", fid_held))

	def test_ac47_ac44_verify_and_bulk_answers_carry_names_of_requests_and_no_file_detail(self):
		self.switches(1, 1)
		name = self.own()
		fid = self.attach(name)
		frappe.set_user(self.hr)
		try:
			expense_evidence.log_view(REQUEST, name)
			self.age_file(name, fid, -1)
			one = attendance_proof.verify_proof(name)
			many = attendance_proof.approve_verified([{"name": name}])
		finally:
			frappe.set_user("Administrator")
		file_row = frappe.db.get_value("File", fid, ["file_name", "file_url", "content_hash"], as_dict=True) or {}
		for answer in (one, many):
			text = str(answer)
			self.assertNotIn("/private", text)
			for v in file_row.values():
				if v:
					self.assertNotIn(str(v), text)
		self.assertEqual(many["approved"], 1)

	def test_ac68_a_year_later_one_row_says_who_verified_who_approved_and_the_view_row_says_who_looked(self):
		self.switches(1, 1)
		name = self.own()
		fid = self.attach(name)
		frappe.set_user(self.hr)
		try:
			expense_evidence.log_view(REQUEST, name)
			self.age_file(name, fid, -1)
			attendance_proof.verify_proof(name)
		finally:
			frappe.set_user("Administrator")
		self.decide(name)
		row = frappe.db.get_value(REQUEST, name, ["alvoraa_proof_verified_by", "alvoraa_proof_verified_on",
		                                          "alvoraa_proof_file", "alvoraa_reviewed_by", "alvoraa_reviewed_on",
		                                          "alvoraa_decided_as"], as_dict=True)
		self.assertEqual((row.alvoraa_proof_verified_by, row.alvoraa_proof_file, row.alvoraa_reviewed_by),
		                 (self.hr, fid, self.hr))
		self.assertTrue(row.alvoraa_proof_verified_on and row.alvoraa_reviewed_on and row.alvoraa_decided_as)
		self.assertEqual(frappe.db.count(attendance_proof.ACCESS_LOG, {"reference_name": name, "viewed_by": self.hr}), 1)


class Migration(ProofCase):
	def test_ac6_ac5_a_second_migrate_keeps_a_ticked_off_company_and_old_requests_still_approve(self):
		self.switches(0, 1)
		old = self.own()                                          # stamp 0 (switch off): an "old" request
		self.assertEqual(self.stamp(old), 0)
		held_day.after_migrate()
		held_day.after_migrate()
		self.assertEqual(frappe.db.get_value("Company", self.h.company, [held_day.PROOF_FIX, held_day.PROOF_HELD]), (0, 1))
		self.assertEqual(self.decide(old)["state"], "approved")   # AC-8: a Waiting, no-file, stamp-0 request still approves
		self.assertEqual(frappe.db.sql("select count(*) from tabCompany where alvoraa_require_proof_fix is null")[0][0], 0)


class Wiring(ProofCase):
	def test_every_endpoint_the_portal_calls_exists_in_the_module_it_names_and_is_whitelisted(self):
		"""The portal's `acApi(name)` calls `alvoraa_portal.attendance_correction.<name>`; Part B's two
		endpoints are asked of `alvoraa_portal.attendance_proof.<name>` directly. On 9 Dec 2026 they were
		asked of attendance_correction, where they do not exist, so "Verified, next" answered "module has no
		attribute" in a real browser while every Python and DOM test passed. This reads the real portal.js
		and asks Frappe the same question of the module each call names."""
		import os
		import re

		src = open(os.path.join(os.path.dirname(attendance_proof.__file__), "public", "js", "ess", "portal.js")).read()
		correction = sorted(set(re.findall(r'acApi\("(\w+)"', src)))
		proof = sorted(set(re.findall(r'"alvoraa_portal\.attendance_proof\.(\w+)"', src)))
		self.assertEqual(proof, ["approve_verified", "verify_proof"])      # the scan found Part B's calls at all
		# every one of the three calls (the set above hides a single wrong one), not just some
		self.assertEqual(re.findall(r'attendance_correction\.(?:verify_proof|approve_verified)', src), [])
		self.assertEqual(len(re.findall(r'"alvoraa_portal\.attendance_proof\.(?:verify_proof|approve_verified)"', src)), 3)
		self.assertNotIn("verify_proof", correction)
		self.assertNotIn("approve_verified", correction)
		for module, names in ((ac, correction), (attendance_proof, proof)):
			for name in names:
				fn = getattr(module, name, None)
				self.assertTrue(fn is not None and fn in frappe.whitelisted,
				                "portal.js calls %s.%s, which is not a whitelisted function there" % (module.__name__, name))
