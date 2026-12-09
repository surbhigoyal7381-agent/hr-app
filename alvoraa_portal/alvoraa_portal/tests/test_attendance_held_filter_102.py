"""Slice 102 (ALV-624): the Held filter on the Attendance team view, and its download; and
the Department and Branch lists that no longer shrink when another filter is chosen.

Built on slice 101's fixture (`test_attendance_export`): five people across two companies and
two stores, three submitted days each. Here three of those days are turned into Held days -
one in Store One (Company A), one in Store Two (Company A), one in Company B - so each caller
has a different, exactly known answer. Every scope test is paired with a caller who does see
the row, so an empty file cannot pass it.
"""

import frappe

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_export as export
from alvoraa_portal.tests.test_attendance_export import (
	COMPANY_A, DAYS, LOG, NO_ROLE, STORE_1, STORE_2, WINDOW, ExportBase, parse, state)

DEPT_1, DEPT_2 = "A102 Dept One", "A102 Dept Two"


def _dept(name):
	if frappe.db.exists("Department", {"department_name": name, "company": COMPANY_A}):
		return frappe.db.get_value("Department", {"department_name": name, "company": COMPANY_A})
	return frappe.get_doc({"doctype": "Department", "department_name": name, "company": COMPANY_A,
	                       "parent_department": "All Departments"}).insert(ignore_permissions=True).name


