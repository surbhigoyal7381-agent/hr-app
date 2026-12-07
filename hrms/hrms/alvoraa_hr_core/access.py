"""The access rules that the portal, goals and org-chart code all need.

Kept in one place so they cannot drift apart:

  refuse_own_decision(employee)  nobody approves or declines their own request
  refuse_own_rating(employee)    nobody rates or closes their own review
  refuse_hr_step_in_line(employee)  nobody above the subject does HR's steps
  permitted_companies(user)      which companies an HR user acts for
  permitted_branches(user)       which branches a store's HR person is limited to
  permitted_employees(user)      which Employee records an HR user may see
  permitted_employee_filters(user)  the same rule as query filters, never {}

It lives in hrms because every one of our apps can import hrms, and hrms must
not import them.

Refusals are written to the "security" log as one JSON line: who, which
endpoint, which document, which rule. Never a field value, a name or a reason.
"""

import json
import logging

import frappe
from frappe import _

HR_ROLES = frozenset({"HR Manager", "HR User"})


def security_logger():
	"""The "security" logger, turned up loud enough to actually write (ALV-391).

	**Every security line this product has ever written has been thrown away.**
	Frappe sets a logger's level once, from `frappe.log_level or
	default_log_level` (`frappe/utils/logger.py`), and that default is ERROR
	unless `DEV_SERVER` is set - which it is not, in any of our images. The
	seven places that write here use `.warning` or `.info`, both below ERROR.
	Measured on live dev, 19 Nov 2026: `logs/security.log` was **0 bytes**.

	So `log_refusal` below, the hub behind every `refuse()` in both apps, has
	never recorded a single refusal. SEC-17 was true in the code and false in
	fact, and the tests never caught it because they patch `log_refusal` and
	assert the CALL, not the line.

	`frappe.logger()` takes no level argument and caches the logger in
	`frappe.loggers`, so the level is set here, after the fact, on this one
	logger. Nothing else is touched: `frappe.log_level` is global and raising it
	would turn up every logger in the process.

	**What this does NOT give you.** The handler rotates at 100 KB with 20
	backups, so roughly 2 MB of history and then the oldest lines are gone for
	good. That is enough to see recent misuse. It is not a record you can answer
	a question about six months later - for that the event needs a row in a
	DocType, the way joiner exports were given one (ALV-353).

	**Never let this get in the way of the line itself.** Raising the level is a
	best effort: 24 existing tests replace `frappe.logger` with a stand-in, whose
	`getEffectiveLevel()` is not a number, so comparing it raises. The first
	version of this helper let that escape into `log_refusal`, which swallows
	exceptions - so the refusal was not logged at all and those tests went red
	on `dev`. The logger is returned whatever happens here.
	"""
	logger = frappe.logger("security")
	try:
		if logger.getEffectiveLevel() > logging.INFO:
			logger.setLevel(logging.INFO)
	except Exception:
		pass
	return logger


def log_refusal(rule, endpoint, doctype=None, name=None, checked_user=None):
	"""One structured line per refusal, so misuse can be found later (SEC-17).

	Document names and user ids only. Logging must never stop the refusal itself.
	`checked_user` is the login whose rights were asked about, when a permission hook
	is asked about a named user; it is logged as `user`, so the key set stays fixed.
	"""
	try:
		security_logger().warning(
			json.dumps(
				{
					"event": "refused",
					"at": str(frappe.utils.now_datetime()),
					"user": checked_user or frappe.session.user,
					"endpoint": endpoint,
					"doctype": doctype,
					"name": name,
					"rule": rule,
				}
			)
		)
	except Exception:
		pass


def refuse(message, rule, endpoint, doctype=None, name=None):
	log_refusal(rule, endpoint, doctype, name)
	frappe.throw(message, frappe.PermissionError)


def is_own_record(employee, user=None):
	"""Is this employee record the caller's own login?"""
	if not employee:
		return False
	user = user or frappe.session.user
	return frappe.db.get_value("Employee", employee, "user_id") == user


def refuse_own_decision(employee, doctype=None, name=None, endpoint=None):
	"""Stop anyone deciding a request that is about themselves (SEC-9).

	No role is exempt. An HR Manager, owner or System Manager who raised a
	request must have someone else approve it.
	"""
	if is_own_record(employee):
		refuse(
			_("You cannot decide your own request. Someone else must approve it."),
			"SEC-9",
			endpoint,
			doctype,
			name,
		)


