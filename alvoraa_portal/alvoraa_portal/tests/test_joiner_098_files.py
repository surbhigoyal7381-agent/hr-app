"""Slice 098, wave A: which stored file belongs to which document, retakes that
replace, the cap of 12, and the words a refusal uses.

The oracle for "which file" is the stored name, which is `joiner-<row>-<type>`
plus an extension, with six hex characters between the two when Frappe found
the name taken. Matching on `in` let "PAN" be satisfied by "PAN card".
"""

import json
import os
import re
from unittest import mock

import frappe

from alvoraa_portal import joiner_invite, joiner_public
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	COLUMN_FOR_TICK,
)
from alvoraa_portal.tests import fixtures_189
from alvoraa_portal.tests import fixtures_078 as fx78
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.fixtures_045 import Wave4Base, own_user

DOCTYPE = "Alvoraa Joiner Submission"
TYPE = "Employee Document Type"


def _on_disk(url):
	return os.path.exists(frappe.get_site_path(*url.strip("/").split("/")))


class _Base(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.hr = own_user("s098fhr", ("Employee", "HR User"))

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		fx.clear_the_rows()
		fx.switch_the_form_on()
		fx.allow_sign_in_by_mobile(True)
		self._made_types = []
		self.addCleanup(self._clean)

	def _clean(self):
		frappe.set_user("Administrator")
		fx.clear_the_rows()
		fx.switch_the_form_off()
		for name in self._made_types:
			if frappe.db.exists(TYPE, name):
				frappe.delete_doc(TYPE, name, force=True, ignore_permissions=True)
		frappe.db.commit()

	def types(self, *names, required=()):
		"""Ask for these document types, creating any that do not exist."""
		for name in names:
			if not frappe.db.exists(TYPE, name):
				frappe.get_doc({"doctype": TYPE, "document_type_name": name,
				                "category": "Employment", "collect_from": "Employee",
				                }).insert(ignore_permissions=True)
				self._made_types.append(name)
		frappe.db.set_default("alvoraa_joiner_document_types", ",".join(names))
		frappe.db.set_default("alvoraa_joiner_required_documents", ",".join(required))
		frappe.db.commit()

	def joiner(self, n=1):
		frappe.set_user(self.hr)
		row = fx.a_row(full_name="S098F Joiner", login_id="+91 98100 0980%d" % n)
		joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name))
		frappe.set_user("Administrator")
		self.row = row.name
		self.account = frappe.db.get_value(DOCTYPE, row.name, "user")
		return row.name

	def send(self, kind, blob=None, size=(120, 90)):
		"""An upload as the joiner. A different picture each call unless a blob
		is given, because identical bytes share one file on disk."""
		blob = blob or fx78.png_with_gps(size=size)
		frappe.set_user(self.account)
		try:
			with fx78.with_documents_plan():
				return joiner_public.upload_invite_file(
					document_type=kind, filename="x.png", data=fx78.as_b64(blob))
		finally:
			frappe.set_user("Administrator")

	def held(self):
		# The JOINER's files. HR's CV and offer letter (slice 189) are on every row, and are not theirs.
		return joiner_public._my_files(self.row)

	def of(self, type_name):
		return [f for f in self.held()
		        if joiner_public._is_the_file_for(f.file_name, self.row, type_name)]


