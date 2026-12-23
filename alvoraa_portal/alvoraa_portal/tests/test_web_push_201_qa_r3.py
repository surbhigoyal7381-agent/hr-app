"""Slice 201 (ALV-764), round 3, tester's file. Made-up people only (the grooming-066 world).

A: Mark left through the REAL Employee save, on the code rebased onto slice 197's change to the same save.
   Slice 197 moved `update_user_status` into try/finally. `update_user_status` switches the login off, and when a
   person is signed in Frappe signs them out and COMMITS in the middle of the save. These tests stand in for
   that sign-out the way slice 197's own tests do (a Sessions row and a login manager that calls
   `clear_sessions`). They COMMIT, so `Base.tearDown` (clean + commit) puts back what they changed.
"""

from datetime import date
from unittest import mock

import frappe
from erpnext.setup.doctype.employee.employee import Employee

from alvoraa_portal import web_push
from alvoraa_portal.tests.test_grooming_066 import P, setUpModule, tearDownModule, user  # noqa: F401 (the world)
from alvoraa_portal.tests.test_web_push_201 import Base, as_user


class QaMarkLeftKeepsNoPushState(Base):
	def setUp(self):
		super().setUp()
		self.on()
		self.addCleanup(self.undo)
		self.address = self.subscribe("Rahul")
		with as_user("Rahul"):
			web_push.state(quiet=1)                     # a "Not now" is present
		self.login = user("Rahul")
		self.assertTrue(self.rows("Rahul"), "control: a subscription is present")
		self.assertTrue(frappe.defaults.get_user_default(web_push.QUIET, self.login), "control: Not now is present")
		frappe.db.commit()                              # so a rollback inside a test goes back to "subscribed"

	def undo(self):
		frappe.set_user("Administrator")
		frappe.local.login_manager = None
		frappe.db.sql("delete from tabSessions where user=%s", self.login)
		frappe.db.commit()

	def sign_in_the_stand_in_way(self):
		"""A live session row, and the same sign-out call Frappe's login manager makes (it commits)."""
		frappe.db.sql("insert into tabSessions (user, sid, sessiondata, lastupdate, status) "
		              "values (%s, %s, '{}', now(6), 'Active')", (self.login, "s201r3"))
		frappe.db.commit()
		from frappe.sessions import clear_sessions
		frappe.local.login_manager = mock.Mock(logout=lambda user=None: clear_sessions(user=user, force=True))

	def sessions(self):
		return frappe.db.sql("select count(*) from tabSessions where user=%s", self.login)[0][0]

	def leaving(self):
		doc = frappe.get_doc("Employee", P["Rahul"])
		doc.status, doc.relieving_date = "Left", date.today()
		return doc

	def quiet(self):
		return frappe.defaults.get_user_default(web_push.QUIET, self.login)

	# -- the whole save works, and both pieces of push state are gone -------------------------------------
	def test_marking_left_with_no_session_removes_the_subscription_and_the_not_now_and_the_save_succeeds(self):
		self.leaving().save(ignore_permissions=True)                       # must not raise
		self.assertEqual(frappe.db.get_value("Employee", P["Rahul"], "status"), "Left")
		self.assertEqual(self.rows("Rahul"), [])
		self.assertFalse(self.quiet())

	def test_marking_left_with_a_live_session_the_mid_save_commit_does_not_stop_the_removal(self):
		self.sign_in_the_stand_in_way()
		self.assertEqual(self.sessions(), 1, "control")
		self.leaving().save(ignore_permissions=True)
		self.assertEqual(self.sessions(), 0, "control: the sign-out ran, so Frappe committed mid-save")
		self.assertEqual(frappe.db.get_value("Employee", P["Rahul"], "status"), "Left")
		self.assertEqual(frappe.db.get_value("User", self.login, "enabled"), 0, "control: ERPNext switched the login off")
		frappe.db.commit()                                                 # what a successful web request does at its end
		self.assertEqual(self.rows("Rahul"), [], "the subscription is gone")
		self.assertFalse(self.quiet(), "the Not now is gone")

	# -- a save that fails part-way ------------------------------------------------------------------------
	def test_a_save_that_fails_after_the_sign_out_commit_leaves_left_and_a_stale_row_but_never_a_push(self):
		"""What is left: Frappe's sign-out committed Left and the login-off; the later step raised, so our Employee
		hook never ran and the row (and Not now) are still there. The row is harmless: it is not eligible, and the
		next check deletes it."""
		self.sign_in_the_stand_in_way()
		with mock.patch.object(Employee, "reset_employee_emails_cache", side_effect=RuntimeError("late")):
			with self.assertRaises(RuntimeError):
				self.leaving().save(ignore_permissions=True)
		frappe.db.rollback()                                               # what the web request does on an error
		self.assertEqual(frappe.db.get_value("Employee", P["Rahul"], "status"), "Left", "durable: committed mid-save")
		self.assertEqual(len(self.rows("Rahul")), 1, "STALE ROW REMAINS (the hook never ran)")
		self.assertEqual(web_push.eligible([self.login]), {}, "but nobody can push to it")
		web_push._drop_unqualified([self.login])                          # what the next check does for this chunk
		self.assertEqual(self.rows("Rahul"), [], "the next check removes it")

	def test_a_save_that_fails_with_no_session_rolls_back_everything_and_keeps_the_subscription(self):
		with mock.patch.object(Employee, "reset_employee_emails_cache", side_effect=RuntimeError("late")):
			with self.assertRaises(RuntimeError):
				self.leaving().save(ignore_permissions=True)
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value("Employee", P["Rahul"], "status"), "Active")
		self.assertEqual(len(self.rows("Rahul")), 1, "still Active, still subscribed: one consistent state")
		self.assertTrue(self.quiet())


