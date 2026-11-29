"""Keep a record of every change made to a payslip after it is signed off.

ALV-487. A payslip's earning and deduction rows each store the sum used to work
the line out - its `condition` and its `formula`. Frappe HR leaves both of those
open after submission (`allow_on_submit` on `Salary Detail`), while the `amount`
itself is sealed. So the money on a paid payslip cannot move, but the stored
explanation behind it can be rewritten afterwards, and nothing says so.

MEASURED, NOT ASSUMED. On 28 Nov 2026 a real submitted payslip had its Provident
Fund formula rewritten through the ordinary save route. The change was accepted,
the amount did not move, and NO history row was written. The control in the same
run - changing `amount` on the same row - was refused, which is how we know the
write only got through on `allow_on_submit`. Full working in ALV-487's comment.

WHY IT MATTERS. Nothing we build reads the stored formula back; that was grepped
and confirmed. The exposure is for a human: the working is on the Desk payslip
form, so somebody auditing a payslip years later can read a formula that was
edited after payment, with nothing to tell them. Counsel's answers of 24 Nov 2026
set five-year retention on payroll records. A working kept for five years has to
be the working that was used, or keeping it is theatre.

CONFIGURATION, NOT CODE. Frappe writes a `Version` row on save whenever the
doctype has `track_changes` (`frappe/model/document.py`). It is simply off for
Salary Slip - no setting anywhere, just the shipped default. Switching it on
records every after-submit change, including child rows, with who and when, on
the document's own timeline. No hook, no behaviour change, no new screen.

THE SAME PATH `org_job_link` ALREADY TAKES for Job Opening, and for the same
reason: a Frappe HR doctype that keeps no history of its own, given one through a
Property Setter from this app rather than an edit to vendored code.

WHAT WE DELIBERATELY DID NOT DO. Flipping `allow_on_submit` to 0 on
`Salary Detail` would stop the edit instead of recording it, but that is
upstream's field on upstream's child table, and an administrator correcting an
old formula is presumably why it is open. Recording the correction is enough.

COST, MEASURED ON PRODUCTION 29 Nov 2026. Two hundred and forty payslips exist
across all seven sites, on two of them; DTC still runs payroll in Excel. So this
costs nothing today. When DTC's 442 people move in it adds roughly 1,300 history
rows a month against the 221,202 already there. One extra insert per payslip
save.

WHO CAN READ IT. THIS DOES WIDEN IT, and an earlier version of this docstring
said the opposite. The correction, read in Frappe 16.35.0 on 29 Nov 2026:

`Version` as a doctype is readable by Administrator and System Manager only
(`version.json`). But the document timeline does not go through those
permissions. `frappe/desk/form/load.py` `getdoc` checks only
`doc.check_permission("read")` on the payslip, then `get_versions(doc)` returns
early if `track_changes` is off and otherwise calls `frappe.get_all("Version",
...)` - and `frappe.get_all` says in its own docstring that it "will **not**
check for permissions". So every history row for a payslip is served to anyone
who can read that payslip. `getdoc` is whitelisted and `is_whitelisted` refuses
only Guest, so a Website User can call it directly even with no Desk screen.

Salary Slip grants read to HR User, HR Manager and Employee, and has no
permlevel above 0. So after this change:

  - an HR User who is not a System Manager can read every edit to any payslip
    they can open, including the old and new figures and who made the change;
  - an employee can read their own payslip's edit history, including the user
    id of the HR person who changed it and any draft figures from during the
    payroll run.

No cross-employee leak: the rows are filtered on `ref_doctype` and `docname`
only, so nobody sees anybody else's payslip.

Measured on production 29 Nov 2026, so the size of this is on the record: DTC
has 447 of its 459 employee logins as Website Users and 12 as System Users, and
HR User is held by 8 people there against 2 System Managers. Our own portal
never asks for a document timeline (`get_docinfo` and `getdoc` appear nowhere in
`alvoraa_portal` outside two tests), so no screen we build shows this - it is
reachable through the API. And today there is almost nothing to read: 240
payslips exist across all seven sites, none of them DTC's.
"""

import frappe

SALARY_SLIP = "Salary Slip"


def after_migrate():
	"""Wired to after_migrate AND after_install.

	A patch would not do: Frappe marks patches done at install, so a brand new
	tenant would never get this. Guarded on the doctype existing, because
	install order is not ours to choose - a site without Frappe HR yet gets
	nothing here and picks it up on its next migrate.

	Runs by itself. If tracking is already on nothing is written, so a migrate
	that re-applies it costs one read of the meta. If a stale setting says it is
	off, that setting is removed and replaced rather than treated as done.
	"""
	if not frappe.db.exists("DocType", SALARY_SLIP):
		return False

	# Read the stored VALUE, not just whether a row exists. A Property Setter
	# saying "0" would otherwise count as done, tracking would stay off for
	# ever, and nothing would say so - a compliance control failing open and
	# quiet. Found at review, not by writing it.
	#
	# Read from the table rather than from `frappe.get_meta`. Deleting a
	# Property Setter does not reliably refresh the cached meta inside the same
	# process - measured 29 Nov 2026, it still reported the old value - so a
	# guard built on the meta can decide the opposite of the truth.
	setter = frappe.db.get_value("Property Setter",
	                             {"doc_type": SALARY_SLIP,
	                              "property": "track_changes"},
	                             ["name", "value"], as_dict=True)
	if setter and setter.value == "1":
		return False

	# If a future Frappe HR ships it switched on, there is nothing to add.
	if not setter and frappe.db.get_value("DocType", SALARY_SLIP, "track_changes"):
		return False

	if setter:
		frappe.delete_doc("Property Setter", setter.name, force=True,
		                  ignore_permissions=True)

	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	# validate_fields_for_doctype=False on purpose. It only re-validates the
	# whole of Salary Slip's fields, which is nothing to do with this flag, and
	# a tenant carrying one bad customisation on Salary Slip would throw here -
	# aborting the rest of the after_migrate list, including the rule that locks
	# the pay fields on Employee to HR.
	make_property_setter(SALARY_SLIP, None, "track_changes", "1", "Check",
	                     for_doctype=True, validate_fields_for_doctype=False)
	return True
