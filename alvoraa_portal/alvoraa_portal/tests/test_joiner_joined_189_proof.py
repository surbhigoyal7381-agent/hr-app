"""Slice 189, step 4 (test engineer): the refusals the engineer's suite leaves out.

Each test here sends the call straight at the whitelisted function, as a browser would not, and asserts
what it REFUSES and what it leaves unchanged. Each has a control (the same call by the right person works)
so it cannot pass because the setup was wrong.
"""

import base64
import inspect
import json
from unittest import mock

import frappe
from frappe.utils import add_days, add_years, today

from alvoraa_portal import employee_document_retention as ret
from alvoraa_portal import employee_documents_read, joiner_joined, joiner_to_employee
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.fixtures_045 import COMPANY, own_employee, own_user, second_company
from alvoraa_portal.tests.test_joiner_joined_189 import DOCTYPE, REFUSAL, _Base

HR_TYPES = ("Joiner CV", "Joiner offer letter", "Joiner interview documents")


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
		# The test site does not carry the `employee_documents` plan. With it off every call is refused for that
		# reason and the refusals below would prove nothing, so it is switched on here (and the control proves it).
		plan = mock.patch.object(employee_documents_read, "_plan_on", return_value=True)
		plan.start()
		self.addCleanup(plan.stop)

	def tearDown(self):
		frappe.set_user("Administrator")
		# HR opening the CV writes an access-log row that links the Employee. The Employee is deleted below with
		# force, which leaves that row behind; Frappe then reuses the Employee's name and the orphan row blocks the
		# next test's undo. So the row goes first.
		frappe.db.delete("Alvoraa Photo Access Log", {"source": "Employee document", "viewed_by": self.hr_user})
		frappe.db.commit()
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
		cv = frappe.db.get_value("Employee Document", {"parent": employee, "document_type": "Joiner CV"}, "name")
		self.assertTrue(cv, "the press copied HR's CV onto the record")

		# control: HR of the company opens it. If this fails the refusals below prove nothing.
		frappe.set_user(self.hr_user)
		try:
			listed = {d["document_type"] for d in employee_documents_read.get_employee_documents(employee=employee)["documents"]}
			self.assertIn("Joiner CV", listed, "control: HR sees the CV in the list")
			employee_documents_read.open_employee_document(row=cv)
			self.assertEqual(frappe.local.response.type, "download", "control: HR can open it")
		finally:
			frappe.set_user("Administrator")

		# The case the ticks exist for: a Positions reader who is in scope, is NOT in the HR set, and whose
		# organisation ticked all three types. Same technique as `test_employee_documents_078`: HR's own login with
		# HR_ROLES emptied. Only the HR-only rule in `ticked_types` can refuse here.
		frappe.set_user(self.hr_user)
		try:
			with mock.patch.object(employee_documents_read, "HR_ROLES", ()):
				listed = {d["document_type"] for d in employee_documents_read.get_employee_documents(employee=employee)["documents"]}
				self.assertFalse(listed & set(HR_TYPES), "a ticked reader is listed an HR-only type")
				with self.assertRaises(frappe.PermissionError):
					employee_documents_read.open_employee_document(row=cv)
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
		frappe.set_user("Administrator")
		joiner_joined.make_the_hr_only_types()
		# Deletion ships off (fix round 2): the test switches the clocks on, as a System Manager would, and back off.
		from alvoraa_portal.tests.test_employee_document_retention_189 import _clocks

		_clocks(True)
		self.addCleanup(lambda: _clocks(False))
		person = own_employee("S189Hold")
		frappe.db.delete("Employee Document", {"parent": person})
		frappe.db.set_value("Employee", person, {"status": "Left", "relieving_date": add_years(today(), -1)},
		                    update_modified=False)
		row = fx.a_row(full_name="S189 Hold", login_id="+91 98100 18931", company=COMPANY)
		frappe.db.set_value(DOCTYPE, row.name, {"legal_hold": 1, "employee": person}, update_modified=False)
		f = frappe.get_doc({"doctype": "File", "file_name": f"empdoc-{person}-hold.png", "is_private": 1,
		                    "content": b"s189 hold"}).insert(ignore_permissions=True)
		doc = frappe.get_doc({"doctype": "Employee Document", "parent": person, "parenttype": "Employee",
		                      "parentfield": "employee_documents", "document_type": "Joiner CV", "status": "Received",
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

	def test_ac66_an_old_employee_costs_no_extra_read(self):
		"""AC-66: no extra query. Fix round 1 (D6) folded the card's three Employee fields into `_me`, so the
		card reads nothing of its own. The tester's first version pinned the old one read; tightened to zero."""
		me = joiner_joined._me(self.mgr_user)
		joiner_joined._welcome(me)  # warm the caches: the first call also loads the Employee meta
		with mock.patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
			self.assertIsNone(joiner_joined._welcome(me))
		self.assertEqual(sql.call_count, 0)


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
		first = part.rows()[0]
		self.assertFalse({k: v for k, v in first.items() if k in ("mobile", "gender", "date_of_birth", "user", "cv", "files", "email", "phone") and v},
		                 "the row's shape has no place for them, and none is filled")


class TestOneEmployeePerPerson(_Base):
	"""SEC-4, AC-26, AC-27, AC-23, AC-29."""

	def test_an_employee_with_the_same_mobile_number_stops_the_press(self):
		name = self._row(mobile="+91 98100 18941")
		person = own_employee("S189Twin")
		frappe.db.set_value("Employee", person, "cell_number", "98100-18941", update_modified=False)
		frappe.db.commit()
		try:
			frappe.set_user(self.mgr_user)
			with self.assertRaises(frappe.ValidationError) as refused:
				joiner_joined.joined(submission=name)
			frappe.set_user("Administrator")
			self.assertIn("already has an employee record", str(refused.exception))
			self.assertFalse(frappe.db.get_value(DOCTYPE, name, "employee"))
			self.assertEqual(frappe.db.count("Employee", {"first_name": "S189 Anil Kumar"}), 0, "nothing was made")
			# control: the same press works once the other record has another number
			frappe.db.set_value("Employee", person, "cell_number", "98100 00000", update_modified=False)
			frappe.db.commit()
			self.assertEqual(self._press(name)["outcome"], "made")
		finally:
			frappe.db.set_value("Employee", person, "cell_number", None, update_modified=False)
			frappe.db.commit()

	def test_hr_cannot_make_the_record_by_hand_while_the_manager_can_press(self):
		name = self._row()
		frappe.set_user(self.hr_user)
		try:
			with self.assertRaises(frappe.ValidationError) as refused:
				joiner_to_employee.details_for_a_new_employee(submission=name)
			self.assertIn("marks this person as joined", str(refused.exception))
			# control: with no manager who can press, HR's own route opens as it always did
			frappe.set_user("Administrator")
			frappe.db.set_value(DOCTYPE, name, "reporting_manager", None, update_modified=False)
			frappe.db.commit()
			frappe.set_user(self.hr_user)
			self.assertTrue(joiner_to_employee.details_for_a_new_employee(submission=name))
		finally:
			frappe.set_user("Administrator")

	def test_the_press_takes_only_the_row_reference_and_the_server_dates_it(self):
		"""AC-23, AC-29. What a request carries beyond the reference never reaches the function."""
		self.assertEqual(list(inspect.signature(joiner_joined.joined).parameters), ["submission"])
		sent = {"submission": "x", "date_of_joining": "2001-01-01", "company": "Z", "reports_to": "E", "ctc": "9"}
		self.assertEqual(frappe.get_newargs(joiner_joined.joined, sent), {"submission": "x"})
		name = self._row()
		out = self._press(name)
		employee = frappe.db.get_value(DOCTYPE, name, "employee")
		self.assertEqual(str(frappe.db.get_value("Employee", employee, "date_of_joining")), today())
		self.assertEqual(out["outcome"], "made")


class TestHrsOwnButtons(_Base):
	def _audit(self, name, source):
		return frappe.db.count("Alvoraa Photo Access Log", {"reference_name": name, "source": source})

	def test_did_not_join_closes_the_row_and_the_manager_is_told_so(self):
		name = self._row()
		frappe.set_user(self.hr_user)
		try:
			self.assertEqual(joiner_joined.did_not_join(submission=name)["status"], "Cancelled")
			with self.assertRaises(frappe.ValidationError):
				joiner_joined.did_not_join(submission=name)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self._audit(name, joiner_joined.S_DID_NOT_JOIN), 1)
		due, _soon = joiner_joined._manager_rows(self.mgr, COMPANY)
		self.assertNotIn(name, [r["name"] for r in due], "the row leaves the manager's list")
		frappe.set_user(self.mgr_user)
		try:
			self.assertEqual(joiner_joined.joined(submission=name)["outcome"], "cancelled", "AC-34")
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "employee"))
		live = self._row(mobile="+91 98100 18951")
		for who in (self.mgr_user, self.other_user):
			frappe.set_user(who)
			try:
				with self.assertRaises(frappe.PermissionError):
					joiner_joined.did_not_join(submission=live)
			finally:
				frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, live, "status"), "Submitted", "control row unchanged")

	def test_a_new_date_moves_the_row_and_lets_the_manager_say_not_here_yet_again(self):
		name = self._row()
		frappe.set_user(self.mgr_user)
		joiner_joined.not_here_yet(submission=name, reason="Running late")
		frappe.set_user(self.hr_user)
		try:
			with self.assertRaises(frappe.ValidationError):
				joiner_joined.set_new_date(submission=name, date=add_days(today(), -1))
			self.assertEqual(joiner_joined.set_new_date(submission=name, date=add_days(today(), 2))["agreed_joining_date"],
			                 add_days(today(), 2))
		finally:
			frappe.set_user("Administrator")
		row = frappe.db.get_value(DOCTYPE, name, ["not_here_on", "not_here_reason"], as_dict=True)
		self.assertFalse(row.not_here_on or row.not_here_reason, "the single Not here yet is allowed again")
		due, soon = joiner_joined._manager_rows(self.mgr, COMPANY)
		self.assertNotIn(name, [r["name"] for r in due])
		self.assertIn(name, [r["name"] for r in soon])
		self.assertEqual(self._audit(name, joiner_joined.S_NEW_DATE), 1)
		for who in (self.mgr_user, self.other_user):
			frappe.set_user(who)
			try:
				with self.assertRaises(frappe.PermissionError):
					joiner_joined.set_new_date(submission=name, date=today())
			finally:
				frappe.set_user("Administrator")

	def test_hrs_upload_is_private_checked_and_closed_to_everyone_else(self):
		name = self._row()
		png = "data:image/png;base64," + base64.b64encode(fx.A_FILE).decode()
		exe = "data:application/octet-stream;base64," + base64.b64encode(b"MZ" + b"\0" * 64).decode()
		for who in (self.mgr_user, self.other_user):
			frappe.set_user(who)
			try:
				with self.assertRaises(frappe.PermissionError):
					joiner_joined.upload_hr_file(submission=name, document_type="Joiner CV", data=png)
			finally:
				frappe.set_user("Administrator")
		before = frappe.db.count("File", {"attached_to_name": name})
		frappe.set_user(self.hr_user)
		try:
			for kind, data in (("Joiner CV", exe), ("Passport", png)):
				with self.subTest(kind=kind):
					with self.assertRaises(frappe.ValidationError):
						joiner_joined.upload_hr_file(submission=name, document_type=kind, data=data)
			self.assertEqual(frappe.db.count("File", {"attached_to_name": name}), before, "refusals stored nothing")
			# A tenant's own HR-only type is hr_only too, so only the allow-list of the three stops it.
			if not frappe.db.exists("Employee Document Type", "S189 Own HR Only"):
				frappe.set_user("Administrator")
				frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": "S189 Own HR Only", "category": "Employment",
				                "collect_from": "HR", "hr_only": 1}).insert(ignore_permissions=True)
				frappe.db.commit()
				frappe.set_user(self.hr_user)
			with self.assertRaises(frappe.ValidationError):
				joiner_joined.upload_hr_file(submission=name, document_type="S189 Own HR Only", data=png)
			self.assertEqual(frappe.db.count("File", {"attached_to_name": name}), before)
			joiner_joined.upload_hr_file(submission=name, document_type="Joiner interview documents", data=png)
		finally:
			frappe.set_user("Administrator")
		frappe.delete_doc("Employee Document Type", "S189 Own HR Only", force=True, ignore_permissions=True)
		# Fails closed: if a tenant's own "Joiner CV" is not marked HR only, HR's file would be shown to whoever that type is shown to.
		frappe.db.set_value("Employee Document Type", "Joiner CV", "hr_only", 0)
		frappe.db.commit()
		frappe.set_user(self.hr_user)
		try:
			before = frappe.db.count("File", {"attached_to_name": name})
			with self.assertRaises(frappe.ValidationError):
				joiner_joined.upload_hr_file(submission=name, document_type="Joiner CV", data=png)
			self.assertEqual(frappe.db.count("File", {"attached_to_name": name}), before)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee Document Type", "Joiner CV", "hr_only", 1)
			frappe.db.commit()
		stored = frappe.get_all("File", filters={"attached_to_name": name, "file_name": ("like", "%Joiner interview documents%")},
		                        fields=["is_private"])
		self.assertEqual([f.is_private for f in stored], [1], "control: the right person's upload is stored, private")


