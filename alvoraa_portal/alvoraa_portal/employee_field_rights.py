"""Who may change which Employee field (ALV-215, slice 063 SEC-17).

WHY THIS FILE EXISTS. Frappe HR gives "Employee Self Service" write on the
employee's own Employee record. So an employee could change their own
designation, manager, leave approver, company or pay-rule fields over the REST
API - and, once DTC's rule set is on, raise their own leave credit. Frappe's
field permission levels stop that; this file applies them on every site.

THREE LEVELS
  0  only SELF_EDITABLE: the person's own contact, address, emergency contact
     and CV details (ALV-266).
  2  everything else that holds a value: job, pay settings, approvers, identity,
     employment and exit dates, and any field added later. HR User, HR Manager
     and System Manager write; every role that reads Employee also reads these,
     so no screen loses a field.
  1  bank, statutory IDs and salary (the 13 PPJ already locked). HR Manager only
     (Surbhi, D2 and D3, 25 Oct 2026): no other role keeps a level-1 row.
  3  passport, health and family details (D6, ALV-266). HR User, HR Manager and
     System Manager read and write; nobody else sees them, the person included.

AND NOBODY BUT HR CHANGES SOMEONE ELSE'S RECORD (ALV-266). A manager reaches
their reports through their own User Permission (ALV-249), and Employee Self
Service writes level 0 - so without `employee_has_permission` below, a manager
could change a report's phone or passport. It refuses that, out loud, on every
path that saves the document.

WHY A MIGRATE FUNCTION, NOT A FIXTURE OR A PATCH. A patch never runs on a new
install (Frappe marks every patch done), so new tenants would ship open. A
Custom DocPerm fixture replaces a tenant's own rows by name. This runs on every
migrate and every install, writes only what is missing, and puts the rules back
if someone resets Employee permissions by hand.

AND ONE RULE NO SETTING CAN SAY: nobody changes these fields on their own
record, HR included (R4). `refuse_own_locked_change` below. It reads the level
from each field, so it needs no second list.
"""

import frappe
from frappe import _
from frappe.core.doctype.version.version import get_diff
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.model import display_fieldtypes, table_fields
from frappe.model.document import Document
from frappe.permissions import add_permission, update_permission_property

from hrms.alvoraa_hr_core.access import is_own_record, refuse

EMPLOYEE = "Employee"
RULE_SET = "Alvoraa Payroll Rule Set"

# Job, pay settings, approvers and identity. 01g section 3.1 and 04c section 1.
LEVEL_2 = (
	"designation", "employment_type", "reports_to", "leave_approver", "company",
	"department", "branch", "grade", "expense_approver", "shift_request_approver",
	"holiday_list", "default_shift", "attendance_device_id", "date_of_joining",
	"relieving_date", "status", "user_id", "first_name", "middle_name", "last_name",
	"gender", "date_of_birth",
	# Slice 080. A number the COMPANY hands out, so HR writes it and the person
	# does not - which is level 2 and not level 0. Level 1 would be wrong the
	# other way: it hides the field from colleagues, and the whole point is that
	# everyone in the company can see it. See alternative_number.py.
	"alvoraa_alternative_number",
)

# Bank, statutory IDs and salary - the 13 PPJ already holds at level 1.
LEVEL_1 = (
	"bank_ac_no", "bank_name", "iban", "ifsc_code", "micr_code", "ctc", "salary_mode",
	"salary_currency", "pan_number", "esi_number", "provident_fund_account",
	"payroll_cost_center", "employee_advance_account",
)

# The only fields a person changes on their own record (ALV-266, Surbhi, 31 Oct
# 2026). Every other Employee field that holds a value is put at level 2.
SELF_EDITABLE = (
	"cell_number", "personal_email", "prefered_contact_email", "prefered_email", "unsubscribed",
	"current_address", "current_accommodation_type", "permanent_address",
	"permanent_accommodation_type", "person_to_be_contacted", "emergency_phone_number", "relation",
	"marital_status", "bio", "image", "salutation", "education", "external_work_history",
	# ALV-495. The SECOND emergency contact, Surbhi 28 November 2026: "yes
	# employee can edit later". Without these three names here, ALV-266's rule
	# puts every other field at level 2 and the employee could not change their
	# own next of kin - the opposite of the decision. Found by the test, not by
	# reading: the three were created at level 2 on the first run.
	"alvoraa_second_person_to_be_contacted", "alvoraa_second_relation",
	"alvoraa_second_emergency_phone_number",
)

