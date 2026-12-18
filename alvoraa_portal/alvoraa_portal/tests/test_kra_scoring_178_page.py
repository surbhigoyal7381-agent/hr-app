"""Slice 178 part 2, round 2 (ALV-669): the Goals page by area. Tests of `goals_api.get_goals_by_area`.

Every test names the prototype row it holds (PT-1 to PT-10) so a bad merge that drops the page fails here.
"""

import json

import frappe

from alvoraa_portal import goals_api
from alvoraa_portal.tests.test_kra_scoring_178 import Base178


class TestGoalsByArea(Base178):
    def page(self, user=None):
        frappe.set_user(user or self.emp_user)
        try:
            return goals_api.get_goals_by_area()
        finally:
            frappe.set_user("Administrator")

    def test_pt1_areas_carry_title_weight_and_the_one_rule_figure(self):
        win, repeat, care = self.worked_example()
        self.approved(self.accounts, 8)
        self.approved(self.demos, 30)
        r = self.page()
        by = {a["kra"]: a for a in r["areas"]}
        self.assertEqual(by[self.SALES]["weightage"], 40)
        self.assertEqual(by[self.SALES]["title"], self.SALES)
        self.assertEqual(by[self.CARE]["state"], "ok")
        self.assertEqual(by[self.CARE]["pct"], 0)   # approved nothing, nothing waiting: counts 0, not hidden

    def test_pt4_a_waiting_reading_leaves_no_pct_on_the_area_the_objective_or_the_measure_chip(self):
        win, repeat, care = self.worked_example()
        self.log(self.accounts, 8)
        r = self.page()
        area = {a["kra"]: a for a in r["areas"]}[self.SALES]
        obj = {o["name"]: o for o in r["objectives"]}[win.name]
        self.assertEqual(area["state"], "waiting")
        self.assertNotIn("pct", area)
        self.assertEqual(obj["state"], "waiting")
        self.assertNotIn("pct", obj)
        m = {m["name"]: m for m in obj["measures"]}[self.accounts.name]
        self.assertTrue(m["waiting"])
        self.assertEqual(m["waiting_value"], 8)
        self.assertEqual(r["manager_name"], frappe.db.get_value("Employee", self.mgr, "employee_name"))

    def test_pt5_no_readings_is_not_waiting(self):
        win, *_ = self.worked_example()
        obj = {o["name"]: o for o in self.page()["objectives"]}[win.name]
        self.assertEqual(obj["measures_updated"], 0)
        self.assertEqual(obj["measures_total"], 2)
        self.assertFalse(any(m["waiting"] for m in obj["measures"]))

    def test_pt6_a_rejected_reading_is_flagged_on_its_measure(self):
        win, *_ = self.worked_example()
        row = self.log(self.accounts, 8)
        self.decide(self.accounts, row, "Rejected")
        m = {m["name"]: m for m in {o["name"]: o for o in self.page()["objectives"]}[win.name]["measures"]}[self.accounts.name]
        self.assertTrue(m["rejected"])
        self.assertFalse(m["waiting"])

    def test_pt3_an_approved_measure_names_who_approved_it_and_what_was_counted(self):
        win, *_ = self.worked_example()
        self.approved(self.accounts, 8)
        m = {m["name"]: m for m in {o["name"]: o for o in self.page()["objectives"]}[win.name]["measures"]}[self.accounts.name]
        self.assertEqual((m["actual"], m["target"], m["pct"]), (8, 10, 80))
        self.assertTrue(m["approved_by"])

    def test_pt10_a_goal_under_no_area_is_listed_with_why_it_counts_nowhere(self):
        loose = self.goal("Learn billing", None)
        obj = {o["name"]: o for o in self.page()["objectives"]}[loose.name]
        self.assertIsNone(obj["kra"])
        self.assertEqual(obj["why"], "no_area")
        self.assertFalse(obj["counts"])

    def test_sec_the_page_is_the_callers_own_and_carries_no_overall_score(self):
        self.worked_example()
        self.approved(self.accounts, 8)
        blob = json.dumps(self.page(), default=str)
        for banned in ("total_pct", "total_rating", "adds", "goal_score"):
            self.assertNotIn(banned, blob)
        # the endpoint has no employee argument: a manager gets his own page, never his report's
        mine = self.page(self.mgr_user)
        self.assertNotIn(self.accounts.name, json.dumps(mine, default=str))

    def test_an_old_cycle_has_no_page(self):
        from alvoraa_portal.tests.test_kra_scoring_178 import make_cycle

        frappe.db.set_value("Appraisal Cycle", self.cycle, "status", "Completed")
        old = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        self.assertEqual(self.page(self.other_user), {"by_kra": 0})


class TestApprovalCardSum(Base178):
    def test_pt15_the_why_line_is_the_written_sum_that_ends_in_the_after_figure(self):
        from alvoraa_goals import kra_scoring

        win, *_ = self.worked_example()
        row = self.log(self.accounts, 8)
        card = kra_scoring.card_figures([{"name": row, "document": self.accounts.name}])[row]
        self.assertEqual((card["before_pct"], card["after_pct"]), (0, 40))
        self.assertIn("S178 New accounts signed 8 of 10 = 80%", card["why"])
        self.assertIn("S178 Demos done no approved reading, counts 0%", card["why"])
        self.assertTrue(card["why"].endswith("(80 + 0) / 2 = 40."))
