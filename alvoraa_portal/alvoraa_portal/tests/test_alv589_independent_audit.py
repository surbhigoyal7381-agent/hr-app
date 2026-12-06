"""ALV-589, independent test pass (step 4). Written without reading the engineer's
tests for ideas about what to leave out.

The rules under test (her decisions, 06c-manager-release-audit.md):
  1. Until the manager submits, the employee sees nothing the manager entered.
  2. After a send-back the employee keeps reading what the manager submitted last
     time, frozen, and never the manager's round-two work in progress.
  3. The manager's next-period plan is its own field.
  4. Action items are added in Manager Review only.
  5. An invited reviewer does not see the manager's unsubmitted changes.

Every marker below starts with ZQ so it cannot match a generated name. Synthetic
people only. Each test builds its own review (the _Team fixtures are reused by
name, as in every other module here).
"""

import json
import unittest

import frappe

from alvoraa_portal.tests.test_manager_release_audit import _Audit
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from alvoraa_portal.tests.test_review_copies_010d import _row_for

LAYOUT = ("Section Break", "Column Break", "Tab Break", "HTML", "Table", "Table MultiSelect")


class _Base589(_Audit):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# A System Manager is what the portal treats as CXO (attendance_analytics.py:209).
		cxo_user = _user("d.team.cxo589", ("System Manager", "Employee"))
		cls.cxo = _employee("DTeamcxo589", company=cls.company_a, reports_to=cls.manager, user=cxo_user)
		cls.cxo_user = cxo_user

	# ── small helpers ──
	def _pa(self):
		import alvoraa_portal.performance_api as pa

		return pa

	def _in_manager_review(self):
		r = self._review(status="Employee Review")
		self._set_status(r.ap, "Manager Review")
		ext = self._ext(r.ap)
		return r, ext, _row_for(ext, r.goal).name, _row_for(ext, r.under).name, _row_for(ext, r.alone).name

	def _page(self, ap, user=None):
		self._as(user or self.subject_user)
		try:
			return self._pa().get_my_review(ap)
		finally:
			frappe.set_user("Administrator")

	def _item(self, page, name):
		for g in page["goals"]:
			for k in g.get("kpis") or []:
				if k["name"] == name:
					return k
		for k in page["standalone_kpis"]:
			if k["name"] == name:
				return k
		return None

	def _goal_in(self, page, name):
		return next((g for g in page["goals"] if g["name"] == name), None)

	def _ext_view(self, ap):
		self._as(self.subject_user)
		try:
			return self._pa().get_appraisal_extension(ap)
		finally:
			frappe.set_user("Administrator")

	def _by_path(self, r):
		"""path -> text of every call the employee can make (the audit's 55 paths)."""
		texts = {}
		self._as(self.subject_user)
		try:
			for path, call in self._subject_calls(r):
				frappe.local.form_dict = frappe._dict()
				frappe.local.response = frappe._dict(docs=[])
				try:
					texts[path] = json.dumps(call(), default=str)
				except Exception as e:
					frappe.db.rollback()
					texts[path] = f"REFUSED {type(e).__name__}: {e}"
		finally:
			frappe.set_user("Administrator")
		return texts

	def _everything(self, r):
		return "\n".join(self._by_path(r).values())

	def _round(self, r, tag, rating, overall, goal_row, rated_row, action=True):
		pa = self._pa()
		self._as(self.manager_user)
		try:
			pa.save_review_item_rating(r.ap, rated_row, rating, f"{tag}-COMMENT")
			pa.save_review_item_definition(r.ap, goal_row, title=f"{tag}-TITLE")
			pa.save_manager_review(r.ap, f"{tag}-FEEDBACK", overall_rating=overall)
			if action:
				pa.add_action_item(r.ap, f"{tag}-ACTION")
			pa.save_forward_planning(r.ap, f"{tag}-PLAN")
		finally:
			frappe.set_user("Administrator")

	def _submit(self, r, tag="ZQSUBMIT"):
		self._as(self.manager_user)
		try:
			self._pa().submit_manager_review(r.ap, manager_feedback=f"{tag}-FEEDBACK-FINAL")
		finally:
			frappe.set_user("Administrator")

	def _employee_sends_back(self, r):
		self._as(self.subject_user)
		try:
			self._pa().return_to_manager(r.ap, "please look again")
		finally:
			frappe.set_user("Administrator")

	def _expect_round(self, r, goal_row, rated_row, tag, rating, overall, actions):
		page = self._page(r.ap)
		item = self._item(page, rated_row)
		self.assertEqual((rating, f"{tag}-COMMENT"), (item["manager_rating"], item["manager_comment"]), tag)
		self.assertEqual(f"{tag}-TITLE", self._goal_in(page, goal_row)["title"], tag)
		ext = self._ext_view(r.ap)
		self.assertEqual(overall, ext["overall_rating"], tag)
		self.assertEqual(f"{tag}-PLAN", ext["manager_next_period_goals_text"], tag)
		self.assertEqual(sorted(actions), sorted(a["description"] for a in ext["action_items"]), tag)

	def _assert_none_of(self, r, markers, skip_paths=()):
		found = sorted({(path, m) for path, text in self._by_path(r).items() for m in markers
		                if m in text and path not in skip_paths})
		self.assertEqual([], found, "paths the employee can call that return a manager entry")


