"""D37: give the joiner access-log rows that already exist a company.

New rows copy the company from the joiner's invite when they are written. Rows written before
that have none, so they would stay hidden from every HR Manager. This fills them ONCE, here,
instead of working it out on every read.

The company comes from the invite: first the invite's own `company`, and where that is empty,
from the HR person who sent it - but only when that person looks after exactly one company.
Someone who looks after several, or whose account is gone, is a guess, so the row is left
empty. An empty row is read by System Manager only; the fix for it is to set the company on
the invite and save it. Safe to run twice: it only touches rows that are still empty.
"""

import frappe

SUBMISSION = "Alvoraa Joiner Submission"
LOG = "Alvoraa Photo Access Log"


def execute():
	# Patches run before the schema sync, so the new column has to be loaded first.
	frappe.reload_doc("Alvoraa Portal", "doctype", "alvoraa_joiner_submission")
	frappe.reload_doc("Alvoraa Portal", "doctype", "alvoraa_photo_access_log")
	from hrms.alvoraa_hr_core import access

	for sub in frappe.get_all(SUBMISSION, filters={"company": ["is", "not set"]},
	                          fields=["name", "invited_by"], limit_page_length=0):
		companies = access.permitted_companies(sub.invited_by) if sub.invited_by and \
			frappe.db.exists("User", sub.invited_by) else []
		if len(companies) == 1:
			frappe.db.set_value(SUBMISSION, sub.name, "company", companies[0],
			                    update_modified=False)

	for row in frappe.get_all(LOG, filters={"employee": ["is", "not set"], "company": ["is", "not set"],
	                                        "reference_name": ["is", "set"]},
	                          fields=["name", "reference_name"], limit_page_length=0):
		company = frappe.db.get_value(SUBMISSION, row.reference_name, "company")
		if company:
			frappe.db.set_value(LOG, row.name, "company", company, update_modified=False)
	frappe.db.commit()
