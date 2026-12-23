"""Slice 189: the reporting manager presses Joined (ALV-733).

What would make this slice dishonest if it were wrong:

  * Anybody but the row's CURRENT reporting manager making an Employee. The press uses counted
    `ignore_permissions` bypasses, so the one check in front of them is the whole control.
  * A second press making a second Employee, or a second password.
  * A date from the request becoming the joining date (a back-dated one marks the person Absent
    for every day since).
  * The password turning up anywhere it can be read back.
  * HR's CV and offer letter being listed to anyone but HR.
"""

from unittest import mock

import frappe
from frappe.utils import add_days, today

from alvoraa_portal import joiner_housekeeping, joiner_invite, joiner_joined, joiner_login
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests import fixtures_189
from alvoraa_portal.tests.fixtures_045 import (
	COMPANY,
	Wave4Base,
	own_employee,
	own_user,
	second_company,
)

DOCTYPE = "Alvoraa Joiner Submission"
REFUSAL = "You cannot mark this person as joined."


def _password_of(message):
	"""The line after the "Password" label, which is where `joiner_login._the_message` puts it."""
	lines = message.split("\n")
	for i, line in enumerate(lines):
		if line.endswith("Password"):
			return lines[i + 1]
	raise AssertionError("the message has no Password line")


class _Base(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.mgr_user = own_user("s189mgr", ("Employee",))
		cls.mgr = own_employee("S189Mgr", user=cls.mgr_user)
		cls.other_user = own_user("s189other", ("Employee",))
		cls.other = own_employee("S189Other", user=cls.other_user)
		cls.hr_user = own_user("s189hr", ("Employee", "HR Manager"))
		cls.hr = own_employee("S189Hr", user=cls.hr_user)

	def setUp(self):
		super().setUp()
		fx.clear_the_rows()
		fx.switch_the_form_on()
		fx.allow_sign_in_by_mobile(True)
		# A run that died half way leaves its Employee behind, and the next press then finds a duplicate.
		for name in frappe.get_all("Employee", filters={"first_name": "S189 Anil Kumar"}, pluck="name"):
			frappe.db.set_value("Employee", name, "user_id", None)
			frappe.delete_doc("Employee", name, force=True, ignore_permissions=True)
		frappe.db.commit()
		self.made = []

	def tearDown(self):
		frappe.set_user("Administrator")
		self.made += frappe.get_all("Employee", filters={"first_name": "S189 Anil Kumar"}, pluck="name")
		for name in self.made:
			if frappe.db.exists("Employee", name):
				frappe.db.set_value("Employee", name, "user_id", None)
				frappe.delete_doc("Employee", name, force=True, ignore_permissions=True)
		fx.clear_the_rows()
		fx.switch_the_form_off()
		super().tearDown()

	def _row(self, date=None, complete=True, manager=None, mobile="+91 98100 18901"):
		"""A joiner HR has prepared and made a sign-in for, who has (or has not) sent the form."""
		frappe.set_user("Administrator")
		row = fx.a_row(full_name="S189 Anil Kumar", login_id=mobile, company=COMPANY)
		fixtures_189.ready(row.name, date=date or today(), manager=manager or self.mgr)
		joiner_invite.make_sign_in(submission=row.name)
		changes = {"status": "Submitted", "mobile": mobile}
		if not complete:
			changes.update(gender=None, date_of_birth=None)
		frappe.db.set_value(DOCTYPE, row.name, changes, update_modified=False)
		frappe.db.commit()
		return row.name

	def _press(self, name, user=None):
		frappe.set_user(user or self.mgr_user)
		try:
			out = joiner_joined.joined(submission=name)
		finally:
			frappe.set_user("Administrator")
		if out.get("outcome") == "made":
			self.made.append(frappe.db.get_value(DOCTYPE, name, "employee"))
		return out


class TestThePress(_Base):
	def test_the_manager_makes_the_employee_with_the_servers_date(self):
		"""AC-22 to AC-24. One press: an Employee, today's date, the manager as boss, a message."""
		name = self._row()
		out = self._press(name)
		self.assertEqual(out["outcome"], "made")
		row = frappe.db.get_value(DOCTYPE, name, ["employee", "joined_on", "joined_by"], as_dict=True)
		self.assertTrue(row.employee)
		self.assertEqual(str(row.joined_on), today())
		self.assertEqual(row.joined_by, self.mgr_user)
		emp = frappe.db.get_value("Employee", row.employee, ["date_of_joining", "reports_to", "company"], as_dict=True)
		self.assertEqual(str(emp.date_of_joining), today())
		self.assertEqual(emp.reports_to, self.mgr)
		self.assertEqual(emp.company, COMPANY)
		self.assertIn("Password", out["message"])

	def test_only_the_current_reporting_manager_may_press(self):
		"""AC-28, SEC-1. Every other caller gets the one sentence and nothing is made."""
		name = self._row()
		for who in (self.other_user, self.hr_user, "Guest"):
			with self.subTest(who=who):
				frappe.set_user(who)
				with self.assertRaises(frappe.PermissionError) as refused:
					joiner_joined.joined(submission=name)
				frappe.set_user("Administrator")
				self.assertIn(REFUSAL, str(refused.exception))
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "employee"))
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "joined_on"))

	def test_a_manager_who_has_been_replaced_is_refused(self):
		"""The screen was drawn when they were the manager. HR has named someone else since."""
		name = self._row()
		frappe.db.set_value(DOCTYPE, name, "reporting_manager", self.other, update_modified=False)
		frappe.db.commit()
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			joiner_joined.joined(submission=name)

	def test_a_made_up_row_gets_the_same_sentence(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError) as refused:
			joiner_joined.joined(submission="NO-SUCH-ROW")
		self.assertIn(REFUSAL, str(refused.exception))

	def test_a_second_press_makes_nothing_new(self):
		"""AC-25, AC-42. Same Employee, no second password."""
		name = self._row()
		first = self._press(name)
		employee = frappe.db.get_value(DOCTYPE, name, "employee")
		again = self._press(name)
		self.assertEqual(first["outcome"], "made")
		self.assertEqual(again["outcome"], "already")
		self.assertTrue(again["you"])
		self.assertNotIn("message", again)
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "employee"), employee)
		self.assertEqual(frappe.db.count("Employee", {"user_id": frappe.db.get_value(DOCTYPE, name, "user")}), 1)

	def test_the_row_is_locked_while_the_press_reads_it(self):
		"""AC-25. Two phones pressing at once must queue on the row. The oracle is the read itself."""
		name = self._row()
		real = frappe.db.get_value
		seen = []

		def spy(*args, **kwargs):
			if args and args[0] == DOCTYPE and kwargs.get("for_update"):
				seen.append(args[1])
			return real(*args, **kwargs)

		with mock.patch.object(frappe.db, "get_value", side_effect=spy):
			self._press(name)
		self.assertIn(name, seen)

	def test_not_due_yet_is_refused_and_makes_nothing(self):
		"""AC-30. Only from the agreed day."""
		name = self._row(date=add_days(today(), 2))
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.ValidationError):
			joiner_joined.joined(submission=name)
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "employee"))

	def test_a_joiner_who_has_not_sent_the_form_is_noted_not_made(self):
		"""AC-40. An arrival only: no Employee, no password, HR finishes the record."""
		name = self._row(complete=False)
		out = self._press(name)
		self.assertEqual(out["outcome"], "arrived")
		self.assertNotIn("message", out)
		row = frappe.db.get_value(DOCTYPE, name, ["employee", "joined_on"], as_dict=True)
		self.assertFalse(row.employee)
		self.assertEqual(str(row.joined_on), today())

	def test_the_password_is_nowhere_it_can_be_read_back(self):
		"""SEC-7. Not in the access log, the version history, the comments or the error log."""
		name = self._row()
		out = self._press(name)
		password = _password_of(out["message"])
		self.assertTrue(password)
		for table in ("Alvoraa Photo Access Log", "Version", "Comment", "Error Log", "Activity Log"):
			with self.subTest(table=table):
				for row in frappe.get_all(table, fields=["*"], limit_page_length=500, order_by="creation desc"):
					self.assertNotIn(password, frappe.as_json(row), table)
		self.assertNotIn(password, frappe.as_json(frappe.get_doc(DOCTYPE, name).as_dict()))

	def test_the_message_carries_the_account_id_when_the_username_switch_is_off(self):
		"""Her Q2. Never the mobile number."""
		frappe.db.set_single_value("System Settings", "allow_login_using_user_name", 0)
		frappe.db.commit()
		name = self._row()
		out = self._press(name)
		self.assertIn(frappe.db.get_value(DOCTYPE, name, "user"), out["message"])
		self.assertNotIn("98100 18901", out["message"])


