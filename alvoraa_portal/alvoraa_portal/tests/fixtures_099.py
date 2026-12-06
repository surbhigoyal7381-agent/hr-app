"""Slice 099 fixtures: one approver, one employee they approve, one stranger.

Synthetic people only, last name S099. Built on the leave fixtures so the leave
rules are the real ones (a real Leave Type, a real allocation, a real holiday
list). Nothing here touches another slice's people.
"""
import frappe
from frappe.utils import add_days, nowdate

from alvoraa_goals.tests.utils import ensure_employee
from alvoraa_portal.tests.leave_fixtures import (
	ensure_employee_with_leave,
	ensure_leave_type,
	ensure_user,
	link_user_to_employee,
)

LEAVE_TYPE = "S099 Casual"
BOSS = "s099.boss@example.com"
HR = "s099.hr@example.com"
STRANGER = "s099.stranger@example.com"


def people(allocation=8):
	"""Returns a dict: leave type, the employee, the approver and their logins."""
	lt = ensure_leave_type(LEAVE_TYPE, allow_negative=1)
	emp = ensure_employee_with_leave("S099Emp", lt, days=allocation, last_name="S099")
	boss_emp = ensure_employee("S099Boss", "S099")
	ensure_user(BOSS, roles=("Employee",))
	link_user_to_employee(boss_emp, BOSS)
	frappe.db.set_value("Employee", emp, {"shift_request_approver": BOSS, "leave_approver": BOSS})
	ensure_user(HR, roles=("HR Manager", "Employee"))
	ensure_user(STRANGER, roles=("Employee",))
	hr_emp = ensure_employee("S099Hr", "S099")
	link_user_to_employee(hr_emp, HR)
	stranger_emp = ensure_employee("S099Stranger", "S099")
	link_user_to_employee(stranger_emp, STRANGER)
	for login in (BOSS, HR, STRANGER):
		frappe.db.set_value("User", login, "module_profile", None, update_modified=False)
		frappe.db.delete("Block Module", {"parent": login, "parenttype": "User"})
		frappe.clear_cache(user=login)
	frappe.db.commit()
	return frappe._dict(leave_type=lt, emp=emp, boss=BOSS, boss_emp=boss_emp, hr=HR,
	                    hr_emp=hr_emp, stranger=STRANGER, stranger_emp=stranger_emp)


def open_leave(world, from_date=None, days=2, employee=None, leave_type=None):
	"""One Open leave application naming the approver, with its days set."""
	from_date = from_date or add_days(nowdate(), 3)
	doc = frappe.get_doc({
		"doctype": "Leave Application",
		"employee": employee or world.emp,
		"leave_type": leave_type or world.leave_type,
		"from_date": from_date,
		"to_date": add_days(from_date, days - 1),
		"total_leave_days": days,
		"leave_approver": world.boss,
		"status": "Open",
	})
	doc.flags.ignore_permissions = True
	doc.flags.ignore_validate = True
	doc.insert(ignore_permissions=True, ignore_mandatory=True)
	frappe.db.commit()
	return doc.name


def shift_type(name="S099 Late", start="14:00:00", end="22:00:00"):
	if not frappe.db.exists("Shift Type", name):
		frappe.get_doc({"doctype": "Shift Type", "name": name, "start_time": start,
		                "end_time": end}).insert(ignore_permissions=True)
	return name


def shift_request(world, from_date, to_date=None, employee=None, approver=None, shift=None):
	"""One Draft shift request naming the approver. Saved as the document, so
	Frappe's own validation and the share to the approver both ran."""
	doc = frappe.get_doc({
		"doctype": "Shift Request",
		"employee": employee or world.emp,
		"company": frappe.db.get_value("Employee", employee or world.emp, "company"),
		"shift_type": shift or shift_type(),
		"from_date": from_date,
		"to_date": to_date or from_date,
		"approver": approver or world.boss,
		"status": "Draft",
	})
	doc.insert(ignore_permissions=True)
	frappe.db.commit()
	return doc.name


def clear(world):
	"""Everything this slice's tests made, and nothing else."""
	frappe.set_user("Administrator")
	people_ids = [world.emp, world.boss_emp, world.hr_emp, world.stranger_emp]
	for sr in frappe.get_all("Shift Request", filters={"employee": ["in", people_ids]},
	                         fields=["name", "docstatus"]):
		for sa in frappe.get_all("Shift Assignment", filters={"shift_request": sr.name, "docstatus": 1}):
			frappe.get_doc("Shift Assignment", sa.name).cancel()
		frappe.db.delete("Shift Assignment", {"shift_request": sr.name})
		frappe.db.delete("Comment", {"reference_doctype": "Shift Request", "reference_name": sr.name})
		frappe.db.delete("DocShare", {"share_doctype": "Shift Request", "share_name": sr.name})
		frappe.db.delete("Shift Request", {"name": sr.name})
	from alvoraa_portal.tests.leave_fixtures import reset_leave_applications
	reset_leave_applications(world.emp)
	frappe.db.delete("Error Log", {"method": "inbox: balance after failed"})
	frappe.db.commit()