class TestThePayrollTask(_Base):
	def _pressed(self):
		name = self._row()
		self._press(name)
		return name

	def _tasks(self, user):
		frappe.set_user(user)
		try:
			return [r["name"] for r in joiner_joined._hr_rows(user) if r["kind"] == "task"]
		finally:
			frappe.set_user("Administrator")

	def test_with_no_payroll_role_hr_managers_of_the_company_do_it_once_for_everyone(self):
		name = self._pressed()
		hr_b = own_user("s189hrpay", ("Employee", "HR Manager"))
		own_employee("S189HrPay", user=hr_b)
		for who in (self.mgr_user, self.other_user):
			frappe.set_user(who)
			try:
				with self.assertRaises(frappe.PermissionError):
					joiner_joined.payroll_done(submission=name)
			finally:
				frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "payroll_done_on"))
		self.assertIn(name, self._tasks(self.hr_user))
		self.assertIn(name, self._tasks(hr_b))
		self.assertEqual(self._tasks(self.mgr_user), [], "the manager has no payroll task")
		frappe.set_user(self.hr_user)
		try:
			self.assertEqual(joiner_joined.payroll_done(submission=name)["outcome"], "done")
			self.assertEqual(joiner_joined.payroll_done(submission=name)["outcome"], "already")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "payroll_done_by"), self.hr_user)
		self.assertEqual(frappe.db.count("Alvoraa Photo Access Log", {"reference_name": name, "source": joiner_joined.S_PAYROLL}), 1)
		self.assertNotIn(name, self._tasks(hr_b), "closed for everyone who had it")

	def test_with_a_payroll_role_only_its_holders_and_a_system_manager_do_it(self):
		name = self._pressed()
		payer = own_user("s189payer", ("Employee", "Accounts User"))
		own_employee("S189Payer", user=payer)
		from hrms.alvoraa_org_structure import settings as org_settings

		with mock.patch.object(org_settings, "payroll_role", return_value="Accounts User"):
			self.assertEqual(self._tasks(self.hr_user), [], "an HR Manager without the role is no longer given it")
			frappe.set_user(self.hr_user)
			try:
				with self.assertRaises(frappe.PermissionError):
					joiner_joined.payroll_done(submission=name)
			finally:
				frappe.set_user("Administrator")
			self.assertIn(name, self._tasks(payer))
			frappe.set_user(payer)
			try:
				self.assertEqual(joiner_joined.payroll_done(submission=name)["outcome"], "done")
			finally:
				frappe.set_user("Administrator")

	def test_a_broad_or_unknown_payroll_role_is_ignored_so_a_typo_hands_it_to_nobody_extra(self):
		from hrms.alvoraa_org_structure import settings as org_settings

		for value in ("Employee", "No Such Role 189", "  "):
			with self.subTest(value=value), mock.patch.object(org_settings, "get", return_value=value):
				self.assertEqual(org_settings.payroll_role(), "")