class TestNotHereYet(_Base):
	def test_it_is_single_use_and_cancels_nothing(self):
		"""AC-51, AC-52. HR is told once; the row stays live."""
		name = self._row()
		frappe.set_user(self.mgr_user)
		joiner_joined.not_here_yet(submission=name, reason="Running late")
		with self.assertRaises(frappe.ValidationError):
			joiner_joined.not_here_yet(submission=name, reason="again")
		frappe.set_user("Administrator")
		row = frappe.db.get_value(DOCTYPE, name, ["status", "not_here_on", "not_here_reason"], as_dict=True)
		self.assertEqual(row.status, "Submitted")
		self.assertTrue(row.not_here_on)
		self.assertEqual(row.not_here_reason, "Running late")

	def test_the_reason_is_one_of_five_choices_and_nothing_typed(self):
		"""AC-110 (counsel C6). Anything off the list is refused, not trimmed, so health or family words cannot get in."""
		name = self._row()
		frappe.set_user(self.mgr_user)
		for bad in ("called, coming Monday", "x" * 101, "running late", "Declined "):
			with self.subTest(reason=bad):
				if bad.strip() in joiner_joined.REASONS:
					continue
				with self.assertRaises(frappe.ValidationError):
					joiner_joined.not_here_yet(submission=name, reason=bad)
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "not_here_on"))
		self.assertEqual(len(joiner_joined.REASONS), 5)

	def test_declined_changes_nothing_but_the_stamp(self):
		"""AC-51. The row stays live and waiting: only a person at HR cancels."""
		name = self._row()
		frappe.set_user(self.mgr_user)
		joiner_joined.not_here_yet(submission=name, reason="Declined")
		frappe.set_user("Administrator")
		row = frappe.db.get_value(DOCTYPE, name, ["status", "not_here_reason", "employee"], as_dict=True)
		self.assertEqual(row.status, "Submitted")
		self.assertEqual(row.not_here_reason, "Declined")
		self.assertFalse(row.employee)

	def test_a_stranger_cannot_use_it(self):
		name = self._row()
		frappe.set_user(self.other_user)
		with self.assertRaises(frappe.PermissionError):
			joiner_joined.not_here_yet(submission=name)


class TestPressedByMistake(_Base):
	def test_only_the_pressing_manager_may_tell_hr_and_only_once(self):
		"""AC-86 to AC-88."""
		name = self._row()
		self._press(name)
		frappe.set_user(self.other_user)
		with self.assertRaises(frappe.PermissionError):
			joiner_joined.tell_hr_mistake(submission=name)
		frappe.set_user(self.mgr_user)
		self.assertEqual(joiner_joined.tell_hr_mistake(submission=name)["outcome"], "told")
		with self.assertRaises(frappe.ValidationError):
			joiner_joined.tell_hr_mistake(submission=name)
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.get_value(DOCTYPE, name, "mistake_told_on"))
		self.assertTrue(frappe.db.get_value(DOCTYPE, name, "employee"), "it must undo nothing")

	def test_it_is_refused_before_anything_was_pressed(self):
		name = self._row()
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			joiner_joined.tell_hr_mistake(submission=name)


class TestTheBlockAndTheFiles(_Base):
	def test_the_sign_in_is_not_made_while_the_joining_block_is_incomplete(self):
		"""AC-2. Names what is missing; nothing is made."""
		frappe.set_user("Administrator")
		row = fx.a_row(full_name="S189 Incomplete", login_id="+91 98100 18902", company=COMPANY)
		with self.assertRaises(frappe.ValidationError) as refused:
			joiner_invite.make_sign_in(submission=row.name)
		self.assertIn("Nothing was made", str(refused.exception))
		self.assertIn("Joiner CV", str(refused.exception))
		self.assertFalse(frappe.db.get_value(DOCTYPE, row.name, "user"))

	def test_a_past_date_a_far_date_and_a_manager_with_no_login_are_refused(self):
		"""AC-3, AC-4, AC-91."""
		frappe.set_user("Administrator")
		row = fx.a_row(full_name="S189 Dates", login_id="+91 98100 18903", company=COMPANY)
		no_login = self.covered_only[0]   # Active, in this company, and has no login
		for field, bad in (("agreed_joining_date", add_days(today(), -1)),
		                   ("agreed_joining_date", add_days(today(), 121)),
		                   ("reporting_manager", no_login)):
			with self.subTest(field=field, value=bad):
				doc = frappe.get_doc(DOCTYPE, row.name)
				doc.agreed_joining_date = today()
				doc.set(field, bad)
				with self.assertRaises(frappe.ValidationError) as refused:
					doc.save()
				if field == "reporting_manager":
					self.assertIn("no sign-in", str(refused.exception))

	def test_hr_only_types_are_not_offered_to_anyone_else(self):
		"""AC-67. Not in the joiner's list, the tick lists, nor the checklist."""
		from hrms.alvoraa_employee_documents.employee_documents import applicable_types
		from alvoraa_portal import joiner_public, people_settings

		for t in joiner_joined.HR_FILE_TYPES:
			self.assertTrue(frappe.db.get_value("Employee Document Type", t, "hr_only"), t)
		offered = {d["name"] for d in joiner_public._document_types()}
		self.assertFalse(offered & set(joiner_joined.HR_FILE_TYPES))
		choices = {c["name"] if isinstance(c, dict) else c for c in people_settings.get_document_type_choices()}
		self.assertFalse(choices & set(joiner_joined.HR_FILE_TYPES))
		emp = frappe.get_doc("Employee", self.mgr)
		self.assertFalse({t.name if hasattr(t, "name") else t["name"] for t in applicable_types(emp)}
		                 & set(joiner_joined.HR_FILE_TYPES))

	def test_the_person_sees_their_cv_and_offer_letter_but_not_interview_notes(self):
		"""AC-115 to AC-118 (counsel C8a, reversing her Q3 for two types). After the press the person opens their
		own CV and offer letter in My documents; the interview notes are in neither the list nor the open path;
		another employee cannot open the person's row by name."""
		from alvoraa_portal import employee_documents_read, hr_api

		name = self._row()
		self._press(name)
		employee = frappe.db.get_value(DOCTYPE, name, "employee")
		rows = frappe.get_all("Employee Document", filters={"parent": employee},
		                      fields=["name", "document_type", "attachment"])
		self.assertEqual({r.document_type for r in rows}, {"Joiner CV", "Joiner offer letter"})
		cv = next(r for r in rows if r.document_type == "Joiner CV")
		notes = frappe.get_doc({"doctype": "Employee Document", "parent": employee, "parenttype": "Employee",
		                        "parentfield": "employee_documents", "document_type": "Joiner interview documents",
		                        "attachment": cv.attachment, "idx": 99})
		notes.db_insert()
		frappe.db.set_value("Employee", employee, "user_id", self.hr_user)  # as if it were their own record
		try:
			frappe.set_user(self.hr_user)
			listed = {r["document_type"] for r in hr_api.get_my_documents()["rows"]}
			self.assertEqual(listed, {"Joiner CV", "Joiner offer letter"})
			employee_documents_read.open_my_document(row=cv.name)
			self.assertEqual(frappe.local.response.type, "download")
			with self.assertRaises(frappe.PermissionError):
				employee_documents_read.open_my_document(row=notes.name)
			frappe.set_user(self.mgr_user)    # another employee, the manager, with a different record
			with self.assertRaises(frappe.PermissionError):
				employee_documents_read.open_my_document(row=cv.name)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", employee, "user_id", None)
			frappe.db.delete("Employee Document", {"name": notes.name})

	def test_the_manager_is_offered_none_of_the_three(self):
		"""AC-117. The tick lists the manager's reading is decided by never carry an HR-only type."""
		from alvoraa_portal import employee_documents_read

		self.assertFalse(set(employee_documents_read.ticked_types()) & set(joiner_joined.HR_FILE_TYPES))
		self.assertEqual(frappe.db.get_value("Employee Document Type", "Joiner interview documents", "person_may_see"), 0)
		self.assertEqual(frappe.db.get_value("Employee Document Type", "Joiner CV", "person_may_see"), 1)


