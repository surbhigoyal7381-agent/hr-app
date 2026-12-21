"""Slice 178, test engineer's additions (step 4). Synthetic people only, tagged S178.

Gaps the engineer's own tests left, each one named after the obligation:
AC-82/87 a check-in never feeds a score (behaviour, not a source grep), AC-88 the dotted-line request waits,
AC-81 the manager can submit a By KRA review with no rating per measure, AC-94 no figure in a log.
"""

import json
import re
from unittest import mock

import frappe
from frappe.utils import flt, nowdate

from alvoraa_goals import kra_scoring
from alvoraa_portal import kra_api, performance_api
from alvoraa_portal.tests.test_kra_scoring_178_access import _log_handler
from alvoraa_portal.tests.test_kra_scoring_178_review import Gen178


def _figure_in(figure, text):
    """Is this figure in the text as a whole number - not as digits inside another?

    A security log line carries its own time to the microsecond, and
    "13:18:35.565554" contains "35.5". Plain-text search took that for a leaked
    score and failed a run on 20 Dec 2026 (ALV-739). A figure counts only with no
    digit on either side of it.
    """
    return re.search(rf"(?<!\d){re.escape(figure)}(?!\d)", text) is not None


def _canon(value):
    """The figures with every list sorted, so the order a query happens to return cannot make two equal answers differ."""
    if isinstance(value, dict):
        return {k: _canon(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return sorted((_canon(v) for v in value), key=lambda v: json.dumps(v, default=str, sort_keys=True))
    return value


def _figures(employee, cycle):
    return json.dumps(_canon(kra_scoring.live_figures(employee, cycle)), default=str, sort_keys=True)


class TestQa178(Gen178):
    def review(self):
        self.ready_example()
        for k, v in ((self.accounts, 8), (self.demos, 30), (self.complaints, 2), (self.callbacks, 70)):
            self.approved(k, v)
        self.generate()
        return self.appraisal()

    def _cancel(self, appraisal):
        frappe.set_user("Administrator")
        doc = frappe.get_doc("Appraisal", appraisal)
        if doc.docstatus == 1:
            doc.cancel()
        frappe.db.commit()

    def test_ac82_ac87_a_check_in_of_100_percent_moves_no_figure_and_no_stored_score(self):
        ap = self.review()
        win = frappe.db.get_value("Individual Goal", {"goal_name": "S178 Win 10 new accounts", "appraisal_cycle": self.cycle}, "name")
        before = (_figures(self.emp, self.cycle),
                  frappe.db.get_value("Individual Goal", win, "progress_pct"),
                  flt(frappe.db.get_value("Appraisal", ap, "total_score")))
        self.assertEqual(before[2], 3.875)
        for pct in (100, 0):
            frappe.get_doc({"doctype": "Goal Check-In", "goal": win, "employee": self.emp, "checkin_date": nowdate(),
                            "completion_pct": pct, "trajectory": "On Track"}).insert(ignore_permissions=True)
            kra_scoring.recalculate_objective(win)
            after = (_figures(self.emp, self.cycle),
                     frappe.db.get_value("Individual Goal", win, "progress_pct"),
                     flt(frappe.db.get_value("Appraisal", ap, "total_score")))
            self.assertEqual(after, before, f"a {pct}% check-in moved a figure")
        frappe.db.delete("Goal Check-In", {"goal": win})

    def test_ac88_the_dotted_line_request_waits_for_the_managers_submission_in_a_by_kra_cycle(self):
        from hrms.alvoraa_org_structure import dotted_line

        ap = self.review()
        doc = frappe.get_doc("Appraisal", ap)
        self.assertTrue(doc.total_score)   # a By KRA review has a score the moment it is made
        boss = [{"employee": self.other}]
        # Document.insert is stubbed: Employee Performance Feedback has a required "feedback" field that this
        # function leaves blank on origin/dev too (defect found by this test, reported separately, not 178's).
        with mock.patch.object(dotted_line, "_enabled", return_value=True), \
                mock.patch.object(dotted_line, "dotted_line_managers", return_value=boss), \
                mock.patch("frappe.model.document.Document.insert") as insert:
            dotted_line.request_dotted_line_feedback(doc)
            insert.assert_not_called()
            ext = performance_api._get_or_create_extension(ap)
            frappe.db.set_value("Alvoraa Appraisal Extension", ext.name, "manager_submitted_on", nowdate())
            dotted_line.request_dotted_line_feedback(doc)
            insert.assert_called_once()

    def test_ac81_the_manager_can_submit_a_by_kra_review_with_an_area_that_scored_nothing(self):
        # Nothing is approved, so every row scores 0. Item weights would say "Rate every KPI".
        self.ready_example()   # no reading approved yet: every area scores 0, and the person is still ready
        self.generate()
        ap = self.appraisal()
        ext = performance_api._get_or_create_extension(ap)
        frappe.db.set_value("Alvoraa Appraisal Extension", ext.name, "review_status", "Manager Review")
        frappe.db.commit()
        self.assertTrue([g for g in frappe.get_doc("Appraisal", ap).goals if flt(g.score) <= 0])
        try:
            out = self.as_user(self.mgr_user, performance_api.submit_appraisal, ap)
            self.assertEqual(out["name"], ap)
        except frappe.ValidationError as e:
            self.assertNotIn("Rate every KPI", str(e))
        finally:
            self._cancel(ap)   # a submitted Appraisal cannot be deleted by tearDown

    def test_ac94_no_figure_reaches_the_security_log_or_the_error_log(self):
        errors_before = frappe.db.count("Error Log")
        self.log_start()
        ap = self.review()                                   # approve x4, generate
        demos_row = frappe.get_all("KPI Progress Log", filters={"parent": self.demos.name}, pluck="name")[0]
        self.decide(self.demos, demos_row, "Rejected")        # reject
        self.as_user(self.hr_user, performance_api.hr_ready_list, self.cycle)
        with self.assertRaises(frappe.PermissionError):       # a refusal that writes a line
            self.as_user(self.other_user, kra_api.get_kra_guide, self.emp)
        with self.assertRaises(frappe.PermissionError):       # and a refused score
            self.as_user(self.other_user, performance_api.get_goal_score, ap)
        with open(_log_handler().baseFilename) as f:
            f.seek(self._log_pos)
            text = f.read()
        self.assertIn("178-SEC-1", text)                      # the log was reachable, so silence means something
        for figure in ("77.5", "88.75", "3.875", "35.5", "70.0"):
            self.assertFalse(_figure_in(figure, text), f"{figure} is in the security log:\n{text}")
        new_errors = frappe.get_all("Error Log", fields=["error", "method"], limit=50,
                                    order_by="creation desc")[:max(0, frappe.db.count("Error Log") - errors_before)]
        for row in new_errors:
            for figure in ("77.5", "88.75", "3.875"):
                logged = (row.error or "") + (row.method or "")
                self.assertFalse(_figure_in(figure, logged), f"{figure} is in the Error Log:\n{logged}")

    def test_ops_36_a_failed_recalculation_is_visible_in_the_error_log_without_a_figure(self):
        win = self.goal("Win 10 new accounts", self.SALES)
        accounts = self.measure(win, "New accounts signed", 10)
        row = self.log(accounts, 8)
        before = frappe.db.count("Error Log", {"method": "KRA figure not recalculated"})
        with mock.patch.object(kra_scoring, "recalculate_objective", side_effect=RuntimeError("boom 80")):
            self.decide(accounts, row)   # the approval itself is not stopped
        self.assertEqual(frappe.db.get_value("KPI Progress Log", row, "approval_status"), "Approved")
        logged = frappe.get_all("Error Log", filters={"method": "KRA figure not recalculated"}, fields=["error"],
                                order_by="creation desc", limit=1)
        self.assertEqual(frappe.db.count("Error Log", {"method": "KRA figure not recalculated"}), before + 1)
        self.assertTrue(logged[0].error.startswith(f"KPI {accounts.name} {win.name}"))   # documents named, no figure