class TestAFileThatDidNotCopy(_Base):
	def test_hr_is_shown_the_row_and_try_again_copies_it_for_hr_only(self):
		from hrms.alvoraa_employee_documents import employee_documents as ed

		real = ed.store_a_copy

		def fails_for_the_offer_letter(blob, name, employee, *a, **k):
			if str(name).startswith("Joiner offer letter"):
				raise ValueError("disk full")
			return real(blob, name, employee, *a, **k)

		name = self._row()
		with mock.patch.object(ed, "store_a_copy", side_effect=fails_for_the_offer_letter):
			out = self._press(name)
		self.assertEqual(out["outcome"], "made", "the record is made though a file did not copy")
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "files_not_copied"), "Joiner offer letter")
		frappe.set_user(self.hr_user)
		try:
			files = [r for r in joiner_joined._hr_rows(self.hr_user) if r["kind"] == "files" and r["name"] == name]
		finally:
			frappe.set_user("Administrator")
		self.assertEqual([(r["types"], r["can_retry"]) for r in files], [(["Joiner offer letter"], True)])
		frappe.set_user(self.mgr_user)
		self.assertEqual([r for r in joiner_joined._hr_rows(self.mgr_user) if r["kind"] == "files"], [])
		with self.assertRaises(frappe.PermissionError):
			joiner_joined.retry_copy(submission=name)
		frappe.set_user(self.hr_user)
		try:
			self.assertEqual(joiner_joined.retry_copy(submission=name)["copied"], 1)
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "files_not_copied"))
		employee = frappe.db.get_value(DOCTYPE, name, "employee")
		self.assertTrue(frappe.db.get_value("Employee Document", {"parent": employee, "document_type": "Joiner offer letter"}, "attachment"))


