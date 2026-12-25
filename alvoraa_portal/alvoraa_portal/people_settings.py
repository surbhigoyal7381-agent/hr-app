"""What people can see and change about each other - the card's own endpoints.

Slice 078, step 3 (the field picker) and step 5 (the document types).

**The card is ABSENT for anyone who is not a System Manager, never greyed.** A
greyed control is a statement that somebody else can do this, which is both
true and useless; an absent one is the answer. `get_people_settings` refuses
everybody else, and `orgLoadPeople()` hides the card when it is refused - the
same shape the birthdays switch already uses.

**Saving goes through `alvoraa_org_structure.settings.set_cover_setting`**, not
through anything here, because all four keys are in its `ACCESS_GRANTING` set
and that path already does the three things that matter: System Manager only,
anybody else refused and logged as a structured line, and a `Version` row in
the same transaction naming the key, the old value and the new one. Writing a
second setter would have been a second place for those three things to be got
wrong.

**The audience figure counts PEOPLE, not accounts.** On the PP Jewellers copy
five accounts hold HR Manager and three of them are real people, so "7 people"
had to mean seven people or the sentence beside it is a lie. Disabled logins,
`Administrator` and `Guest` are all out.
"""

import json

import frappe
import hrms.alvoraa_org_structure.people_fields as people_fields
import hrms.alvoraa_org_structure.settings as org_settings
from hrms.alvoraa_org_structure.settings import position_readers
from frappe import _
from frappe.utils import cint

from alvoraa_portal.joiner_invite import what_the_employer_has_not_set

POSITION = "Alvoraa Position"
DOC_TYPE = "Employee Document Type"

PROFILE_KEY = "alvoraa_positions_profile_fields"
DOCS_KEY = "alvoraa_positions_document_types"
MY_KEY = "alvoraa_my_profile_fields"
NOT_HIRED_KEY = "alvoraa_joiner_not_hired_days"
BACKSTOP_KEY = "alvoraa_joiner_backstop_days"
WARN_KEY = "alvoraa_joiner_warn_days"
FORM_ON_KEY = "alvoraa_joiner_form_on"
LINK_KEY = "alvoraa_joiner_link_days"
EMAIL_PHOTO_KEY = "alvoraa_photo_in_emails"
# Slice 079. The joiner section stops being facts only: 078 DECISION B made it
# a read-only panel because the Web Form owned the joiner's field list, and
# decision 5 reverses that - the tick is ours now, so the fourth picker is
# built, with its own "must fill in" tick inside it.
JOINER_FIELDS_KEY = "alvoraa_joiner_fields"
JOINER_REQUIRED_KEY = "alvoraa_joiner_required_fields"
MY_REQUIRED_KEY = "alvoraa_my_profile_required_fields"
JOINER_DOCS_KEY = "alvoraa_joiner_required_documents"
# ALV-353. The joiner's own tick of document types. DOCS_KEY above is the STAFF
# one (whose existing documents are readable on a profile) and is not this.
JOINER_TICKED_DOCS_KEY = "alvoraa_joiner_document_types"
DOCUMENT_DAYS_KEY = "alvoraa_joiner_document_days"
NOTICE_KEY = "alvoraa_joiner_notice_text"
# The employer's own contact. Read by every joiner screen since 078 and written
# by nothing but a test, so at every real tenant that page would have refused to
# render for ever. NOT access-granting: a phone number is HR's own detail, not a
# decision about who sees whom.
HR_PHONE_KEY = "alvoraa_hr_contact_phone"
HR_EMAIL_KEY = "alvoraa_hr_contact_email"
# Slice 089. What a direct manager sees of a team member, and who confirms a
# leaver a manager reports.
SEES_KEY = "alvoraa_manager_sees_team_details"
CONFIRM_KEY = "alvoraa_leaver_confirm_role"

# A document of one of these categories is an identity, statutory or
# background-check paper. Ticking one puts the FILE itself one click from a
# structure page, so the card says so standing, in amber, without anybody
# having to open a dialog (AC-84).
SENSITIVE_CATEGORIES = ("Identity", "Statutory", "Verification", "Employment", "Address")


def _require_system_manager(endpoint):
	if frappe.session.user in ("Guest", ""):
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	if "System Manager" not in frappe.get_roles():
		from hrms.alvoraa_hr_core.access import refuse

		# Neither the key nor the value is logged: the rule id says enough.
		refuse(_("Only a System Manager can change who may see the org chart. "
		         "Ask your System Manager to make this change."),
		       "078-SEC-5", endpoint)


