"""ALV-793: independent tests of the one-time seat script. Made-up people only.

The things checked here: a dry run sends no write to the database, undo puts every field back,
a run that stops half way can still be undone, and a later run in the same folder does not
destroy the earlier run's undo file.
"""

import json
import os
import re
import stat
import tempfile
from unittest import mock

import frappe

from alvoraa_portal.tests.test_leaver_seat_208 import Seat208
from alvoraa_portal.tests.test_seat_script_alv793 import script
from hrms.alvoraa_org_structure.tests.test_org_structure import _company, _gender

ASSIGNMENT = "Alvoraa Position Assignment"
POSITION = "Alvoraa Position"
AS_AT = "2026-12-24"
WRITE = re.compile(r"^\s*(insert|update|delete|replace|alter|create|drop|truncate)\b", re.I)


class ScriptBase(Seat208):
	def setUp(self):
		super().setUp()
		self.script = script()
		self.out = tempfile.mkdtemp(prefix="alv793-qa-")
		self.company = _company()
		self.north = self.branch("Zq208 North")
		self.role_a = self._make("Designation", "designation_name", "Zq208 Keeper")
		self.role_b = self._make("Designation", "designation_name", "Zq208 Porter")

	def tearDown(self):
		import shutil

		frappe.db.rollback()
		shutil.rmtree(self.out, ignore_errors=True)
		super().tearDown()

	def person(self, name, designation=None, boss=None, joined="2020-01-01"):
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": name, "company": self.company, "gender": _gender(),
			"date_of_birth": "1990-01-01", "date_of_joining": joined, "status": "Active",
			"designation": designation, "branch": self.north, "reports_to": boss,
		}).insert(ignore_permissions=True)
		self._people.append(doc.name)
		return doc.name

	def seat(self, title, designation, seats=1):
		return self.pos(title, seats=seats, company=self.company, designation=designation,
		                branch=self.north).name

	def full_seat_and_two_unseated(self, leaver=False):
		"""A one-place seat that is taken, one more person for it, one person who needs a new seat."""
		a = self.person("Zq208Sitting", self.role_a)
		extra = self.person("Zq208Extra", self.role_a)
		porter = self.person("Zq208Porter", self.role_b)
		gone = self.person("Zq208Gone", self.role_a) if leaver else None
		keeper = self.seat("Zq208 Keeper Seat", self.role_a, seats=2 if leaver else 1)
		self.assign(a, keeper)
		if leaver:
			self.assign(gone, keeper)
			frappe.db.set_value("Employee", gone, {"status": "Left", "relieving_date": "2026-12-01"})
		frappe.db.commit()
		return frappe._dict(sitting=a, extra=extra, porter=porter, gone=gone, keeper=keeper)

	def state(self):
		"""Every business field of every seat and seat link."""
		drop = {"modified", "modified_by", "lft", "rgt", "old_parent", "is_group", "idx",
		        "_user_tags", "_comments", "_assign", "_liked_by"}
		return {dt: {r.name: {k: str(v) for k, v in r.items() if k not in drop}
		             for r in frappe.get_all(dt, fields=["*"], limit_page_length=0)}
		        for dt in (ASSIGNMENT, POSITION)}

	def go(self, **kw):
		kw.setdefault("as_at", AS_AT)
		return self.script.run("test_site", self.company, self.out, _in_test_site=True, **kw)

	def load(self, name):
		with open(os.path.join(self.out, name)) as f:
			return json.load(f)


