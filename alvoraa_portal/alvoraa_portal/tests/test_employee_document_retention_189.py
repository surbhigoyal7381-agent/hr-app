"""Slice 189, counsel C3 and C9: employee documents by their clock, and the end of the joiner audit trail.
AC-99 to AC-105 (documents), AC-126 to AC-131 (audit rows). Irreversible deletion, so every "kept" case is
tested as hard as every "deleted" one."""
import json

import frappe
from frappe.utils import add_months, add_years, now, today

from alvoraa_portal import employee_document_retention as ret
from alvoraa_portal import joiner_joined
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.fixtures_045 import COMPANY, Wave4Base, own_employee, own_user

DOCTYPE = "Alvoraa Joiner Submission"
LOG = "Alvoraa Photo Access Log"
ROW = "Employee Document"


def _clocks(on):
	"""Switch the three clocks on (the numbers a System Manager would type in) or back off, straight in the table."""
	for name, (months, start) in ret.CLOCKS.items():
		frappe.db.set_value("Employee Document Type", name, {"hr_only": 1, "keep_months": months if on else 0,
		                    "counted_from": start if on else ""}, update_modified=False)
	frappe.db.commit()


class _Base(Wave4Base):
	switched_on = True

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		joiner_joined.make_the_hr_only_types()
		_clocks(self.switched_on)
		self.person = own_employee("S189Ret")
		self._reset_person()
		self.files = []
		self.rows = []

	def _reset_person(self):
		frappe.db.delete(ROW, {"parent": self.person})
		frappe.db.set_value("Employee", self.person, {"status": "Active", "relieving_date": None}, update_modified=False)
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		_clocks(False)
		self._reset_person()
		for name in self.files:
			if frappe.db.exists("File", name):
				frappe.delete_doc("File", name, force=True, ignore_permissions=True, delete_permanently=True)
		frappe.db.delete(LOG, {"source": ret.SOURCE, "employee": self.person})
		fx.clear_the_rows()
		frappe.db.commit()
		super().tearDown()

	def _file(self, label):
		f = frappe.get_doc({"doctype": "File", "file_name": f"empdoc-{self.person}-{label}.png", "is_private": 1,
		                    "content": f"s189 retention {label} {frappe.generate_hash(length=6)}".encode()}
		                   ).insert(ignore_permissions=True)
		self.files.append(f.name)
		return f

	def _doc(self, type_name, earlier=None):
		f = self._file(type_name.replace(" ", ""))
		copies = [{"file": self._file("old").name}] if earlier else []
		row = frappe.get_doc({"doctype": ROW, "parent": self.person, "parenttype": "Employee",
		                      "parentfield": "employee_documents", "document_type": type_name, "status": "Received",
		                      "attachment": f.file_url, "earlier_copies": json.dumps(copies) if copies else None,
		                      "idx": len(self.rows) + 1})
		row.db_insert()
		frappe.db.commit()
		self.rows.append(row.name)
		return row.name, f.name, [c["file"] for c in copies]

	def _person(self, **values):
		frappe.db.set_value("Employee", self.person, values, update_modified=False)
		frappe.db.commit()


class TestDeletionShipsOff(_Base):
	"""Her decision, 20 Dec 2026: nothing sets a clock at migrate; a System Manager switches a site on."""
	switched_on = False

	def test_the_migrate_function_sets_no_clock_and_a_blank_site_deletes_nothing(self):
		"""AC-99. Run what migrate runs, then everything that would be due if the clocks were on."""
		joiner_joined.make_the_hr_only_types()
		for name in ret.CLOCKS:
			self.assertFalse(frappe.db.get_value("Employee Document Type", name, "keep_months"), name)
		self.assertFalse(hasattr(ret, "set_the_clocks"), "nothing in the app writes a clock")
		for kind in ("Joiner CV", "Joiner offer letter", "Joiner interview documents"):
			self._doc(kind)
		self._person(status="Left", relieving_date=add_months(today(), -200), date_of_joining=add_months(today(), -300))
		name = self._old_joiner_with_rows()
		self.assertEqual(ret._types(), [])
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertEqual(ret.delete_the_audit_rows(), 0, "the audit pass waits for the same switch")
		self.assertEqual(frappe.db.count(ROW, {"parent": self.person}), 3)
		self.assertEqual(frappe.db.count(LOG, {"reference_name": name, "source": "Joiner marked joined"}), 1)

	def _old_joiner_with_rows(self):
		row = fx.a_row(full_name="S189 Off", login_id="+91 98100 18931", company=COMPANY)
		frappe.db.set_value(DOCTYPE, row.name, {"closed_on": add_years(now(), -9)}, update_modified=False)
		frappe.get_doc({"doctype": LOG, "reference_name": row.name, "source": "Joiner marked joined", "viewed_by": "Administrator",
		                "viewed_at": now(), "viewed_on_date": today(), "company": COMPANY}).insert(ignore_permissions=True)
		frappe.db.commit()
		return row.name

	def test_the_numbers_a_system_manager_types_switch_it_on_and_blanking_switches_it_off(self):
		self._doc("Joiner CV")
		self._person(status="Left", relieving_date=add_months(today(), -7))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		_clocks(True)
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)


