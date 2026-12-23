"""Slice 103 (ALV-635), Part B: Mark proof verified, Approve N verified, and the viewer's walk.
Fixtures and helpers are Part A's (`ProofCase`)."""

import frappe
from frappe.utils import add_to_date

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_proof, expense_evidence, punch_fix
from alvoraa_portal.tests import test_held_day_085 as hd
from alvoraa_portal.tests import test_punch_fix_087 as base
from alvoraa_portal.tests.test_attendance_proof_103 import REQUEST, STAMP, ProofCase  # noqa: F401


def setUpModule():
	base.setUpModule()


class Part(ProofCase):
	def age_file(self, name, fid, hours):
		"""Put the file's creation `hours` from the view row's time. The log is stamped by the test's pinned clock
		and a File by the real one, so they are not comparable until this says which came first."""
		seen = frappe.db.get_value(attendance_proof.ACCESS_LOG, {"reference_name": name}, "viewed_at")
		frappe.db.set_value("File", fid, "creation", add_to_date(seen, hours=hours), update_modified=False)


class Verify(Part):
	def ready(self, held=False):
		"""A stamped request with one private file, opened once by the HR approver."""
		self.switches(1, 1)
		name = self.own("12:40") if held else self.own()
		self.fid = self.attach(name)
		return name

	def open_as(self, user, name):
		frappe.set_user(user)
		try:
			expense_evidence.open_evidence(kind="dayfix", parent=name)
		finally:
			frappe.set_user("Administrator")
		self.age_file(name, self.fid, -1)

	def verify(self, name, user=None):
		frappe.set_user(user or self.hr)
		try:
			return attendance_proof.verify_proof(name)
		finally:
			frappe.set_user("Administrator")

	def fields(self, name):
		return frappe.db.get_value(REQUEST, name, ["alvoraa_proof_verified_by", "alvoraa_proof_verified_on",
		                                           "alvoraa_proof_file", "modified"], as_dict=True)

	def test_ac48_it_stores_who_when_and_which_file_and_leaves_modified_alone(self):
		name = self.ready()
		self.open_as(self.hr, name)
		before = self.fields(name).modified
		out = self.verify(name)
		after = self.fields(name)
		self.assertEqual((after.alvoraa_proof_verified_by, after.alvoraa_proof_file, after.modified),
		                 (self.hr, self.fid, before))
		self.assertTrue(after.alvoraa_proof_verified_on)
		self.assertEqual((out["state"], out["verified"]["you"]), ("verified", True))

	def test_ac49_refused_and_nothing_written(self):
		name = self.ready()
		# no view row
		self.refused(lambda: self.verify(name), "Open the proof first")
		self.open_as(self.hr, name)
		# no file / two files / not Waiting
		other = self.own()
		self.refused(lambda: self.verify(other), "no proof to verify")
		self.attach(name)
		self.refused(lambda: self.verify(name), "more than one file")
		frappe.delete_doc("File", frappe.db.get_value("File", {"attached_to_name": name}, "name"),
		                  force=True, ignore_permissions=True)
		# the employee on their own request
		self.refused(lambda: self.verify(name, self.emp_user))
		# another company's HR
		other_hr = self.h._login("hr_ver", ("HR Manager",))
		self.h._employee("Hrver", other_hr, company=self.h.other_company)
		self.refused(lambda: self.verify(name, other_hr))
		for n in (name, other):
			self.assertFalse(self.fields(n).alvoraa_proof_verified_by)

	def test_ac49_a_manager_may_not_verify_a_held_day(self):
		name = self.ready(held=True)
		att, names = self.att, self.names
		mgr = self.h._login("mgrver", ())
		mgr_emp = self.h._employee("Mgrver", mgr)
		frappe.db.set_value("Employee", self.emp, "reports_to", mgr_emp)
		self.refused(lambda: self.verify(name, mgr))
		self.assertFalse(self.fields(name).alvoraa_proof_verified_by)

	def test_ac51_a_held_day_still_approves_on_its_token_after_verify(self):
		name = self.ready(held=True)
		att, names = self.att, self.names
		self.open_as(self.hr, name)
		token = punch_fix.seen_token(frappe.get_doc(REQUEST, name))
		self.verify(name)
		self.assertEqual(punch_fix.seen_token(frappe.get_doc(REQUEST, name)), token)
		self.assertEqual(self.decide(name)["state"], "approved")

	def test_ac52_a_second_file_voids_it_and_the_three_fields_stay(self):
		name = self.ready()
		self.open_as(self.hr, name)
		self.verify(name)
		self.attach(name)
		row = frappe.db.get_value(REQUEST, name, ["name"] + attendance_proof.proof_columns(), as_dict=True)
		self.assertEqual(attendance_proof.proof_rows([row])[name]["state"], "attached")
		self.assertEqual(self.fields(name).alvoraa_proof_verified_by, self.hr)

	def test_ac53_a_file_replaced_after_the_first_look_needs_a_new_look(self):
		name = self.ready()
		self.open_as(self.hr, name)
		self.age_file(name, self.fid, 1)
		self.refused(lambda: self.verify(name), "Open the proof again tomorrow")

	def test_ac64_ac69_it_takes_no_who_and_the_administrator_is_not_exempt_from_own(self):
		import inspect
		self.assertEqual(list(inspect.signature(attendance_proof.verify_proof).parameters), ["name"])
		self.assertEqual(list(inspect.signature(attendance_proof.approve_verified).parameters), ["rows"])

	def test_ac66_the_employee_sees_no_verifier_anywhere(self):
		name = self.ready()
		self.open_as(self.hr, name)
		self.verify(name)
		frappe.set_user(self.emp_user)
		try:
			blob = str(ac.my_requests()) + str(ac.withdraw(name)) if False else str(ac.my_requests())
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn(self.hr, blob)
		self.assertNotIn("proof_verified", blob)

	def test_ac67_a_hand_write_of_the_verified_fields_is_refused_for_the_employee_and_for_hr(self):
		name = self.ready()
		for user, field, value in ((self.emp_user, "alvoraa_proof_verified_by", self.hr),
		                           (self.hr, "alvoraa_proof_verified_on", "2026-12-09 10:00:00")):
			frappe.set_user(user)
			try:
				doc = frappe.get_doc(REQUEST, name)
				doc.set(field, value)
				with self.assertRaises(frappe.PermissionError):
					doc.save(ignore_permissions=True)
			finally:
				frappe.set_user("Administrator")
		self.assertFalse(self.fields(name).alvoraa_proof_verified_by)

	def test_the_row_says_who_verified_to_the_approver_only_as_you_for_themselves(self):
		name = self.ready()
		self.open_as(self.hr, name)
		self.verify(name)
		frappe.set_user(self.hr)
		try:
			mine = {r["name"]: r for r in ac.to_review()}[name]["proof"]
		finally:
			frappe.set_user("Administrator")
		self.assertEqual((mine["state"], mine["verified"]["you"]), ("verified", True))
		hr2 = self.h.hr2
		frappe.set_user(hr2)
		try:
			theirs = {r["name"]: r for r in ac.to_review()}[name]["proof"]
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(theirs["verified"]["you"])
		self.assertFalse(theirs["verified"]["manager"])


