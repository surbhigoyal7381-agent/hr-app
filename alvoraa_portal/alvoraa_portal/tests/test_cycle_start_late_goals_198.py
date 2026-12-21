"""Slice 198: starting a cycle from the portal (ALV-758), objectives added after a By KRA review was generated
(ALV-759), the manager's status control (ALV-760) and the panel that crashed on evidence (ALV-696).

Synthetic people only, tagged S178 (builders come from test_kra_scoring_178_review.Gen178).
"""

from unittest import mock

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_goals import review_items
from alvoraa_portal import goals_api, hr_api, performance_api
from alvoraa_portal.tests.test_kra_scoring_178 import _user
from alvoraa_portal.tests.test_kra_scoring_178_review import Gen178


class Late198(Gen178):
    def setUp(self):
        super().setUp()
        # Other test files leave live goals behind; Generate must not claim them here.
        self.others = {dt: frappe.get_all(dt, filters={"employee": ["not in", [self.emp, self.mgr, self.other, self.hr]],
                                                       "status": ["!=", "Cancelled"]}, pluck="name")
                       for dt in ("Individual Goal", "KPI")}
        for dt, names in self.others.items():
            if names:
                frappe.db.set_value(dt, {"name": ["in", names]}, "status", "Cancelled", update_modified=False)

    def loose(self, title, kra, owner=None):
        """An objective the portal's way: dates, no cycle."""
        doc = self.goal(title, kra, owner=owner or self.emp_user)
        frappe.db.set_value("Individual Goal", doc.name, "appraisal_cycle", None)
        return doc

    def ready(self, user=None):
        return self.as_user(user or self.hr_user, performance_api.hr_ready_list, self.cycle)

    def cycle_of(self, goal):
        return frappe.db.get_value("Individual Goal", goal.name, "appraisal_cycle")

    def badge(self, goal, user):
        return self.as_user(user, goals_api.get_goal_detail, goal.name)["review_badge"]

    def open_review(self):
        return self.as_user(self.emp_user, performance_api.get_my_review, self.appraisal())

    def ext(self):
        return frappe.get_doc("Alvoraa Appraisal Extension", {"appraisal": self.appraisal()})

    def copied(self, goal):
        return goal.name in review_items.copied_sources(self.ext())

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        for dt, names in self.others.items():
            if names:
                frappe.db.set_value(dt, {"name": ["in", names]}, "status", "Active", update_modified=False)
        super().tearDown()


class TestStartCycle(Gen178):
    def status(self):
        return frappe.db.get_value("Appraisal Cycle", self.cycle, "status")

    def test_alv758_hr_starts_a_new_cycle_once(self):
        frappe.db.set_value("Appraisal Cycle", self.cycle, "status", "Not Started")
        self.as_user(self.hr_user, performance_api.hr_start_cycle, self.cycle)
        self.assertEqual(self.status(), "In Progress")
        with self.assertRaises(frappe.ValidationError) as ctx:
            self.as_user(self.hr_user, performance_api.hr_start_cycle, self.cycle)
        self.assertIn("already In Progress", str(ctx.exception))

    def test_alv758_nobody_else_starts_it(self):
        frappe.db.set_value("Appraisal Cycle", self.cycle, "status", "Not Started")
        for user in (self.hr_b_user, self.sm_user, self.mgr_user, self.emp_user):
            with self.assertRaises(frappe.PermissionError, msg=user):
                self.as_user(user, performance_api.hr_start_cycle, self.cycle)
            self.assertEqual(self.status(), "Not Started", user)


