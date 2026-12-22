"""Slice 199 (ALV-754 part 1): HR sees and acts on only the companies they look after.

Every test calls the endpoint directly as the named login, not through the page. Synthetic people only, tagged S199.
Company A is the site's test company, company B the second one (made by the 178 base class).

Fixture (the spec's fixture F): 25 Active people in A, 3 in B (one is Omar, B's manager), one Left person in A, and
X, a person in A whose review is stamped B.
"""

import json

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_goals import kra_scoring
from alvoraa_portal import performance_api
from alvoraa_portal.tests.test_kra_scoring_178 import Base178, make_cycle
from alvoraa_portal.tests.test_kra_scoring_178_access import LogMixin
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from hrms.alvoraa_hr_core import access

REFUSAL = "This review cycle belongs to a company you do not look after."
SETUP_LINE = ("You are not set up to look after any company, so no people or reviews are listed. "
              "Ask an HR manager to add your company.")
NOT_HR = "This action requires an HR role."
PICKER_KEYS = {"name", "employee_name", "designation"}
SAVE_KEYS = {"name", "cycle_name", "message", "created", "skipped"}


def _log_text(since):
    handler = next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))
    with open(handler.baseFilename) as f:
        f.seek(since)
        return f.read()


def _log_end():
    handler = next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))
    with open(handler.baseFilename, "a+") as f:
        f.seek(0, 2)
        return f.tell()


def _company_permission(user, company):
    if not frappe.db.exists("User Permission", {"user": user, "allow": "Company", "for_value": company}):
        frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company,
                        "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)


def _sweep(cycles=None):
    """Delete the cycles these tests made (a save commits, so a failed test leaves them behind), with their reviews."""
    frappe.set_user("Administrator")
    cycles = cycles or frappe.get_all("Appraisal Cycle", filters={"name": ["like", "S199 %"]}, pluck="name")
    for cycle in cycles:
        for name in frappe.get_all("Appraisal", filters={"appraisal_cycle": cycle}, pluck="name"):
            for ext in frappe.get_all("Alvoraa Appraisal Extension", filters={"appraisal": name}, pluck="name"):
                frappe.delete_doc("Alvoraa Appraisal Extension", ext, force=True, ignore_permissions=True)
            frappe.delete_doc("Appraisal", name, force=True, ignore_permissions=True)
        if frappe.db.exists("Alvoraa Cycle Config", cycle):
            frappe.delete_doc("Alvoraa Cycle Config", cycle, force=True, ignore_permissions=True)
        if frappe.db.exists("Appraisal Cycle", cycle):
            frappe.delete_doc("Appraisal Cycle", cycle, force=True, ignore_permissions=True)
    frappe.db.commit()