class TestHomeCostDoesNotGrowWithTheNumberOfJoiners(_Base):
	"""AC-71 / OPS-12: the same number of reads for 1 joiner and for many."""

	def _reads(self, user):
		from alvoraa_portal import inbox_api

		frappe.set_user(user)
		try:
			with mock.patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
				built, _scope = inbox_api.parts()
				{p.key: p for p in built}["joiners"].rows()
			return sql.call_count
		finally:
			frappe.set_user("Administrator")

	def _many(self, n, start=0, **changes):
		for i in range(start, start + n):
			row = fx.a_row(full_name=f"S189 Many {i}", login_id=f"+91 98100 {18700 + i}", company=COMPANY)
			frappe.db.set_value(DOCTYPE, row.name, {"status": "Submitted", "reporting_manager": self.mgr,
			                    "agreed_joining_date": today(), "user": f"joiner-s189many{i}@joiner.invalid", **changes}, update_modified=False)
		frappe.db.commit()

	def test_the_managers_part_costs_the_same_for_one_row_and_for_twelve(self):
		self._many(1)
		self._reads(self.mgr_user)  # warm the caches
		one = self._reads(self.mgr_user)
		self._many(11, start=1)
		self.assertEqual(self._reads(self.mgr_user), one)

	def test_hrs_part_costs_the_same_for_one_arrival_and_for_twelve(self):
		"""`_hr_rows` looks up the pressing manager's name once per row for the arrived, cancelled and mistake kinds."""
		arrived = {"joined_on": today(), "joined_by": self.mgr_user}
		self._many(1, **arrived)
		self._reads(self.hr_user)  # warm the caches
		one = self._reads(self.hr_user)
		self._many(11, start=1, **arrived)
		self.assertEqual(self._reads(self.hr_user), one, "reads grow with the number of rows")


