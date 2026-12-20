"""Slice 190 (ALV-719): the By KRA switch-on blockers, the lock and the review copy.

R5-2: once HR has generated the person's Appraisal for a By KRA cycle, the person cannot cancel, restore,
retype, move or delete their own objectives and measures, even with no reading approved yet. Manager and HR can.
R5-1: a By KRA review copies this cycle's objectives only (R16 is skipped there).

Synthetic people only, tagged S178 (builders come from test_kra_scoring_178_review.Gen178).
"""

from unittest import mock

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_goals import kra_scoring, review_items
from alvoraa_portal import goals_api, hr_api, performance_api
from alvoraa_portal.tests.test_kra_scoring_178 import make_cycle
from alvoraa_portal.tests.test_kra_scoring_178_review import Gen178


class TestReviewStartedLock(Gen178):
    def started(self):
        """A By KRA cycle where HR has generated Asha's Appraisal. No reading is approved anywhere."""
        win, repeat, care = self.ready_example()
        for g in (win, repeat, care):
            frappe.db.set_value("Individual Goal", g.name, "owner", self.emp_user)
        for k in (self.accounts, self.demos, self.complaints, self.callbacks):
            frappe.db.set_value("KPI", k.name, "owner", self.emp_user)
        return win, repeat, care

    def generated(self):
        out = self.generate()
        self.assertEqual(len(out["created"]), 1, out)
        self.assertTrue(self.appraisal())

    def status(self, goal):
        return frappe.db.get_value("Individual Goal", goal.name, "status")

    def test_alv719_r52_before_the_appraisal_exists_the_person_still_tidies_her_own_objectives(self):
        win, repeat, care = self.started()
        self.as_user(self.emp_user, hr_api.update_goal_status, repeat.name, "Cancelled")
        self.assertEqual(self.status(repeat), "Cancelled")
        self.as_user(self.emp_user, hr_api.update_goal_status, repeat.name, "Active")
        self.assertEqual(self.status(repeat), "Active")

    def test_alv719_r52_after_the_appraisal_exists_the_person_cannot_cancel_restore_retype_move_or_delete(self):
        win, repeat, care = self.started()
        self.generated()
        # cancel, through the portal
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.as_user(self.emp_user, hr_api.update_goal_status, repeat.name, "Cancelled")
        self.assertEqual(self.status(repeat), "Active")
        # the refusal says what happened and what to do next
        self.assertIn("Your review for this cycle has started", str(ctx.exception))
        self.assertIn("Ask your manager or HR", str(ctx.exception))
        # cancel a measure
        kpi_status = frappe.db.get_value("KPI", self.complaints.name, "status")
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.as_user(self.emp_user, lambda: self._save(self.complaints, status="Cancelled"))
        self.assertEqual(frappe.db.get_value("KPI", self.complaints.name, "status"), kpi_status)
        self.assertIn("Ask your manager or HR", str(ctx.exception))
        # retype and move to another area, through the portal save and a Desk-style save
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, goals_api.update_goal, repeat.name, goal_type="Development")
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, goals_api.update_goal, repeat.name, kra=self.CARE)
        self.assertEqual(frappe.db.get_value("Individual Goal", repeat.name, ["goal_type", "kra"]), ("Business", self.SALES))
        # take out of the cycle
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.as_user(self.emp_user, performance_api.set_cycle_membership, "goal", repeat.name, self.cycle, 0)
        self.assertEqual(frappe.db.get_value("Individual Goal", repeat.name, "appraisal_cycle"), self.cycle)
        self.assertIn("Ask your manager or HR", str(ctx.exception))
        # delete a measure and an objective
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, performance_api.delete_kpi, self.callbacks.name)
        solo = self.goal("Solo", self.SALES, owner=self.emp_user)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, goals_api.delete_goal, solo.name)
        self.assertTrue(frappe.db.exists("KPI", self.callbacks.name))
        self.assertTrue(frappe.db.exists("Individual Goal", solo.name))

    def _save(self, kpi, **values):
        doc = frappe.get_doc("KPI", kpi.name)
        doc.update(values)
        doc.flags.ignore_permissions = True
        doc.save()

    def test_alv719_r52_the_manager_and_hr_still_can_and_hr_of_another_company_cannot(self):
        win, repeat, care = self.started()
        self.generated()
        self.as_user(self.mgr_user, hr_api.update_goal_status, repeat.name, "Cancelled")
        self.assertEqual(self.status(repeat), "Cancelled")
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_b_user, hr_api.update_goal_status, repeat.name, "Active")
        self.as_user(self.hr_user, hr_api.update_goal_status, repeat.name, "Active")
        self.assertEqual(self.status(repeat), "Active")
        self.as_user(self.hr_user, goals_api.update_goal, repeat.name, goal_type="Development")
        self.assertEqual(frappe.db.get_value("Individual Goal", repeat.name, "goal_type"), "Development")

    def test_alv719_r52_a_refused_cancel_leaves_the_area_figure_where_it_was(self):
        win, repeat, care = self.started()
        self.approved(self.accounts, 8)
        self.approved(self.demos, 30)
        self.generated()
        area = lambda: {a["kra"]: a.get("pct") for a in kra_scoring.live_figures(self.emp, self.cycle)["areas"]}
        before = area()
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, hr_api.update_goal_status, repeat.name, "Cancelled")
        self.assertEqual(area(), before)
        self.as_user(self.mgr_user, hr_api.update_goal_status, repeat.name, "Cancelled")
        self.assertNotEqual(area(), before, "the manager's cancel does move it: that is what the lock guards")

    def test_alv719_r52_the_saved_owner_decides_so_changing_the_owner_on_the_save_does_not_escape(self):
        win, repeat, care = self.started()
        self.generated()
        doc = frappe.get_doc("Individual Goal", repeat.name)
        doc.employee = self.other
        doc.flags.ignore_permissions = True
        frappe.set_user(self.emp_user)
        try:
            with self.assertRaises(frappe.PermissionError):
                doc.save()
        finally:
            frappe.set_user("Administrator")
        self.assertEqual(frappe.db.get_value("Individual Goal", repeat.name, "employee"), self.emp)

    def test_alv719_r52_a_cancelled_appraisal_opens_the_lock_again(self):
        win, repeat, care = self.started()
        self.generated()
        frappe.db.set_value("Appraisal", self.appraisal(), "docstatus", 2)
        self.as_user(self.emp_user, hr_api.update_goal_status, repeat.name, "Cancelled")
        self.assertEqual(self.status(repeat), "Cancelled")

    def test_alv719_r52_an_old_model_cycle_is_unchanged(self):
        win, repeat, care = self.started()
        self.generated()
        frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
        self.as_user(self.emp_user, hr_api.update_goal_status, repeat.name, "Cancelled")
        self.assertEqual(self.status(repeat), "Cancelled")