class TestWhichFileIsWhose(_Base):
	def test_pan_is_not_satisfied_by_pan_card(self):
		"""AC-92. Today's `in` check says it is."""
		self.types("S098 PAN", "S098 PAN card", required=("S098 PAN", "S098 PAN card"))
		self.joiner()
		self.send("S098 PAN card")
		doc = frappe.get_doc(DOCTYPE, self.row)
		frappe.set_user(self.account)
		try:
			short = joiner_public.what_is_still_needed(doc)
		finally:
			frappe.set_user("Administrator")
		self.assertIn("S098 PAN", short)
		self.assertNotIn("S098 PAN card", short)

	def test_a_retake_leaves_the_other_types_file_alone(self):
		self.types("S098 PAN", "S098 PAN card")
		self.joiner()
		self.send("S098 PAN", size=(100, 100))
		before = [f.name for f in self.of("S098 PAN")]
		self.send("S098 PAN card", size=(110, 100))
		self.send("S098 PAN card", size=(120, 100))
		self.assertEqual([f.name for f in self.of("S098 PAN")], before)
		self.assertEqual(len(self.of("S098 PAN card")), 1)

	def test_a_name_carrying_frappes_hex_tail_still_counts_as_sent(self):
		"""The proof that the tail case really happens: a retake is named with a
		tail, because the old file still held the plain name when it was stored."""
		self.types("S098 PAN")
		self.joiner()
		self.send("S098 PAN", size=(100, 100))
		self.send("S098 PAN", size=(130, 100))
		names = [f.file_name for f in self.of("S098 PAN")]
		self.assertEqual(len(names), 1)
		self.assertRegex(names[0], r"^joiner-.+-S098 PAN[0-9a-f]{6}\.jpg$")
		self.assertEqual(joiner_public._sent_types(self.row, self.held(),
		                 [{"name": "S098 PAN"}]), ["S098 PAN"])

	def test_a_name_longer_than_40_is_refused_and_no_file_is_made(self):
		"""AC-94, and AC-93: two names sharing their first 40 characters can
		never satisfy each other because neither can be sent."""
		a = "S098 " + "b" * 36 + "1"
		b = "S098 " + "b" * 36 + "2"
		self.types(a, b)
		self.joiner()
		for t in (a, b):
			with self.subTest(t=t[-2:]):
				frappe.set_user(self.account)
				try:
					with fx78.with_documents_plan():
						with self.assertRaises(frappe.ValidationError) as caught:
							joiner_public.upload_invite_file(
								document_type=t, filename="x.png",
								data=fx78.as_b64(fx78.png_with_gps(size=(90, 90))))
				finally:
					frappe.set_user("Administrator")
				self.assertIn("We cannot take this document through the form",
				              str(caught.exception))
		self.assertEqual(self.held(), [])

	def test_a_type_that_is_another_type_plus_six_hex_is_refused(self):
		self.types("S098 TAX", "S098 TAXa1b2c3")
		self.joiner()
		frappe.set_user(self.account)
		try:
			with fx78.with_documents_plan():
				with self.assertRaises(frappe.ValidationError):
					joiner_public.upload_invite_file(
						document_type="S098 TAXa1b2c3", filename="x.png",
						data=fx78.as_b64(fx78.png_with_gps(size=(90, 90))))
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.held(), [])

	def test_a_type_called_photo_and_the_photograph_never_satisfy_each_other(self):
		"""AC-95."""
		self.types("Photo")
		self.joiner()
		self.send(joiner_public.PHOTO_TYPE, size=(200, 200))
		self.assertEqual(self.of("Photo"), [], "the photograph satisfied a type called Photo")
		self.assertEqual(len([f for f in self.held()
		                      if "-__photo__" in f.file_name]), 1)
		self.send("Photo", size=(150, 150))
		mine = self.of("Photo")
		self.send(joiner_public.PHOTO_TYPE, size=(210, 210))
		self.assertEqual([f.name for f in self.of("Photo")], [f.name for f in mine],
		                 "a photograph retake replaced the Photo document")
		self.assertEqual(len([f for f in self.held()
		                      if "-__photo__" in f.file_name]), 1)

	def test_a_legacy_photo_file_is_replaced_by_a_new_photograph(self):
		self.types("S098 PAN")
		self.joiner()
		# `joiner-<row>-photo.png`, as before 098, and OWNED BY THE JOINER, as the
		# upload endpoint made it: the replace deletes it with no bypass, and
		# Frappe lets the owner of a File delete it.
		old = fx.attach_a_file(self.row, "photo")
		frappe.db.set_value("File", old.name, "owner", self.account)
		self.assertEqual(len(self.held()), 1)
		self.send(joiner_public.PHOTO_TYPE, size=(180, 180))
		names = [f.file_name for f in self.held()]
		self.assertEqual(len(names), 1)
		self.assertIn("-__photo__", names[0])

	def test_a_file_the_joiner_does_not_own_is_not_deleted_by_a_retake(self):
		"""The replace-on-retake delete holds no `ignore_permissions` (the
		`test_portal_security_010` ceiling on this module is 3). The price: a
		file with this joiner's stem that ANOTHER login owns cannot be replaced,
		and the upload is refused in plain words, with nothing stored and nothing lost. Pinned so
		that choice is on record and cannot change by accident."""
		self.types("S098 PAN")
		self.joiner()
		other = fx.attach_a_file(self.row, "S098 PAN")   # owned by Administrator
		frappe.set_user(self.account)
		try:
			with fx78.with_documents_plan():
				with self.assertRaises(frappe.ValidationError) as caught:
					joiner_public.upload_invite_file(
						document_type="S098 PAN", filename="x.png",
						data=fx78.as_b64(fx78.png_with_gps(size=(150, 100))))
		finally:
			frappe.db.rollback()
			frappe.set_user("Administrator")
		said = str(caught.exception)
		self.assertIn("We could not replace that file", said)
		self.assertIn("what you sent before is safe", said)
		self.assertNotIn("Insufficient Permission", said)
		self.assertEqual([f.name for f in self.of("S098 PAN")], [other.name])
		self.assertTrue(_on_disk(other.file_url))