def _require_visibility_editor(endpoint):
	"""D25: HR Manager or System Manager, for the two visibility cards only."""
	if frappe.session.user in ("Guest", ""):
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	if not ({"HR Manager", "System Manager"} & set(frappe.get_roles())):
		from hrms.alvoraa_hr_core.access import refuse

		refuse(_("Only an HR Manager or a System Manager can change who sees these details. "
		         "Ask your HR Manager to make this change."),
		       "078-SEC-5", endpoint)


def _visibility_cards():
	"""The two cards and nothing else: what an HR Manager who is not a System
	Manager is given. No other setting's value leaves in this reply."""
	audience = position_readers()
	return {
		"visibility_only": 1,
		"profile_fields": list(people_fields.allowed(
			PROFILE_KEY, frappe.db.get_default(PROFILE_KEY))),
		"profile_choices": list(people_fields.POSITIONS_PROFILE_FIELDS),
		"audience_count": audience["people"],
		"audience_roles": audience["roles"],
		"manager_sees_fields": list(people_fields.allowed(
			SEES_KEY, frappe.db.get_default(SEES_KEY))),
		"manager_sees_choices": list(people_fields.MANAGER_SEES_FIELDS),
		"manager_sees_people": org_settings.manager_audience()["reports"],
		"visibility_standing": {k: _standing(k) for k in org_settings.VISIBILITY_KEYS},
		"private_fields": list(people_fields.PRIVATE_FIELDS),
		# D26: what the Private documents group needs. HR Manager may tick the Aadhaar and PAN images only.
		"document_types": _chosen_docs(),
		"private_document_types": org_settings.private_document_types(),
		"last_changed": _last_changed(org_settings.VISIBILITY_KEYS + (DOCS_KEY,)),
	}


