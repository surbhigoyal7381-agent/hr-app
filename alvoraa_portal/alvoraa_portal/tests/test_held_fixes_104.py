"""Slice 104, the fixes of 12 Dec 2026: the reminder job's log line is really written (PRIV-7, the ALV-391
trap), HR's list row says when nobody on the portal will chase a held day (AC-35), and HR's Approve message
for a day paid on a draft slip (AC-48).

Frappe starts every logger at ERROR in our images, so a bare `.info` is thrown away. The log test reads the
bytes of the file the handlers write to, never "the call was made"."""
import logging
import os
import re
from unittest.mock import patch

import frappe
from frappe.utils import getdate

from alvoraa_portal import held_day, held_reminders, punch_fix
from alvoraa_portal.tests import test_held_reminders_104 as t
from alvoraa_portal.tests import test_punch_fix_087 as p87

REQUEST = "Attendance Request"


def setUpModule():
	t.setUpModule()
	punch_fix.after_migrate()
	frappe.clear_cache()


class TheJobsLogLine(t.ReminderBase):
	def _files(self):
		logger = frappe.logger("held_reminders", allow_site=True)
		return [h.baseFilename for h in logger.handlers if getattr(h, "baseFilename", None)]

	def test_one_counts_line_reaches_the_log_file_and_names_nobody_PRIV7(self):
		self.hold(self.emp)
		# What a real image starts with: the logger at ERROR.
		frappe.logger("held_reminders", allow_site=True).setLevel(logging.ERROR)
		files = self._files()
		self.assertTrue(files, "the logger has a file handler")
		start = {f: os.path.getsize(f) if os.path.exists(f) else 0 for f in files}
		held_reminders.run_company(self.company)
		for h in frappe.logger("held_reminders", allow_site=True).handlers:
			h.flush()
		for f in files:
			with open(f, "rb") as fh:
				fh.seek(start[f])
				lines = fh.read().decode("utf-8", "replace").splitlines()
			mine = [l for l in lines if "company=%s " % self.company in l]
			self.assertEqual(len(mine), 1, "%s gained %r" % (f, lines))
			self.assertRegex(mine[0], r"written \d+, renewed \d+, kept \d+, deleted \d+, failed \d+, told \d+$")
			for personal in (self.login, self.emp, self.boss, "Rem"):
				self.assertNotIn(personal, mine[0], "the line must carry counts only")


def as_user(user, fn, *a, **k):
	frappe.set_user(user)
	try:
		return fn(*a, **k)
	finally:
		frappe.set_user("Administrator")


class NoEmployeeRecord(t.ReminderBase):
	def test_a_login_with_no_employee_record_asking_for_somebody_is_refused_and_logged_AC3(self):
		"""The third refusal branch in `_subject`: same class as a colleague asking, so it writes the same line."""
		from alvoraa_portal import attendance_correction as ac
		from alvoraa_portal.tests.test_held_qa_104 import _security_lines
		self.hold(self.emp)
		stray = self.h._login("stray", ("Employee",))             # a login that is linked to nobody
		refused, lines = _security_lines(lambda: as_user(stray, ac.held_months, employee=self.emp))
		self.assertTrue(refused)
		mine = [l for l in lines if "SEC-17" in l and "attendance_correction._subject" in l]
		self.assertEqual(len(mine), 1, lines)
		self.assertNotIn(self.emp, mine[0], "the line names no employee")


class NoSupervisorMark(t.ReminderBase):
	"""AC-35: the server tells HR's list which held days nobody on the portal will chase."""

	def _row(self, user, employee):
		from alvoraa_portal import attendance_correction as ac
		got = as_user(user, ac.team_days, from_date=self.day, to_date=self.day, employee=employee, only="held")
		self.assertEqual(len(got["rows"]), 1, got["rows"])
		return got["rows"][0]

	def test_hr_is_told_which_held_day_has_nobody_on_the_portal_to_chase_it_AC35(self):
		self.hold(self.emp)                                      # reports to the boss, who has a login: control
		self.assertIs(self._row(self.hr, self.emp)["no_supervisor"], False, "control: a reachable supervisor")
		nobody = self.h._employee("Nob")                         # no reports_to
		self.hold(nobody)
		self.assertIs(self._row(self.hr, nobody)["no_supervisor"], True, "no reports_to")
		no_login = self.person("Nolo", boss=self.h._employee("Bnl"))     # supervisor has no login
		self.hold(no_login)
		self.assertIs(self._row(self.hr, no_login)["no_supervisor"], True, "supervisor without a login")
		frappe.db.set_value("Employee", self.boss, "status", "Left")
		self.assertIs(self._row(self.hr, self.emp)["no_supervisor"], True, "supervisor who has left")

	def test_a_manager_does_not_get_the_mark_AC35(self):
		self.hold(self.emp)
		self.assertNotIn("no_supervisor", self._row(self.boss_email, self.emp))


class ApproveMessage(p87.PunchFixCase):
	"""AC-48, the draft-slip sentence only. The server picks it; the two final-slip sentences name an arrear
	and are not built."""

	def _month(self):
		return getdate(self.day).strftime("%B")

	def test_a_held_day_paid_on_a_draft_slip_gets_the_sentence_AC48(self):
		att, _n = self.held_three()
		req = self.fix("12:40")
		with patch.object(held_day, "refresh_draft_slip", return_value="refreshed"):
			out = self.decide(req)
		self.assertEqual(out["slip_note"], "Approved. The day is paid on %s's slip, which is still a draft." % self._month())

	def test_no_draft_slip_no_sentence_AC48(self):
		att, _n = self.held_three()
		req = self.fix("12:40")
		with patch.object(held_day, "refresh_draft_slip", return_value="none"):
			self.assertNotIn("slip_note", self.decide(req))

	def test_a_final_slip_gets_no_draft_sentence_and_keeps_its_old_flag_AC48(self):
		att, _n = self.held_three()
		req = self.fix("12:40")
		with patch.object(held_day, "is_in_final_slip", return_value=True):
			out = self.decide(req)
		self.assertTrue(out["slip_final"])
		self.assertNotIn("slip_note", out)

	def test_a_day_that_was_not_held_gets_no_sentence_even_with_a_draft_slip_AC48(self):
		att, names = self.day_of([("09:00", "IN"), ("18:00", "OUT")])      # a paired day, not held
		req = self.fix("17:30", aside=[names[1]])                         # moves the leaving scan: still paired
		with patch.object(held_day, "refresh_draft_slip", return_value="refreshed"):
			out = self.decide(req)
		# control: the approval really ran the branch that could have added the sentence
		self.assertEqual(out.get("day_status"), "Present", out.get("day_status"))
		self.assertEqual(frappe.flags.get("held_slip"), "refreshed")
		self.assertEqual(frappe.db.get_value(REQUEST, req, "alvoraa_for_held_day"), 0)
		self.assertNotIn("slip_note", out)


class ToastPin(t.ReminderBase):
	def test_the_approve_toast_shows_the_servers_sentence_and_the_row_says_no_supervisor_AC48_AC35(self):
		"""A pin, so a bad merge that drops either line fails. It looks inside the real functions, not at a comment."""
		with open(os.path.join(frappe.get_app_path("alvoraa_portal"), "public", "js", "ess", "portal.js"), encoding="utf-8") as fh:
			src = fh.read()
		toast = src[src.index("function apToast("):]
		toast = toast[:toast.index("\n}\n")]
		self.assertIn("return res.slip_note;", toast)
		day = src[src.index("function trDay("):]
		day = day[:day.index("\n}\n")]
		self.assertIn('bits.push(drT("No supervisor on the portal"))', day)