# Passport, health and family details: HR roles only, to read AND write (D6,
# Surbhi, 1 Nov 2026). Not the manager, and not the person either - Frappe's
# field levels go by role, never by whose record it is, so "HR or the person"
# cannot be said. The person asks HR. Level 3: level 1 is HR Manager only.
LEVEL_3 = (
	"passport_number", "date_of_issue", "valid_upto", "place_of_issue", "health_details",
	"health_insurance_no", "health_insurance_provider", "family_background", "blood_group",
)

# Fields someone who is not HR may change on ANOTHER person's record they can
# reach (a manager, for their reports). Empty: nobody may. Add a fieldname here
# to grant it. Only a SELF_EDITABLE field works - any other is level 2, and Frappe
# would put it back.
MANAGER_EDITABLE = ()

# How many people can READ a field at each level, fewest last. The numbers are
# an order, not a count. Frappe's level numbers are not a scale - 1 is the most
# private of the four, not the least - so "tighter" cannot be read off them and
# ALV-498 needs it spelt out.
#
#   0  everyone who can read the record, and the person edits their own
#   2  every role that reads Employee (HR User, HR Manager, System Manager write)
#   3  HR User, HR Manager and System Manager only - not the person
#   1  HR Manager alone
#
# WHY THE ORDER MATTERS. `lock_fields` may move a level it set itself, but only
# towards FEWER readers. Going the other way would widen who can read a field on
# the next migrate - a site holding a field at 1 that these lists call 2 would
# have it opened to every role that reads Employee. `test_alv215_apply_never_
# lowers_a_field_and_drops_other_level_1_rows` is the test that caught exactly
# that while ALV-498 was being built, with `middle_name`. The one exception is
# level 0, which is a decision somebody wrote down in SELF_EDITABLE.
READERS = {0: 3, 2: 2, 3: 1, 1: 0}

LEVEL_2_WRITERS = ("HR User", "HR Manager", "System Manager")
LEVEL_1_ROLE = "HR Manager"
ESS_ROLE = "Employee Self Service"


def apply():
	"""Lock the fields and add the rows. Safe to run twice: writes only what is missing.

	Run as Administrator (migrate, install): add_permission saves its row with
	the caller's own permissions.
	"""
	if not frappe.db.exists("DocType", EMPLOYEE):
		return

	lock_fields()
	changed = False
	rows = frappe.get_all("Custom DocPerm", filters={"parent": EMPLOYEE, "if_owner": 0},
	                      fields=["name", "role", "permlevel", "read", "write"])
	if not rows:
		# Standard rows only. add_permission copies them in first, so nobody loses access.
		rows = frappe.get_all("DocPerm", filters={"parent": EMPLOYEE, "if_owner": 0},
		                      fields=["name", "role", "permlevel", "read", "write"])
	at = {(r.role, r.permlevel): r for r in rows}

	for r in [r for r in rows if r.permlevel == 0 and (r.read or r.write)]:
		writes = r.write and r.role in LEVEL_2_WRITERS
		have = at.get((r.role, 2))
		if not have:
			add_permission(EMPLOYEE, r.role, 2)  # read
			changed = True
		if writes and not (have and have.write):
			update_permission_property(EMPLOYEE, r.role, 2, "write", 1)
			changed = True
		# D6: level 3 for HR roles only, read as they read level 0, write as they write it.
		have = at.get((r.role, 3))
		if r.role in LEVEL_2_WRITERS and not have:
			add_permission(EMPLOYEE, r.role, 3)
			changed = True
		if writes and not (have and have.write):
			update_permission_property(EMPLOYEE, r.role, 3, "write", 1)
			changed = True

	if (LEVEL_1_ROLE, 0) in at:
		have = at.get((LEVEL_1_ROLE, 1))
		if not have:
			add_permission(EMPLOYEE, LEVEL_1_ROLE, 1)
			changed = True
		if not (have and have.write):
			update_permission_property(EMPLOYEE, LEVEL_1_ROLE, 1, "write", 1)
			changed = True

	# ALV-266: Employee Self Service may not share an Employee record (a manager
	# could open a report's whole record to anyone; assigning shares it too), nor
	# export one (D6: a manager's CSV of their reports' personal details).
	for right in ("share", "export"):
		if frappe.db.exists("Custom DocPerm", {"parent": EMPLOYEE, "role": ESS_ROLE, "permlevel": 0, right: 1}):
			update_permission_property(EMPLOYEE, ESS_ROLE, 0, right, 0)
			changed = True

	# D2: PPJ's Payroll Users (and anyone else) lose level 1. Custom rows only -
	# a standard DocPerm row cannot be deleted, and Employee ships none at level 1.
	for r in rows:
		if ((r.permlevel == 1 and r.role != LEVEL_1_ROLE) or (r.permlevel == 3 and r.role not in LEVEL_2_WRITERS)) 				and frappe.db.exists("Custom DocPerm", r.name):
			frappe.delete_doc("Custom DocPerm", r.name, ignore_permissions=True, force=True)
			changed = True

	if changed:
		frappe.clear_cache(doctype=EMPLOYEE)


