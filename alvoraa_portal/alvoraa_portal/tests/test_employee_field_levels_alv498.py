"""ALV-498: the saved field levels follow the lists, both ways.

**What was wrong.** `employee_field_rights.lock_fields()` could only ever RAISE
a level, and it said nothing at all about a `SELF_EDITABLE` field - those names
are absent from its `wanted` map by construction. So a field locked at level 2
and added to `SELF_EDITABLE` afterwards kept the 2 for ever. The code read as
though the person could edit their own field; the saved lock said otherwise;
the saved lock wins.

**This is not a hypothetical.** On 29 Nov 2026 ALV-495's three emergency-contact
fields were created before their names were added to `SELF_EDITABLE`, so the
first run locked them at 2. The code was fixed and re-run and they stayed at 2.
That test could only go green after the Property Setters were deleted by hand -
see `_as_if_the_release_had_not_landed()` in
`test_second_emergency_contact_495.py`, which says so in as many words.

**The direction that actually costs money is the other one.** A field sitting
at 2 and moved to `LEVEL_1` would also have kept its 2. Level 2 is readable by
every role that reads Employee; level 1 is HR Manager alone. Bank and salary
fields would have stayed visible to colleagues while the list said they were
private. `test_a_field_moved_to_hr_manager_only_is_actually_tightened` is the
one to keep.

HOW THESE TESTS ARE BUILT. They do not touch any real Employee field. Each one
makes a throwaway Custom Field, lets the live `Custom Field.after_insert` hook
lock it the way a real deploy would, then widens or narrows a patched copy of
the lists and runs the routine. That is the real sequence of events from 29 Nov,
not a reconstruction of it.

READ THE PROPERTY SETTER, NOT ONLY THE META. Measured on Frappe 16.35.0 while
building ALV-487: the cached meta does not reliably refresh inside the same
process after a Property Setter changes. Every assertion below reads the saved
row, and checks the meta only after an explicit `clear_cache`.
"""

from unittest.mock import patch

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.tests import IntegrationTestCase

from alvoraa_portal import employee_field_rights as efr

EMPLOYEE = "Employee"
PROBE = "alv498_probe"


def _setter(fieldname=PROBE):
	"""The saved level, as a row - not as Frappe's idea of the meta."""
	return frappe.db.get_value(
		"Property Setter",
		{"doc_type": EMPLOYEE, "field_name": fieldname, "property": "permlevel"},
		["name", "value", "is_system_generated"], as_dict=True)


def _live_level(fieldname=PROBE):
	frappe.clear_cache(doctype=EMPLOYEE)
	df = frappe.get_meta(EMPLOYEE).get_field(fieldname)
	return None if df is None else (df.permlevel or 0)


