"""Slice 178 part 2: the approval card, the ready list, generating, and the review (US-10 to US-13).

Synthetic people only, tagged S178. Builders come from test_kra_scoring_178.Base178.
"""

import json

import frappe
from frappe.utils import flt

from alvoraa_goals import kra_scoring, review_items
from alvoraa_portal import inbox_api, performance_api
from alvoraa_portal.tests.test_kra_scoring_178 import Base178, _template, make_cycle
from alvoraa_portal.tests.test_kra_scoring_178_access import LogMixin


def _all_keys(value):
    if isinstance(value, dict):
        out = set(value)
        for v in value.values():
            out |= _all_keys(v)
        return out
    if isinstance(value, (list, tuple)):
        out = set()
        for v in value:
            out |= _all_keys(v)
        return out
    return set()


class Gen178(Base178, LogMixin):
    def setUp(self):
        super().setUp()
        # Other test files leave live goals behind. Since ALV-759 the ready list counts work with no cycle yet, so
        # they are set aside for this test and put back as they were.
        self.others = {dt: frappe.get_all(dt, fields=["name", "status"], filters={
            "employee": ["not in", [self.emp, self.mgr, self.other, self.hr]], "status": ["!=", "Cancelled"]})
            for dt in ("Individual Goal", "KPI")}
        for dt, rows in self.others.items():
            if rows:
                frappe.db.set_value(dt, {"name": ["in", [r.name for r in rows]]}, "status", "Cancelled", update_modified=False)

    def tearDown(self):
        frappe.set_user("Administrator")
        for dt, rows in self.others.items():
            for r in rows:
                frappe.db.set_value(dt, r.name, "status", r.status, update_modified=False)
        # Generate may claim other modules' live goals (attach_ongoing); never leave them tagged to a cycle
        # this file deletes and remakes under the same name (review finding M1).
        for dt in ("Individual Goal", "KPI"):
            frappe.db.sql(f"update `tab{dt}` set appraisal_cycle = NULL where appraisal_cycle like 'S178 %%'")
        for name in frappe.get_all("Appraisal", filters={"appraisal_cycle": ["like", "S178 %"]}, pluck="name"):
            # The copies go too: the next review made may get this one's number and would find them.
            for ext in frappe.get_all("Alvoraa Appraisal Extension", filters={"appraisal": name}, pluck="name"):
                frappe.db.delete("Alvoraa Review Item", {"parent": ext, "parenttype": "Alvoraa Appraisal Extension"})
            frappe.db.delete("Alvoraa Appraisal Extension", {"appraisal": name})
            frappe.delete_doc("Appraisal", name, force=True, ignore_permissions=True)
        frappe.db.commit()
        super().tearDown()

    def as_user(self, user, fn, *a, **k):
        frappe.set_user(user)
        try:
            return fn(*a, **k)
        finally:
            frappe.set_user("Administrator")

    def ready_example(self):
        """Asha has an objective under each area and is ready."""
        win, repeat, care = self.worked_example()
        return win, repeat, care

    def generate(self, user=None, **kw):
        kw.setdefault("attach_ongoing", 0)   # only the S178 people's own work; never claim other modules' goals
        return self.as_user(user or self.hr_user, performance_api.hr_generate_appraisals, self.cycle, **kw)

    def appraisal(self, employee=None):
        return frappe.db.get_value("Appraisal", {"employee": employee or self.emp, "appraisal_cycle": self.cycle,
                                                 "docstatus": ["!=", 2]}, "name")


