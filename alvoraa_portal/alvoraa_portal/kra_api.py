"""Key Result Areas: what an employee's objectives are allowed to hang under.

The industry pattern, and the one Frappe HR already implements:

    KRA                      the library - "Revenue Growth", "Team Development"
    Appraisal Template       groups KRAs for a ROLE, each with a weightage
    Appraisal Template Goal  one KRA + its per_weightage
    Appraisal / Appraisee    assigns a template to a person for a cycle

KRAs belong to the JOB, not the person: two Sales Managers share them. They are
written once by HR with the function head, reviewed yearly, and carry weightages
summing to 100. Objectives change every cycle; KRAs rarely do.

So nothing new is invented here. An employee's KRAs are read from the template
they have been assigned, which is the only honest answer to "has HR defined KRAs
for this person yet".

Making the link mandatory is the control that stops goal-setting drifting away
from the role - somebody doing excellent work on something nobody asked for.
"""

import frappe
from frappe import _

from alvoraa_portal.subscription import requires_feature

# Whether an objective may be SUBMITTED without a KRA. Stored the same way as
# every other org-level switch on this site.
MANDATORY_KEY = "kra_link_mandatory"


def is_mandatory():
	return str(frappe.db.get_default(MANDATORY_KEY) or "0") in ("1", "true", "True")


def _employee_template(employee):
	"""The Appraisal Template that holds this employee's KRAs, or None.

	ALV-666: the same rule as the "My role" card, from the one shared reader: the role's (Designation's) template
	first, then the person's own Appraisal or Appraisee template, but only one made for this same role and not
	cancelled. Before, this read only the person's latest appraisal, so a role with KRAs showed them on the card
	while the goal form offered none, and an old template from an earlier role could be offered.
	"""
	from hrms.alvoraa_hr_core.role import template_for_employee

	return template_for_employee(employee) if employee else None


def kras_for_employee(employee):
	"""KRAs this employee may hang an objective under, with their weightages.

	Filtered to their own template on purpose. Offering every KRA on the site
	would let someone in Finance file objectives under a Sales area, which is
	precisely what the link exists to prevent.
	"""
	template = _employee_template(employee)
	if not template or not frappe.db.table_exists("Appraisal Template Goal"):
		return []

	rows = frappe.get_all(
		"Appraisal Template Goal",
		filters={"parent": template, "parenttype": "Appraisal Template"},
		fields=["key_result_area", "per_weightage"],
		order_by="idx asc")

	out = []
	for r in rows:
		if not r.key_result_area:
			continue
		out.append({
			"kra": r.key_result_area,
			"title": frappe.db.get_value("KRA", r.key_result_area, "title")
			or r.key_result_area,
			"description": frappe.db.get_value("KRA", r.key_result_area, "description") or "",
			"weightage": r.per_weightage or 0,
		})
	return out


@frappe.whitelist()
@requires_feature("goals")
def get_my_kras():
	"""What the objective form should offer, and what to say when it can offer nothing.

	Returns `available: False` rather than an empty list plus a guess, so the
	portal can show the employee a clear explanation instead of an empty dropdown
	that looks broken.

	No employee argument (ALV-580): this used to take one from the browser and
	answer for ANY employee, so a signed-in colleague could read another person's
	template name and KRAs. The caller's own Active employee is the only subject.
	"""
	from alvoraa_portal.hr_api import _get_employee

	me = _get_employee()
	if not me:
		frappe.throw(_("No employee record is linked to this account."))
	emp = me.name

	kras = kras_for_employee(emp)
	return {
		"employee": emp,
		"kras": kras,
		"available": bool(kras),
		"mandatory": is_mandatory(),
		"template": _employee_template(emp),
		# The total is worth showing: weightages are meant to sum to 100, and a
		# template that does not is a setup mistake HR would want to see.
		"total_weightage": sum(k["weightage"] for k in kras),
	}


def _kra_rows(employee):
	from alvoraa_goals import kra_scoring

	rows = kra_scoring.template_rows(employee)
	titles = {k.name: k.title for k in frappe.get_all(
		"KRA", filters={"name": ["in", [r["kra"] for r in rows] or [""]]}, fields=["name", "title"])}
	return [{"kra": r["kra"], "title": titles.get(r["kra"]) or r["kra"], "weightage": r["weightage"]} for r in rows]


def _may_read_guide(subject):
	"""May the caller read this person's areas? Self, an Active manager above them at any depth, or HR in scope.

	Fails closed (178 SEC-1): a leaver, a Suspended manager, an HR leaver, a System Manager without an HR role,
	a peer and a colleague are all refused.
	"""
	from alvoraa_goals.controllers.approval_lock import _in_hr_scope, _is_leaver
	from alvoraa_goals.permissions import descendants
	from hrms.alvoraa_hr_core.access import HR_ROLES

	user = frappe.session.user
	if not user or user == "Guest" or not subject:
		return False
	row = frappe.db.get_value("Employee", subject, ["status", "user_id"], as_dict=True)
	if not row or row.status != "Active":
		return False
	if row.user_id == user:
		return True
	me = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
	if me and subject in descendants(me):
		return True
	return bool(HR_ROLES & set(frappe.get_roles(user))) and not _is_leaver(user) and _in_hr_scope(subject, user)