# ───────────────────────── round trips ─────────────────────────


class TestRoundTrips(_Base589):
	def test_two_full_round_trips_the_employee_reads_the_last_submitted_round_only(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()

		self._round(r, "ZQONE", 4, 3, goal, rated)
		self._assert_none_of(r, ["ZQONE"])
		self._submit(r, "ZQONE")
		self._expect_round(r, goal, rated, "ZQONE", 4.0, 3.0, ["ZQONE-ACTION"])

		self._employee_sends_back(r)
		self._round(r, "ZQTWO", 2, 1, goal, rated)
		self._assert_none_of(r, ["ZQTWO"])
		self._expect_round(r, goal, rated, "ZQONE", 4.0, 3.0, ["ZQONE-ACTION"])
		self._submit(r, "ZQTWO")
		self._expect_round(r, goal, rated, "ZQTWO", 2.0, 1.0, ["ZQONE-ACTION", "ZQTWO-ACTION"])
		self.assertNotIn("ZQONE-COMMENT", self._everything(r))

		# Third time: the view left over from round two must not have gone stale.
		self._employee_sends_back(r)
		self._round(r, "ZQTHREE", 5, 4.5, goal, rated)
		self._assert_none_of(r, ["ZQTHREE"])
		text = self._everything(r)
		self.assertNotIn("ZQONE-COMMENT", text)
		self.assertNotIn("ZQONE-TITLE", text)
		self._expect_round(r, goal, rated, "ZQTWO", 2.0, 1.0, ["ZQONE-ACTION", "ZQTWO-ACTION"])
		self._submit(r, "ZQTHREE")
		self._expect_round(r, goal, rated, "ZQTHREE", 5.0, 4.5,
		                   ["ZQONE-ACTION", "ZQTWO-ACTION", "ZQTHREE-ACTION"])

	def test_an_hr_send_back_then_manager_round_two_still_shows_round_one(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQHRONE", 4, 3, goal, rated)
		self._submit(r, "ZQHRONE")
		self._set_status(r.ap, "HR Review")
		self._as(self.hr_user)
		self._pa().return_for_revision(r.ap, "hr says redo")
		frappe.set_user("Administrator")
		self.assertEqual("Employee Review", self._status(r.ap))
		self._set_status(r.ap, "Manager Review")      # the employee sends it again
		self._round(r, "ZQHRTWO", 1, 1, goal, rated)
		self._assert_none_of(r, ["ZQHRTWO"])
		self._expect_round(r, goal, rated, "ZQHRONE", 4.0, 3.0, ["ZQHRONE-ACTION"])

	def test_an_item_renamed_twice_in_round_two_shows_the_submitted_name_until_submit(self):
		pa = self._pa()
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, goal, title="ZQNAME-A")
		frappe.set_user("Administrator")
		self._submit(r)
		self.assertEqual("ZQNAME-A", self._goal_in(self._page(r.ap), goal)["title"])
		before_target = self._item(self._page(r.ap), rated)["target_value"]
		self._employee_sends_back(r)
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, goal, title="ZQNAME-B")
		pa.save_review_item_definition(r.ap, goal, title="ZQNAME-C")
		pa.save_review_item_definition(r.ap, rated, target_value=before_target + 500)
		frappe.set_user("Administrator")
		page = self._page(r.ap)
		self.assertEqual("ZQNAME-A", self._goal_in(page, goal)["title"])
		self.assertEqual(before_target, self._item(page, rated)["target_value"])
		self._assert_none_of(r, ["ZQNAME-B", "ZQNAME-C"])
		self._submit(r)
		page = self._page(r.ap)
		self.assertEqual("ZQNAME-C", self._goal_in(page, goal)["title"])
		self.assertEqual(before_target + 500, self._item(page, rated)["target_value"])

	def test_an_unrated_item_removed_in_round_two_is_still_listed_until_submit_then_gone(self):
		pa = self._pa()
		r, _ext, _goal, _rated, alone = self._in_manager_review()
		self._submit(r)
		self.assertIsNotNone(self._item(self._page(r.ap), alone))
		self._employee_sends_back(r)
		self._as(self.manager_user)
		pa.remove_review_item(r.ap, alone, reason="ZQREMOVE-WHY", acknowledge=1)
		frappe.set_user("Administrator")
		page = self._page(r.ap)
		self.assertIsNotNone(self._item(page, alone), "the employee still reads it")
		self.assertEqual([], [x for x in page["removed_items"] if x["name"] == alone])
		self._assert_none_of(r, ["ZQREMOVE-WHY"])
		self._submit(r)
		page = self._page(r.ap)
		self.assertIsNone(self._item(page, alone))
		self.assertFalse([x for x in self._ext(r.ap).review_items if x.name == alone], "discarded at submit")

	def test_a_rated_item_removed_in_round_two_keeps_its_round_one_rating_until_submit(self):
		pa = self._pa()
		r, _ext, _goal, _rated, alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.save_review_item_rating(r.ap, alone, 3, "ZQKEEP-COMMENT")
		frappe.set_user("Administrator")
		self._submit(r)
		self._employee_sends_back(r)
		self._as(self.manager_user)
		pa.remove_review_item(r.ap, alone, reason="ZQRATED-WHY", acknowledge=1)
		frappe.set_user("Administrator")
		item = self._item(self._page(r.ap), alone)
		self.assertEqual((3.0, "ZQKEEP-COMMENT"), (item["manager_rating"], item["manager_comment"]))
		self._assert_none_of(r, ["ZQRATED-WHY"])
		self._submit(r)
		page = self._page(r.ap)
		self.assertIsNone(self._item(page, alone))
		self.assertIn("ZQRATED-WHY", json.dumps(page["removed_items"], default=str))

	def test_a_manager_who_changes_nothing_leaves_the_employees_view_whole_through_two_rounds(self):
		r, _ext, goal, rated, alone = self._in_manager_review()
		def shape():
			page = self._page(r.ap)
			keys = ("name", "title", "target_value", "weightage", "actual_value", "attainment_pct")
			flat = [g for g in page["goals"]] + [k for g in page["goals"] for k in g.get("kpis") or []] \
				+ page["standalone_kpis"]
			return sorted([tuple(x.get(k) for k in keys) for x in flat], key=str)

		before = shape()
		self._submit(r)
		self._employee_sends_back(r)
		self._submit(r)
		self.assertEqual(before, shape())
		ext = self._ext(r.ap)
		self.assertIsNotNone(ext.manager_submitted_on)
		self.assertFalse(ext.employee_view)
		self.assertEqual([], [x.name for x in ext.review_items if x.employee_view])
		self.assertEqual([], self._ext_view(r.ap)["action_items"])

	@unittest.expectedFailure
	def test_DEFECT_a_round_two_action_item_status_change_stays_hidden_until_submit(self):
		# Found by this pass. update_action_item_status works for the manager in any
		# stage and the employee reads shown rows live, so a status the manager
		# changed in round two reaches the employee before the submit. Remove the
		# expectedFailure when the status is held back like the other entries.
		pa = self._pa()
		r, _ext, _goal, _rated, _alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.add_action_item(r.ap, "ZQSTATUS-ITEM")
		frappe.set_user("Administrator")
		self._submit(r)
		row = self._ext(r.ap).action_items[0].name
		self._employee_sends_back(r)
		self._as(self.manager_user)
		pa.update_action_item_status(r.ap, row, "Completed")
		frappe.set_user("Administrator")
		shown = {a["description"]: a["status"] for a in self._ext_view(r.ap)["action_items"]}
		self.assertEqual("Open", shown["ZQSTATUS-ITEM"])