class TestByKraReviewCopiesThisCycleOnly(Gen178):
    """R5-1: R16 stays for the old model and is skipped for By KRA."""

    def copies(self, cycle_name, held_goal):
        ap = frappe._dict(employee=self.emp, appraisal_cycle=cycle_name)
        ext = frappe._dict(name="S190-no-such-review")
        start, end = add_days(nowdate(), -20), add_days(nowdate(), 20)
        with mock.patch.object(review_items, "_held_by_other_open_reviews", return_value=({held_goal.name}, set())):
            goals, _kpis = review_items._items_for_review(ext, ap, start, end)
        return {g.name for g in goals}

    def test_alv719_r51_an_objective_held_by_an_old_review_is_not_copied_into_a_by_kra_review(self):
        old = make_cycle("S178 Old cycle 190", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        held = self.goal("Held by the old review", self.SALES, cycle=old)
        own = self.goal("This cycle's own", self.SALES)
        self.assertEqual(self.copies(self.cycle, held), {own.name})

    def test_alv719_r51_pin_the_old_model_still_pulls_the_held_objective_in(self):
        old = make_cycle("S178 Old cycle 190", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        held = self.goal("Held by the old review", self.SALES, cycle=old)
        frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
        own = self.goal("This cycle's own", self.SALES)
        self.assertEqual(self.copies(self.cycle, held), {own.name, held.name})


class _Builders(Gen178):
    started = TestReviewStartedLock.started
    generated = TestReviewStartedLock.generated
    _save = TestReviewStartedLock._save


class TestWhereTheScoreReadsFrom(_Builders):
    """Round 2, architect F1: the lock follows what the score reads, not only the item's own saved cycle."""

    def old_cycle_goal(self, with_reading=True):
        """A strong objective of Asha's filed under an old-model cycle, with an approved reading."""
        old = make_cycle("S178 Old cycle 190 F1", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        goal = self.goal("Strong old work", self.SALES, cycle=old, owner=self.emp_user)
        measure = self.measure(goal, "Old measure", 10)
        if with_reading:
            self.approved(measure, 10)
        return goal, measure

    def test_alv719_f1a_after_the_appraisal_exists_the_person_cannot_move_an_objective_in(self):
        self.started()
        self.generated()
        goal, measure = self.old_cycle_goal()
        for kind, item in (("goal", goal), ("kpi", measure)):
            with self.assertRaises(frappe.PermissionError) as ctx:
                self.as_user(self.emp_user, performance_api.set_cycle_membership, kind, item.name, self.cycle, 1)
            self.assertIn("Ask your manager or HR", str(ctx.exception))
        self.assertNotEqual(frappe.db.get_value("Individual Goal", goal.name, "appraisal_cycle"), self.cycle)
        # the manager still can
        self.as_user(self.mgr_user, performance_api.set_cycle_membership, "goal", goal.name, self.cycle, 1)
        self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "appraisal_cycle"), self.cycle)

    def test_alv719_f1a_before_the_appraisal_exists_she_may_still_add_her_own_work(self):
        self.started()
        goal, measure = self.old_cycle_goal(with_reading=False)
        self.as_user(self.emp_user, performance_api.set_cycle_membership, "goal", goal.name, self.cycle, 1)
        self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "appraisal_cycle"), self.cycle)

    def test_alv719_f1b_she_cannot_cancel_a_measure_whose_own_cycle_is_empty_under_a_by_kra_objective(self):
        win, repeat, care = self.started()
        frappe.db.set_value("KPI", self.demos.name, "appraisal_cycle", None)
        self.generated()
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.as_user(self.emp_user, lambda: self._save(self.demos, status="Cancelled"))
        self.assertIn("Ask your manager or HR", str(ctx.exception))
        self.assertNotEqual(frappe.db.get_value("KPI", self.demos.name, "status"), "Cancelled")
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, performance_api.delete_kpi, self.demos.name)
        self.assertTrue(frappe.db.exists("KPI", self.demos.name))
        self.as_user(self.mgr_user, lambda: self._save(self.demos, status="Cancelled"))
        self.assertEqual(frappe.db.get_value("KPI", self.demos.name, "status"), "Cancelled")

    def test_alv719_f1c_she_cannot_re_parent_a_measure_under_a_by_kra_objective(self):
        win, repeat, care = self.started()
        self.generated()
        goal, measure = self.old_cycle_goal()
        frappe.db.set_value("KPI", measure.name, "individual_goal", None)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, lambda: self._save(measure, individual_goal=win.name))
        self.assertFalse(frappe.db.get_value("KPI", measure.name, "individual_goal"))
        self.as_user(self.mgr_user, lambda: self._save(measure, individual_goal=win.name))
        self.assertEqual(frappe.db.get_value("KPI", measure.name, "individual_goal"), win.name)

    def test_alv719_f1_a_brand_new_objective_after_generation_is_still_allowed(self):
        self.started()
        self.generated()
        new = self.goal("Brand new", self.SALES, owner=self.emp_user)
        self.assertTrue(frappe.db.exists("Individual Goal", new.name))