def lock_fields():
	"""Put every Employee field at the level the lists above say.

	Property Setters only, so an HR Manager saving a rule set can run it too.

	ALV-498. THE LISTS ARE THE TRUTH, AND THIS PUTS THE SITE BACK TO THEM. Until
	30 Nov 2026 this routine could only ever RAISE a level, and it said nothing
	at all about a `SELF_EDITABLE` field - those names are absent from `wanted`
	by construction, so whatever level was already saved simply stayed. Two
	things followed, and the first one actually happened:

	  * A field locked at 2 and added to `SELF_EDITABLE` afterwards kept the 2
	    for ever. The code read as though the person could edit their own field
	    and the saved lock said otherwise - and the saved lock wins. ALV-495's
	    three emergency-contact fields did exactly this on 29 Nov 2026, and the
	    test could only go green after the Property Setters were deleted by hand.
	  * A field sitting at 2 and moved to `LEVEL_1` would keep the 2. That is the
	    direction that matters: level 2 is readable by every role that reads
	    Employee, level 1 is HR Manager alone. Bank and salary fields would have
	    stayed visible to colleagues while the list said they were private.

	WHAT MAY BE CHANGED, AND WHAT IS LEFT ALONE. A level this routine set itself
	may be moved either way, because the lists are the only thing that decides
	it. A level a PERSON set, through Customize Form, is never touched - Frappe
	writes `is_system_generated = 0` for those and 1 for ours
	(`frappe/custom/doctype/property_setter/property_setter.py`, and
	`customize_form.py` passes False explicitly). PPJ's 13 at level 1 are safe
	either way: the list wants 1 and they are at 1, so nothing is written.

	KNOWN AND DELIBERATE GAP: a hand-made setting that contradicts the lists is
	skipped silently. That is exactly what this routine did before for every
	field, it is not a new hole, and guessing against a person's own choice is
	worse. A hand-made setting of 0 IS still corrected, because an unset level
	has always been raised.

	Why the level is changed with `db.set_value` and not `make_property_setter`:
	that helper INSERTS, and a Property Setter is named `<doctype>-<field>-<property>`,
	so calling it on a field that already has one raises a duplicate-name error
	rather than updating it. The old code never hit that only because it never
	touched a field twice.
	"""
	meta = frappe.get_meta(EMPLOYEE)
	wanted = {df.fieldname: 2 for df in meta.fields
	          if df.fieldtype not in display_fieldtypes and df.fieldname not in SELF_EDITABLE}
	# ALV-498: say 0 for the person's own fields rather than staying silent.
	# Nothing is written where the field is already at 0 - the healthy case - so
	# this adds no rows to a site that is already right.
	#
	# THIS GOES BEFORE THE LOCKED LISTS ON PURPOSE. The lists must not overlap,
	# and `test_no_field_appears_on_two_lists` proves they do not - but if one
	# ever did, the later `update` wins, and a locked list winning over level 0
	# is the safe way round. The other order would hand a bank or salary field to
	# the employee on the next migrate.
	wanted.update(dict.fromkeys(SELF_EDITABLE, 0))
	wanted.update(dict.fromkeys(LEVEL_2 + rule_set_fields(), 2))
	wanted.update(dict.fromkeys(LEVEL_3, 3))
	wanted.update(dict.fromkeys(LEVEL_1, 1))

	# One query, not one per field. `get_all` does not check permissions, which
	# is what lets the rule-set save path run this as an HR Manager.
	saved = {r.field_name: r for r in frappe.get_all(
		"Property Setter",
		filters={"doc_type": EMPLOYEE, "property": "permlevel", "doctype_or_field": "DocField"},
		fields=["name", "field_name", "value", "is_system_generated"])}

	changed = False
	for fieldname, level in wanted.items():
		df = meta.get_field(fieldname)
		if not df or (df.permlevel or 0) == level:
			continue
		setter = saved.get(fieldname)
		mine = bool(setter and setter.is_system_generated)
		# Unset: raise it, as this routine always has. 2 -> 3: D6 moved health
		# insurance up, and that path must keep working with no setter present.
		# Otherwise only a level this routine wrote itself may be moved, and only
		# towards fewer readers - or to 0, which is the whole point of ALV-498.
		if not (not df.permlevel
		        or (level == 3 and df.permlevel == 2)
		        or (mine and level == 0)
		        or (mine and READERS[level] < READERS[df.permlevel])):
			continue
		if setter:
			frappe.db.set_value("Property Setter", setter.name, "value", level)
		else:
			make_property_setter(EMPLOYEE, fieldname, "permlevel", level, "Int",
			                     validate_fields_for_doctype=False)
		changed = True
	if changed:
		frappe.clear_cache(doctype=EMPLOYEE)
	return changed