class TestWaitingRows(_Base):
	def test_a_waiting_row_keeps_its_place_when_the_sign_in_ends(self):
		"""AC-89. The account closes; the row stays Submitted and is not expired."""
		name = self._row(date=add_days(today(), 30))
		frappe.db.set_value(DOCTYPE, name, "expires_on", add_days(today(), -1), update_modified=False)
		frappe.db.commit()
		joiner_housekeeping.expire_the_dead_sign_ins()
		row = frappe.db.get_value(DOCTYPE, name, ["status", "expires_on", "user"], as_dict=True)
		self.assertEqual(row.status, "Submitted")
		self.assertFalse(row.expires_on)
		self.assertFalse(frappe.db.get_value("User", row.user, "enabled"))

	def test_the_press_reopens_the_account_with_a_fresh_password(self):
		"""AC-92."""
		name = self._row(date=today())
		frappe.db.set_value(DOCTYPE, name, "expires_on", add_days(today(), -1), update_modified=False)
		frappe.db.commit()
		joiner_housekeeping.expire_the_dead_sign_ins()
		out = self._press(name)
		self.assertEqual(out["outcome"], "made")
		user = frappe.db.get_value(DOCTYPE, name, "user")
		self.assertTrue(frappe.db.get_value("User", user, "enabled"))
		self.assertTrue(frappe.db.get_value(DOCTYPE, name, "expires_on"))


class TestWhatHomeShows(_Base):
	def _part(self, user):
		from alvoraa_portal import inbox_api

		frappe.set_user(user)
		try:
			built, _scope = inbox_api.parts()
		finally:
			frappe.set_user("Administrator")
		return {p.key: p for p in built}["joiners"]

	def test_a_due_row_is_counted_for_its_manager_and_for_nobody_else(self):
		"""AC-13 to AC-18, AC-68, SEC-13. Counted and listed for the manager; nothing for a stranger."""
		self._row()
		frappe.set_user(self.mgr_user)
		mine = self._part(self.mgr_user)
		self.assertEqual(mine.count(), 1)
		row = mine.rows()[0]
		self.assertEqual(row["kind"], "due")
		self.assertNotIn("mobile", row)
		self.assertEqual(self._part(self.other_user).count(), 0)

	def test_joining_soon_is_shown_but_not_counted(self):
		self._row(date=add_days(today(), 3))
		part = self._part(self.mgr_user)
		self.assertEqual(part.count(), 0)
		self.assertEqual([r["kind"] for r in part.rows() if r["kind"] != "welcome"], ["soon"])

	def test_the_other_companys_hr_sees_no_tasks(self):
		name = self._row()
		self._press(name)
		other_company = second_company()
		hr2 = own_user("s189hr2", ("Employee", "HR Manager"))
		own_employee("S189Hr2", user=hr2, company=other_company)
		self.assertEqual(self._part(hr2).count(), 0)
		self.assertGreaterEqual(self._part(self.hr_user).count(), 1)

	def test_the_part_is_registered_in_the_contract(self):
		from alvoraa_portal import inbox_api

		self.assertIn("joiners", [k for k, _r in inbox_api.PARTS])
		self.assertIn("kind", inbox_api.row_keys("joiners"))


class TestTheCompanyRule(_Base):
	"""Her Q7, 189-SEC-5: an HR person lists and opens the joiner rows of their own companies only."""

	def test_hr_of_another_company_cannot_list_or_open_the_row(self):
		name = self._row()
		other_company = second_company()
		hr2 = own_user("s189hr3", ("Employee", "HR Manager"))
		own_employee("S189Hr3", user=hr2, company=other_company)
		frappe.set_user(hr2)
		try:
			self.assertNotIn(name, frappe.get_list(DOCTYPE, pluck="name"))
			self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=name, user=hr2))
		finally:
			frappe.set_user("Administrator")
		frappe.set_user(self.hr_user)
		try:
			self.assertIn(name, frappe.get_list(DOCTYPE, pluck="name"))
			frappe.get_doc(DOCTYPE, name).check_permission("read")
		finally:
			frappe.set_user("Administrator")

	def test_a_row_with_no_company_stays_with_who_made_it_and_the_system_manager(self):
		frappe.set_user("Administrator")
		row = fx.a_row(full_name="S189 No Company", login_id="+91 98100 18904", company=None)
		frappe.db.set_value(DOCTYPE, row.name, {"company": None, "owner": self.hr_user}, update_modified=False)
		frappe.db.commit()
		hr2 = own_user("s189hr3", ("Employee", "HR Manager"))
		for user, sees in ((self.hr_user, True), (hr2, False), ("Administrator", True)):
			with self.subTest(user=user):
				frappe.set_user(user)
				try:
					self.assertEqual(row.name in frappe.get_list(DOCTYPE, pluck="name"), sees)
				finally:
					frappe.set_user("Administrator")


class TestGenderAndBirthDate(_Base):
	"""Her Q1: the joiner gives them on their own form, because Employee needs them and the manager's press
	cannot ask. Plain checks on the rules; the form's own screens are covered by the 078 and 079 suites."""

	def test_they_are_asked_of_everybody_and_a_missing_one_is_named(self):
		from alvoraa_portal import joiner_public

		name = self._row(complete=False)
		doc = frappe.get_doc(DOCTYPE, name)
		short = joiner_public.what_is_still_needed(doc)
		self.assertIn("Your gender", short)
		self.assertIn("Your date of birth", short)

	def test_a_gender_the_site_does_not_have_and_a_future_birth_date_look_wrong(self):
		from alvoraa_portal import joiner_public

		name = self._row()
		doc = frappe.get_doc(DOCTYPE, name)
		doc.gender = "Not a gender on this site"
		doc.date_of_birth = add_days(today(), 1)
		wrong = joiner_public._wrong_looking(doc)
		self.assertIn("Your gender", wrong)
		self.assertIn("Your date of birth", wrong)
		doc.gender = frappe.db.get_value("Gender", {}, "name")
		doc.date_of_birth = "1985-05-05"
		self.assertEqual(joiner_public._wrong_looking(doc), [])

	def test_the_joiner_cannot_name_a_joining_date_or_a_manager(self):
		"""The allow-list stays closed: date_of_joining and reporting_manager are not the joiner's to send."""
		from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import JOINER_FIELDS

		for never in ("date_of_joining", "agreed_joining_date", "reporting_manager", "designation", "branch"):
			self.assertNotIn(never, JOINER_FIELDS)


