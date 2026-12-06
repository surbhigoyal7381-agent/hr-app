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
		self.assertIsNotNone(self._ext(r.ap).manager_submitted_on, "the submit stamps the review")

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

	def test_a_round_two_action_item_status_change_stays_hidden_until_submit(self):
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
		# The release half: the next submit shows the new status.
		self._submit(r)
		shown = {a["description"]: a["status"] for a in self._ext_view(r.ap)["action_items"]}
		self.assertEqual("Completed", shown["ZQSTATUS-ITEM"])


# ───────────────────────── who is reading ─────────────────────────


class TestPersonas(_Base589):
	PERSONA_MARKERS = ["ZQP-COMMENT", "ZQP-TITLE", "ZQP-KPITITLE", "ZQP-FEEDBACK", "ZQP-ACTION", "ZQP-PLAN"]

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
		self._hidden_then_released()

	def test_a_cxo_reading_their_own_review_sees_nothing_the_manager_has_not_submitted(self):
		self.subject, self.subject_user = self.cxo, self.cxo_user
		self._hidden_then_released()

	def test_hr_cycle_csv_export_hides_a_holder_of_an_hr_role_their_own_unsubmitted_item_changes(self):
		# Fixed in fix round 1: _copies_of applies the employee cut to the caller's own review.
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

	def test_the_patch_does_not_stamp_a_review_in_manager_review_even_with_a_history_row(self):
		# Round two is under way on migrate day: the manager has already rated and
		# commented, and nothing remembers what the employee last read. Stamping it
		# would show all of that at once. Left unstamped, it stays hidden until the
		# next submit.
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQMIG", 4, 3, goal, rated)
		version = frappe.get_doc({
			"doctype": "Version", "ref_doctype": "Alvoraa Appraisal Extension", "docname": r.ap,
			"data": json.dumps({"changed": [["review_status", "Manager Review", "Employee Final Review"]]}),
		}).insert(ignore_permissions=True)
		self.addCleanup(frappe.delete_doc, "Version", version.name, force=1, ignore_permissions=True)
		self._run()
		self.assertEqual("", self._state(r.ap)[0], "a review in Manager Review is not stamped")
		self.assertEqual((None, ""), (self._ext_view(r.ap)["overall_rating"],
		                              self._ext_view(r.ap)["manager_next_period_goals_text"]))
		self.assertEqual([], self._ext_view(r.ap)["action_items"])
		item = self._item(self._page(r.ap), rated)
		self.assertFalse(item.get("manager_rating"))
		self.assertFalse(item.get("manager_comment"))
		self._assert_none_of(r, ["ZQMIG-COMMENT", "ZQMIG-TITLE", "ZQMIG-ACTION", "ZQMIG-PLAN"])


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


# ───────────────────────── fix round 2 ─────────────────────────