# ═════════════════════════════════════════════════════════════════════════════
# Probes the engineer did not write (round 3). Same shapes as the real thing: real notices, real rows.
# ═════════════════════════════════════════════════════════════════════════════

from unittest.mock import patch  # noqa: E402

from alvoraa_portal.tests.test_grooming_066 import OFF  # noqa: E402
from alvoraa_portal.tests.test_web_push_201 import SUB, CheckBase, address, day_at  # noqa: E402

PEOPLE = ("Rahul", "Ravi", "Sunil")      # sorted by login: rahul, ravi, sunil


class QaRound3Probes(CheckBase):
	def _news(self, people=PEOPLE):
		for first in people:
			self.notice(first, day_at(10, 1), name="R3-" + first)

	def pushed(self):
		return {frappe.db.get_value(SUB, web_push._name(u), "user") for u, _h in self.fake.calls}

	def errors_since(self, since):
		return frappe.get_all("Error Log", filters={"creation": [">=", since]}, fields=["method", "error", "metadata"])

	# -- the resume key ---------------------------------------------------------------------------------
	def test_a_resume_key_naming_nobody_in_the_list_still_covers_everybody_and_is_cleared(self):
		self.baseline(*PEOPLE)
		self._news()
		for stale in ("aaa-nobody@g066.test", "zzz-nobody@g066.test"):     # sorts before all, and after all
			frappe.cache.set_value(web_push.RESUME, stale, expires_in_sec=600)
			self.fake.calls.clear()
			for first in PEOPLE:                                              # put each person back to "has news"
				frappe.db.set_value(SUB, {"user": user(first)}, "last_pushed", day_at(10, 0), update_modified=False)
			self.run_at(10, 5)
			self.assertEqual(self.pushed(), {user(f) for f in PEOPLE}, stale)
			self.assertIsNone(frappe.cache.get_value(web_push.RESUME), stale)

	def test_a_cache_flush_in_the_middle_of_a_run_loses_nothing_and_the_run_ends_clean(self):
		self.baseline(*PEOPLE)
		self._news()
		real, n = web_push._chunk, {"n": 0}

		def flush_after_first(*a, **k):
			n["n"] += 1
			out = real(*a, **k)
			if n["n"] == 1:
				frappe.cache.delete_value(web_push.RESUME)
				for f in PEOPLE:
					frappe.cache.delete_value(web_push.COUNTS, user=user(f))
			return out

		since = frappe.utils.now()
		with patch.object(web_push, "CHUNK", 1), patch.object(web_push, "_chunk", flush_after_first):
			result = self.run_at(10, 5)
		self.assertEqual((result["halt"], self.pushed()), ("", {user(f) for f in PEOPLE}))
		self.assertEqual(self.errors_since(since), [])

	def test_a_flush_between_a_stopped_run_and_the_next_means_start_at_the_top_and_still_covers_everybody(self):
		self.baseline(*PEOPLE)
		self._news()
		real = web_push._halted
		looks = {"n": 0}

		def halted(started, total):
			looks["n"] += 1
			if looks["n"] >= 3:
				total["halt"] = "out_of_time"
				return True
			return real(started, total)

		with patch.object(web_push, "BATCH", 1), patch.object(web_push, "_halted", halted):
			self.run_at(10, 5)
		self.assertIsNotNone(frappe.cache.get_value(web_push.RESUME), "control: a place was stored")
		frappe.cache.delete_value(web_push.RESUME)                         # Redis flushed
		self.run_at(10, 6)
		self.assertEqual(self.pushed(), {user(f) for f in PEOPLE}, "nobody is lost; at worst one is re-tried")

	# -- two runs overlapping -----------------------------------------------------------------------------
	def test_a_second_run_that_starts_while_the_first_is_still_sending_pushes_the_same_person_twice(self):
		"""CHARACTERISATION, not a promise. There is no lock in `run_check`. The only thing that stops two runs is
		Frappe's own one-job-per-event rule for scheduled jobs (read in the stack's Frappe, not run here). So a
		hand-started second run, or a scheduler that lost its job id, repeats a push."""
		self.baseline("Rahul")
		self._news(("Rahul",))
		inner = {"done": False}
		real = web_push._deliver

		def deliver_then_second_run(rows, total):
			out = real(rows, total)
			if not inner["done"]:
				inner["done"] = True
				with patch.object(web_push, "now_datetime", return_value=day_at(10, 5)):
					web_push.run_check()                                   # a second run, before the first has saved
			return out

		with patch.object(web_push, "_deliver", deliver_then_second_run):
			self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 2, "the same news went out twice (nothing stops overlapping runs)")

	# -- a person deleted between runs ----------------------------------------------------------------------
	def test_a_row_whose_person_was_deleted_between_runs_is_removed_and_the_others_are_still_pushed(self):
		self.baseline("Rahul", "Sunil")
		ghost = "ghost-r3@g066.test"
		frappe.db.sql("insert into `tabAlvoraa Push Subscription` (name, user, endpoint, key_id, creation, modified, owner, "
		              "modified_by, docstatus, idx) select %s, %s, %s, key_id, creation, modified, owner, modified_by, 0, 0 "
		              "from `tabAlvoraa Push Subscription` where user=%s limit 1",
		              (web_push._name(address("ghost")), ghost, address("ghost"), user("Rahul")))
		frappe.cache.set_value(web_push.RESUME, ghost, expires_in_sec=600)     # and a resume key that names them
		self.assertTrue(frappe.db.exists(SUB, {"user": ghost}), "control: the ghost row is there")
		self._news(("Rahul", "Sunil"))
		since = frappe.utils.now()
		self.run_at(10, 5)
		self.assertFalse(frappe.db.exists(SUB, {"user": ghost}))
		self.assertEqual(self.pushed(), {user("Rahul"), user("Sunil")})
		self.assertEqual(self.errors_since(since), [])

	# -- the clean-up delete must not fire on a transient error ----------------------------------------------
	def test_a_failing_read_during_the_clean_up_deletes_nothing(self):
		self.baseline(*PEOPLE)
		self._news()
		frappe.db.set_value("User", user("Rahul"), "enabled", 0)                  # one person really is to be cleaned up
		real = frappe.get_all

		def flaky(doctype, *a, **k):
			if doctype == "User" and k.get("pluck") == "name":                          # the clean-up's own read
				raise frappe.QueryTimeoutError("lost connection")
			return real(doctype, *a, **k)

		since = frappe.utils.now()
		with patch("frappe.get_all", flaky):
			result = self.run_at(10, 5)
		self.assertEqual(result["halt"], "error")
		self.assertEqual(len(self.rows()), 3, "no row was deleted on a failed read")
		self.assertEqual([r.method for r in self.errors_since(since)], ["web_push: a check failed"])

	def test_everyone_switched_off_keeps_every_row(self):
		self.baseline(*PEOPLE)
		self._news()
		for c in frappe.get_all("Company", filters={web_push.SWITCH: 1}, pluck="name"):
			frappe.db.set_value("Company", c, web_push.SWITCH, 0)
		frappe.cache.delete_value("alvoraa_web_push_any")
		self.run_at(10, 5)
		self.assertEqual((len(self.rows()), self.fake.calls), (3, []))

	def test_a_person_active_in_two_companies_one_of_them_off_is_not_pushed_but_keeps_the_row(self):
		self.baseline("Rahul")
		self.notice("Rahul", day_at(10, 1), name="R3-two")
		other = frappe.get_doc(frappe.copy_doc(frappe.get_doc("Employee", P["Rahul"])).as_dict())
		other.update({"company": OFF, "employee_name": "Rahul Second", "first_name": "RahulSecond", "naming_series": None,
		              "name": None, "user_id": user("Rahul"), "status": "Active"})
		other.flags.ignore_validate = True
		other.insert(ignore_permissions=True, ignore_mandatory=True)
		self.addCleanup(lambda: (frappe.db.delete("Employee", {"name": other.name}), frappe.db.commit()))
		self.run_at(10, 5)
		self.assertEqual((self.fake.calls, len(self.rows("Rahul"))), ([], 1))

	# -- the per-person catch covers the send and the save too -------------------------------------------------
	def test_one_person_whose_send_step_throws_does_not_stop_the_people_after_them(self):
		"""Was D-20 (P3): the per-person catch wrapped `_decide` only, so a raise in `_deliver` or `_save` ended the run
		at that person on every run. Now the send and the save are inside the same catch: one withheld row (the
		error kind only), and the people after them are pushed."""
		self.baseline(*PEOPLE)
		self._news()
		real = web_push._deliver

		def picky(rows, total):
			if rows and rows[0].user == user("Ravi"):
				raise ValueError("this person's row breaks the send")
			return real(rows, total)

		with patch.object(web_push, "_deliver", picky):
			since = frappe.utils.now()
			self.run_at(10, 5)
			first = self.pushed()
			errors = self.errors_since(since)
			self.fake.calls.clear()
			self.run_at(10, 10)
			second = self.pushed()
		self.assertEqual(first, {user("Rahul"), user("Sunil")}, "Sunil, after Ravi, was reached")
		self.assertEqual([e.method for e in errors], ["web_push: one person skipped"])
		text = "%s %s" % (errors[0].error, errors[0].metadata)
		self.assertIn("ValueError", text)
		for secret in (user("Ravi"), "breaks the send", "https://"):
			self.assertNotIn(secret, text)
		self.assertEqual(second, set(), "Rahul and Sunil are saved; Ravi fails again and is skipped again")


	def test_one_person_whose_save_throws_does_not_stop_the_people_after_them(self):
		"""The same catch covers `_save` (the other half of the step D-20 named)."""
		self.baseline(*PEOPLE)
		self._news()
		real = web_push._save

		def picky(person, rows, decision, now):
			if person == user("Ravi"):
				raise ValueError("this person's row breaks the save")
			return real(person, rows, decision, now)

		with patch.object(web_push, "_save", picky):
			since = frappe.utils.now()
			self.run_at(10, 5)
		self.assertEqual(self.pushed(), {user(f) for f in PEOPLE}, "Ravi was sent to; Sunil, after him, was too")
		self.assertEqual([e.method for e in self.errors_since(since)], ["web_push: one person skipped"])


	def test_a_fault_that_hits_everybody_after_the_send_ends_the_run_after_a_few_skips_and_keeps_the_place(self):
		"""The catch must not turn one systemic fault (a lock, a broken library) into one Error Log row and one repeat
		push for every person on every run: past `SKIP_STOP` people who failed AFTER a push left, the run ends, at the
		place it reached. (Fix round 4: a fault met before any send no longer counts; see test_web_push_201_r4.)"""
		self.baseline(*PEOPLE)
		self._news()

		def boom(person, rows, decision, now):
			raise ValueError("every save breaks")

		with patch.object(web_push, "_save", boom), patch.object(web_push, "SKIP_STOP", 1):
			since = frappe.utils.now()
			result = self.run_at(10, 5)
		self.assertEqual((result["halt"], result["skipped"]), ("error", 2))
		self.assertEqual(len(self.errors_since(since)), 2, "two withheld rows, not one per person in the list")
		self.assertEqual(frappe.cache.get_value(web_push.RESUME), user("Ravi"), "the next run starts where this one ended")