def refuse_own_rating(employee, doctype=None, name=None, endpoint=None):
	"""Stop anyone rating, calibrating or closing their own review (SEC-10).

	The same check as refuse_own_decision, logged as its own rule. No role is
	exempt: an HR Manager or System Manager whose own review it is must leave
	it to their manager and to another HR person.
	"""
	if is_own_record(employee):
		refuse(
			_("You cannot rate or decide anything in your own review. Your manager and HR do that."),
			"SEC-10",
			endpoint,
			doctype,
			name,
		)


# How far up a reporting line is walked. Real lines are a handful of levels;
# the cap only stops a broken tree from running forever.
MAX_LINE_DEPTH = 50


def subjects_in_my_line(employees, user=None, stand_in=None):
	"""Which of these employees the caller is above: their manager, that
	manager's manager, and so on up (decision 34).

	One walk up `reports_to` for all of them together: one query per level,
	at most MAX_LINE_DEPTH levels, and a loop in the tree ends that person's
	walk. `stand_in` is a function returning the employee who acts as manager
	for someone with no manager of their own
	(alvoraa_goals.permissions.get_hr_manager_employee); it is called at most
	once, and only when such a subject is met. For that subject the stand-in
	counts as in the line.

	Fails closed: a line still going at the depth cap counts as in the line.
	Every Employee record linked to the login counts as the caller.
	"""
	user = user or frappe.session.user
	subjects = {e for e in (employees or []) if e}
	if not subjects or not user or user == "Guest":
		return set()
	mine = set(frappe.get_all("Employee", filters={"user_id": user}, pluck="name"))
	if not mine:
		return set()

	manager_of = {}
	stand_in_emp = []
	at = {s: s for s in subjects}
	seen = {s: {s} for s in subjects}
	found = set()
	for depth in range(MAX_LINE_DEPTH):
		need = sorted({node for node in at.values() if node not in manager_of})
		if need:
			rows = frappe.get_all(
				"Employee", filters={"name": ["in", need]}, fields=["name", "reports_to"]
			)
			manager_of.update({r.name: r.reports_to for r in rows})
			for node in need:
				manager_of.setdefault(node, None)
		moved = {}
		for subject, node in at.items():
			manager = manager_of.get(node)
			if not manager:
				if depth == 0 and stand_in:
					if not stand_in_emp:
						stand_in_emp.append(stand_in())
					if stand_in_emp[0] in mine:
						found.add(subject)
				continue
			if manager in mine:
				found.add(subject)
			elif manager not in seen[subject]:
				seen[subject].add(manager)
				moved[subject] = manager
		at = moved
		if not at:
			break
	else:
		found.update(at)
	return found


def refuse_hr_step_in_line(employee, doctype=None, name=None, endpoint=None, stand_in=None):
	"""Stop anyone in the subject's reporting line doing the HR steps on their
	review, whatever roles they hold (security review M3, decision 34).

	The HR steps are calibration, HR removal of review items, HR's answer to a
	rating question, sending a review back from HR Review, and completing it.
	The manager steps stay with the manager; a different HR person does these.
	"""
	if employee and employee in subjects_in_my_line([employee], stand_in=stand_in):
		company = frappe.db.get_value("Employee", employee, "company") or ""
		refuse(
			_(
				"You are in this person's reporting line, so you cannot do the HR steps on their review. "
				"Ask another HR person in {0} to do this step."
			).format(company),
			"D34",
			endpoint,
			doctype,
			name,
		)


def refuse_own_submit(doc, method=None):
	"""doc_events before_submit: the desk, REST and imports get the same rule.

	Submitting a Leave Application or an Attendance Request is what approves it,
	so a submit by the person the document is about is a self-approval.
	"""
	refuse_own_decision(doc.get("employee"), doc.doctype, doc.name, endpoint=f"{doc.doctype} submit")


def permitted_companies(user=None):
	"""Companies this user may act for as HR. Fails closed.

	- System Manager (treated as CXO for now) and Administrator: every company.
	- HR Manager / HR User: the companies in their User Permissions on Company;
	  with none, the company on their own active Employee record; with neither,
	  nothing.
	- Anyone else: nothing.
	"""
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or "System Manager" in roles:
		return frappe.get_all("Company", pluck="name", order_by="name asc")
	if not HR_ROLES & roles:
		return []

	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	companies = sorted({d.get("doc") for d in get_user_permissions(user).get("Company", []) if d.get("doc")})
	if companies:
		return companies
	own = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "company")
	return [own] if own else []


