"""Fixtures for slice 189, the joiner-joined handover. Invented data only."""

import frappe

from alvoraa_portal.tests.fixtures_079 import A_FILE

DOCTYPE = "Alvoraa Joiner Submission"


def a_manager(company):
	"""An active employee of `company` whose login is enabled, and that login."""
	rows = frappe.db.sql(
		"""select e.name, e.user_id from `tabEmployee` e join `tabUser` u on u.name = e.user_id
		   where e.company = %s and e.status = 'Active' and u.enabled = 1 and e.user_id is not null
		   order by e.name limit 1""", company)
	return (rows[0][0], rows[0][1]) if rows else (None, None)


def ready(name, date=None, manager=None):
	"""Give a joiner row the joining block and HR's two files, so `make_sign_in` accepts it.
	Returns `name`, so a test can write `make_sign_in(submission=ready(row.name))`."""
	row = frappe.db.get_value(DOCTYPE, name, ["company"], as_dict=True)
	if not row.company:
		# A row typed by a test with no company. Slice 189's company rule means the HR person who made it can
		# open it only if it is in a company they look after, so it takes the company of whoever invited.
		who = frappe.db.get_value(DOCTYPE, name, "invited_by")
		row.company = frappe.db.get_value("Employee", {"user_id": who, "status": "Active"}, "company") if who else None
		if not row.company:
			row.company = frappe.db.sql(
				"""select e.company from `tabEmployee` e join `tabUser` u on u.name = e.user_id
				   where e.status = 'Active' and u.enabled = 1 order by e.name limit 1""")[0][0]
		frappe.db.set_value(DOCTYPE, name, "company", row.company, update_modified=False)
	designation = frappe.db.get_value("Designation", {}, "name")
	if not designation:
		# A fresh CI site has no Designation at all, and the sign-in is refused without one.
		designation = frappe.get_doc({"doctype": "Designation", "designation_name": "S189 Test Role"}).insert(
			ignore_permissions=True).name
	branch = frappe.db.get_value("Branch", {}, "name")
	if not branch:
		# Same hole as the Designation above, and wider: no Branch ships at all, not even with the
		# setup wizard, and nothing outside tests makes one. The sign-in is refused without it.
		branch = frappe.get_doc({"doctype": "Branch", "branch": "S189 Test Branch"}).insert(
			ignore_permissions=True).name
	if not manager:
		manager, _user = a_manager(row.company)
	frappe.db.set_value(DOCTYPE, name, {
		"agreed_joining_date": date or frappe.utils.add_days(frappe.utils.today(), 3),
		"reporting_manager": manager, "designation": designation, "branch": branch,
	}, update_modified=False)
	# The form now asks gender and date of birth of everybody (her Q1). Tests that send the form
	# afterwards answer them here, so they keep testing what they were written to test.
	g = frappe.db.get_value("Gender", {}, "name")
	if g and not frappe.db.get_value(DOCTYPE, name, "gender"):
		frappe.db.set_value(DOCTYPE, name, {"gender": g, "date_of_birth": "1985-05-05"},
		                    update_modified=False)
	for kind in ("Joiner CV", "Joiner offer letter"):
		file_name = f"joiner-{name}-{kind}.png"
		if not frappe.db.exists("File", {"attached_to_name": name, "file_name": file_name}):
			frappe.get_doc({"doctype": "File", "file_name": file_name, "is_private": 1,
			                "attached_to_doctype": DOCTYPE, "attached_to_name": name,
			                "content": A_FILE}).insert(ignore_permissions=True)
	return name