class TestLateObjectives(Late198):
    def test_alv759_objectives_with_no_cycle_are_counted_and_generated(self):
        """The portal never sends a cycle, so before this the list said 0 people and Generate stayed off."""
        a, b = self.loose("Win", self.SALES), self.loose("Care", self.CARE)
        out = self.ready()
        self.assertEqual((out["counts"]["people"], out["counts"]["ready"], out["late_count"]), (1, 1, 0), out)
        made = self.generate(attach_ongoing=1)
        self.assertEqual(len(made["created"]), 1, made)
        self.assertEqual((self.cycle_of(a), self.cycle_of(b)), (self.cycle, self.cycle))

    def generated(self):
        self.loose("Win", self.SALES), self.loose("Care", self.CARE)
        self.assertEqual(len(self.generate(attach_ongoing=1)["created"]), 1)

    def test_alv759_a_late_objective_waits_and_the_screens_say_so(self):
        self.generated()
        late = self.loose("Late", self.SALES)
        for user in (self.emp_user, self.mgr_user, self.hr_user):
            self.assertEqual(self.badge(late, user), {"in_review": 0, "late": "joins"}, user)
        out = self.ready()
        self.assertEqual(out["late"], [{"employee_name": frappe.db.get_value("Employee", self.emp, "employee_name"),
                                        "count": 1, "joins": 1, "own": 0}])
        self.assertEqual((out["counts"]["ready"], out["late_count"]), (0, 1))
        again = self.generate(attach_ongoing=1)
        self.assertEqual((again["created"], again["skipped"]), ([], []), again)
        self.assertEqual(self.cycle_of(late), self.cycle)
        self.assertIsNone(self.badge(late, self.emp_user))
        self.assertEqual(self.ready()["late"], [])

    def test_alv759_it_joins_a_review_the_person_has_already_opened(self):
        self.generated()
        self.open_review()
        late = self.loose("Late", self.SALES)
        self.assertFalse(self.copied(late))
        out = self.generate(attach_ongoing=1)
        self.assertTrue(self.copied(late))
        self.assertIn("Added 1 late item(s) to reviews already opened.", out["message"])

    def test_alv759_one_item_outside_the_reviews_dates_does_not_hold_back_the_rest(self):
        """HR moved the cycle's dates after the review was opened, so an old objective is in the cycle, not the review."""
        self.generated()
        self.open_review()
        ext = self.ext().name
        frappe.db.set_value("Alvoraa Appraisal Extension", ext, "review_window_start", add_days(nowdate(), -10))
        old, late = self.loose("Old", self.SALES), self.loose("Late", self.SALES)
        frappe.db.set_value("Individual Goal", old.name, {"start_date": add_days(nowdate(), -40),
                                                          "end_date": add_days(nowdate(), -20)})
        for _again in range(2):
            out = self.generate(attach_ongoing=1)
            self.assertTrue(self.copied(late))
            self.assertFalse(self.copied(old))
            self.assertIn(f"{old.goal_name}: the dates are outside this person's review.", out["message"])

    def test_alv759_it_stays_out_of_a_review_already_sent(self):
        self.generated()
        self.open_review()
        frappe.db.set_value("Alvoraa Appraisal Extension", self.ext().name, "review_status", "Manager Review")
        late = self.loose("Late", self.SALES)
        self.assertEqual(self.badge(late, self.emp_user), {"in_review": 0, "late": "closed"})
        out = self.ready()
        self.assertEqual((out["late"][0]["joins"], out["late_count"]), (0, 0))
        self.generate(attach_ongoing=1)
        self.assertFalse(self.cycle_of(late))
        self.assertFalse(self.copied(late))

    def test_alv759_a_colleague_and_other_hr_are_not_told(self):
        """That a review exists is for the person, their line and HR in scope (PRIV-10)."""
        self.generated()
        late = self.loose("Late", self.SALES)
        row = frappe.db.get_value("Individual Goal", late.name, ["name", "employee", "appraisal_cycle", "status",
                                                                 "start_date", "end_date", "is_future_plan"], as_dict=True)
        for user, seen in ((self.mgr_user, True), (self.hr_user, True), (self.other_user, False),
                           (self.hr_b_user, False), (self.sm_user, False)):
            self.assertEqual(bool(self.as_user(user, review_items.goal_badges, [row])), seen, user)

    def test_alv759_a_future_plan_and_an_item_weight_cycle_are_left_alone(self):
        self.generated()
        plan = self.loose("Next year", self.SALES)
        frappe.db.set_value("Individual Goal", plan.name, "is_future_plan", 1)
        self.assertIsNone(self.badge(plan, self.emp_user))
        self.assertEqual(self.ready()["late"], [])
        late = self.loose("Late", self.SALES)
        frappe.db.set_value("Appraisal Cycle", self.cycle, "alvoraa_scoring_model", "Item weights")
        self.assertIsNone(self.badge(late, self.emp_user))

    def test_alv759_hr_of_two_companies_takes_only_the_cycles_own_people(self):
        user = _user("s178.hrab", ("HR Manager", "Employee"))
        for company in (self.company_a, self.company_b):
            if not frappe.db.exists("User Permission", {"user": user, "allow": "Company", "for_value": company}):
                frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company,
                                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
        frappe.clear_cache(user=user)
        self.loose("Win", self.SALES), self.loose("Care", self.CARE)
        foreign = self.goal("Company B work", self.SALES, employee=self.hr_b)
        frappe.db.set_value("Individual Goal", foreign.name, "appraisal_cycle", None)
        self.assertEqual(self.ready(user)["counts"]["people"], 1)
        self.assertEqual(len(self.generate(user, attach_ongoing=1)["created"]), 1)
        self.assertFalse(self.cycle_of(foreign))
        self.assertFalse(self.appraisal(self.hr_b))

    def test_alv759_hr_does_not_add_late_work_to_her_own_review(self):
        frappe.db.set_value("Employee", self.hr, "designation", self.designation)
        for title, kra in (("Hr win", self.SALES), ("Hr care", self.CARE)):
            frappe.db.set_value("Individual Goal", self.goal(title, kra, employee=self.hr).name, "appraisal_cycle", None)
        self.assertEqual(len(self.generate(attach_ongoing=1)["created"]), 1)
        late = self.goal("Hr late", self.SALES, employee=self.hr)
        frappe.db.set_value("Individual Goal", late.name, "appraisal_cycle", None)
        out = self.ready()
        self.assertEqual((out["late"][0]["own"], out["late"][0]["joins"], out["late_count"]), (1, 0, 0))
        # rehired: an old record on the same login must not hide that the new one is hers
        with mock.patch.object(performance_api, "_employee_id", return_value="OLD-RECORD"):
            self.assertEqual((self.ready()["late"][0]["own"], self.ready()["late_count"]), (1, 0))
            self.generate(attach_ongoing=1)
        self.assertFalse(self.cycle_of(late))

    def test_alv759_a_restored_objective_and_a_later_measure_are_late_too(self):
        self.generated()
        goal = self.goal("Restored", self.SALES, owner=self.emp_user)
        frappe.db.set_value("Individual Goal", goal.name, "status", "Cancelled")
        self.open_review()
        frappe.db.set_value("Individual Goal", goal.name, "status", "Active")
        held = frappe.get_doc("Individual Goal", {"goal_name": "S178 Win", "employee": self.emp})
        measure = self.measure(held, "Later measure", 10)
        self.assertEqual(self.badge(goal, self.emp_user), {"in_review": 0, "late": "joins"})
        self.assertEqual(self.ready()["late_count"], 2)
        self.generate(attach_ongoing=1)
        self.assertTrue(self.copied(goal))
        self.assertIn(measure.name, review_items.copied_sources(self.ext()))
        self.assertEqual(self.ready()["late"], [])

    def test_alv759_one_persons_problem_does_not_stop_the_others(self):
        frappe.db.set_value("Employee", self.other, "designation", self.designation)
        for title, kra in (("O win", self.SALES), ("O care", self.CARE)):
            frappe.db.set_value("Individual Goal", self.goal(title, kra, employee=self.other).name, "appraisal_cycle", None)
        self.loose("Win", self.SALES), self.loose("Care", self.CARE)
        self.assertEqual(len(self.generate(attach_ongoing=1)["created"]), 2)
        self.open_review()
        self.as_user(self.other_user, performance_api.get_my_review, self.appraisal(self.other))
        late = self.loose("Late", self.SALES)
        bad = self.goal("O late", self.SALES, employee=self.other)
        frappe.db.set_value("Individual Goal", bad.name, "appraisal_cycle", None)
        real = review_items.save_review_record

        def one_fails(ext, *a, **k):
            real(ext, *a, **k)   # written, then it fails: the half-made write must go too
            if ext.employee == self.other:
                frappe.throw("Only current work can be added.")

        with mock.patch.object(review_items, "save_review_record", one_fails):
            out = self.generate(attach_ongoing=1)
        self.assertTrue(self.copied(late))
        others = frappe.db.get_value("Alvoraa Appraisal Extension", {"appraisal": self.appraisal(self.other)}, "name")
        self.assertFalse(frappe.db.exists("Alvoraa Review Item", {"parent": others, "source_name": bad.name}))
        name = frappe.db.get_value("Employee", self.other, "employee_name")
        self.assertIn(f"Late work was not added for {name}: Only current work can be added.", out["message"])
        self.assertEqual(self.ready()["late_count"], 1)   # still listed, so HR can try again