def rule_set_fields():
	"""Every Employee field any pay rule set names in one of its `*_field` settings."""
	if not frappe.db.table_exists(RULE_SET):
		return ()
	settings = [df.fieldname for df in frappe.get_meta(RULE_SET).fields if df.fieldname.endswith("_field")]
	names = set()
	for row in frappe.get_all(RULE_SET, fields=settings):
		names.update(v.strip() for v in row.values() if v and v.strip())
	return tuple(sorted(names))


def own_record_message():
	return _("You cannot change your own job, pay or bank details. Ask another HR person to make this change.")


def refuse_own_locked_change(doc, method=None):
	"""Employee validate (R4): nobody changes a locked field on their own record.

	Frappe has already put back any locked field the caller may not write, so a
	change still showing here comes from someone who holds that level - HR.

	Skips read-only fields and tables (ALV-266): code rewrites them on every
	save (employee_name, documents_summary, a document row turning Expired). No
	job, pay or bank field is either.
	"""
	if doc.is_new() or not doc.get_doc_before_save():
		return
	changed = [_(df.label) for df in doc.meta.get_high_permlevel_fields()
	           if not df.read_only and df.fieldtype not in table_fields and doc.has_value_changed(df.fieldname)]
	if not changed:
		return
	if is_own_record(doc.name):
		# Names the fields (labels, never values): since D6 they can be a passport
		# or health detail, not only job, pay or bank.
		refuse(
			_("You cannot change {0} on your own record. Ask another HR person to make this change.").format(
				", ".join(changed)),
			"SEC-17",
			"Employee save",
			doc.doctype,
			doc.name,
		)


def refuse_import_of_locked_columns(doc, method=None):
	"""Data Import validate: say so, instead of Frappe silently dropping the column.

	A sheet with a bank, PAN, ESI or PF column imported by an HR User would
	"succeed" with those values quietly thrown away.
	"""
	if doc.reference_doctype != EMPLOYEE or not (doc.import_file or doc.google_sheets_url):
		return
	can_write = set(frappe.get_meta(EMPLOYEE).get_permlevel_access("write"))
	locked = [
		col.df.label
		for col in doc.get_importer().import_file.columns
		if col.df and col.df.parent == EMPLOYEE and (col.df.permlevel or 0) not in can_write
	]
	if locked:
		frappe.throw(
			_("This file has columns you are not allowed to change: {0}. Remove them from the file, "
			  "or ask an HR Manager to run this import.").format(", ".join(locked)),
			frappe.PermissionError,
		)


def refuse_locked_promotion_fields(doc, method=None):
	"""Employee Promotion / Transfer before_submit and before_cancel: refuse before anything is written.

	Both write onto the Employee as the person clicking, and Frappe silently puts
	back - or, on a new record, blanks - any field they may not write. So an HR
	User's revised CTC vanished, a cancelled Promotion kept its CTC, and a Transfer
	with a new employee ID gave the new record no bank account while the old one
	was marked Left. Every field the action would write is checked here instead.
	"""
	if is_own_record(doc.employee):
		refuse(own_record_message(), "SEC-17", f"{doc.doctype} {method}", doc.doctype, doc.name)

	meta = frappe.get_meta(EMPLOYEE)
	can_write = set(meta.get_permlevel_access("write"))
	fields = [d.fieldname for d in doc.get("promotion_details") or doc.get("transfer_details") or []]
	if doc.get("revised_ctc"):
		fields.append("ctc")
	if doc.get("new_company") and doc.new_company != doc.company:
		fields += ["company", "date_of_joining"]
	if doc.get("create_new_employee_id"):
		# Submit copies every field into a new record and relieves the old one;
		# cancel makes the old one Active again.
		source = frappe.get_doc(EMPLOYEE, doc.employee)
		fields += [df.fieldname for df in meta.get_high_permlevel_fields() if source.get(df.fieldname)]
		fields += ["status", "relieving_date"]
	locked = sorted({meta.get_label(f) for f in fields
	                 if meta.get_field(f) and (meta.get_field(f).permlevel or 0) not in can_write})
	if locked:
		frappe.throw(
			_("You are not allowed to change {0}, so this cannot be submitted or cancelled. "
			  "Nothing has been changed. Ask an HR Manager to do it.").format(", ".join(locked)),
			frappe.PermissionError,
		)