# ───────────────────────── who is reading ─────────────────────────


class TestPersonas(_Base589):
	PERSONA_MARKERS = ["ZQP-COMMENT", "ZQP-TITLE", "ZQP-KPITITLE", "ZQP-FEEDBACK", "ZQP-ACTION", "ZQP-PLAN"]
	# The paths that leak for a subject who holds an HR role (see the DEFECT test below).
	HR_CSV = ("pa.export_cycle_kpis_csv", "pa.hr_list_kpis")

	def _hidden_then_released(self, skip_paths=()):
		pa = self._pa()
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQP", 4, 3, goal, rated)
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, rated, title="ZQP-KPITITLE")
		frappe.set_user("Administrator")
		self._assert_none_of(r, self.PERSONA_MARKERS, skip_paths)
		# Positive control: the manager line does see its own entries, so the absence
		# above is not an artefact of an empty fixture.
		self._as(self.manager_user)
		mine = json.dumps(pa.get_manager_review(r.ap, view="manager"), default=str)
		frappe.set_user("Administrator")
		for marker in ("ZQP-COMMENT", "ZQP-TITLE", "ZQP-KPITITLE"):
			self.assertIn(marker, mine)
		self._submit(r, "ZQP")
		text = self._everything(r)
		for marker in ("ZQP-COMMENT", "ZQP-TITLE", "ZQP-ACTION", "ZQP-PLAN"):
			self.assertIn(marker, text)

	def test_an_hr_person_who_is_the_subjects_manager_still_cannot_make_the_employee_see_early(self):
		self.subject, self.subject_user = self.hr_report, self.hr_report_user
		self.manager_user = self.hr_boss_user
		self._hidden_then_released()

	def test_an_hr_manager_reading_their_own_review_sees_nothing_the_manager_has_not_submitted(self):
		# Every HR endpoint is in the audit's list, called by this HR person.
		self.subject, self.subject_user = self.hr_subject, self.hr_subject_user
		self._hidden_then_released(skip_paths=self.HR_CSV)

	def test_a_cxo_reading_their_own_review_sees_nothing_the_manager_has_not_submitted(self):
		self.subject, self.subject_user = self.cxo, self.cxo_user
		self._hidden_then_released(skip_paths=self.HR_CSV)

	@unittest.expectedFailure
	def test_DEFECT_hr_cycle_csv_export_shows_a_holder_of_an_hr_role_their_own_unsubmitted_item_changes(self):
		# Found by this pass. export_cycle_kpis_csv reads the review's copies directly
		# (performance_api._copies_of), so for the caller's OWN review it skips
		# review_items.as_employee_saw. Both an HR Manager and a System Manager who have
		# a review of their own can read the manager's unsubmitted renames, targets and
		# removals there. Remove the expectedFailure when the export applies the cut.
		for subject, user in ((self.hr_subject, self.hr_subject_user), (self.cxo, self.cxo_user)):
			self.subject, self.subject_user = subject, user
			r, _ext, goal, rated, _alone = self._in_manager_review()
			self._round(r, "ZQP", 4, 3, goal, rated)
			self._as(self.manager_user)
			self._pa().save_review_item_definition(r.ap, rated, title="ZQP-KPITITLE")
			frappe.set_user("Administrator")
			self._assert_none_of(r, ["ZQP-TITLE", "ZQP-KPITITLE"])

	def test_the_invited_reviewer_reads_round_one_not_the_manager_round_two_work(self):
		pa = self._pa()
		r, _ext, goal, rated, alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.invite_reviewer(r.ap, self.stranger, json.dumps(["past-objectives"]))
		pa.save_review_item_definition(r.ap, goal, title="ZQREV-ONE")
		frappe.set_user("Administrator")
		self._submit(r)
		self._employee_sends_back(r)
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, goal, title="ZQREV-TWO")
		pa.save_review_item_definition(r.ap, rated, target_value=900)
		pa.save_review_item_rating(r.ap, rated, 1, "ZQREV-COMMENT")
		pa.remove_review_item(r.ap, alone, reason="ZQREV-WHY", acknowledge=1)
		pa.add_action_item(r.ap, "ZQREV-ACTION")
		pa.save_forward_planning(r.ap, "ZQREV-PLAN")
		pa.save_manager_review(r.ap, "ZQREV-FEEDBACK", overall_rating=1.23)
		self._as(self.stranger_user)
		view = pa.get_reviewer_view(r.ap)
		frappe.set_user("Administrator")
		text = json.dumps(view, default=str)
		self.assertIn("ZQREV-ONE", text)
		for hidden in ("ZQREV-TWO", "ZQREV-COMMENT", "ZQREV-WHY", "ZQREV-ACTION", "ZQREV-PLAN", "ZQREV-FEEDBACK"):
			self.assertNotIn(hidden, text)
		self.assertNotEqual(900, self._item({"goals": view["goals"], "standalone_kpis": view["standalone_kpis"]},
		                                    rated)["target_value"])
		names = {k["name"] for g in view["goals"] for k in g.get("kpis") or []} | {
			k["name"] for k in view["standalone_kpis"]}
		self.assertIn(alone, names, "the removed item is still listed for the reviewer until submit")


