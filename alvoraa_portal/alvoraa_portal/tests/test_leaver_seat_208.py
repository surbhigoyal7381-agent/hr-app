"""Slice 208 (ALV-793): a leaver's seat shows as empty, and a joiner fills it.

Part 1. Marking an Employee Left ends every seat they hold, on their last day.
Part 2. A joiner is seated by themselves only when exactly one seat with the same
designation and branch has room; otherwise they wait in the "In no seat" tray.

Kept in alvoraa_portal's tests, not hrms's, because these run in CI.
"""

from unittest import mock

import frappe
from frappe.utils import add_days, nowdate

import hrms.alvoraa_org_structure.api as api
import hrms.alvoraa_org_structure.register as register
from hrms.alvoraa_org_structure.tests.test_company_scope_194 import CompanyScopeCase
from hrms.alvoraa_org_structure.tests.test_org_structure import _company, _gender

ASSIGNMENT = register.ASSIGNMENT
JOINS = "2020-01-01"


class Seat208(CompanyScopeCase):
	def setUp(self):
		super().setUp()
		self.role = self._make("Designation", "designation_name", "S208 Store Manager")
		self.other_role = self._make("Designation", "designation_name", "S208 Cashier")
		self.here = self.branch("S208 Ambala")
		self.there = self.branch("S208 Delhi")

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def _make(self, doctype, field, name):
		if not frappe.db.exists(doctype, name):
			doc = frappe.get_doc({"doctype": doctype, field: name}).insert(ignore_permissions=True)
			self._cleanup.append((doctype, doc.name))
		return name

	def dept(self, name, company=None):
		company = company or _company()
		found = frappe.db.get_value("Department", {"department_name": name, "company": company})
		if found:
			return found
		doc = frappe.get_doc({"doctype": "Department", "department_name": name, "company": company,
		                      "parent_department": "All Departments"}).insert(ignore_permissions=True)
		self._cleanup.append(("Department", doc.name))
		return doc.name

	def emp(self, name, **kw):
		"""An Employee made the way Desk makes one, so the after_insert hooks run."""
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": name, "company": _company(),
			"date_of_birth": "1990-01-01", "date_of_joining": kw.pop("joined", JOINS),
			"gender": _gender(), "status": "Active", **kw,
		}).insert(ignore_permissions=True)
		self._people.append(doc.name)
		return doc.name

	def leave(self, employee, last_day):
		doc = frappe.get_doc("Employee", employee)
		doc.status, doc.relieving_date = "Left", last_day
		doc.save(ignore_permissions=True)
		return doc

	def links(self, employee):
		return frappe.get_all(ASSIGNMENT, filters={"employee": employee},
		                      fields=["name", "position", "to_date", "weight"], order_by="creation")

	def holders(self, position):
		return set(frappe.get_all(ASSIGNMENT, filters={"position": position}, pluck="employee"))