def permitted_branches(user=None):
	"""The branches a location HR person is limited to, or None for everyone else.

	Read from the user's User Permissions on Branch (the ones that apply to every
	record type, or to Employee). One definition for every screen (slice 030):
	attendance_analytics._linked_branches is a wrapper around this.

	Frappe's User Permissions are not strict on this site, so a record with an
	EMPTY branch passes a Branch permission in a desk list. Every reader of this
	list therefore treats an employee with no branch as outside it - head office
	is not a store's business (DEF-6, 2026-09-16). No role is exempt here; the
	role rules live in permitted_employees.
	"""
	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	branches = sorted({p.get("doc") for p in get_user_permissions(user or frappe.session.user).get("Branch", [])
	                   if p.get("doc") and p.get("applicable_for") in (None, "", "Employee")})
	return branches or None


# The refusal. Frappe reads an EMPTY filter dict as "no conditions", which means
# EVERY record - so a filter-shaped helper that returned {} would fail OPEN,
# the exact opposite of permitted_employees(), which fails closed by returning
# an empty set. This dict matches nothing, in every Frappe query builder, and
# it is never {} (SEC-4, security note N1, AC-73).
NO_EMPLOYEES = {"name": ["in", []]}

# "Everyone", written as a real condition rather than as no condition at all.
# Employee is named, so `name` is never empty; "!=" is the plainest operator
# that is true for every row. Written this way so that NOTHING this helper
# returns can ever be an empty dict.
ALL_EMPLOYEES = {"name": ["!=", ""]}


def permitted_employee_filters(user=None):
	"""permitted_employees(), as Frappe filters instead of a set of names.

	One definition, two shapes: permitted_employees() is built on this, and a
	caller that wants to filter a query in the database - rather than read every
	permitted name into Python first - uses these filters directly (SEC-4).

	It NEVER returns an empty or partial dict. A caller with no HR entitlement
	gets NO_EMPLOYEES, which matches nothing. See NO_EMPLOYEES above for why
	that matters: {} would mean everybody.

	The rules are permitted_employees()' rules, unchanged:

	- System Manager and Administrator: everyone.
	- HR Manager / HR User with no Branch permission: their companies.
	- HR Manager / HR User with one (a store's HR person): their companies,
	  narrowed to those branches. An employee with no branch is outside it.
	- Anyone else - a plain employee, a plain manager, a Vendor User: refused.

	Every status, not only Active. A caller that needs Active people adds
	"status": "Active" itself, so that nobody loses a leaver's history by
	accident.
	"""
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or "System Manager" in roles:
		return dict(ALL_EMPLOYEES)
	companies = permitted_companies(user)
	if not companies:
		return dict(NO_EMPLOYEES)
	filters = {"company": ["in", companies]}
	branches = permitted_branches(user)
	if branches is not None:
		filters["branch"] = ["in", branches]
	return filters