class TestFixRound2(_Base589):
	def _hr_sends_back(self, r):
		self._set_status(r.ap, "HR Review")
		self._as(self.hr_user)
		try:
			self._pa().return_for_revision(r.ap, "hr says redo")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual("Employee Review", self._status(r.ap))

	def _in_employee_review_after_a_submit(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQONE", 4, 3, goal, rated)
		self._submit(r, "ZQONE")
		self._hr_sends_back(r)
		return r

	def test_a_manager_plan_written_in_employee_review_waits_for_the_next_submit(self):
		r = self._in_employee_review_after_a_submit()
		self._as(self.manager_user)
		self._pa().save_forward_planning(r.ap, "ZQLATE-PLAN")
		frappe.set_user("Administrator")
		self.assertEqual("ZQLATE-PLAN", self._ext(r.ap).manager_next_period_goals_text, "it was stored")
		self.assertEqual("ZQONE-PLAN", self._ext_view(r.ap)["manager_next_period_goals_text"])
		self._assert_none_of(r, ["ZQLATE-PLAN"])
		self._set_status(r.ap, "Manager Review")      # the employee sends it again
		self._submit(r)
		self.assertEqual("ZQLATE-PLAN", self._ext_view(r.ap)["manager_next_period_goals_text"])

	def test_an_action_item_status_changed_in_employee_review_waits_for_the_next_submit(self):
		r = self._in_employee_review_after_a_submit()
		row = self._ext(r.ap).action_items[0].name
		self._as(self.manager_user)
		self._pa().update_action_item_status(r.ap, row, "Completed")
		frappe.set_user("Administrator")
		self.assertEqual("Completed", self._ext(r.ap).action_items[0].status, "it was stored")
		shown = {a["description"]: a["status"] for a in self._ext_view(r.ap)["action_items"]}
		self.assertEqual("Open", shown["ZQONE-ACTION"])
		self._set_status(r.ap, "Manager Review")
		self._submit(r)
		shown = {a["description"]: a["status"] for a in self._ext_view(r.ap)["action_items"]}
		self.assertEqual("Completed", shown["ZQONE-ACTION"])

	def test_advancing_out_of_manager_review_releases_like_a_submit(self):
		pa = self._pa()
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQONE", 4, 3, goal, rated)
		self._submit(r, "ZQONE")
		self._employee_sends_back(r)
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, goal, title="ZQADV-TITLE")
		pa.add_action_item(r.ap, "ZQADV-ACTION")
		frappe.set_user("Administrator")
		self.assertTrue([x.name for x in self._ext(r.ap).review_items if x.employee_view],
		                "the round-two rename was remembered")
		self._as(self.manager_user)
		pa.advance_review_status(r.ap)
		frappe.set_user("Administrator")
		ext = self._ext(r.ap)
		self.assertEqual("Employee Final Review", ext.review_status)
		self.assertEqual([], [x.name for x in ext.review_items if x.employee_view])
		self.assertTrue(all(a.shown_to_employee for a in ext.action_items))
		self.assertEqual("ZQADV-TITLE", self._goal_in(self._page(r.ap), goal)["title"])
		self.assertIn("ZQADV-ACTION", [a["description"] for a in self._ext_view(r.ap)["action_items"]])

	def test_hr_of_another_company_cannot_write_a_manager_plan(self):
		other = self._review_of(self.subject_b, "HR Review", company=self.company_b)
		self._as(self.hr_user)
		try:
			with self.assertRaises(frappe.PermissionError):
				self._pa().save_forward_planning(other, "ZQOTHERCO-PLAN")
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(self._ext(other).manager_next_period_goals_text)

	def test_hr_of_the_same_company_still_writes_the_plan_at_hr_review(self):
		ap = self._review_of(self.subject, "HR Review")
		self._as(self.hr_user)
		try:
			self._pa().save_forward_planning(ap, "ZQHR-PLAN")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual("ZQHR-PLAN", self._ext(ap).manager_next_period_goals_text)

	def test_calibration_counts_only_shown_action_items_on_your_own_row(self):
		pa = self._pa()
		ap = self._review_of(self.hr_subject, "Manager Review")
		cycle = frappe.db.get_value("Appraisal", ap, "appraisal_cycle")
		self._as(self.manager_user)
		pa.add_action_item(ap, "ZQCAL-ACTION")
		frappe.set_user("Administrator")

		def own_count():
			self._as(self.hr_subject_user)
			try:
				rows = {x["appraisal"]: x for x in pa.get_calibration_overview(cycle)["rows"]}
			finally:
				frappe.set_user("Administrator")
			return rows[ap]["action_items_count"]

		self.assertEqual(0, own_count())
		self._as(self.manager_user)
		pa.submit_manager_review(ap, manager_feedback="ZQCAL-FEEDBACK")
		frappe.set_user("Administrator")
		self.assertEqual(1, own_count())

	# ── her decision A: the employee's save after a send-back keeps the manager's hidden changes ──

	def _employee_saves_form(self, r, row, **changes):
		"""The edit form sends every field as the employee was shown it, plus what they changed."""
		page = self._page(r.ap)
		item = self._item(page, row) or self._goal_in(page, row)
		form = {k: item.get(k) for k in ("title", "target_value", "weightage", "period_start", "period_end")
		        if item.get(k) not in (None, "")}
		form.update(changes)
		self._as(self.subject_user)
		try:
			return self._pa().save_review_item_definition(r.ap, row, **form)
		finally:
			frappe.set_user("Administrator")

	def _manager_changes_then_sends_back(self, r, goal, rated):
		pa = self._pa()
		target = self._item(self._page(r.ap), rated)["target_value"]
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, goal, title="ZQMGR-TITLE")
		pa.save_review_item_definition(r.ap, rated, target_value=target + 500)
		pa.return_for_revision(r.ap, "back to you")
		frappe.set_user("Administrator")
		self.assertEqual("Employee Review", self._status(r.ap))

	def test_the_employees_save_changes_only_what_they_changed_and_keeps_the_managers_hidden_edits(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()
		shown_target = self._item(self._page(r.ap), rated)["target_value"]
		self._manager_changes_then_sends_back(r, goal, rated)
		self._employee_saves_form(r, rated, title="ZQEMP-TITLE")
		live = {x.name: x for x in self._ext(r.ap).review_items}
		self.assertEqual("ZQEMP-TITLE", live[rated].title, "the employee's change was saved")
		self.assertEqual(shown_target + 500, live[rated].target_value, "the manager's target was not overwritten")
		self.assertEqual("ZQMGR-TITLE", live[goal].title)
		page = self._page(r.ap)
		self.assertEqual(("ZQEMP-TITLE", shown_target),
		                 (self._item(page, rated)["title"], self._item(page, rated)["target_value"]),
		                 "after a reload the employee sees their own change, and still not the manager's")
		self.assertNotEqual("ZQMGR-TITLE", self._goal_in(page, goal)["title"])
		self._assert_none_of(r, ["ZQMGR-TITLE"])
		self._set_status(r.ap, "Manager Review")
		self._submit(r)
		page = self._page(r.ap)
		self.assertEqual(("ZQEMP-TITLE", shown_target + 500),
		                 (self._item(page, rated)["title"], self._item(page, rated)["target_value"]))
		self.assertEqual("ZQMGR-TITLE", self._goal_in(page, goal)["title"])

	def test_the_employee_can_still_save_an_item_the_manager_removed_and_is_not_told_it_was(self):
		pa = self._pa()
		r, _ext, _goal, _rated, alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.remove_review_item(r.ap, alone, reason="ZQGONE-WHY", acknowledge=1)
		pa.return_for_revision(r.ap, "back to you")
		frappe.set_user("Administrator")
		self.assertIsNotNone(self._item(self._page(r.ap), alone), "the employee still reads it")
		self._employee_saves_form(r, alone, title="ZQEMP-ON-REMOVED")
		self.assertEqual("ZQEMP-ON-REMOVED", self._item(self._page(r.ap), alone)["title"])
		self._as(self.subject_user)
		try:
			pa.save_review_item_rating(r.ap, alone, 3, "ZQSELF-COMMENT")
		finally:
			frappe.set_user("Administrator")
		self._assert_none_of(r, ["ZQGONE-WHY"])
		self._set_status(r.ap, "Manager Review")
		self._submit(r)
		self.assertIsNone(self._item(self._page(r.ap), alone), "the removal takes effect at the submit")

	def test_the_page_says_items_are_locked_after_a_send_back_and_not_in_the_first_round(self):
		pa = self._pa()
		r, _ext, _goal, _rated, alone = self._in_manager_review()
		self._set_status(r.ap, "Employee Review")
		self.assertIs(self._page(r.ap)["items_locked"], False, "the first round: items are open")
		self._set_status(r.ap, "Manager Review")
		self._as(self.manager_user)
		pa.remove_review_item(r.ap, alone, reason="ZQFLAG-WHY", acknowledge=1)
		pa.return_for_revision(r.ap, "back to you")
		frappe.set_user("Administrator")
		self.assertIs(self._page(r.ap)["items_locked"], True, "after a send-back: locked")

	# ── her decision B: the written feedback and the card rating follow the last submit ──

	def _final(self, ap):
		self._as(self.subject_user)
		try:
			return self._pa().get_employee_final_review(ap)
		finally:
			frappe.set_user("Administrator")

	def _card_rating(self, ap):
		self._as(self.subject_user)
		try:
			return next(x for x in self._pa().get_my_appraisals()["own"] if x["name"] == ap)["overall_rating"]
		finally:
			frappe.set_user("Administrator")

	def test_before_any_submit_the_final_review_and_the_card_show_nothing(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQONE", 4, 3, goal, rated)
		self._as(self.subject_user)
		try:
			with self.assertRaises(frappe.ValidationError):
				self._pa().get_employee_final_review(r.ap)
		finally:
			frappe.set_user("Administrator")
		self.assertIsNone(self._card_rating(r.ap))

	def test_after_a_manager_send_back_the_final_review_and_the_card_show_the_last_submitted_version(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()
		self._round(r, "ZQONE", 4, 3, goal, rated)
		self._submit(r, "ZQONE")
		self._employee_sends_back(r)
		self._round(r, "ZQTWO", 2, 1, goal, rated)
		final = self._final(r.ap)
		self.assertEqual(("ZQONE-FEEDBACK-FINAL", 3.0), (final["manager_feedback"], final["overall_rating"]))
		self.assertEqual(3.0, self._card_rating(r.ap))
		self.assertNotIn("ZQTWO-FEEDBACK", json.dumps(final, default=str))
		self._submit(r, "ZQTWO")
		final = self._final(r.ap)
		self.assertEqual(("ZQTWO-FEEDBACK-FINAL", 1.0), (final["manager_feedback"], final["overall_rating"]))
		self.assertEqual(1.0, self._card_rating(r.ap))

	def test_after_an_hr_send_back_the_final_review_and_the_card_show_the_last_submitted_version(self):
		r = self._in_employee_review_after_a_submit()
		final = self._final(r.ap)
		self.assertEqual(("ZQONE-FEEDBACK-FINAL", 3.0), (final["manager_feedback"], final["overall_rating"]))
		self.assertEqual(3.0, self._card_rating(r.ap))


# ── fix round 3: the employee's save and the pages read what the employee read ──

def review_items_discard():
	from alvoraa_goals.review_items import REMOVAL_DISCARD

	return REMOVAL_DISCARD


class TestFixRound3(_Base589):
	def _fix_live_values(self, ext, **by_row):
		"""Put known live values on the copies before the manager touches anything.
		by_row: row name -> {field: value}; every other row gets weight 0."""
		for row in ext.review_items:
			values = by_row.get(row.name, {"weightage": 0})
			for field, value in values.items():
				frappe.db.set_value("Alvoraa Review Item", row.name, field, value)
		frappe.db.commit()

	def _manager_then_back(self, r, *calls):
		"""The manager makes calls (pa function, args, kwargs) in Manager Review, then sends it back."""
		pa = self._pa()
		self._as(self.manager_user)
		try:
			for fn, args, kwargs in calls:
				getattr(pa, fn)(r.ap, *args, **kwargs)
			pa.return_for_revision(r.ap, "back to you")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual("Employee Review", self._status(r.ap))

	def _employee_saves(self, r, row, **changes):
		self._as(self.subject_user)
		try:
			return self._pa().save_review_item_definition(r.ap, row, **changes)
		finally:
			frappe.set_user("Administrator")

	def _weights(self):
		r, ext, goal, rated, alone = self._in_manager_review()
		self._fix_live_values(ext, **{goal: {"weightage": 20}, rated: {"weightage": 30}, alone: {"weightage": 30}})
		return r, goal, rated, alone

	def _final(self, ap):
		self._as(self.subject_user)
		try:
			return self._pa().get_employee_final_review(ap)
		finally:
			frappe.set_user("Administrator")

	# F7 (a): the 100% check and its message
	def test_the_weight_message_adds_up_what_the_employee_reads_not_the_hidden_weights(self):
		r, goal, rated, _alone = self._weights()
		self._manager_then_back(r, ("save_review_item_definition", (goal,), {"weightage": 40}))   # 40 + 30 + 30
		with self.assertRaises(frappe.ValidationError) as caught:
			self._employee_saves(r, rated, weightage=55)      # they read 20 + 55 + 30
		self.assertIn("105.0%", str(caught.exception))
		self.assertNotIn("125", str(caught.exception), "the manager's hidden 40 was added in")

	def test_a_hidden_manager_weight_does_not_refuse_a_total_the_employee_reads_as_fine(self):
		r, goal, rated, _alone = self._weights()
		self._manager_then_back(r, ("save_review_item_definition", (goal,), {"weightage": 40}))   # 40 + 30 + 30
		self.assertEqual(["weightage"], self._employee_saves(r, rated, weightage=45)["changed"])  # they read 20 + 45 + 30

	def test_a_hidden_removal_does_not_let_a_total_pass_that_the_employee_reads_as_over_100(self):
		r, goal, rated, alone = self._weights()
		self._manager_then_back(r, ("remove_review_item", (alone,), {"reason": "ZQWHY", "acknowledge": 1}))
		with self.assertRaises(frappe.ValidationError) as caught:
			self._employee_saves(r, rated, weightage=60)      # they still read the third item: 20 + 60 + 30
		self.assertIn("110.0%", str(caught.exception))
		self.assertNotIn("ZQWHY", str(caught.exception))

	# F7 (b): the period check
	def test_the_period_check_uses_the_end_date_the_employee_reads(self):
		r, ext, goal, rated, _alone = self._in_manager_review()
		self._fix_live_values(ext, **{rated: {"period_start": "2026-01-01", "period_end": "2026-12-31", "weightage": 0}})
		self._manager_then_back(r, ("save_review_item_definition", (rated,), {"period_end": "2026-03-01"}))
		self.assertEqual(["period_start"], self._employee_saves(r, rated, period_start="2026-06-01")["changed"],
		                 "June is before the end date they read (31 Dec), whatever the hidden one is")
		with self.assertRaises(frappe.ValidationError):
			self._employee_saves(r, rated, period_start="2027-01-01")   # after the end they read

	# F7 (c): the answer does not confirm a guess
	def test_typing_the_hidden_value_is_answered_and_shown_like_any_other_change(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()
		shown = self._item(self._page(r.ap), rated)["target_value"]
		self._manager_then_back(r, ("save_review_item_definition", (rated,), {"target_value": shown + 500}))
		hit = self._employee_saves(r, rated, target_value=shown + 500)      # the manager's hidden figure
		miss = self._employee_saves(r, rated, target_value=shown + 777)
		self.assertEqual(["target_value"], hit["changed"])
		self.assertEqual(hit, miss, "a right guess and a wrong guess get the same answer")
		self._employee_saves(r, rated, target_value=shown + 500)
		self.assertEqual(shown + 500, self._item(self._page(r.ap), rated)["target_value"],
		                 "what they typed shows after a reload, even when it equals the hidden value")

	# N4: the attainment follows the target they typed
	def test_attainment_in_the_employees_view_follows_their_own_new_target(self):
		r, _ext, goal, rated, _alone = self._in_manager_review()
		before = self._item(self._page(r.ap), rated)
		self._manager_then_back(r, ("save_review_item_definition", (rated,), {"title": "ZQ-RENAMED"}))
		self._employee_saves(r, rated, target_value=before["target_value"] * 2)
		after = self._item(self._page(r.ap), rated)
		self.assertEqual(before["target_value"] * 2, after["target_value"])
		self.assertTrue(flt(before["actual_value"]), "the fixture must have a non-zero actual for this test to mean anything")
		self.assertNotEqual(before["attainment_pct"], after["attainment_pct"], "the old attainment beside a new target")

	# F8: reviewer comments after a send-back
	def test_reviewer_comments_given_after_the_last_submit_stay_hidden_until_the_next_submit(self):
		pa = self._pa()
		r, _ext, _goal, _rated, _alone = self._in_manager_review()
		self._as(self.manager_user)
		pa.invite_reviewer(r.ap, self.stranger, json.dumps(["past-objectives"]))
		frappe.set_user("Administrator")
		self._as(self.stranger_user)
		pa.submit_reviewer_comments(r.ap, "ZQREV-ONE", "{}")
		frappe.set_user("Administrator")
		self._as(self.manager_user)
		pa.submit_manager_review(r.ap, manager_feedback="ZQREV-FINAL", reviewer_comments_visible=1)
		frappe.set_user("Administrator")
		self.assertIn("ZQREV-ONE", json.dumps(self._final(r.ap)["invited_reviewer_comments"]),
		              "at Employee Final Review the comments given before the submit show")
		self._employee_sends_back(r)
		self.assertIn("ZQREV-ONE", json.dumps(self._final(r.ap)["invited_reviewer_comments"]),
		              "after the send-back, still what was there at the submit")
		self._as(self.stranger_user)
		pa.submit_reviewer_comments(r.ap, "ZQREV-TWO", "{}")
		frappe.set_user("Administrator")
		self.assertNotIn("ZQREV-TWO", json.dumps(self._final(r.ap), default=str))
		self._assert_none_of(r, ["ZQREV-TWO"], skip_paths=())
		self._as(self.manager_user)
		pa.submit_manager_review(r.ap, manager_feedback="ZQREV-FINAL2", reviewer_comments_visible=1)
		frappe.set_user("Administrator")
		self.assertIn("ZQREV-TWO", json.dumps(self._final(r.ap)["invited_reviewer_comments"]))

	# user decision: after the manager's submit, the manager cannot change the plan; HR can
	def test_the_manager_cannot_change_the_plan_once_they_have_submitted(self):
		for stage in ("Employee Final Review", "HR Review", "Completed"):
			ap = self._review_of(self.subject, stage)
			self._as(self.manager_user)
			try:
				with self.assertRaises(frappe.ValidationError, msg=stage) as caught:
					self._pa().save_forward_planning(ap, "ZQLATE-MGR-PLAN")
			finally:
				frappe.set_user("Administrator")
			self.assertIn("no longer change the plan", str(caught.exception))
			self.assertNotEqual("ZQLATE-MGR-PLAN", self._ext(ap).manager_next_period_goals_text, stage)

	def test_hr_still_changes_the_plan_and_anyone_still_updates_an_action_status_after_the_submit(self):
		ap = self._review_of(self.subject, "HR Review")
		ext = self._ext(ap)
		ext.append("action_items", {"description": "ZQLATE-ACTION", "status": "Open", "shown_to_employee": 1})
		ext.save(ignore_permissions=True)
		frappe.db.commit()
		row = self._ext(ap).action_items[-1].name
		self._as(self.manager_user)
		try:
			self._pa().update_action_item_status(ap, row, "Completed")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual("Completed", self._ext(ap).action_items[-1].status)
		self._as(self.hr_user)
		try:
			self._pa().save_forward_planning(ap, "ZQHR-LATE-PLAN")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual("ZQHR-LATE-PLAN", self._ext(ap).manager_next_period_goals_text)


# ── fix round 4: after a send-back the employee edits and rates, but cannot add, remove or delete ──

SAME_REFUSAL = "Your review was sent back to you."


class TestFixRound4(_Base589):
	def _employee_calls(self, name, *args, **kwargs):
		self._as(self.subject_user)
		try:
			return getattr(self._pa(), name)(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def _sent_back(self, with_submit, reason="back to you"):
		"""A review in Employee Review after a send-back. The manager removed the standalone
		KPI before sending it back; the employee added a new KPI of their own earlier.
		Returns (r, fresh row name, the manager-removed row name)."""
		pa = self._pa()
		r = self._review(status="Employee Review")
		fresh = self._kpi(self.subject, None, start=r.start, end=r.end)
		self._employee_calls("set_review_selection", r.ap, selected_kpis_json=json.dumps([r.alone, fresh]))
		fresh_row = _row_for(self._ext(r.ap), fresh).name
		alone_row = _row_for(self._ext(r.ap), r.alone).name
		self._set_status(r.ap, "Manager Review")
		if with_submit:
			self._submit(r)
			self._employee_sends_back(r)
			self.assertEqual("Manager Review", self._status(r.ap))
		self._as(self.manager_user)
		try:
			pa.remove_review_item(r.ap, alone_row, reason="ZQGONE-WHY", acknowledge=1)
			pa.return_for_revision(r.ap, reason)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual("Employee Review", self._status(r.ap))
		return r, fresh_row, alone_row

	def _refusals(self, r, fresh_row, alone_row):
		"""The text of the refusal each of the four employee paths gives, for several rows."""
		out = {}
		spare = self._kpi(self.subject, None, start=r.start, end=r.end)
		calls = {
			"add": ("set_review_selection", (r.ap,), {"selected_kpis_json": json.dumps([r.alone, spare, fresh_row])}),
			"dialog save": ("set_review_selection", (r.ap,),
			                {"selected_kpis_json": json.dumps([r.alone]), "acknowledge_removal": 1}),
		}
		for row in (fresh_row, alone_row, "ZQNOSUCHROW"):
			calls[f"remove {row[:6]}"] = ("remove_review_item", (r.ap, row), {"acknowledge": 1})
			calls[f"remove unconfirmed {row[:6]}"] = ("remove_review_item", (r.ap, row), {})
			calls[f"delete {row[:6]}"] = ("delete_review_item", (r.ap, row), {"acknowledge": 1})
			calls[f"delete unconfirmed {row[:6]}"] = ("delete_review_item", (r.ap, row), {})
		for label, (fn, args, kwargs) in calls.items():
			with self.assertRaises(frappe.ValidationError, msg=label) as caught:
				self._employee_calls(fn, *args, **kwargs)
			out[label] = str(caught.exception)
		return out

	def _assert_all_refused_alike(self, state):
		refusals = self._refusals(*state)
		self.assertEqual(1, len(set(refusals.values())), refusals)
		self.assertIn(SAME_REFUSAL, next(iter(refusals.values())))
		return next(iter(refusals.values()))

	def test_after_a_send_back_with_an_earlier_submit_all_four_paths_are_refused_alike(self):
		state = self._sent_back(with_submit=True)
		self.assertIsNotNone(self._ext(state[0].ap).manager_submitted_on)
		self._assert_all_refused_alike(state)
		self.assertTrue(frappe.db.exists("KPI", state[0].alone), "nothing was deleted")

	def test_after_a_send_back_with_no_earlier_submit_all_four_paths_are_refused_alike(self):
		state = self._sent_back(with_submit=False)
		self.assertIsNone(self._ext(state[0].ap).manager_submitted_on)
		self._assert_all_refused_alike(state)

	def test_the_refusal_is_the_same_text_with_and_without_an_earlier_submit_and_with_or_without_a_reason(self):
		texts = {self._assert_all_refused_alike(self._sent_back(with_submit=s, reason=why))
		         for s in (False, True) for why in ("back to you", "")}
		self.assertEqual(1, len(texts), texts)

	def test_a_send_back_without_a_reason_still_marks_the_review_as_sent_back(self):
		r, _fresh, _alone = self._sent_back(with_submit=False, reason="")
		self.assertTrue(self._ext(r.ap).return_reason)

	def test_the_dialog_lists_a_manager_removed_item_as_the_employee_still_reads_it(self):
		for with_submit in (False, True):
			r, _fresh, _alone = self._sent_back(with_submit=with_submit)
			listed = {k["name"]: k["selected"] for k in self._employee_calls("get_available_for_review", r.ap)["kpis"]}
			self.assertTrue(listed[r.alone], f"ticked, as before the manager removed it (earlier submit: {with_submit})")

	def test_after_a_send_back_the_employee_can_still_edit_and_rate_items(self):
		r, fresh_row, _alone = self._sent_back(with_submit=False)
		self._employee_calls("save_review_item_rating", r.ap, fresh_row, 3, "ZQSELF")
		self.assertEqual(["title"], self._employee_calls("save_review_item_definition", r.ap, fresh_row,
		                                                  title="ZQNEWTITLE")["changed"])

	def test_the_manager_and_hr_can_still_remove_after_a_send_back(self):
		pa = self._pa()
		r, fresh_row, _alone = self._sent_back(with_submit=True)
		self._set_status(r.ap, "Manager Review")
		self._as(self.manager_user)
		try:
			self.assertTrue(pa.remove_review_item(r.ap, fresh_row, reason="ZQMGR-WHY", acknowledge=1)["ok"])
		finally:
			frappe.set_user("Administrator")
		self._set_status(r.ap, "HR Review")
		self.assertTrue(self._ext(r.ap).return_reason, "the earlier send-back left its reason on the record")
		row = _row_for(self._ext(r.ap), r.under).name
		self._as(self.hr_user)
		try:
			self.assertTrue(pa.remove_review_item(r.ap, row, reason="ZQHR-WHY", acknowledge=1)["ok"])
		finally:
			frappe.set_user("Administrator")

	def test_before_any_send_back_the_employee_can_still_add_remove_and_delete(self):
		r = self._review(status="Employee Review")
		fresh = self._kpi(self.subject, None, start=r.start, end=r.end)
		self.assertEqual(1, self._employee_calls("set_review_selection", r.ap,
		                                         selected_kpis_json=json.dumps([r.alone, fresh]))["added"])
		row = _row_for(self._ext(r.ap), fresh).name
		self._employee_calls("delete_review_item", r.ap, row, acknowledge=1)
		self.assertFalse(frappe.db.exists("KPI", fresh))
		self.assertTrue(self._employee_calls("remove_review_item", r.ap, _row_for(self._ext(r.ap), r.alone).name,
		                                     acknowledge=1)["ok"])
		self.assertEqual(1, self._employee_calls("set_review_selection", r.ap,
		                                         selected_kpis_json=json.dumps([r.alone]))["added"])

	# F11: the manager removed an Objective and sent the review back; the employee still reads it
	def _objective_removed_by_manager(self):
		r, _ext, goal, _rated, _alone = self._in_manager_review()
		self._manager_then_back(r, ("remove_review_item", (goal,), {"reason": "ZQGONE-WHY", "acknowledge": 1}))
		return r, goal

	def _manager_then_back(self, r, *calls):
		pa = self._pa()
		self._as(self.manager_user)
		try:
			for fn, args, kwargs in calls:
				getattr(pa, fn)(r.ap, *args, **kwargs)
			pa.return_for_revision(r.ap, "back to you")
		finally:
			frappe.set_user("Administrator")

	def test_the_employees_page_save_and_send_accept_an_objective_the_manager_removed_but_they_still_read(self):
		r, goal = self._objective_removed_by_manager()
		self.assertIsNotNone(self._goal_in(self._page(r.ap), goal), "the employee still reads it")
		wizard = json.dumps({"goals": {goal: {"rating": 3, "comment": "ZQSELF-ON-REMOVED"}}})
		old_screen = json.dumps({"objectives": {goal: {"reflection": "ZQREFLECT"}}})
		# a made-up row is still refused
		with self.assertRaises(frappe.PermissionError):
			self._employee_calls("save_review_page", r.ap, "wizard", json.dumps({"goals": {"ZQNOSUCHROW": {"rating": 3}}}))
		self._employee_calls("save_review_page", r.ap, "wizard", wizard)
		self._employee_calls("save_review_page", r.ap, "past-objectives", old_screen)
		self._employee_calls("submit_employee_review", r.ap)
		self.assertEqual("Manager Review", self._status(r.ap))
		row = next(x for x in self._ext(r.ap).review_items if x.name == goal)
		self.assertEqual((3, "ZQSELF-ON-REMOVED"), (int(row.self_rating), row.self_comment))
		self.assertTrue(row.removed, "the manager's removal stands")

	def test_the_dialog_lists_a_manager_removed_objective_as_ticked(self):
		r, goal = self._objective_removed_by_manager()
		listed = {g["name"]: g["selected"] for g in self._employee_calls("get_available_for_review", r.ap)["goals"]}
		self.assertTrue(listed[r.goal], "ticked, as the employee still reads it")


def flt(value):
	return float(value or 0)


if __name__ == "__main__":
	unittest.main()