class HeldBase(ExportBase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		s = state
		s["d1"], s["d2"] = _dept(DEPT_1), _dept(DEPT_2)
		frappe.db.set_value("Employee", s["in_mine"], "department", s["d1"])
		frappe.db.set_value("Employee", s["in_theirs"], "department", s["d2"])
		s["held"] = {}
		for who, day in (("in_mine", DAYS[0]), ("in_theirs", DAYS[1]), ("in_b", DAYS[2])):
			att = frappe.db.get_value("Attendance", {"employee": s[who], "attendance_date": day}, "name")
			frappe.db.set_value("Attendance", att, "status", "Held")
			s["held"][who] = (s[who], day)
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		for d in (state.get("d1"), state.get("d2")):
			if d:
				frappe.db.set_value("Employee", {"department": d}, "department", None)
				frappe.db.delete("Department", {"name": d})
		frappe.db.commit()
		super().tearDownClass()

	def held_rows(self, user, **kw):
		"""The (employee, date) of every row in the file, fixture people only."""
		out = self.call(user, only="held", **kw)
		rows = [r for r in parse(out)[1] if r["Record ID"] in state["mine"]]
		return out, rows

	def pairs(self, rows):
		return {(r["Record ID"], r["Date"]) for r in rows}

	def view(self, user, **kw):
		frappe.set_user(user)
		frappe.clear_cache(user=user)
		try:
			return ac.team_days(**{**WINDOW, **kw})
		finally:
			frappe.set_user("Administrator")


class TestTheHeldDownload(HeldBase):
	def test_held_download_is_exactly_the_held_days_for_system_manager(self):
		out, rows = self.held_rows(state["sysman"])
		self.assertEqual(self.pairs(rows), set(state["held"].values()))
		self.assertEqual({r["Status"] for r in rows}, {"Held"})
		self.assertEqual({r["Needs a look"] for r in rows}, {""})
		everything = [r for r in parse(self.call(state["sysman"]))[1] if r["Record ID"] in state["mine"]]
		self.assertGreater(len(everything), len(rows), "the control: the whole list is longer")

	def test_a_store_hr_login_gets_only_their_store_held_day(self):
		_, rows = self.held_rows(state["store"])
		self.assertEqual(self.pairs(rows), {state["held"]["in_mine"]})
		wide = self.pairs(self.held_rows(state["sysman"])[1])
		self.assertTrue({state["held"]["in_theirs"], state["held"]["in_b"]} <= wide, "the control")

	def test_a_company_hr_login_never_gets_the_other_companys_held_day(self):
		_, rows = self.held_rows(state["company_hr"])
		self.assertEqual(self.pairs(rows), {state["held"]["in_mine"], state["held"]["in_theirs"]})

	def test_held_follows_the_other_filters(self):
		_, rows = self.held_rows(state["sysman"], branch=STORE_2)
		self.assertEqual(self.pairs(rows), {state["held"]["in_theirs"], state["held"]["in_b"]})
		_, rows = self.held_rows(state["sysman"], employee=state["in_mine"])
		self.assertEqual(self.pairs(rows), {state["held"]["in_mine"]})

	def test_the_audit_row_and_the_file_name_say_held(self):
		out = self.call(state["sysman"], only="held")
		ref = self.audit()[-1].reference_name
		self.assertTrue(ref.startswith("made"), ref)
		self.assertIn("chip=held", ref)
		self.assertIn("_Held_", out["filename"])

	def test_a_login_without_the_role_is_refused_and_nothing_is_built(self):
		self.refused(state["plain"], NO_ROLE, only="held")
		self.assertTrue(self.audit()[-1].reference_name.startswith("refused: no permission"))

	def test_other_words_are_still_refused(self):
		for bad in ("bulk", "ok", "Held", "nonsense"):
			with self.assertRaises(frappe.ValidationError):
				self.call(state["sysman"], only=bad)


class TestTheHeldChip(HeldBase):
	def test_the_chip_has_a_count_and_a_button_for_hr_only(self):
		hr = self.view(state["store"])
		self.assertTrue(hr["can_export"])
		self.assertEqual(hr["counts"].get("held"), 1)
		boss = self.view(state["boss"])
		self.assertFalse(boss["can_export"], "the screen draws the HR chip from can_export; a manager has none")

	def test_the_count_is_the_callers_own_people_only(self):
		self.assertEqual(self.view(state["company_hr"])["counts"].get("held"), 2)

	def test_a_manager_asking_for_held_still_sees_only_their_own_team(self):
		out = self.view(state["boss"], only="held")
		self.assertEqual({r["employee"] for r in out["rows"]}, {state["in_mine"]})


class TestTheListsDoNotShrink(HeldBase):
	def test_choosing_a_branch_keeps_the_department_choices(self):
		"""What she saw: Store One holds one department, so the Department box vanished."""
		out = self.view(state["sysman"], branch=STORE_1)
		self.assertEqual({p["department"] for p in out["people"] if p["name"] in state["mine"]}, {state["d1"]},
		                 "the control: the filtered people really do hold one department")
		self.assertTrue({state["d1"], state["d2"]} <= set(out["departments"]))
		self.assertTrue({STORE_1, STORE_2} <= set(out["branches"]))

	def test_choosing_a_department_or_a_person_keeps_the_branch_choices(self):
		for kw in ({"department": state["d2"]}, {"employee": state["in_mine"]}):
			out = self.view(state["sysman"], **kw)
			self.assertTrue({STORE_1, STORE_2} <= set(out["branches"]), kw)
			self.assertTrue({state["d1"], state["d2"]} <= set(out["departments"]), kw)

	def test_a_branch_scoped_caller_is_offered_only_their_own_branch_and_its_departments(self):
		for kw in ({}, {"employee": state["in_mine"]}, {"branch": STORE_1}):
			out = self.view(state["store"], **kw)
			self.assertEqual(out["branches"], [STORE_1], kw)
			self.assertEqual(out["departments"], [state["d1"]], kw)

	def test_a_company_scoped_caller_is_offered_only_their_companys_departments(self):
		out = self.view(state["company_hr"])
		self.assertEqual(out["departments"], sorted([state["d1"], state["d2"]]))

	def test_a_manager_is_offered_their_teams_lists_only(self):
		out = self.view(state["boss"])
		self.assertEqual(out["departments"], [state["d1"]])
		self.assertEqual(out["branches"], [STORE_1])


class TestThePersonListDoesNotShrink(HeldBase):
	def names(self, out):
		"""What the Person box offers: `everyone` when the server sent it, else `people` (the client's `d.everyone || people`)."""
		return {p["name"] for p in (out["everyone"] if out.get("everyone") is not None else out["people"])}

	def test_choosing_a_person_keeps_every_person_in_the_list(self):
		everyone = self.names(self.view(state["sysman"]))
		self.assertTrue({state["in_mine"], state["in_theirs"], state["in_b"]} <= everyone, "the control")
		self.assertEqual(self.names(self.view(state["sysman"], employee=state["in_mine"])), everyone)

	def test_a_person_in_a_branch_you_filtered_out_is_not_offered(self):
		"""The dead end: choose a person, then a branch they are not in, and the screen said there was no
		attendance when there was. The person must not be offered once the branch rules them out."""
		out = self.view(state["sysman"], employee=state["in_theirs"], branch=STORE_1)
		self.assertNotIn(state["in_theirs"], self.names(out))
		self.assertIn(state["in_mine"], self.names(out), "the control: Store One people are offered")
		self.assertNotIn(state["in_theirs"], self.names(self.view(state["sysman"], branch=STORE_1)))
		self.assertIn(state["in_theirs"], self.names(self.view(state["sysman"], employee=state["in_theirs"], branch=STORE_2)),
		              "the control: with their own branch chosen they ARE offered")
		out = self.view(state["sysman"], department=state["d1"])
		self.assertNotIn(state["in_theirs"], self.names(out), "the same for a department")

	def test_the_person_list_is_left_out_not_empty_when_no_filter_is_set(self):
		for user in (state["sysman"], state["store"], state["boss"]):
			out = self.view(user)
			self.assertIsNone(out["everyone"], "None, never []: an empty list is truthy in JS and empties the box")
			self.assertTrue(out["people"], "the control: the client draws the box from people")

	def test_the_lists_are_whole_when_a_filter_is_set(self):
		out = self.view(state["sysman"], branch=STORE_1)
		self.assertTrue({state["d1"], state["d2"]} <= set(out["departments"]))
		self.assertTrue({STORE_1, STORE_2} <= set(out["branches"]))

	def test_a_branch_scoped_caller_is_offered_only_their_own_people(self):
		from hrms.alvoraa_hr_core.access import permitted_employees
		frappe.set_user(state["store"])
		frappe.clear_cache(user=state["store"])
		try:
			allowed = permitted_employees()
		finally:
			frappe.set_user("Administrator")
		for kw in ({}, {"employee": state["in_mine"]}, {"branch": STORE_1}):
			got = self.names(self.view(state["store"], **kw))
			self.assertIn(state["in_mine"], got, kw)
			self.assertTrue(got <= allowed, "never wider than permitted_employees: %s" % kw)
			self.assertFalse(got & {state["in_theirs"], state["no_branch"], state["in_b"]}, kw)

	def test_a_company_scoped_caller_is_not_offered_the_other_companys_people(self):
		got = self.names(self.view(state["company_hr"], employee=state["in_mine"]))
		self.assertTrue({state["in_mine"], state["in_theirs"], state["no_branch"]} <= got, "the control")
		self.assertNotIn(state["in_b"], got)

	def test_a_manager_is_offered_only_their_own_reports(self):
		self.assertEqual(self.names(self.view(state["boss"])), {state["in_mine"]})

	def test_the_person_list_carries_a_name_and_an_id_and_nothing_else(self):
		for p in self.view(state["sysman"], employee=state["in_mine"])["everyone"]:
			self.assertEqual(set(p), {"name", "employee_name"})