class TestManagerStatus(Late198):
    def test_alv760_the_direct_manager_cancels_and_restores_after_the_review_started(self):
        goal = self.goal("Win", self.SALES, owner=self.emp_user)
        self.goal("Care", self.CARE, owner=self.emp_user)
        self.assertEqual(len(self.generate()["created"]), 1)
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.as_user(self.emp_user, hr_api.update_goal_status, goal.name, "Cancelled")
        self.assertIn("cannot cancel or restore this objective. Ask your manager or HR.", str(ctx.exception))
        self.assertEqual(self.as_user(self.mgr_user, goals_api.get_goal_detail, goal.name)["can_set_status"], 1)
        self.assertTrue(self.as_user(self.mgr_user, hr_api.get_goal_detail, goal.name)["can_edit"])
        for status in ("Cancelled", "Active"):
            self.as_user(self.mgr_user, hr_api.update_goal_status, goal.name, status)
            self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "status"), status)
        notes = frappe.get_all("Comment", pluck="content", filters={"reference_name": goal.name, "comment_type": "Info"})
        self.assertIn("changed the status from Active to Cancelled", notes)
        # the details stay with the creator and HR, and the employee is sent to HR for them
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.mgr_user, goals_api.update_goal, goal.name, target_value=5)
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.as_user(self.emp_user, goals_api.update_goal, goal.name, target_value=5)
        self.assertIn("Ask HR to change it.", str(ctx.exception))
        self.assertNotIn("manager", str(ctx.exception))

    def test_alv760_the_control_shows_only_where_the_server_agrees(self):
        goal = self.goal("Win", self.SALES, owner=self.emp_user)
        self.assertEqual(self.as_user(self.emp_user, goals_api.get_goal_detail, goal.name)["can_set_status"], 0)
        self.assertEqual(self.as_user(self.hr_user, goals_api.get_goal_detail, goal.name)["can_set_status"], 1)
        # the manager's manager may read it, but the server lets only the direct manager set the status
        frappe.db.set_value("Employee", self.mgr, "reports_to", self.other)
        self.assertEqual(self.as_user(self.other_user, goals_api.get_goal_detail, goal.name)["can_set_status"], 0)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.other_user, hr_api.update_goal_status, goal.name, "Cancelled")

    def test_alv696_the_panel_opens_for_an_objective_with_evidence(self):
        goal = self.goal("Win", self.SALES, owner=self.emp_user)
        frappe.get_doc({"doctype": "Goal Evidence", "parent": goal.name, "parenttype": "Individual Goal",
                        "parentfield": "evidence_items", "evidence_type": "Manual Entry", "value": 12,
                        "validation_status": "Pending", "extracted_date": nowdate()}).db_insert()
        out = self.as_user(self.mgr_user, goals_api.get_goal_detail, goal.name)
        self.assertEqual([e["value"] for e in out["evidence"]], [12])
        home = self.as_user(self.mgr_user, hr_api.get_goal_detail, goal.name)["goal"]   # the Home drawer swallowed the error
        self.assertEqual([e["value"] for e in home["evidence"]], [12])