def lock_new_custom_field(doc, method=None):
	"""Custom Field after_insert: a locked field created after install is locked at once.

	Frappe HR creates PAN, ESI, PF, IFSC and MICR when the first Indian company
	is set up - after install - so without this they stay open until the next
	migrate. Same for a pay field a rule set already names.
	"""
	if doc.dt != EMPLOYEE or doc.permlevel or doc.fieldtype in display_fieldtypes:
		return
	# ALV-266: a new field is HR's to write unless it is on SELF_EDITABLE.
	level = (1 if doc.fieldname in LEVEL_1 else 3 if doc.fieldname in LEVEL_3
	         else 0 if doc.fieldname in SELF_EDITABLE else 2)
	if level:
		make_property_setter(EMPLOYEE, doc.fieldname, "permlevel", level, "Int",
		                     validate_fields_for_doctype=False)
		frappe.clear_cache(doctype=EMPLOYEE)


def employee_has_permission(doc, ptype=None, user=None, debug=False):
	"""has_permission hook (ALV-266): only HR changes someone else's Employee record.

	Frappe v16 treats anything but True as a denial, so every allowed case
	returns True. Runs before Frappe quietly puts back fields the caller may not
	write, so a manager's change to a report's `reports_to` is refused too, not
	silently undone. An unchanged document (a plain "may this login write it?"
	check) gets False unless MANAGER_EDITABLE grants a field. The Desk form asks
	without a type, so it still opens editable; its Save is refused.
	"""
	if ptype != "write" or not isinstance(doc, Document) or doc.is_new():
		return True
	user = user or frappe.session.user
	if user == "Administrator" or set(LEVEL_2_WRITERS) & set(frappe.get_roles(user)):
		return True
	if is_own_record(doc.name, user):
		return True  # own record: the field levels decide, as in ALV-215

	changed = changed_fieldnames(doc)
	if not changed:
		return bool(MANAGER_EDITABLE)
	if changed - set(MANAGER_EDITABLE):
		refuse(
			_("Only HR can change another person's employee record. Ask HR to make this change."),
			"ALV-266",
			"Employee save",
			EMPLOYEE,
			doc.name,
		)
	return True


def changed_fieldnames(doc):
	"""Names of the fields this save changes - never their values.

	Its own function so that no frame left on the stack when the hook refuses
	holds the other person's old values: a bulk edit logs the traceback with
	every local variable (06-security, blocker 1).
	"""
	diff = get_diff(frappe.get_doc(EMPLOYEE, doc.name), doc)  # None when nothing changed
	if not diff:
		return set()
	return ({c[0] for c in diff.changed if (c[1] or None) != (c[2] or None)}
	        | {r[0] for r in diff.added + diff.removed + diff.row_changed})


def refuse_rename_unless_hr(doc, method=None, *args, **kwargs):
	"""Employee before_rename (ALV-266): only HR renames an Employee ID.

	A rename relinks every record that points at the ID, and breaks every
	outside sheet keyed by it (06-security, blocker 2). Merging goes this way too.
	"""
	if frappe.session.user == "Administrator" or set(LEVEL_2_WRITERS) & set(frappe.get_roles()):
		return
	refuse(_("Only HR can change an employee ID. Ask HR to make this change."),
	       "ALV-266", "Employee rename", EMPLOYEE, doc.name)


@frappe.whitelist()
def get_employee_field_property(employee: str, fieldname: str):
	"""Replaces hrms.hr.utils.get_employee_field_property (step B, override_whitelisted_methods).

	The Promotion and Transfer field picker calls it. Upstream checks the caller
	may read the Employee, then returns ANY field, ignoring field levels - so an
	HR User could read a bank account number this file hides on the form.
	Check the level, then hand over to upstream unchanged.
	"""
	from hrms.hr.utils import get_employee_field_property as upstream

	field = frappe.get_meta(EMPLOYEE).get_field(fieldname) if fieldname else None
	if employee and field and field.permlevel:
		doc = frappe.get_doc(EMPLOYEE, employee, check_permission=True)
		if not doc.has_permlevel_access_to(fieldname, df=field, permission_type="read"):
			refuse(_("You do not have access to this field."), "SEC-17",
			       "get_employee_field_property", EMPLOYEE, employee)
	return upstream(employee, fieldname)
