"""Slice 098, wave A: the joiner's photograph becomes the new employee's staff
picture when HR links the two (AC-141 to AC-148).

It is a COPY into a new `File` owned by the Employee, never a pointer at the
joiner's file, because the joiner's file goes at 45 days and a pointer would
make the picture vanish. And it is all four of `employee_photo`'s steps: with
the third missing, the next Desk save of that Employee raises.
"""

import io
from unittest import mock

import frappe

from alvoraa_portal import employee_photo, joiner_to_employee as j2e
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests import test_joiner_to_employee_082 as t082

DOCTYPE = "Alvoraa Joiner Submission"


class TestThePhotographAtLink(t082._Base):
	def setUp(self):
		super().setUp()
		self._clear_the_employee()
		self.addCleanup(self._clear_the_employee)

	def _clear_the_employee(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.employee, "image", None)
		user = frappe.db.get_value("Employee", self.employee, "user_id")
		if user:
			frappe.db.set_value("User", user, "user_image", None)
		for field in (employee_photo.IMAGE_FIELD, employee_photo.THUMB_FIELD):
			employee_photo._delete_files(self.employee, field)
		frappe.db.commit()

	def _photograph_on(self, submission, name=None):
		jpeg = employee_photo._reencode(fx.png_with_gps(size=(900, 700)),
		                                employee_photo.STORED_EDGE,
		                                employee_photo.STORED_QUALITY)
		row = frappe.get_doc({
			"doctype": "File",
			"file_name": name or f"joiner-{submission}-__photo__.jpg",
			"attached_to_doctype": DOCTYPE, "attached_to_name": submission,
			"is_private": 1, "content": jpeg,
		}).insert(ignore_permissions=True)
		self._files.append(row.name)
		return row

	def _link(self, submission):
		frappe.set_user(self.hr)
		try:
			return j2e.link_the_employee(submission=submission, employee=self.employee)
		finally:
			frappe.set_user("Administrator")

	def test_the_photograph_becomes_the_staff_picture_in_four_steps(self):
		"""AC-141, AC-142, AC-143."""
		from PIL import Image

		name = self._submission()
		mine = self._photograph_on(name)
		out = self._link(name)
		self.assertEqual(out["photograph"], "copied")

		image = frappe.db.get_value("Employee", self.employee, "image")
		self.assertTrue(image)
		new = frappe.get_doc("File", {"file_url": image, "attached_to_doctype": "Employee"})
		self.assertEqual(new.attached_to_name, self.employee)
		self.assertEqual(new.attached_to_field, "image")
		self.assertTrue(new.is_private)
		self.assertTrue(new.file_name.startswith(f"employee-{self.employee}-photo"))
		self.assertNotEqual(new.name, mine.name, "Employee.image points at the joiner's own file")
		self.assertTrue(frappe.db.exists("File", mine.name), "the joiner's file was moved")

		blob = new.get_content(encodings=[])
		with Image.open(io.BytesIO(blob)) as img:
			self.assertEqual(img.format, "JPEG")
			self.assertLessEqual(max(img.size), employee_photo.STORED_EDGE)
		self.assertEqual(fx.exif_of(blob), {})

		user = frappe.db.get_value("Employee", self.employee, "user_id")
		self.assertEqual(frappe.db.get_value("User", user, "user_image"), image)
		self.assertTrue(frappe.db.exists("File", {
			"attached_to_doctype": "Employee", "attached_to_name": self.employee,
			"attached_to_field": employee_photo.THUMB_FIELD}))

	def test_a_desk_save_of_that_employee_afterwards_does_not_raise(self):
		"""AC-144. Fails when `_keep_the_login_in_step` is skipped: ERPNext's
		`update_user()` then tries to insert a File from a url and raises."""
		name = self._submission()
		self._photograph_on(name)
		self._link(name)
		before = frappe.db.get_value("Employee", self.employee, "image")
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc("Employee", self.employee)
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "image"), before)

	def test_the_picture_outlives_the_joiners_own_file(self):
		"""AC-145. The joiner's file is deleted on its clock; the staff picture
		is a different row with different bytes' owner."""
		name = self._submission()
		mine = self._photograph_on(name)
		self._link(name)
		frappe.delete_doc("File", mine.name, force=True, ignore_permissions=True,
		                  delete_permanently=True)
		frappe.db.commit()
		image = frappe.db.get_value("Employee", self.employee, "image")
		self.assertTrue(frappe.db.exists("File", {"file_url": image}))
		self.assertTrue(frappe.get_doc("File", {"file_url": image}).get_content(encodings=[]))

	def test_no_photograph_means_the_link_still_works_and_says_so(self):
		"""AC-146."""
		name = self._submission()
		out = self._link(name)
		self.assertEqual(out["photograph"], "none_held")
		self.assertFalse(frappe.db.get_value("Employee", self.employee, "image"))
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "status"), "Made an employee")

	def test_an_existing_picture_is_never_overwritten(self):
		"""AC-147."""
		name = self._submission()
		self._photograph_on(name)
		frappe.db.set_value("Employee", self.employee, "image", "/private/files/theirs.jpg")
		out = self._link(name)
		self.assertEqual(out["photograph"], "already_has_one")
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "image"),
		                 "/private/files/theirs.jpg")

	def test_a_failed_copy_never_stops_the_link(self):
		"""A photograph must not block a hire."""
		name = self._submission()
		self._photograph_on(name)
		with mock.patch.object(employee_photo, "_store", side_effect=RuntimeError("disk")):
			out = self._link(name)
		self.assertEqual(out["photograph"], "could_not_copy")
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "status"), "Made an employee")

	def test_a_caller_without_write_on_the_employee_is_refused_before_any_file(self):
		"""AC-148."""
		name = self._submission()
		self._photograph_on(name)
		before = frappe.db.count("File", {"attached_to_doctype": "Employee",
		                                  "attached_to_name": self.employee})
		frappe.set_user(self.staff)
		try:
			with self.assertRaises(frappe.PermissionError):
				j2e.link_the_employee(submission=name, employee=self.employee)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": "Employee",
		                                          "attached_to_name": self.employee}), before)
