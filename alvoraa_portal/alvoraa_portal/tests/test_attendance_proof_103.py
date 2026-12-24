"""Slice 103 (ALV-635), Part A: proof on attendance fixes.

Every test of a refusal has a control beside it that proves the same act works for the
person who may do it. Fixtures are the 087 ones: shift 09:00-18:00, one employee with a login,
an HR Manager. The two Company switches are set per test; the 085/087 fixtures do not
touch them, so a new test company starts with both ticked (the default).
"""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase  # noqa: F401  (the base class comes from 087)

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_proof, expense_evidence, held_day, punch_fix
from alvoraa_portal.tests import test_held_day_085 as hd
from alvoraa_portal.tests import test_punch_fix_087 as base
from alvoraa_portal.tests.test_expense_evidence_081 import _b64, _jpeg

REQUEST = "Attendance Request"
STAMP = attendance_proof.STAMP
NEEDS = "This request needs proof and has none. Decline it, or attach proof to it in Desk first."
MISSING = ("Your company needs proof for this fix. "
           "Attach proof above, or ask your manager to raise it for you.")


def setUpModule():
	base.setUpModule()


def predated():
	"""ALV-770/789: a no-time request on a one-day no-scan Absent day is refused at filing. These tests are about
	the proof rule, not that refusal, so they file as a request that predates it: only the filing check is off."""
	real = punch_fix.refuse_no_time_on_no_punch_day
	return patch.object(punch_fix, "refuse_no_time_on_no_punch_day", lambda d, at: None if at == "filing" else real(d, at))


class ProofCase(base.PunchFixCase):
	def setUp(self):
		super().setUp()
		# ALV-789: every file built on this case (proof 103, levels 177) files plain requests on Absent days with
		# no scan. Those tests are about other rules, so they file as a request that predates the filing refusal.
		patcher = predated()
		patcher.start()
		self.addCleanup(patcher.stop)
		# Raising a fix needs a marked day. `self.day` is a Held day (three punches); each ordinary
		# request gets its own Absent day, so two requests in one test never meet "already have one".
		self.att, self.names = self.held_three()
		self._ord = 0

	def switches(self, fix=1, held=1, company=None):
		frappe.db.set_value("Company", company or self.h.company,
		                    {held_day.PROOF_FIX: fix, held_day.PROOF_HELD: held}, update_modified=False)
		frappe.clear_cache(doctype="Company")

	def ord_day(self):
		self._ord += 1
		day = frappe.utils.add_days(self.day, -self._ord)
		att = frappe.get_doc({"doctype": "Attendance", "employee": self.emp, "company": self.h.company,
		                      "attendance_date": day, "status": "Absent", "shift": hd.SHIFT})
		att.insert(ignore_permissions=True)
		att.submit()
		return day

	def own(self, time=None, file=None, held=False):
		"""A request the employee raises through the real insert, as their own login."""
		day = self.day if time else self.ord_day()
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day,
			                      "to_date": day, "reason": "Forgot to Punch In" if time else "Work From Home",
			                      "explanation": "test", "alvoraa_missing_time": time,
			                      "alvoraa_review_status": "Waiting"})
			with predated():
				doc.insert()
			return doc.name
		finally:
			frappe.set_user("Administrator")

	def attach(self, request, private=1, owner=None):
		f = frappe.get_doc({"doctype": "File", "file_name": "proof-%s.jpg" % frappe.generate_hash(length=6),
		                    "is_private": private, "content": _jpeg(120, 90),
		                    "attached_to_doctype": REQUEST, "attached_to_name": request})
		return f.insert(ignore_permissions=True).name

	def upload(self, user=None):
		frappe.set_user(user or self.emp_user)
		try:
			return expense_evidence.upload_evidence(file=_b64(_jpeg(400, 300)), kind="dayfix")["file_id"]
		finally:
			frappe.set_user("Administrator")

	def stamp(self, name):
		return frappe.db.get_value(REQUEST, name, STAMP)

	def raise_as_employee(self, **kw):
		day = self.ord_day()
		frappe.set_user(self.emp_user)
		try:
			with predated():
				return ac.raise_correction(day, reason="On Duty", explanation="x", **kw)
		finally:
			frappe.set_user("Administrator")