class TestReadyList(Gen178):
    def test_ac66_ac69_the_ready_list_names_causes_and_carries_no_figure(self):
        self.ready_example()
        only_sales = self.goal("Only sales", self.SALES, employee=self.mgr)
        self.measure(only_sales, "Region", 10)
        out = self.as_user(self.hr_user, performance_api.hr_ready_list, self.cycle)
        self.assertEqual(out["by_kra"], 1)
        self.assertEqual(out["counts"]["people"], 2)
        self.assertEqual(out["counts"]["ready"], 1)
        self.assertEqual(out["counts"]["need"], 1)
        kinds = [(r["kind"], r.get("employee"), r.get("kra")) for r in out["fix_first"]]
        self.assertIn(("empty_area", self.mgr, self.CARE), kinds)
        for key in _all_keys(out):
            self.assertFalse(key.endswith("_pct") or key in ("score", "rating") or key.endswith("_score"), key)

    def test_ac69_a_waiting_reading_is_a_decision_row_per_manager_and_a_reading_blocks_nothing_else(self):
        self.ready_example()
        self.log(self.accounts, 8)
        out = self.as_user(self.hr_user, performance_api.hr_ready_list, self.cycle)
        rows = [r for r in out["decision"] if r["kind"] == "waiting"]
        self.assertEqual([(r["manager"], r["count"], r["people"]) for r in rows], [(self.mgr, 1, [self.emp])])
        self.assertEqual(out["counts"]["ready"], 0)

    def test_m4_generate_anyway_lists_only_people_the_server_would_generate(self):
        """The Generate N count came from these lists, and it counted people with a cause to fix first."""
        self.ready_example()
        self.log(self.accounts, 8)                       # Asha: a reading waiting, nothing to fix first
        only_sales = self.goal("Only sales", self.SALES, employee=self.mgr)
        region = self.measure(only_sales, "Region", 10)
        self.log(region, 3, as_user=self.mgr_user)       # Rohit: a reading waiting, and an area with no objective
        out = self.as_user(self.hr_user, performance_api.hr_ready_list, self.cycle)
        rows = {r["manager"]: r for r in out["decision"] if r["kind"] == "waiting"}
        self.assertEqual(rows[self.mgr]["anyway_people"], [self.emp])
        self.assertEqual(rows[""]["people"], [self.mgr])
        self.assertEqual(rows[""]["anyway_people"], [])

    def test_ac69_scope_hr_of_another_company_a_system_manager_alone_and_an_old_cycle(self):
        self.ready_example()
        out = self.as_user(self.hr_b_user, performance_api.hr_ready_list, self.cycle)
        self.assertEqual(out["counts"]["people"], 0)
        self.log_start()
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.sm_user, performance_api.hr_ready_list, self.cycle)
        self.assertEqual(len(self.log_lines("178-SEC-7")), 1)
        old = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        self.assertEqual(self.as_user(self.hr_user, performance_api.hr_ready_list, old), {"cycle": old, "by_kra": 0, "kra_on": int(kra_scoring.new_cycles_on())})

    def test_ac68_the_ready_list_costs_the_same_queries_for_one_person_and_for_six(self):
        self.ready_example()

        def count():
            before = int(frappe.db.sql("show session status like 'Questions'")[0][1])
            self.as_user(self.hr_user, performance_api.hr_ready_list, self.cycle)
            return int(frappe.db.sql("show session status like 'Questions'")[0][1]) - before

        one = min(count() for _ in range(3))
        for i in range(5):
            e = frappe.get_doc({"doctype": "Employee", "first_name": f"S178Bulk{i}", "last_name": "S178", "gender": "Male",
                                "date_of_birth": "1990-01-01", "date_of_joining": "2025-01-01",
                                "company": self.company_a, "status": "Active",
                                "designation": self.designation}).insert(ignore_permissions=True)
            self._made.append(("Employee", e.name))
            self.goal(f"Bulk {i}", self.SALES, employee=e.name)
        six = min(count() for _ in range(3))
        self.assertLessEqual(six - one, 2, f"{one} queries for one person, {six} for six")
        self.assertLessEqual(six, 40)


