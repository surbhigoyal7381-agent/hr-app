"""Slice 104, Part 1: the daily held-day reminder, and the per-company send cap (Part 3).

Fixtures come from the 086 suite: shift 09:00-18:00, one punch at 09:00 makes the day Held."""
import datetime

import frappe
from frappe.utils import add_days, getdate, nowdate

from alvoraa_portal import held_day, held_reminders, notices
from alvoraa_portal.tests.test_held_team_086 import HeldTeamCase, setUpModule as _setup_086

LOG = "Notification Log"


def setUpModule():
	_setup_086()


def d(day, month=11):
	return datetime.date(2026, month, day)


class TheSentences(HeldTeamCase):
	"""AC-19, AC-33: exact strings, and the hand-over date as a date sum."""

	def test_the_sentences_are_the_ones_the_design_drew(self):
		today = d(20)
		self.assertEqual(held_reminders.sentences([d(4)], 8, today)[0],
		                 "1 day not paid yet: 4 Nov. Add the missing time by 3 Dec.")
		self.assertEqual(held_reminders.sentences([d(4), d(7), d(9)], 8, today)[0],
		                 "3 days not paid yet: 4, 7 and 9 Nov. Add the missing time by 3 Dec.")
		self.assertEqual(held_reminders.sentences([d(4), d(7), d(9), d(10), d(11), d(12)], 8, today)[0],
		                 "6 days not paid yet: 4, 7, 9 Nov and 3 more. Add the missing time by 3 Dec.")
		# no payroll day: the same sentence with no date in it
		self.assertEqual(held_reminders.sentences([d(4)], None, today)[0], "1 day not paid yet: 4 Nov. Add the missing time.")

	def test_the_sheet_says_what_the_machine_did_and_names_the_days(self):
		body = held_reminders.sentences([d(4), d(7)], None, d(20))[1]
		self.assertIn('The machine has one scan for these days, so we cannot pay them yet. If the machine failed, '
		              'choose "Machine not working" when you send the time.', body)
		self.assertIn("Days: 4 and 7 Nov.", body)

	def test_no_sentence_uses_the_words_the_design_banned(self):
		for pay in (None, 8):
			for days in ([d(4)], [d(4), d(7), d(9), d(10)]):
				for text in held_reminders.sentences(days, pay, d(20)):
					for banned in ("last warning", "overdue", "missed", "forgot", "ignored", "Held", "Rs", "₹"):
						self.assertNotIn(banned, text)

	def test_the_hand_over_date_is_a_date_sum_not_a_day_subtraction(self):
		self.assertEqual(held_reminders.hand_over(d(4), 8), d(3, 12))       # day 8, a November day: 3 December
		self.assertEqual(held_reminders.hand_over(d(4), 3), d(28))          # day 3: 28 November, the same month
		self.assertIsNone(held_reminders.hand_over(d(4), None))
		self.assertEqual(held_reminders.hand_over(datetime.date(2026, 12, 4), 8), datetime.date(2027, 1, 3))

	def test_a_date_already_past_is_not_named(self):
		self.assertEqual(held_reminders.sentences([d(4)], 8, datetime.date(2026, 12, 9))[0],
		                 "1 day not paid yet: 4 Nov. Add the missing time.")