class Co199(Base178, LogMixin):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _sweep()
        cls.a = cls.company_a
        cls.b = cls.company_b
        cls.designation_a = "S199 Clerk"
        cls.designation_b = "S199 Foods Only"
        for d in (cls.designation_a, cls.designation_b):
            if not frappe.db.exists("Designation", d):
                frappe.get_doc({"doctype": "Designation", "designation_name": d}).insert(ignore_permissions=True)
        cls.ravi_user = _user("s199.ravi", ("HR Manager", "Employee"))
        cls.ravi = _employee("S199Ravi", company=cls.a, user=cls.ravi_user)
        _company_permission(cls.ravi_user, cls.a)
        _company_permission(cls.ravi_user, cls.b)
        cls.neha_user = _user("s199.neha", ("HR Manager", "Employee"))   # no Employee record, no Company permission
        cls.meera_user = _user("s199.meera", ("HR Manager", "System Manager"))
        cls.meera = _employee("S199Meera", company=cls.a, user=cls.meera_user)
        cls.leaver_user = _user("s199.leaver", ("HR Manager", "Employee"))
        cls.leaver_hr = _employee("S199LeaverHr", company=cls.a, user=cls.leaver_user)
        frappe.db.set_value("Employee", cls.leaver_hr, "status", "Left")
        cls.people_a = [_employee(f"S199A{i:02d}", company=cls.a) for i in range(25)]
        for p in cls.people_a:
            frappe.db.set_value("Employee", p, "designation", cls.designation_a)
        cls.omar = _employee("S199Omar", company=cls.b)
        cls.b2 = _employee("S199B2", company=cls.b, reports_to=cls.omar)
        cls.b3 = _employee("S199B3", company=cls.b, reports_to=cls.omar)
        cls.people_b = [cls.omar, cls.b2, cls.b3]
        for p in cls.people_b:
            frappe.db.set_value("Employee", p, "designation", cls.designation_b)
        cls.left_a = _employee("S199LeftA", company=cls.a)
        frappe.db.set_value("Employee", cls.left_a, "status", "Left")
        cls.x = cls.people_a[0]
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.set_user("Administrator")
        for user in (cls.ravi_user,):
            frappe.db.delete("User Permission", {"user": user})
        frappe.db.commit()
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        self.cycles = []

    def tearDown(self):
        frappe.set_user("Administrator")
        _sweep(self.cycles + frappe.get_all("Appraisal Cycle", filters={"name": ["like", "S199 %"]}, pluck="name"))
        for user in (self.hr_user, self.ravi_user, self.meera_user):
            frappe.defaults.clear_user_default("Company", user)
        frappe.db.commit()
        super().tearDown()

    # ── helpers ───────────────────────────────────────────────────────────
    def call(self, user, fn, *a, **k):
        frappe.set_user(user)
        try:
            return fn(*a, **k)
        finally:
            frappe.set_user("Administrator")

    def refused(self, user, fn, message, *a, **k):
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.call(user, fn, *a, **k)
        self.assertIn(message, str(ctx.exception))

    def company_of(self, ids):
        return {frappe.db.get_value("Employee", i, "company") for i in ids}

    def active(self, company):
        return set(frappe.get_all("Employee", filters={"company": company, "status": "Active"}, pluck="name"))

    def cycle_counts(self):
        return (frappe.db.count("Appraisal Cycle"), frappe.db.count("Alvoraa Cycle Config"), frappe.db.count("Appraisal"))

    def make_cycle(self, name, company, switch_on=False):
        cycle = make_cycle(name, switch_on=switch_on)
        frappe.db.set_value("Appraisal Cycle", cycle, "company", company)
        self.cycles.append(cycle)
        return cycle

    def review(self, cycle, employee, stamp=None):
        doc = frappe.new_doc("Appraisal")
        doc.appraisal_cycle = cycle
        doc.employee = employee
        doc.company = stamp or frappe.db.get_value("Appraisal Cycle", cycle, "company")
        doc.start_date = add_days(nowdate(), -30)
        doc.end_date = add_days(nowdate(), 30)
        doc.status = "Draft"
        doc.insert(ignore_permissions=True)
        return doc.name

    def save(self, user, picked, cycle_name="S199 New cycle", **k):
        out = self.call(user, performance_api.save_cycle_wizard, cycle_name, add_days(nowdate(), -5),
                        add_days(nowdate(), 50), selected_employees=json.dumps(picked), **k)
        self.cycles.append(out["name"])
        return out

    def picked_in_config(self, cycle):
        return json.loads(frappe.db.get_value("Alvoraa Cycle Config", cycle, "selected_employees") or "[]")