class TestGenerate(Gen178):
    def test_ac67_ac72_generate_creates_only_the_ready_and_freezes_one_row_per_area(self):
        self.ready_example()
        self.approved(self.accounts, 8)
        self.approved(self.demos, 30)
        self.approved(self.complaints, 2)
        self.approved(self.callbacks, 70)
        bad = self.goal("Only sales", self.SALES, employee=self.mgr)
        self.measure(bad, "Region", 10)
        out = self.generate()
        self.assertEqual(len(out["created"]), 1)
        self.assertEqual([s["employee"] for s in out["skipped"]], [frappe.db.get_value("Employee", self.mgr, "employee_name")])
        self.assertFalse(self.appraisal(self.mgr))
        ap = frappe.get_doc("Appraisal", self.appraisal())
        self.assertEqual(ap.rate_goals_manually, 1)
        rows = {r.kra: r for r in ap.goals}
        self.assertEqual({k: v.per_weightage for k, v in rows.items()}, {self.SALES: 40, self.CARE: 60})
        self.assertEqual(flt(ap.total_score), 3.875)
        # editing the template afterwards changes nothing on the appraisal
        _template("S178 Sales Executive", [(self.SALES, 50), (self.CARE, 50)])
        frappe.db.commit()
        try:
            again = frappe.get_doc("Appraisal", ap.name)
            self.assertEqual({r.kra: r.per_weightage for r in again.goals}, {self.SALES: 40, self.CARE: 60})
        finally:
            _template("S178 Sales Executive", [(self.SALES, 40), (self.CARE, 60)])
            frappe.db.commit()

    def test_ac70_ac71_generate_anyway_needs_the_name_leaves_one_comment_and_refuses_the_line_and_the_person(self):
        self.ready_example()
        self.log(self.accounts, 8)   # waiting
        out = self.generate()
        self.assertEqual(out["created"], [])
        self.assertFalse(self.appraisal())
        self.log_start()
        for user in (self.mgr_user, self.emp_user):   # in the line / the person themselves
            with self.assertRaises(frappe.PermissionError):
                self.generate(user, anyway=json.dumps([self.emp]))
        # a name outside the people HR looks after
        with self.assertRaises(frappe.PermissionError):
            self.generate(self.hr_user, anyway=json.dumps(["HR-EMP-99999"]))
        out = self.generate(anyway=json.dumps([self.emp]))
        self.assertEqual(len(out["created"]), 1)
        comments = frappe.get_all("Comment", filters={"reference_doctype": "Appraisal", "reference_name": self.appraisal(),
                                                      "comment_type": "Comment"}, pluck="content")
        self.assertEqual(len(comments), 1)
        self.assertIn("1 readings left waiting", comments[0])
        for figure in ("40%", "77.5", "88.75"):
            self.assertNotIn(figure, comments[0].replace("S178", ""))

    def test_a_fix_first_person_cannot_be_forced_in_with_generate_anyway(self):
        only = self.goal("Only sales", self.SALES)
        self.measure(only, "Region", 10)
        out = self.generate(anyway=json.dumps([self.emp]))
        self.assertEqual(out["created"], [])
        self.assertTrue(out["skipped"][0]["held"])

    def test_ac73_an_old_cycle_generates_as_before_but_only_for_the_callers_people(self):
        old = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        g = self.goal("Old", self.SALES, cycle=old)
        kpi = frappe.get_doc({"doctype": "KPI", "kpi_name": "S178 old kpi", "employee": self.emp, "target_value": 5,
                              "appraisal_cycle": old, "weightage": 100}).insert(ignore_permissions=True)
        self._made.append(("KPI", kpi.name))
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.sm_user, performance_api.hr_generate_appraisals, old, attach_ongoing=0)
        with self.assertRaises(frappe.ValidationError):
            self.as_user(self.hr_b_user, performance_api.hr_generate_appraisals, old, attach_ongoing=0)
        for name in frappe.get_all("Appraisal", filters={"appraisal_cycle": old}, pluck="name"):
            frappe.delete_doc("Appraisal", name, force=True, ignore_permissions=True)

    def test_m3_the_attach_step_of_generate_follows_the_hr_scope_not_every_company(self):
        """A System Manager who is also HR for Company B only must not pull Company A's work into the cycle."""
        from alvoraa_portal.tests.test_portal_security_010 import _employee, _user

        user = _user("s178.m3", ("System Manager", "HR Manager"))
        _employee("S178M3", company=self.company_b, user=user)
        if not frappe.db.exists("User Permission", {"user": user, "allow": "Company", "for_value": self.company_b}):
            frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company",
                            "for_value": self.company_b}).insert(ignore_permissions=True)
        frappe.db.commit()
        goal = self.goal("Company A work", self.SALES)
        frappe.db.set_value("Individual Goal", goal.name, "appraisal_cycle", None)   # live, in no cycle: claimable
        out = self.as_user(user, performance_api.attach_ongoing_to_cycle, self.cycle)
        self.assertNotIn(goal.goal_name, out["goals"])
        self.assertFalse(frappe.db.get_value("Individual Goal", goal.name, "appraisal_cycle"))
        # HR of Company A still gets their own people attached
        out = self.as_user(self.hr_user, performance_api.attach_ongoing_to_cycle, self.cycle, employee=self.emp)
        self.assertIn(goal.goal_name, out["goals"])
        self.assertEqual([g for g in out["goals"] if not g.startswith("S178")], [], "only this test's own person is attached")

    def test_ops_18_the_generate_checks_read_the_same_number_of_times_for_one_and_for_many(self):
        self.ready_example()
        def count(people):
            before = int(frappe.db.sql("show session status like 'Questions'")[0][1])
            kra_scoring.generation_report(self.cycle, people)
            return int(frappe.db.sql("show session status like 'Questions'")[0][1]) - before

        more = []
        for i in range(4):
            e = frappe.get_doc({"doctype": "Employee", "first_name": f"S178Gen{i}", "last_name": "S178", "gender": "Male",
                                "date_of_birth": "1990-01-01", "date_of_joining": "2025-01-01",
                                "company": self.company_a, "status": "Active",
                                "designation": self.designation}).insert(ignore_permissions=True)
            self._made.append(("Employee", e.name))
            more.append(e.name)
        one = min(count([self.emp]) for _ in range(3))
        five = min(count([self.emp] + more) for _ in range(3))
        self.assertLessEqual(five - one, 1, f"{one} for one person, {five} for five")