# ───────────────────────── direct calls and REST ─────────────────────────


class TestEmployeeCallingDirectly(_Base589):
	def test_the_employee_is_refused_every_manager_endpoint_and_nothing_changes(self):
		pa = self._pa()
		r, _ext, goal, rated, alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.add_action_item(r.ap, "ZQDIRECT-ITEM")
		frappe.set_user("Administrator")
		row = self._ext(r.ap).action_items[0].name
		before = json.dumps(self._ext(r.ap).as_dict(), default=str, sort_keys=True)
		self._as(self.subject_user)
		calls = {
			"add_action_item": lambda: pa.add_action_item(r.ap, "ZQSNEAK"),
			"update_action_item_status": lambda: pa.update_action_item_status(r.ap, row, "Completed"),
			"save_review_item_definition": lambda: pa.save_review_item_definition(r.ap, goal, title="ZQSNEAK"),
			"remove_review_item": lambda: pa.remove_review_item(r.ap, alone, reason="ZQSNEAK", acknowledge=1),
			"save_manager_review": lambda: pa.save_manager_review(r.ap, "ZQSNEAK", overall_rating=5),
			"submit_manager_review": lambda: pa.submit_manager_review(r.ap, manager_feedback="ZQSNEAK"),
			"invite_reviewer": lambda: pa.invite_reviewer(r.ap, self.stranger, json.dumps(["past-objectives"])),
			"get_manager_review": lambda: pa.get_manager_review(r.ap, view="manager"),
		}
		try:
			for name, call in calls.items():
				with self.assertRaises((frappe.PermissionError, frappe.ValidationError), msg=name):
					call()
				frappe.db.rollback()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(before, json.dumps(self._ext(r.ap).as_dict(), default=str, sort_keys=True),
		                 "a refused call must leave the record untouched")

	def test_the_employee_cannot_read_the_extension_or_its_tables_over_rest(self):
		from frappe.api import v1

		pa = self._pa()
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQREST", 4, 3, goal, rated)
		fields = {
			"Alvoraa Appraisal Extension": ["name", "manager_next_period_goals_text", "manager_submitted_on",
			                                "employee_view", "overall_rating", "manager_feedback"],
			"Alvoraa Review Item": ["name", "title", "employee_view", "manager_comment", "removal_reason"],
			"Appraisal Action Item": ["name", "description", "shown_to_employee", "status"],
		}
		self._as(self.subject_user)
		try:
			for doctype, cols in fields.items():
				for extra in ({}, {"parent": "Alvoraa Appraisal Extension"}):
					frappe.local.form_dict = frappe._dict(fields=json.dumps(cols), **extra)
					with self.assertRaises(frappe.PermissionError, msg=f"{doctype} {extra}"):
						v1.document_list(doctype)
			frappe.local.form_dict = frappe._dict()
			with self.assertRaises(frappe.PermissionError):
				v1.read_doc("Alvoraa Appraisal Extension", r.ap)
			# A filter must not work as a yes/no oracle on a hidden field either.
			frappe.local.form_dict = frappe._dict(
				fields=json.dumps(["name"]),
				filters=json.dumps([["manager_next_period_goals_text", "like", "%ZQREST%"]]))
			with self.assertRaises(frappe.PermissionError):
				v1.document_list("Alvoraa Appraisal Extension")
			with self.assertRaises(frappe.PermissionError):
				frappe.get_list("Alvoraa Appraisal Extension", fields=["name"],
				                filters=[["employee_view", "like", "%"]])
		finally:
			frappe.set_user("Administrator")
			frappe.local.form_dict = frappe._dict()
		self.assertEqual("ZQREST-PLAN", self._ext(r.ap).manager_next_period_goals_text)