class TestOnlyTheThreeTypesCanCarryAClock(_Base):
	"""Review B2 / security F9. A number typed on any other type, or without a start, must delete nothing."""

	def test_a_tenants_own_type_with_a_number_and_a_start_is_never_deleted(self):
		own = "S189 Own Paper"
		if not frappe.db.exists("Employee Document Type", own):
			frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": own, "category": "Employment",
			                "collect_from": "HR", "hr_only": 1}).insert(ignore_permissions=True)
		frappe.db.set_value("Employee Document Type", own, {"keep_months": 1, "counted_from": "Joining date"})
		row, file, _ = self._doc(own)
		self._person(status="Active", date_of_joining=add_months(today(), -100))
		self.addCleanup(lambda: (frappe.db.delete(ROW, {"name": row}),
		                         frappe.delete_doc("Employee Document Type", own, force=True, ignore_permissions=True)))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists("File", file))

	def test_one_of_the_three_with_a_blank_start_deletes_nothing_even_for_an_active_person(self):
		row, file, _ = self._doc("Joiner interview documents")
		self._person(status="Active", date_of_joining=add_months(today(), -100))
		frappe.db.set_value("Employee Document Type", "Joiner interview documents", {"keep_months": 1, "counted_from": ""})
		frappe.db.commit()
		self.assertEqual(ret._types().__len__(), 2, "the blank one is not a clock")
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists(ROW, row) and frappe.db.exists("File", file))

	def test_one_of_the_three_that_is_not_hr_only_deletes_nothing(self):
		row, file, _ = self._doc("Joiner CV")
		self._person(status="Left", relieving_date=add_months(today(), -20))
		frappe.db.set_value("Employee Document Type", "Joiner CV", "hr_only", 0)
		frappe.db.commit()
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists("File", file))

	def test_a_number_without_a_start_cannot_be_saved(self):
		"""The form refuses a blank "Counted from" once a number is typed (the job also ignores it)."""
		doc = frappe.get_doc("Employee Document Type", "Joiner CV")
		doc.keep_months = 3
		doc.counted_from = ""
		with self.assertRaises(frappe.ValidationError):
			doc.save(ignore_permissions=True)

	def test_only_a_system_manager_can_change_the_two_fields(self):
		"""HR Manager reads them and a save of theirs leaves them as they were; a System Manager's save sticks."""
		hr = own_user("s189rethr", ("Employee", "HR Manager"))
		sm = own_user("s189retsm", ("System Manager",))
		frappe.set_user(hr)
		try:
			doc = frappe.get_doc("Employee Document Type", "Joiner CV")
			self.assertEqual(doc.keep_months, 6, "control: HR Manager can read the clock")
			doc.keep_months = 99
			doc.counted_from = "Joining date"
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Employee Document Type", "Joiner CV", "keep_months"), 6, "HR Manager's edit did not stick")
		frappe.set_user(sm)
		try:
			doc = frappe.get_doc("Employee Document Type", "Joiner CV")
			doc.keep_months = 7
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Employee Document Type", "Joiner CV", "keep_months"), 7)