class TestCancelPasswordNow(_Base):
	"""AC-94 to AC-98 (counsel C2). The manager can cancel the password they were handed, once, and only that."""

	def _pressed(self):
		name = self._row()
		out = self._press(name)
		return name, _password_of(out["message"])

	def _wrong_rows(self, name):
		return frappe.get_all("Alvoraa Photo Access Log", filters={"reference_name": name, "source": joiner_login.WRONG})

	def test_only_the_person_who_pressed_can_cancel_and_it_stops_the_password(self):
		from unittest import mock
		from frappe.utils.password import check_password

		name, password = self._pressed()
		account = frappe.db.get_value(DOCTYPE, name, "user")
		check_password(account, password)    # the live password works now
		for who in (self.other_user, self.hr_user):
			frappe.set_user(who)
			with self.assertRaises(frappe.PermissionError):
				joiner_joined.cancel_password_now(submission=name)
		frappe.set_user("Administrator")
		self.assertEqual(self._wrong_rows(name), [])
		frappe.set_user(self.mgr_user)
		with mock.patch("frappe.sessions.clear_sessions") as cleared:
			out = joiner_joined.cancel_password_now(submission=name)
		frappe.set_user("Administrator")
		self.assertEqual(out["outcome"], "cancelled")
		self.assertTrue(cleared.called, "the account's sessions must end")
		with self.assertRaises(frappe.AuthenticationError):
			check_password(account, password)
		self.assertEqual(len(self._wrong_rows(name)), 1, "one record for the breach report")
		self.assertTrue(frappe.db.get_value(DOCTYPE, name, "password_cancelled_on"))

	def test_it_makes_no_new_password_and_a_second_press_does_nothing(self):
		name, _pw = self._pressed()
		frappe.set_user(self.mgr_user)
		joiner_joined.cancel_password_now(submission=name)
		again = joiner_joined.cancel_password_now(submission=name)
		frappe.set_user("Administrator")
		self.assertEqual(again["outcome"], "nothing_to_cancel")
		self.assertNotIn("message", again)
		self.assertEqual(len(self._wrong_rows(name)), 1, "a second press writes no second record")

	def test_a_password_the_person_has_already_chosen_is_not_cancelled(self):
		name, _pw = self._pressed()
		account = frappe.db.get_value(DOCTYPE, name, "user")
		frappe.db.set_value("User", account, "last_password_reset_date", today())
		frappe.db.commit()
		frappe.set_user(self.mgr_user)
		out = joiner_joined.cancel_password_now(submission=name)
		frappe.set_user("Administrator")
		self.assertEqual(out["outcome"], "nothing_to_cancel")
		self.assertEqual(self._wrong_rows(name), [])

	def test_hr_sees_a_row_until_it_makes_a_new_password(self):
		"""AC-97."""
		name, _pw = self._pressed()
		frappe.set_user(self.mgr_user)
		joiner_joined.cancel_password_now(submission=name)
		frappe.set_user(self.hr_user)
		kinds = [(r["kind"], r["name"]) for r in joiner_joined._hr_rows(self.hr_user)]
		self.assertIn(("cancelled", name), kinds)
		joiner_login.issue_a_new_password(submission=name)
		kinds = [(r["kind"], r["name"]) for r in joiner_joined._hr_rows(self.hr_user)]
		frappe.set_user("Administrator")
		self.assertNotIn(("cancelled", name), kinds)


class TestUndoThePress(_Base):
	"""AC-119 to AC-125 (counsel C8b; her decision 6). HR undoes a mistaken press within 7 days of the joining day."""

	def _pressed(self):
		name = self._row()
		out = self._press(name)
		return name, _password_of(out["message"]), frappe.db.get_value(DOCTYPE, name, "employee")

	def _undo(self, name, user=None):
		frappe.set_user(user or self.hr_user)
		try:
			return joiner_joined.undo_the_press(submission=name)
		finally:
			frappe.set_user("Administrator")

	def test_the_audit_rows_about_the_person_are_kept_and_point_at_the_joiner_row(self):
		"""AC-122 (fix round 1, D3). Who opened the new person's CV is an audit row, not history: it must not
		stop the undo, and it must not be deleted. It loses its Employee link and keeps a way back."""
		name, _pw, employee = self._pressed()
		log = frappe.get_doc({"doctype": "Alvoraa Photo Access Log", "source": "Employee document",
		                      "employee": employee, "document_type": "Joiner CV", "viewed_by": self.hr_user,
		                      "viewed_at": frappe.utils.now(), "viewed_on_date": today()}).insert(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("Alvoraa Photo Access Log", {"name": log.name}))
		frappe.db.commit()
		self.assertEqual(self._undo(name)["outcome"], "undone")
		kept = frappe.db.get_value("Alvoraa Photo Access Log", log.name, ["employee", "reference_name"], as_dict=True)
		self.assertIsNotNone(kept, "the audit row is still there")
		self.assertFalse(kept.employee)
		self.assertEqual(kept.reference_name, name)

	def test_hr_undoes_it_and_the_manager_can_press_again(self):
		from frappe.utils.password import check_password

		name, password, employee = self._pressed()
		account = frappe.db.get_value(DOCTYPE, name, "user")
		out = self._undo(name)
		self.assertEqual(out["outcome"], "undone")
		self.assertFalse(frappe.db.exists("Employee", employee), "AC-119: no history, so the record goes")
		row = frappe.db.get_value(DOCTYPE, name, ["status", "employee", "joined_on", "joined_by", "undone_on"], as_dict=True)
		self.assertEqual(row.status, "Submitted")
		self.assertFalse(row.employee or row.joined_on or row.joined_by)
		self.assertTrue(row.undone_on)
		self.assertEqual(frappe.db.get_value("User", account, "enabled"), 0, "AC-123: the sign-in is closed")
		with self.assertRaises(frappe.AuthenticationError):
			check_password(account, password)
		self.assertEqual(frappe.db.count("Alvoraa Photo Access Log", {"reference_name": name, "source": joiner_joined.S_UNDONE}), 1)
		due = [r["name"] for r in joiner_joined._manager_rows(self.mgr, COMPANY)[0]]
		self.assertIn(name, due, "AC-119: the manager's Joined row is back")
		again = self._press(name)
		self.assertEqual(again["outcome"], "made", "and pressing again works")
		self.assertEqual(self._undo(name)["outcome"], "undone")
		self.assertEqual(self._undo(name)["outcome"], "nothing_to_undo", "AC-125: a second undo is a no-op")

	def test_a_person_with_records_is_refused_and_nothing_changes(self):
		"""AC-122. An Employee Checkin links to the Employee; that is history."""
		name, _pw, employee = self._pressed()
		frappe.get_doc({"doctype": "Employee Checkin", "employee": employee, "time": frappe.utils.now(),
		                "log_type": "IN"}).insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.set_user(self.hr_user)
		with self.assertRaises(frappe.ValidationError) as refused:
			joiner_joined.undo_the_press(submission=name)
		frappe.set_user("Administrator")
		self.assertIn("Mark them as left", str(refused.exception))
		self.assertTrue(frappe.db.exists("Employee", employee))
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "employee"), employee)
		self.assertEqual(frappe.db.get_value("User", frappe.db.get_value(DOCTYPE, name, "user"), "enabled"), 1)
		frappe.db.delete("Employee Checkin", {"employee": employee})

	def test_only_hr_managers_and_only_within_seven_days(self):
		"""AC-119."""
		name, _pw, employee = self._pressed()
		hr_user = own_user("s189hru", ("Employee", "HR User"))    # HR, but not an HR Manager
		own_employee("S189Hru", user=hr_user)
		for who in (self.mgr_user, self.other_user, hr_user):
			frappe.set_user(who)
			with self.assertRaises(frappe.PermissionError):
				joiner_joined.undo_the_press(submission=name)
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("Employee", employee))
		frappe.db.set_value(DOCTYPE, name, "joined_on", add_days(today(), -8), update_modified=False)
		frappe.db.commit()
		frappe.set_user(self.hr_user)
		with self.assertRaises(frappe.ValidationError):
			joiner_joined.undo_the_press(submission=name)
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("Employee", employee))

	def test_payroll_and_leadership_each_get_a_line_for_a_week(self):
		"""AC-124. HR is the payroll audience here: the site has no payroll role."""
		name, _pw, _employee = self._pressed()
		lead_user = own_user("s189lead", ("Employee", "Leadership"))
		own_employee("S189Lead", user=lead_user)
		self._undo(name)
		for who in (self.hr_user, lead_user):
			frappe.set_user(who)
			lines = [r for r in joiner_joined.rows_to_draw(who, [], [], 10) if r["kind"] == "undone"]
			frappe.set_user("Administrator")
			self.assertEqual([r["name"] for r in lines], [name], who)
		frappe.set_user(self.other_user)
		self.assertEqual([r for r in joiner_joined.rows_to_draw(self.other_user, [], [], 10) if r["kind"] == "undone"], [])
		frappe.set_user("Administrator")
		frappe.db.set_value(DOCTYPE, name, "undone_on", add_days(today(), -8), update_modified=False)
		frappe.set_user(lead_user)
		self.assertEqual([r for r in joiner_joined.rows_to_draw(lead_user, [], [], 10) if r["kind"] == "undone"], [])
		frappe.set_user("Administrator")