class TestReview(Gen178):
    def released(self, status="Employee Final Review"):
        ext = performance_api._get_or_create_extension(self.appraisal())
        frappe.db.set_value("Alvoraa Appraisal Extension", ext.name, "review_status", status)
        frappe.db.commit()
        return ext.name

    def made_review(self):
        self.ready_example()
        for k, v in ((self.accounts, 8), (self.demos, 30), (self.complaints, 2), (self.callbacks, 70)):
            self.approved(k, v)
        self.generate()
        ext = performance_api._get_or_create_extension(self.appraisal())
        review_items.open_review(ext)
        frappe.db.commit()
        return ext

    def test_ac76_to_ac79_the_goal_score_is_a_separate_call_after_release_and_equals_the_stored_score(self):
        self.made_review()
        ap = self.appraisal()
        out = self.as_user(self.emp_user, performance_api.get_goal_score, ap)
        self.assertEqual(out["released"], 0)
        self.assertNotIn("total_pct", out)
        self.released()
        out = self.as_user(self.emp_user, performance_api.get_goal_score, ap)
        self.assertEqual(out["total_pct"], 77.5)
        self.assertEqual(out["total_rating"], 3.88)
        by = {a["kra"]: a for a in out["areas"]}
        self.assertEqual((by[self.SALES]["pct"], by[self.SALES]["adds"]), (88.75, 35.5))
        self.assertEqual((by[self.CARE]["pct"], by[self.CARE]["adds"]), (70, 42))
        self.assertEqual(out["sentence"], "40% x 88.75 + 60% x 70 = 35.5 + 42 = 77.5%. 77.5% of 5 is 3.88.")
        self.assertIn("(77.5 + 100) / 2 = 88.75", by[self.SALES]["line"])
        self.assertEqual(flt(frappe.db.get_value("Appraisal", ap, "total_score")), 3.875)

    def test_the_score_is_in_no_other_answer_ac_92_ac_99(self):
        self.made_review()
        ap = self.appraisal()
        self.released()
        for fn, args in ((performance_api.get_my_review, (ap,)),):
            blob = json.dumps(self.as_user(self.emp_user, fn, *args), default=str)
            self.assertNotIn("3.875", blob)
            self.assertNotIn("77.5", blob)
            self.assertNotIn("total_rating", blob)

    def test_ac84_the_review_says_whether_kra_scoring_is_switched_on_for_this_tenant(self):
        """The 'started before KRA scoring' label is only true on a tenant that has switched KRA scoring on."""
        self.made_review()
        ap = self.appraisal()
        frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
        old = frappe.conf.get(kra_scoring.SWITCH_KEY)
        try:
            for value, expected in (("1", 1), (1, 1), (None, 0), ("0", 0), ("true", 0), ("", 0)):
                if value is None:
                    frappe.conf.pop(kra_scoring.SWITCH_KEY, None)
                else:
                    frappe.conf[kra_scoring.SWITCH_KEY] = value
                out = self.as_user(self.emp_user, performance_api.get_my_review, ap)
                self.assertEqual((out["by_kra"], out["kra_on"]), (0, expected), repr(value))
        finally:
            if old is None:
                frappe.conf.pop(kra_scoring.SWITCH_KEY, None)
            else:
                frappe.conf[kra_scoring.SWITCH_KEY] = old

    def test_n6_the_managers_and_hrs_review_says_by_kra_and_whether_the_switch_is_on(self):
        """Re-review N6: get_manager_review had no by_kra, so the screen took the old-cycle path in a By KRA cycle."""
        self.made_review()
        ap = self.appraisal()
        self.released("HR Review")
        old = frappe.conf.get(kra_scoring.SWITCH_KEY)
        frappe.conf[kra_scoring.SWITCH_KEY] = "1"
        try:
            for user, view in ((self.mgr_user, "manager"), (self.hr_user, "hr")):
                out = self.as_user(user, performance_api.get_manager_review, ap, view)
                self.assertEqual((out["by_kra"], out["kra_on"]), (1, 1), view)
            frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
            out = self.as_user(self.mgr_user, performance_api.get_manager_review, ap, "manager")
            self.assertEqual((out["by_kra"], out["kra_on"]), (0, 1))
        finally:
            if old is None:
                frappe.conf.pop(kra_scoring.SWITCH_KEY, None)
            else:
                frappe.conf[kra_scoring.SWITCH_KEY] = old

    # ── Her rule, 17 Dec 2026: in a By KRA cycle the employee does not add, remove or retarget her review items ──

    def _rows(self, ext_name):
        ext = frappe.get_doc("Alvoraa Appraisal Extension", ext_name)
        return [r for r in ext.review_items if r.item_type == "Objective"], ext

    def test_by_kra_the_employee_cannot_remove_deselect_delete_or_add_review_items(self):
        self.made_review()
        ap = self.appraisal()
        ext_name = self.released("Employee Review")
        rows, ext = self._rows(ext_name)
        live = lambda: len([r for r in frappe.get_doc("Alvoraa Appraisal Extension", ext_name).review_items if not r.removed])
        before = live()
        calls = (
            (performance_api.remove_review_item, (ap, rows[0].name), {"acknowledge": 1}),
            (performance_api.delete_review_item, (ap, rows[0].name), {"acknowledge": 1}),
            (performance_api.set_review_selection, (ap,), {"selected_goals_json": "[]", "selected_kpis_json": "[]",
                                                             "acknowledge_removal": 1}),
            # an objective of hers from another cycle, or from none
            (performance_api.set_review_selection, (ap,), {"selected_goals_json": json.dumps([r.source_name for r in rows] + ["NOT-IN-CYCLE"]),
                                                             "acknowledge_removal": 1}),
        )
        for fn, args, kwargs in calls:
            with self.assertRaises(frappe.PermissionError, msg=fn.__name__) as ctx:
                self.as_user(self.emp_user, fn, *args, **kwargs)
            self.assertIn("scored by Key Result Area", str(ctx.exception), fn.__name__)   # refused for this reason, not another
        self.assertEqual(live(), before)

    def test_by_kra_the_manager_with_a_reason_and_hr_can_still_remove(self):
        self.made_review()
        ap = self.appraisal()
        ext_name = self.released("Manager Review")
        rows, ext = self._rows(ext_name)
        self.as_user(self.mgr_user, performance_api.remove_review_item, ap, rows[0].name, "Not part of this review", 1)
        self.assertEqual(frappe.db.get_value("Alvoraa Review Item", rows[0].name, "removed"), 1)
        ext_name = self.released("HR Review")
        self.as_user(self.hr_user, performance_api.remove_review_item, ap, rows[1].name, "Duplicate of another", 1)
        removed = frappe.db.get_value("Alvoraa Review Item", rows[1].name, "removed")
        self.assertIn(removed, (1, None))   # kept as Removed, or discarded under the review's setting
        self.assertNotIn(rows[1].name, [r.name for r in frappe.get_doc("Alvoraa Appraisal Extension", ext_name).review_items
                                        if not r.removed])

    def test_by_kra_the_employee_cannot_change_a_target_or_period_but_can_still_rename(self):
        self.made_review()
        ap = self.appraisal()
        ext_name = self.released("Employee Review")
        rows, ext = self._rows(ext_name)
        item = rows[0].name
        shown = frappe.db.get_value("Alvoraa Review Item", item, ["target_value", "title"], as_dict=True)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, performance_api.save_review_item_definition, ap, item, target_value=shown.target_value / 2)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, performance_api.save_review_item_definition, ap, item, period_end="2027-01-01")
        self.assertEqual(frappe.db.get_value("Alvoraa Review Item", item, "target_value"), shown.target_value)
        # the edit form always sends the target; the same one is not a change
        out = self.as_user(self.emp_user, performance_api.save_review_item_definition, ap, item,
                           title="Renamed", target_value=shown.target_value)
        self.assertEqual(out["changed"], ["title"])

    def test_old_cycle_the_employee_still_adds_removes_and_changes_a_target(self):
        self.made_review()
        ap = self.appraisal()
        frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
        ext_name = self.released("Employee Review")
        rows, ext = self._rows(ext_name)
        item = rows[0]
        out = self.as_user(self.emp_user, performance_api.save_review_item_definition, ap, item.name,
                           target_value=item.target_value + 1)
        self.assertIn("target_value", out["changed"])
        keep = [r.source_name for r in rows[1:]]
        out = self.as_user(self.emp_user, performance_api.set_review_selection, ap,
                           selected_goals_json=json.dumps(keep), acknowledge_removal=1)
        self.assertEqual(out["removed"], 1)
        out = self.as_user(self.emp_user, performance_api.set_review_selection, ap,
                           selected_goals_json=json.dumps(keep + [item.source_name]))
        self.assertEqual(out["added"] >= 1, True)

    def test_n10_by_kra_the_managers_target_survives_an_employee_rename_and_is_written_back(self):
        """After a send-back the employee renames the item; that must not lose the manager's agreed target."""
        self.made_review()
        ext_name = self.released("Employee Review")
        rows, ext = self._rows(ext_name)
        item = rows[0]
        live_before = frappe.db.get_value("Individual Goal", item.source_name, "target_value")

        ext = frappe.get_doc("Alvoraa Appraisal Extension", ext_name)
        row = [r for r in ext.review_items if r.name == item.name][0]
        for user, values in ((self.mgr_user, {"target_value": live_before / 2}), (self.emp_user, {"title": "Renamed by her"})):
            frappe.set_user(user)
            try:
                review_items.change_definition(ext, row, values, as_employee=user == self.emp_user)
            finally:
                frappe.set_user("Administrator")
        self.assertEqual(row.definition_changed_by, self.emp_user)   # her rename is the last change
        review_items.write_back(ext)
        self.assertEqual(frappe.db.get_value("Individual Goal", item.source_name, "target_value"), live_before / 2)

    def test_who_may_open_the_goal_score(self):
        self.made_review()
        ap = self.appraisal()
        self.released("HR Review")
        self.log_start()
        for user in (self.emp_user, self.mgr_user, self.hr_user):
            self.assertEqual(self.as_user(user, performance_api.get_goal_score, ap)["total_pct"], 77.5, user)
        for user in (self.other_user, self.hr_b_user):
            with self.assertRaises(frappe.PermissionError, msg=user):
                self.as_user(user, performance_api.get_goal_score, ap)
        with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):   # no Employee record at all
            self.as_user(self.sm_user, performance_api.get_goal_score, ap)
        self.assertEqual(len(self.log_lines("178-SEC-9")) + len(self.log_lines("SEC-13")), 2)

    def test_m1_a_suspended_manager_whose_login_still_works_cannot_open_the_goal_score(self):
        self.made_review()
        ap = self.appraisal()
        self.released("HR Review")
        self.assertEqual(self.as_user(self.mgr_user, performance_api.get_goal_score, ap)["total_pct"], 77.5)
        frappe.db.set_value("Employee", self.mgr, "status", "Suspended")
        try:
            with self.assertRaises(frappe.PermissionError):
                self.as_user(self.mgr_user, performance_api.get_goal_score, ap)
        finally:
            frappe.db.set_value("Employee", self.mgr, "status", "Active")

    def test_ac85_the_stored_score_follows_an_approval_until_the_review_is_frozen(self):
        ext = self.made_review()
        ap = self.appraisal()
        self.assertEqual(flt(frappe.db.get_value("Appraisal", ap, "total_score")), 3.875)
        # Rohit takes back his approval of "Demos done": Win 10 new accounts falls to (80 + 0) / 2 = 40,
        # Sales to (40 + 100) / 2 = 70, and the score to 40% x 70 + 60% x 70 = 70% = 3.5.
        demos_row = frappe.get_all("KPI Progress Log", filters={"parent": self.demos.name}, pluck="name")[0]
        self.decide(self.demos, demos_row, "Rejected")
        self.assertEqual(flt(frappe.db.get_value("Appraisal", ap, "total_score")), 3.5)
        # Past the freeze point nothing in the review moves.
        frappe.db.set_value("Alvoraa Appraisal Extension", ext.name, "frozen", 1)
        accounts_row = frappe.get_all("KPI Progress Log", filters={"parent": self.accounts.name}, pluck="name")[0]
        self.decide(self.accounts, accounts_row, "Rejected")
        self.assertEqual(flt(frappe.db.get_value("Appraisal", ap, "total_score")), 3.5)

    def test_ac80_the_manager_cannot_rate_a_measure_and_suggest_ratings_gives_nothing(self):
        ext = self.made_review()
        ap = self.appraisal()
        frappe.db.set_value("Alvoraa Appraisal Extension", ext.name, "review_status", "Manager Review")
        frappe.db.commit()
        row = frappe.get_all("Alvoraa Review Item", filters={"parent": ext.name, "item_type": "KPI"}, pluck="name")[0]
        self.log_start()
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.mgr_user, performance_api.save_review_item_rating, ap, row, 4)
        self.assertEqual(len(self.log_lines("178-SEC-6")), 1)
        self.assertEqual(self.as_user(self.mgr_user, performance_api.suggest_ratings, self.emp, self.cycle), [])

    def test_ac89_the_cycle_board_reads_the_frozen_rows(self):
        self.made_review()
        out = self.as_user(self.hr_user, performance_api.hr_cycle_summary, self.cycle)
        self.assertEqual(out["scored_by"], "By KRA")
        row = [r for r in out["rows"] if r["employee"] == self.emp][0]
        self.assertEqual(row["total_weightage"], 100)
        self.assertTrue(row["weightage_ok"])
        self.assertNotIn("rated", row)


