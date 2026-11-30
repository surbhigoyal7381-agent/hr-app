"""ALV-502, independent proof (test engineer, not the author).

Each case asks every surface the same question about the same day and compares
the answers with what the pay engine stored (`alvoraa_late_arrival`): the month
page, People trends, the team list, HR's home figure and the today banner.
"""

import unittest

import frappe
from frappe.utils import getdate

from alvoraa_portal import attendance_analytics as aa
from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import org_figures as of
from alvoraa_portal.day_marks import marks_today
from alvoraa_portal.tests.test_grace_one_rule_alv502 import GraceCase
from alvoraa_portal.tests.test_late_minutes_017 import SHIFT


class EverySurface(GraceCase):

	def ask(self, emp, email, i, att):
		"""The five screens and the stored pay verdict, for the day d(i)."""
		date = self.d(i)
		frappe.set_user(email)
		month_day = self.my_day(email, i)
		y, m = self.ym(i)
		month_total = ac.month(y, m)["totals"]["late_days"]
		frappe.set_user("Administrator")
		per, _w, _m = aa._analyse([emp], date, date, 30)
		team = [r for r in ac.team_days(from_date=date, to_date=date, employee=emp)["rows"]
		        if r["employee"] == emp]
		figs = of.attendance_figures(of.Scope((self.company,), None), date, date)
		shift = {"name": SHIFT, "start": "09:30:00", "end": "18:30:00"}
		banner = marks_today(emp, {"company": self.company}, shift, [], date)
		return {
			"month": bool(month_day["is_late"]), "month_total": month_total,
			"trends": per[emp]["late"], "team": [bool(r["late"]) for r in team],
			"home": figs["late"], "banner_until": banner["on_time_until"],
			"pay": frappe.db.get_value("Attendance", att, "alvoraa_late_arrival"),
		}

	def assertAll(self, got, late, until):
		want = 1 if late else 0
		self.assertEqual(
			(int(got["month"]), got["month_total"], got["trends"], got["home"], int(got["pay"] or 0)),
			(want, want, want, want, want), got)
		self.assertEqual(got["team"], [bool(want)], got)
		self.assertEqual(got["banner_until"], until, got)


class TheDtcCase(EverySurface):

	def test_rule_set_6_unticked_shift_4_minutes_is_not_late_anywhere(self):
		self.rule_set(grace=6)
		emp, email = self.person_of_type("G502IDtc4", "Permanent")
		att = self.arrive(emp, 3, "09:34", late_entry=1)   # Frappe's flag says late
		self.assertAll(self.ask(emp, email, 3, att), late=False, until="09:36")

	def test_rule_set_6_unticked_shift_7_minutes_is_late_everywhere(self):
		self.rule_set(grace=6)
		emp, email = self.person_of_type("G502IDtc7", "Permanent")
		att = self.arrive(emp, 3, "09:37")
		self.assertAll(self.ask(emp, email, 3, att), late=True, until="09:36")


class TheCategoryOverride(EverySurface):

	def test_category_10_over_rule_set_6_eight_minutes_is_not_late_anywhere(self):
		self.rule_set(grace=6, categories=[{"category": "Contract", "grace_minutes": 10}])
		emp, email = self.person_of_type("G502ICat", "Contract")
		att = self.arrive(emp, 3, "09:38", late_entry=1)
		self.assertAll(self.ask(emp, email, 3, att), late=False, until="09:40")

	def test_category_10_beats_a_ticked_shift_of_3_eight_minutes_is_not_late_anywhere(self):
		"""The order itself: category first, even over a shift that sets its own."""
		self.rule_set(grace=6, categories=[{"category": "Contract", "grace_minutes": 10}])
		self.shift_is(3, ticked=True)
		emp, email = self.person_of_type("G502ICatS", "Contract")
		att = self.arrive(emp, 3, "09:38")
		self.assertAll(self.ask(emp, email, 3, att), late=False, until="09:40")

	def test_same_eight_minutes_for_a_permanent_employee_is_late(self):
		"""Control: proves the case above passes because of the category."""
		self.rule_set(grace=6, categories=[{"category": "Contract", "grace_minutes": 10}])
		emp, email = self.person_of_type("G502ICtl", "Permanent")
		att = self.arrive(emp, 3, "09:38")
		self.assertAll(self.ask(emp, email, 3, att), late=True, until="09:36")