class ScriptQA(ScriptBase):
	# ── dry run ──

	def test_a_dry_run_sends_no_write_to_the_database(self):
		self.full_seat_and_two_unseated(leaver=True)
		real, writes = frappe.db.sql, []

		def watching(query, *a, **kw):
			if WRITE.match(str(query)):
				writes.append(str(query)[:60])
			return real(query, *a, **kw)

		counts = lambda: [frappe.db.count(d) for d in (
			ASSIGNMENT, POSITION, "Employee", "Version", "Comment", "Error Log", "Deleted Document")]
		before = (counts(), self.state())
		with mock.patch.object(frappe.db, "sql", side_effect=watching):
			self.go()
		self.assertEqual(writes, [])
		self.assertEqual((counts(), self.state()), before)

	def test_apply_is_refused_after_a_new_person_appears(self):
		self.full_seat_and_two_unseated()
		self.go()
		self.person("Zq208Late", self.role_b)
		before = self.state()
		with self.assertRaises(SystemExit):
			self.go(apply=True)
		self.assertEqual(self.state(), before)

	# ── apply, again, undo ──

	def test_a_second_apply_does_nothing_and_keeps_the_undo_file(self):
		self.full_seat_and_two_unseated(leaver=True)
		self.go()
		self.go(apply=True)
		after, undo = self.state(), self.load("undo.json")
		with self.assertRaises(SystemExit):
			self.go(apply=True)
		self.assertEqual((self.state(), self.load("undo.json")), (after, undo))

	def test_a_later_run_in_the_same_folder_keeps_the_first_runs_undo_file(self):
		"""The "needs a look" sheet says to run the script again later. That must not cost the undo."""
		self.full_seat_and_two_unseated()
		self.go()
		self.go(apply=True)
		first = self.load("undo.json")["run"]
		self.go()             # "is there anything left?"
		self.go(apply=True)   # nothing to do, or a few late joiners
		kept = [self.load(n)["run"] for n in os.listdir(self.out) if n.startswith("undo")]
		self.assertIn(first, kept, "the first run can no longer be undone; undo files kept are from runs " + repr(kept))

	def test_undo_puts_every_field_back(self):
		f = self.full_seat_and_two_unseated(leaver=True)
		frappe.db.set_value(ASSIGNMENT, {"employee": f.gone}, "to_date", "2026-12-30")
		early = self.person("Zq208Early", self.role_a)
		third = self.seat("Zq208 Third Seat", self.role_a, seats=1)
		self.assign(early, third, from_date="2026-10-14", reason="made by hand")
		frappe.db.set_value("Employee", early, {"status": "Left", "relieving_date": "2026-10-01"})
		frappe.db.commit()
		before = self.state()
		self.go()
		self.go(apply=True)
		self.assertNotEqual(self.state(), before)
		self.go(undo=True)
		after = self.state()
		for dt in before:
			self.assertEqual(sorted(after[dt]), sorted(before[dt]), dt + " rows")
			for name in before[dt]:
				diff = {k: (v, after[dt][name].get(k)) for k, v in before[dt][name].items()
				        if after[dt][name].get(k) != v}
				self.assertEqual(diff, {}, dt + " " + name)

	# ── stopping half way ──

	def fail_on(self, doctype, apply_after=True):
		"""Run dry then apply, with the first insert of `doctype` throwing, as a lost connection would."""
		self.go()
		real = frappe.model.document.Document.insert

		def breaking(doc, *a, **kw):
			if doc.doctype == doctype:
				raise RuntimeError("stopped half way")
			return real(doc, *a, **kw)

		with mock.patch.object(frappe.model.document.Document, "insert", breaking):
			with self.assertRaises(RuntimeError):
				self.go(apply=True)
		frappe.db.rollback()      # what closing the connection does

	def test_stopped_while_seating_after_a_leaver_was_freed_can_be_undone(self):
		self.full_seat_and_two_unseated(leaver=True)
		before = self.state()
		self.fail_on(ASSIGNMENT)
		self.assertNotEqual(self.state(), before, "control: something had been committed")
		self.go(undo=True)
		self.assertEqual(self.state(), before)

	def test_stopped_while_seating_with_no_leaver_can_be_undone(self):
		self.full_seat_and_two_unseated(leaver=False)
		before = self.state()
		self.fail_on(ASSIGNMENT)
		self.assertNotEqual(self.state(), before, "control: seats raised and positions made were committed")
		self.go(undo=True)
		self.assertEqual(self.state(), before)

	def test_stopped_while_making_positions_with_no_leaver_can_be_undone(self):
		self.full_seat_and_two_unseated(leaver=False)
		before = self.state()
		self.fail_on(POSITION)
		self.assertNotEqual(self.state(), before, "control: the seat count was committed")
		self.go(undo=True)
		self.assertEqual(self.state(), before)

	# ── files ──

	def test_the_files_are_private_even_when_the_folder_already_had_them(self):
		self.full_seat_and_two_unseated()
		os.chmod(self.out, 0o755)
		old = os.path.join(self.out, "4-people-to-seat.csv")
		with open(old, "w") as f:
			f.write("x")
		os.chmod(old, 0o644)
		self.go()
		open_to_others = {n: oct(stat.S_IMODE(os.stat(os.path.join(self.out, n)).st_mode))
		                  for n in os.listdir(self.out)
		                  if os.stat(os.path.join(self.out, n)).st_mode & 0o077}
		self.assertEqual(open_to_others, {})
		self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o700)

	def test_every_new_file_including_undo_is_private(self):
		self.full_seat_and_two_unseated(leaver=True)
		old = os.umask(0o022)
		try:
			self.go()
			self.go(apply=True)
		finally:
			os.umask(old)
		modes = {n: stat.S_IMODE(os.stat(os.path.join(self.out, n)).st_mode) for n in os.listdir(self.out)}
		self.assertIn("undo.json", modes)
		self.assertEqual({m for m in modes.values()}, {0o600}, modes)