class TestPickerAndSetup(Co199):
    """US-1, US-6: hr_get_setup (the KPI picker's data)."""

    def test_ac1_ac3_one_company_hr_gets_all_25_and_only_three_keys(self):
        out = self.call(self.hr_user, performance_api.hr_get_setup)
        ids = {e["name"] for e in out["employees"]}
        self.assertEqual(ids, self.active(self.a))
        self.assertTrue(set(self.people_a) <= ids)
        self.assertFalse(ids & set(self.people_b))
        self.assertEqual({tuple(sorted(e)) for e in out["employees"]}, {tuple(sorted(PICKER_KEYS))})
        self.assertEqual(out["companies"], [self.a])
        self.assertFalse(out["no_company"])
        self.assertNotIn("company", out)

    def test_ac2_two_company_hr_gets_both(self):
        out = self.call(self.ravi_user, performance_api.hr_get_setup)
        self.assertEqual({e["name"] for e in out["employees"]}, self.active(self.a) | self.active(self.b))
        self.assertEqual(out["companies"], sorted([self.a, self.b]))

    def test_ac29_hr_with_no_company_gets_no_people_and_the_flag(self):
        out = self.call(self.neha_user, performance_api.hr_get_setup)
        self.assertEqual((out["employees"], out["companies"], out["no_company"]), ([], [], True))

    def test_ac41_cxo_gets_every_active_person_and_no_company_line(self):
        out = self.call(self.meera_user, performance_api.hr_get_setup)
        self.assertEqual({e["name"] for e in out["employees"]},
                         set(frappe.get_all("Employee", filters={"status": "Active"}, pluck="name")))
        self.assertEqual((out["companies"], out["no_company"]), ([], False))

    def test_ac47_an_employee_and_a_manager_are_refused(self):
        for user in (self.emp_user, self.mgr_user):
            for fn in (performance_api.hr_get_setup, performance_api.get_wizard_filter_options,
                       performance_api.get_filterable_employees):
                self.refused(user, fn, NOT_HR)


class TestWizardLists(Co199):
    """US-2: the wizard's people list and its filter lists."""

    def test_ac5_the_list_is_the_callers_company_and_her_filter_never_replaces_it(self):
        rows = self.call(self.hr_user, performance_api.get_filterable_employees)
        self.assertEqual({r["name"] for r in rows}, self.active(self.a))
        self.assertIn("reports_to_name", rows[0])
        self.assertEqual(self.call(self.hr_user, performance_api.get_filterable_employees, manager=self.omar), [])
        self.assertEqual(self.call(self.hr_user, performance_api.get_filterable_employees,
                                   designation=self.designation_b), [])

    def test_ac6_two_company_hr_and_the_cxo(self):
        rows = self.call(self.ravi_user, performance_api.get_filterable_employees)
        self.assertEqual({r["name"] for r in rows}, self.active(self.a) | self.active(self.b))
        rows = self.call(self.meera_user, performance_api.get_filterable_employees)
        self.assertEqual({r["name"] for r in rows}, set(frappe.get_all("Employee", filters={"status": "Active"}, pluck="name")))

    def test_ac7_the_filter_lists_hold_only_the_callers_company(self):
        out = self.call(self.hr_user, performance_api.get_wizard_filter_options)
        self.assertIn(self.designation_a, out["designations"])
        self.assertNotIn(self.designation_b, out["designations"])
        self.assertNotIn(self.omar, {m["name"] for m in out["managers"]})
        self.assertEqual(out["companies"], [self.a])
        self.assertFalse(out["no_company"])
        self.assertEqual(out["grades"], frappe.get_all("Employee Grade", pluck="name", order_by="name"))
        both = self.call(self.ravi_user, performance_api.get_wizard_filter_options)
        self.assertIn(self.designation_b, both["designations"])
        self.assertIn(self.omar, {m["name"] for m in both["managers"]})

    def test_ac29_hr_with_no_company_gets_nothing_on_every_list(self):
        self.log_start()
        since = _log_end()
        self.assertEqual(self.call(self.neha_user, performance_api.get_filterable_employees), [])
        out = self.call(self.neha_user, performance_api.get_wizard_filter_options)
        self.assertEqual((out["managers"], out["designations"], out["departments"], out["no_company"]), ([], [], [], True))
        self.assertEqual(_log_text(since), "")      # AC-46: an empty read writes no log line

    def test_ac8_a_store_hr_sees_only_the_store(self):
        user = _user("s199.store", ("HR Manager", "Employee"))
        _employee("S199StoreHr", company=self.a, user=user)
        _company_permission(user, self.a)
        for name in ("S199 Store 1", "S199 Store 2"):
            if not frappe.db.exists("Branch", name):
                frappe.get_doc({"doctype": "Branch", "branch": name}).insert(ignore_permissions=True)
        for p in self.people_a[:3]:
            frappe.db.set_value("Employee", p, "branch", "S199 Store 1")
        for p in self.people_a[3:6]:
            frappe.db.set_value("Employee", p, "branch", "S199 Store 2")
        frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Branch", "for_value": "S199 Store 1",
                        "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
        try:
            rows = self.call(user, performance_api.get_filterable_employees)
            self.assertEqual({r["name"] for r in rows}, set(self.people_a[:3]))
        finally:
            frappe.db.delete("User Permission", {"user": user})
            for p in self.people_a[:6]:
                frappe.db.set_value("Employee", p, "branch", None)