class ATickedShift(EverySurface):

	def test_ticked_shift_grace_3_over_rule_set_6_four_minutes_is_late_and_pay_agrees(self):
		self.rule_set(grace=6)
		self.shift_is(3, ticked=True)
		emp, email = self.person_of_type("G502ITick", "Permanent")
		att = self.arrive(emp, 3, "09:34")
		self.assertAll(self.ask(emp, email, 3, att), late=True, until="09:33")


class NoRuleSet(EverySurface):

	def test_unticked_shift_grace_6_four_minutes_is_not_late(self):
		self.shift_is(6, ticked=False)
		emp, email = self.person("G502INoRs")
		att = self.arrive(emp, 3, "09:34", late_entry=1)
		got = self.ask(emp, email, 3, att)
		self.assertEqual((got["month"], got["trends"], got["team"], got["banner_until"]),
		                 (False, 0, [False], "09:36"), got)

	def test_no_shift_grace_uses_the_organisation_default(self):
		frappe.db.set_default(aa.LATE_GRACE_KEY, "5")
		emp, email = self.person("G502IOrg")
		inside = self.arrive(emp, 3, "09:34")     # 4 min, default 5
		outside = self.arrive(emp, 4, "09:37")    # 7 min
		a, b = self.ask(emp, email, 3, inside), self.ask(emp, email, 4, outside)
		self.assertEqual((a["month"], a["trends"], a["team"], a["banner_until"]),
		                 (False, 0, [False], "09:35"), a)
		self.assertEqual((b["month"], b["trends"], b["team"]), (True, 1, [True]), b)

	@unittest.expectedFailure
	def test_DEFECT_home_figure_follows_the_shifts_grace_without_a_rule_set(self):
		"""KNOWN DEFECT (found by the test engineer, 30 Nov 2026). With no rule set
		nothing is stored by the engine, so the HR home figure falls back to
		Frappe's own flag, which knows only a TICKED shift. Seven minutes late on
		an unticked shift with grace 6 is late on the month page and in trends, and
		not late on the home figure. Delete expectedFailure when it is fixed."""
		self.shift_is(6, ticked=False)
		emp, email = self.person("G502IHome")
		att = self.arrive(emp, 3, "09:37")          # late_entry=0: Frappe knows no unticked grace
		self.assertTrue(self.ask(emp, email, 3, att)["month"])
		self.assertEqual(self.ask(emp, email, 3, att)["home"], 1)


class NobodyIsShownMore(EverySurface):

	def test_an_employee_sees_only_their_own_month_and_a_manager_only_reports(self):
		self.rule_set(grace=6)
		boss, boss_mail = self.person("G502IBoss")
		mine, mine_mail = self.person("G502IMine")
		peer, peer_mail = self.person("G502IPeer")
		frappe.db.set_value("Employee", mine, "reports_to", boss)
		for e in (mine, peer):
			self.arrive(e, 3, "09:40")
		date = self.d(3)
		# manager: team list holds the report, never the peer
		frappe.set_user(boss_mail)
		who = {r["employee"] for r in ac.team_days(from_date=date, to_date=date)["rows"]}
		self.assertEqual(who, {mine})
		# manager asking for the peer by name is refused, not answered
		with self.assertRaises(frappe.PermissionError):
			ac.team_days(from_date=date, to_date=date, employee=peer)
		# plain employee with no reports gets nobody, and cannot open a peer's month
		frappe.set_user(peer_mail)
		self.assertTrue(ac.team_days(from_date=date, to_date=date).get("nobody"))
		y, m = self.ym(3)
		ac.month(y, m)                       # their own month opens
		with self.assertRaises(frappe.PermissionError):
			ac.month(y, m, employee=mine)