class TestEmployeeFieldLevels498(IntegrationTestCase):
	def setUp(self):
		self._remove_probe()

	def tearDown(self):
		self._remove_probe()

	def _remove_probe(self):
		"""Take the probe field off Employee for good.

		THE COMMIT IS NOT TIDINESS. Creating a Custom Field runs an
		`ALTER TABLE`, and MariaDB commits the open transaction when it does -
		so the probe column survives the rollback at the end of a test while an
		uncommitted DELETE of it would not. Without this commit the first run
		left `alv498_probe` behind on the site, where the next test file in the
		same part would meet an Employee field that no code knows about.
		Measured 30 Nov 2026: the stray field and its Property Setter were still
		there after the suite finished.
		"""
		for name in frappe.get_all("Property Setter",
		                           filters={"doc_type": EMPLOYEE, "field_name": PROBE},
		                           pluck="name"):
			frappe.delete_doc("Property Setter", name, force=True, ignore_permissions=True)
		cf = frappe.db.get_value("Custom Field", {"dt": EMPLOYEE, "fieldname": PROBE})
		if cf:
			frappe.delete_doc("Custom Field", cf, force=True, ignore_permissions=True)
		frappe.clear_cache(doctype=EMPLOYEE)
		frappe.db.commit()

	def _make_probe(self):
		"""Create the field the way a release does, and let the hook lock it.

		`Custom Field.after_insert` runs `lock_new_custom_field`, which puts any
		field not on `SELF_EDITABLE` at level 2. Asserting that here is the
		precondition for everything below: if the field did NOT arrive at 2,
		these tests would pass without proving anything.
		"""
		frappe.get_doc({"doctype": "Custom Field", "dt": EMPLOYEE, "fieldname": PROBE,
		                "label": "ALV498 Probe", "fieldtype": "Data",
		                "insert_after": "cell_number"}).insert(ignore_permissions=True)
		frappe.clear_cache(doctype=EMPLOYEE)
		saved = _setter()
		self.assertIsNotNone(saved, "the probe was not locked on insert - the hook did not run")
		self.assertEqual(int(saved.value), 2)
		self.assertTrue(saved.is_system_generated,
		                "the routine's own setter must be marked system-generated, "
		                "or ALV-498's fix cannot tell it from a person's")

	# ---- the bug this ticket is about ------------------------------------

	def test_a_field_locked_before_the_list_grew_is_let_go(self):
		"""ALV-495's exact sequence: locked first, listed second.

		Before the fix this ended with the field still at 2 and nothing saying
		so. The person could not edit their own field while the list said they
		could.
		"""
		self._make_probe()

		with patch.object(efr, "SELF_EDITABLE", efr.SELF_EDITABLE + (PROBE,)):
			self.assertTrue(efr.lock_fields(), "the routine reported no change to make")

		self.assertEqual(int(_setter().value), 0,
		                 "the stale level-2 lock survived - this is ALV-498 itself")
		self.assertEqual(_live_level(), 0, "saved as 0 but the live meta still says otherwise")

	def test_a_field_moved_to_hr_manager_only_is_actually_tightened(self):
		"""The expensive direction. 2 is readable by every role that reads
		Employee; 1 is HR Manager alone. A salary field moved to `LEVEL_1`
		while sitting at 2 would have stayed visible to colleagues."""
		self._make_probe()

		with patch.object(efr, "LEVEL_1", efr.LEVEL_1 + (PROBE,)):
			self.assertTrue(efr.lock_fields())

		self.assertEqual(int(_setter().value), 1,
		                 "a field added to LEVEL_1 kept its level 2 - colleagues can still read it")
		self.assertEqual(_live_level(), 1)

	def test_a_field_moved_to_the_hr_only_list_still_goes_up(self):
		"""D6 moved health insurance from 2 to 3. That path must still work."""
		self._make_probe()

		with patch.object(efr, "LEVEL_3", efr.LEVEL_3 + (PROBE,)):
			self.assertTrue(efr.lock_fields())

		self.assertEqual(int(_setter().value), 3)
		self.assertEqual(_live_level(), 3)

	# ---- what must NOT change --------------------------------------------

	def test_a_level_a_person_set_by_hand_is_never_touched(self):
		"""THE GUARD. Frappe marks a Customize Form change
		`is_system_generated = 0` and this routine's own writes 1, so a tenant
		admin's deliberate choice is left alone even when it contradicts the
		list. Without this the fix would quietly overwrite people's settings.
		"""
		self._make_probe()
		# Replace the routine's setter with one shaped like a person's.
		frappe.delete_doc("Property Setter", _setter().name, force=True, ignore_permissions=True)
		make_property_setter(EMPLOYEE, PROBE, "permlevel", 2, "Int",
		                     validate_fields_for_doctype=False, is_system_generated=False)
		frappe.clear_cache(doctype=EMPLOYEE)
		self.assertFalse(_setter().is_system_generated)

		with patch.object(efr, "SELF_EDITABLE", efr.SELF_EDITABLE + (PROBE,)):
			efr.lock_fields()

		self.assertEqual(int(_setter().value), 2,
		                 "a person's own Customize Form setting was overwritten")

	def test_a_field_held_tighter_than_the_list_asks_is_left_tighter(self):
		"""THE ONE AN EXISTING TEST CAUGHT ME ON.

		The first version of this fix let the routine move a level it owned in
		either direction. That broke
		`test_alv215_apply_never_lowers_a_field_and_drops_other_level_1_rows`,
		which puts `middle_name` at level 1 and checks it is not lowered - and
		that test is right. Level 1 is HR Manager alone; level 2 is every role
		that reads Employee. Lowering 1 to 2 WIDENS who can read a field, and a
		site holding anything at 1 that these lists call 2 would have it opened
		on the next migrate, quietly.

		So the rule is: tighten freely, and loosen only to level 0, which is a
		decision written down in `SELF_EDITABLE`. Everything else stays put.
		"""
		self._make_probe()
		# Put it tighter than the list asks: the list says 2 (it is unlisted).
		frappe.db.set_value("Property Setter", _setter().name, "value", 1)
		frappe.clear_cache(doctype=EMPLOYEE)
		self.assertEqual(_live_level(), 1)

		efr.lock_fields()

		self.assertEqual(int(_setter().value), 1,
		                 "a field held at HR-Manager-only was opened up to every "
		                 "role that reads Employee")

	def test_an_unlocked_field_is_still_locked_down(self):
		"""The original job of this routine, unchanged: a field nobody has
		locked is put at 2."""
		frappe.get_doc({"doctype": "Custom Field", "dt": EMPLOYEE, "fieldname": PROBE,
		                "label": "ALV498 Probe", "fieldtype": "Data",
		                "insert_after": "cell_number"}).insert(ignore_permissions=True)
		# Undo the insert hook so the field is genuinely unlocked to begin with.
		frappe.delete_doc("Property Setter", _setter().name, force=True, ignore_permissions=True)
		frappe.clear_cache(doctype=EMPLOYEE)
		self.assertEqual(_live_level(), 0)

		self.assertTrue(efr.lock_fields())
		self.assertEqual(int(_setter().value), 2)

	def test_once_settled_it_collects_no_further_rows(self):
		"""The routine now has an opinion about every `SELF_EDITABLE` field, so
		the thing to rule out is a Property Setter per field appearing on every
		run. Nothing is written where the field already holds the wanted level.

		IT SETTLES THE SITE FIRST, ON PURPOSE. The first version of this test
		counted the rows as it found them and failed: a freshly installed site
		is NOT settled. `alvoraa_hide_birthday` is created by
		`home_people.after_migrate`, which `hooks.py` runs AFTER
		`employee_field_rights.apply` in both the install and the migrate list,
		so it has no saved level until the first `lock_fields()` after that.
		The old code raised it on that run too - this is not ALV-498's doing -
		but it means "count, run, compare" measures the install order rather
		than this change. Settling first measures the right thing.
		"""
		efr.lock_fields()  # absorb whatever the install order left behind
		settled = frappe.db.count("Property Setter",
		                          {"doc_type": EMPLOYEE, "property": "permlevel"})

		self.assertFalse(efr.lock_fields(), "a settled site still had something to write")
		self.assertFalse(efr.lock_fields())
		self.assertEqual(
			frappe.db.count("Property Setter", {"doc_type": EMPLOYEE, "property": "permlevel"}),
			settled, "the routine added rows for fields that were already right")

	def test_running_it_again_writes_nothing(self):
		self._make_probe()
		with patch.object(efr, "SELF_EDITABLE", efr.SELF_EDITABLE + (PROBE,)):
			self.assertTrue(efr.lock_fields())
			self.assertFalse(efr.lock_fields(), "it wrote a second time")
		self.assertEqual(int(_setter().value), 0)

	# ---- the lists themselves --------------------------------------------

	def test_no_field_appears_on_two_lists(self):
		"""Cheap, and it catches the one edit that would be expensive.

		Now that the routine moves a level either way, putting a bank or salary
		fieldname on `SELF_EDITABLE` would hand it to the employee on the next
		migrate. Before ALV-498 the stale lock would have masked the mistake.
		The lists are the whole control, so they have to be disjoint.
		"""
		lists = {"SELF_EDITABLE": efr.SELF_EDITABLE, "LEVEL_1": efr.LEVEL_1,
		         "LEVEL_2": efr.LEVEL_2, "LEVEL_3": efr.LEVEL_3}
		names = sorted(lists)
		for i, a in enumerate(names):
			for b in names[i + 1:]:
				with self.subTest(pair=f"{a} / {b}"):
					both = set(lists[a]) & set(lists[b])
					self.assertEqual(both, set(), f"{sorted(both)} is on both {a} and {b}")

	def test_if_the_lists_ever_clashed_the_locked_one_would_win(self):
		"""Belt and braces for the test above.

		`test_no_field_appears_on_two_lists` is the real guard. This proves what
		happens if somebody lands an overlap anyway: the locked level wins, not
		level 0. That is the difference between a bad edit being caught by a
		test and a bad edit handing someone's salary field to them.
		"""
		self._make_probe()

		with patch.object(efr, "SELF_EDITABLE", efr.SELF_EDITABLE + (PROBE,)), \
		     patch.object(efr, "LEVEL_1", efr.LEVEL_1 + (PROBE,)):
			efr.lock_fields()

		self.assertEqual(int(_setter().value), 1,
		                 "an overlap resolved the unsafe way - level 0 beat LEVEL_1")

	def test_every_list_holds_each_name_once(self):
		for name in ("SELF_EDITABLE", "LEVEL_1", "LEVEL_2", "LEVEL_3"):
			with self.subTest(list=name):
				values = getattr(efr, name)
				self.assertEqual(len(values), len(set(values)),
				                 f"{name} repeats a fieldname")
