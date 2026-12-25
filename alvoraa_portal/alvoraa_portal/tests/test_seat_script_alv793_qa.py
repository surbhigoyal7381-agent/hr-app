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

	def test_a_file_the_script_rewrites_is_made_private_and_a_folder_that_was_there_is_left_alone(self):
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
		self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o755)     # not ours, so not changed (review R4)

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
	"""The undo after the fix round: which site it accepts."""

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

	def test_an_ordinary_twin_goes_to_the_roomier_seat_even_when_it_is_a_managers_seat(self):
		"""Owner, 25 Dec 2026: the script seats people into manager seats, within their places."""
		a = self.seat("Zq208 Twin Manager", self.role_a, seats=5)
		self.seat("Zq208 Twin Plain", self.role_a, seats=2)
		self.pos("Zq208 Twin Child", parent=a, company=self.company)
		who = self.person("Zq208Twin", self.role_a)
		frappe.db.commit()
		plan = self.go()
		self.assertEqual([r["position"] for r in plan["seating"] if r["employee"] == who], [a])
		self.assertNotIn(who, [r["employee"] for r in plan["by_hand"]])

	def test_today_an_ordinary_twin_with_room_is_passed_over_for_hr_when_the_roomier_seat_has_a_line(self):
		"""Two seats fit. The script picks the roomier, finds a reporting line points at it and stops there."""
		a = self.seat("Zq208 Twin Dotted", self.role_a, seats=5)
		plain = self.seat("Zq208 Twin Plain", self.role_a, seats=2)
		line = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": plain,
		                       "to_position": a, "line_type": "Functional"}).insert(ignore_permissions=True)
		self._cleanup.append(("Alvoraa Reporting Line", line.name))
		who = self.person("Zq208Twin", self.role_a)
		frappe.db.commit()
		plan = self.go()
		self.assertIn(who, [r["employee"] for r in plan["by_hand"]])
		# D8: the reason says the true thing - two seats fit and the roomier one has a line pointing at it
		self.assertIn("2 seats fit", [r for r in plan["by_hand"] if r["employee"] == who][0]["why"])

	def test_a_new_position_under_a_manager_seated_by_the_run_reports_to_the_managers_seat(self):
		"""The manager is seated by the run now. The team's new position reports to the manager's seat."""
		a = self.seat("Zq208 Lead Seat", self.role_a, seats=2)
		self.pos("Zq208 Lead Child", parent=a, company=self.company)
		boss = self.person("Zq208Lead", self.role_a)
		self.person("Zq208Member", self.role_b, boss=boss)
		frappe.db.commit()
		plan = self.go()
		self.assertEqual([r["position"] for r in plan["seating"] if r["employee"] == boss], [a])
		self.assertEqual([p["parent"] for p in plan["new_positions"]], [a])

	def test_today_a_position_the_run_makes_is_filled_even_when_it_manages_another(self):
		boss = self.person("Zq208NewBoss", self.role_b)
		self.person("Zq208NewReport", self.role_a, boss=boss)
		frappe.db.commit()
		plan = self.go()
		made = {p["title"]: p for p in plan["new_positions"]}
		parents = {p["parent"] for p in made.values()}
		self.assertIn(boss, [r["employee"] for r in plan["seating"] if r["position"] in parents])


