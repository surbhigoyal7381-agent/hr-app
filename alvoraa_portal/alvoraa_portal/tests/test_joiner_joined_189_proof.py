"""Slice 189, step 4 (test engineer): the refusals the engineer's suite leaves out.

Each test here sends the call straight at the whitelisted function, as a browser would not, and asserts
what it REFUSES and what it leaves unchanged. Each has a control (the same call by the right person works)
so it cannot pass because the setup was wrong.
"""

import json
from unittest import mock

import frappe
from frappe.utils import add_days, add_years, today

from alvoraa_portal import employee_document_retention as ret
from alvoraa_portal import employee_documents_read, joiner_joined
from alvoraa_portal.tests.fixtures_045 import COMPANY, own_employee, own_user, second_company
from alvoraa_portal.tests.test_joiner_joined_189 import DOCTYPE, REFUSAL, _Base

HR_TYPES = ("CV", "Offer letter", "Other interview documents")


class TestAnotherCompanyIsRefused(_Base):
	def _other_company_people(self):
		other = second_company()
		boss_user = own_user("s189far", ("Employee",))
		boss = own_employee("S189Far", user=boss_user, company=other)
		hr_user = own_user("s189hrfar", ("Employee", "HR Manager"))
		own_employee("S189HrFar", user=hr_user, company=other)
		return boss, boss_user, hr_user

	def test_a_manager_of_another_company_named_on_the_row_cannot_press(self):
		"""SEC-12, AC-28. HR (or a bad edit) names a person of company B as the manager of a company A row.
		They ARE the row's reporting manager, so only the company check stops them."""
		boss, boss_user, _hr = self._other_company_people()
		name = self._row()
		frappe.db.set_value(DOCTYPE, name, "reporting_manager", boss, update_modified=False)
		frappe.db.commit()
		frappe.set_user(boss_user)
		try:
			with self.assertRaises(frappe.PermissionError) as refused:
				joiner_joined.joined(submission=name)
		finally:
			frappe.set_user("Administrator")
		self.assertIn(REFUSAL, str(refused.exception))
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "employee"))
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "joined_on"))
		# control: the right manager of the right company can press the same row once it is theirs again
		frappe.db.set_value(DOCTYPE, name, "reporting_manager", self.mgr, update_modified=False)
		frappe.db.commit()
		self.assertEqual(self._press(name)["outcome"], "made")

	def test_hr_of_another_company_cannot_use_any_of_hrs_buttons_on_the_row(self):
		"""SEC-12. Undo, did-not-join, set-new-date, retry-copy and the payroll Done, called directly."""
		_boss, _boss_user, hr2 = self._other_company_people()
		name = self._row()
		self._press(name)
		before = frappe.db.get_value(DOCTYPE, name, ["status", "employee", "joined_on", "payroll_done_on"], as_dict=True)
		calls = (("undo_the_press", {}), ("did_not_join", {}), ("set_new_date", {"date": today()}),
		         ("retry_copy", {}), ("payroll_done", {}))
		for fn, kwargs in calls:
			with self.subTest(call=fn):
				frappe.set_user(hr2)
				try:
					with self.assertRaises(frappe.PermissionError):
						getattr(joiner_joined, fn)(submission=name, **kwargs)
				finally:
					frappe.set_user("Administrator")
		after = frappe.db.get_value(DOCTYPE, name, ["status", "employee", "joined_on", "payroll_done_on"], as_dict=True)
		self.assertEqual(before, after)
		self.assertTrue(frappe.db.exists("Employee", before.employee))
		# control: HR of the row's own company can undo it
		frappe.set_user(self.hr_user)
		try:
			self.assertEqual(joiner_joined.undo_the_press(submission=name)["outcome"], "undone")
		finally:
			frappe.set_user("Administrator")