class Switches(ProofCase):
	def test_ac1_the_fields_exist_with_the_words_and_default_one(self):
		meta = frappe.get_meta("Company")
		for name, label in ((held_day.PROOF_FIX, "Require Proof On Attendance Fix Requests"),
		                    (held_day.PROOF_HELD, "Require Proof On Held-Day Fixes")):
			f = meta.get_field(name)
			self.assertEqual((f.fieldtype, f.default, f.label), ("Check", "1", label))
		self.assertEqual(meta.get_field("alvoraa_proof_note").depends_on,
		                 "eval:doc.alvoraa_require_proof_fix || doc.alvoraa_require_proof_held")
		for name in attendance_proof.PROOF_COLUMNS:
			self.assertTrue(frappe.get_meta(REQUEST).get_field(name).read_only)

	def test_a_new_company_starts_with_both_ticked(self):
		doc = frappe.get_doc({"doctype": "Company", "company_name": "Proof Co %s" % self.h.tag, "abbr": "P%s" % self.h.tag[-3:].upper(),
		                      "default_currency": "INR", "country": "India"}).insert(ignore_permissions=True)
		self.assertEqual((doc.get(held_day.PROOF_FIX), doc.get(held_day.PROOF_HELD)), (1, 1))

	def test_ac2_only_hr_manager_of_that_company_or_system_manager_changes_them(self):
		self.switches(1, 1)
		other_hr = self.h._login("hr_other", ("HR Manager",))
		self.h._employee("Hrother", other_hr, company=self.h.other_company)
		frappe.set_user(other_hr)
		with self.assertRaises(frappe.PermissionError) as cm:
			doc = frappe.get_doc("Company", self.h.company)
			doc.set(held_day.PROOF_FIX, 0)
			doc.save()
		self.assertIn("Only an HR Manager of this company or a System Manager", str(cm.exception))
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Company", self.h.company, held_day.PROOF_FIX), 1)
		# control: the HR Manager of this company may
		frappe.set_user(self.hr)
		doc = frappe.get_doc("Company", self.h.company)
		doc.set(held_day.PROOF_FIX, 0)
		doc.save()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Company", self.h.company, held_day.PROOF_FIX), 0)

	def test_ac4_the_held_days_card_keeps_both_boxes(self):
		self.switches(1, 1)
		frappe.set_user(self.hr)
		held_day.save_settings(self.h.company, 1, 3, "")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Company", self.h.company, [held_day.PROOF_FIX, held_day.PROOF_HELD]),
		                 (1, 1))

	def test_ac9_the_default_is_the_baseline_for_a_new_company(self):
		"""A change on insert is a value other than the default. Read straight from the guard,
		with the user's right to create a company out of the way."""
		doc = frappe.get_doc({"doctype": "Company", "company_name": "Base %s" % self.h.tag, "abbr": "B%s" % self.h.tag[-3:].upper()})
		doc.set(held_day.PROOF_FIX, 1)
		doc.set(held_day.PROOF_HELD, 1)
		# Slice 104 added a third default-on field (the send cap, 20). `insert()` fills every default before the
		# guard runs; this bare doc never goes through it, so the field's default is set by hand, as Frappe would.
		doc.set(held_day.BULK_CAP, held_day.BULK_CAP_DEFAULT)
		frappe.set_user(self.hr)      # an HR Manager of no company: not a System Manager
		try:
			held_day.guard_company_settings(doc)    # defaults: not a change
			doc.set(held_day.PROOF_FIX, 0)
			with self.assertRaises(frappe.PermissionError):
				held_day.guard_company_settings(doc)
		finally:
			frappe.set_user("Administrator")


class Stamp(ProofCase):
	def test_ac22_the_callers_value_is_ignored(self):
		self.switches(1, 1)
		day = self.ord_day()
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                      "reason": "Work From Home", "explanation": "x", STAMP: 0,
			                      "alvoraa_proof_verified_by": self.hr})
			with predated():
				doc.insert()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.stamp(doc.name), 1)
		self.assertFalse(frappe.db.get_value(REQUEST, doc.name, "alvoraa_proof_verified_by"))

	def test_ac23_somebody_else_raising_for_the_employee_is_stamped_zero(self):
		self.switches(1, 1)
		att, names = self.att, self.names
		by_hr = self.fix("12:40", by=self.hr)
		self.assertEqual(self.stamp(by_hr), 0)

	def test_ac24_four_combinations(self):
		for fix, held in ((0, 0), (1, 0), (0, 1), (1, 1)):
			self.switches(fix, held)
			ordinary = self.own()
			self.assertEqual(self.stamp(ordinary), fix, (fix, held))
			frappe.delete_doc(REQUEST, ordinary, force=True, ignore_permissions=True)
			punch = self.own("12:40")
			self.assertEqual(self.stamp(punch), held, (fix, held))
			frappe.delete_doc(REQUEST, punch, force=True, ignore_permissions=True)

	def test_ac25_the_company_comes_from_the_employee_not_the_document(self):
		self.switches(1, 1)
		self.switches(0, 0, self.h.other_company)
		day = self.ord_day()
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "company": self.h.other_company,
			                      "from_date": day, "to_date": day, "reason": "Work From Home",
			                      "explanation": "x"})
			with predated():
				doc.insert()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.stamp(doc.name), 1)

	def test_ac26_an_unreadable_switch_stamps_one(self):
		self.switches(0, 0)    # off: only a failed read can explain a 1
		with patch.object(attendance_proof, "proof_needed", side_effect=RuntimeError("no")):
			name = self.own()
		self.assertEqual(self.stamp(name), 1)

	def test_the_replacement_of_a_disputed_time_is_not_stamped(self):
		self.switches(1, 1)
		frappe.flags.punch_fix_replaces = "X"
		try:
			name = self.own("12:40")
		finally:
			frappe.flags.punch_fix_replaces = None
		self.assertEqual(self.stamp(name), 0)

	def test_ac27_a_hand_change_to_the_stamp_or_to_verified_is_refused(self):
		self.switches(1, 1)
		name = self.own()
		# Slice 185: the two verified-by/on fields are permlevel 1, so an employee's edit of them is put back
		# before this guard runs (see test_request_field_lock_185); the stamp is still refused.
		for field, value in ((STAMP, 0),):
			frappe.set_user(self.emp_user)
			try:
				doc = frappe.get_doc(REQUEST, name)
				doc.set(field, value)
				with self.assertRaises(frappe.PermissionError):
					doc.save()
			finally:
				frappe.set_user("Administrator")
		self.assertEqual(self.stamp(name), 1)
		# control: a save that changes something else keeps the stamp
		doc = frappe.get_doc(REQUEST, name)
		doc.explanation = "changed"
		doc.save(ignore_permissions=True)
		self.assertEqual(self.stamp(name), 1)