class TestReviewList(Co199):
    """US-3: list_appraisals follows the person's company, not the stamp on the review."""

    def make_reviews(self):
        cycle = self.make_cycle("S199 Review cycle", self.a)
        self.reviews = {p: self.review(cycle, p) for p in self.people_a[1:]}
        self.x_review = self.review(cycle, self.x, stamp=self.b)             # X works in A, stamped B
        self.b_review = self.review(cycle, self.omar, stamp=self.a)          # Omar works in B, stamped A
        return cycle

    def names(self, user):
        out = self.call(user, performance_api.list_appraisals, cycle=self.cycle_name)
        return {r["employee"] for r in out["appraisals"]}, out

    def test_ac10_ac13_ac15_the_list_follows_the_person_not_the_stamp(self):
        self.cycle_name = self.make_reviews()
        people, out = self.names(self.hr_user)
        self.assertEqual(people, set(self.people_a))                         # 25 of A, X in, Omar out
        self.assertEqual(out["counts"]["total"], 25)
        self.assertEqual(len(out["appraisals"]), 25)
        again = self.call(self.hr_user, performance_api.get_appraisals, cycle=self.cycle_name)
        self.assertEqual(len(again["appraisals"]), 25)
        rita, _ = self.names(self.hr_b_user)
        self.assertNotIn(self.x, rita)
        self.assertIn(self.omar, rita)

    def test_ac11_a_move_from_a_to_b_moves_the_review(self):
        self.cycle_name = self.make_reviews()
        mover = self.people_a[1]                 # a review stamped A that stays stamped A after the move
        frappe.db.set_value("Employee", mover, "company", self.b)
        try:
            priya, _ = self.names(self.hr_user)
            rita, _ = self.names(self.hr_b_user)
            ravi, _ = self.names(self.ravi_user)
        finally:
            frappe.db.set_value("Employee", mover, "company", self.a)
        self.assertNotIn(mover, priya)
        self.assertIn(mover, rita)
        self.assertIn(mover, ravi)

    def test_ac41_cxo_sees_every_review_in_the_cycle(self):
        self.cycle_name = self.make_reviews()
        people, _ = self.names(self.meera_user)
        self.assertTrue(set(self.people_a) | {self.omar} <= people)


