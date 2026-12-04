"""ALV-573: the flag-drift finding on HR's Data to review page.

Built on the 012 fixture (Kavya Retail, central HR Priya, two store HR people), so the page is
tested the way the morning job really fills it. The finding is company-wide: central HR sees one
card with counts, store HR sees nothing of it, and nobody is named.
"""

import frappe

from alvoraa_portal import data_review as dr
from alvoraa_portal.tests import leader_fixtures_012 as fx
from alvoraa_portal.tests.test_data_review_012 import ReviewCase, setUpModule  # noqa: F401


class TestTheDriftCard(ReviewCase):
	def setUp(self):
		super().setUp()
		# The 012 fixture is shared by the class; leave it as found.
		self.addCleanup(frappe.db.delete, dr.DOCTYPE, {"rule": dr.DRIFT_RULE})

	def test_central_hr_sees_one_card_with_counts_and_store_hr_sees_none(self):
		finding = dr._finding(dr.DRIFT_RULE, "Flag drift", fx.KAVYA, affected_count=7,
		                      people_count=4, expected_count=2, absent_count=5, checked_in_count=1)
		dr.apply_findings({}, finding_by_name(finding), allow_create=True)

		out = self.as_user(self.priya, dr.data_review_items)
		cards = [c for c in out["cards"] if c["kind"] == "drift"]
		self.assertEqual(len(cards), 1)
		self.assertEqual((cards[0]["days"], cards[0]["people"], cards[0]["to_held"], cards[0]["can_confirm"]),
		                 (7, 4, 2, False))
		self.assertEqual((cards[0]["status_changes"], cards[0]["from_held"]), (5, 1))
		self.assertEqual(out["open_count"], 8)

		store = self.as_user(self.lake_hr, dr.data_review_items)
		self.assertNotIn("drift", {c["kind"] for c in store["cards"]})

	def test_the_card_cannot_be_confirmed(self):
		finding = dr._finding(dr.DRIFT_RULE, "Flag drift", fx.KAVYA, affected_count=1, people_count=1)
		dr.apply_findings({}, finding_by_name(finding), allow_create=True)
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			self.as_user(self.priya, dr.data_review_confirm, items=[finding["name"]], action="absence_real")


def finding_by_name(f):
	return {f["name"]: f}