class TestHrFilesByDirectCall(_Base):
	"""SEC-10. HR's CV, offer letter and interview documents, asked for by name by people who must not get them.
	The setting that ticks a type for the manager is set to tick all three: it is the only way the code, and not
	the empty setting, is what refuses."""

	def setUp(self):
		super().setUp()
		self._ticked = frappe.db.get_default(employee_documents_read.DOCS_KEY)
		frappe.db.set_default(employee_documents_read.DOCS_KEY, ",".join(HR_TYPES))
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		if self._ticked is None:
			frappe.db.delete("DefaultValue", {"parent": "__default", "defkey": employee_documents_read.DOCS_KEY})
		else:
			frappe.db.set_default(employee_documents_read.DOCS_KEY, self._ticked)
		frappe.db.commit()
		frappe.clear_cache()
		super().tearDown()

	def test_the_reporting_manager_and_another_companys_hr_get_none_of_the_three(self):
		other = second_company()
		hr2 = own_user("s189hrfar2", ("Employee", "HR Manager"))
		own_employee("S189HrFar2", user=hr2, company=other)
		name = self._row()
		self._press(name)
		employee = frappe.db.get_value(DOCTYPE, name, "employee")
		cv = frappe.db.get_value("Employee Document", {"parent": employee, "document_type": "CV"}, "name")
		self.assertTrue(cv, "the press copied HR's CV onto the record")

		# control: HR of the company opens it. If this fails the refusals below prove nothing.
		frappe.set_user(self.hr_user)
		try:
			listed = {d["document_type"] for d in employee_documents_read.get_employee_documents(employee=employee)["documents"]}
			self.assertIn("CV", listed, "control: HR sees the CV in the list")
			employee_documents_read.open_employee_document(row=cv)
			self.assertEqual(frappe.local.response.type, "download", "control: HR can open it")
		finally:
			frappe.set_user("Administrator")

		for who, why in ((self.mgr_user, "the reporting manager"), (hr2, "HR of another company"),
		                 (self.other_user, "another employee")):
			with self.subTest(who=why):
				frappe.set_user(who)
				try:
					try:
						docs = employee_documents_read.get_employee_documents(employee=employee)["documents"]
					except frappe.PermissionError:
						docs = []
					self.assertFalse({d["document_type"] for d in docs} & set(HR_TYPES), "listed")
					with self.assertRaises(frappe.PermissionError):
						employee_documents_read.open_employee_document(row=cv)
				finally:
					frappe.set_user("Administrator")


class TestLegalHoldOnDocuments(_Base):
	def test_a_legal_hold_keeps_the_documents_ac_104(self):
		"""AC-104: "When the Employee is on legal hold, nothing is deleted." The only legal hold the app has is
		`Alvoraa Joiner Submission.legal_hold`; [ASSUMPTION] the Employee is "on hold" when the joiner row that
		made them is. The C9 audit job honours that flag; the C3 document job does not look at it."""
		from alvoraa_portal.tests import fixtures_079 as fx

		frappe.set_user("Administrator")
		joiner_joined.make_the_hr_only_types()
		person = own_employee("S189Hold")
		frappe.db.delete("Employee Document", {"parent": person})
		frappe.db.set_value("Employee", person, {"status": "Left", "relieving_date": add_years(today(), -1)},
		                    update_modified=False)
		row = fx.a_row(full_name="S189 Hold", login_id="+91 98100 18931", company=COMPANY)
		frappe.db.set_value(DOCTYPE, row.name, {"legal_hold": 1, "employee": person}, update_modified=False)
		f = frappe.get_doc({"doctype": "File", "file_name": f"empdoc-{person}-hold.png", "is_private": 1,
		                    "content": b"s189 hold"}).insert(ignore_permissions=True)
		doc = frappe.get_doc({"doctype": "Employee Document", "parent": person, "parenttype": "Employee",
		                      "parentfield": "employee_documents", "document_type": "CV", "status": "Received",
		                      "attachment": f.file_url, "idx": 1})
		doc.db_insert()
		frappe.db.commit()
		try:
			out = ret.delete_the_documents()
			self.assertEqual(frappe.db.exists("Employee Document", doc.name), doc.name,
			                 f"the CV of a person on legal hold was deleted ({out})")
		finally:
			frappe.db.delete("Employee Document", {"parent": person})
			if frappe.db.exists("File", f.name):
				frappe.delete_doc("File", f.name, force=True, ignore_permissions=True, delete_permanently=True)
			frappe.db.delete("Alvoraa Photo Access Log", {"source": ret.SOURCE, "employee": person})
			frappe.db.set_value("Employee", person, {"status": "Active", "relieving_date": None}, update_modified=False)
			fx.clear_the_rows()
			frappe.db.commit()