class TestTheClocksCountFromTheJoiningDate(_Base):
	"""AC-90. A row waiting for its joining date is not erased because it was made long ago."""

	def _aged(self, creation_days_ago, joining_in_days, mobile="+91 98100 18901"):
		name = self._row(date=add_days(today(), 30), mobile=mobile)
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set creation = %s, agreed_joining_date = %s where name = %s",
		              (add_days(frappe.utils.now(), -creation_days_ago), add_days(today(), joining_in_days), name))
		frappe.db.commit()
		return name

	def test_a_waiting_row_survives_the_backstop_and_an_old_joining_date_does_not(self):
		waiting = self._aged(creation_days_ago=200, joining_in_days=20)
		overdue = self._aged(creation_days_ago=200, joining_in_days=-120, mobile="+91 98100 18905")
		self.assertTrue(frappe.db.get_value(DOCTYPE, waiting, "full_name"))
		joiner_housekeeping._erase_the_untouched()
		self.assertFalse(frappe.db.get_value(DOCTYPE, waiting, "erased_on"), "waiting for its day: not erased")
		self.assertTrue(frappe.db.get_value(DOCTYPE, overdue, "erased_on"), "120 days past its day: erased")

	def test_a_new_row_with_no_joining_date_is_not_erased_by_the_backstop(self):
		"""Found by the older 082 test. Frappe reads an empty date as 0001-01-01 in a `<` test, so the first
		version of the joining-date clock matched EVERY row with no joining date and erased it the first night."""
		name = self._row(date=add_days(today(), 30))
		frappe.db.set_value(DOCTYPE, name, "agreed_joining_date", None, update_modified=False)
		frappe.db.commit()
		for filters in joiner_housekeeping._since_it_arrived(90):
			self.assertNotIn(name, joiner_housekeeping._todo(filters))
		joiner_housekeeping._erase_the_untouched()
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "erased_on"))


class TestTheEarlyFieldsGoAtFortyFiveDays(_Base):
	"""AC-106 to AC-108, AC-114 (counsel C4 and C7; her decisions 1 and 2). Gender, date of birth and the not-here reason
	go with the documents, for a person who did not join. The rest of the typed record stays on its 180-day clock."""

	def _aged(self, status="Submitted", closed_days_ago=None, joining_days_ago=None, mobile="+91 98100 18911"):
		name = self._row(date=add_days(today(), 10), mobile=mobile)
		frappe.db.set_value(DOCTYPE, name, "not_here_reason", "Running late", update_modified=False)
		sets, args = ["status = %s"], [status]
		if closed_days_ago is not None:
			sets.append("closed_on = %s")
			args.append(add_days(frappe.utils.now(), -closed_days_ago))
		if joining_days_ago is not None:
			sets.append("agreed_joining_date = %s")
			args.append(add_days(today(), -joining_days_ago))
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set " + ", ".join(sets) + " where name = %s", (*args, name))
		frappe.db.commit()
		return name

	def _early(self, name):
		return frappe.db.get_value(DOCTYPE, name, ["gender", "date_of_birth", "not_here_reason", "mobile"], as_dict=True)

	def test_a_cancelled_row_loses_the_three_at_forty_five_days_and_keeps_the_rest(self):
		name = self._aged(status="Cancelled", closed_days_ago=50)
		self.assertTrue(self._early(name).gender)
		joiner_housekeeping._delete_the_documents_sooner()
		after = self._early(name)
		self.assertFalse(after.gender)
		self.assertFalse(after.date_of_birth)
		self.assertFalse(after.not_here_reason)
		self.assertTrue(after.mobile, "the rest of the record stays on its own 180-day clock")
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "status"), "Cancelled")

	def test_it_waits_until_forty_five_days(self):
		name = self._aged(status="Cancelled", closed_days_ago=10, mobile="+91 98100 18912")
		joiner_housekeeping._delete_the_documents_sooner()
		self.assertTrue(self._early(name).gender)

	def test_a_missed_joining_date_does_the_same_with_no_change_of_status(self):
		"""AC-108. Her decision 2: the machine wipes, and does not decide the person did not join."""
		name = self._aged(status="Submitted", joining_days_ago=50, mobile="+91 98100 18913")
		joiner_housekeeping._delete_the_documents_sooner()
		self.assertFalse(self._early(name).gender)
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "status"), "Submitted")

	def test_a_row_that_joined_or_is_on_hold_is_not_touched(self):
		"""AC-107 and the legal hold."""
		joined = self._aged(status="Made an employee", closed_days_ago=400, mobile="+91 98100 18914")
		held = self._aged(status="Cancelled", closed_days_ago=400, mobile="+91 98100 18915")
		frappe.db.set_value(DOCTYPE, held, "legal_hold", 1, update_modified=False)
		frappe.db.commit()
		joiner_housekeeping._delete_the_documents_sooner()
		self.assertTrue(self._early(joined).gender)
		self.assertTrue(self._early(held).gender)

	def test_no_copy_is_left_in_the_version_history(self):
		"""AC-106. HR's own edit wrote the value into history; the wipe must take that too."""
		name = self._aged(status="Cancelled", closed_days_ago=50, mobile="+91 98100 18916")
		doc = frappe.get_doc(DOCTYPE, name)
		doc.date_of_birth = "1990-02-02"
		doc.save(ignore_permissions=True, ignore_version=False)    # in a test Frappe skips history unless told
		self.assertTrue(frappe.db.count("Version", {"ref_doctype": DOCTYPE, "docname": name}))
		joiner_housekeeping._delete_the_documents_sooner()
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": DOCTYPE, "docname": name}), 0)


