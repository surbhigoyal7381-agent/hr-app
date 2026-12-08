"""D37: give the joiner access-log rows that already exist a company.

New rows copy the company from the joiner's invite when they are written. Rows written before
that have none, so they stay hidden from every HR Manager (System Manager still sees them).
This fills them ONCE, here, instead of working it out on every read.

The company is taken only where it is certain:
- the invite's own `company`, if it has one;
- else the company of the Employee the invite already links to (`Employee.company`);
- else the site's only company, when the site has exactly one.
Nothing is taken from the person who sent the invite: their scope today says nothing about
the company they sent it for (they may have moved or look after several), and a wrong company
would hand a joiner's rows to the wrong HR. An invite this cannot place stays empty, and
nothing fills its log rows later, so they stay System Manager only. Safe to run twice: it only touches rows still empty.
"""

import frappe

SUBMISSION = "Alvoraa Joiner Submission"
LOG = "Alvoraa Photo Access Log"


def execute():
	# Patches run before the schema sync, so the new column has to be loaded first.
	frappe.reload_doc("Alvoraa Portal", "doctype", "alvoraa_joiner_submission")
	frappe.reload_doc("Alvoraa Portal", "doctype", "alvoraa_photo_access_log")

	companies = frappe.get_all("Company", pluck="name", limit_page_length=2)
	only_company = companies[0] if len(companies) == 1 else None

	for sub in frappe.get_all(SUBMISSION, filters={"company": ["is", "not set"]},
	                          fields=["name", "employee"], limit_page_length=0):
		company = (frappe.db.get_value("Employee", sub.employee, "company")
		           if sub.employee else None) or only_company
		if company:
			frappe.db.set_value(SUBMISSION, sub.name, "company", company, update_modified=False)

	for row in frappe.get_all(LOG, filters={"employee": ["is", "not set"], "company": ["is", "not set"],
	                                        "reference_name": ["is", "set"]},
	                          fields=["name", "reference_name"], limit_page_length=0):
		company = frappe.db.get_value(SUBMISSION, row.reference_name, "company")
		if company:
			frappe.db.set_value(LOG, row.name, "company", company, update_modified=False)
	frappe.db.commit()