def permitted_employee_filters_many(users):
	"""`permitted_employee_filters` for many users at once, in a fixed number of queries.

	Slice 100: the Positions warning must say how many people the widest reader can open, and there can be
	~100 readers. One call per reader cost ~2 queries each (and ~2 s the first time, while Frappe built each
	user's permission cache). The rules are the SAME ones, restated over bulk reads, and a test pins every
	answer to `permitted_employee_filters(user)`: System Manager sees all; HR Manager / HR User gets their
	Company permissions (with child companies) or, with none, the company of their own Active employee,
	narrowed by Branch permissions; anyone else gets NO_EMPLOYEES. Never an empty dict."""
	users = sorted({u for u in users if u and u not in ("Administrator", "Guest")})
	if not users:
		return {}
	roles = {u: set() for u in users}
	for r in frappe.get_all("Has Role", filters={"parent": ("in", users), "parenttype": "User"},
	                        fields=["parent", "role"], limit_page_length=0):
		roles[r.parent].add(r.role)
	perms = {u: {"Company": set(), "Branch": set()} for u in users}
	keep_children = set()   # (user, company) pairs whose permission does NOT hide the child companies
	for p in frappe.get_all("User Permission", filters={"user": ("in", users), "allow": ("in", ["Company", "Branch"])},
	                        fields=["user", "allow", "for_value", "applicable_for", "hide_descendants"], limit_page_length=0):
		if p.allow == "Company" or p.get("applicable_for") in (None, "", "Employee"):
			perms[p.user][p.allow].add(p.for_value)
		if p.allow == "Company" and not p.hide_descendants:
			keep_children.add((p.user, p.for_value))
	descendants = {c: frappe.db.get_descendants("Company", c)
	               for c in {c for u in users for c in perms[u]["Company"]}}
	own = {}
	for e in frappe.get_all("Employee", filters={"user_id": ("in", users), "status": "Active"},
	                        fields=["user_id", "company"], limit_page_length=0):
		own.setdefault(e.user_id, e.company)
	out = {}
	for u in users:
		if "System Manager" in roles[u]:
			out[u] = dict(ALL_EMPLOYEES)
			continue
		companies = sorted({*perms[u]["Company"], *(d for c in perms[u]["Company"] if (u, c) in keep_children for d in descendants[c])}) \
			if HR_ROLES & roles[u] else []
		if HR_ROLES & roles[u] and not companies and own.get(u):
			companies = [own[u]]
		if not companies:
			out[u] = dict(NO_EMPLOYEES)
			continue
		out[u] = {"company": ["in", companies]}
		if perms[u]["Branch"]:
			out[u]["branch"] = ["in", sorted(perms[u]["Branch"])]
	return out


def employee_in_scope(employee_id, user=None):
	"""Is this one Employee inside the user's HR scope? Fails closed.

	Do NOT write dict(permitted_employee_filters(), name=X): both NO_EMPLOYEES
	and ALL_EMPLOYEES are keyed on `name`, so the caller's own `name` replaces
	the refusal and a user with no companies is let in. Conditions are joined
	as a list here so the two `name` tests are both applied."""
	conditions = [[field, cond[0], cond[1]]
	              for field, cond in permitted_employee_filters(user).items()]
	conditions.append(["name", "=", employee_id])
	return bool(frappe.db.exists("Employee", conditions))


def permitted_employees(user=None):
	"""The Employee records this user may see as HR, as a set of names. Fails closed.

	The companies from permitted_companies, narrowed to the branches from
	permitted_branches when the user holds a Branch User Permission:

	- System Manager (treated as CXO for now) and Administrator: everyone.
	- HR Manager / HR User with no Branch permission: everyone in their companies.
	- HR Manager / HR User with one (a store's HR person): everyone in their
	  companies who is in one of those branches. An employee with no branch is
	  outside it. A store's HR person sees only their store's reviews and
	  calibration; company-wide calibration is for HR with company-wide
	  permission (decision 2, slice 030).
	- Anyone else: nobody.

	Every status, not only Active: a leaver's reviews and KPIs still belong to
	the store that had them. One query; the caller filters with
	["employee", "in", sorted(names) or [""]].
	"""
	return set(frappe.get_all("Employee", filters=permitted_employee_filters(user), pluck="name"))


def notice_audience_conditions(user):
	"""Whom a Notice Sender may reach (slice 076, SEC-2, SEC-3, SEC-4), as a LIST
	of Employee conditions. Fails closed. Every status: the caller adds Active.

	`user` has no default on purpose. The scheduled send runs as Administrator,
	who would reach everybody, so the caller must always name the sender.

	A list, not a dict, so a caller that adds ["name", "in", ids] can never
	replace the "nobody" condition (the dict(..., name=X) trap, slice 063).

	- Administrator or System Manager: everyone (documented, AC-13).
	- HR Manager / HR User: permitted_employee_filters(user), unchanged.
	- Anyone else (a director given Notice Sender, Q3=B): only the companies in
	  their Company User Permissions, narrowed by Branch permissions. No fallback
	  to their own company; with no Company permission, nobody.
	"""
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or "System Manager" in roles:
		return [["name", "!=", ""]]
	if HR_ROLES & roles:
		return [[field, cond[0], cond[1]] for field, cond in permitted_employee_filters(user).items()]

	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	companies = sorted({d.get("doc") for d in get_user_permissions(user).get("Company", []) if d.get("doc")})
	if not companies:
		return [["name", "in", []]]
	conditions = [["company", "in", companies]]
	branches = permitted_branches(user)
	if branches is not None:
		conditions.append(["branch", "in", branches])
	return conditions