class QaEachLeaverHookOnItsOwn(Base):
	"""ERPNext switches a leaver's login off, so the User hook ALSO clears the rows and "Not now" in a real save, and
	the Employee hook's own clear can never be seen to matter there (break-tested: with only the Employee hook's
	clear removed, the real-save test still passes). These call each hook directly so each can fail alone."""

	def setUp(self):
		super().setUp()
		self.on()
		self.subscribe("Rahul")
		with as_user("Rahul"):
			web_push.state(quiet=1)

	def gone(self):
		return (self.rows("Rahul") == [], not frappe.defaults.get_user_default(web_push.QUIET, user("Rahul")))

	def test_the_employee_hook_clears_rows_and_not_now_for_a_leaver_on_its_own(self):
		doc = frappe.get_doc("Employee", P["Rahul"])
		doc.status = "Left"                                    # in memory only; nothing is saved
		web_push.drop_for_leaver(doc)
		self.assertEqual(self.gone(), (True, True))

	def test_the_employee_hook_leaves_an_active_person_alone(self):
		web_push.drop_for_leaver(frappe.get_doc("Employee", P["Rahul"]))
		self.assertEqual(self.gone(), (False, False))

	def test_the_user_hook_clears_rows_and_not_now_for_a_disabled_login_on_its_own(self):
		doc = frappe.get_doc("User", user("Rahul"))
		doc.enabled = 0                                        # in memory only
		web_push.drop_for_disabled_user(doc)
		self.assertEqual(self.gone(), (True, True))


class QaTheNoticesCeilingColdAndWarm(CheckBase):
	"""The ceiling of 14 on `notices_feed` (test_notices_076, "one call to warm, then measure") is a WARM figure. This
	measures both, so the report can say which is which. Cold = this person's cache just cleared, which is what
	`clean()` does at every set-up (it calls `frappe.defaults.clear_user_default`, and that clears the user's cache)."""

	def count(self, call):
		from alvoraa_portal.tests.test_web_push_201_qa import SqlSpy
		with as_user("Rahul"), SqlSpy() as spy:
			call()
		return len(spy.all)

	def test_cold_and_warm_statement_counts_of_the_notices_page(self):
		from alvoraa_portal import notices
		feed = lambda: notices.notices_feed(see_all=1)   # noqa: E731
		frappe.clear_cache(user=user("Rahul"))
		cold = self.count(feed)
		warm = self.count(feed)
		frappe.clear_cache(user=user("Rahul"))
		cold_again = self.count(feed)
		print("\n[measure] notices_feed: cold %d, warm %d, cold again %d" % (cold, warm, cold_again))
		self.assertLessEqual(warm, 14, "the warm figure is the one the existing ceiling means")
		self.assertGreater(cold, warm, "control: the cache clear really does make the first call dearer")