class TestDocumentsByTheirClock(_Base):
	def test_an_offer_letter_goes_after_five_years_from_exit_and_not_before(self):
		"""AC-100, AC-101."""
		row, file, _ = self._doc("Joiner offer letter")
		self._person(status="Left", relieving_date=add_months(today(), -59))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists(ROW, row))
		self._person(relieving_date=add_months(today(), -61))
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists(ROW, row), "the child row is gone")
		self.assertFalse(frappe.db.exists("File", file), "the file row is gone")
		self.assertEqual(frappe.db.count(LOG, {"source": ret.SOURCE, "employee": self.person, "document_type": "Joiner offer letter"}), 1)

	def test_a_cv_goes_after_six_months_from_exit_and_its_earlier_copies_go_with_it(self):
		row, file, olds = self._doc("Joiner CV", earlier=True)
		self._person(status="Left", relieving_date=add_months(today(), -7))
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists("File", file))
		for old in olds:
			self.assertFalse(frappe.db.exists("File", old), "AC-102: the earlier copy goes too")

	def test_left_with_no_relieving_date_is_kept_and_counted(self):
		"""AC-101. Never delete on a guess."""
		row, file, _ = self._doc("Joiner CV")
		self._person(status="Left", relieving_date=None)
		out = ret.delete_the_documents()
		self.assertEqual(out["deleted"], 0)
		self.assertGreaterEqual(out["kept_no_exit_date"], 1)
		self.assertTrue(frappe.db.exists(ROW, row) and frappe.db.exists("File", file))

	def test_an_active_persons_cv_and_offer_letter_are_never_deleted(self):
		cv, _f1, _ = self._doc("Joiner CV")
		offer, _f2, _ = self._doc("Joiner offer letter")
		self._person(status="Active", relieving_date=add_months(today(), -100), date_of_joining=add_months(today(), -200))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists(ROW, cv) and frappe.db.exists(ROW, offer))

	def test_interview_notes_go_twelve_months_after_joining_even_while_employed(self):
		row, file, _ = self._doc("Joiner interview documents")
		self._person(status="Active", date_of_joining=add_months(today(), -11))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self._person(date_of_joining=add_months(today(), -13))
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists("File", file))

	def test_a_type_with_no_clock_is_never_touched(self):
		"""AC-103."""
		own = "S189 Own Paper"
		if not frappe.db.exists("Employee Document Type", own):
			frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": own, "category": "Employment",
			                "collect_from": "HR"}).insert(ignore_permissions=True)
		row, file, _ = self._doc(own)
		self._person(status="Left", relieving_date=add_months(today(), -200), date_of_joining=add_months(today(), -300))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists("File", file))
		frappe.db.delete(ROW, {"name": row})
		frappe.delete_doc("Employee Document Type", own, force=True, ignore_permissions=True)

	def test_a_second_run_deletes_nothing_more_and_the_batch_is_capped(self):
		"""AC-104, AC-105."""
		self._person(status="Left", relieving_date=add_months(today(), -100))
		for _ in range(3):
			self._doc("Joiner CV")
		old = ret.BATCH
		ret.BATCH = 2
		try:
			self.assertEqual(ret.delete_the_documents()["deleted"], 2)
			self.assertEqual(ret.delete_the_documents()["deleted"], 1)
			self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		finally:
			ret.BATCH = old

	def test_the_job_is_on_the_daily_schedule(self):
		hooks = frappe.get_hooks("scheduler_events")
		self.assertIn("alvoraa_portal.employee_document_retention.daily", hooks.get("daily", []))


