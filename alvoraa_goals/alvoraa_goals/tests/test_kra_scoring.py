"""Slice 178 (ALV-669): the scoring maths, the cycle mark, and the review copy's area.

Part 1 of the slice, the parts that touch no file slice 179 changes. The worked example
is the spec's (section 3, AC-20 to AC-29): Sales counts for 40%, Customer care for 60%.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from alvoraa_goals import kra_scoring
from alvoraa_goals.kra_scoring import compute
from alvoraa_goals.tests.utils import ensure_company

TEMPLATE = [{"kra": "Sales", "weightage": 40}, {"kra": "Customer care", "weightage": 60}]


def _m(pct, has_reading=True, waiting=False):
    return {"pct": pct, "has_reading": has_reading, "waiting": waiting}


def _obj(name, kra, measures=None, goal_type="Business", cancelled=False, fallback_pct=0, waiting=False):
    return {
        "name": name, "kra": kra, "goal_type": goal_type, "cancelled": cancelled,
        "measures": measures or [], "fallback_pct": fallback_pct, "waiting": waiting,
    }


def _worked_example():
    return [
        _obj("win", "Sales", [_m(80), _m(75)]),          # 77.5
        _obj("repeat", "Sales", [_m(500)]),              # 500 capped to 100
        _obj("care", "Customer care", [_m(70)]),         # 70
    ]


class TestComputeMaths(FrappeTestCase):
    """compute() is pure: no database, so these run the same on an empty site."""

    def test_worked_example_ac_20_26(self):
        out = compute(TEMPLATE, _worked_example())
        self.assertEqual(out["objectives"]["win"]["pct"], 77.5)
        self.assertEqual(out["objectives"]["repeat"]["pct"], 100)  # AC-21
        sales, care = out["areas"]
        self.assertEqual(sales["pct"], 88.75)                      # AC-26
        self.assertEqual(care["pct"], 70)
        self.assertEqual(sales["adds"], 35.5)
        self.assertEqual(care["adds"], 42)
        self.assertEqual(out["total_pct"], 77.5)
        self.assertEqual(out["total_rating"], 3.875)
        self.assertEqual(out["state"], "ok")

    def test_the_total_is_the_sum_of_the_rounded_adds_r9(self):
        out = compute(TEMPLATE, _worked_example())
        self.assertEqual(out["total_pct"], round(sum(a["adds"] for a in out["areas"]), 2))

    def test_one_measure_with_a_reading_and_one_without_ac_20(self):
        objs = [_obj("win", "Sales", [_m(80), _m(0, has_reading=False)])]
        out = compute(TEMPLATE, objs)
        self.assertEqual(out["objectives"]["win"]["pct"], 40)
        self.assertEqual(out["objectives"]["win"]["measures_total"], 2)
        self.assertEqual(out["objectives"]["win"]["measures_updated"], 1)

    def test_cancelling_a_measure_moves_the_figure_ac_22(self):
        # The adapter drops a cancelled measure before it calls compute: 80 alone.
        out = compute(TEMPLATE, [_obj("win", "Sales", [_m(80)])])
        self.assertEqual(out["objectives"]["win"]["pct"], 80)

    def test_cap_is_100_in_the_average_but_a_measure_keeps_its_own_figure(self):
        out = compute(TEMPLATE, [_obj("a", "Sales", [_m(500), _m(0)])])
        self.assertEqual(out["objectives"]["a"]["pct"], 50)  # (100 + 0) / 2, not (500 + 0) / 2

    def test_half_up_rounding_not_bankers_r9(self):
        # 0.125 -> 0.13 half-up. Banker's rounding gives 0.12.
        out = compute(TEMPLATE, [_obj("a", "Sales", [_m(0.125)])])
        self.assertEqual(out["objectives"]["a"]["pct"], 0.13)
        out = compute(TEMPLATE, [_obj("a", "Sales", [_m(2.675)])])
        self.assertEqual(out["objectives"]["a"]["pct"], 2.68)

    def test_area_with_no_objective_counts_zero_r11(self):
        out = compute(TEMPLATE, [_obj("win", "Sales", [_m(100)])])
        care = out["areas"][1]
        self.assertEqual((care["pct"], care["adds"], care["state"]), (0, 0, "no_objectives"))
        self.assertEqual(out["total_pct"], 40)

    def test_no_objectives_at_all_is_a_real_zero_not_an_error(self):
        out = compute(TEMPLATE, [])
        self.assertEqual((out["total_pct"], out["total_rating"]), (0, 0))

    def test_no_area_counts_nowhere_ac_27(self):
        out = compute(TEMPLATE, _worked_example() + [_obj("pivot", None, [_m(100)])])
        self.assertEqual(out["objectives"]["pivot"]["why"], "no_area")
        self.assertFalse(out["objectives"]["pivot"]["counts"])
        self.assertEqual(out["areas"][0]["pct"], 88.75)

    def test_area_not_on_the_role_counts_nowhere_ac_28(self):
        out = compute(TEMPLATE, _worked_example() + [_obj("diwali", "Retail Ops", [_m(100)])])
        self.assertEqual(out["objectives"]["diwali"]["why"], "not_on_role")
        self.assertEqual(out["total_pct"], 77.5)

    def test_development_goal_is_not_scored_ac_29(self):
        out = compute(TEMPLATE, _worked_example() + [_obj("learn", "Sales", [_m(0)], goal_type="Development")])
        self.assertEqual(out["objectives"]["learn"]["why"], "development")
        self.assertEqual(out["areas"][0]["pct"], 88.75)

    def test_cancelled_objective_is_left_out_r7(self):
        out = compute(TEMPLATE, _worked_example() + [_obj("old", "Sales", [_m(0)], cancelled=True)])
        self.assertEqual(out["areas"][0]["pct"], 88.75)

    def test_measures_win_over_evidence_r6_ac_30(self):
        measured = _obj("win", "Sales", [_m(40)], fallback_pct=90)
        self.assertEqual(compute(TEMPLATE, [measured])["objectives"]["win"]["pct"], 40)

    def test_no_measures_uses_evidence_capped_r5(self):
        out = compute(TEMPLATE, [_obj("e", "Sales", fallback_pct=60), _obj("f", "Sales", fallback_pct=250)])
        self.assertEqual(out["objectives"]["e"]["pct"], 60)
        self.assertEqual(out["objectives"]["f"]["pct"], 100)

    def test_waiting_hides_every_level_above_ac_23(self):
        objs = _worked_example()
        objs[0] = _obj("win", "Sales", [_m(80), _m(0, has_reading=False, waiting=True)])
        out = compute(TEMPLATE, objs)
        self.assertEqual(out["objectives"]["win"]["state"], "waiting")
        self.assertNotIn("pct", out["objectives"]["win"])
        self.assertEqual(out["areas"][0]["state"], "waiting")
        for key in ("pct", "adds"):
            self.assertNotIn(key, out["areas"][0])
        # The area with nothing waiting still shows its figure.
        self.assertEqual(out["areas"][1]["pct"], 70)
        self.assertEqual(out["state"], "waiting")
        for key in ("total_pct", "total_rating"):
            self.assertNotIn(key, out)

    def test_waiting_on_an_objective_with_no_measures(self):
        out = compute(TEMPLATE, [_obj("e", "Sales", waiting=True)])
        self.assertEqual(out["state"], "waiting")

    def test_a_development_goal_waiting_hides_nothing(self):
        objs = _worked_example() + [_obj("learn", "Sales", goal_type="Development", waiting=True)]
        self.assertEqual(compute(TEMPLATE, objs)["state"], "ok")

    def test_lower_is_better_zero_actual_scores_zero_is_not_this_slices_to_fix(self):
        # ALV-668 is a known quirk of controllers.kpi.attainment. compute takes the measure % as given.
        out = compute(TEMPLATE, [_obj("a", "Sales", [_m(0)])])
        self.assertEqual(out["objectives"]["a"]["pct"], 0)

    def test_compute_does_not_change_its_input(self):
        objs = _worked_example()
        before = repr(objs)
        compute(TEMPLATE, objs)
        self.assertEqual(repr(objs), before)


class TestCycleMark(FrappeTestCase):
    def setUp(self):
        self.company = ensure_company()
        self._conf = dict(frappe.local.conf)

    def tearDown(self):
        frappe.local.conf.clear()
        frappe.local.conf.update(self._conf)

    def _cycle(self, **extra):
        doc = frappe.get_doc({
            "doctype": "Appraisal Cycle", "cycle_name": f"T178 {frappe.generate_hash(length=6)}",
            "company": self.company, "start_date": today(), "end_date": add_days(today(), 90),
        })
        doc.update(extra)
        return doc

    def test_field_exists_with_both_options_and_the_old_default(self):
        field = frappe.get_meta("Appraisal Cycle").get_field(kra_scoring.FIELD)
        self.assertEqual(field.options.split("\n"), ["Item weights", "By KRA"])
        self.assertEqual(field.default, "Item weights")

    def test_a_new_cycle_made_without_the_server_reads_item_weights_ac_16(self):
        cycle = self._cycle().insert(ignore_permissions=True)
        self.assertEqual(frappe.db.get_value("Appraisal Cycle", cycle.name, kra_scoring.FIELD), "Item weights")
        self.assertFalse(kra_scoring.is_by_kra(cycle.name))

    def test_no_cycle_on_this_site_has_a_blank_mark_ops_26(self):
        # A cycle made before this release must read 'Item weights', never blank.
        blank = frappe.db.sql(
            "select name from `tabAppraisal Cycle` where ifnull(alvoraa_scoring_model, '') = ''")
        self.assertEqual(blank, ())

    def test_switch_off_or_unset_stamps_item_weights_ac_16(self):
        for value in (None, 0, "0", "", "true", True):
            frappe.local.conf[kra_scoring.SWITCH_KEY] = value
            doc = self._cycle()
            kra_scoring.stamp_new_cycle(doc)
            self.assertEqual(doc.get(kra_scoring.FIELD), "Item weights", f"switch value {value!r}")
        frappe.local.conf.pop(kra_scoring.SWITCH_KEY, None)
        doc = self._cycle()
        kra_scoring.stamp_new_cycle(doc)
        self.assertEqual(doc.get(kra_scoring.FIELD), "Item weights")

    def test_switch_on_stamps_by_kra_ac_16(self):
        for value in (1, "1"):
            frappe.local.conf[kra_scoring.SWITCH_KEY] = value
            doc = self._cycle()
            kra_scoring.stamp_new_cycle(doc)
            self.assertEqual(doc.get(kra_scoring.FIELD), "By KRA")
            self.assertTrue(doc.flags.get(kra_scoring.CREATION_FLAG))

    def test_by_kra_without_the_server_flag_is_refused_ac_17(self):
        doc = self._cycle(alvoraa_scoring_model="By KRA")
        doc.set("__islocal", True)  # what insert() sets before it validates
        with self.assertRaises(frappe.ValidationError):
            kra_scoring.guard_scoring_mark(doc)

    def test_by_kra_with_the_server_flag_is_allowed_and_is_read_back_ac_17(self):
        frappe.local.conf[kra_scoring.SWITCH_KEY] = 1
        doc = self._cycle()
        kra_scoring.stamp_new_cycle(doc)
        doc.insert(ignore_permissions=True)
        self.assertTrue(kra_scoring.is_by_kra(doc.name))

    def test_changing_the_mark_after_creation_is_refused_both_ways_ac_15(self):
        old = self._cycle().insert(ignore_permissions=True)
        old.set(kra_scoring.FIELD, "By KRA")
        with self.assertRaises(frappe.ValidationError):
            kra_scoring.guard_scoring_mark(old)

        frappe.local.conf[kra_scoring.SWITCH_KEY] = 1
        new = self._cycle()
        kra_scoring.stamp_new_cycle(new)
        new.insert(ignore_permissions=True)
        new = frappe.get_doc("Appraisal Cycle", new.name)
        new.set(kra_scoring.FIELD, "Item weights")
        new.flags[kra_scoring.CREATION_FLAG] = True  # the flag alone must not unlock a change
        with self.assertRaises(frappe.ValidationError):
            kra_scoring.guard_scoring_mark(new)

    def test_an_unchanged_save_is_fine(self):
        cycle = self._cycle().insert(ignore_permissions=True)
        cycle = frappe.get_doc("Appraisal Cycle", cycle.name)
        cycle.description = "edited"
        kra_scoring.guard_scoring_mark(cycle)  # raises if it refuses

    def test_is_by_kra_is_exact_and_safe_with_no_cycle(self):
        self.assertFalse(kra_scoring.is_by_kra(None))
        self.assertFalse(kra_scoring.is_by_kra(""))


class TestReviewCopyKeepsTheArea(FrappeTestCase):
    def test_review_item_has_a_kra_link_field(self):
        field = frappe.get_meta("Alvoraa Review Item").get_field("kra")
        self.assertEqual((field.fieldtype, field.options), ("Link", "KRA"))

    def test_the_objective_copy_carries_the_goals_area_and_the_loader_asks_for_it(self):
        from alvoraa_goals import review_items

        self.assertIn("kra", review_items._GOAL_FIELDS)
        goal = frappe._dict(
            name="G1", goal_name="Win", unit="Nos", goal_type="Business", progress_mode=None,
            target_value=10, weightage=0, start_date=None, end_date=None, kra="Sales")
        self.assertEqual(review_items._goal_copy(goal)["kra"], "Sales")


class TestDeskDescriptions(FrappeTestCase):
    """AC-90: the Desk forms say that item weights and the manager's rating are ignored by a cycle scored by KRA."""

    WORDS = "Used only by cycles scored by item weights. Cycles scored by KRA ignore this."

    def description(self, doctype_folder, fieldname):
        path = os.path.join(os.path.dirname(__file__), "..", "alvoraa_goals", "doctype", doctype_folder, doctype_folder + ".json")
        with open(path) as fh:
            fields = {f["fieldname"]: f for f in json.load(fh)["fields"]}
        return fields[fieldname].get("description")

    def test_ac90_weightage_and_manager_rating_carry_the_words_of_the_spec(self):
        self.assertEqual(self.description("individual_goal", "weightage"), self.WORDS)
        self.assertEqual(self.description("kpi", "weightage"), self.WORDS)
        self.assertEqual(self.description("kpi", "manager_rating"), self.WORDS)
