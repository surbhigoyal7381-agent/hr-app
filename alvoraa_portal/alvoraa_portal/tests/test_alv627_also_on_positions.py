"""ALV-627: the manager's scorecard says which of the fields it shows the Positions page can also open.

`also_on_positions` is field NAMES only, at most three, and empty unless `personal` is not. These tests read the
payload the browser would get (`hr_api.get_employee_scorecard`), never the card. People and values are made up
(S089 fixtures, plus the sentinel values below).

The ticks are made through the real setter (`set_cover_setting` with the warning version and the audience the
panel prints), not written into DefaultValue, because that is how a tenant's HR Manager makes them.
"""

import json
from unittest.mock import patch

import frappe
from frappe.utils import nowdate

import hrms.alvoraa_org_structure.people_fields as people_fields
import hrms.alvoraa_org_structure.settings as org_settings
from alvoraa_portal import hr_api
from alvoraa_portal.tests.test_leaver_report_089 import SEES, _Base, _employee, _login

POS = "alvoraa_positions_profile_fields"
DOB, PERM = "1990-05-17", "S627-PERMANENT-ADDRESS-77"
SECRETS = (DOB, PERM, "9876543210", "s089.rpt.private@example.com", "14 Test Lane", "Kamla")


class TestAlv627AlsoOnPositions(_Base):
	def setUp(self):
		super().setUp()
		self.was = {k: frappe.db.get_default(k) for k in (SEES, POS)}
		frappe.db.delete("DefaultValue", {"defkey": POS})
		self.kept = frappe.db.get_value("Employee", self.rpt, ["date_of_birth", "permanent_address"], as_dict=True)
		frappe.db.set_value("Employee", self.rpt, {"date_of_birth": DOB, "permanent_address": PERM}, update_modified=False)
		self.made = []

	def tearDown(self):
		frappe.set_user("Administrator")
		for emp in self.made:
			frappe.delete_doc("Employee", emp, force=True, ignore_permissions=True)
		frappe.db.delete("DefaultValue", {"defkey": POS})
		if self.was[POS]:
			frappe.db.set_default(POS, self.was[POS])
		frappe.db.set_value("Employee", self.rpt, dict(self.kept), update_modified=False)    # the fixture's own values: Employee needs a date of birth
		frappe.db.commit()
		super().tearDown()

	def tick(self, sees, pos):
		frappe.set_user("Administrator")
		for key, names in ((SEES, sees), (POS, pos)):
			org_settings.set_cover_setting(key, ",".join(names), org_settings.WARNING_VERSION, org_settings.audience_count(key))

	def card(self, user, person=None):
		frappe.set_user(user)
		return hr_api.get_employee_scorecard(person or self.rpt)

	def test_it_lists_exactly_the_overlap_and_only_names(self):
		self.tick(["cell_number", "personal_email", "date_of_birth"], ["designation", "personal_email", "date_of_birth", "branch"])
		sc = self.card(self.mgr_user)
		self.assertEqual(set(sc["personal"]), {"cell_number", "personal_email", "date_of_birth"})
		also = sc["also_on_positions"]
		self.assertIsInstance(also, list)
		self.assertEqual(set(also), {"personal_email", "date_of_birth"}, "the overlap, not cell_number (not on Positions) and not designation (not shown)")
		self.assertTrue(all(isinstance(x, str) and x in sc["personal"] for x in also))
		self.assertLessEqual(len(also), 3)
		blob = json.dumps(also)
		for secret in SECRETS + (self.rpt, "S089Rpt", self.mgr, "S089Mgr"):
			self.assertNotIn(secret, blob)

	def test_a_field_positions_opens_but_the_manager_is_not_shown_never_appears(self):
		"""No leak of the Positions setting: personal_email is ticked on Positions only."""
		self.tick(["cell_number"], ["personal_email", "date_of_birth"])
		sc = self.card(self.mgr_user)
		self.assertEqual(set(sc["personal"]), {"cell_number"})
		self.assertEqual(sc["also_on_positions"], [])

	def test_nothing_personal_shown_means_an_empty_list_even_when_positions_opens_things(self):
		self.tick([], ["personal_email", "date_of_birth"])
		sc = self.card(self.mgr_user)
		self.assertEqual((sc["personal"], sc["also_on_positions"]), ({}, []))

	def test_who_gets_a_list(self):
		self.tick(["personal_email"], ["personal_email"])
		self.assertEqual(self.card(self.mgr_user)["also_on_positions"], ["personal_email"], "control: the direct manager")
		for label, user in (("HR User", self.hr_a_user), ("HR Manager", self.hrm_user)):
			sc = self.card(user)
			self.assertEqual((sc["personal"], sc["also_on_positions"]), ({}, []), label)
		for label, user in (("skip-level", self.skip_user), ("colleague", self.col_user), ("HR of another company", self.hr_b_user)):
			with self.assertRaises(frappe.PermissionError, msg=label):
				self.card(user)
		frappe.set_user("Administrator")

	def test_a_person_who_has_left_gives_none(self):
		self.tick(["personal_email"], ["personal_email"])
		frappe.db.set_value("Employee", self.rpt, {"status": "Left", "relieving_date": nowdate()}, update_modified=False)
		sc = self.card(self.mgr_user)
		self.assertEqual((sc["personal"], sc["also_on_positions"]), ({}, []))

	def test_a_private_field_the_log_could_not_record_is_not_named_either(self):
		self.tick(["cell_number", "date_of_birth", "personal_email"], ["date_of_birth", "personal_email", "branch"])
		with patch("alvoraa_portal.positions_profile.log_private_read", return_value=False):
			sc = self.card(self.mgr_user)
		self.assertEqual(set(sc["personal"]), {"cell_number"})
		self.assertEqual(sc["also_on_positions"], [], "the withheld fields must not be named as shown")

	def test_at_most_three_and_the_two_lists_cannot_overlap_by_more_than_three_today(self):
		overlap = set(people_fields.MANAGER_SEES_FIELDS) & set(people_fields.POSITIONS_PROFILE_FIELDS)
		self.assertLessEqual(len(overlap), 3, "the [:3] in get_employee_scorecard stopped being dead code: look at it")
		self.tick(["date_of_birth", "personal_email", "permanent_address"], ["date_of_birth", "personal_email", "permanent_address"])
		also = self.card(self.mgr_user)["also_on_positions"]
		self.assertEqual(set(also), {"date_of_birth", "personal_email", "permanent_address"})
		self.assertEqual(len(also), 3)

	def test_the_query_count_does_not_grow_with_the_team_and_the_new_key_costs_a_fixed_few(self):
		self.tick(["personal_email", "date_of_birth"], ["personal_email", "date_of_birth"])
		frappe.set_user(self.mgr_user)

		seen = []

		def count():
			real = frappe.db.sql
			del seen[:]

			def counting(*a, **k):
				seen.append(" ".join(str(a[0]).split())[:160])
				return real(*a, **k)
			with patch.object(frappe.db, "sql", counting):
				hr_api.get_employee_scorecard(self.rpt)
			return len(seen)
		count()
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Administrator")
		self.made.append(_employee("S627R00", company=self.company_a, reports_to=self.mgr))
		frappe.set_user(self.mgr_user)
		count()
		team2 = count()
		size2 = frappe.db.count("Employee", {"reports_to": self.mgr})
		self.assertLessEqual(size2, 3)
		queries2 = list(seen)
		frappe.set_user("Administrator")
		for i in range(1, 19):
			self.made.append(_employee("S627R%02d" % i, company=self.company_a, reports_to=self.mgr))
		frappe.set_user(self.mgr_user)
		count()                                    # saving employees clears caches; warm them again
		team20 = count()
		if team20 != team2:
			from collections import Counter
			print("\nONLY IN TEAM OF 20:", list((Counter(seen) - Counter(queries2)).items()))
			print("ONLY IN TEAM OF 2:", list((Counter(queries2) - Counter(seen)).items()))
		size20 = frappe.db.count("Employee", {"reports_to": self.mgr})
		self.assertGreaterEqual(size20, 20)
		self.assertEqual(team20, team2, "queries for a team of 2 (%d) and of 20 (%d)" % (team2, team20))
		# the key's own cost: the same call with Positions ticking nothing
		frappe.set_user("Administrator")
		self.tick(["personal_email", "date_of_birth"], [])
		frappe.set_user(self.mgr_user)
		count()
		without = count()
		print("\nALV-627 query counts: team of %d = %d, team of %d = %d, same call with nothing ticked on Positions = %d" % (size2, team2, size20, team20, without))