@frappe.whitelist()
def get_people_settings():
	"""Everything the card draws, in one call. System Manager gets all of it; an
	HR Manager gets the two visibility cards only (D25)."""
	_require_visibility_editor("people_settings.get_people_settings")
	if "System Manager" not in frappe.get_roles():
		return _visibility_cards()

	chosen_docs = _chosen_docs()
	joiner_chosen_docs = _chosen_docs(JOINER_TICKED_DOCS_KEY)
	audience = position_readers()
	joiner_asked, joiner_required = people_fields.asked_and_required(
		JOINER_FIELDS_KEY, JOINER_REQUIRED_KEY)
	_my_asked, my_required = people_fields.asked_and_required(MY_KEY, MY_REQUIRED_KEY)
	# Asked for ONCE and read twice: the labels are what HR reads, the keys are
	# how the card tells "the employer chose 180 days" from "nobody chose
	# anything and `org_settings.get()` handed the browser our own default".
	not_ready = what_the_employer_has_not_set()
	return {
		"profile_fields": list(people_fields.allowed(
			PROFILE_KEY, frappe.db.get_default(PROFILE_KEY))),
		"profile_choices": list(people_fields.POSITIONS_PROFILE_FIELDS),
		"my_profile_fields": list(people_fields.allowed(
			MY_KEY, frappe.db.get_default(MY_KEY))),
		"my_profile_choices": list(people_fields.MY_PROFILE_WRITE_FIELDS),
		"document_types": chosen_docs,
		"sensitive": [d["name"] for d in chosen_docs
		              if not d.get("category") or d.get("category") in SENSITIVE_CATEGORIES],
		# AC-84, and this is the one wording change asked for in exchange for
		# 078-SEC-3 being declined: the amber line names the ACTUAL ROLES that
		# hold Read on Alvoraa Position, not only a count. With one-click tag
		# removal refused, it is the only automatic detection left - a System
		# Manager ticking a sensitive type sees "HR Manager, System Manager",
		# or sees a third role appear the day somebody widens it.
		"audience_count": audience["people"],
		"audience_roles": audience["roles"],
		# Four numbers that are easy to read as one another, so the card words
		# each of them rather than calling any of them "retention" or "expiry".
		"link_days": org_settings.get(LINK_KEY),
		"not_hired_days": org_settings.get(NOT_HIRED_KEY),
		"backstop_days": org_settings.get(BACKSTOP_KEY),
		"warn_days": org_settings.get(WARN_KEY),
		"joiner_form_on": bool(cint(org_settings.get(FORM_ON_KEY))),
		# D27: the third number in the retention sentence HR reads, same raw read the joiner's page uses.
		"employee_document_years": cint(frappe.db.get_default("alvoraa_employee_document_years") or 5) or 5,
		"photo_in_emails": photo_in_emails(),
		# ── slice 079 ──────────────────────────────────────────────────────
		# Both ticked lists for each surface, and `required` is always a SUBSET
		# of `asked`, computed by the one helper both readers use. A name on a
		# required list that is not being asked for is dropped here as well as
		# refused at the setter - which is the half that survives a future UI.
		"joiner_fields": list(joiner_asked),
		"joiner_required_fields": list(joiner_required),
		"my_profile_required_fields": list(my_required),
		# The candidate list is `MY_PROFILE_WRITE_FIELDS` BY IDENTITY, for all
		# three ticks, so a third list cannot appear and drift from the six the
		# code actually allows. The prototype drew sixteen rows - including bank
		# account and IFSC - and the drawing was wrong, not the code: offering
		# those would give an employee self-service write on their own bank
		# details (decision 6b).
		"joiner_choices": list(people_fields.MY_PROFILE_WRITE_FIELDS),
		"joiner_document_types": joiner_chosen_docs,
		"joiner_required_documents": _joiner_required_documents(joiner_chosen_docs),
		"document_days": org_settings.get(DOCUMENT_DAYS_KEY),
		"notice_text": frappe.db.get_default(NOTICE_KEY) or "",
		"hr_contact_phone": frappe.db.get_default(HR_PHONE_KEY) or "",
		"hr_contact_email": frappe.db.get_default(HR_EMAIL_KEY) or "",
		# What HR cannot invite anybody until somebody sets. The same list the
		# refusal names, from the same function, so the card and the refusal
		# can never disagree.
		"joiner_not_ready": [m["what"] for m in not_ready],
		# ALV-304. The same list again, by KEY rather than by label, so the card
		# can print a retention period only where the employer actually chose
		# one. `org_settings.get()` falls back to our own default and the invite
		# gate reads the value raw on purpose - a default we picked is not a
		# decision the employer made - so a card that printed the fallback was
		# contradicting the gate on the same screen. Key names only: no value,
		# and nothing about anybody.
		"joiner_not_ready_keys": [m["key"] for m in not_ready],
		# ── slice 089 ──────────────────────────────────────────────────────
		"manager_sees_fields": list(people_fields.allowed(
			SEES_KEY, frappe.db.get_default(SEES_KEY))),
		"manager_sees_choices": list(people_fields.MANAGER_SEES_FIELDS),
		# The real count the Save button names: active people who have a manager.
		"manager_sees_people": org_settings.manager_audience()["reports"],
		# Slice 100 (Part B): the standing warning on each of the two cards.
		"visibility_standing": {k: _standing(k) for k in org_settings.VISIBILITY_KEYS},
		"private_fields": list(people_fields.PRIVATE_FIELDS),
		# D26: the tenant's own Aadhaar and PAN document types, for the Private documents group.
		"private_document_types": org_settings.private_document_types(),
		"leaver_confirm_role": org_settings.confirm_role(),
		"leaver_confirm_roles": frappe.get_all(
			"Role", filters={"disabled": 0, "name": ("not in", org_settings.BROAD_ROLES)},
			pluck="name", order_by="name asc", limit_page_length=0),
		"leaver_confirm_holders": len(org_settings.eligible_confirmers(
			org_settings.confirm_role())),
		"last_changed": _last_changed(),
	}


def _joiner_required_documents(chosen):
	"""The compulsory document types, cut to the ones ticked for joiners that
	still exist (`chosen` is `_chosen_docs(JOINER_TICKED_DOCS_KEY)`).

	Marking a type compulsory can never ADD a type to the joiner's form, and a
	deleted type is not reported as compulsory when the form never asks for it.
	"""
	wanted = {v.strip() for v in
	          str(frappe.db.get_default(JOINER_DOCS_KEY) or "").split(",")
	          if v.strip()}
	return sorted(wanted & {d["name"] for d in chosen if d["known"]})