# ───────────────────────── the migrate patch ─────────────────────────


class TestPatchEdges(_Base589):
	def _run(self):
		from alvoraa_goals.patches.v1_0 import stamp_manager_submitted_on

		stamp_manager_submitted_on.execute()

	def _state(self, ap):
		ext = self._ext(ap)
		return (str(ext.manager_submitted_on or ""), tuple(int(a.shown_to_employee or 0) for a in ext.action_items))

	def test_the_patch_run_twice_changes_nothing_and_never_overwrites_an_existing_stamp(self):
		pa = self._pa()
		r, _ext, _goal, _rated, _alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.add_action_item(r.ap, "ZQPATCH-ITEM")
		frappe.set_user("Administrator")
		frappe.db.set_value("Alvoraa Appraisal Extension", r.ap, "manager_submitted_on", "2026-10-02 09:00:00")
		frappe.db.commit()
		self._set_status(r.ap, "Completed")
		self._run()
		first = self._state(r.ap)
		self.assertEqual("2026-10-02 09:00:00", first[0], "an existing stamp is kept")
		self._run()
		self.assertEqual(first, self._state(r.ap))

	def test_the_patch_leaves_an_unstamped_review_hidden_and_its_action_items_unshown(self):
		pa = self._pa()
		r, _ext, _goal, _rated, _alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.add_action_item(r.ap, "ZQPATCH-HIDDEN")
		frappe.set_user("Administrator")
		self._run()
		self._run()
		self.assertEqual(("", (0,)), self._state(r.ap))
		self.assertNotIn("ZQPATCH-HIDDEN", self._everything(r))


