"""Slice 189, counsel C3 and C9: employee documents by their clock, and the end of the joiner audit trail.
AC-99 to AC-105 (documents), AC-126 to AC-131 (audit rows). Irreversible deletion, so every "kept" case is
tested as hard as every "deleted" one."""
import json

import frappe
from frappe.utils import add_months, add_years, now, today

from alvoraa_portal import employee_document_retention as ret
from alvoraa_portal import joiner_joined
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.fixtures_045 import COMPANY, Wave4Base, own_employee

DOCTYPE = "Alvoraa Joiner Submission"
LOG = "Alvoraa Photo Access Log"
ROW = "Employee Document"


class _Base(Wave4Base):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		joiner_joined.make_the_hr_only_types()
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


class TestTheClocksAreSet(_Base):
	def test_the_three_types_carry_counsels_numbers(self):
		"""AC-99."""
		got = {t: frappe.db.get_value("Employee Document Type", t, ["keep_months", "counted_from"], as_dict=True)
		       for t in ret.CLOCKS}
		self.assertEqual({t: (v.keep_months, v.counted_from) for t, v in got.items()}, ret.CLOCKS)
		self.assertEqual(ret.CLOCKS, {"Offer letter": (60, "Exit date"), "CV": (6, "Exit date"),
		                              "Other interview documents": (12, "Joining date")})

	def test_a_tenants_own_type_of_the_same_name_gets_no_clock(self):
		"""AC-103. A type that is not HR only is left exactly as it is."""
		frappe.db.set_value("Employee Document Type", "CV", {"hr_only": 0, "keep_months": 0, "counted_from": ""})
		try:
			ret.set_the_clocks()
			self.assertFalse(frappe.db.get_value("Employee Document Type", "CV", "keep_months"))
		finally:
			frappe.db.set_value("Employee Document Type", "CV", {"hr_only": 1, "keep_months": 6, "counted_from": "Exit date"})
			frappe.db.commit()


class TestDocumentsByTheirClock(_Base):
	def test_an_offer_letter_goes_after_five_years_from_exit_and_not_before(self):
		"""AC-100, AC-101."""
		row, file, _ = self._doc("Offer letter")
		self._person(status="Left", relieving_date=add_months(today(), -59))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists(ROW, row))
		self._person(relieving_date=add_months(today(), -61))
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists(ROW, row), "the child row is gone")
		self.assertFalse(frappe.db.exists("File", file), "the file row is gone")
		self.assertEqual(frappe.db.count(LOG, {"source": ret.SOURCE, "employee": self.person, "document_type": "Offer letter"}), 1)

	def test_a_cv_goes_after_six_months_from_exit_and_its_earlier_copies_go_with_it(self):
		row, file, olds = self._doc("CV", earlier=True)
		self._person(status="Left", relieving_date=add_months(today(), -7))
		self.assertEqual(ret.delete_the_documents()["deleted"], 1)
		self.assertFalse(frappe.db.exists("File", file))
		for old in olds:
			self.assertFalse(frappe.db.exists("File", old), "AC-101: the earlier copy goes too")

	def test_left_with_no_relieving_date_is_kept_and_counted(self):
		"""AC-102. Never delete on a guess."""
		row, file, _ = self._doc("CV")
		self._person(status="Left", relieving_date=None)
		out = ret.delete_the_documents()
		self.assertEqual(out["deleted"], 0)
		self.assertGreaterEqual(out["kept_no_exit_date"], 1)
		self.assertTrue(frappe.db.exists(ROW, row) and frappe.db.exists("File", file))

	def test_an_active_persons_cv_and_offer_letter_are_never_deleted(self):
		cv, _f1, _ = self._doc("CV")
		offer, _f2, _ = self._doc("Offer letter")
		self._person(status="Active", relieving_date=add_months(today(), -100), date_of_joining=add_months(today(), -200))
		self.assertEqual(ret.delete_the_documents()["deleted"], 0)
		self.assertTrue(frappe.db.exists(ROW, cv) and frappe.db.exists(ROW, offer))

	def test_interview_notes_go_twelve_months_after_joining_even_while_employed(self):
		row, file, _ = self._doc("Other interview documents")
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
			self._doc("CV")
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
		self.assertEqual(ret.delete_the_audit_rows(), 0, "AC-131: a second run finds nothing")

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