@frappe.whitelist()
def get_document_type_choices():
	"""Every document type, for the picker dialog, grouped by its real category.

	Includes whether anybody has actually given one, because a type nobody has
	ever supplied is a different decision from one everybody has.
	"""
	_require_system_manager("people_settings.get_document_type_choices")
	# Slice 189: HR-only types (CV, offer letter, interview notes) are never offered to tick.
	rows = frappe.get_all(DOC_TYPE, filters={"hr_only": 0},
	                      fields=["name", "category", "collect_from",
	                              "mandatory_for_joining", "has_expiry", "description"],
	                      order_by="category asc, name asc", limit_page_length=0)
	given = _how_many_given([r.name for r in rows])
	out = []
	for r in rows:
		out.append({
			"name": r.name,
			"category": r.category or "",
			"collect_from": r.collect_from or "",
			"mandatory": bool(r.mandatory_for_joining),
			"has_expiry": bool(r.has_expiry),
			"description": r.description or "",
			"given": given.get(r.name, 0),
			"sensitive": not r.category or r.category in SENSITIVE_CATEGORIES,   # a blank category is sensitive (PRIV-1)
		})
	return {"types": out, "sensitive_categories": list(SENSITIVE_CATEGORIES)}


def _how_many_given(names):
	"""A COUNT per type, never a person. One statement."""
	if not names:
		return {}
	try:
		rows = frappe.get_all(
			"Employee Document",
			filters={"document_type": ("in", names), "attachment": ("is", "set")},
			fields=["document_type", "count(name) as n"],
			group_by="document_type", limit_page_length=0)
		return {r.document_type: r.n for r in rows}
	except Exception:
		# The doctype is not installed on this site, or has no `attachment`
		# column. A missing count is not a reason to refuse the dialog.
		return {}


def _chosen_docs(key=DOCS_KEY):
	"""The ticked types under `key`, by NAME and with their real category - not a count.

	A name whose type has since been deleted is reported as unknown rather than
	dropped silently, so the card can say so instead of quietly shrinking
	(E17). The endpoint that serves a file refuses it either way.
	"""
	raw = frappe.db.get_default(key) or ""
	wanted = [v.strip() for v in str(raw).split(",") if v.strip()]
	if not wanted:
		return []
	known = {r.name: r.category or "" for r in frappe.get_all(
		DOC_TYPE, filters={"name": ("in", wanted)},
		fields=["name", "category"], limit_page_length=0)}
	return [{"name": n, "category": known.get(n, ""), "known": n in known}
	        for n in wanted]


@frappe.whitelist()
def who_can_open_positions():
	"""The names behind the figure (AC-99, Surbhi's ⚠ DECISION J).

	"7 people" with no way to see who is the exact failure the card exists to
	avoid, so the names are offered. System Manager only, like the card.
	"""
	_require_system_manager("people_settings.who_can_open_positions")
	audience = position_readers()
	if not audience["roles"]:
		return {"roles": [], "people": []}
	users = {r.parent for r in frappe.get_all(
		"Has Role", filters={"role": ("in", audience["roles"]), "parenttype": "User"},
		fields=["parent"], limit_page_length=0)} - {"Administrator", "Guest"}
	rows = frappe.get_all("User", filters={"name": ("in", list(users) or [""]),
	                                       "enabled": 1},
	                      fields=["name", "full_name"], order_by="full_name asc",
	                      limit_page_length=0) if users else []
	return {"roles": audience["roles"],
	        "people": [{"full_name": r.full_name or r.name} for r in rows]}


@frappe.whitelist(methods=["POST"])
def set_people_setting(key=None, value=None, warning_version=None, audience_shown=None):
	"""Save one list. Thin on purpose.

	It checks the key is one of ours and then hands over to the access-granting
	path, which is where the System-Manager rule, the logged refusal and the
	`Version` row live. Nothing about who may change these settings is decided
	twice.
	"""
	if key not in (PROFILE_KEY, DOCS_KEY, MY_KEY, LINK_KEY, EMAIL_PHOTO_KEY,
	               NOT_HIRED_KEY, BACKSTOP_KEY, WARN_KEY, FORM_ON_KEY,
	               JOINER_FIELDS_KEY, JOINER_REQUIRED_KEY, MY_REQUIRED_KEY,
	               JOINER_DOCS_KEY, JOINER_TICKED_DOCS_KEY, DOCUMENT_DAYS_KEY,
	               NOTICE_KEY, HR_PHONE_KEY, HR_EMAIL_KEY, SEES_KEY, CONFIRM_KEY,
	               "alvoraa_employee_document_years", "alvoraa_document_chase_on",
	               "alvoraa_leaver_seat_nightly_on"):
		from hrms.alvoraa_hr_core.access import refuse

		refuse(_("That setting cannot be changed here."), "078-SEC-5",
		       "people_settings.set_people_setting")
	if isinstance(value, (list, tuple)):
		value = ",".join(str(v).strip() for v in value if str(v).strip())
	if key in org_settings.VISIBILITY_KEYS or key == DOCS_KEY:
		_require_visibility_editor("people_settings.set_people_setting")
	if key in (DOCS_KEY, JOINER_TICKED_DOCS_KEY, JOINER_DOCS_KEY) and value:
		# Slice 189 (SEC-10): an HR-only type can never be ticked for managers or for joiners.
		named = [v.strip() for v in str(value).split(",") if v.strip()]
		if named and frappe.db.exists(DOC_TYPE, {"name": ("in", named), "hr_only": 1}):
			frappe.throw(_("A document type marked HR only cannot be shown to managers or asked "
			               "of joiners. Take it out of the list and save again."),
			             frappe.ValidationError)
	# For the nightly seat switch the number 0 means "off", not "nothing sent". Every other
	# setting keeps the older rule, where an empty value of any kind is sent on as blank.
	if key == "alvoraa_leaver_seat_nightly_on" and value == 0:
		value = "0"
	return org_settings.set_cover_setting(key, value or "", warning_version, audience_shown)