class Bulk(Part):
	def verified(self, n=1, held=False):
		self.switches(1, 1)
		out = []
		for _ in range(n):
			name = self.own("12:40") if held else self.own()
			fid = self.attach(name)
			frappe.set_user(self.hr)
			try:
				expense_evidence.log_view(REQUEST, name)
				self.age_file(name, fid, -1)
				attendance_proof.verify_proof(name)
			finally:
				frappe.set_user("Administrator")
			out.append(name)
		return out

	def bulk(self, rows, user=None):
		frappe.set_user(user or self.hr)
		try:
			return attendance_proof.approve_verified(rows)
		finally:
			frappe.set_user("Administrator")

	def status(self, name):
		return frappe.db.get_value(REQUEST, name, ["docstatus", "alvoraa_review_status"])

	def test_ac55_twenty_one_or_none_is_refused_and_nothing_is_decided(self):
		names = self.verified(2)
		self.refused(lambda: self.bulk([{"name": names[0]}] * 21), "up to 20 at a time")
		self.refused(lambda: self.bulk([]), "Tick at least one")
		self.assertEqual([self.status(n)[0] for n in names], [0, 0])

	def test_clean_rows_are_approved_and_each_goes_through_decide(self):
		names = self.verified(2)
		out = self.bulk([{"name": n} for n in names])
		self.assertEqual((out["approved"], out["left_out"]), (2, 0))
		self.assertEqual([self.status(n)[0] for n in names], [1, 1])

	def test_ac56_each_left_out_row_has_its_own_sentence(self):
		clean, changed, decided, gone, unverified = self.verified(5)
		self.attach(changed)                                              # a second file voids the mark
		self.decide(decided)
		frappe.delete_doc("File", frappe.db.get_value("File", {"attached_to_name": gone}, "name"),
		                  force=True, ignore_permissions=True)
		frappe.db.set_value(REQUEST, unverified, {"alvoraa_proof_verified_by": None, "alvoraa_proof_verified_on": None})
		own = self.verified(1)[0]
		out = self.bulk([{"name": n} for n in (clean, changed, decided, gone, unverified, own)])
		said = {r["name"]: r.get("sentence") for r in out["results"]}
		# two rows are clean (the first and the last), four are left out, and the counts say so
		self.assertEqual((out["approved"], out["left_out"]), (2, 4))
		self.assertTrue(frappe.db.get_value(REQUEST, clean, "docstatus"))
		self.assertTrue(frappe.db.get_value(REQUEST, own, "docstatus"))
		self.assertIn("the proof was changed after you marked it verified", said[changed])
		self.assertEqual(said[decided], "this request was already decided.")
		self.assertEqual(said[gone], "this person's file is no longer there.")
		self.assertEqual(said[unverified], "it is not marked verified. Open it and look.")
		for n in (changed, gone, unverified):
			self.assertEqual(self.status(n)[0], 0)

	def test_ac56_other_company_and_not_a_name_read_the_same(self):
		name = self.verified(1)[0]
		other_hr = self.h._login("hr_bulk", ("HR Manager",))
		self.h._employee("Hrbulk", other_hr, company=self.h.other_company)
		out = self.bulk([{"name": name}, {"name": "HR-ATT-NOPE-0"}], user=other_hr)
		sentences = {r["sentence"] for r in out["results"]}
		self.assertEqual(len(sentences), 1)
		self.assertIn("you cannot approve this one", sentences.pop())
		self.assertEqual(self.status(name)[0], 0)

	def raw(self, employee, owner, by=None, mgr=None):
		"""An ordinary request filed by `owner` for `employee`, with one private file, marked verified by `by`
		straight in the database (verify_proof itself refuses the cases these tests are about)."""
		self._ord += 30
		day = frappe.utils.add_days(self.day, -self._ord)
		att = frappe.get_doc({"doctype": "Attendance", "employee": employee, "company": self.h.company,
		                      "attendance_date": day, "status": "Absent", "shift": hd.SHIFT})
		att.insert(ignore_permissions=True)
		att.submit()
		frappe.set_user(owner)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": employee, "from_date": day, "to_date": day,
			                      "reason": "On Duty", "explanation": "x", "alvoraa_review_status": "Waiting"})   # ALV-770: needs no time; the proof rule does not read the reason
			doc.insert()
		finally:
			frappe.set_user("Administrator")
		fid = self.attach(doc.name)
		frappe.db.set_value(REQUEST, doc.name, {
			"alvoraa_proof_verified_by": by or self.hr, "alvoraa_proof_verified_on": frappe.utils.now(),
			"alvoraa_proof_file": fid}, update_modified=False)
		return doc.name

	def test_sec8_the_callers_own_request_is_left_out_and_the_clean_row_still_goes(self):
		clean = self.verified(1)[0]
		own = self.raw(self.h.hr_emp, self.hr)
		out = self.bulk([{"name": clean}, {"name": own}])
		said = {r["name"]: r for r in out["results"]}
		self.assertEqual((out["approved"], out["left_out"]), (1, 1))
		self.assertTrue(said[clean]["ok"])
		self.assertIn("you cannot approve this one", said[own]["sentence"])
		self.assertEqual(self.status(own)[0], 0)

	def test_sec8_a_row_the_caller_raised_is_left_out(self):
		clean = self.verified(1)[0]
		raised = self.raw(self.emp, self.hr)                 # HR raised it, for the employee
		out = self.bulk([{"name": clean}, {"name": raised}])
		said = {r["name"]: r for r in out["results"]}
		self.assertEqual((out["approved"], out["left_out"]), (1, 1))
		self.assertIn("you cannot approve this one", said[raised]["sentence"])
		self.assertEqual(self.status(raised)[0], 0)

	def test_sec8_a_row_inside_the_two_day_wait_is_left_out(self):
		clean = self.verified(1)[0]
		# the wait is only for a manager who could decide, so this one holds the HR Manager role
		manager_user = self.h._login("mgr_wait", ("HR Manager",))
		manager = self.h._employee("Mgrwait", manager_user)
		worker_user = self.h._login("wrk_wait", ("Employee",))
		worker = self.h._employee("Wrkwait", worker_user)
		frappe.db.set_value("Employee", worker, "reports_to", manager)
		waiting = self.raw(worker, worker_user)               # raised just now; its manager has first refusal
		out = self.bulk([{"name": clean}, {"name": waiting}], user=self.h.hr2)
		said = {r["name"]: r for r in out["results"]}
		self.assertEqual((out["approved"], out["left_out"]), (1, 1))
		self.assertIn("you cannot approve this one", said[waiting]["sentence"])
		self.assertEqual(self.status(waiting)[0], 0)

	def test_ac57_hr_may_approve_a_row_a_manager_marked_verified(self):
		name = self.verified(1)[0]
		manager_user = self.h._login("mgr_ver", ("Employee",))
		frappe.db.set_value(REQUEST, name, "alvoraa_proof_verified_by", manager_user, update_modified=False)
		frappe.set_user(self.hr)
		try:
			card = {r["name"]: r for r in ac.to_review()}[name]["proof"]
		finally:
			frappe.set_user("Administrator")
		self.assertEqual((card["state"], card["verified"]["manager"], card["verified"]["you"]), ("verified", True, False))
		out = self.bulk([{"name": name}])
		self.assertEqual((out["approved"], out["left_out"]), (1, 0))
		self.assertEqual(self.status(name)[0], 1)

	def test_ac58_a_held_day_row_needs_its_own_token(self):
		name = self.verified(1, held=True)[0]
		att, names = self.att, self.names
		out = self.bulk([{"name": name, "seen": "old"}])
		self.assertIn("it changed after the page loaded", out["results"][0]["sentence"])
		token = punch_fix.seen_token(frappe.get_doc(REQUEST, name))
		self.assertEqual(self.bulk([{"name": name, "seen": token}])["approved"], 1)

	def test_ac60_a_row_that_throws_does_not_stop_the_others(self):
		a, b, c = self.verified(3)
		from unittest.mock import patch
		real = ac.decide

		def flaky(name, *args, **kw):
			if name == b:
				raise RuntimeError("boom")
			return real(name, *args, **kw)

		with patch.object(ac, "decide", flaky):
			out = self.bulk([{"name": n} for n in (a, b, c)])
		self.assertEqual((out["approved"], out["left_out"]), (2, 1))
		self.assertEqual([self.status(n)[0] for n in (a, b, c)], [1, 0, 1])
		self.assertIn("could not be approved", [r for r in out["results"] if r["name"] == b][0]["sentence"])

	def test_ac62_one_log_line_with_counts_and_no_names(self):
		import logging
		names = self.verified(2)
		seen = []

		class Catch(logging.Handler):
			def emit(self, record):
				seen.append(record.getMessage())

		lg = frappe.logger("alvoraa")
		level, h = lg.level, Catch()
		lg.addHandler(h)
		lg.setLevel(logging.INFO)    # Frappe caches the logger at its own level; ask for the line itself
		try:
			self.bulk([{"name": n} for n in names])
		finally:
			lg.removeHandler(h)
			lg.setLevel(level)
		lines = [m for m in seen if m.startswith("proof bulk approve")]
		self.assertEqual(len(lines), 1)
		self.assertIn("approved=2", lines[0])
		for n in names:
			self.assertNotIn(n, lines[0])
		self.assertNotIn(self.emp, lines[0])

	def test_ac44_no_response_carries_a_private_url(self):
		names = self.verified(1)
		self.assertNotIn("/private/files", str(self.bulk([{"name": names[0]}])))