class TestTheWelcomeCard(_Base):
	"""AC-64 to AC-66. The engineer's suite has no test of the welcome card or of Hide at all."""

	def _joined(self):
		name = self._row()
		self._press(name)
		row = frappe.db.get_value(DOCTYPE, name, ["employee", "user"], as_dict=True)
		return row.employee, row.user

	def _card(self, user):
		frappe.set_user(user)
		try:
			me = joiner_joined._me(user)
			return joiner_joined._welcome(me)
		finally:
			frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.delete("DefaultValue", {"defkey": joiner_joined.HIDE_KEY})
		frappe.db.commit()
		super().tearDown()

	def test_days_one_and_seven_show_it_day_eight_does_not_and_hide_keeps_it_away(self):
		employee, account = self._joined()
		card = self._card(account)
		self.assertEqual(card["kind"], "welcome")
		self.assertEqual(card["by"], frappe.db.get_value("Employee", self.mgr, "employee_name"), "names the manager")
		self.assertNotIn("mobile", card)
		for ago, shown in ((0, True), (6, True), (7, False), (30, False)):
			with self.subTest(days_since_the_first_day=ago):
				frappe.db.set_value("Employee", employee, "date_of_joining", add_days(today(), -ago), update_modified=False)
				self.assertEqual(bool(self._card(account)), shown)
		frappe.db.set_value("Employee", employee, "date_of_joining", today(), update_modified=False)
		self.assertTrue(self._card(account))
		frappe.set_user(account)
		try:
			joiner_joined.hide_welcome()
		finally:
			frappe.set_user("Administrator")
		self.assertIsNone(self._card(account), "after Hide it does not come back")
		self.assertEqual(frappe.db.count("DefaultValue", {"defkey": joiner_joined.HIDE_KEY}), 1, "only the flag is stored")
		self.assertTrue(self._card(self.mgr_user) is None, "a person who did not join this week gets no card (control)")

	def test_a_person_with_no_employee_record_gets_no_card_and_hide_stores_only_their_own_flag(self):
		self.assertIsNone(self._card("Guest"))
		frappe.set_user(self.other_user)
		try:
			joiner_joined.hide_welcome()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("DefaultValue", {"defkey": joiner_joined.HIDE_KEY}, "parent"), self.other_user)

	def test_ac66_an_old_employee_costs_at_most_one_extra_read(self):
		"""AC-66 says "zero extra queries". The code reads the Employee's joining date once. Pinned at the real
		number so a second read cannot creep in; the AC wording is raised with the BA (P3)."""
		me = joiner_joined._me(self.mgr_user)
		with mock.patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
			self.assertIsNone(joiner_joined._welcome(me))
		self.assertLessEqual(sql.call_count, 1)


class TestWhatTheManagerIsSent(_Base):
	def test_no_mobile_gender_birth_date_or_file_name_reaches_the_managers_home_rows(self):
		"""AC-18, PRIV-6, SEC-13. The payload is asserted, not the screen."""
		from alvoraa_portal import inbox_api

		name = self._row()
		frappe.set_user(self.mgr_user)
		try:
			built, _scope = inbox_api.parts()
		finally:
			frappe.set_user("Administrator")
		part = {p.key: p for p in built}["joiners"]
		wire = json.dumps(part.rows())
		self.assertIn(name, wire, "control: the row is in the payload")
		row = frappe.db.get_value(DOCTYPE, name, ["mobile", "gender", "date_of_birth"], as_dict=True)
		for secret in (row.mobile, "98100 18901", "9810018901", str(row.date_of_birth), "joiner-" + name, "S189Mgr@"):
			self.assertNotIn(secret, wire)
		self.assertFalse({"mobile", "gender", "date_of_birth", "email", "user", "cv", "files"} & set(part.rows()[0]))