def chosen_private(key):
	"""Which private details this setting shows, and the Version row that last
	ADDED one: who, when, and the audience counted that day. None when nothing
	private is shown. The "then" is what the setter itself wrote, never a figure
	a browser sent.

	The Positions card also counts the Aadhaar and PAN images (D26), which live in
	the document-types key: one stored value, so ticking them in either place shows here."""
	shown = sorted(set(people_fields.allowed(key, frappe.db.get_default(key)))
	               & set(people_fields.PRIVATE_FIELDS))
	keys = [key]
	if key == PROFILE_KEY:
		keys.append(DOCS_KEY)
		shown += sorted({d["name"] for d in _chosen_docs()} & set(org_settings.private_document_types()))
	if not shown:
		return None
	by = on = then = None
	for v in frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": ("in", keys)},
	                        fields=["owner", "creation", "data"], order_by="creation desc",
	                        limit=20):
		try:
			data = json.loads(v.data or "{}")
		except ValueError:
			continue
		if data.get("private_added"):
			by = frappe.db.get_value("User", v.owner, "full_name") or v.owner
			on, then = str(v.creation), data.get("audience")
			break
	return {"private": shown, "by": by, "on": on, "then": then}


def _standing(key):
	"""What the card must keep saying while a private detail is shown."""
	st = chosen_private(key)
	if st:
		st["now"] = org_settings.audience_for(key)
	return st


def _last_changed(keys=None):
	"""Who changed any of the four, and when. From the `Version` rows the
	access-granting path writes - which Log Settings does not clear."""
	rows = frappe.get_all(
		"Version",
		filters={"ref_doctype": "DefaultValue",
		         "docname": ("in", list(keys) if keys else [PROFILE_KEY, DOCS_KEY, MY_KEY, LINK_KEY,
		                            EMAIL_PHOTO_KEY, NOT_HIRED_KEY,
		                            BACKSTOP_KEY, WARN_KEY, FORM_ON_KEY,
		                            JOINER_FIELDS_KEY, JOINER_REQUIRED_KEY,
		                            MY_REQUIRED_KEY, JOINER_DOCS_KEY,
		                            JOINER_TICKED_DOCS_KEY, DOCUMENT_DAYS_KEY, NOTICE_KEY,
		                            SEES_KEY, CONFIRM_KEY])},
		fields=["owner", "creation"], order_by="creation desc", limit=1)
	if not rows:
		return {"by": "", "on": ""}
	return {"by": frappe.db.get_value("User", rows[0].owner, "full_name")
	              or rows[0].owner,
	        "on": str(rows[0].creation)}


# ── the one thing a Jinja email template is allowed to ask us ────────────────

def photo_in_emails():
	"""May an employee's photograph go into a company-wide reminder email?

	Counsel, 29 October 2026: the employer must be able to stop photographs
	going out in mail without turning off the photograph feature and without
	turning off the reminders. **Off unless a System Manager has ticked it on**
	(`alvoraa_org_structure.settings`, in the access-granting set, so the change
	leaves a `Version` row).

	Read from two Jinja templates in `templates/emails/`, which is why it is
	registered in `hooks.py`'s `jinja.methods`. It takes no arguments and
	returns a bool, so a template cannot ask it about anybody in particular.

	**Fails CLOSED.** Anything unreadable means no photograph in the mail - the
	cost of a missing face in a birthday email is nobody noticing; the cost of
	the other answer is a face in every colleague's inbox.
	"""
	try:
		return bool(cint(org_settings.get("alvoraa_photo_in_emails")))
	except Exception:
		return False