# ───────────────────────── guard: a new manager field must not fail open ─────────────────────────


class TestGuardNewManagerFields(_Base589):
	"""A field added to the copy DocTypes later is not in MANAGER_ENTRIES. These tests
	change every field of the copy through a document save, as any new code path would,
	and compare what the employee reads before and after. A field that changes the
	employee's page without being listed here fails the test until someone decides."""

	# Review Item fields that reach the employee's page when changed, and why that is right.
	ITEM_EMPLOYEE_OWN = {"self_rating", "self_comment", "self_rated_on"}
	# Definition fields copied once from the live record. The employee reads them, and no
	# manager endpoint can change them (EDITABLE_DEFINITION is the five held-back ones);
	# test_every_manager_writable_field... fails if one of these becomes editable.
	ITEM_FIXED_DEFINITION = {"item_type", "source_doctype", "source_name", "parent_item", "added_in_review",
	                         "description", "unit", "direction", "category", "progress_mode", "baseline_value",
	                         "definition_at_start"}

	def _other_value(self, df, original):
		t = df.fieldtype
		if t in ("Data", "Small Text", "Long Text", "Text"):
			return f"ZQ {df.fieldname}"
		if t == "Code":
			return json.dumps({"title": "ZQ"})
		if t in ("Float", "Percent"):
			return flt(original) + 7
		if t == "Int":
			return int(original or 0) + 7
		if t == "Check":
			return 0 if original else 1
		if t == "Date":
			return "2999-03-03"
		if t == "Datetime":
			return "2999-03-03 03:03:03"
		if t == "Select":
			options = [o for o in (df.options or "").split("\n") if o and o != original]
			return options[0] if options else None
		if t == "Link" and df.options == "User":
			return "Administrator"
		return None

	def _scan(self, doctype, get_row, payload, skip, save):
		"""Change each field once, through ext.save(); return (changed, unsavable, untouched)."""
		changed, unsavable, untouched = set(), [], []
		meta = frappe.get_meta(doctype)
		for df in meta.fields:
			if df.fieldtype in LAYOUT or df.fieldname in skip:
				continue
			ext = get_row("load")
			row = get_row("row", ext)
			original = row.get(df.fieldname)
			value = self._other_value(df, original)
			if value is None:
				untouched.append(df.fieldname)
				continue
			snapshot = frappe.db.get_value(row.doctype, row.name, "*", as_dict=True) if row.doctype != ext.doctype \
				else frappe.db.get_value(ext.doctype, ext.name, "*", as_dict=True)
			base = payload()
			row.set(df.fieldname, value)
			try:
				save(ext)
			except Exception as e:
				frappe.db.rollback()
				unsavable.append((df.fieldname, type(e).__name__))
				continue
			try:
				if payload() != base:
					changed.add(df.fieldname)
			except Exception as e:
				frappe.db.rollback()
				unsavable.append((df.fieldname, "payload " + type(e).__name__))
			restore = {k: v for k, v in snapshot.items() if k not in ("name", "creation", "owner", "idx")}
			frappe.db.set_value(row.doctype, row.name, restore, update_modified=False)
			frappe.db.commit()
		return changed, unsavable, untouched

	def _employee_items_payload(self, ap):
		page = self._page(ap)
		return json.dumps([page["goals"], page["standalone_kpis"], page["removed_items"]], default=str, sort_keys=True)

	def _item_scan(self, state):
		r, _ext, _goal, rated, _alone = self._in_manager_review()
		if state == "round two":
			frappe.db.set_value("Alvoraa Appraisal Extension", r.ap, "manager_submitted_on", "2026-10-02 09:00:00")
			frappe.db.commit()
		self.assertEqual(self._employee_items_payload(r.ap), self._employee_items_payload(r.ap),
		                 "the payload must be stable between two reads or the scan means nothing")

		def get_row(what, ext=None):
			if what == "load":
				return self._ext(r.ap)
			return next(x for x in ext.review_items if x.name == rated)

		from alvoraa_goals import review_items

		return self._scan("Alvoraa Review Item", get_row, lambda: self._employee_items_payload(r.ap),
		                  skip={"employee_view"}, save=review_items.save_review_record)

	def test_no_review_item_field_reaches_the_employee_unless_it_is_held_back_or_the_employees_own(self):
		import alvoraa_goals.review_items as ri

		for state in ("round one", "round two"):
			changed, unsavable, _untouched = self._item_scan(state)
			held_back = set(ri.EMPLOYEE_SEES)
			leaking = changed - self.ITEM_EMPLOYEE_OWN - self.ITEM_FIXED_DEFINITION - held_back
			self.assertEqual(set(), leaking, f"{state}: these fields change what the employee reads "
			                 "and are neither held back (MANAGER_ENTRIES) nor the employee's own")
			# The held-back list must really hold the manager's entries back: a field
			# in it that still changes the page is a broken hold.
			self.assertEqual(set(), changed & set(ri.MANAGER_ENTRIES), f"{state}: held-back field reached the employee")
			self.assertLess(len(unsavable), 12, f"{state}: too many fields could not be tried: {unsavable}")

	def test_every_manager_writable_field_the_endpoints_touch_is_listed_as_held_back(self):
		import alvoraa_goals.review_items as ri

		self.assertLessEqual(set(ri.EDITABLE_DEFINITION), set(ri.MANAGER_ENTRIES))
		self.assertLessEqual(set(ri.MANAGER_FIELDS), set(ri.MANAGER_ENTRIES))
		self.assertIn("removed", ri.MANAGER_ENTRIES)
		self.assertEqual(set(), set(ri.EDITABLE_DEFINITION) & self.ITEM_FIXED_DEFINITION)
		fieldnames = {df.fieldname for df in frappe.get_meta("Alvoraa Review Item").fields}
		self.assertLessEqual(set(ri.EMPLOYEE_SEES), fieldnames, "a held-back name that is no field holds nothing back")

	# The review record: what the employee's own screens (page + extension) show.
	EXT_SKIP = {"appraisal", "employee", "appraisal_cycle", "review_status", "employee_view",
	            "manager_submitted_on", "page_data", "pages_completed", "items_taken_on",
	            "review_window_start", "review_window_end", "freeze_point", "removal_mode", "lock_release_days",
	            "frozen", "frozen_on", "completed_on", "archived"}
	# Fields written by the employee, shown back to the employee.
	EXT_EMPLOYEE_OWN = {"achievements_text", "challenges_text", "development_needs_text", "support_needed",
	                    "next_period_goals_text", "return_reason", "overall_comment"}

	def _employee_ext_payload(self, ap):
		return json.dumps([self._ext_view(ap), self._page(ap)], default=str, sort_keys=True)

	def test_no_review_record_field_reaches_the_employee_unless_held_back_or_the_employees_own(self):
		for state in ("round one", "round two"):
			r, _ext, _goal, _rated, _alone = self._in_manager_review()
			if state == "round two":
				frappe.db.set_value("Alvoraa Appraisal Extension", r.ap, "manager_submitted_on", "2026-10-02 09:00:00")
				frappe.db.commit()
			self.assertEqual(self._employee_ext_payload(r.ap), self._employee_ext_payload(r.ap))

			def get_row(what, ext=None, ap=r.ap):
				return self._ext(ap) if what == "load" else ext

			changed, unsavable, _ = self._scan("Alvoraa Appraisal Extension", get_row,
			                                   lambda ap=r.ap: self._employee_ext_payload(ap), skip=self.EXT_SKIP,
			                                   save=lambda ext: ext.save(ignore_permissions=True))
			self.assertEqual(set(), changed - self.EXT_EMPLOYEE_OWN,
			                 f"{state}: fields that change what the employee reads, and are not the employee's own")
			self.assertLess(len(unsavable), 12, f"{state}: {unsavable}")


def flt(value):
	return float(value or 0)


if __name__ == "__main__":
	unittest.main()