class TestSave(Co199):
    """US-4, US-5: save_cycle_wizard keeps only the caller's people and checks the cycle's company first."""

    def test_ac16_ac22_all_in_scope_is_as_today(self):
        out = self.save(self.hr_user, self.people_a[:3])
        self.assertEqual(set(out), SAVE_KEYS)
        self.assertEqual(out["created"], 3)
        self.assertEqual(out["message"], "Appraisal cycle created. 3 appraisals generated.")

    def test_ac16_ac45_one_of_b_is_left_out_counted_and_never_named(self):
        since = _log_end()
        out = self.save(self.hr_user, [self.people_a[1], self.omar])
        self.assertEqual(out["created"], 1)
        self.assertEqual(out["left_out"], 1)
        self.assertEqual(set(out), SAVE_KEYS | {"left_out"})
        self.assertEqual(self.picked_in_config(out["name"]), [self.people_a[1]])
        self.assertEqual(frappe.db.count("Appraisal", {"appraisal_cycle": out["name"]}), 1)
        text = _log_text(since)
        self.assertEqual(len(text.strip().splitlines()), 1)
        for secret in (self.omar, self.people_a[1], self.a, self.b, "S199Omar"):
            self.assertNotIn(secret, text)
        self.assertNotIn('"count"', text)

    def test_ac17_a_b_person_a_leaver_and_a_made_up_id_all_look_the_same(self):
        outs = []
        for i, odd in enumerate((self.omar, self.left_a, "HR-EMP-S199-NOBODY")):
            out = self.save(self.hr_user, [self.people_a[i + 1], odd], cycle_name=f"S199 Odd {i}")
            outs.append((out["left_out"], tuple(sorted(out))))
        self.assertEqual(len(set(outs)), 1)
        self.assertEqual(outs[0][0], 1)

    def test_ac18_the_same_id_twice_counts_once(self):
        out = self.save(self.hr_user, [self.people_a[1], self.people_a[1], self.omar, self.omar])
        self.assertEqual((out["created"], out["left_out"]), (1, 1))

    def test_ac19_a_by_kra_cycle_keeps_only_the_cycles_own_company_for_two_company_hr(self):
        cycle = self.make_cycle("S199 By KRA cycle", self.a, switch_on=True)
        self.assertTrue(kra_scoring.is_by_kra(cycle))
        out = self.call(self.ravi_user, performance_api.save_cycle_wizard, "S199 By KRA cycle", add_days(nowdate(), -5),
                        add_days(nowdate(), 50), selected_employees=json.dumps([self.people_a[1], self.omar]),
                        existing_cycle=cycle)
        self.assertEqual((out["created"], out["left_out"]), (1, 1))
        self.assertEqual(self.picked_in_config(cycle), [self.people_a[1]])

    def test_ac19_a_plain_cycle_lets_two_company_hr_pick_both(self):
        cycle = self.make_cycle("S199 Plain cycle", self.a)
        out = self.call(self.ravi_user, performance_api.save_cycle_wizard, "S199 Plain cycle", add_days(nowdate(), -5),
                        add_days(nowdate(), 50), selected_employees=json.dumps([self.people_a[1], self.omar]),
                        existing_cycle=cycle)
        self.assertEqual((out["created"], out.get("left_out")), (2, None))

    def test_ac21_picking_only_b_people_is_refused_and_nothing_is_written(self):
        before = self.cycle_counts()
        since = _log_end()
        self.refused(self.hr_user, performance_api.save_cycle_wizard, REFUSAL, "S199 Only B", add_days(nowdate(), -5),
                     add_days(nowdate(), 50), selected_employees=json.dumps([self.omar, self.b2]))
        self.assertEqual(self.cycle_counts(), before)
        self.assertFalse(frappe.db.exists("Appraisal Cycle", "S199 Only B"))
        lines = [json.loads(l[l.index("{"):]) for l in _log_text(since).splitlines() if '"rule"' in l]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["endpoint"], "save_cycle_wizard")
        self.assertTrue(lines[0]["rule"].startswith("199-"))

    def test_f3_an_empty_list_is_accepted_as_save_draft_does_today(self):
        out = self.save(self.hr_user, [])
        self.assertEqual((out["created"], out.get("left_out")), (0, None))

    def test_ac24_hr_with_no_company_cannot_save_and_nothing_is_written(self):
        before = self.cycle_counts()
        self.log_start()
        self.refused(self.neha_user, performance_api.save_cycle_wizard, SETUP_LINE, "S199 Neha", add_days(nowdate(), -5),
                     add_days(nowdate(), 50), selected_employees=json.dumps([self.people_a[1]]))
        self.assertEqual(self.cycle_counts(), before)

    def test_ac27_an_existing_cycle_of_another_company_cannot_be_changed(self):
        cycle = self.make_cycle("S199 Foods cycle", self.b)
        before = frappe.db.get_value("Appraisal Cycle", cycle, ["cycle_name", "start_date", "end_date"])
        self.refused(self.hr_user, performance_api.save_cycle_wizard, REFUSAL, "S199 Renamed", add_days(nowdate(), -1),
                     add_days(nowdate(), 5), selected_employees=json.dumps([self.people_a[1]]), existing_cycle=cycle)
        self.assertEqual(frappe.db.get_value("Appraisal Cycle", cycle, ["cycle_name", "start_date", "end_date"]), before)
        self.assertEqual(frappe.db.count("Appraisal", {"appraisal_cycle": cycle}), 0)

    def test_ac42_the_cxo_may_save_for_an_existing_cycle_of_any_company(self):
        cycle = self.make_cycle("S199 Foods cycle", self.b)
        out = self.call(self.meera_user, performance_api.save_cycle_wizard, "S199 Foods cycle", add_days(nowdate(), -5),
                        add_days(nowdate(), 50), selected_employees=json.dumps([self.omar, self.people_a[1]]),
                        existing_cycle=cycle)
        self.assertEqual((out["created"], out.get("left_out")), (2, None))

    def test_ac52_the_stamp_on_the_review_is_the_cycles_company(self):
        out = self.save(self.hr_user, [self.people_a[1]])
        self.assertEqual(frappe.db.get_value("Appraisal", {"appraisal_cycle": out["name"]}, "company"),
                         frappe.db.get_value("Appraisal Cycle", out["name"], "company"))

    def test_decision7_a_new_cycle_takes_the_default_company_when_it_is_theirs_else_the_first_of_theirs(self):
        frappe.defaults.set_user_default("Company", self.b, self.hr_user)     # Priya looks after A only
        out = self.save(self.hr_user, [self.people_a[1]], cycle_name="S199 Priya default B")
        self.assertEqual(frappe.db.get_value("Appraisal Cycle", out["name"], "company"), self.a)
        frappe.defaults.set_user_default("Company", self.b, self.ravi_user)   # Ravi looks after A and B
        out = self.save(self.ravi_user, [self.omar], cycle_name="S199 Ravi default B")
        self.assertEqual(frappe.db.get_value("Appraisal Cycle", out["name"], "company"), self.b)
        frappe.defaults.set_user_default("Company", "No Such Company", self.ravi_user)
        out = self.save(self.ravi_user, [self.people_a[2]], cycle_name="S199 Ravi default none")
        self.assertEqual(frappe.db.get_value("Appraisal Cycle", out["name"], "company"), sorted([self.a, self.b])[0])


