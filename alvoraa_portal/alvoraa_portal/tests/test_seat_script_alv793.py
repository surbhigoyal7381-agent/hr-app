"""ALV-793: the one-time seat script - dry run, apply, undo.

The people here are made up. The fixture has the SHAPE of a real company's register (a leaver
who is Left, one who left before the link began, one marked Inactive, a seat that is full, two
seats that match the same person, a group with no position, a person with no designation) and
nothing from any real file.
"""

import importlib.util
import os
import stat
import tempfile

import frappe

import hrms.alvoraa_org_structure.register as register
from alvoraa_portal.tests.test_leaver_seat_208 import Seat208
from hrms.alvoraa_org_structure.tests.test_org_structure import _company, _gender

ASSIGNMENT = register.ASSIGNMENT
AS_AT = "2026-12-24"
COMPANY = None     # the site's own first company, set in setUp: a new company would change what _company() returns for every later test module


def script():
	"""The script. CI copies only the apps into the bench, so scripts/ sits in GITHUB_WORKSPACE
	there and four folders above this file locally. A missing file fails the test."""
	repo = os.environ.get("GITHUB_WORKSPACE") or os.path.abspath(
		os.path.join(os.path.dirname(__file__), *[".."] * 4))
	path = os.path.join(repo, "scripts", "alv793_seat_the_unseated.py")
	assert os.path.exists(path), "the script is not at " + path
	spec = importlib.util.spec_from_file_location("alv793_script", path)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