class ScriptQARoundThree(ScriptBase):
	"""Owner, 25 Dec 2026: the script seats people into manager seats, and adds places when a
	manager seat is short by 3 or fewer. Everything is counted from the database, not the sheets."""

	def person(self, *a, **kw):
		"""An unseated person: the joiner hook may have seated them on insert, so take that link away."""
		name = super().person(*a, **kw)
		for link in frappe.get_all(ASSIGNMENT, filters={"employee": name}, pluck="name"):
			frappe.delete_doc(ASSIGNMENT, link, force=True, ignore_permissions=True, delete_permanently=True)
		return name

	def manager_seat(self, title="Zq208 Lead Seat", seats=1, child=True):
		seat = self.seat(title, self.role_a, seats=seats)
		if child:
			self.pos(title + " Child", parent=seat, company=self.company)
		return seat

	def people(self, n, designation=None, stem="Zq208Wait"):
		return [self.person("%s%02d" % (stem, i), designation or self.role_a) for i in range(n)]

	def line_to(self, target):
		other = self.seat("Zq208 Line From", self._make("Designation", "designation_name", "Zq208 Liner"))
		doc = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": other,
		                      "to_position": target, "line_type": "Functional"}).insert(ignore_permissions=True)
		self._cleanup.append(("Alvoraa Reporting Line", doc.name))

	def in_seat(self, position, day=AS_AT):
		return sorted(r.employee for r in frappe.get_all(
			ASSIGNMENT, filters={"position": position},
			fields=["employee", "from_date", "to_date"], limit_page_length=0)
			if str(r.from_date) <= day and (not r.to_date or str(r.to_date) >= day))

	def places(self, position):
		return frappe.db.get_value(POSITION, position, "seats")

	def over_capacity(self):
		"""Every seat, on the run day and on every later day somebody starts in it."""
		out = []
		rows = frappe.get_all(ASSIGNMENT, fields=["position", "weight", "from_date", "to_date"],
		                      limit_page_length=0)
		for pos in {r.position for r in rows}:
			mine = [r for r in rows if r.position == pos]
			for day in {AS_AT} | {str(r.from_date) for r in mine if str(r.from_date) > AS_AT}:
				held = sum(r.weight for r in mine if str(r.from_date) <= day
				           and (not r.to_date or str(r.to_date) >= day)) / 100.0
				if held > self.places(pos) + 0.01:
					out.append((pos, day, held, self.places(pos)))
		return out

	def run_it(self):
		frappe.db.commit()
		self.go()
		return self.go(apply=True)["plan"]

	def rows_of(self, sheet):
		import csv

		with open(os.path.join(self.out, sheet), encoding="utf-8-sig") as f:
			return list(csv.DictReader(f))

	def made_links(self):
		return frappe.get_all(ASSIGNMENT, filters={"reason": ("like", "Seated from the reporting structure%")},
		                      fields=["employee", "position", "weight"], limit_page_length=0)

	# ── the boundary: 3 places, 1 held, so 2 free. short = waiting - 2 ──

	def boundary(self, waiting):
		seat = self.manager_seat(seats=3)
		self.assign(self.person("Zq208Sitting", self.role_a), seat)
		who = self.people(waiting)
		plan = self.run_it()
		return seat, who, plan

	def test_short_by_2_is_raised_by_2_and_everybody_is_seated(self):
		seat, who, plan = self.boundary(4)
		self.assertEqual(self.places(seat), 5)
		self.assertEqual(len(set(who) & set(self.in_seat(seat))), 4)
		self.assertEqual(plan["by_hand"], [])
		self.assertEqual(self.over_capacity(), [])

	def test_short_by_3_is_raised_by_3_and_everybody_is_seated(self):
		seat, who, plan = self.boundary(5)
		self.assertEqual(self.places(seat), 6)
		self.assertEqual(len(set(who) & set(self.in_seat(seat))), 5)
		self.assertEqual(plan["by_hand"], [])

	def test_short_by_4_seats_nobody_and_raises_nothing(self):
		seat, who, plan = self.boundary(6)
		self.assertEqual(self.places(seat), 3)
		self.assertEqual(set(who) & set(self.in_seat(seat)), set())
		self.assertEqual(frappe.db.count(ASSIGNMENT, {"employee": ("in", who)}), 0)
		rows = self.rows_of("7-hr-to-seat-by-hand.csv")
		self.assertEqual({r["Employee ID"] for r in rows}, set(who))
		self.assertEqual({r["HR must raise the seat by"] for r in rows}, {"4"})

	def test_short_by_34_is_judged_once_for_the_seat_and_never_takes_the_first_3(self):
		seat = self.manager_seat()
		self.assign(self.person("Zq208Sitting", self.role_a), seat)
		who = self.people(34)
		self.run_it()
		self.assertEqual((self.places(seat), len(self.in_seat(seat))), (1, 1))
		self.assertEqual(frappe.db.count(ASSIGNMENT, {"employee": ("in", who)}), 0)

	def test_a_seat_that_only_becomes_a_manager_seat_through_its_sitters_new_team(self):
		seat = self.seat("Zq208 Quiet Seat", self.role_a)
		sitter = self.person("Zq208Sitting", self.role_a)
		self.assign(sitter, seat)
		who = self.people(4)
		self.person("Zq208Member", self.role_b, boss=sitter)
		plan = self.run_it()
		self.assertEqual([p["parent"] for p in plan["new_positions"]], [seat])
		self.assertEqual((self.places(seat), self.in_seat(seat)), (1, [sitter]))
		self.assertEqual({r["employee"] for r in plan["by_hand"]}, set(who))

	def test_a_dotted_line_wins_over_the_manager_rule(self):
		seat = self.manager_seat(seats=5)
		self.line_to(seat)
		who = self.people(2)
		plan = self.run_it()
		self.assertEqual((self.places(seat), self.in_seat(seat)), (5, []))
		self.assertEqual({r["employee"] for r in plan["by_hand"]}, set(who))

	def test_a_new_team_under_a_manager_left_to_hr_still_reports_to_the_seat_they_fit(self):
		"""D7 for the case that is still left to HR: a dotted-line seat."""
		seat = self.manager_seat(child=False, seats=2)
		self.line_to(seat)
		boss = self.people(1)[0]
		self.person("Zq208Member", self.role_b, boss=boss)
		plan = self.run_it()
		self.assertIn(boss, [r["employee"] for r in plan["by_hand"]])
		self.assertEqual([p["parent"] for p in plan["new_positions"]], [seat])

	# ── part shares ──

	def part_shares(self, waiting):
		seat = self.manager_seat()
		self.assign(self.person("Zq208Half", self.role_a), seat, weight=50)
		self.assign(self.person("Zq208Quarter", self.role_a), seat, weight=25)
		who = self.people(waiting)
		self.run_it()
		return seat, who

	def test_part_shares_short_by_3_after_rounding_up_is_raised_to_fit(self):
		seat, who = self.part_shares(3)        # 0.75 held in 1 place, 3 waiting: short 2.75
		self.assertEqual(self.places(seat), 4)
		self.assertEqual(len(set(who) & set(self.in_seat(seat))), 3)
		self.assertEqual(self.over_capacity(), [])

	def test_part_shares_short_by_just_over_3_seats_nobody(self):
		seat, who = self.part_shares(4)        # short 3.75
		self.assertEqual(self.places(seat), 1)
		self.assertEqual(set(who) & set(self.in_seat(seat)), set())

	# ── a link that starts later (N1) ──

	def test_a_future_link_counts_as_a_place_and_its_person_gets_no_second_one(self):
		seat = self.seat("Zq208 Later Seat", self.role_a)
		later = self.person("Zq208Later", self.role_a, joined="2027-01-10")
		self.assign(later, seat, from_date="2027-01-10")
		now = self.person("Zq208Now", self.role_a)
		self.run_it()
		self.assertEqual(frappe.db.count(ASSIGNMENT, {"employee": later}), 1)
		self.assertEqual(self.places(seat), 2)
		self.assertEqual(self.in_seat(seat), [now])
		self.assertEqual(self.over_capacity(), [])

	def test_a_future_link_counts_towards_the_manager_shortage(self):
		seat = self.manager_seat()
		later = self.person("Zq208Later", self.role_a, joined="2027-01-10")
		self.assign(later, seat, from_date="2027-01-10")
		who = self.people(4)                   # 1 place, promised: short by 4
		self.run_it()
		self.assertEqual(self.places(seat), 1)
		self.assertEqual(frappe.db.count(ASSIGNMENT, {"employee": ("in", who)}), 0)

	def test_a_leavers_link_that_starts_later_is_deleted_and_takes_no_place(self):
		"""Fixed (R3-1): it is a never-held link, so it is on sheet 2 and deleted, and it fills nothing."""
		seat = self.seat("Zq208 Ghost Seat", self.role_a)
		gone = self.person("Zq208Ghost", self.role_a)
		self.assign(gone, seat, from_date="2027-01-10")
		frappe.db.set_value("Employee", gone, {"status": "Left", "relieving_date": "2026-12-01"})
		now = self.person("Zq208Now", self.role_a)
		plan = self.run_it()
		self.assertEqual([r["employee"] for r in plan["deletes"] if r["employee"] == gone], [gone])
		self.assertEqual((self.places(seat), self.in_seat(seat)), (1, [now]))

	# ── the whole run ──

	def mixed(self):
		"""A leaver, a manager seat raised by 2, one short by 4, an ordinary raise, a new position."""
		lead = self.manager_seat("Zq208 Lead Seat")
		self.assign(self.person("Zq208Sitting", self.role_a), lead)
		near = self.people(2, stem="Zq208Near")
		role_c = self._make("Designation", "designation_name", "Zq208 Guard")
		far = self.seat("Zq208 Far Seat", role_c)
		self.pos("Zq208 Far Child", parent=far, company=self.company)
		far_people = self.people(5, role_c, stem="Zq208Far")    # 1 free, 5 waiting: short 4
		role_d = self._make("Designation", "designation_name", "Zq208 Packer")
		plain = self.seat("Zq208 Plain Seat", role_d)
		gone = self.person("Zq208Gone", role_d)
		self.assign(gone, plain)
		frappe.db.set_value("Employee", gone, {"status": "Left", "relieving_date": "2026-12-01"})
		packers = self.people(6, role_d, stem="Zq208Pack")
		boss = near[0]
		self.person("Zq208Porter", self.role_b, boss=boss)
		return frappe._dict(lead=lead, far=far, plain=plain, near=near, far_people=far_people,
		                    packers=packers, gone=gone)

	def test_the_sheets_and_the_summary_agree_with_what_was_written(self):
		f = self.mixed()
		frappe.db.commit()
		seats_before = dict(frappe.get_all(POSITION, fields=["name", "seats"], as_list=True))
		self.go()
		self.go(apply=True)
		made = self.made_links()
		sheet4 = self.rows_of("4-people-to-seat.csv")
		self.assertEqual(sorted((r["Employee ID"], r["Seat"]) for r in sheet4),
		                 sorted((r.employee, r.position) for r in made))
		parents = set(frappe.get_all(POSITION, filters={"reports_to_position": ("is", "set")},
		                             pluck="reports_to_position"))
		for r in sheet4:
			self.assertEqual(r["Manager's seat?"], "yes" if r["Seat"] in parents else "no", r)
		seats_after = dict(frappe.get_all(POSITION, fields=["name", "seats"], as_list=True))
		raised = {p: (int(seats_before[p]), int(seats_after[p])) for p in seats_before
		          if seats_before[p] != seats_after[p]}
		sheet5 = self.rows_of("5-seat-counts-to-raise.csv")
		self.assertEqual({r["Position"]: (int(r["Seats now"]), int(r["Seats after"])) for r in sheet5}, raised)
		self.assertEqual({r["Position"]: r["Manager's seat?"] for r in sheet5},
		                 {f.lead: "yes", f.plain: "no"})
		sheet7 = self.rows_of("7-hr-to-seat-by-hand.csv")
		self.assertEqual({r["Employee ID"] for r in sheet7}, set(f.far_people))
		self.assertEqual(frappe.db.count(ASSIGNMENT, {"employee": ("in", f.far_people)}), 0)
		with open(os.path.join(self.out, "summary.txt")) as s:
			summary = s.read()
		for line in ("People seated: %d\n" % len(made),
		             "People this run seats into a manager's seat: %d\n"
		             % sum(1 for r in made if r.position in parents),
		             "Seat counts raised: %d positions, %d places\n"
		             % (len(raised), sum(b - a for a, b in raised.values())),
		             "New positions: %d\n" % (len(seats_after) - len(seats_before)),
		             "short by more than 3 places): %d\n" % len(f.far_people)):
			self.assertIn(line, summary)
		self.assertEqual(self.over_capacity(), [])

	def test_after_apply_a_second_dry_run_in_a_new_folder_finds_nothing_to_do(self):
		f = self.mixed()
		self.run_it()
		before = self.state()
		import shutil

		shutil.rmtree(self.out)
		plan = self.go()
		self.assertEqual([plan[k] for k in ("leavers", "deletes", "new_positions", "seating", "raises")],
		                 [[], [], [], [], []])
		self.assertEqual({r["employee"] for r in plan["by_hand"]}, set(f.far_people))
		self.assertEqual(self.state(), before)

	def test_a_second_run_in_the_same_folder_is_refused_and_the_first_can_still_be_undone(self):
		self.mixed()
		frappe.db.commit()
		s0 = self.state()
		self.run_it()
		s1, undo = self.state(), self.load("undo.json")
		self.people(1, stem="Zq208Late")
		frappe.db.commit()
		with self.assertRaises(SystemExit):      # a dry run would overwrite the sheets the first run was approved on
			self.go()
		with self.assertRaises(SystemExit):
			self.go(apply=True)
		self.assertEqual((self.state(), self.load("undo.json")), (s1, undo))
		self.go(undo=True)
		self.assertEqual(self.state(), s0)

	def test_undo_after_a_manager_raise_is_exact_and_the_notes_say_undone(self):
		f = self.mixed()
		frappe.db.commit()
		s0 = self.state()
		self.run_it()
		self.assertEqual(self.places(f.lead), 3)
		run = self.load("undo.json")["run"]
		marked = frappe.db.count("Comment", {"content": ("like", "ALV-793 seat clean-up run " + run + "%")})
		self.assertTrue(marked)
		self.go(undo=True)
		self.assertEqual(self.state(), s0)
		self.assertEqual(frappe.db.count("Comment", {"content": ("like", "ALV-793 seat clean-up run " + run + "%")}), 0)
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": f.lead,
		                                             "content": ("like", "Undone: ALV-793%" + run + "%")}))

	def test_undoing_an_older_folder_under_a_newer_one_leaves_no_seat_over_full(self):
		seat = self.manager_seat()
		self.people(2)
		self.run_it()
		first = self.out
		second = tempfile.mkdtemp(prefix="alv793-qa2-")
		try:
			self.out = second
			self.people(2, stem="Zq208Late")
			self.run_it()
			self.out = first
			self.go(undo=True)
		finally:
			import shutil

			shutil.rmtree(second, ignore_errors=True)
			self.out = first
		self.assertEqual(self.over_capacity(), [])
		self.assertEqual(len(self.in_seat(seat)), 2)

	def test_undo_does_not_reopen_a_leaver_into_a_place_hr_has_since_filled(self):
		"""Fixed (R3-2): the place stays with the person HR put there; the undo says who was not put back."""
		seat = self.seat("Zq208 Refill Seat", self.role_a)
		gone = self.person("Zq208Gone", self.role_a)
		self.assign(gone, seat)
		frappe.db.set_value("Employee", gone, {"status": "Left", "relieving_date": "2026-12-01"})
		self.run_it()
		new = self.person("Zq208HrPut", self.role_b)
		self.assign(new, seat, from_date=AS_AT)
		frappe.db.commit()
		self.go(undo=True)
		self.assertEqual((self.places(seat), sorted(self.in_seat(seat))), (1, [new]))

	def test_every_file_is_0600_and_the_folder_the_script_makes_is_0700(self):
		import shutil

		self.mixed()
		frappe.db.commit()
		shutil.rmtree(self.out)
		self.go()
		self.go(apply=True)
		self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o700)
		modes = {n: stat.S_IMODE(os.stat(os.path.join(self.out, n)).st_mode) for n in os.listdir(self.out)}
		self.assertEqual(len(modes), 10, modes)
		self.assertEqual(set(modes.values()), {0o600}, modes)