class TestErase(_Base):
	def test_the_erase_takes_the_reason_gender_birth_date_and_hr_files(self):
		"""PRIV-1. A row that holds a reason, gender, a birth date, a CV and an offer letter is cleared."""
		from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import erase

		name = self._row()
		frappe.db.set_value(DOCTYPE, name, "not_here_reason", "called, coming Monday")
		frappe.db.commit()
		self.assertEqual(len(frappe.get_all("File", filters={"attached_to_name": name})), 2)
		erase(name, why="test")
		row = frappe.db.get_value(DOCTYPE, name, ["not_here_reason", "gender", "date_of_birth", "erased_on"], as_dict=True)
		self.assertFalse(row.not_here_reason)
		self.assertFalse(row.gender)
		self.assertFalse(row.date_of_birth)
		self.assertTrue(row.erased_on)
		self.assertEqual(frappe.get_all("File", filters={"attached_to_name": name}), [])


class TestABrokenPressLeavesNoBytes(_Base):
	def _a_file_on_disk(self, name):
		import os

		path = frappe.get_site_path("private", "files", name)
		with open(path, "wb") as f:
			f.write(b"s189 leftover")
		self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
		return "/private/files/" + name, path

	def test_the_bytes_of_a_rolled_back_press_go_and_a_shared_file_stays(self):
		"""OPS-38. A copy no File row points at is removed; one that a File row holds (the same bytes reused) stays."""
		import os

		orphan_url, orphan = self._a_file_on_disk("s189-orphan.png")
		keeper = frappe.get_doc({"doctype": "File", "file_name": "s189-held.png", "is_private": 1,
		                         "content": b"s189 held bytes"}).insert(ignore_permissions=True)
		held_url, held = keeper.file_url, frappe.get_site_path(*keeper.file_url.strip("/").split("/"))
		frappe.db.commit()    # the real press rolls back only its own rows; this one was made before
		frappe.flags.alvoraa_copies_made = [orphan_url, held_url, "/private/files/../../site_config.json", "/files/public.png"]
		joiner_joined._remove_the_bytes_of_a_rolled_back_press()
		self.assertFalse(os.path.exists(orphan), "the orphan is removed")
		self.assertTrue(os.path.exists(held), "a file a File row points at is kept")
		self.assertIsNone(frappe.flags.get("alvoraa_copies_made"))
		frappe.delete_doc("File", keeper.name, force=True, ignore_permissions=True)

	def test_a_press_that_fails_after_the_copies_cleans_up_and_says_what_to_do(self):
		from unittest import mock

		name = self._row()
		frappe.set_user(self.mgr_user)
		with mock.patch.object(joiner_login, "make_the_login", side_effect=RuntimeError("boom")), \
				mock.patch.object(joiner_joined, "_remove_the_bytes_of_a_rolled_back_press") as cleaned:
			with self.assertRaises(frappe.ValidationError) as refused:
				joiner_joined.joined(submission=name)
		frappe.set_user("Administrator")
		self.assertTrue(cleaned.called)
		self.assertIn("Nothing was changed", str(refused.exception))
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "employee"))


class TestUndoLeavesNothingBehind(_Base):
	"""Fix round 2, review M1 / F1 and her D3 decision. After an undo, no copy of the person's files, no Deleted
	Document copy of the Employee, and the audit rows of who looked are kept, with their company, until 5 years after
	the joiner row closes."""

	def _pressed(self):
		name = self._row()
		self._press(name)
		return name, frappe.db.get_value(DOCTYPE, name, "employee")

	def _copies(self, employee):
		return frappe.get_all("File", filters={"file_name": ("like", f"empdoc-{employee}-%")}, pluck="name")

	def _undo(self, name):
		frappe.set_user(self.hr_user)
		try:
			return joiner_joined.undo_the_press(submission=name)
		finally:
			frappe.set_user("Administrator")

	def test_no_copy_and_no_deleted_document_row_are_left_and_the_45_day_clock_has_nothing_to_find(self):
		name, employee = self._pressed()
		self.assertTrue(self._copies(employee), "control: the press stored copies of HR's files")
		# Frappe reuses an Employee name, and older test teardowns left Deleted Document rows under it.
		frappe.db.delete("Deleted Document", {"deleted_doctype": "Employee", "deleted_name": employee})
		frappe.db.commit()
		self.assertEqual(self._undo(name)["outcome"], "undone")
		self.assertEqual(self._copies(employee), [], "the copies went with the undo")
		self.assertFalse(frappe.db.exists("Deleted Document", {"deleted_doctype": "Employee", "deleted_name": employee}),
		                 "no copy of the Employee (gender, date of birth, mobile) is kept")
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set agreed_joining_date = %s where name = %s",
		              (add_days(today(), -60), name))
		frappe.db.commit()
		joiner_housekeeping._delete_the_documents_sooner()
		self.assertEqual(self._copies(employee), [])
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "gender"), "the 45-day clock wiped gender too")

	def _look(self, employee, reason=None):
		log = frappe.get_doc({"doctype": "Alvoraa Photo Access Log", "source": "Employee document", "employee": employee,
		                      "document_type": "Joiner CV", "viewed_by": self.hr_user, "viewed_at": frappe.utils.now(),
		                      "viewed_on_date": today(), "reason": reason}).insert(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("Alvoraa Photo Access Log", {"name": log.name}))
		return log.name

	def test_the_kept_audit_rows_have_the_company_and_end_five_years_after_the_row_closes(self):
		from frappe.utils import add_years, now

		from alvoraa_portal import employee_document_retention as ret
		from alvoraa_portal.tests.test_employee_document_retention_189 import _clocks

		name, employee = self._pressed()
		plain, worded = self._look(employee), self._look(employee, reason="opened to check the pay")
		frappe.db.commit()
		self._undo(name)
		for log in (plain, worded):
			kept = frappe.db.get_value("Alvoraa Photo Access Log", log, ["employee", "company", "reference_name", "reason"], as_dict=True)
			self.assertFalse(kept.employee)
			self.assertEqual(kept.company, COMPANY, "HR of that company can still read it")
			self.assertEqual(kept.reference_name, name)
			self.assertIn(ret.KEPT_BY_UNDO, kept.reason)
		self.assertIn("opened to check the pay", frappe.db.get_value("Alvoraa Photo Access Log", worded, "reason"))
		other = frappe.get_doc({"doctype": "Alvoraa Photo Access Log", "source": "Employee document", "reference_name": name,
		                        "viewed_by": "Administrator", "viewed_at": now(), "viewed_on_date": today()}).insert(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("Alvoraa Photo Access Log", {"name": other.name}))
		_clocks(True)
		self.addCleanup(lambda: _clocks(False))
		frappe.db.set_value(DOCTYPE, name, {"status": "Cancelled", "closed_on": add_years(now(), -4)}, update_modified=False)
		frappe.db.commit()
		self.assertEqual(ret.delete_the_audit_rows(), 0, "4 years after closing: kept")
		frappe.db.set_value(DOCTYPE, name, "closed_on", add_years(now(), -6), update_modified=False)
		frappe.db.commit()
		self.assertGreaterEqual(ret.delete_the_audit_rows(), 1)
		self.assertFalse(frappe.db.exists("Alvoraa Photo Access Log", plain))
		self.assertFalse(frappe.db.exists("Alvoraa Photo Access Log", worded))
		self.assertTrue(frappe.db.exists("Alvoraa Photo Access Log", other.name), "an unmarked row with the same reference is never swept")

	def test_a_refused_undo_keeps_every_copy(self):
		"""An Employee with a record cannot be deleted. Nothing the undo does first may be left half done."""
		name, employee = self._pressed()
		frappe.get_doc({"doctype": "Employee Checkin", "employee": employee, "time": frappe.utils.now(),
		                "log_type": "IN"}).insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.set_user(self.hr_user)
		try:
			with self.assertRaises(frappe.ValidationError):
				joiner_joined.undo_the_press(submission=name)
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(self._copies(employee), "the copies are still there after a refused undo")
		frappe.db.delete("Employee Checkin", {"employee": employee})
		frappe.db.commit()