class TestEveryCreatePath(Co199):
    """US-5, US-6, US-9: hr_create_cycle, hr_start_appraisal_process, hr_start_cycle, export."""

    def create(self, user, fn, name):
        return self.call(user, fn, name, add_days(nowdate(), -5), add_days(nowdate(), 50))

    def test_ac24_ac25_hr_with_no_company_is_refused_before_anything_is_written(self):
        for i, fn in enumerate((performance_api.hr_create_cycle, performance_api.hr_start_appraisal_process)):
            before = self.cycle_counts()
            since = _log_end()
            self.refused(self.neha_user, fn, SETUP_LINE, f"S199 Neha {i}", add_days(nowdate(), -5), add_days(nowdate(), 50))
            self.assertEqual(self.cycle_counts(), before)
            self.assertFalse(frappe.db.exists("Appraisal Cycle", f"S199 Neha {i}"))
            self.assertEqual(len([l for l in _log_text(since).splitlines() if '"rule"' in l]), 1)

    def test_ac26_hr_whose_default_company_is_not_hers_gets_a_cycle_in_her_own_company(self):
        frappe.defaults.set_user_default("Company", self.b, self.hr_user)
        for i, fn in enumerate((performance_api.hr_create_cycle, performance_api.hr_start_appraisal_process)):
            out = self.create(self.hr_user, fn, f"S199 Priya {i}")
            name = out["name"] if "name" in out else out["cycle"]
            self.cycles.append(name)
            self.assertEqual(frappe.db.get_value("Appraisal Cycle", name, "company"), self.a)

    def test_ac28_and_q_a_start_cycle_follows_the_shared_company_rule(self):
        cycle_b = self.make_cycle("S199 Foods start", self.b)
        cycle_a = self.make_cycle("S199 Retail start", self.a)
        for c in (cycle_a, cycle_b):
            frappe.db.set_value("Appraisal Cycle", c, "status", "Not Started")
        self.refused(self.hr_user, performance_api.hr_start_cycle, REFUSAL, cycle_b)
        self.refused(self.sm_user, performance_api.hr_start_cycle, REFUSAL, cycle_a)       # a bare System Manager
        self.refused(self.leaver_user, performance_api.hr_start_cycle, REFUSAL, cycle_a)   # an HR leaver
        self.call(self.meera_user, performance_api.hr_start_cycle, cycle_b)                # HR + System Manager: every company
        self.assertEqual(frappe.db.get_value("Appraisal Cycle", cycle_b, "status"), "In Progress")
        self.call(self.hr_user, performance_api.hr_start_cycle, cycle_a)
        self.assertEqual(frappe.db.get_value("Appraisal Cycle", cycle_a, "status"), "In Progress")

    def test_ac31_export_refuses_hr_with_no_company_and_logs_it(self):
        cycle = self.make_cycle("S199 Export cycle", self.a)
        since = _log_end()
        self.refused(self.neha_user, performance_api.export_cycle_kpis_csv, SETUP_LINE, cycle)
        lines = [json.loads(l[l.index("{"):]) for l in _log_text(since).splitlines() if '"rule"' in l]
        self.assertEqual([(l["endpoint"], l["doctype"]) for l in lines], [("export_cycle_kpis_csv", "Appraisal Cycle")])
        self.assertIn("csv", self.call(self.hr_user, performance_api.export_cycle_kpis_csv, cycle))

    def test_ac47_an_employee_cannot_use_any_hr_write(self):
        for fn, args in ((performance_api.hr_create_cycle, ("S199 Tara", add_days(nowdate(), -5), add_days(nowdate(), 50))),
                         (performance_api.save_cycle_wizard, ("S199 Tara", add_days(nowdate(), -5), add_days(nowdate(), 50)))):
            self.refused(self.emp_user, fn, NOT_HR, *args)