class TestTheCard(Gen178):
    def test_ac60_ac61_ac62_the_card_shows_before_and_after_and_the_approval_lands_on_after(self):
        win, *_ = self.worked_example()
        row = self.log(self.accounts, 8)
        out = self.as_user(self.mgr_user, inbox_api.get_inbox)
        part = [p for p in out["parts"] if p["key"] == "goal_updates"][0]
        card = [r for r in part["rows"] if r["name"] == row][0]
        self.assertEqual((card["before_pct"], card["after_pct"]), (0, 40))
        self.assertEqual(card["objective"], f"S178 Win 10 new accounts")
        self.decide(self.accounts, row)
        self.assertEqual(self.stored(win), card["after_pct"])
        # only the objective's own two figures
        self.assertFalse({"total_pct", "total_rating", "adds", "area_pct"} & set(card))

    def test_m2_an_absolute_reading_on_the_same_date_as_an_approved_one_shows_the_figure_it_will_make(self):
        win = self.goal("Win accounts", self.SALES)
        accounts = self.measure(win, "Share", 10)
        frappe.db.set_value("KPI", accounts.name, "progress_mode", "Absolute")
        self.approved(accounts, 4)
        self.assertEqual(self.stored(win), 40)
        row = self.log(accounts, 6)   # logged the same day: the latest reading wins once approved
        out = self.as_user(self.mgr_user, inbox_api.get_inbox)
        part = [p for p in out["parts"] if p["key"] == "goal_updates"][0]
        card = [r for r in part["rows"] if r["name"] == row][0]
        self.assertEqual((card["before_pct"], card["after_pct"]), (40, 60))
        self.decide(accounts, row)
        self.assertEqual(self.stored(win), card["after_pct"])

    def test_ac62_a_reading_outside_the_callers_line_is_absent(self):
        self.worked_example()
        row = self.log(self.accounts, 8)
        for user in (self.other_user, self.hr_b_user):
            out = self.as_user(user, inbox_api.get_inbox)
            part = [p for p in out["parts"] if p["key"] == "goal_updates"]
            names = [r["name"] for p in part for r in p.get("rows", [])]
            self.assertNotIn(row, names, user)

    def test_ac60_a_second_pending_reading_shows_its_own_change_only(self):
        win, *_ = self.worked_example()
        first = self.log(self.accounts, 8)
        second = self.log(self.demos, 30)
        out = self.as_user(self.mgr_user, inbox_api.get_inbox)
        rows = {r["name"]: r for p in out["parts"] if p["key"] == "goal_updates" for r in p["rows"]}
        self.assertEqual((rows[first]["before_pct"], rows[first]["after_pct"]), (0, 40))
        self.assertEqual((rows[second]["before_pct"], rows[second]["after_pct"]), (0, 37.5))

    def test_an_old_cycle_reading_has_no_card_figures(self):
        old = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        goal = self.goal("Old", self.SALES, cycle=old)
        kpi = self.measure(goal, "Old measure", 10)
        row = self.log(kpi, 5)
        out = self.as_user(self.mgr_user, inbox_api.get_inbox)
        rows = {r["name"]: r for p in out["parts"] if p["key"] == "goal_updates" for r in p["rows"]}
        self.assertIsNone(rows[row]["before_pct"])   # the row filter fills a missing key with None