class TestTheSeatScript(Seat208):
	def setUp(self):
		super().setUp()
		global COMPANY
		COMPANY = _company()
		self.script = script()
		self.out = tempfile.mkdtemp(prefix="alv793-test-")
		self.north, self.south = self.branch("S208 North"), self.branch("S208 South")
		self.manager = self._make("Designation", "designation_name", "S208 Manager")
		self.cashier = self._make("Designation", "designation_name", "S208 Cashier Role")
		self.guard = self._make("Designation", "designation_name", "S208 Guard")
		self.clerk = self._make("Designation", "designation_name", "S208 Clerk")
		self.sales = self._dept("S208 Sales")
		self.accounts = self._dept("S208 Accounts")
		self._shape()

	def tearDown(self):
		import shutil

		shutil.rmtree(self.out, ignore_errors=True)
		super().tearDown()

	def _dept(self, name):
		return self.dept(name, COMPANY)

	def person(self, name, designation=None, department=None, branch=None, boss=None):
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": name, "company": COMPANY, "date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01", "gender": _gender(), "status": "Active",
			"designation": designation, "department": department, "branch": branch, "reports_to": boss,
		}).insert(ignore_permissions=True)
		self._people.append(doc.name)
		return doc.name

	def seat(self, title, designation, department, branch, seats):
		return self.pos(title, seats=seats, company=COMPANY, designation=designation,
		                department=department, branch=branch).name

	def _shape(self):
		"""People first, seats after, so the joiner rule seats nobody by itself."""
		p, n, s = self.person, self.north, self.south
		self.boss = p("Boss208", self.manager, self.sales, n)
		self.anil = p("Anil208", self.manager, self.sales, n)
		self.early = p("Early208", self.clerk, self.sales, s)
		self.idle = p("Idle208", self.clerk, self.sales, s)
		self.c1, self.c2 = (p("CashA208", self.cashier, self.sales, n), p("CashB208", self.cashier, self.sales, n))
		self.twin_a = p("TwinA208", self.cashier, self.accounts, s)
		self.u1 = p("U1Cash208", self.cashier, self.sales, n, self.boss)
		self.u2 = p("U2Cash208", self.cashier, self.accounts, s, self.boss)
		self.u3 = p("U3Guard208", self.guard, self.sales, n, self.boss)
		self.u4 = p("U4Guard208", self.guard, self.sales, n, self.boss)
		self.u5 = p("U5NoRole208", None, self.sales, n)
		self.u6 = p("U6Cash208", self.cashier, self.accounts, n, self.u3)
		self.future = p("Future208", self.clerk, self.sales, s)
		self.hand_a = p("HandA208", self.clerk, self.accounts, n)      # only fit is a manager's seat
		self.hand_b = p("HandB208", self.clerk, self.accounts, s)      # only fit has a line pointing at it
		self.hand_c = p("HandC208", self.clerk, self.accounts, n)      # second person for the manager's seat

		self.pm = self.seat("Manager Sales North 208", self.manager, self.sales, n, 2)
		self.pc = self.seat("Cashier Sales North 208", self.cashier, self.sales, n, 2)
		self.pt1 = self.seat("Cashier Accounts South A 208", self.cashier, self.accounts, s, 1)
		self.pt2 = self.seat("Cashier Accounts South B 208", self.cashier, self.accounts, s, 1)
		self.pl = self.seat("Clerk Sales South 208", self.clerk, self.sales, s, 3)
		for who, where in ((self.boss, self.pm), (self.anil, self.pm), (self.c1, self.pc),
		                   (self.c2, self.pc), (self.twin_a, self.pt1), (self.idle, self.pl)):
			self.assign(who, where)
		self.assign(self.early, self.pl, from_date="2026-10-14")
		self.assign(self.future, self.pl)
		self.pmgr = self.seat("Clerk Accounts North 208", self.clerk, self.accounts, n, 1)
		self.pos("Under Clerk Accounts 208", parent=self.pmgr, seats=1, company=COMPANY)
		self.pdot = self.seat("Clerk Accounts South 208", self.clerk, self.accounts, s, 1)
		line = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": self.pl,
		                       "to_position": self.pdot, "line_type": "Functional"}).insert(ignore_permissions=True)
		self._cleanup.append(("Alvoraa Reporting Line", line.name))
		# Anil's link already carries an end date still to come; undo must give back exactly this.
		frappe.db.set_value(ASSIGNMENT, {"employee": self.anil}, "to_date", "2026-12-30")
		frappe.db.set_value("Employee", self.future, {"status": "Left", "relieving_date": "2027-01-15"})
		frappe.db.set_value("Employee", self.anil, {"status": "Left", "relieving_date": "2026-12-20"})
		frappe.db.set_value("Employee", self.early, {"status": "Left", "relieving_date": "2026-10-05"})
		frappe.db.set_value("Employee", self.idle, {"status": "Inactive"})
		frappe.db.commit()

	def rows(self):
		return sorted((r.name, str(r.to_date)) for r in frappe.get_all(ASSIGNMENT, fields=["name", "to_date"]))

	def seats(self):
		return sorted((r.name, r.seats) for r in frappe.get_all("Alvoraa Position", fields=["name", "seats"]))

	def another_folder_dry_run(self):
		"""A dry run in a new folder: one folder takes one run, and a dry run over an applied run is refused."""
		import shutil

		self.second = tempfile.mkdtemp(prefix="alv793-second-")
		self.addCleanup(shutil.rmtree, self.second, True)
		return self.script.run("test_site", COMPANY, self.second, as_at=AS_AT, _in_test_site=True)

	def go(self, **kw):
		return self.script.run("test_site", COMPANY, self.out, as_at=AS_AT, _in_test_site=True, **kw)

	def test_a_dry_run_writes_the_sheets_and_changes_nothing(self):
		before = (self.rows(), self.seats())
		plan = self.go()
		self.assertEqual((self.rows(), self.seats()), before)
		for name in ("1-leavers-to-free.csv", "2-links-to-delete.csv", "3-positions-to-add.csv",
		             "4-people-to-seat.csv", "5-seat-counts-to-raise.csv", "6-needs-a-look.csv", "summary.txt"):
			self.assertTrue(os.path.exists(os.path.join(self.out, name)), name)
		text = open(os.path.join(self.out, "1-leavers-to-free.csv"), encoding="utf-8-sig").read()
		self.assertIn("Marked Inactive - please confirm", text)
		mine = {self.anil, self.idle, self.early, self.u5}
		self.assertEqual(sorted(r["employee"] for r in plan["leavers"] if r["employee"] in mine),
		                 sorted([self.anil, self.idle]))
		self.assertEqual([r["employee"] for r in plan["deletes"] if r["employee"] in mine], [self.early])
		self.assertIn(self.u5, [r["employee"] for r in plan["look"]])
		# a last day still to come is not written; the person goes on the needs-a-look sheet
		self.assertNotIn(self.future, [r["employee"] for r in plan["leavers"]])
		self.assertIn(self.future, [r["employee"] for r in plan["look"]])
		# a dotted-line seat is for HR, with the reason, and not in the seating list. The manager seat is
		# short by 1 place, so the run raises it and seats both clerks (owner, 25 Dec 2026).
		hand = {r["employee"]: r for r in plan["by_hand"]}
		self.assertEqual(set(hand) & {self.hand_a, self.hand_b, self.hand_c}, {self.hand_b})
		self.assertIn("reporting line", hand[self.hand_b]["why"])
		self.assertEqual(hand[self.hand_b]["raise_by"], 0)
		self.assertEqual({r["employee"]: r["position"] for r in plan["seating"]
		                  if r["employee"] in (self.hand_a, self.hand_c)}, {self.hand_a: self.pmgr, self.hand_c: self.pmgr})
		self.assertEqual([(r["from"], r["to"]) for r in plan["raises"] if r["position"] == self.pmgr], [(1.0, 2.0)])
		sheet = open(os.path.join(self.out, "7-hr-to-seat-by-hand.csv"), encoding="utf-8-sig").read()
		self.assertIn(self.hand_b, sheet)
		self.assertNotIn(self.hand_a, sheet)

	def test_apply_is_refused_without_a_dry_run_and_when_the_plan_has_moved(self):
		with self.assertRaises(SystemExit):
			self.go(apply=True)
		self.go()
		frappe.db.set_value("Employee", self.u4, "status", "Inactive")     # the data moved after the sheets
		with self.assertRaises(SystemExit):
			self.go(apply=True)

	def test_apply_does_all_three_things_and_touches_no_existing_position_but_its_seat_count(self):
		self.go()
		out = self.go(apply=True)
		self.assertEqual(out["existing_positions_changed_beyond_seats"], [])
		link = lambda e: frappe.get_all(ASSIGNMENT, filters={"employee": e}, fields=["position", "to_date"])
		# 1. leavers
		self.assertEqual(str(link(self.anil)[0].to_date), "2026-12-20")
		self.assertEqual(str(link(self.idle)[0].to_date), "2026-12-23")
		self.assertEqual(link(self.early), [])
		self.assertEqual(link(self.future)[0].to_date, None)
		# owner, 24 Dec 2026: manager and dotted-line seats are for HR; the ordinary seat is still filled
		self.assertEqual([r.position for r in link(self.hand_a)], [self.pmgr])        # a manager seat, short by 1
		self.assertEqual(link(self.hand_b), [])
		# 3. the unseated
		self.assertEqual([r.position for r in link(self.u1)], [self.pc])
		self.assertEqual([r.position for r in link(self.u2)], [self.pt2])
		self.assertEqual(link(self.u5), [])
		new = [p for p in frappe.get_all("Alvoraa Position", filters={"company": COMPANY},
		                                 fields=["name", "seats", "reports_to_position", "designation"])
		       if p.name not in (self.pm, self.pc, self.pt1, self.pt2, self.pl)]
		guards = [p for p in new if p.designation == self.guard]
		self.assertEqual((len(guards), guards[0].seats, guards[0].reports_to_position), (1, 2.0, self.pm))
		self.assertEqual({r.position for r in link(self.u3)} | {r.position for r in link(self.u4)}, {guards[0].name})
		# 2. a new position whose manager is only seated by this run points at the new seat
		six = [p for p in new if p.designation == self.cashier]
		self.assertEqual(six[0].reports_to_position, guards[0].name)
		# the full seat grew by one, and only that one
		self.assertEqual(dict(self.seats())[self.pc], 3.0)
		self.assertEqual(dict(self.seats())[self.pm], 2.0)

	def test_a_second_dry_run_finds_nothing_to_do(self):
		self.go()
		self.go(apply=True)
		plan = self.another_folder_dry_run()
		self.assertEqual((plan["leavers"], plan["deletes"], plan["new_positions"], plan["seating"]), ([], [], [], []))

	def test_undo_puts_every_row_back(self):
		before = (self.rows(), self.seats(), sorted(frappe.get_all("Alvoraa Position", pluck="name")))
		self.go()
		self.go(apply=True)
		self.assertNotEqual(self.rows(), before[0])
		self.go(undo=True)
		self.assertEqual((self.rows(), self.seats(), sorted(frappe.get_all("Alvoraa Position", pluck="name"))), before)

	def test_somebody_on_the_skip_list_is_neither_freed_nor_seated(self):
		skip = os.path.join(self.out, "skip.txt")
		with open(skip, "w") as f:
			f.write(self.idle + "\n" + self.u1 + "\n")
		plan = self.go(skip_file=skip)
		self.assertNotIn(self.idle, [r["employee"] for r in plan["leavers"]])
		self.assertNotIn(self.u1, [r["employee"] for r in plan["seating"]])

	def test_the_sheets_must_stay_outside_the_repository(self):
		inside = os.path.join(os.path.dirname(self.script.__file__), "..", "alv793-sheets")
		with self.assertRaises(SystemExit):
			self.script.run("test_site", COMPANY, inside, as_at=AS_AT, _in_test_site=True)

	def test_apply_is_refused_when_the_dry_run_was_for_another_site_or_company(self):
		import json

		self.go()
		path = os.path.join(self.out, "plan.json")
		saved = json.load(open(path))
		for key in ("site", "company"):
			json.dump(dict(saved, **{key: "somewhere else"}), open(path, "w"))
			before = self.rows()
			with self.assertRaises(SystemExit):
				self.go(apply=True)
			self.assertEqual(self.rows(), before, key)

	def test_undo_is_refused_for_another_site_or_company(self):
		import json

		self.go()
		self.go(apply=True)
		path = os.path.join(self.out, "undo.json")
		saved = json.load(open(path))
		after = self.rows()
		for key in ("site", "company"):
			json.dump(dict(saved, **{key: "somewhere else"}), open(path, "w"))
			with self.assertRaises(SystemExit):
				self.go(undo=True)
			self.assertEqual(self.rows(), after, key)

	def test_the_files_are_readable_by_their_owner_only(self):
		old = os.umask(0o022)
		try:
			self.go()
		finally:
			os.umask(old)
		modes = [os.stat(os.path.join(self.out, n)).st_mode & 0o077
		         for n in ("1-leavers-to-free.csv", "6-needs-a-look.csv", "plan.json", "summary.txt")]
		self.assertEqual(modes, [0, 0, 0, 0])
		self.assertIn("30 days", open(os.path.join(self.out, "summary.txt")).read())

	def test_the_run_id_and_the_operator_are_kept(self):
		import json

		self.go(operator="Test Operator")
		plan = json.load(open(os.path.join(self.out, "plan.json")))
		self.go(apply=True, operator="Test Operator")
		undo = json.load(open(os.path.join(self.out, "undo.json")))
		self.assertEqual((undo["run"], undo["operator"]), (plan["run"], "Test Operator"))
		self.assertEqual(plan["operator"], "Test Operator")
		self.assertTrue(undo["started"])

	def test_a_deleted_link_is_kept_in_deleted_documents(self):
		link = frappe.db.get_value(ASSIGNMENT, {"employee": self.early})
		self.go()
		self.go(apply=True)
		self.assertFalse(frappe.db.exists(ASSIGNMENT, link))
		self.assertTrue(frappe.db.exists("Deleted Document",
		                                 {"deleted_doctype": ASSIGNMENT, "deleted_name": link}))

	def test_undo_is_refused_on_a_copy_the_run_never_touched(self):
		"""A copy taken before the run. Its undo file is the real one, untouched; only the site differs:
		HR has edited one seat count there."""
		import json

		self.go()
		self.go(apply=True)
		path = os.path.join(self.out, "undo.json")
		saved = json.load(open(path))
		self.go(undo=True)                         # the site is now as it was before the run
		frappe.db.delete("Deleted Document", {"deleted_doctype": ("in", [ASSIGNMENT, "Alvoraa Position"])})
		frappe.db.set_value("Alvoraa Position", self.pc, "seats", 7)
		json.dump(saved, open(path, "w"))
		with self.assertRaises(SystemExit):
			self.go(undo=True)
		self.assertEqual(frappe.db.get_value("Alvoraa Position", self.pc, "seats"), 7)

	# ── review round: one run per folder, a trail that stays, no seat lowered under its people ──

	def test_a_second_apply_into_a_folder_that_holds_an_undo_file_is_refused(self):
		"""One folder takes one run. The operator is told to use a new folder; nothing is written."""
		self.go()
		self.go(apply=True)
		kept = open(os.path.join(self.out, "undo.json")).read()
		self.person("Late208", self.cashier, self.sales, self.north)          # something for a second run to do
		frappe.db.commit()
		plan = self.another_folder_dry_run()
		self.assertTrue(plan["seating"], "control: a second run would have work to do")
		import shutil
		shutil.copy(os.path.join(self.second, "plan.json"), os.path.join(self.out, "plan.json"))
		before = (self.rows(), self.seats())
		with self.assertRaises(SystemExit) as why:
			self.go(apply=True)
		self.assertIn("new --out-dir", str(why.exception))
		self.assertEqual((self.rows(), self.seats()), before)
		self.assertEqual(sorted(n for n in os.listdir(self.out) if n.startswith("undo")), ["undo.json"])
		self.assertEqual(open(os.path.join(self.out, "undo.json")).read(), kept)

	def _notes(self, like):
		return frappe.db.count("Comment", {"content": ("like", like)})

	def test_undo_keeps_the_runs_notes_as_undone_and_none_still_counts_as_a_mark(self):
		self.go()
		self.go(apply=True)
		run = self.script.json.load(open(os.path.join(self.out, "undo.json")))["run"]
		marks = self._notes(self.script.NOTE + run + ":%")
		# a position the run made takes its own notes with it when undo removes it
		on_made = self._notes(self.script.NOTE + run + ": position made")
		self.assertGreater(on_made, 0)
		self.assertGreater(marks, 0, "control: the run wrote notes")
		self.assertEqual(self._notes("Seated%"), 0, "a note on an ended link must not read as a seating")
		self.go(undo=True)
		self.assertEqual(self._notes(self.script.NOTE + run + ":%"), 0)
		self.assertEqual(self._notes("Undone: " + self.script.NOTE + run + ":%"), marks - on_made)
		with self.assertRaises(SystemExit):        # nothing left that counts, so a second undo is refused
			self.go(undo=True)

	def test_undo_writes_a_history_row_for_a_reopened_link_and_a_restored_seat_count(self):
		link = frappe.db.get_value(ASSIGNMENT, {"employee": self.anil})
		versions = lambda dt, name: frappe.db.count("Version", {"ref_doctype": dt, "docname": name})
		self.go()
		self.go(apply=True)
		before = (versions(ASSIGNMENT, link), versions("Alvoraa Position", self.pc))
		self.go(undo=True)
		self.assertEqual(versions(ASSIGNMENT, link), before[0] + 1)
		self.assertEqual(versions("Alvoraa Position", self.pc), before[1] + 1)

	def test_undo_does_not_lower_a_seat_below_the_people_now_in_it(self):
		"""HR seated somebody by hand after the run. The seat count stays; everything else is undone."""
		import contextlib
		import io

		self.go()
		self.go(apply=True)
		self.assertEqual(dict(self.seats())[self.pc], 3.0)
		hand = self.person("HandSeated208", self.cashier, self.sales, self.north)
		frappe.db.set_value("Alvoraa Position", self.pc, "seats", 4)       # HR raised it, then seated
		self.assign(hand, self.pc)
		frappe.db.commit()
		said = io.StringIO()
		with contextlib.redirect_stdout(said):
			self.go(undo=True)
		self.assertEqual(dict(self.seats())[self.pc], 4.0)
		self.assertIn(self.pc, said.getvalue())
		self.assertEqual(str(frappe.db.get_value(ASSIGNMENT, {"employee": self.anil}, "to_date")), "2026-12-30")
		self.assertFalse(frappe.db.exists(ASSIGNMENT, {"employee": self.u1}))

	def test_only_the_scripts_own_files_are_made_private_and_the_umask_is_given_back(self):
		fresh = os.path.join(self.out, "made-by-the-script")
		stranger = os.path.join(self.out, "somebody-elses.txt")
		open(stranger, "w").write("x")
		os.chmod(stranger, 0o644)
		os.chmod(self.out, 0o755)
		old = os.umask(0o022)
		try:
			self.script.run("test_site", COMPANY, fresh, as_at=AS_AT, _in_test_site=True)
			self.go()
			after = os.umask(0o022)
		finally:
			os.umask(old)
		self.assertEqual(after, 0o022, "the script left its own umask behind")
		self.assertEqual(stat.S_IMODE(os.stat(fresh).st_mode), 0o700)
		self.assertEqual(stat.S_IMODE(os.stat(stranger).st_mode), 0o644)
		self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o755)

	# ── manager seats are filled by the run (owner, 25 Dec 2026) ──

	def _by_hand_for(self, plan, seat):
		return sorted(r["employee"] for r in plan["by_hand"] if r["position"] == seat)

	def _more_waiting(self, n, designation, department):
		return [self.person("More%d208" % i, designation, department, self.north) for i in range(n)]

	def test_a_manager_seat_with_room_is_filled_by_the_run_and_a_dotted_line_seat_is_not(self):
		frappe.db.set_value("Alvoraa Position", self.pmgr, "seats", 2)       # room for both clerks
		plan = self.go()
		seated = {r["employee"]: r["position"] for r in plan["seating"]}
		self.assertEqual((seated.get(self.hand_a), seated.get(self.hand_c)), (self.pmgr, self.pmgr))
		self.assertEqual(self._by_hand_for(plan, self.pmgr), [])
		self.assertEqual(self._by_hand_for(plan, self.pdot), [self.hand_b])    # dotted line: still by hand
		self.assertNotIn(self.pmgr, [r["position"] for r in plan["raises"]])
		self.go(apply=True)
		self.assertEqual(sorted(r.position for r in frappe.get_all(ASSIGNMENT, filters={"employee": ("in", [self.hand_a, self.hand_c])}, fields=["position"])),
		                 [self.pmgr, self.pmgr])

	def test_a_manager_seat_short_by_the_limit_is_raised_and_all_are_seated_and_undo_is_exact(self):
		"""Owner, 25 Dec 2026: short by 3 or fewer, the run adds the places. 4 waiting, 1 free: short by 3."""
		self.assertEqual(self.script.MANAGER_SEAT_TOP_UP, 3)
		more = self._more_waiting(2, self.clerk, self.accounts)
		frappe.db.commit()
		before = (self.rows(), self.seats())
		plan = self.go()
		self.assertEqual(sorted(r["employee"] for r in plan["seating"] if r["position"] == self.pmgr),
		                 sorted([self.hand_a, self.hand_c] + more))
		self.assertEqual(self._by_hand_for(plan, self.pmgr), [])
		self.assertEqual([(r["from"], r["to"]) for r in plan["raises"] if r["position"] == self.pmgr], [(1.0, 4.0)])
		self.go(apply=True)
		self.assertEqual(dict(self.seats())[self.pmgr], 4.0)
		self.assertEqual(frappe.db.count(ASSIGNMENT, {"position": self.pmgr}), 4)
		self.go(undo=True)
		self.assertEqual((self.rows(), self.seats()), before)

	def test_a_manager_seat_short_by_more_than_the_limit_seats_nobody_and_is_not_raised(self):
		"""5 waiting, 1 free: short by 4. Nobody goes in, not even the first three."""
		more = self._more_waiting(3, self.clerk, self.accounts)
		frappe.db.commit()
		plan = self.go()
		self.assertEqual(self._by_hand_for(plan, self.pmgr), sorted([self.hand_a, self.hand_c] + more))
		self.assertNotIn(self.pmgr, [r["position"] for r in plan["raises"]])
		self.assertFalse(set(more) & {r["employee"] for r in plan["seating"]})
		self.assertEqual({r["raise_by"] for r in plan["by_hand"] if r["position"] == self.pmgr}, {4})
		sheet = open(os.path.join(self.out, "7-hr-to-seat-by-hand.csv"), encoding="utf-8-sig").read()
		self.assertIn("HR must raise the seat by", sheet)
		self.assertIn("short by more than 3", sheet)

	def test_a_seat_that_becomes_a_manager_seat_in_this_run_is_judged_like_one_that_already_is(self):
		"""The guards' boss sits in the cashier seat, so the new guard position will report to it.
		The cashier seat is full; four cashiers wait (short by 4), so none is seated."""
		for g in (self.u3, self.u4):
			frappe.db.set_value("Employee", g, "reports_to", self.c1)
		more = self._more_waiting(3, self.cashier, self.sales)
		frappe.db.commit()
		try:
			plan = self.go()
			guards = [p for p in plan["new_positions"] if p["designation"] == self.guard]
			self.assertEqual(guards[0]["parent"], self.pc, "control: the cashier seat becomes a manager seat")
			self.assertEqual(self._by_hand_for(plan, self.pc), sorted([self.u1] + more))
			self.assertNotIn(self.pc, [r["position"] for r in plan["raises"]])
			frappe.db.set_value("Alvoraa Position", self.pc, "seats", 6)           # now there is room
			plan = self.go()
			self.assertEqual(sorted(r["employee"] for r in plan["seating"] if r["position"] == self.pc),
			                 sorted([self.u1] + more))
		finally:       # the base class cannot delete a boss before the people who report to him
			for g in (self.u3, self.u4):
				frappe.db.set_value("Employee", g, "reports_to", None)

	# ── behaviour the architect found untested (review round 3): recorded as it is ──

	def _desig(self, name):
		return self._make("Designation", "designation_name", name)

	def test_two_matching_seats_the_roomier_manager_seat_fills_first_then_the_plainer_one(self):
		"""N2. With two or more fitting seats the room check runs first, so a manager seat is never short
		here: it takes people while it has room, then the plainer seat takes the rest."""
		porter = self._desig("S208 Porter")
		people = [self.person("Porter%d208" % i, porter, self.sales, self.north) for i in range(3)]
		mgr = self.seat("Porter Manager 208", porter, self.sales, self.north, 2)
		plain = self.seat("Porter Plain 208", porter, self.sales, self.north, 1)
		self.pos("Porter Child 208", parent=mgr, company=COMPANY)
		frappe.db.commit()
		plan = self.go()
		got = sorted(r["position"] for r in plan["seating"] if r["employee"] in people)
		self.assertEqual(got, sorted([mgr, mgr, plain]))
		self.assertEqual(self._by_hand_for(plan, mgr) + self._by_hand_for(plan, plain), [])
		self.assertNotIn(mgr, [r["position"] for r in plan["raises"]])

	def test_a_seat_with_part_shares_counts_them_when_it_works_out_the_shortage(self):
		"""A seat of 2 places held by two half-time links is half full (1 place). One more person fits
		without any raise. (Counting each link as a whole place would call the seat short.)"""
		cook = self._desig("S208 Cook")
		held = [self.person("CookA208", cook, self.sales, self.north), self.person("CookB208", cook, self.sales, self.north)]
		waiting = self.person("CookC208", cook, self.sales, self.north)
		seat = self.seat("Cook Seat 208", cook, self.sales, self.north, 2)
		self.pos("Cook Child 208", parent=seat, company=COMPANY)
		self.assign(held[0], seat, weight=50)
		self.assign(held[1], seat, weight=50)
		frappe.db.commit()
		plan = self.go()
		self.assertNotIn(seat, [r["position"] for r in plan["raises"]])
		self.assertEqual([r["position"] for r in plan["seating"] if r["employee"] == waiting], [seat])

	def test_a_seat_that_is_a_managers_and_has_a_dotted_line_is_left_to_hr(self):
		"""The dotted line wins: even with room, nobody is seated there by the run."""
		usher = self._desig("S208 Usher")
		who = self.person("Usher208", usher, self.sales, self.north)
		seat = self.seat("Usher Seat 208", usher, self.sales, self.north, 3)
		self.pos("Usher Child 208", parent=seat, company=COMPANY)
		line = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": self.pl,
		                       "to_position": seat, "line_type": "Functional"}).insert(ignore_permissions=True)
		self._cleanup.append(("Alvoraa Reporting Line", line.name))
		frappe.db.commit()
		plan = self.go()
		self.assertEqual(self._by_hand_for(plan, seat), [who])
		self.assertIn("reporting line", [r for r in plan["by_hand"] if r["employee"] == who][0]["why"])
		self.assertNotIn(who, [r["employee"] for r in plan["seating"]])

	def test_a_link_that_starts_later_takes_its_place_and_its_person_is_not_seated_twice(self):
		"""N1. The seat has 1 place and a joiner's link that begins next year. Another person waiting
		for the seat makes it short by 1, so it is raised; the joiner is not given a second seat."""
		baker = self._desig("S208 Baker")
		joiner = self.person("BakerJoin208", baker, self.sales, self.north)
		waiting = self.person("BakerWait208", baker, self.sales, self.north)
		seat = self.seat("Baker Seat 208", baker, self.sales, self.north, 1)
		self.assign(joiner, seat, from_date="2027-06-01")
		frappe.db.commit()
		plan = self.go()
		self.assertEqual([(r["from"], r["to"]) for r in plan["raises"] if r["position"] == seat], [(1.0, 2.0)])
		self.assertEqual([r["employee"] for r in plan["seating"] if r["position"] == seat], [waiting])

	def test_sheet_4_and_sheet_5_say_which_seats_are_managers_and_the_summary_counts_the_people(self):
		import csv

		plan = self.go()
		read = lambda f: list(csv.DictReader(open(os.path.join(self.out, f), encoding="utf-8-sig")))
		rows = {r["Employee ID"]: r for r in read("4-people-to-seat.csv")}
		self.assertEqual(rows[self.hand_a]["Manager's seat?"], "yes")
		self.assertEqual(rows[self.u1]["Manager's seat?"], "no")
		for r in plan["seating"]:
			self.assertEqual(rows[r["employee"]]["Manager's seat?"], "yes" if r["manager_seat"] else "no")
		count = sum(1 for r in plan["seating"] if r["manager_seat"])
		self.assertGreaterEqual(count, 2)
		self.assertIn("People this run seats into a manager's seat: {0}\n".format(count),
		              open(os.path.join(self.out, "summary.txt")).read())
		raised = {r["Position"]: r["Manager's seat?"] for r in read("5-seat-counts-to-raise.csv")}
		self.assertEqual((raised[self.pmgr], raised[self.pc]), ("yes", "no"))

	# ── tester round 3 (R3-1, R3-2, R3-3) ──

	def test_a_leavers_link_that_starts_later_is_deleted_like_any_never_held_link(self):
		"""R3-1. Anil left on 20 Dec. A link for him that begins next year was counted as a filled place
		and shown on no sheet. It is a never-held link, so it goes on sheet 2 and is deleted."""
		link = self.assign(self.anil, self.pt1, from_date="2027-03-01").name
		frappe.db.commit()
		plan = self.go()
		self.assertIn(link, [r["link"] for r in plan["deletes"]])
		sheet = open(os.path.join(self.out, "2-links-to-delete.csv"), encoding="utf-8-sig").read()
		self.assertIn(self.pt1, sheet)
		self.go(apply=True)
		self.assertFalse(frappe.db.exists(ASSIGNMENT, link))
		self.go(undo=True)
		self.assertTrue(frappe.db.exists(ASSIGNMENT, link))

	def test_undo_does_not_reopen_a_link_into_a_place_that_was_filled_by_hand(self):
		"""R3-2. The run ended Idle's link in a 3-place seat (Idle and Future held it). HR then seated two
		people by hand, so all 3 places are taken. Undo must not put Idle back: that would be 4 of 3.
		Everything else is still undone."""
		import contextlib
		import io

		idle_link = frappe.db.get_value(ASSIGNMENT, {"employee": self.idle, "position": self.pl})
		self.go()
		self.go(apply=True)
		for i in range(2):
			self.assign(self.person("HandFill%d208" % i, self.clerk, self.sales, self.south), self.pl)
		frappe.db.commit()
		said = io.StringIO()
		with contextlib.redirect_stdout(said):
			out = self.go(undo=True)
		self.assertEqual(str(frappe.db.get_value(ASSIGNMENT, idle_link, "to_date")), "2026-12-23")
		self.assertEqual(out["not_put_back"], [(self.idle, self.pl)])
		self.assertIn("NOT put back", said.getvalue())
		self.assertIn(self.idle, said.getvalue())
		self.assertEqual(str(frappe.db.get_value(ASSIGNMENT, {"employee": self.anil, "position": self.pm}, "to_date")),
		                 "2026-12-30")        # the rest was undone: Anil's own earlier end date is back

	def test_a_dry_run_in_a_folder_that_holds_an_applied_run_is_refused_and_keeps_the_sheets(self):
		"""R3-3. The approved sheets must survive: a dry run after the apply would overwrite them."""
		self.go()
		self.go(apply=True)
		names = ("1-leavers-to-free.csv", "4-people-to-seat.csv", "7-hr-to-seat-by-hand.csv", "summary.txt")
		kept = {n: open(os.path.join(self.out, n), "rb").read() for n in names}
		with self.assertRaises(SystemExit) as why:
			self.go()
		self.assertIn("applied run", str(why.exception))
		self.assertEqual({n: open(os.path.join(self.out, n), "rb").read() for n in names}, kept)