class TestCost(Co199):
    """US-11 (OPS-13): the query count does not grow with the number of people."""

    def questions(self):
        return int(frappe.db.sql("show session status like 'Questions'")[0][1])

    def cost(self, fn, *a, **k):
        frappe.set_user(self.hr_user)
        try:
            before = self.questions()
            fn(*a, **k)
            return self.questions() - before - 1       # minus the status query itself
        finally:
            frappe.set_user("Administrator")

    def measure(self):
        return {
            "hr_get_setup": min(self.cost(performance_api.hr_get_setup) for _ in range(3)),
            "get_filterable_employees": min(self.cost(performance_api.get_filterable_employees) for _ in range(3)),
            "get_wizard_filter_options": min(self.cost(performance_api.get_wizard_filter_options) for _ in range(3)),
        }

    def test_ac48_the_same_number_of_queries_for_5_and_for_25_people(self):
        extra = self.people_a[5:]
        for p in extra:
            frappe.db.set_value("Employee", p, "status", "Inactive")
        try:
            five = self.measure()
        finally:
            for p in extra:
                frappe.db.set_value("Employee", p, "status", "Active")
        twenty_five = self.measure()
        print("S199 QUERIES at 5 people", five, "at 25 people", twenty_five)
        self.assertEqual(five, twenty_five)