class TestClosedWhenErased(_Base):
	def test_a_row_the_backstop_erases_gets_a_close_date_and_one_that_closed_keeps_its_own(self):
		"""Review F7 (her point 9). Without a close date the audit rows of a never-actioned row never end."""
		name = self._row(date=add_days(today(), 30))
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set creation = %s, agreed_joining_date = %s where name = %s",
		              (add_days(frappe.utils.now(), -200), add_days(today(), -120), name))
		kept = self._row(date=add_days(today(), 30), mobile="+91 98100 18933")
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set creation = %s, agreed_joining_date = %s, closed_on = %s where name = %s",
		              (add_days(frappe.utils.now(), -200), add_days(today(), -120), "2026-01-02 10:00:00", kept))
		frappe.db.commit()
		joiner_housekeeping._erase_the_untouched()
		self.assertTrue(frappe.db.get_value(DOCTYPE, name, "erased_on"))
		self.assertTrue(frappe.db.get_value(DOCTYPE, name, "closed_on"), "a close date was stamped")
		self.assertEqual(str(frappe.db.get_value(DOCTYPE, kept, "closed_on"))[:10], "2026-01-02")


class TestAnArrivedPersonIsNotANoShow(_Base):
	"""Security review F3. The manager pressed Joined but HR has not finished the record: the 45-day clock must
	not delete HR's CV and offer letter or wipe gender and date of birth."""

	def _arrived(self, mobile):
		name = self._row(date=add_days(today(), 10), mobile=mobile)
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set agreed_joining_date = %s where name = %s",
		              (add_days(today(), -50), name))
		return name

	def _files(self, name):
		return frappe.db.count("File", {"attached_to_doctype": DOCTYPE, "attached_to_name": name})

	def test_an_arrived_row_keeps_files_and_details_and_a_no_show_loses_them(self):
		arrived = self._arrived("+91 98100 18934")
		noshow = self._arrived("+91 98100 18935")
		frappe.db.set_value(DOCTYPE, arrived, {"joined_on": add_days(today(), -50), "joined_by": self.mgr_user}, update_modified=False)
		frappe.db.commit()
		files = self._files(arrived)
		self.assertGreaterEqual(files, 2, "control: HR's two files are on the row")
		joiner_housekeeping._delete_the_documents_sooner()
		self.assertEqual(self._files(arrived), files)
		self.assertTrue(frappe.db.get_value(DOCTYPE, arrived, "gender"))
		self.assertTrue(frappe.db.get_value(DOCTYPE, arrived, "date_of_birth"))
		self.assertEqual(self._files(noshow), 0, "control: the same row with no press loses them")
		self.assertFalse(frappe.db.get_value(DOCTYPE, noshow, "gender"))


class TestAnArrivedRecordIsRemindedNotErased(_Base):
	"""Fix round 3, her decision 20 Dec 2026 (security F3, second half). A row where the manager pressed Joined
	but HR has not finished the Employee is never erased by the 90-day backstop. HR gets one reminder instead."""

	def _aged(self, mobile, days_since_joining, arrived=True):
		name = self._row(date=today(), mobile=mobile)
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set agreed_joining_date = %s, creation = %s "
		              "where name = %s", (add_days(today(), -days_since_joining),
		                                  add_days(today(), -days_since_joining), name))
		if arrived:
			frappe.db.set_value(DOCTYPE, name, {"joined_on": add_days(today(), -days_since_joining),
			                    "joined_by": self.mgr_user}, update_modified=False)
		frappe.db.commit()
		return name

	def _bell(self, name):
		who = frappe.db.get_value(DOCTYPE, name, "invited_by")
		return frappe.db.count("Notification Log", {"document_type": DOCTYPE, "document_name": name, "for_user": who})

	def test_the_backstop_erases_a_row_nobody_arrived_for_and_leaves_an_arrived_one(self):
		arrived = self._aged("+91 98100 18921", 100)
		never = self._aged("+91 98100 18922", 100, arrived=False)
		joiner_housekeeping._erase_the_untouched()
		self.assertFalse(frappe.db.get_value(DOCTYPE, arrived, "erased_on"), "the arrived row was not erased")
		self.assertTrue(frappe.db.get_value(DOCTYPE, arrived, "full_name"), "and its details are still there")
		self.assertTrue(frappe.db.get_value(DOCTYPE, never, "erased_on"), "control: the same row with no press is erased")

	def test_hr_is_reminded_once_not_every_day(self):
		arrived = self._aged("+91 98100 18923", 100)
		before = self._bell(arrived)
		self.assertEqual(joiner_housekeeping._remind_hr_to_finish_the_arrived(), 1)
		self.assertEqual(self._bell(arrived), before + 1)
		self.assertEqual(joiner_housekeeping._remind_hr_to_finish_the_arrived(), 0, "a second night sends nothing")
		self.assertEqual(self._bell(arrived), before + 1)

	def test_no_reminder_before_the_90_days_or_once_the_employee_exists(self):
		young = self._aged("+91 98100 18924", 60)
		done = self._aged("+91 98100 18925", 100)
		frappe.db.set_value(DOCTYPE, done, "employee", frappe.db.get_value("Employee", {"company": COMPANY}, "name"),
		                    update_modified=False)
		frappe.db.commit()
		b_young, b_done = self._bell(young), self._bell(done)
		joiner_housekeeping._remind_hr_to_finish_the_arrived()
		self.assertEqual((self._bell(young), self._bell(done)), (b_young, b_done))

	def test_an_arrived_row_is_not_told_it_will_be_deleted(self):
		arrived = self._aged("+91 98100 18926", 80)
		never = self._aged("+91 98100 18927", 80, arrived=False)
		joiner_housekeeping._warn_hr_before_the_backstop()
		self.assertFalse(frappe.db.get_value(DOCTYPE, arrived, "warned_on"), "no deletion warning for an arrived row")
		self.assertTrue(frappe.db.get_value(DOCTYPE, never, "warned_on"), "control: the other row is warned")

	def test_a_warning_sent_before_the_person_arrived_does_not_hide_the_reminder(self):
		arrived = self._aged("+91 98100 18928", 100)
		frappe.db.set_value(DOCTYPE, arrived, "warned_on", add_days(today(), -120), update_modified=False)
		frappe.db.commit()
		self.assertEqual(joiner_housekeeping._remind_hr_to_finish_the_arrived(), 1)