@frappe.whitelist()
@requires_feature("goals")
def get_kra_guide(employee=None):
	"""The role's areas and how many live objectives sit under each, for one person (slice 178, G1).

	Answers exactly `{designation, by_kra, kras}` (kras is empty unless by_kra is 1); each row exactly `{kra, title, weightage, objectives}`. No goal name,
	progress, score, description or template name (SEC-2). One grouped count, so the cost does not grow with
	the number of areas.
	"""
	from alvoraa_portal.goals_api import cycle_by_employee, in_cycle
	from hrms.alvoraa_hr_core.access import refuse

	if not employee:
		from alvoraa_portal.hr_api import _get_employee

		me = _get_employee()
		employee = me.name if me else None
	# AC-51 (re-review N1): the cycle mark is read FIRST. An item-weights cycle keeps today's form for everyone, so
	# the answer carries nothing, needs no reader check and writes no refusal line. It tells the caller only
	# that this person's cycle is not scored by KRA. An unknown person is not answered here: the check below refuses.
	from alvoraa_goals import kra_scoring

	cycle_of = cycle_by_employee([employee])
	if employee in cycle_of and not kra_scoring.is_by_kra(cycle_of[employee]):
		return {"designation": "", "by_kra": 0, "kras": []}
	if not _may_read_guide(employee):
		refuse(_("Key Result Areas are not shown to you for this person."), "178-SEC-1",
		       "kra_api.get_kra_guide", "Employee", employee)
	designation = frappe.db.get_value("Employee", employee, "designation") or ""

	# Two reads for any number of areas (kras_for_employee asks twice per area, which this call must not).
	rows = _kra_rows(employee)
	areas = [{"kra": r["kra"], "title": r["title"], "weightage": r["weightage"]} for r in rows]
	counts = {}
	if areas:
		goals = frappe.get_all(
			"Individual Goal",
			filters={"employee": employee, "kra": ["in", [a["kra"] for a in areas]], "goal_type": "Business",
			         "status": ["!=", "Cancelled"], "docstatus": ["!=", 2]},
			fields=["kra", "employee", "appraisal_cycle"])
		for g in in_cycle(goals, cycle_of):
			counts[g["kra"]] = counts.get(g["kra"], 0) + 1
	return {
		"designation": designation,
		"by_kra": 1,
		"kras": [{"kra": a["kra"], "title": a["title"], "weightage": a["weightage"],
		          "objectives": counts.get(a["kra"], 0)} for a in areas],
	}


@frappe.whitelist()
@requires_feature("goals")
def report_missing_kra(message=None):
	"""Tell HR that this employee cannot set objectives yet.

	A dead end with no way out is the worst version of a mandatory field, so the
	dialog that blocks the employee also gives them this. It reaches HR through
	Frappe's own Notification Log, which is what puts it in their bell - not a
	parallel inbox nobody checks.
	"""
	from alvoraa_portal.hr_api import _get_employee

	emp = _get_employee()
	emp_name = frappe.db.get_value("Employee", emp, "employee_name") if emp else None
	who = emp_name or frappe.session.user

	recipients = _hr_users()
	if not recipients:
		# Better to say so than to accept the click and drop it silently.
		frappe.throw(_("No HR user is set up on this site to receive the request."))

	subject = _("{0} cannot set objectives - no KRAs assigned").format(who)
	body = _(
		"{0} tried to create an objective, but has no Key Result Areas available.\n\n"
		"They have no appraisal template assigned, or the template has no KRAs in it.\n\n"
		"Assign an appraisal template with KRAs so they can continue."
	).format(who)
	if message:
		body += "\n\n" + _("They added:") + "\n" + str(message)[:1000]

	sent = []
	for user in recipients:
		doc = frappe.get_doc({
			"doctype": "Notification Log",
			"for_user": user,
			"type": "Alert",
			"subject": subject,
			"email_content": body,
			"document_type": "Employee",
			"document_name": emp,
		})
		doc.flags.ignore_permissions = True
		doc.insert(ignore_permissions=True)
		sent.append(user)

	frappe.db.commit()
	return {"ok": True, "notified": len(sent)}


def _hr_users():
	"""Enabled users holding an HR role. Deduplicated, Administrator excluded."""
	rows = frappe.get_all(
		"Has Role",
		filters={"role": ["in", ["HR Manager", "HR User"]], "parenttype": "User"},
		fields=["parent"])
	users = {r.parent for r in rows if r.parent and r.parent != "Administrator"}
	if not users:
		return []
	enabled = frappe.get_all("User", filters={"name": ["in", list(users)], "enabled": 1},
	                         pluck="name")
	return sorted(enabled)


def validate_goal_kra(doc, method=None):
	"""Refuse to ACTIVATE an objective with no KRA, when HR has made it mandatory.

	Draft is deliberately still allowed. Blocking outright would stop everyone
	writing objectives the moment HR forgets a template, and the point of the
	setting is to keep goals tied to the role - not to hold people hostage to a
	configuration gap. They can write it now and attach the KRA when it exists.
	"""
	if not is_mandatory():
		return
	if getattr(doc, "kra", None):
		return
	if (getattr(doc, "status", "") or "").lower() == "draft":
		return

	frappe.throw(
		_("This objective needs a Key Result Area before it can be activated. "
		  "Your organisation requires every objective to sit under one. "
		  "Save it as a draft, or ask HR to assign your appraisal template."),
		title=_("Key Result Area required"),
	)