class Approval(ProofCase):
	def approve_in_desk(self, name):
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.submit()
		finally:
			frappe.set_user("Administrator")

	def test_ac28_no_file_no_approval_at_any_door_and_it_stays_waiting(self):
		self.switches(1, 1)
		name = self.own()
		self.refused(lambda: self.decide(name), NEEDS)
		self.refused(lambda: self.approve_in_desk(name), NEEDS)
		self.assertEqual(frappe.db.get_value(REQUEST, name, ["docstatus", "alvoraa_review_status"]), (0, "Waiting"))
		# a public file is not proof
		self.attach(name, private=0)
		self.refused(lambda: self.decide(name), NEEDS)
		# control: one private file approves
		self.attach(name, private=1)
		out = self.decide(name)
		self.assertEqual(out["state"], "approved")

	def test_ac29_decline_needs_no_proof(self):
		self.switches(1, 1)
		name = self.own()
		self.decide(name, approve=0, note="No proof, sorry")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_review_status"), "Declined")

	def test_ac30_an_old_unstamped_request_approves_with_no_file(self):
		self.switches(1, 1)
		name = self.own()
		frappe.db.set_value(REQUEST, name, STAMP, 0)
		self.assertEqual(self.decide(name)["state"], "approved")

	def test_ac31_unticking_does_not_free_a_stamped_request(self):
		self.switches(1, 1)
		name = self.own()
		self.switches(0, 0)
		self.assertEqual(self.stamp(name), 1)
		self.refused(lambda: self.decide(name), NEEDS)
		self.switches(1, 1)
		self.assertEqual(self.stamp(name), 1)

	def test_a_held_day_with_no_proof_gets_the_proof_sentence_not_approve_from_the_card(self):
		self.switches(1, 1)
		att, names = self.att, self.names
		name = self.own("12:40")
		self.refused(lambda: self.approve_in_desk(name), NEEDS)
		self.assertEqual(self.row(att).status, "Held")        # pay stays held, not cut
		self.attach(name)
		self.decide(name)
		self.assertEqual(self.row(att).status, "Present")


