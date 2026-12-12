"""Slice 104: `mark_all_seen` costs a 6th statement once a held row exists.

`mark_all_seen` has a stated ceiling of 5 statements, asserted in
test_notices_076.test_it_is_one_statement_for_a_long_backlog, and it has NO
headroom left. The implementation notes claim the held clear was folded into
the existing read and update "to stay at 5".

Measured on 12 Dec 2026, two arms with identical seeds (43 notices each),
differing only by one held Notification Log row:

    no held row    5 statements   ceiling holds
    with held row  6 statements   ceiling broken

The existing ceiling test passes only because its seed has no held row, so it
cannot fail for the one case that matters: a person who actually has a held
day, which is every person this slice writes to.

`test_arm_b_with_held_row` is RED ON PURPOSE. It goes green when either the
held clear is folded into the existing statements, or the ceiling is
deliberately raised to 6 with a line in the implementation notes and the
CEILINGS register, which is what the project's own rule requires.
"""
import frappe
from alvoraa_portal import notices
from alvoraa_portal.tests import test_grooming_066 as world
from alvoraa_portal.tests.test_grooming_066 import Case, _mark, as_user, user
from alvoraa_portal.tests.test_notices_076 import _Spy, _more_notices

setUpModule = world.setUpModule
tearDownModule = world.tearDownModule


def _held_row(who):
	HELD = getattr(notices, "HELD", None)
	assert HELD, "notices.HELD must exist for this to mean anything"
	frappe.get_doc({"doctype": "Notification Log", "for_user": user(who), "type": "Alert",
	                "subject": "1 day not paid yet: 4 Nov.", "document_type": HELD,
	                "document_name": "held-days-employee", "link": "x"}).insert(ignore_permissions=True)


class Isolate(Case):
	def _measure(self, with_held):
		name = _mark("Ravi", "Rahul")
		_more_notices("Rahul", name, 43)      # same count in both arms
		if with_held:
			_held_row("Rahul")
		with as_user("Rahul"):
			notices.notices_feed()            # warm
			with _Spy() as s:
				notices.mark_all_seen()
		return s.n

	def test_arm_a_no_held_row(self):
		n = self._measure(False)
		print("ISOLATE no_held mark_all_seen=%d" % n)
		self.assertLessEqual(n, 5, "without a held row the ceiling of 5 must hold")

	def test_arm_b_with_held_row(self):
		n = self._measure(True)
		print("ISOLATE with_held mark_all_seen=%d" % n)
		self.assertLessEqual(n, 5, "AC: the held clear must not add a statement; ceiling is 5 with no headroom")
