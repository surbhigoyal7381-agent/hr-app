"""The job a person holds: its description and what it is measured on (slice 097).

One function, `role_for_employee`, used by the My profile card, the manager and
HR scorecard, and (097b) the copy a review keeps. It lives here, beside
`access.py`, because this is the one package both `alvoraa_portal` and
`alvoraa_goals` already import, so no app has to import the other.

Three rules that are easy to get wrong:

* **Live, never cached.** It reads the Employee's CURRENT designation every
  call, so a change of role shows at once and nobody is shown an old role's
  KRAs as theirs. Nothing on this path is cached, in any layer.
* **The caller passes an employee the SERVER worked out.** Never a value from
  the browser. The reads below skip permission checks on Designation,
  Appraisal Template and KRA on purpose (an Employee Self Service user has no
  read right on them); that is safe only because of this rule and because the
  result is shaped to four fields.
* **The Goals gate is the caller's job.** This always returns `kras`; the
  callers drop the key when the tenant has no Goals, so the job description
  still shows.
"""

import frappe
from frappe.utils import flt


def role_for_employee(employee):
	"""`{designation, description, kras, weights_ok}` for one Employee.

	`kras` rows carry only `title`, `description` and `weightage`: no template
	name, no KRA id, no score (097 SEC-3, PRIV-1).
	"""
	designation = frappe.db.get_value("Employee", employee, "designation") or ""
	if not designation:
		# No role means no template either (decision D5): never guess one.
		return {"designation": "", "description": "", "kras": [], "weights_ok": False}

	row = (
		frappe.db.get_value("Designation", designation, ["description", "appraisal_template"], as_dict=True)
		or {}
	)
	template = row.get("appraisal_template") or _template_for_same_role(employee, designation)

	kras = _kras_of(template) if template else []
	return {
		"designation": designation,
		"description": row.get("description") or "",
		"kras": kras,
		"weights_ok": bool(kras) and flt(sum(k["weightage"] for k in kras), 2) == 100,
	}


def template_for_employee(employee):
	"""The Appraisal Template that holds this person's KRAs, or None. The same order as the card above: the
	role's own template first, then the person's own template from a record made for this same role. The goal
	form's KRA list (kra_api) reads this too, so the two never disagree (ALV-666)."""
	designation = frappe.db.get_value("Employee", employee, "designation") if employee else None
	if not designation:
		return None
	return frappe.db.get_value("Designation", designation, "appraisal_template") or _template_for_same_role(
		employee, designation
	)


def _template_for_same_role(employee, designation):
	"""The person's own template, but ONLY from a record made for this same role.

	An Appraisal or Appraisee row whose designation is empty or different is a
	different role and is ignored (097 SEC-4, fail closed). Cancelled
	appraisals are skipped.
	"""
	return frappe.db.get_value(
		"Appraisal",
		{
			"employee": employee,
			"designation": designation,
			"docstatus": ["!=", 2],
			"appraisal_template": ["is", "set"],
		},
		"appraisal_template",
		order_by="creation desc",
	) or frappe.db.get_value(
		"Appraisee",
		{"employee": employee, "designation": designation, "appraisal_template": ["is", "set"]},
		"appraisal_template",
		order_by="creation desc",
	)


def _kras_of(template):
	"""The template's KRAs in order: two queries however many KRAs there are."""
	rows = frappe.get_all(
		"Appraisal Template Goal",
		filters={"parent": template, "parenttype": "Appraisal Template"},
		fields=["key_result_area", "per_weightage"],
		order_by="idx asc",
	)
	rows = [r for r in rows if r.key_result_area]
	if not rows:
		return []
	found = {
		k.name: k
		for k in frappe.get_all(
			"KRA",
			filters={"name": ["in", [r.key_result_area for r in rows]]},
			fields=["name", "title", "description"],
		)
	}
	return [
		{
			"title": (found.get(r.key_result_area) or {}).get("title") or r.key_result_area,
			"description": (found.get(r.key_result_area) or {}).get("description") or "",
			"weightage": flt(r.per_weightage),
		}
		for r in rows
	]