class Filing(ProofCase):
	def test_ac11_no_file_no_request_and_the_two_sentences(self):
		self.switches(1, 1)
		before = frappe.db.count(REQUEST)
		self.refused(lambda: self.raise_as_employee(), MISSING)
		self.assertEqual(frappe.db.count(REQUEST), before)

	def test_ac12_with_a_file_the_request_is_stamped_and_the_file_is_private_and_bound(self):
		self.switches(1, 1)
		fid = self.upload()
		out = self.raise_as_employee(file_id=fid)
		self.assertEqual(self.stamp(out["name"]), 1)
		self.assertEqual(frappe.db.get_value("File", fid, ["attached_to_doctype", "attached_to_name", "is_private"]),
		                 (REQUEST, out["name"], 1))
		for k in ("alvoraa_proof_required", "alvoraa_proof_verified_by", "alvoraa_proof_verified_on", "alvoraa_proof_file"):
			self.assertNotIn(k, out)    # PRIV-3

	def test_ac13_switched_off_it_sends_with_no_file_stamp_zero(self):
		self.switches(0, 0)
		out = self.raise_as_employee()
		self.assertEqual(self.stamp(out["name"]), 0)

	def test_ac18_held_send_refuses_with_no_file_and_ac17_binds_with_one(self):
		self.switches(1, 1)
		att, names = self.att, self.names
		frappe.set_user(self.emp_user)
		try:
			before = frappe.db.count(REQUEST)
			self.refused(lambda: punch_fix.send(self.day, "12:40", note="forgot"), MISSING)
			self.assertEqual(frappe.db.count(REQUEST), before)
		finally:
			frappe.set_user("Administrator")
		fid = self.upload()
		frappe.set_user(self.emp_user)
		try:
			out = punch_fix.send(self.day, "12:40", note="forgot", file_id=fid)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.stamp(out["name"]), 1)
		self.assertEqual(frappe.db.get_value("File", fid, ["attached_to_name", "is_private"]), (out["name"], 1))

	def test_ac19_a_foreign_public_or_bound_file_is_refused_and_nothing_is_created(self):
		self.switches(1, 1)
		other = self.h._login("colleague", ())
		self.h._employee("Colleague", other)
		foreign = self.upload(user=other)
		before = frappe.db.count(REQUEST)
		self.refused(lambda: self.raise_as_employee(file_id=foreign), "That file could not be attached")
		mine = self.upload()
		frappe.db.set_value("File", mine, "attached_to_name", "SOMETHING")
		self.refused(lambda: self.raise_as_employee(file_id=mine), "That file could not be attached")
		self.assertEqual(frappe.db.count(REQUEST), before)

	def test_ac20_the_held_switch_decides_a_missing_time_through_raise_correction(self):
		att, names = self.att, self.names
		for fix, held, needs in ((0, 1, True), (1, 0, False)):
			self.switches(fix, held)
			frappe.set_user(self.emp_user)
			try:
				call = lambda: ac.raise_correction(self.day, explanation="forgot", missing_time="12:40", missing_log="IN")
				if needs:
					self.refused(call, MISSING)
				else:
					call()
			finally:
				frappe.set_user("Administrator")

	def test_day_sheet_and_month_say_whether_proof_is_needed_to_the_employee_only(self):
		self.switches(1, 0)
		att, names = self.att, self.names
		frappe.set_user(self.emp_user)
		try:
			self.assertFalse(punch_fix.day_sheet(self.day)["proof_required"])
			self.assertTrue(ac.month()["proof_fix"])
		finally:
			frappe.set_user("Administrator")


class Opening(ProofCase):
	def test_ac42_hr_of_another_company_cannot_open_a_file_and_hr_of_this_one_can(self):
		self.switches(1, 1)
		name = self.own()
		self.attach(name)
		other_hr = self.h._login("hr_open", ("HR Manager",))
		self.h._employee("Hropen", other_hr, company=self.h.other_company)
		frappe.set_user(other_hr)
		try:
			self.refused(lambda: expense_evidence.open_evidence(kind="dayfix", parent=name), "You cannot open that file.")
		finally:
			frappe.set_user("Administrator")
		frappe.set_user(self.hr)
		try:
			expense_evidence.open_evidence(kind="dayfix", parent=name)
			self.assertTrue(frappe.local.response.get("filecontent"))
		finally:
			frappe.set_user("Administrator")


class Approvals(ProofCase):
	def rows(self):
		frappe.set_user(self.hr)
		try:
			return {r["name"]: r for r in ac.to_review()}
		finally:
			frappe.set_user("Administrator")

	def test_the_three_row_states_and_no_proof_keys_leak(self):
		self.switches(1, 1)
		needs = self.own()
		with_file = self.own()
		self.attach(with_file)
		legacy = self.own()
		frappe.db.set_value(REQUEST, legacy, STAMP, 0)
		rows = self.rows()
		self.assertEqual(rows[needs]["proof"]["state"], "needs")
		self.assertEqual(rows[with_file]["proof"]["state"], "attached")
		self.assertEqual(rows[legacy]["proof"]["state"], "none")
		for r in rows.values():
			for k in attendance_proof.PROOF_COLUMNS:
				self.assertNotIn(k, r)
			self.assertNotIn("/private/files", str(r))

	def test_ac36_the_proof_state_costs_the_same_for_one_row_and_for_many(self):
		self.switches(1, 1)
		first = self.own()
		self.attach(first)

		def count_files():
			n = [0]
			real = frappe.get_all

			def counting(doctype, *a, **k):
				if doctype == "File":
					n[0] += 1
				return real(doctype, *a, **k)

			with patch.object(frappe, "get_all", counting):
				self.rows()
			return n[0]

		one = count_files()
		for _ in range(4):
			self.attach(self.own())
		self.assertEqual(count_files(), one)