class TestTesterAdditions(Co199):
    """Gaps found by the test engineer's trace: AC-12, AC-20, AC-30/46, AC-43, AC-44 (AC-27 path), AC-47."""

    def test_ac12_a_review_in_the_hr_persons_own_line_stays_after_the_person_moves(self):
        cycle = self.make_cycle("S199 Own line cycle", self.a)
        line = self.people_a[1]         # reports to Priya, then moves to B
        other = self.people_a[2]        # does not report to Priya, moves to B too
        _employee("S199A01", company=self.a, reports_to=self.hr)
        self.review(cycle, line)
        self.review(cycle, other)
        frappe.db.set_value("Employee", line, "company", self.b)
        frappe.db.set_value("Employee", other, "company", self.b)
        try:
            out = self.call(self.hr_user, performance_api.list_appraisals, cycle=cycle)
        finally:
            _employee("S199A01", company=self.a, reports_to=None)
            frappe.db.set_value("Employee", other, "company", self.a)
            frappe.db.commit()
        people = {r["employee"] for r in out["appraisals"]}
        self.assertIn(line, people)          # her own line is kept
        self.assertNotIn(other, people)      # a mover who is not hers goes (so the move did bite)

    def test_ac20_a_person_who_moved_to_b_after_the_page_loaded_is_left_out_and_counted(self):
        mover = self.people_a[2]
        frappe.db.set_value("Employee", mover, "company", self.b)
        try:
            out = self.save(self.hr_user, [self.people_a[1], mover])
        finally:
            frappe.db.set_value("Employee", mover, "company", self.a)
            frappe.db.commit()
        self.assertEqual((out["created"], out.get("left_out")), (1, 1))
        self.assertEqual(self.picked_in_config(out["name"]), [self.people_a[1]])

    def test_ac30_ac46_hr_with_no_company_has_no_review_list_and_nothing_is_logged(self):
        # AC-30 as written cannot happen: list_appraisals asks for an Employee record first. Pin what does happen.
        cycle = self.make_cycle("S199 Neha list", self.a)
        self.review(cycle, self.people_a[1])
        since = _log_end()
        with self.assertRaises(frappe.ValidationError) as ctx:
            self.call(self.neha_user, performance_api.list_appraisals, cycle=cycle)
        self.assertIn("No Employee record is linked to your account.", str(ctx.exception))
        self.assertNotIn(self.a, str(ctx.exception))
        self.assertEqual(_log_text(since), "")

    def test_ac43_hr_plus_system_manager_with_no_company_rows_and_no_employee_record_sees_every_company(self):
        sam = _user("s199.sam", ("HR Manager", "System Manager"))
        out = self.call(sam, performance_api.hr_get_setup)
        self.assertEqual({e["name"] for e in out["employees"]},
                         set(frappe.get_all("Employee", filters={"status": "Active"}, pluck="name")))
        self.assertEqual((out["companies"], out["no_company"]), ([], False))
        rows = self.call(sam, performance_api.get_filterable_employees)
        self.assertTrue({self.omar, self.people_a[1]} <= {r["name"] for r in rows})
        cycle = self.make_cycle("S199 Foods for Sam", self.b)
        saved = self.call(sam, performance_api.save_cycle_wizard, "S199 Foods for Sam", add_days(nowdate(), -5),
                          add_days(nowdate(), 50), selected_employees=json.dumps([self.omar, self.people_a[1]]),
                          existing_cycle=cycle)
        self.assertEqual((saved["created"], saved.get("left_out")), (2, None))

    def test_ac44_the_refusal_of_another_companys_existing_cycle_writes_one_line_with_the_cycle_name(self):
        cycle = self.make_cycle("S199 Foods logged", self.b)
        since = _log_end()
        self.refused(self.hr_user, performance_api.save_cycle_wizard, REFUSAL, "S199 Foods logged", add_days(nowdate(), -1),
                     add_days(nowdate(), 5), selected_employees=json.dumps([self.people_a[1]]), existing_cycle=cycle)
        lines = [json.loads(l[l.index("{"):]) for l in _log_text(since).splitlines() if '"rule"' in l]
        self.assertEqual(len(lines), 1)
        self.assertEqual((lines[0]["endpoint"], lines[0]["doctype"], lines[0]["name"]),
                         ("save_cycle_wizard", "Appraisal Cycle", cycle))
        self.assertTrue(lines[0]["rule"].startswith("199-"))

    def test_ac47_an_employee_a_manager_and_a_guest_get_no_company_data(self):
        cycle = self.make_cycle("S199 Reach cycle", self.a)
        for person in (self.emp, self.mgr, self.other, self.people_a[1]):
            self.review(cycle, person)
        names = lambda user: {r["employee"] for r in self.call(user, performance_api.list_appraisals, cycle=cycle)["appraisals"]}
        self.assertEqual(names(self.emp_user), {self.emp})                 # her own review only
        self.assertEqual(names(self.mgr_user), {self.mgr, self.emp})       # her own and her team's
        for user in (self.emp_user, self.mgr_user, "Guest"):
            for fn, args in ((performance_api.export_cycle_kpis_csv, (cycle,)),
                             (performance_api.hr_get_setup, ()), (performance_api.hr_start_appraisal_process,
                                ("S199 Nope", add_days(nowdate(), -5), add_days(nowdate(), 50)))):
                self.refused(user, fn, NOT_HR, *args)
        self.assertEqual(frappe.db.count("Appraisal Cycle", {"cycle_name": "S199 Nope"}), 0)