class TestRetakeReplaces(_Base):
	def test_one_row_and_the_old_bytes_are_gone(self):
		"""AC-97. The disk, not the row count."""
		self.types("S098 PAN")
		self.joiner()
		self.send("S098 PAN", size=(100, 100))
		old = self.of("S098 PAN")[0]
		self.assertTrue(_on_disk(old.file_url))
		self.send("S098 PAN", size=(140, 100))
		now = self.of("S098 PAN")
		self.assertEqual(len(now), 1)
		self.assertNotEqual(now[0].name, old.name)
		self.assertFalse(_on_disk(old.file_url), "the replaced file is still on disk")
		self.assertTrue(_on_disk(now[0].file_url))

	def test_shared_bytes_survive_for_the_other_type(self):
		"""AC-98. Byte-identical content for two types shares one file."""
		self.types("S098 PAN", "S098 Letter")
		self.joiner()
		same = fx78._one_page_pdf()
		self.send("S098 PAN", blob=same)
		self.send("S098 Letter", blob=same)
		letter = self.of("S098 Letter")[0]
		self.send("S098 PAN", size=(100, 100))     # a different file replaces the PDF
		self.assertTrue(_on_disk(letter.file_url),
		                "the other type's bytes were deleted with the replaced row")

	def test_a_failure_after_the_new_file_keeps_the_old_one_and_orphans_nothing(self):
		"""AC-99 and AC-100. The delete of the old row is made to fail."""
		self.types("S098 PAN")
		self.joiner()
		self.send("S098 PAN", size=(100, 100))
		old = self.of("S098 PAN")[0]
		stem = f"joiner-{self.row}-S098 PAN"
		listing = lambda: sorted(n for n in os.listdir(frappe.get_site_path("private", "files"))
		                         if n.startswith(stem))
		before = listing()
		frappe.set_user(self.account)
		try:
			with fx78.with_documents_plan(), mock.patch(
					"frappe.delete_doc", side_effect=RuntimeError("disk")):
				with self.assertRaises(RuntimeError):
					joiner_public.upload_invite_file(
						document_type="S098 PAN", filename="x.png",
						data=fx78.as_b64(fx78.png_with_gps(size=(150, 100))))
		finally:
			frappe.db.rollback()
			frappe.set_user("Administrator")
		held = self.of("S098 PAN")
		self.assertEqual([f.name for f in held], [old.name])
		self.assertTrue(_on_disk(old.file_url))
		self.assertEqual(listing(), before, "the new file's bytes were left on disk")

	def test_the_row_is_locked_before_anything_is_counted(self):
		"""AC-104, structurally: a two-thread race is not run here (not checked).
		What is proved is that the lock is taken, and taken before the read."""
		self.types("S098 PAN")
		self.joiner()
		calls = []
		real_get_value = frappe.db.get_value
		real_files = joiner_public._my_files

		def spy_get_value(*a, **kw):
			if kw.get("for_update"):
				calls.append(("lock", a[:3]))
			return real_get_value(*a, **kw)

		def spy_files(sub):
			calls.append(("read", sub))
			return real_files(sub)

		with mock.patch.object(frappe.db, "get_value", side_effect=spy_get_value), \
				mock.patch.object(joiner_public, "_my_files", side_effect=spy_files):
			self.send("S098 PAN", size=(100, 100))
		kinds = [c[0] for c in calls]
		self.assertIn("lock", kinds)
		self.assertLess(kinds.index("lock"), kinds.index("read"))
		self.assertEqual(calls[kinds.index("lock")][1], (DOCTYPE, self.row, "name"))