class TestRoleChange(Gen178):
    """Surbhi, 16 Dec 2026: the ready list says who moved role inside the cycle, from the work history."""

    NEW_ROLE = "S178 Store Manager"

    def setUp(self):
        super().setUp()
        from alvoraa_portal.tests.test_kra_scoring_178 import _designation, _kra

        self.ready_example()
        self.goal("Window display", _kra("S178 Retail"), employee=self.emp)   # under an area the role does not have
        _designation(self.NEW_ROLE, self.template)
        self.addCleanup(self.reset_role)
        self.addCleanup(lambda: frappe.db.exists("Designation", self.NEW_ROLE) and frappe.delete_doc(
            "Designation", self.NEW_ROLE, force=True, ignore_permissions=True))

    def reset_role(self):
        frappe.db.rollback()
        frappe.db.delete("Employee Internal Work History", {"parent": self.emp})
        frappe.db.set_value("Employee", self.emp, "designation", self.designation)
        frappe.db.commit()

    def history(self, designation, days_ago):
        frappe.get_doc({"doctype": "Employee Internal Work History", "parenttype": "Employee", "parent": self.emp,
                        "parentfield": "internal_work_history", "designation": designation,
                        "from_date": frappe.utils.add_days(frappe.utils.nowdate(), -days_ago)}).insert(ignore_permissions=True)

    def off_role_row(self):
        out = self.as_user(self.hr_user, performance_api.hr_ready_list, self.cycle)
        return [r for r in out["decision"] if r["kind"] == "off_role" and r["employee"] == self.emp][0]

    def test_a_move_inside_the_cycle_names_the_old_and_the_new_role(self):
        self.history(self.designation, 400)
        self.history(self.NEW_ROLE, 10)
        frappe.db.set_value("Employee", self.emp, "designation", self.NEW_ROLE)
        row = self.off_role_row()
        self.assertEqual(row["moved"], {"from": self.designation, "to": self.NEW_ROLE,
                                        "on": str(frappe.utils.add_days(frappe.utils.nowdate(), -10))})

    def test_a_hand_edit_of_the_designation_leaves_no_history_so_no_move_is_named(self):
        frappe.db.set_value("Employee", self.emp, "designation", self.NEW_ROLE)
        self.assertIsNone(self.off_role_row()["moved"])

    def test_a_move_before_the_cycle_started_is_not_named(self):
        self.history(self.designation, 500)
        self.history(self.NEW_ROLE, 200)   # the cycle starts 60 days ago
        frappe.db.set_value("Employee", self.emp, "designation", self.NEW_ROLE)
        self.assertIsNone(self.off_role_row()["moved"])

    def test_a_later_branch_only_row_with_no_designation_does_not_hide_the_move(self):
        self.history(self.designation, 400)
        self.history(self.NEW_ROLE, 10)
        self.history(None, 5)   # a transfer of branch writes a row with no designation
        frappe.db.set_value("Employee", self.emp, "designation", self.NEW_ROLE)
        self.assertEqual(self.off_role_row()["moved"]["to"], self.NEW_ROLE)

    def test_a_move_that_is_no_longer_the_current_role_is_not_named(self):
        self.history(self.designation, 400)
        self.history(self.NEW_ROLE, 10)   # the Employee still says the old role: the review would use that one
        self.assertIsNone(self.off_role_row()["moved"])
