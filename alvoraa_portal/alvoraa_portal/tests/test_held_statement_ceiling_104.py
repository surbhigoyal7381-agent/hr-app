"""Slice 104: where `mark_all_seen`'s 6th statement comes from.

`mark_all_seen` had a stated ceiling of 5 statements and no headroom. The
implementation notes claimed the held clear was folded into the existing read
and update "to stay at 5". Measured on 12 Dec 2026, that holds only while
nobody has a held day.

Two arms, identical seeds of 43 notices, differing only by one held
Notification Log row:

    no held row    5 statements
    with held row  6 statements

**Surbhi raised the ceiling to 6 on 12 Dec 2026** ("raise the ceiling to 6"),
which is what the project's rule requires: a ceiling moves on purpose, with the
decision written down. The bound in
test_notices_076.test_it_is_one_statement_for_a_long_backlog is now 6, and its
seed carries a held row so it can actually reach the number it asserts.

This file is the isolation that localises the cost. Arm A pins the no-held case
at 5, so a future change that makes the plain path dearer is caught here rather
than hiding under the raised bound. Arm B pins the held case at 6. A 7th in
either arm needs its own decision.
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
		self.assertLessEqual(n, 5, "the plain path stays at 5; the raised bound of 6 is for the held case only")

	def test_arm_b_with_held_row(self):
		n = self._measure(True)
		print("ISOLATE with_held mark_all_seen=%d" % n)
		self.assertLessEqual(n, 6, "the held case costs 6: one more than the plain path (Surbhi, 12 Dec 2026). A 7th needs a decision")