class TestTheCaps(_Base):
	def test_twelve_are_accepted_the_thirteenth_is_refused_and_a_retake_is_not(self):
		"""AC-101 and AC-102."""
		names = [f"S098 Doc {i:02d}" for i in range(12)]
		self.types(*names)
		self.joiner()
		for i, n in enumerate(names):
			self.send(n, size=(60 + i, 60))
		self.assertEqual(len(self.held()), 12)
		with self.assertRaises(frappe.ValidationError) as caught:
			self.send(joiner_public.PHOTO_TYPE, size=(300, 300))
		text = str(caught.exception)
		self.assertIn("as many as we can take", text)
		self.assertNotIn("first day", text)
		self.send(names[3], size=(90, 61))
		self.assertEqual(len(self.held()), 12)

	def test_a_retake_near_the_byte_ceiling_is_accepted_and_a_new_type_is_not(self):
		"""AC-103, with the ceiling set to what is held, so the sums are exact."""
		self.types("S098 Doc A", "S098 Doc B", "S098 Doc C")
		self.joiner()
		pdf = fx78._one_page_pdf()
		self.send("S098 Doc A", blob=pdf)
		self.send("S098 Doc B", blob=pdf)
		held = sum(f.file_size for f in self.held())
		with mock.patch.object(joiner_public, "MAX_BYTES_PER_JOINER", held):
			for _i in range(4):
				self.send("S098 Doc A", blob=pdf)
			with self.assertRaises(frappe.ValidationError):
				self.send("S098 Doc C", blob=pdf)
		self.assertEqual(sum(f.file_size for f in self.held()), held)

	def test_the_numbers(self):
		self.assertEqual(joiner_public.MAX_FILES_PER_JOINER, 12)
		self.assertEqual(joiner_public.MAX_BYTES_PER_JOINER, 20 * 1024 * 1024)
		self.assertEqual(joiner_public.save_draft.__alvoraa_limit__[2], 120)
		self.assertEqual(joiner_public.upload_invite_file.__alvoraa_limit__[2], 40)


class TestTheWords(_Base):
	def test_labels_hold_the_nine_ticks_and_full_name_and_match_the_page(self):
		"""AC-69, AC-70."""
		from alvoraa_portal.tests.test_joiner_words_305 import _joining_labels

		# Slice 189: gender and date of birth are asked of everybody, so they carry labels too.
		self.assertEqual(set(joiner_public._LABELS),
		                 {"full_name"} | set(COLUMN_FOR_TICK) | set(joiner_public.ALWAYS_ASKED))
		self.assertEqual(len(COLUMN_FOR_TICK), 9)
		page = _joining_labels()
		for tick, words in joiner_public._LABELS.items():
			with self.subTest(tick=tick):
				self.assertEqual(page[tick][0], words)

	def test_a_missing_second_contact_is_refused_by_its_label(self):
		frappe.db.set_default("alvoraa_joiner_fields", ",".join(COLUMN_FOR_TICK))
		frappe.db.set_default("alvoraa_joiner_required_fields",
		                      "alvoraa_second_relation,alvoraa_second_emergency_phone_number")
		frappe.db.commit()
		self.joiner()
		short = joiner_public.what_is_still_needed(frappe.get_doc(DOCTYPE, self.row))
		self.assertIn("Second contact: how they are related to you", short)
		self.assertIn("Second contact: their phone number", short)
		self.assertFalse([s for s in short if "alvoraa_" in s])