class TestOnlyThisPersonsOwnCopyIsDeleted(_Base):
	"""Review B1 / security F4. Frappe gives two private files with the same bytes one address. The job must
	delete this person's own File row by name and leave every other row, and the bytes, alone."""

	BYTES = b"s189 identical bytes for a rehire"

	def _same(self, owner, label, **extra):
		f = frappe.get_doc({"doctype": "File", "file_name": f"empdoc-{owner}-{label}.png", "is_private": 1,
		                    "content": self.BYTES, **extra}).insert(ignore_permissions=True)
		self.files.append(f.name)
		return f

	def _on_disk(self, f):
		import os

		return os.path.exists(frappe.get_doc("File", f.name).get_full_path())

	def test_a_rehires_file_with_the_same_bytes_and_a_held_joiner_rows_file_survive(self):
		old = self._same(self.person, "cv")
		rehire = own_employee("S189Rehire")
		other = self._same(rehire, "cv")
		held = fx.a_row(full_name="S189 Held", login_id="+91 98100 18932", company=COMPANY)
		held_file = frappe.get_doc({"doctype": "File", "file_name": f"cv-{held.name}.png", "is_private": 1, "content": self.BYTES,
		                            "attached_to_doctype": DOCTYPE, "attached_to_name": held.name}).insert(ignore_permissions=True)
		self.files.append(held_file.name)
		frappe.db.set_value(DOCTYPE, held.name, "legal_hold", 1, update_modified=False)
		self.assertEqual({old.file_url, other.file_url, held_file.file_url}, {old.file_url}, "control: all three share one address")
		row = frappe.get_doc({"doctype": ROW, "parent": self.person, "parenttype": "Employee", "parentfield": "employee_documents",
		                      "document_type": "Joiner CV", "status": "Received", "attachment": old.file_url, "idx": 1})
		row.db_insert()
		rehire_row = frappe.get_doc({"doctype": ROW, "parent": rehire, "parenttype": "Employee", "parentfield": "employee_documents",
		                             "document_type": "Joiner CV", "status": "Received", "attachment": other.file_url, "idx": 1})
		rehire_row.db_insert()
		self.addCleanup(lambda: frappe.db.delete(ROW, {"parent": rehire}))
		self._person(status="Left", relieving_date=add_months(today(), -7))
		frappe.db.commit()
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists("File", old.name), "this person's own copy is gone")
		self.assertTrue(frappe.db.exists("File", other.name), "the rehire's File row survives")
		self.assertTrue(frappe.db.exists("File", held_file.name), "the held joiner row's file survives")
		self.assertTrue(frappe.db.exists(ROW, rehire_row.name))
		self.assertTrue(self._on_disk(other), "the bytes survive: another row still holds them")

	def test_a_row_edited_to_point_at_somebody_elses_file_deletes_the_row_and_not_the_file(self):
		"""The address on a document row can be edited by anyone who can save the Employee."""
		foreign = frappe.get_doc({"doctype": "File", "file_name": "payslip-of-someone-else.png", "is_private": 1,
		                          "content": b"s189 foreign file " + frappe.generate_hash(length=6).encode()}).insert(ignore_permissions=True)
		self.files.append(foreign.name)
		row = frappe.get_doc({"doctype": ROW, "parent": self.person, "parenttype": "Employee", "parentfield": "employee_documents",
		                      "document_type": "Joiner CV", "status": "Received", "attachment": foreign.file_url, "idx": 1})
		row.db_insert()
		self._person(status="Left", relieving_date=add_months(today(), -7))
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists(ROW, row.name))
		self.assertTrue(frappe.db.exists("File", foreign.name), "a file that is not this person's copy is never deleted")
		self.assertTrue(self._on_disk(foreign))

	def test_a_file_attached_to_this_employee_is_this_persons_own(self):
		own = frappe.get_doc({"doctype": "File", "file_name": "cv-attached.png", "is_private": 1, "attached_to_doctype": "Employee",
		                      "attached_to_name": self.person,
		                      "content": b"s189 attached " + frappe.generate_hash(length=6).encode()}).insert(ignore_permissions=True)
		self.files.append(own.name)
		row = frappe.get_doc({"doctype": ROW, "parent": self.person, "parenttype": "Employee", "parentfield": "employee_documents",
		                      "document_type": "Joiner CV", "status": "Received", "attachment": own.file_url, "idx": 1})
		row.db_insert()
		self._person(status="Left", relieving_date=add_months(today(), -7))
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists("File", own.name))


class TestTheSourcesAreAnExplicitList(_Base):
	def test_every_joiner_source_in_the_log_is_in_the_list_or_this_fails(self):
		"""m2. A new source whose name starts "Joiner" must be decided on, not swept into the five-year deletion."""
		options = frappe.get_meta(LOG).get_field("source").options.split("\n")
		self.assertEqual(sorted(o for o in options if o.startswith("Joiner")), sorted(ret.JOINER_SOURCES))
		self.assertEqual(sorted(ret.joiner_sources()), sorted(ret.JOINER_SOURCES))


