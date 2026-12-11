"""Slice 095, 9 Dec 2026: every approval now needs the employee's Accept, and HR can do nothing before it.
Requests approved BEFORE this release have no answer to wait for, so they are marked accepted (on the day
they were approved) and carry on as they were. Without this, HR would be locked out of every request
already in flight and the daily lapse job would close the old ones. Runs once; safe to run twice."""
import frappe

from alvoraa_portal import advance_loans as al


def execute():
	if not frappe.db.exists("DocType", al.DT):
		return
	# This patch runs before after_migrate, which is what creates the fields: make the Employee Advance ones first.
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
	create_custom_fields({al.DT: al.FIELDS[al.DT]})
	rows = frappe.get_all(al.DT, filters={"docstatus": 1, al.DECLINED: 0, al.NA: 0, al.ACCEPTED: 0, al.KIND: ["is", "set"]},
	                      fields=["name", al.DECIDED_ON], limit_page_length=0)
	for r in rows:
		frappe.db.set_value(al.DT, r.name, {al.ACCEPTED: 1, al.ACCEPTED_ON: r.get(al.DECIDED_ON)}, update_modified=False)