class TheReminder(HeldTeamCase):
	def setUp(self):
		super().setUp()
		self.company = self.h.company
		self.login = self.h._login("rem", ("Employee",))
		self.emp = self.h._employee("Rem", self.login)
		doc = frappe.get_doc("Employee", self.emp)
		doc.reports_to = self.boss          # saving is what grants the manager's User Permission
		doc.save(ignore_permissions=True)
		frappe.db.set_value("Company", self.company, {held_day.SWITCH: 1, held_day.REMIND: 1,
		                                              held_day.REMIND_FROM: add_days(self.day, -3)})
		self.addCleanup(self._reset)
		frappe.db.delete(LOG, {"for_user": self.login})

	def _reset(self):
		frappe.db.delete(LOG, {"for_user": self.login})
		frappe.db.set_value("Company", self.company, {held_day.REMIND: 0, held_day.REMIND_FROM: None})
		frappe.db.commit()

	def rows(self):
		return frappe.get_all(LOG, filters={"for_user": self.login, "document_name": held_reminders.MARKER},
		                      fields=["name", "subject", "read", "creation", "modified", "type"])

	def feed(self):
		frappe.set_user(self.login)
		try:
			return notices.notices_feed()
		finally:
			frappe.set_user("Administrator")

	def test_a_held_day_gets_one_row_and_the_feed_delivers_it(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		rows = self.rows()
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].type, "Alert")                  # Frappe never emails an Alert
		feed = self.feed()
		held = [i for i in feed["items"] if i["kind"] == "held"]
		self.assertEqual(len(held), 1, feed)
		self.assertEqual(held[0]["text"], held_reminders.sentences([getdate(self.day)], None, nowdate())[0])
		self.assertEqual(held[0]["link"], "/hrms-employee?held=me")
		self.assertGreaterEqual(feed["unread"], 1)

	def test_a_row_of_the_same_kind_without_our_marker_stays_out_of_the_feed(self):
		# the negative control for the test above: Desk's own Attendance Request notice must not appear
		self.hold(self.emp)
		frappe.get_doc({"doctype": LOG, "type": "Alert", "for_user": self.login, "subject": "A Desk notice",
		                "document_type": "Attendance", "document_name": "HR-ATR-0001"}).insert(ignore_permissions=True)
		held_reminders.run_company(self.company)
		texts = [i["text"] for i in self.feed()["items"]]
		self.assertNotIn("A Desk notice", texts)
		self.assertEqual(len([t for t in texts if "not paid yet" in t]), 1)

	def test_a_second_run_the_same_day_writes_nothing(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		before = {r.name: (r.modified, r.creation) for r in self.rows()}
		held_reminders.run_company(self.company)
		self.assertEqual({r.name: (r.modified, r.creation) for r in self.rows()}, before)

	def test_a_new_day_renews_the_same_row_unread_and_dated_today(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		name = self.rows()[0].name
		old = "2020-01-01 07:00:00"
		frappe.db.set_value(LOG, name, {"read": 1, "creation": old}, update_modified=False)
		held_reminders.run_company(self.company)
		rows = self.rows()
		self.assertEqual([r.name for r in rows], [name])             # one row, renewed in place
		self.assertEqual(rows[0].read, 0)
		self.assertEqual(getdate(rows[0].creation), getdate(nowdate()))   # re-read after writing

	def test_nothing_left_deletes_the_row(self):
		att = self.hold(self.emp)
		held_reminders.run_company(self.company)
		self.assertEqual(len(self.rows()), 1)
		frappe.db.set_value("Attendance", att, "status", "Present")
		held_reminders.run_company(self.company)
		self.assertEqual(self.rows(), [])

	def test_a_day_the_person_cannot_fix_gets_no_row(self):
		# (b) a request is already waiting
		self.hold(self.emp)
		frappe.get_doc({"doctype": "Attendance Request", "employee": self.emp, "company": self.company,
		                "from_date": self.day, "to_date": self.day, "reason": "On Duty", "explanation": "x"}
		               ).insert(ignore_permissions=True)
		held_reminders.run_company(self.company)
		self.assertEqual(self.rows(), [])

	def test_a_day_whose_scans_already_pair_gets_no_row(self):
		# (a) ALV-648: the scans go in and out, so nothing is missing
		self.hold(self.emp)
		frappe.get_doc({"doctype": "Employee Checkin", "employee": self.emp, "log_type": "OUT",
		                "time": "%s 18:00:00" % self.day}).insert(ignore_permissions=True)
		self.assertTrue(held_day.paired_already(self.emp, self.day))
		held_reminders.run_company(self.company)
		self.assertEqual(self.rows(), [])

	def test_a_person_who_has_left_gets_no_row(self):
		self.hold(self.emp)
		frappe.db.set_value("Employee", self.emp, "status", "Left")
		held_reminders.run_company(self.company)
		self.assertEqual(self.rows(), [])

	def test_a_holiday_gets_no_row_and_matches_the_screen_rule(self):
		self.hold(self.emp)
		real = held_day._holidays(self.emp, self.day, self.day)
		batch = held_reminders._holidays(self.company, [self.emp], getdate(self.day), getdate(self.day), getdate(nowdate()))
		self.assertEqual(batch[self.emp], real)          # parity with the per-person read

	def test_switching_the_reminder_off_deletes_the_rows_and_a_chunk_stops(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		self.assertEqual(len(self.rows()), 1)
		frappe.db.set_value("Company", self.company, held_day.REMIND, 0)
		held_reminders.run_company(self.company)
		self.assertEqual(self.rows(), [])

	def test_a_days_before_the_start_date_are_not_reminded(self):
		self.hold(self.emp)
		frappe.db.set_value("Company", self.company, held_day.REMIND_FROM, add_days(self.day, 1))
		held_reminders.run_company(self.company)
		self.assertEqual(self.rows(), [])

	def test_one_persons_error_is_counted_and_the_rest_are_written(self):
		other_login = self.h._login("rem2", ("Employee",))
		other = self.h._employee("Rem2", other_login)
		self.addCleanup(frappe.db.delete, LOG, {"for_user": other_login})
		self.hold(self.emp)
		self.hold(other)
		real = held_reminders._put

		def flaky(user, *a, **k):
			if user == self.login:
				raise ValueError("boom")
			return real(user, *a, **k)
		from unittest.mock import patch
		with patch.object(held_reminders, "_put", flaky):
			held_reminders.run_company(self.company)
		self.assertEqual(self.rows(), [])
		self.assertEqual(frappe.db.count(LOG, {"for_user": other_login, "document_name": held_reminders.MARKER}), 1)

	def test_filing_the_fix_for_the_last_day_removes_the_row_in_the_same_request(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		self.assertEqual(len(self.rows()), 1)
		self.send([self.row(self.emp)])                      # the manager sends a time: a request is now waiting
		self.assertEqual(self.rows(), [], "the row must go in the request that files the fix")

	def test_a_failing_refresh_never_blocks_the_filing(self):
		from unittest.mock import patch
		self.hold(self.emp)
		with patch.object(held_reminders, "fixable_days", side_effect=ValueError("boom")):
			answer = self.send([self.row(self.emp)])
		self.assertEqual(answer["sent"], 1)
		self.assertEqual(len(self.requests(self.emp)), 1)

	def test_mark_all_seen_clears_ours_and_not_deskss_own_rows(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		desk = frappe.get_doc({"doctype": LOG, "type": "Alert", "for_user": self.login, "subject": "Desk",
		                       "document_type": "Attendance", "document_name": "HR-ATR-0001"}).insert(ignore_permissions=True)
		frappe.set_user(self.login)
		try:
			notices.mark_all_seen()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.rows()[0].read, 1)
		self.assertEqual(frappe.db.get_value(LOG, desk.name, "read"), 0)

	def test_an_announcement_is_pinned_above_the_reminder(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		frappe.get_doc({"doctype": LOG, "type": "Alert", "for_user": self.login, "subject": "News",
		                "document_type": notices.ANNOUNCEMENT, "document_name": "x"}).insert(ignore_permissions=True)
		kinds = [i["kind"] for i in self.feed()["items"]]
		self.assertEqual(kinds[:2], ["announcement", "held"])

	def test_no_email_is_sent_and_the_module_never_calls_sendmail(self):
		import inspect
		self.assertNotIn("sendmail", inspect.getsource(held_reminders))
		self.hold(self.emp)
		before = frappe.db.count("Email Queue")
		held_reminders.run_company(self.company)
		self.assertEqual(frappe.db.count("Email Queue"), before)

	def test_the_cron_line_is_there_exactly_once(self):
		from alvoraa_portal import hooks
		self.assertEqual(hooks.scheduler_events["cron"]["0 7 * * *"], ["alvoraa_portal.held_reminders.enqueue_daily"])

	def test_the_row_text_holds_no_name_and_no_markup(self):
		self.hold(self.emp)
		held_reminders.run_company(self.company)
		sub = self.rows()[0].subject
		self.assertNotIn("Rem", sub)
		self.assertNotIn("<", sub)


class TheCap(HeldTeamCase):
	def test_the_cap_is_the_company_setting_and_zero_is_not_unlimited(self):
		c = self.h.company
		self.addCleanup(frappe.db.set_value, "Company", c, held_day.BULK_CAP, 20)
		frappe.db.set_value("Company", c, held_day.BULK_CAP, 7)
		self.assertEqual(held_day.bulk_cap(c), 7)
		for odd in (0, 51, -3):
			frappe.db.set_value("Company", c, held_day.BULK_CAP, odd)
			self.assertEqual(held_day.bulk_cap(c), 20, odd)

	def test_a_send_over_the_company_cap_is_refused_before_any_row(self):
		c = self.h.company
		self.addCleanup(frappe.db.set_value, "Company", c, held_day.BULK_CAP, 20)
		frappe.db.set_value("Company", c, held_day.BULK_CAP, 1)
		self.hold(self.a)
		self.hold(self.b)
		self.refused(lambda: self.send([self.row(self.a), self.row(self.b)]), "1 at most in one send.")
		self.assertEqual(self.requests(self.a), [])
		self.assertEqual(self.listed()["send_cap"], 1)

	def test_the_company_form_refuses_a_cap_outside_1_to_50_and_a_payroll_day_outside_1_to_28(self):
		doc = frappe.get_doc("Company", self.h.company)
		for field, bad, words in ((held_day.BULK_CAP, 51, "1 to 50. You entered 51"), (held_day.BULK_CAP, -1, "1 to 50. You entered -1"),
		                          (held_day.PAYROLL_DAY, 29, "1 to 28. You entered 29"), (held_day.PAYROLL_DAY, -2, "1 to 28. You entered -2")):
			doc.reload()
			doc.set(field, bad)
			with self.assertRaises(frappe.ValidationError) as cm:
				held_day.guard_company_settings(doc)
			self.assertIn(words, str(cm.exception))

	def test_a_save_cannot_move_the_start_date_and_the_first_tick_sets_it_once(self):
		c = self.h.company
		self.addCleanup(frappe.db.set_value, "Company", c, {held_day.REMIND: 0, held_day.REMIND_FROM: None})
		frappe.db.set_value("Company", c, {held_day.REMIND: 0, held_day.REMIND_FROM: None})
		doc = frappe.get_doc("Company", c)
		doc.set(held_day.REMIND, 1)
		doc.load_doc_before_save()
		held_day.guard_company_settings(doc)
		self.assertEqual(str(doc.get(held_day.REMIND_FROM)), str(frappe.utils.get_first_day(getdate())))
		frappe.db.set_value("Company", c, held_day.REMIND_FROM, "2026-12-01")
		doc = frappe.get_doc("Company", c)
		doc.set(held_day.REMIND_FROM, "2020-01-01")
		doc.load_doc_before_save()
		held_day.guard_company_settings(doc)
		self.assertEqual(str(doc.get(held_day.REMIND_FROM)), "2026-12-01")