class TestMarkingLeftEndsTheSeat(Seat208):
	def test_the_seat_ends_on_the_last_day_and_reads_empty_from_the_next(self):
		"""The pin test for Part 1: Anil's last day is 20 Dec, the seat is vacant from 21 Dec."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		self.leave(anil, "2026-12-20")
		self.assertEqual(str(self.links(anil)[0].to_date), "2026-12-20")
		self.assertEqual(api._people_in(seat.name, "2026-12-21"), [])
		self.assertEqual(seat.vacancy(), 1.0)

	def test_after_the_commit_and_the_narrow_cache_clear_the_chart_still_shows_the_seat_empty(self):
		"""ALV-782 no longer empties the whole site cache on an Employee save. Prove the chart reads
		nothing from Redis that could hold the leaver: save, commit (their forget runs), read the page."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		self.assertEqual([p["employee"] for p in api._people_in(seat.name, "2026-12-21")], [anil])
		self.leave(anil, "2026-12-20")
		frappe.db.commit()
		self.assertEqual(api._people_in(seat.name, "2026-12-21"), [])
		self.assertEqual(seat.vacancy(), 1.0)

	def test_a_chart_for_a_day_before_the_last_day_still_shows_the_leaver(self):
		"""Why this is done on write and not by hiding Left people on read."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		self.leave(anil, "2026-12-20")
		self.assertEqual([p["employee"] for p in api._people_in(seat.name, "2026-12-15")], [anil])

	def test_no_last_day_means_out_from_today(self):
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		out = register.free_seats(anil, None)
		self.assertEqual(out, {"ended": 1, "deleted": 0, "waiting_until": None})
		self.assertEqual(str(self.links(anil)[0].to_date), add_days(nowdate(), -1))
		self.assertEqual(api._people_in(seat.name, nowdate()), [])

	def test_no_last_day_given_uses_the_employees_own_relieving_date(self):
		"""The contract for a nightly job that passes nothing: the date on the record wins over yesterday."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		frappe.db.set_value("Employee", anil, "relieving_date", "2026-12-10")
		register.free_seats(anil, None)
		self.assertEqual(str(self.links(anil)[0].to_date), "2026-12-10")

	def test_every_kind_of_link_ends(self):
		"""A person at 60/40 across two seats, and acting in a third."""
		a, b, c = (self.pos(t, seats=2) for t in ("Seat A 208", "Seat B 208", "Seat C 208"))
		anil = self.emp("Anil208")
		self.assign(anil, a.name, weight=60)
		self.assign(anil, b.name, weight=40, is_primary=0)
		self.assign(anil, c.name, weight=20, assignment_type="Acting", to_date="2027-03-01")
		self.leave(anil, "2026-12-20")
		self.assertEqual({str(r.to_date) for r in self.links(anil)}, {"2026-12-20"})
		self.assertEqual(len(self.links(anil)), 3)

	def test_a_link_that_began_after_the_last_day_is_deleted(self):
		"""Back-dated exit: the person never sat in it, so there is no history to keep."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		link = self.assign(anil, seat.name, from_date="2026-12-10")
		self.leave(anil, "2026-12-05")
		self.assertEqual(self.links(anil), [])
		# it is not erased for good: it sits in Deleted Documents and can be brought back
		self.assertTrue(frappe.db.exists("Deleted Document",
		                                 {"deleted_doctype": ASSIGNMENT, "deleted_name": link.name}))

	def test_a_future_last_day_writes_nothing(self):
		"""ALV-791's privacy rule: a stored future end date can be read by anybody who may read
		the assignment, and gives away a notice the chart hides."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		link = self.assign(anil, seat.name)
		future = add_days(nowdate(), 10)
		rows = lambda: (
			frappe.db.count("Version", {"ref_doctype": ASSIGNMENT, "docname": link.name}),
			frappe.db.count("Comment", {"reference_doctype": ASSIGNMENT, "reference_name": link.name}),
			frappe.db.count("Error Log"))
		before = rows()
		self.leave(anil, future)
		self.assertIsNone(self.links(anil)[0].to_date)
		self.assertEqual(register.free_seats(anil, future),
		                 {"ended": 0, "deleted": 0, "waiting_until": future})
		# PRIV-1: the date is written nowhere, not in a history, comment or error row either
		self.assertEqual(rows(), before)

	def test_handing_approvals_back_is_in_the_version_row(self):
		"""Security review SF4: the Version row is written after the hand-back, so it covers it."""
		boss_seat = self.pos("Boss Seat 208", seats=1)
		team_seat = self.pos("Team Seat 208", parent=boss_seat.name, seats=1)
		acting, under = self.emp("Acting208"), self.emp("Under208")
		self.assign(under, team_seat.name)
		link = self.assign(acting, boss_seat.name, assignment_type="Acting", to_date=add_days(nowdate(), 30))
		link.append("delegated_approvals", {"employee": under, "previous_leave_approver": "",
		                                    "previous_expense_approver": ""})
		link.db_update()
		for row in link.delegated_approvals:
			row.db_update()
		self.leave(acting, add_days(nowdate(), -1))
		versions = frappe.get_all("Version", filters={"ref_doctype": ASSIGNMENT, "docname": link.name},
		                          pluck="data")
		self.assertTrue(any("delegated_approvals" in v for v in versions), versions)

	def test_a_last_day_of_today_writes_nothing_either(self):
		"""Owner's cut-off is "strictly before today": the seat is emptied by the nightly check."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		self.leave(anil, nowdate())
		self.assertIsNone(self.links(anil)[0].to_date)
		self.assertEqual(register.free_seats(anil, nowdate()),
		                 {"ended": 0, "deleted": 0, "waiting_until": nowdate()})

	def test_a_person_who_is_not_left_never_loses_a_link_that_began_after_a_stale_last_day(self):
		"""The contract for a caller such as a nightly job: a rehire with an old relieving_date."""
		seat = self.pos("Store Manager Ambala 208", seats=2)
		old, new = self.pos("Old Seat 208", seats=1), seat
		person = self.emp("Rehired208")
		self.assign(person, old.name, from_date="2026-01-01", weight=60)
		self.assign(person, new.name, from_date="2026-12-10", is_primary=0, weight=40)
		out = register.free_seats(person, "2026-12-05")
		self.assertEqual((out["ended"], out["deleted"]), (1, 0))
		by = {r.position: r for r in self.links(person)}
		self.assertEqual(str(by[old.name].to_date), "2026-12-05")
		self.assertIsNone(by[new.name].to_date)

	def test_ending_a_link_leaves_a_version_row(self):
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		link = self.assign(anil, seat.name)
		self.leave(anil, "2026-12-20")
		versions = frappe.get_all("Version", filters={"ref_doctype": ASSIGNMENT, "docname": link.name},
		                          pluck="data")
		self.assertTrue(any("to_date" in v and "2026-12-20" in v for v in versions))

	def test_a_second_run_changes_nothing(self):
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		doc = self.leave(anil, "2026-12-20")
		doc.save(ignore_permissions=True)
		self.assertEqual(register.free_seats(anil, "2026-12-20"),
		                 {"ended": 0, "deleted": 0, "waiting_until": None})
		self.assertEqual(str(self.links(anil)[0].to_date), "2026-12-20")

	def test_an_earlier_last_day_entered_later_pulls_the_end_back_but_a_later_one_does_not_extend_it(self):
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		doc = self.leave(anil, "2026-12-20")
		doc.relieving_date = "2026-12-18"
		doc.save(ignore_permissions=True)
		self.assertEqual(str(self.links(anil)[0].to_date), "2026-12-18")
		doc.relieving_date = "2026-12-22"
		doc.save(ignore_permissions=True)
		self.assertEqual(str(self.links(anil)[0].to_date), "2026-12-18")

	def test_inactive_does_not_free_the_seat(self):
		"""Owner, 24 Dec 2026: Inactive can be temporary."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		doc = frappe.get_doc("Employee", anil)
		doc.status = "Inactive"
		doc.save(ignore_permissions=True)
		self.assertIsNone(self.links(anil)[0].to_date)

	def test_a_person_brought_back_is_not_put_in_a_seat_but_is_listed_as_unseated(self):
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		doc = self.leave(anil, "2026-12-20")
		doc.status, doc.relieving_date = "Active", None
		doc.save(ignore_permissions=True)
		self.assertEqual(str(self.links(anil)[0].to_date), "2026-12-20")
		listed, _active = register._unseated({}, nowdate())
		self.assertIn(anil, {r["employee"] for r in listed})

	def test_a_fault_in_the_hook_never_stops_the_employee_save(self):
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		logged = lambda: frappe.db.count("Error Log", {"method": "Leaver's seats not ended"})
		before = logged()
		with mock.patch.object(register, "free_seats", side_effect=RuntimeError("boom")):
			self.leave(anil, "2026-12-20")
		self.assertEqual(frappe.db.get_value("Employee", anil, "status"), "Left")
		self.assertEqual(logged(), before + 1)
		# PRIV-2: the log line carries the id and the error's class, never its text
		logged_line = frappe.get_all("Error Log", filters={"method": "Leaver's seats not ended"},
		                             fields=["error"], order_by="creation desc", limit=1)[0].error
		self.assertIn("Employee {0}: RuntimeError".format(anil), logged_line)
		self.assertNotIn("boom", logged_line)

	def test_the_seat_functions_cannot_be_called_from_the_client(self):
		"""SEC-1: not whitelisted, so /api/method refuses them."""
		for fn in (register.free_seats, register._end, register.free_seats_of_leaver):
			self.assertNotIn(fn, frappe.whitelisted, fn.__name__)
		self.assertIn(register.end_assignment, frappe.whitelisted)       # the checked route stays

	def test_a_fault_part_way_leaves_no_link_half_ended(self):
		"""Two links; the second throws. The first must not stay ended, and the save still works."""
		a, b = self.pos("Seat A 208", seats=1), self.pos("Seat B 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, a.name, weight=50)
		self.assign(anil, b.name, weight=50, is_primary=0)
		real, calls = register._end, []

		def second_one_fails(link, out_from):
			calls.append(link.name)
			if len(calls) == 2:
				raise RuntimeError("boom")
			return real(link, out_from)

		with mock.patch.object(register, "_end", side_effect=second_one_fails):
			self.leave(anil, "2026-12-20")
		self.assertEqual(len(calls), 2)
		self.assertEqual(frappe.db.get_value("Employee", anil, "status"), "Left")
		self.assertEqual([r.to_date for r in self.links(anil)], [None, None])

	def test_somebody_with_no_right_on_positions_can_still_mark_a_person_left(self):
		"""An HR User at DTC may not touch positions. The seat must still end."""
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		frappe.set_user(self.hr_user("scope194.leaver208@example.com"))
		self.assertFalse(frappe.has_permission(register.POSITION, "write"))
		doc = frappe.get_doc("Employee", anil)
		doc.status, doc.relieving_date = "Left", "2026-12-20"
		doc.save()
		frappe.set_user("Administrator")
		self.assertEqual(str(self.links(anil)[0].to_date), "2026-12-20")

	def test_an_acting_links_handed_over_approvals_come_back_when_the_last_day_has_passed(self):
		boss_seat = self.pos("Boss Seat 208", seats=1)
		team_seat = self.pos("Team Seat 208", parent=boss_seat.name, seats=1)
		acting = self.emp("Acting208")
		under = self.emp("Under208")
		self.assign(under, team_seat.name)
		link = self.assign(acting, boss_seat.name, assignment_type="Acting", to_date=add_days(nowdate(), 30))
		link.append("delegated_approvals", {"employee": under, "previous_leave_approver": "",
		                                    "previous_expense_approver": ""})
		link.db_update()
		for row in link.delegated_approvals:
			row.db_update()
		self.leave(acting, add_days(nowdate(), -1))
		self.assertEqual(frappe.db.count("Alvoraa Delegated Approval", {"parent": link.name}), 0)

	def test_after_the_leaver_goes_a_replacement_can_take_the_seat(self):
		seat = self.pos("Store Manager Ambala 208", seats=1)
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		self.leave(anil, "2026-12-20")
		sunita = self.emp("Sunita208")
		self.assign(sunita, seat.name, from_date="2026-12-21")
		self.assertEqual(seat.filled_weight(), 1.0)


class TestAJoinerTakesTheOneSeatThatFits(Seat208):
	def seat(self, title, seats=1, **kw):
		kw.setdefault("designation", self.role)
		kw.setdefault("branch", self.here)
		return self.pos(title, seats=seats, **kw)

	def joiner(self, name="Sunita208", **kw):
		kw.setdefault("designation", self.role)
		kw.setdefault("branch", self.here)
		kw.setdefault("joined", nowdate())
		return self.emp(name, **kw)

	def test_exactly_one_seat_with_room_takes_them(self):
		"""The pin test for Part 2."""
		seat = self.seat("Store Manager Ambala 208")
		sunita = self.joiner()
		links = self.links(sunita)
		self.assertEqual([r.position for r in links], [seat.name])
		self.assertEqual(links[0].weight, 100)
		# SEC-2: seating gives no approvals and no manager
		self.assertFalse(frappe.db.get_value(ASSIGNMENT, links[0].name, "delegate_authority"))
		self.assertFalse(any(frappe.db.get_value("Employee", sunita,
		                                         ["reports_to", "leave_approver", "expense_approver"])))

	def test_a_manager_seat_waits_for_hr_even_when_it_is_the_only_fit(self):
		"""Owner, 24 Dec 2026: HR seats manager seats by hand."""
		boss = self.seat("Store Manager Boss 208")
		self.pos("Under Boss 208", parent=boss.name, designation=self.other_role, branch=self.there)
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_seat_a_reporting_line_points_at_waits_for_hr(self):
		seat = self.seat("Store Manager Dotted 208")
		below = self.pos("Below Dotted 208", designation=self.other_role, branch=self.there)
		line = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": below.name,
		                       "to_position": seat.name, "line_type": "Functional"}).insert(ignore_permissions=True)
		self._cleanup.append(("Alvoraa Reporting Line", line.name))
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_seat_that_only_reports_dotted_upward_is_an_ordinary_seat(self):
		"""Control: the line points AWAY from this seat, so nobody owes it feedback."""
		seat = self.seat("Store Manager Upward 208")
		above = self.pos("Above Upward 208", designation=self.other_role, branch=self.there)
		line = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": seat.name,
		                       "to_position": above.name, "line_type": "Functional"}).insert(ignore_permissions=True)
		self._cleanup.append(("Alvoraa Reporting Line", line.name))
		self.assertEqual([r.position for r in self.links(self.joiner())], [seat.name])

	def test_two_seats_with_room_leave_them_in_the_tray(self):
		self.seat("Store Manager Ambala A 208")
		self.seat("Store Manager Ambala B 208")
		self.assertEqual(self.links(self.joiner()), [])

	def test_the_persons_department_picks_between_two_seats(self):
		d1, d2 = self.dept("S208 Sales"), self.dept("S208 Back Office")
		s1 = self.seat("Store Manager Ambala Sales 208", department=d1)
		self.seat("Store Manager Ambala Back 208", department=d2)
		sunita = self.joiner(department=d1)
		self.assertEqual([r.position for r in self.links(sunita)], [s1.name])

	def test_a_full_seat_leaves_them_in_the_tray(self):
		seat = self.seat("Store Manager Ambala 208")
		self.assign(self.emp("Sitting208"), seat.name)
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_full_seat_beside_one_with_room_leaves_only_the_one_with_room(self):
		"""The doctype would refuse a full seat on its own, so this is what proves the
		room check chooses, instead of leaving the choice to a refusal."""
		full = self.seat("Store Manager Ambala Full 208")
		self.assign(self.emp("Sitting208"), full.name)
		free = self.seat("Store Manager Ambala Free 208")
		failed = frappe.db.count("Error Log", {"method": "Hire not placed in a seat"})
		sunita = self.joiner()
		self.assertEqual([r.position for r in self.links(sunita)], [free.name])
		self.assertEqual(frappe.db.count("Error Log", {"method": "Hire not placed in a seat"}), failed)

	def test_the_seat_a_leaver_empties_is_the_one_the_joiner_takes(self):
		"""The owner's sentence, end to end."""
		seat = self.seat("Store Manager Ambala 208")
		anil = self.emp("Anil208")
		self.assign(anil, seat.name)
		self.leave(anil, add_days(nowdate(), -1))
		sunita = self.joiner()
		self.assertEqual(self.holders(seat.name), {anil, sunita})
		self.assertEqual([p["employee"] for p in api._people_in(seat.name, nowdate())], [sunita])

	def test_a_second_joiner_finds_the_seat_taken(self):
		seat = self.seat("Store Manager Ambala 208")
		first = self.joiner("First208")
		second = self.joiner("Second208")
		self.assertEqual(self.holders(seat.name), {first})
		self.assertEqual(self.links(second), [])

	def test_another_branch_designation_frozen_or_unlimited_seat_is_not_chosen(self):
		self.seat("Elsewhere 208", branch=self.there)
		self.seat("Cashier Ambala 208", designation=self.other_role)
		self.seat("Frozen 208", status="Frozen")
		self.pos("Unlimited 208", seats=0, designation=self.role, branch=self.here)
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_person_with_no_branch_or_designation_is_left_alone(self):
		self.seat("Store Manager Ambala 208")
		self.assertEqual(self.links(self.emp("NoRole208")), [])
		self.assertEqual(self.links(self.emp("NoBranch208", designation=self.role)), [])

	def test_a_company_with_no_seats_is_untouched(self):
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_joiner_made_by_the_handover_press_is_seated_too(self):
		from alvoraa_portal.tests.test_joiner_joined_189 import _Base

		class Press(_Base):
			def runTest(self):
				pass

		case = Press()
		case.setUpClass()
		try:
			case.setUp()
			name = case._row()
			row = frappe.db.get_value("Alvoraa Joiner Submission", name,
			                          ["company", "designation", "branch"], as_dict=True)
			seat = self.pos("Handover Seat 208", seats=1, company=row.company,
			                designation=row.designation, branch=row.branch)
			out = case._press(name)
			made = frappe.db.get_value("Alvoraa Joiner Submission", name, "employee")
			self.assertEqual(out["outcome"], "made")
			self.assertEqual(self.holders(seat.name), {made})
		finally:
			case.tearDown()
			case.tearDownClass()
