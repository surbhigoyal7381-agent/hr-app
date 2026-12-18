"""Slice 098, wave A: things that must stay true, pinned so a bad merge fails CI.

Each one is cheap and names the AC it keeps alive.
"""

import inspect
import os
import re

import frappe
import hrms.alvoraa_org_structure.settings as org_settings
from frappe.tests.utils import FrappeTestCase

import alvoraa_portal
from alvoraa_portal import employee_field_rights, joiner_public, joiner_to_employee
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	COLUMN_FOR_TICK,
	JOINER_FIELDS,
	erase,
)
from alvoraa_portal.tests import fixtures_079 as fx

APP = os.path.dirname(os.path.abspath(alvoraa_portal.__file__))
SECOND = ("alvoraa_second_person_to_be_contacted", "alvoraa_second_relation",
          "alvoraa_second_emergency_phone_number")


def _calls_of(opening, source):
	"""Every call that starts with `opening` in `source`, each as the text between
	its brackets. Walks the brackets so a `)` inside a string does not end a call,
	which is what lets a test find a call without naming any word shown on screen.
	"""
	out = []
	at = source.find(opening)
	while at != -1:
		i = at + len(opening)
		depth, quote, escaped = 1, "", False
		while i < len(source) and depth:
			ch = source[i]
			if escaped:
				escaped = False
			elif ch == "\\":
				escaped = True
			elif quote:
				if ch == quote:
					quote = ""
			elif ch in "\"'`":
				quote = ch
			elif ch == "(":
				depth += 1
			elif ch == ")":
				depth -= 1
			i += 1
		out.append(source[at + len(opening):i - 1])
		at = source.find(opening, i)
	return out


class TestPins(FrappeTestCase):
	def test_ac124_nine_ticks_the_columns_and_the_employee_fields(self):
		self.assertEqual(len(COLUMN_FOR_TICK), 9)
		for column in ("second_emergency_contact_name", "second_emergency_relation",
		               "second_emergency_phone"):
			self.assertIn(column, JOINER_FIELDS)
		meta = frappe.get_meta("Employee")
		for name in SECOND:
			with self.subTest(field=name):
				field = meta.get_field(name)
				self.assertEqual(field.fieldtype, "Data")
				self.assertFalse(field.permlevel)
				self.assertIn(name, employee_field_rights.SELF_EDITABLE)
		self.assertEqual(meta.get_field(SECOND[2]).options, "Phone")

	def test_ac124_erase_clears_the_second_contact(self):
		frappe.set_user("Administrator")
		row = fx.a_row(full_name="S098P Pin", login_id="+91 98100 09890")
		for column in ("second_emergency_contact_name", "second_emergency_relation",
		               "second_emergency_phone"):
			row.db_set(column, "x", update_modified=False)
		erase(row.name, why="pin test", force=True)
		after = frappe.db.get_value(row.name and "Alvoraa Joiner Submission", row.name,
		                            ["second_emergency_contact_name",
		                             "second_emergency_relation", "second_emergency_phone"])
		self.assertEqual(tuple(after), (None, None, None))
		fx.clear_the_rows()

	def test_ac125_the_docstrings_count_what_is_there(self):
		source = open(os.path.join(APP, "joiner_to_employee.py"), encoding="utf-8").read()
		for stale in ("seven values", "six details", "The seven values"):
			self.assertNotIn(stale, source)
		self.assertIn("ten values", source)

	def test_ac127_the_page_stores_nothing_in_the_browser(self):
		page = open(os.path.join(APP, "www", "joining.html"), encoding="utf-8").read()
		code = re.sub(r"/\*.*?\*/|<!--.*?-->", "", page, flags=re.S)
		self.assertEqual(code.count("sendBeacon"), 0)
		for word in ("localStorage", "sessionStorage", "indexedDB", "serviceWorker"):
			with self.subTest(word=word):
				self.assertNotIn(word, code)
		self.assertEqual(code.count("fetch("), 1, "fetch is used outside post()")

	def test_ac128_four_joiner_endpoints_all_post_none_guest_none_names_a_row(self):
		source = inspect.getsource(joiner_public)
		self.assertEqual(source.count("@frappe.whitelist("), 4)
		self.assertEqual(source.count('@frappe.whitelist(methods=["POST"])'), 4)
		self.assertNotIn("allow_guest=True", source)
		for fn in (joiner_public.open_invite, joiner_public.save_draft,
		           joiner_public.submit_invite, joiner_public.upload_invite_file):
			with self.subTest(fn=fn.__name__):
				args = set(inspect.signature(fn).parameters)
				self.assertFalse(args & {"name", "submission", "row", "doctype"})

	def test_ac132_the_two_clocks_are_unchanged(self):
		self.assertEqual(org_settings.DEFAULTS["alvoraa_joiner_not_hired_days"], 180)
		self.assertEqual(org_settings.DEFAULTS["alvoraa_joiner_document_days"], 45)

	def test_the_photograph_copy_is_the_only_new_ignore_permissions_in_the_link(self):
		"""AC-148, as far as a text check can say it: `joiner_to_employee.py`
		carries no `ignore_permissions` at all (the one on the new File lives in
		`employee_photo._store`)."""
		source = inspect.getsource(joiner_to_employee)
		self.assertNotIn("ignore_permissions=True", source)

	def test_the_link_dialog_tells_hr_about_the_photograph_before_they_press_link(self):
		"""Spec 13.6. The person approving the link is told, BEFORE the irreversible
		press, that the photograph becomes the staff photo. A source check: the
		dialog is Desk JavaScript with no DOM test.

		ALV-722: this test finds its boundaries in CODE, never in a button word.
		It used to cut the text at the button label "Link it". Slice 182 renamed
		that button, so the cut raised ValueError and the test errored without
		checking anything - it looked like a failure, but it had stopped testing.
		A UI word will be renamed again; `frappe.warn` and `linkItNow` will not.
		"""
		path = os.path.join(APP, "public", "js", "alvoraa_joiner_submission.js")
		with open(path, encoding="utf-8") as f:
			source = f.read()

		# The one frappe.warn( that leads to linkItNow is the link dialog.
		calls = [c for c in _calls_of("frappe.warn(", source) if "linkItNow(" in c]
		self.assertEqual(len(calls), 1,
		                 "expected exactly one frappe.warn() that calls linkItNow()")

		# Everything before the callback is what the person reads before pressing.
		before_the_press = calls[0][:calls[0].index("linkItNow(")]
		before_the_press = re.sub(r'"\s*\+\s*"', "", before_the_press)  # split over lines
		self.assertIn("Their photograph, if they sent one, becomes {0}'s staff photo.",
		              before_the_press)