class TestEveryDoorIsPostOnly(_Base):
	def test_sec_14_every_whitelisted_function_of_the_module_takes_post_only(self):
		"""SEC-14. A GET is refused by Frappe for any function registered POST-only; the registry is what it reads."""
		mine = {f.__name__: m for f, m in frappe.allowed_http_methods_for_whitelisted_func.items()
		        if getattr(f, "__module__", "") == "alvoraa_portal.joiner_joined"}
		self.assertGreaterEqual(len(mine), 11, f"the module's doors: {sorted(mine)}")
		self.assertEqual({n: m for n, m in mine.items() if m != ["POST"]}, {})


class TestUndoAfterSomeoneLooked(_Base):
	def test_an_access_log_row_about_the_person_does_not_stop_hr_undoing_a_mistaken_press(self):
		"""AC-122 says an Employee with attendance, leave or pay records is not deleted. Opening the new person's
		CV, photo or profile writes an `Alvoraa Photo Access Log` row that links the Employee, and Frappe refuses to
		delete a linked record. [ASSUMPTION] HR looks at the record before deciding to undo, which is the whole
		point of the 7 days. The undo should still work: an audit row is not history."""
		from alvoraa_portal.employee_documents_read import log_document_view

		name = self._row()
		self._press(name)
		employee = frappe.db.get_value(DOCTYPE, name, "employee")
		frappe.set_user(self.hr_user)
		try:
			log_document_view(employee, "Joiner CV")
			self.assertTrue(frappe.db.exists("Alvoraa Photo Access Log", {"employee": employee, "source": "Employee document"}),
			                "control: the row that HR's looking writes is there")
			self.assertEqual(joiner_joined.undo_the_press(submission=name)["outcome"], "undone")
		finally:
			frappe.set_user("Administrator")
			frappe.db.delete("Alvoraa Photo Access Log", {"employee": employee})
			frappe.db.commit()