class ScriptQARoundTwo(ScriptBase):
	"""The undo after the fix round: which file it takes, what order, and which site it accepts."""

	def two_runs(self):
		"""Run 1 raises the keeper seat and makes the porter seat. Run 2 adds one more person to each."""
		self.full_seat_and_two_unseated()
		s0 = self.state()
		self.go()
		self.go(apply=True)
		first = self.load("undo.json")["run"]
		s1 = self.state()
		self.person("Zq208LateKeeper", self.role_a)
		self.person("Zq208LatePorter", self.role_b)
		frappe.db.commit()
		self.go()
		self.go(apply=True)
		return first, s0, s1

	def over_filled(self):
		held = {}
		for r in frappe.get_all(ASSIGNMENT, fields=["position", "weight", "to_date"], limit_page_length=0):
			if not r.to_date:
				held[r.position] = held.get(r.position, 0) + r.weight / 100.0
		return {p: (n, frappe.db.get_value(POSITION, p, "seats")) for p, n in held.items()
		        if n > frappe.db.get_value(POSITION, p, "seats") + 0.01}

	def test_newest_first_then_the_first_run_restores_everything(self):
		first, s0, s1 = self.two_runs()
		self.go(undo=True)
		self.assertEqual(self.state(), s1)
		self.go(undo=True, run_id=first)
		self.assertEqual(self.state(), s0)

	def test_today_a_second_undo_with_no_run_named_is_refused(self):
		"""The newest file stays after it is undone, so the first run has to be named."""
		first, s0, s1 = self.two_runs()
		self.go(undo=True)
		with self.assertRaises(SystemExit):
			self.go(undo=True)
		self.assertEqual(self.state(), s1)

	def test_undoing_the_first_run_under_a_later_one_is_refused_or_leaves_no_seat_over_full(self):
		first, s0, s1 = self.two_runs()
		s2 = self.state()
		try:
			self.go(undo=True, run_id=first)
		except SystemExit:
			self.assertEqual(self.state(), s2)
			return
		self.assertEqual(self.over_filled(), {})

	def test_undo_is_refused_on_a_copy_where_the_run_never_happened_but_a_seat_count_changed(self):
		"""A copy taken before the run, on which HR then edited one seat count."""
		f = self.full_seat_and_two_unseated()
		self.go()
		self.go(apply=True)
		saved = self.load("undo.json")
		self.go(undo=True)                        # the site is now "as before the run"
		frappe.db.delete("Deleted Document", {"deleted_doctype": ("in", [ASSIGNMENT, POSITION])})
		frappe.db.set_value(POSITION, f.keeper, "seats", 5)       # an ordinary edit by HR
		with open(os.path.join(self.out, "undo.json"), "w") as fh:
			json.dump(saved, fh)
		with self.assertRaises(SystemExit):
			self.go(undo=True)
		self.assertEqual(frappe.db.get_value(POSITION, f.keeper, "seats"), 5)

	def test_today_an_ordinary_twin_with_room_is_passed_over_for_hr(self):
		"""Two seats fit. The script picks the roomier, finds it is a manager's seat and stops there."""
		a = self.seat("Zq208 Twin Manager", self.role_a, seats=5)
		self.seat("Zq208 Twin Plain", self.role_a, seats=2)
		self.pos("Zq208 Twin Child", parent=a, company=self.company)
		who = self.person("Zq208Twin", self.role_a)
		frappe.db.commit()
		plan = self.go()
		self.assertIn(who, [r["employee"] for r in plan["by_hand"]])
		# D8: the reason says the true thing - two seats fit and the roomier one is a manager's seat
		self.assertIn("2 seats fit", [r for r in plan["by_hand"] if r["employee"] == who][0]["why"])

	def test_a_new_position_under_a_by_hand_manager_still_reports_to_the_managers_seat(self):
		"""HR seats the manager later. The team's new position must not be left hanging."""
		a = self.seat("Zq208 Lead Seat", self.role_a, seats=2)
		self.pos("Zq208 Lead Child", parent=a, company=self.company)
		boss = self.person("Zq208Lead", self.role_a)
		self.person("Zq208Member", self.role_b, boss=boss)
		frappe.db.commit()
		plan = self.go()
		self.assertIn(boss, [r["employee"] for r in plan["by_hand"]])
		self.assertEqual([p["parent"] for p in plan["new_positions"]], [a])

	def test_today_a_position_the_run_makes_is_filled_even_when_it_manages_another(self):
		boss = self.person("Zq208NewBoss", self.role_b)
		self.person("Zq208NewReport", self.role_a, boss=boss)
		frappe.db.commit()
		plan = self.go()
		made = {p["title"]: p for p in plan["new_positions"]}
		parents = {p["parent"] for p in made.values()}
		self.assertIn(boss, [r["employee"] for r in plan["seating"] if r["position"] in parents])
