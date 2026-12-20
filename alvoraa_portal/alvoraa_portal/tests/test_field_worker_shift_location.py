"""Field workers may punch from anywhere, even with a Shift Location on their shift (20 Dec 2026).

HR Settings > Field attendance app > Field worker designations promises "may punch from
anywhere". The branch rule (ALV-338) kept that promise; Frappe HR's own Shift Location
radius did not, so a field worker whose Shift Assignment named a Shift Location was held to
its radius, and the phone said "Within 200 m" (PPJ on dev, 20 Dec 2026).

Pinned here:
- a field worker far from their Shift Location checks in;
- a field worker ALSO on "Field workers who must stay within their shift location"
  is still refused there, and the phone names the place and its radius;
- HR Settings refuses a designation on that second list that is not on the first;
- a person NOT on the list is still refused there (the control: the radius is live);
- a field worker still needs a position while tracking is on;
- with tracking off, nothing is asked of anybody;
- the phone's workplace lookup says "no fixed place" for a field worker, so the screen
  says "anywhere" instead of a radius nobody keeps.
"""

import frappe
from hrms.hr.doctype.employee_checkin.employee_checkin import CheckinRadiusExceededError

from alvoraa_portal import field_app_settings as fas
from alvoraa_portal import field_checkin as fc
from alvoraa_portal.tests import test_branch_geofence_alv338 as base
from alvoraa_portal.tests.test_branch_geofence_alv338 import FAR, FIELD_ROLE, PIN, Case

SHIFT = "FWSL Around Now"
LOCATION = "FWSL Workplace 200"


def setUpModule():
	base.setUpModule()


def tearDownModule():
	base.tearDownModule()


class AFieldWorkerSkipsTheShiftLocationRadius(Case):
	def fenced(self, on):
		frappe.db.delete(fas.CHILD, {"parent": fas.SETTINGS, "parentfield": fas.F_FENCED})
		if on:
			frappe.get_doc({"doctype": fas.CHILD, "parent": fas.SETTINGS, "parenttype": fas.SETTINGS,
			                "parentfield": fas.F_FENCED, "designation": FIELD_ROLE, "idx": 1}).db_insert()
		frappe.db.commit()

	def tearDown(self):
		self.fenced(False)
		super().tearDown()

	def setUp(self):
		super().setUp()
		self.fenced(False)
		# Frappe HR only sees the assignment while the punch falls inside its shift,
		# so the shift is set around the clock time of the run (see ALV-338's test).
		hour = frappe.utils.now_datetime().hour
		times = {"start_time": "%02d:00:00" % ((hour - 1) % 24), "end_time": "%02d:00:00" % ((hour + 2) % 24),
		         "begin_check_in_before_shift_start_time": 60, "allow_check_out_after_shift_end_time": 60}
		if frappe.db.exists("Shift Type", SHIFT):
			frappe.db.set_value("Shift Type", SHIFT, times)
		else:
			frappe.get_doc({"doctype": "Shift Type", "name": SHIFT, **times}).insert(ignore_permissions=True)
		self.loc = frappe.db.get_value("Shift Location", {"location_name": LOCATION}) or frappe.get_doc({
			"doctype": "Shift Location", "location_name": LOCATION,
			"latitude": PIN[0], "longitude": PIN[1], "checkin_radius": 200,
		}).insert(ignore_permissions=True).name
		frappe.db.set_value("Shift Location", self.loc, "checkin_radius", 200)
		self.branch(radius=0)          # only the Shift Location can refuse in this file
		frappe.db.commit()

	def assigned(self, first, designation):
		emp, email = self.person(first, designation=designation)
		frappe.db.set_value("Employee", emp, "default_shift", SHIFT)
		if not frappe.db.exists("Shift Assignment", {"employee": emp, "shift_location": self.loc, "docstatus": 1}):
			frappe.get_doc({"doctype": "Shift Assignment", "employee": emp, "shift_type": SHIFT,
			                "company": frappe.db.get_value("Employee", emp, "company"),
			                "start_date": "2020-01-01", "shift_location": self.loc}).insert(ignore_permissions=True).submit()
		frappe.db.commit()
		return emp, email

	def test_the_control_a_person_not_on_the_list_is_refused_far_from_the_shift_location(self):
		_emp, email = self.assigned("FwslStore", base.STORE_ROLE)
		with self.assertRaises(CheckinRadiusExceededError):
			self.portal(email, FAR)

	def test_a_field_worker_far_from_the_shift_location_checks_in(self):
		self.field_list(True)
		_emp, email = self.assigned("FwslField", FIELD_ROLE)
		self.assertEqual(self.portal(email, FAR)["status"], "ok")

	def test_a_field_worker_still_needs_a_position_while_tracking_is_on(self):
		self.field_list(True)
		emp, _email = self.assigned("FwslNoFix", FIELD_ROLE)
		with self.assertRaises(frappe.ValidationError) as caught:
			frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "time": frappe.utils.now(),
			                "device_id": "alvoraa-field-app"}).insert(ignore_permissions=True)
		self.assertIn("Latitude and longitude", str(caught.exception))

	def test_with_tracking_off_a_field_worker_needs_no_position(self):
		self.field_list(True)
		emp, _email = self.assigned("FwslOff", FIELD_ROLE)
		self.tracking(False)
		doc = frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "time": frappe.utils.now(),
		                      "device_id": "alvoraa-field-app"}).insert(ignore_permissions=True)
		self.assertTrue(doc.name)

	def test_the_phone_says_anywhere_for_a_field_worker_and_names_the_place_for_others(self):
		store, _ = self.assigned("FwslScreenStore", base.STORE_ROLE)
		site = fc._shift_location_for(store)
		self.assertEqual((site.location_name, site.checkin_radius), (LOCATION, 200))
		self.field_list(True)
		field, _ = self.assigned("FwslScreenField", FIELD_ROLE)
		self.assertIsNone(fc._shift_location_for(field))
		self.assertEqual(fc._check_in_rule(None), "anywhere")

	def test_a_field_worker_on_the_stay_within_list_is_still_refused_far_from_the_shift_location(self):
		self.field_list(True)
		self.fenced(True)
		_emp, email = self.assigned("FwslFenced", FIELD_ROLE)
		with self.assertRaises(CheckinRadiusExceededError):
			self.portal(email, FAR)

	def test_the_phone_names_the_place_and_radius_for_a_field_worker_on_the_stay_within_list(self):
		self.field_list(True)
		self.fenced(True)
		emp, _ = self.assigned("FwslFencedScreen", FIELD_ROLE)
		site = fc._shift_location_for(emp)
		self.assertEqual((site.location_name, site.checkin_radius), (LOCATION, 200))

	def test_hr_settings_refuses_a_stay_within_designation_that_is_not_a_field_worker(self):
		self.field_list(False)
		doc = frappe.get_doc("HR Settings")
		doc.set(fas.F_FENCED, [{"designation": FIELD_ROLE}])
		with self.assertRaises(frappe.ValidationError) as caught:
			fas.validate_hr_settings(doc)
		self.assertIn(FIELD_ROLE, str(caught.exception))
		doc.set(fas.F_DESIGNATIONS, (doc.get(fas.F_DESIGNATIONS) or []) + [{"designation": FIELD_ROLE}])
		fas.validate_hr_settings(doc)        # on both lists: accepted