class TestTheJoinerAuditTrail(_Base):
	def _joiner(self, employee=None, closed_years=None, hold=0, mobile="+91 98100 18921"):
		row = fx.a_row(full_name="S189 Audit", login_id=mobile, company=COMPANY)
		changes = {"legal_hold": hold, "employee": employee}
		if closed_years is not None:
			changes["closed_on"] = add_years(now(), -closed_years)
		frappe.db.set_value(DOCTYPE, row.name, changes, update_modified=False)
		for source in ("Joiner marked joined", "Joiner login handed over", "Check-in photo"):
			frappe.get_doc({"doctype": LOG, "reference_name": row.name, "source": source, "viewed_by": "Administrator",
			                "viewed_at": now(), "viewed_on_date": today(), "company": COMPANY}).insert(ignore_permissions=True)
		frappe.db.commit()
		return row.name

	def _left(self, years_ago):
		self._person(status="Left", relieving_date=add_years(today(), -years_ago) if years_ago is not None else None)

	def _joiner_rows(self, name):
		return frappe.db.count(LOG, {"reference_name": name, "source": ("in", ret.joiner_sources())})

	def test_someone_who_left_over_five_years_ago_loses_the_joiner_rows_and_nothing_else(self):
		"""AC-126, AC-129."""
		name = self._joiner(employee=self.person)
		self._left(6)
		self.assertEqual(ret.delete_the_audit_rows(), 1)
		self.assertEqual(self._joiner_rows(name), 0)
		self.assertEqual(frappe.db.count(LOG, {"reference_name": name, "source": "Check-in photo"}), 1, "other sources are never touched")
		self.assertEqual(ret.delete_the_audit_rows(), 0, "AC-126: a second run finds nothing")

	def test_someone_who_left_under_five_years_ago_or_works_here_or_has_no_exit_date_is_kept(self):
		"""AC-127."""
		name = self._joiner(employee=self.person)
		for status, years in (("Left", 4), ("Active", None), ("Left", None)):
			with self.subTest(status=status, years=years):
				if status == "Left":
					self._left(years)
				else:
					self._person(status="Active", relieving_date=add_years(today(), -9))
				self.assertEqual(ret.delete_the_audit_rows(), 0)
				self.assertEqual(self._joiner_rows(name), 2)

	def test_a_person_who_never_joined_goes_five_years_after_the_row_closed(self):
		"""AC-128."""
		old = self._joiner(closed_years=6, mobile="+91 98100 18922")
		recent = self._joiner(closed_years=4, mobile="+91 98100 18923")
		open_row = self._joiner(closed_years=None, mobile="+91 98100 18924")
		self.assertEqual(ret.delete_the_audit_rows(), 1)
		self.assertEqual(self._joiner_rows(old), 0)
		self.assertEqual(self._joiner_rows(recent), 2)
		self.assertEqual(self._joiner_rows(open_row), 2, "a row that never closed is kept")

	def test_legal_hold_keeps_them(self):
		"""AC-130."""
		name = self._joiner(employee=self.person, hold=1)
		self._left(9)
		self.assertEqual(ret.delete_the_audit_rows(), 0)
		self.assertEqual(self._joiner_rows(name), 2)
		never = self._joiner(closed_years=9, hold=1, mobile="+91 98100 18925")
		self.assertEqual(ret.delete_the_audit_rows(), 0)
		self.assertEqual(self._joiner_rows(never), 2)


class TestTheMigrateStepThatGivesSystemManagersTheClocks(_Base):
	"""Architect n1 (fix round 3). A site that already has its own permission rows for Employee Document Type ignores
	the DocType file, so migrate adds the two level-1 rows: System Manager reads and writes, HR Manager only reads.
	A second run adds nothing."""

	def _rows(self):
		return frappe.get_all("Custom DocPerm", filters={"parent": "Employee Document Type", "permlevel": 1},
		                      fields=["name", "role", "read", "write"], order_by="role")

	def test_it_adds_the_two_level_one_rows_once(self):
		if not frappe.db.exists("Custom DocPerm", {"parent": "Employee Document Type"}):
			self.skipTest("this site has no custom permission rows for the type, so the step is meant to do nothing")
		frappe.db.delete("Custom DocPerm", {"parent": "Employee Document Type", "permlevel": 1})
		frappe.db.commit()
		self.assertEqual(self._rows(), [], "control: the level-1 rows are gone before the step runs")
		ret.let_system_managers_set_the_clocks()
		rows = [(r.role, r.read, r.write) for r in self._rows()]
		self.assertEqual(rows, [("HR Manager", 1, 0), ("System Manager", 1, 1)])
		ret.let_system_managers_set_the_clocks()
		self.assertEqual(len(self._rows()), 2, "a second run adds nothing")
