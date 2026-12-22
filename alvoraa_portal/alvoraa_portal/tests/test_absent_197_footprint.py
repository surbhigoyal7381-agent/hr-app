"""Slice 197 (ALV-756): what the slice does NOT do, and the words in Desk (AC-52, 53, 58, 64, 66)."""

import inspect
import os

import frappe

from alvoraa_portal import absent_without_leave as aw
from alvoraa_portal.tests.fixtures_197 import Base197


class Footprint197(Base197):
	def source(self):
		return inspect.getsource(aw.mark_left_from_absent_list)

	# AC-52, AC-53
	def test_no_bypass_and_the_order(self):
		src = self.source()
		for banned in ("ignore_permissions", "db.set_value", "commit(", "savepoint", "ignore_validate"):
			self.assertNotIn(banned, src)
		self.assertEqual(open(aw.__file__).read().count("ignore_permissions"), 0)
		self.assertLess(src.index("add_comment("), src.index("doc.save()"), "the note is written first")
		self.assertLess(src.index("doc.save()"), src.index("get_value(\"Employee\", employee, [\"status\""))

	# AC-64
	def test_adds_only_the_call(self):
		mine = {f.__name__ for f in frappe.whitelisted if getattr(f, "__module__", "") == aw.__name__}
		self.assertEqual(mine, {"absent_without_leave", "mark_left_from_absent_list"})
		hooks = os.path.join(os.path.dirname(aw.__file__), "hooks.py")
		self.assertNotIn("mark_left", open(hooks).read(), "no hook line, no job")

	# AC-58
	def test_no_new_message(self):
		p = self.listed("Anil", login=False)
		counts = lambda: [frappe.db.count(d) for d in ("Notification Log", "Email Queue", "Communication")]
		before = counts()
		self.call(self.conf_user, p)
		self.assertEqual(counts(), before)

	# AC-66, assumption A3
	def test_help_text_words(self):
		self.assertTrue(aw.HELP.endswith('It also adds a "Left?" button for managers and a "Mark left" button '
		                                 'for HR on each name. HR must confirm every case and tick that the '
		                                 'written notices were sent.'))