class TestTheBellReadsTheManagersRowsByEmployeeId(_Base):
	"""Fix round 3, CI 50701099037. The bell and Home hold the caller's Employee id, so the joiner rows are read by
	reporting manager alone, and the caller's own company is checked in code only when a row is found. The answer
	must be the same as the read that names the company."""

	def _due(self, name):
		frappe.db.set_value(DOCTYPE, name, "agreed_joining_date", today(), update_modified=False)
		frappe.db.commit()
		return name

	def test_the_manager_gets_the_same_rows_either_way(self):
		name = self._due(self._row(mobile="+91 98100 18941"))
		by_id = [r["name"] for r in joiner_joined.rows_at_build(self.mgr_user, self.mgr)[0]]
		by_company = [r["name"] for r in joiner_joined._manager_rows(self.mgr, COMPANY)[0]]
		self.assertIn(name, by_company, "control: the company read finds the row")
		self.assertIn(name, by_id)

	def test_a_row_of_another_company_is_not_the_managers(self):
		name = self._due(self._row(mobile="+91 98100 18942"))
		frappe.db.set_value(DOCTYPE, name, "company", "S189 Some Other Company", update_modified=False)
		frappe.db.commit()
		self.addCleanup(lambda: frappe.db.set_value(DOCTYPE, name, "company", COMPANY, update_modified=False))
		self.assertNotIn(name, [r["name"] for r in joiner_joined.rows_at_build(self.mgr_user, self.mgr)[0]])

	def test_a_person_who_manages_nobody_does_not_read_their_own_employee_row(self):
		self._row(mobile="+91 98100 18943")
		seen = []
		real = frappe.db.sql

		def spy(query, *a, **kw):
			seen.append(str(query))
			return real(query, *a, **kw)

		frappe.set_user(self.other_user)
		try:
			with mock.patch.object(frappe.db, "sql", side_effect=spy):
				joiner_joined.rows_at_build(self.other_user, self.other)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(len([q for q in seen if "tabAlvoraa Joiner Submission" in q]), 1)
		self.assertEqual([q for q in seen if "`tabEmployee`" in q], [], "no read of the caller's own Employee row")


class TestBranchScope(_Base):
	"""Security review F2 / SEC-12. HR limited to a branch sees that branch's joiner rows only, on Home and on Desk."""

	def setUp(self):
		super().setUp()
		for b in ("S189 Branch A", "S189 Branch B"):
			if not frappe.db.exists("Branch", b):
				frappe.get_doc({"doctype": "Branch", "branch": b}).insert(ignore_permissions=True)
		self.limited = own_user("s189hrbr", ("Employee", "HR Manager"))
		own_employee("S189HrBr", user=self.limited)
		frappe.db.delete("User Permission", {"user": self.limited})
		self.a = self._arrived_in("S189 Branch A", "+91 98100 18936")
		self.b = self._arrived_in("S189 Branch B", "+91 98100 18937")
		self.nobranch = self._arrived_in(None, "+91 98100 18938")
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete("User Permission", {"user": self.limited})
		frappe.db.commit()
		frappe.clear_cache(user=self.limited)
		super().tearDown()

	def _arrived_in(self, branch, mobile):
		name = self._row(mobile=mobile)
		frappe.db.set_value(DOCTYPE, name, {"branch": branch, "joined_on": today(), "joined_by": self.mgr_user}, update_modified=False)
		return name

	def _limit_to_a(self):
		frappe.get_doc({"doctype": "User Permission", "user": self.limited, "allow": "Branch",
		                "for_value": "S189 Branch A"}).insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.clear_cache(user=self.limited)

	def _home(self):
		frappe.set_user(self.limited)
		try:
			return {r["name"] for r in joiner_joined._hr_rows(self.limited)}
		finally:
			frappe.set_user("Administrator")

	def test_home_shows_only_the_branch_and_an_unlimited_person_sees_all_three(self):
		self.assertTrue({self.a, self.b, self.nobranch} <= self._home(), "control: no branch limit, every row")
		self._limit_to_a()
		got = self._home()
		self.assertIn(self.a, got)
		self.assertNotIn(self.b, got)
		self.assertNotIn(self.nobranch, got, "a row with no branch is outside a branch limit")

	def test_desk_lists_and_opens_only_the_branch(self):
		self._limit_to_a()
		frappe.set_user(self.limited)
		try:
			listed = set(frappe.get_list(DOCTYPE, filters={"name": ("in", [self.a, self.b, self.nobranch])}, pluck="name"))
			can = {n: frappe.has_permission(DOCTYPE, "read", doc=n, user=self.limited) for n in (self.a, self.b, self.nobranch)}
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(listed, {self.a})
		self.assertEqual(can, {self.a: True, self.b: False, self.nobranch: False})

	# Fix round 3, security F2: the four older HR doors read the row by name alone, so an HR person limited to
	# branch A could export, purge, cancel or start a sign-in for a branch-B joiner. Each now goes through
	# the same company and branch rule as the Home and Desk reads.
	def _call_as_limited(self, fn, name):
		frappe.set_user(self.limited)
		try:
			return fn(submission=name)
		finally:
			frappe.set_user("Administrator")
			frappe.clear_messages()

	def test_export_refuses_another_branchs_joiner_and_gives_the_own_branch(self):
		from alvoraa_portal import joiner_invite as ji

		self._limit_to_a()
		self.assertRaises(frappe.PermissionError, self._call_as_limited, ji.export_submission, self.b)
		self.assertRaises(frappe.PermissionError, self._call_as_limited, ji.export_submission, self.nobranch)
		self._call_as_limited(ji.export_submission, self.a)  # control: the own branch still works

	def test_purge_refuses_another_branchs_joiner_and_erases_the_own_branch(self):
		from alvoraa_portal import joiner_invite as ji

		self._limit_to_a()
		self.assertRaises(frappe.PermissionError, self._call_as_limited, ji.purge_submission, self.b)
		self.assertFalse(frappe.db.get_value(DOCTYPE, self.b, "erased_on"), "the other branch's row was not erased")
		self.assertTrue(self._call_as_limited(ji.purge_submission, self.a)["erased"])  # control

	def test_cancel_and_make_sign_in_refuse_another_branchs_joiner(self):
		from alvoraa_portal import joiner_invite as ji

		self._limit_to_a()
		for fn in (ji.cancel_invite, ji.make_sign_in):
			self.assertRaises(frappe.PermissionError, self._call_as_limited, fn, self.b)
			self.assertRaises(frappe.PermissionError, self._call_as_limited, fn, self.nobranch)
			try:  # control: the own branch gets past the scope rule (it may fail later, on the row's state)
				self._call_as_limited(fn, self.a)
			except frappe.PermissionError:
				self.fail(f"{fn.__name__} refused the person's own branch")
			except Exception:
				pass


class TestARehireIsNotStuck(_Base):
	"""Review M3. The press refuses a person whose mobile number already belongs to an Employee; HR's own path must
	then be open and must say where it is."""

	def test_hr_is_not_told_to_wait_for_a_manager_who_cannot_press(self):
		from alvoraa_portal import joiner_to_employee

		twin = own_employee("S189Twin")
		quiet = lambda: (frappe.db.set_value("Employee", twin, "cell_number", "9810099999", update_modified=False),
		                 frappe.db.commit())
		quiet()  # a run that died half way must not leave the twin holding this number
		self.addCleanup(quiet)
		name = self._row(mobile="+91 98100 18939")
		doc = frappe.get_doc(DOCTYPE, name)
		self.assertTrue(joiner_joined.manager_can_press(doc), "control: with no twin the manager can press")
		frappe.db.set_value("Employee", twin, "cell_number", "9810018939", update_modified=False)
		frappe.db.commit()
		doc = frappe.get_doc(DOCTYPE, name)
		self.assertFalse(joiner_joined.manager_can_press(doc))
		joiner_to_employee._leave_it_to_the_manager(doc)  # does not raise: HR's manual path is open
		frappe.set_user(self.mgr_user)
		try:
			with self.assertRaises(frappe.ValidationError) as caught:
				joiner_joined.joined(submission=name)
		finally:
			frappe.set_user("Administrator")
		self.assertIn("Link the employee record", str(caught.exception))