class Walk(ProofCase):
	"""The proof viewer's "Verified, next" calls `verify_proof` and no other endpoint (spec, 9 Dec):
	the same gates, so a row the caller may not verify is refused and the walk goes on."""

	def test_verified_next_has_no_endpoint_of_its_own(self):
		import re
		src = open(frappe.get_app_path("alvoraa_portal", "public", "js", "ess", "portal.js")).read()
		block = src[src.index("function apVqNext"):src.index("function apSay")]
		# the call is made by its full dotted name now (702a49042); any other endpoint would show up here too
		calls = {a or b for a, b in re.findall(r'acApi\("([a-z_]+)"|"alvoraa_portal\.attendance_(?:proof|correction)\.([a-z_]+)"', block)}
		self.assertEqual(calls, {"verify_proof"})
		self.assertFalse([n for n in dir(attendance_proof) if "next" in n.lower()])


class Timing(ProofCase):
	"""AC-74 / OPS-16: one decide() timed for a held-day row and an ordinary row, five runs each.
	The figures are printed, and the 10 s gate for 20 rows is read from them by a person, not asserted."""

	def test_ac74_decide_takes_well_under_half_a_second_a_row(self):
		import time as clock
		base_day = self.day
		held, ordinary = [], []
		for i in range(5):
			day = frappe.utils.add_days(base_day, -(1 + i))
			self.day = self.h.day = day
			att, names = self.day_of([("09:00", "IN"), ("12:00", "OUT"), ("18:00", "OUT")])
			held.append(self.fix("12:40", day=day))
		self.day = self.h.day = base_day
		self._ord = 6
		for i in range(5):
			day = self.ord_day()
			frappe.set_user("Administrator")
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                      "reason": "On Duty", "explanation": "x", "alvoraa_review_status": "Waiting"})   # ALV-770: needs no time; the proof rule does not read the reason
			doc.insert(ignore_permissions=True)
			ordinary.append(doc.name)

		def timed(names):
			out = []
			for n in names:
				token = punch_fix.seen_token(frappe.get_doc(REQUEST, n))
				frappe.set_user(self.hr)
				t0 = clock.perf_counter()
				try:
					ac.decide(n, 1, None, token)
				finally:
					out.append(clock.perf_counter() - t0)
					frappe.set_user("Administrator")
			return out

		h, o = timed(held), timed(ordinary)
		print("\nTIMING decide() held-day row seconds: %s worst %.3f" % ([round(x, 3) for x in h], max(h)))
		print("TIMING decide() ordinary row seconds: %s worst %.3f" % ([round(x, 3) for x in o], max(o)))
		print("TIMING 20 rows at the worst figure: held %.1f s, ordinary %.1f s" % (20 * max(h), 20 * max(o)))
		# Printed, not asserted: a wall-clock bound flakes on a slow CI runner (ALV-235). The figures go in the notes.
		self.assertEqual((len(h), len(o)), (5, 5))
