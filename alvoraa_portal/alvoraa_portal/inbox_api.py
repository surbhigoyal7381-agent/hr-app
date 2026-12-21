"""Slice 034 Wave 1, extended by slice 042 Wave 2: one honest number, and the
list it links to.

Wave 1 built this file with the **counts only** and said in this docstring that
Wave 2 would extend it rather than replace it. Wave 2 has, and the extension is
one idea:

    **A part has one filter expression and two uses of it.**

        part.count()          -> int        the same filters, counted
        part.rows(limit=n)    -> [rows]     the same filters, ordered, limited

`get_nav_counts` (the bell, the menu entry, the bottom-bar button) and
`get_inbox` (the screen) both call `parts()`. Neither writes a filter of its
own. The day somebody writes a second filter "just for the badge" is the day the
number stops matching the list, so there is nowhere to put one.

Four rules govern this module, each with a test that fails if it is broken.

**A count must equal the list it links to (034 AC-51, 042 AC-8).** Not "about
equal". Where a screen is capped the count is not - it is the true total, and
the screen says "Showing the first 50 of 60" rather than quietly showing fewer.
No part ever shows "50+", because a "50+" cannot be added into one honest total.

**Every part declares its scope as data, and no filter helper returns `{}`
(042 SEC-3, SEC-4, AC-8).** A `Part` built without a non-empty `scope` string
raises at import, so a part added later with no scope is a test failure rather
than a runtime default meaning "everybody". And in Frappe an empty filter dict
means **every record**, so a caller entitled to nobody gets `no_rows()` -
filters that match nothing - never "no condition". The assertion is on the
**return value**, not on the rows: an unscoped query that happened to return
nothing looks identical from the outside, and that is the fail-open shape.

**Nobody gets an error instead of a count (034 AC-63, 042 AC-37).** A platform
operator with no Employee record, and a leaver whose login still works, get
every part at zero and a total of zero - and the scoped queries **do not run at
all**. The refusal is an explicit early return, not a filter that happened to be
skipped.

**No `ignore_permissions`, and no module-level state that changes at run time**
(SEC-6 / AC-71, SEC-15 / AC-70). Every constant here is a tuple. One worker
serves several sites.

Guest is refused, and the refusal is the decorator plus an explicit line, the
same belt-and-braces as `frame_api.get_frame` (SEC-2). Every function here is
live on production from the release that carries it, whatever page calls it, so
the Guest, wrong-persona and scope tests ship in the same commit.

## What Wave 2 deliberately did NOT build

**D-2 - who may decide an attendance correction, and from when.** The approved
design says the manager decides and HR steps in after two working days. The code
sends every correction to whoever holds the **submit permission** on Attendance
Request (`attendance_correction._may_review`) - a permission, not a role. That
is a permission change wearing a routing change's clothes, and it is with the
product owner. **The fail-closed default is built here: no new decider.** The
corrections part reads `review_queue_filters` exactly as Wave 1 left it. There
is no two-working-day rule and no "visible but not actionable" state, because
the code has no such state and inventing one quietly would be the worst of the
three options.
"""

import frappe
from frappe import _
from frappe.utils import cstr, flt, get_build_version, today

# The parts, in the order the Inbox page lists them. Wave 1's section 5 table,
# and the routes are its section 4's. A tuple of tuples: nothing here is
# appended to at run time (SEC-15).
#
# `my_requests` is the one route that is not a single screen - Wave 2's Inbox
# shows all three kinds (leave, attendance fixes and shift changes) in one tab,
# so the route is the Inbox's own "my requests" tab.
PARTS = (
	("leave_approvals", "#team"),
	# Slice 076 Part C: decided from Home's sheet; the route is this page's own.
	("expense_approvals", "#pay"),
	("goal_updates", "#growth"),
	("attendance_fixes", "#time/fix"),
	("shift_requests", "#time/shift"),
	# Slice 188: waive-off requests waiting for an approver. Counted only for a holder of the approver role.
	("waiver_requests", "#approvals"),
	("policies", "#company/policies"),
	# Slice 100: documents this person still has to send. Counts 0, with no
	# query, until a System Manager switches the daily chase on. They are sent
	# from My profile on the main portal, which has no hash route in this frame.
	("documents", "/hrms-employee#my-profile"),
	("my_requests", "#time"),
	# Slice 175 (Option A): HR's two loan reminders. Last, so the person's own requests keep their place.
	("loan_reminders", "/app/employee-advance"),
	# Goal check-ins: notes waiting for this manager's reply. One COUNT, the same for 20 reports or 1,000.
	("checkin_replies", "#team"),
	# Slice 189: new joiners. Counts what the caller must act on (their Joined rows, HR's and payroll's tasks);
	# "Joining soon", the Leadership line and the welcome card are drawn but not counted.
	("joiners", "#home"),
)

# Which parts add up to "approvals waiting". The total is
# approvals + policies + my own open requests (Wave 1 AC-20, Wave 2 section 6.2),
# so the three groups are named rather than left as an arithmetic accident.
APPROVAL_PARTS = ("leave_approvals", "expense_approvals", "goal_updates", "attendance_fixes",
                  "shift_requests", "waiver_requests")

# The attendance corrections screen reads at most this many rows
# (`attendance_correction.to_review`'s default). The COUNT is not capped, so the
# bell can say 60 while the screen shows 50 and says so (Wave 1 section 5, N3).
CORRECTIONS_CAP = 50

# Every list in the Inbox is capped at the same number, for the same reason
# (Wave 2 section 6.1 rule 2, section 13).
LIST_CAP = 50

# Slice 076: every part carries `waiting_since`, the date the request was made
# (the policy's effective date), so Home can list the oldest first across kinds.
# A date only: no person, no reason.
#
# The keys a row may carry, per part. Enforced on the way out of `rows()`, the
# same discipline as `frame_api.FRAME_KEYS`: a field cannot reach a browser by
# accident, and adding one is a deliberate act somebody reviews.
#
# What is NOT here matters more than what is. No absence reason, anywhere. No
# decision note belonging to somebody else. No document id in any count.
# A tuple of tuples, not a dict: one worker serves several sites, and SEC-15
# forbids any module-level mutable here. `row_keys()` below is the lookup.
ROW_KEYS = (
	# The named approver is deciding this document, so they see whose it is and
	# what kind of leave it is - it is on the page they would open anyway. The
	# CONTEXT LINE is the thing that carries no colleague name and no leave
	# type (042 AC-28), and it is built in `_leave_contexts`, not here.
	("leave_approvals", ("name", "employee_name", "from_date", "to_date",
	                     "leave_type", "total_days", "context", "action", "waiting_since",
	                     # Slice 063, only on rows at a company whose pay rule
	                     # set is on: the half-day flag, the "N of 5" figure
	                     # for Leave Without Pay, the special-day line and the
	                     # name at the top of the chain that will be told.
	                     "half_day", "lwp_in_play", "lwp_limit", "special_day",
	                     "chain_top",
	                     # Slice 099 (PRIV-3): the approver's own balance of that
	                     # type after this leave. Worked out, and present, ONLY
	                     # when the caller asks for `rows_per_part` (the Approvals
	                     # page); Home and Notifications never carry it.
	                     "balance_after")),
	# Slice 076 Part C (SEC-16): the named approver sees what they are deciding -
	# whose claim, the type, the day, the amount and the note. No bank, no
	# account, no advance.
	# Slice 081: `has_bill` is a BOOLEAN - whether a bill is attached at all.
	# Never a file name and never a url: the row says "Bill attached" or "No
	# bill attached" in words, and the file itself only ever arrives through
	# `expense_evidence.open_evidence`, one per tap (AQ5, AC-36, AC-45).
	("expense_approvals", ("name", "employee_name", "expense_type", "expense_date",
	                       "amount", "note", "waiting_since", "has_bill", "action")),
	# No colleague name for a goal or KPI update? There is one, and there has to
	# be: an approver cannot approve "somebody's" progress. What is absent is the
	# number's provenance and any note about the person.
	# `document` is the Individual Goal or KPI the update belongs to, so Home can
	# open it (slice 076, SEC-19). It is only ever read through the same scope
	# subquery as the row itself, so it names nothing outside the caller's scope.
	# Slice 178: a reading under a measure in a By KRA cycle also carries `before_pct` and `after_pct` (the
	# objective's own figure before and after approving it), and the two names that say which objective and
	# measure. Never the area figure, never the goal score (AC-62).
	("goal_updates", ("name", "kind", "employee_name", "subject", "logged_on",
	                  "value", "action", "waiting_since", "document",
	                  "before_pct", "after_pct", "objective", "measure", "why")),
	# `can_decide`: whether the caller may decide it TODAY
	# (`attendance_correction.not_yours_yet`). Only those rows are listed and
	# counted, so it is always true; the buttons still follow it.
	# Slice 081 deliberately did NOT add `has_evidence` here. This part builds
	# its own row dict and never goes through `attendance_correction._shape`, so
	# the key would have been declared and never set - dead configuration. The
	# HR surface the design asked for is the day-fix CARD (`acReviewQueue`),
	# which calls `to_review` directly and is not cut to this list. The Inbox's
	# own day-fix row is a different screen and is not in the slice.
	# Slice 087: `punch_fix` is a flag and nothing more (no time, no note, no punch
	# name). A punch fix is decided on the review card, so the row draws Review.
	("attendance_fixes", ("name", "employee_name", "from_date", "to_date",
	                      "reason", "context", "action", "can_decide", "punch_fix", "waiting_since")),
	# Slice 099 (PRIV-5): `past_start` is a boolean the server works out, so the
	# browser never compares dates. A request that started in the past is listed
	# and cannot be decided here.
	("shift_requests", ("name", "employee_name", "from_date", "to_date",
	                    "shift_type", "action", "waiting_since", "past_start")),
	# Slice 188: whose day, the day, what was charged and the last day to decide. Never the reason, never a file.
	("waiver_requests", ("name", "employee_name", "attendance_date", "charge", "cutoff_date", "action", "waiting_since",
	                    "can_decide", "why")),
	# A policy is a document, not a person. No employee field at all.
	("policies", ("name", "title", "version", "action", "waiting_since")),
	# My own requests are mine, so the state sentence and the reason I was given
	# are mine to read. No approver's name beyond the one the state sentence
	# already says, and never anybody else's row (042 AC-20).
	#
	# `title` is a TRANSLATED WORD, added by the 042 review (F2). These rows
	# carry no `employee_name` - they are the caller's own - so the screen used
	# to fall back to `kind` and head an employee's own rows with the raw
	# internal keys `attendance_fix` and `shift_request`, untranslated.
	# A document type to send. The TYPE only: no number, no file, no date of birth.
	("documents", ("name", "title", "action", "waiting_since")),
	("my_requests", ("name", "kind", "title", "from_date", "to_date", "state",
	                 "says", "note", "can_withdraw", "action", "waiting_since")),
	# Slice 175: the sentence names the borrower and the amount. That is what an HR Manager of the company already
	# reads on the request form. `route` is the Desk form of that one request; the browser only follows a route
	# that starts with /app/employee-advance/.
	("loan_reminders", ("name", "title", "action", "route", "waiting_since")),
	# Goal check-ins: one summary row ("From 4 people. The oldest has waited 15 days."). No name, no note.
	("checkin_replies", ("name", "title", "action", "waiting_since")),
	# Slice 189: the union of what each kind of row carries (joiner_joined). Names, jobs and dates; never a
	# mobile number, an address, a document or a file name.
	("joiners", ("kind", "name", "full_name", "company", "designation", "branch", "agreed_joining_date", "days",
	             "waiting_since", "form_sent", "not_here_on", "joined_on", "slip_warning", "types", "can_retry",
	             "copied_n", "by", "when", "reason", "count", "branches", "people", "help_by", "phone", "email")),
)


def row_keys(key):
	"""The keys a row of this part may carry. Raises for an unknown part, so a
	new part cannot quietly ship with no key list at all."""
	for name, fields in ROW_KEYS:
		if name == key:
			return fields
	raise PartDefinitionError("no row key list for part %r" % (key,))


class PartDefinitionError(frappe.ValidationError):
	"""A part was built without a scope, or with an empty filter dict.

	Raised when the part is constructed, not when it is read, so a mistake is a
	failure in every test that touches `parts()` rather than a silent "everybody"
	on one tenant at month end.
	"""


def no_rows():
	"""Filters that match nothing (SEC-4).

	`{}` in Frappe means **every record**. A caller entitled to nobody must get
	a filter that matches nothing, and it must be visible in the return value -
	the test asserts on what this returns, not on how many rows came back.
	"""
	return {"name": ["in", []]}


def _has_doctype(name):
	"""Is this doctype on the site, asked once per site per release?

	Three parts of this call are guarded by "does this doctype exist" - KPI,
	Shift Request and Policy Document - because a bench without the goals app
	or the policy library must not throw. Asked directly that is three database
	queries on a call whose whole job is to be cheap, and the answer changes
	only at a migration, which clears this cache.

	The build version is in the key (review finding F8, 2026-09-24). A migration
	clears the cache and so does a deploy, so the normal path was already safe -
	but the path that skips both is one this project uses: copying a file onto a
	running container changes nothing for up to a day. With the version in the
	key, a new build cannot read the last build's answer. If the goals app is
	installed on a live tenant and nothing clears the cache, the Inbox would
	otherwise count KPI approvals as zero until tomorrow.
	"""
	key = "inbox_api:doctype:%s:%s" % (get_build_version(), name)
	seen = frappe.cache().get_value(key)
	if seen is None:
		seen = 1 if frappe.db.exists("DocType", name) else 0
		frappe.cache().set_value(key, seen, expires_in_sec=24 * 60 * 60)
	return bool(seen)


def _may_read(*doctypes):
	"""Is this part available to THIS caller: installed, and readable by them?

	`_has_doctype` answers for the site. This answers for the person, and both
	have to be true before a part runs a query. The difference cost DTC a dead
	Inbox on 29 Oct (ALV-250): Policy Document was installed, so the policies
	part ran, and `frappe.get_list` raised PermissionError because that
	tenant's own role rows had dropped Employee's read. One part throwing took
	the whole panel down with it, and the badge counts too, because `parts()`
	builds every part before anything is returned.

	This belongs in `available` and nowhere else: `Part.available` already
	means "this caller does not have this part at all", and already covers no
	Employee record, no review permission, and a doctype that is not installed.
	"May not read it" is the same kind of answer, so an unavailable part goes
	on counting 0 and listing nothing without running a query.

	Deliberately not cached, unlike `_has_doctype`. That one may be cached per
	site because its answer changes only at a migration. This one changes per
	user, and the moment somebody edits a role row - which is exactly the case
	being fixed, so a cache here would re-create the bug with a delay on it.

	**Name a parent doctype here, never a child table.** Frappe answers a
	permission question about a child table from its PARENT, and refuses
	outright when it is not told which parent, so `has_permission` on one
	returns False for everybody but the Administrator. ALV-250 passed
	"Expense Claim Detail" and took expense approvals off the Inbox for every
	user (ALV-256). A child table is read through its parent anyway, so the
	parent's own permission is the whole answer.
	"""
	return all(_has_doctype(d) and frappe.has_permission(d, "read")
	           for d in doctypes)


def _my_employee(user):
	"""The caller's own ACTIVE Employee record id, or None.

	The same "who am I" question `frame_api._me` asks, and the same answer, so
	the bell and the menu cannot describe two different people. None is a real
	answer here, not a failure: a platform operator never had an Employee
	record, and a leaver's is no longer Active (SEC-14). A rehire with two rows,
	one Left and one Active, gets the Active one - one helper, one answer
	(042 AC-47).
	"""
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")


# ── The part ─────────────────────────────────────────────────────────────────


class Part:
	"""One row of the Inbox: one filter expression, counted and listed.

	`count_fn` and `rows_fn` are both handed `self.filters`. They cannot be
	handed anything else, which is the whole mechanism: there is no seam where a
	second filter could be written for the badge.

	`available` is False for a part this caller does not have at all - no
	Employee record, no review permission, the doctype is not installed. An
	unavailable part counts 0 and lists nothing **without running a query**
	(042 AC-37). That is an explicit early return, not a filter that matched
	nothing.
	"""

	__slots__ = ("key", "route", "scope", "cap", "filters", "_count_fn", "_rows_fn",
	             "available", "label_one", "label_many")

	def __init__(self, key, route, scope, filters, count_fn, rows_fn,
	             cap=LIST_CAP, available=True, label_one="", label_many=""):
		if not isinstance(scope, str) or not scope.strip():
			raise PartDefinitionError(
				"Part %r was built with no scope declaration. Every part says, as "
				"data and not as a comment, whose records it may read." % (key,))
		if isinstance(filters, dict) and not filters:
			raise PartDefinitionError(
				"Part %r was built with an empty filter dict. In Frappe that means "
				"every record. Use no_rows() to match nothing." % (key,))
		self.key = key
		self.route = route
		self.scope = scope
		self.cap = cap
		self.filters = filters
		self._count_fn = count_fn
		self._rows_fn = rows_fn
		self.available = bool(available)
		self.label_one = label_one
		self.label_many = label_many

	def count(self):
		"""The true total. Never capped - see the module docstring."""
		if not self.available:
			return 0
		return int(self._count_fn(self.filters) or 0)

	def rows(self, limit=LIST_CAP, balances=False):
		"""The same filters, ordered, and cut to `limit`. `None` means all of them.

		The returned rows are cut to `row_keys(self.key)` here rather than in
		each `rows_fn`, so the key list is one list in one place.

		`balances` (slice 099): work out `balance_after` on leave rows. Off for
		every caller but the Approvals page, so Home and Notifications cost what
		they always did and their rows do not carry the key at all.
		"""
		if not self.available:
			return []
		raw = self._rows_fn(self.filters, limit)
		if balances and self.key == "leave_approvals":
			_add_balance_after(raw)
		allowed = [k for k in row_keys(self.key) if balances or k != "balance_after"]
		out = []
		for row in raw:
			out.append({k: row.get(k) for k in allowed})
		return out

	def label(self, n):
		"""The row's wording, as a whole phrase with a placeholder (042 AC-26).

		Never a sentence built by joining fragments: Hindi and Punjabi put the
		number and the noun in a different order.
		"""
		return (self.label_one if n == 1 else self.label_many).format(n=n)


# ── The six parts ────────────────────────────────────────────────────────────
#
# Each builder returns ONE Part. Each is handed the same context, computed once
# per call, so `parts()` asks "who am I" once rather than six times.


class _Who:
	"""Who is asking, worked out once. Not module state - one per call.

	There is deliberately no `is_hr` here. "HR" means two different things in
	this codebase - `goals_api._is_hr` reads the goals app's role set, and the
	corrections queue reads `permitted_companies()` - and a single flag would
	quietly pick one of them for both. Each part asks the question its own
	source asks, through that source's own helper.
	"""

	__slots__ = ("user", "employee")

	def __init__(self, user):
		self.user = user
		self.employee = _my_employee(user)


def _count_rows(doctype):
	"""A counter that asks the database, under the caller's own permissions.

	`get_list`, not `get_all`: a tenant that has scoped a doctype by department
	gets that scoping in the count as well as on the screen. `pluck` with no
	page length is a single query returning one column.
	"""

	def counter(filters):
		return len(frappe.get_list(doctype, filters=filters, pluck="name",
		                           limit_page_length=0))

	return counter


def _add_balance_after(rows):
	"""Slice 099 (US-4): the approver's view of "what is left after this leave".

	Frappe HR's own figure (`get_leave_balance_on`, as the named approver, with
	every leave already approved in the allocation period counted) minus this
	application's days. Never stored, never in the counts.

	One lookup per distinct (employee, type, start date), so the cost is bounded
	by the rows being drawn, not by the company. Leave without pay and a type the
	person has no allocation of get `None`: the page then says nothing, not "0".
	It FAILS SOFT: if Frappe refuses this caller (`validate_leave_access`) or
	anything else goes wrong, that row gets `None`, one Error Log entry names the
	leave id and nothing else, and every other row still loads.
	"""
	from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

	from alvoraa_portal.leave_rules import is_lwp

	seen = {}
	no_pay = {}
	for r in rows:
		key = (r.get("employee"), r.get("leave_type"), r.get("from_date"))
		if key not in seen:
			leave_type = key[1]
			if leave_type not in no_pay:
				no_pay[leave_type] = is_lwp(leave_type)
			if no_pay[leave_type]:
				seen[key] = None
			else:
				try:
					raw = flt(get_leave_balance_on(
						key[0], leave_type, key[2],
						consider_all_leaves_in_the_allocation_period=True))
					if not raw and not frappe.db.exists("Leave Allocation", {
							"employee": key[0], "leave_type": leave_type, "docstatus": 1,
							"from_date": ["<=", key[2]], "to_date": [">=", key[2]]}):
						raw = None
					seen[key] = raw
				except frappe.PermissionError:
					# Frappe's own "you may not see this balance" is expected for some rows
					# (validate_leave_access): no figure, no Error Log entry, no message shown.
					frappe.clear_messages()
					seen[key] = None
				except Exception:
					seen[key] = None
					frappe.log_error(title="inbox: balance after failed", message=r.get("name"))
		raw = seen[key]
		r["balance_after"] = None if raw is None else flt(raw - flt(r.get("total_days")), 2)


def _leave_contexts(rows):
	"""How many OTHER people in the same team are away on those days - numbers.

	042 AC-28. The payload carries no colleague name and no leave type: an
	approver deciding Tuesday off needs to know two other people are already
	away, and nothing whatever about who they are or why.

	**One query for the whole page, not one per row.** The first version asked
	the database once per drawn row, which is fifty queries at the list cap and
	breaks AC-15's budget of twenty-five for the whole call. This reads every
	overlapping leave in the departments on the page, once, and counts in Python
	- and the count it produces is identical, because the filter is the same.

	Returns {leave application name: sentence or None}.
	"""
	from frappe.utils import getdate

	wanted = [r for r in rows if r.get("department") and r.get("from_date")
	          and r.get("to_date")]
	if not wanted:
		return {}
	departments = sorted({r["department"] for r in wanted})
	start = min(getdate(r["from_date"]) for r in wanted)
	end = max(getdate(r["to_date"]) for r in wanted)
	others = frappe.get_all(
		"Leave Application",
		filters={
			"department": ["in", departments],
			"status": ["in", ["Open", "Approved"]],
			"docstatus": ["<", 2],
			"from_date": ["<=", end],
			"to_date": [">=", start],
		},
		# `employee` is read to exclude the row's own subject and to count
		# PEOPLE rather than applications; it never leaves this function, and
		# no name and no leave type is read at all.
		fields=["name", "employee", "department", "from_date", "to_date"],
		limit_page_length=0)
	# `get_all` rather than `get_list`, and deliberately. What the approver
	# receives is an AGGREGATE they are entitled to - "2 other people are away
	# on those days" - and under `get_list` a plain employee who happens to be a
	# named approver would read 0 because they may not see a colleague's leave
	# row. A wrong number is worse than no number, and the number is the only
	# thing that leaves this function.

	out = {}
	for row in wanted:
		row_from = getdate(row["from_date"])
		row_to = getdate(row["to_date"])
		people = {
			other.employee for other in others
			if other.department == row["department"]
			and other.employee != row["employee"]
			and getdate(other.from_date) <= row_to
			and getdate(other.to_date) >= row_from
		}
		out[row["name"]] = (
			_("{n} other people in this team are away on those days").format(
				n=len(people))
			if people else None)
	return out


def _dtc_companies():
	"""Companies whose pay rule set is switched on (slice 063, SEC-15)."""
	return frappe.get_all("Alvoraa Payroll Rule Set", filters={"enabled": 1}, pluck="company")


def _with_hr_lwp(who, filters):
	"""Slice 063 (SEC-3 rev. 3). Where a company's pay rule set is on, Leave
	Without Pay is decided by HR in scope, not by a named approver. So:

	- the named-approver rows lose that company's Leave Without Pay, and
	- an HR Manager or HR User gains it for the people inside their companies
	  AND branches, never their own.

	The scope stays in the database: company and branch conditions on the
	query, never a list of employee ids (nfr section 2). Every other tenant -
	no rule set switched on - gets the filter exactly as before.
	"""
	dtc = _dtc_companies()
	if not dtc:
		return filters
	lwp = frappe.get_all("Leave Type", filters={"is_lwp": 1}, pluck="name") or [""]
	named = [["leave_approver", "=", who.user], "and", ["status", "=", "Open"], "and",
	         ["docstatus", "=", 0], "and", ["employee", "!=", who.employee], "and",
	         [["leave_type", "not in", lwp], "or", ["company", "not in", dtc]]]
	hr = hr_lwp_filters(who.user, who.employee, dtc, lwp)
	return [named, "or", hr] if hr else named


def hr_lwp_filters(user, employee, dtc=None, lwp=None):
	"""Open Leave Without Pay this HR caller decides (slice 063, SEC-3): at a
	company whose pay rule set is on, inside their companies AND branches, never
	their own. None for anyone who decides none. The Team page's pending list
	asks the same question through this one function."""
	if not ({"HR Manager", "HR User"} & set(frappe.get_roles(user))):
		return None
	from hrms.alvoraa_hr_core.access import permitted_branches, permitted_companies

	dtc = _dtc_companies() if dtc is None else dtc
	companies = [c for c in permitted_companies(user) if c in dtc]
	if not companies:
		return None
	lwp = lwp or frappe.get_all("Leave Type", filters={"is_lwp": 1}, pluck="name") or [""]
	hr = [["leave_type", "in", lwp], "and", ["company", "in", companies], "and",
	      ["status", "=", "Open"], "and", ["docstatus", "=", 0], "and",
	      ["employee", "!=", employee or ""]]
	branches = permitted_branches(user)
	if branches is not None:
		hr += ["and", ["employee.branch", "in", branches]]
	return hr


def _dtc_row_facts(r):
	"""The extra lines on a leave row at a company whose pay rule set is on."""
	from alvoraa_portal import leave_rules

	rs = leave_rules.rule_set_for(r.company)
	if not rs:
		return {}
	chain = leave_rules.chain_of(r.employee)
	out = {"half_day": int(r.half_day or 0),
	       "chain_top": chain[-1].employee_name if chain else None,
	       "special_day": leave_rules._special_day(rs, r.from_date, r.to_date)}
	if leave_rules.is_lwp(r.leave_type):
		out["lwp_in_play"] = leave_rules.lwp_in_play(r.employee, r.from_date)
		out["lwp_limit"] = leave_rules.LWP_MONTH_LIMIT
	return out


def _part_leave_approvals(who):
	"""Leave applications waiting on this person as the named approver.

	Anybody can be named a leave approver, so there is no role test here and
	there should not be one.

	`employee != my own` is the rule that keeps 042 AC-9 true: a person who is
	their own leave approver is counted **once**, under "my requests", never
	here. Without it one open application would add two to one total.
	"""
	filters = no_rows()
	if who.employee:
		filters = {
			"leave_approver": who.user,
			"status": "Open",
			"docstatus": 0,
			"employee": ["!=", who.employee],
		}
		filters = _with_hr_lwp(who, filters)

	def rows_fn(filters, limit):
		rows = frappe.get_list(
			"Leave Application", filters=filters,
			fields=["name", "employee", "employee_name", "department", "leave_type",
			        "from_date", "to_date", "total_leave_days", "company", "half_day",
			        "creation"],
			order_by="from_date asc", limit_page_length=limit or 0)
		# One query for every context line on the page, not one per row.
		contexts = _leave_contexts(rows)
		# Slice 063: asked once for the page. Rows at other companies cost
		# nothing extra; a row at a company whose pay rule set is on carries a
		# few reads of its own (its chain, its month's leave without pay).
		dtc = set(_dtc_companies()) if rows else set()
		out = []
		for r in rows:
			row = {
				"name": r.name,
				# Read only to work out `balance_after`; not in ROW_KEYS, so cut.
				"employee": r.employee,
				"employee_name": r.employee_name,
				"from_date": str(r.from_date) if r.from_date else None,
				"to_date": str(r.to_date) if r.to_date else None,
				"leave_type": r.leave_type,
				"total_days": r.total_leave_days,
				"context": contexts.get(r.name),
				"action": "leave",
				"waiting_since": str(r.creation) if r.creation else None,
			}
			if r.company in dtc:
				row.update(_dtc_row_facts(r))
			out.append(row)
		return out

	return Part(
		"leave_approvals", "#team",
		scope="leave applications where this caller is the named leave_approver, "
		      "minus their own; and, at a company whose pay rule set is on, Leave "
		      "Without Pay of people inside this HR caller's companies and "
		      "branches, minus their own (slice 063, SEC-3)",
		filters=filters,
		count_fn=_count_rows("Leave Application"),
		rows_fn=rows_fn,
		available=bool(who.employee) and _may_read("Leave Application"),
		label_one=_("{n} leave request to approve"),
		label_many=_("{n} leave requests to approve"),
	)


def _part_expense_approvals(who):
	"""Expense claims waiting on this person as the named expense approver
	(slice 076 Part C, SEC-16). Draft and undecided only, never their own.

	`get_list`: the approver reads the claim through Frappe HR's own share or
	the Expense Approver role, and nobody else's claim comes back.
	"""
	filters = no_rows()
	if who.employee:
		filters = {
			"expense_approver": who.user,
			"docstatus": 0,
			"approval_status": "Draft",
			"employee": ["!=", who.employee],
		}

	def rows_fn(filters, limit):
		rows = frappe.get_list(
			"Expense Claim", filters=filters,
			fields=["name", "employee_name", "total_claimed_amount", "creation"],
			order_by="creation asc", limit_page_length=limit or 0)
		# One read of the lines of every claim on the page, not one per row. A
		# portal claim has one line; a desk claim shows its first.
		first = {}
		# Slice 081: which of these claims carry a bill. **One query for the
		# whole page**, the same shape and the same ordering rule as the line
		# read above: `get_all` checks no permissions, and that is safe only
		# because `get_list` has already filtered the parents. The count must be
		# the same for 200 rows as for 20.
		with_bill = set()
		if rows:
			names = [r.name for r in rows]
			for d in frappe.get_all(
				"Expense Claim Detail",
				filters={"parent": ["in", names], "parenttype": "Expense Claim"},
				fields=["parent", "expense_type", "expense_date", "description"],
				order_by="idx asc"):
				first.setdefault(d.parent, d)
			from alvoraa_portal import expense_evidence
			with_bill = expense_evidence.has_evidence("Expense Claim", names)
		out = []
		for r in rows:
			d = first.get(r.name) or {}
			out.append({
				"name": r.name,
				"employee_name": r.employee_name,
				"expense_type": d.get("expense_type"),
				"expense_date": str(d["expense_date"]) if d.get("expense_date") else None,
				"amount": r.total_claimed_amount,
				"note": d.get("description") or None,
				"waiting_since": str(r.creation) if r.creation else None,
				# A BOOLEAN, never a url. The row says "Bill attached" or "No
				# bill attached" in words; the file itself only ever arrives
				# through `open_evidence`, one per tap (AQ5, AC-36, AC-45).
				"has_bill": r.name in with_bill,
				"action": "expense",
			})
		return out

	return Part(
		"expense_approvals", "#pay",
		scope="expense claims where this caller is the named expense_approver, Draft "
		      "and undecided, minus their own",
		filters=filters,
		count_fn=_count_rows("Expense Claim"),
		rows_fn=rows_fn,
		# The parent only. The claim lines are read with `frappe.get_all`,
		# which checks no permissions and so can never raise - and asking
		# about a child table on its own always answers False (ALV-256).
		available=bool(who.employee) and _may_read("Expense Claim"),
		label_one=_("{n} expense claim to approve"),
		label_many=_("{n} expense claims to approve"),
	)


def _part_goal_updates(who):
	"""KPI and goal progress updates this caller may approve.

	The filter expression here is the **employee scope** -
	`goals_api._pending_approvals_scope`, which is the definition of who a
	manager or an HR person may approve for. It is called, never copied: a
	future change to that rule has one place to land.

	Both the count and the rows walk that one list, set-based. Neither calls
	`goals_api.get_pending_approvals`, which walks one employee at a time and
	took 16.4 seconds for an HR caller (042 AC-16).
	"""
	scope = None
	available = bool(who.employee) and _may_read("KPI", "Employee")
	if available:
		# `_is_hr` is imported rather than re-derived: it is the definition
		# `get_pending_approvals_count` uses, and the scope helper is built for
		# that definition. Asking the question a second way is how two screens
		# come to disagree about who HR is.
		from alvoraa_portal.goals_api import _is_hr, _pending_approvals_scope_query

		# **A subquery, not a list of names** (044 R4). This used to read every
		# permitted employee id into Python - 981 of them on the measured
		# fixture, uncapped - and ship them back inside each `IN (...)`. The
		# scope now stays in the database, so the statement is the same size
		# whatever the tenant's headcount.
		scope = _pending_approvals_scope_query(who.employee, _is_hr(who.user))

	# The one filter expression. `no_rows()` rather than `{}` for a caller
	# entitled to nobody (SEC-4) - and the test reads this value, not the rows.
	#
	# `employee_not` is belt as well as braces for 042 AC-25: the scope query
	# already excludes the caller, and this is what still excludes them if it
	# ever stops. It lives IN the filters, not in a closure, so `count_fn` and
	# `rows_fn` still cannot be handed anything the badge was not counted with.
	filters = ({"employee": ["in", scope], "employee_not": who.employee}
	           if scope is not None else no_rows())

	def _pending(field):
		return (field == "Pending") | (field == "") | field.isnull()

	def _scope_of(filters):
		"""(scope subquery, the employee it must exclude), or (None, None).

		Read out of `filters` rather than closed over, so `count_fn` and
		`rows_fn` still cannot be handed anything the badge was not counted
		with. `no_rows()` carries a plain list, which is the "nobody" case.
		"""
		got = filters.get("employee")
		if (isinstance(got, (list, tuple)) and got[0] == "in"
				and not isinstance(got[1], (list, tuple))):
			return got[1], filters.get("employee_not")
		return None, None

	def count_fn(filters):
		from frappe.query_builder.functions import Count

		scope, not_me = _scope_of(filters)
		if scope is None:
			return 0
		KPI = frappe.qb.DocType("KPI")
		KPILog = frappe.qb.DocType("KPI Progress Log")
		kpi_total = (
			frappe.qb.from_(KPILog)
			.join(KPI).on(KPILog.parent == KPI.name)
			.where(KPI.employee.isin(scope) & (KPI.employee != not_me)
			       & (KPI.status != "Cancelled"))
			.where(_pending(KPILog.approval_status))
			.select(Count("*"))
		).run()[0][0]
		Goal = frappe.qb.DocType("Individual Goal")
		GoalUpd = frappe.qb.DocType("Goal Progress Update")
		goal_total = (
			frappe.qb.from_(GoalUpd)
			.join(Goal).on(GoalUpd.parent == Goal.name)
			.where(Goal.employee.isin(scope) & (Goal.employee != not_me)
			       & (Goal.status != "Cancelled") & (Goal.docstatus != 2))
			.where(_pending(GoalUpd.approval_status))
			.select(Count("*"))
		).run()[0][0]
		return int(kpi_total) + int(goal_total)

	def rows_fn(filters, limit):
		scope, not_me = _scope_of(filters)
		if scope is None:
			return []
		out = []
		KPI = frappe.qb.DocType("KPI")
		KPILog = frappe.qb.DocType("KPI Progress Log")
		kpi_rows = (
			frappe.qb.from_(KPILog)
			.join(KPI).on(KPILog.parent == KPI.name)
			.where(KPI.employee.isin(scope) & (KPI.employee != not_me)
			       & (KPI.status != "Cancelled"))
			.where(_pending(KPILog.approval_status))
			.select(KPILog.name, KPI.kpi_name, KPI.employee, KPILog.value,
			        KPILog.creation, KPI.name.as_("document"))
			.orderby(KPILog.creation)
		).run(as_dict=True)
		Goal = frappe.qb.DocType("Individual Goal")
		GoalUpd = frappe.qb.DocType("Goal Progress Update")
		goal_rows = (
			frappe.qb.from_(GoalUpd)
			.join(Goal).on(GoalUpd.parent == Goal.name)
			.where(Goal.employee.isin(scope) & (Goal.employee != not_me)
			       & (Goal.status != "Cancelled") & (Goal.docstatus != 2))
			.where(_pending(GoalUpd.approval_status))
			.select(GoalUpd.name, Goal.goal_name, Goal.employee, GoalUpd.value,
			        GoalUpd.creation, Goal.name.as_("document"))
			.orderby(GoalUpd.creation)
		).run(as_dict=True)
		merged = ([("kpi", r, r.get("kpi_name")) for r in kpi_rows]
		          + [("goal", r, r.get("goal_name")) for r in goal_rows])
		merged.sort(key=lambda t: t[1].get("creation") or "")
		if limit:
			merged = merged[:limit]
		# One name lookup for every employee on the page, not one per row.
		emp_ids = sorted({r.get("employee") for _k, r, _s in merged if r.get("employee")})
		names_by_id = {}
		if emp_ids:
			names_by_id = {
				e.name: e.employee_name
				for e in frappe.get_all("Employee", filters={"name": ["in", emp_ids]},
				                        fields=["name", "employee_name"])
			}
		# Slice 178: a reading under a measure in a By KRA cycle shows what approving it changes. Only for rows
		# already scoped to people the caller may approve for, only the objective's own two figures.
		from alvoraa_goals import kra_scoring

		cards = kra_scoring.card_figures([{"name": r["name"], "document": r["document"]}
		                                  for k, r, _s in merged if k == "kpi"])
		for kind, r, subject in merged:
			out.append({
				**({"before_pct": cards[r["name"]]["before_pct"], "after_pct": cards[r["name"]]["after_pct"],
				    "objective": cards[r["name"]]["objective"], "measure": cards[r["name"]]["measure"],
				    "why": cards[r["name"]]["why"]}
				   if kind == "kpi" and r["name"] in cards else {}),
				"name": r.get("name"),
				"kind": kind,
				"employee_name": names_by_id.get(r.get("employee")),
				"subject": subject,
				"logged_on": str(r.get("creation")) if r.get("creation") else None,
				"value": r.get("value"),
				"action": "goal_update",
				"waiting_since": str(r.get("creation")) if r.get("creation") else None,
				"document": r.get("document"),
			})
		return out

	return Part(
		"goal_updates", "#growth",
		scope="employees inside goals_api._pending_approvals_scope for this caller, "
		      "minus themselves",
		filters=filters,
		count_fn=count_fn,
		rows_fn=rows_fn,
		available=available,
		label_one=_("{n} goal or KPI update to approve"),
		label_many=_("{n} goal or KPI updates to approve"),
	)


def _part_attendance_fixes(who):
	"""Attendance corrections waiting for this caller to decide.

	Who may see this queue is not a role: `attendance_correction._may_review` tests the submit permission on
	Attendance Request, so a tenant can hand the queue to a Shift Supervisor. That function is called, not
	re-implemented, and `review_queue_filters` is read as Wave 1 left it. Slice 177 adds the manager's own
	rows (`attendance_levels.manager_rows`) to the same count and list.

	**The count is not capped, and the screen is.** `to_review` reads 50 rows.
	This counts every waiting row in the caller's scope, so the bell can say 60
	while the screen shows 50 and says so.

	**Only what the caller can press today** (Surbhi, 23 Oct 2026). A
	correction still with a manager who can decide, or one the caller raised,
	is neither counted nor listed here: the bell said "2 to decide" when there
	were 0 to press. The Attendance page still lists those, with the sentence
	saying whose they are. Count and list are worked out from the same rows,
	so they cannot disagree.
	"""
	import alvoraa_portal.punch_fix as punch_fix
	from alvoraa_portal import attendance_levels
	from alvoraa_portal.attendance_correction import (
		REQUEST, _may_review, _with_decide_flag, review_queue_filters,
	)

	reviewer = bool(who.employee) and bool(_may_review()) and _may_read(REQUEST)
	# Slice 177: a manager's own direct reports' stamped requests are theirs to clear. They are counted
	# here, from the one manager reader, so the menu number, the bell and the page cannot disagree.
	mgr_rows = (attendance_levels.manager_rows(who.user, with_quiet=False, hide_hr_seen=False, employee=who.employee)["rows"]
	            if who.employee else [])
	available = reviewer or bool(mgr_rows)
	filters, is_hr_scope = (review_queue_filters(who.user) if reviewer
	                        else (no_rows(), False))

	whole_queue = []

	def decidable(filters, limit):
		# Worked out once per call: the count and the rows both need the whole
		# queue, and each pass costs a permission check per distinct approver.
		if not whole_queue and not reviewer:
			whole_queue.append([])
		if not whole_queue:
			rows = frappe.get_list(
				REQUEST, filters=filters,
				fields=["name", "employee", "employee_name", "from_date", "to_date",
				        "reason", "half_day", "creation", "owner"]
				       + (["alvoraa_missing_time", "alvoraa_set_aside"] if punch_fix.columns_ready() else [])
				       + attendance_levels.level_fields(),  # slice 177: the bell must see the same stamps as the page
				order_by="creation asc", limit_page_length=0)
			# For the caller the part was built for, not whoever happens to be
			# signed in when the count is read.
			whole_queue.append([r for r in _with_decide_flag(rows, who.user) if r.can_decide])
		rows = whole_queue[0]
		return rows[:limit] if limit else rows

	def mine_to_clear(limit):
		return mgr_rows[:limit] if limit else mgr_rows

	if is_hr_scope and mgr_rows:
		# A caller who is HR in scope and also the manager: a row HR's own list already holds is listed once (m-2).
		# Taken from the list read above, not from a second read of HR's boundary (r-1).
		hr_has = {r.name for r in decidable(filters, None)}
		mgr_rows = [r for r in mgr_rows if r.name not in hr_has]

	def rows_fn(filters, limit):
		out = []
		for r in [*decidable(filters, limit), *mine_to_clear(limit)][:limit or None]:
			out.append({
				"name": r.name,
				"employee_name": r.employee_name,
				"from_date": str(r.from_date) if r.from_date else None,
				"to_date": str(r.to_date) if r.to_date else None,
				"reason": r.reason,
				# A correction's own "reason" is the category the employee picked
				# ("I was at work", "the machine did not read my card"), not a
				# reason for an absence. It is the thing being decided.
				"context": _("Half day") if r.half_day else None,
				"action": "attendance_fix",
				"can_decide": True,
				"punch_fix": bool(r.get("asks")) if "proof" in r else punch_fix.is_punch_fix(r),
				"waiting_since": str(r.creation) if r.creation else None,
			})
		return out

	part = Part(
		"attendance_fixes", "#time/fix",
		scope=("attendance_correction.review_queue_filters for this caller - "
		       "HR: permitted_employees() minus self; a non-HR reviewer: their "
		       "whole queue, unchanged (W1D-14). D-2 not built"),
		filters=filters,
		count_fn=lambda f: len(decidable(f, None)) + len(mgr_rows),
		rows_fn=rows_fn,
		cap=CORRECTIONS_CAP,
		available=available,
		label_one=_("{n} attendance fix to decide"),
		label_many=_("{n} attendance fixes to decide"),
	)
	# The Inbox page's wording for a capped corrections list differs for an HR
	# caller and a non-HR reviewer, because their scopes differ (W1D-14).
	return part, is_hr_scope


def _part_shift_requests(who):
	"""Shift changes waiting on this person as the named approver.

	`employee != my own` for the same reason as leave: a person who approves
	their own shift changes is counted once, under "my requests" (042 AC-9's
	rule, applied to part 4 as section 6.2 asks).
	"""
	available = bool(who.employee) and _may_read("Shift Request")
	filters = no_rows()
	if available:
		filters = {
			"approver": who.user,
			"docstatus": 0,
			"employee": ["!=", who.employee],
		}

	# Slice 099 (Q9, 01c-Q6): only a request starting today or later can be
	# decided on the page. One that started in the past is LISTED (it says "ask
	# HR") but not COUNTED, and it sorts after the ones that can be pressed, so
	# old stale rows never push a real one out of the first five. This is the one
	# part whose list and count differ on purpose; a test pins it.
	def count_fn(filters):
		return len(frappe.get_list("Shift Request",
		                           filters=dict(filters, from_date=[">=", today()]),
		                           pluck="name", limit_page_length=0))

	def rows_fn(filters, limit):
		fields = ["name", "employee_name", "from_date", "to_date", "shift_type", "creation"]
		now = today()
		rows = frappe.get_list(
			"Shift Request", filters=dict(filters, from_date=[">=", now]), fields=fields,
			order_by="from_date asc", limit_page_length=limit or 0)
		past = []
		if not limit or len(rows) < limit:
			past = frappe.get_list(
				"Shift Request", filters=dict(filters, from_date=["<", now]), fields=fields,
				order_by="from_date asc",
				limit_page_length=(limit - len(rows)) if limit else 0)
		return [{
			"name": r.name,
			"employee_name": r.employee_name,
			"from_date": str(r.from_date) if r.from_date else None,
			"to_date": str(r.to_date) if r.to_date else None,
			"shift_type": r.shift_type,
			"action": "shift_request",
			"waiting_since": str(r.creation) if r.creation else None,
			"past_start": past_start,
		} for past_start, group in ((False, rows), (True, past)) for r in group]

	return Part(
		"shift_requests", "#time/shift",
		scope="shift requests where this caller is the named approver, minus their own; "
		      "the count leaves out requests that started in the past (slice 099)",
		filters=filters,
		count_fn=count_fn,
		rows_fn=rows_fn,
		available=available,
		label_one=_("{n} shift change to approve"),
		label_many=_("{n} shift changes to approve"),
	)


def _part_waiver_requests(who):
	"""Waive-off requests of the companies this person holds the approver role for, still waiting and open (slice
	188). A request about them, or one they raised, is shown with the reason it is not theirs to decide, and is
	not counted. A request already closed because the person left or moved company is neither shown nor counted.
	One read for the requests and one for their people; kept as the filter expression, so the badge and the list
	cannot drift. Bounded at 200 requests."""
	from alvoraa_portal import attendance_waiver as aw

	companies = aw.approver_companies(who.user)
	needed = []
	if companies:
		mine = who.employee
		rows = frappe.get_all(
			aw.DOCTYPE, filters={"status": aw.WAITING, "company": ("in", companies),
			                     "cutoff_date": (">=", frappe.utils.today())},
			fields=["name", "employee", "company", "employee_name", "attendance_date", "charged_reds", "charged_quarters",
			        "cutoff_date", "creation", "raised_by"], order_by="cutoff_date asc, creation asc",
			limit_page_length=200)
		people = {e.name: e for e in frappe.get_all(
			"Employee", filters={"name": ("in", list({r.employee for r in rows}))}, fields=["name", "status", "company"])} if rows else {}
		for r in rows:
			e = people.get(r.employee)
			if not e or e.status != "Active" or e.company != r.company:
				continue
			if r.employee == mine:
				why = _("This request is about you. You cannot decide it. Someone else must decide it.")
			elif r.raised_by == who.user:
				why = _("You raised this request yourself. You cannot decide a request you raised. Someone else must decide it.")
			else:
				why = None
			needed.append({
				"name": r.name, "employee_name": aw.short_name(r.employee_name), "attendance_date": str(r.attendance_date),
				"charge": aw.charge_text(r.charged_reds, r.charged_quarters), "cutoff_date": str(r.cutoff_date),
				"action": "waiver", "waiting_since": str(r.creation), "can_decide": not why, "why": why})
	return Part(
		"waiver_requests", "#approvals",
		scope="waive-off requests of the companies this caller holds the approver role for, still waiting and open; "
		      "those about them or raised by them are listed with a reason but not counted",
		filters=tuple(needed),
		count_fn=lambda f: sum(1 for r in f if r["can_decide"]),
		rows_fn=lambda f, limit: list(f[:limit] if limit else f),
		available=bool(companies),
		label_one=_("{n} waive-off request to decide"),
		label_many=_("{n} waive-off requests to decide"),
	)


def _part_policies(who):
	"""Policies this person may read and has not acknowledged for its version.

	The same answer `hr_api.get_my_policies()["pending"]` gives, in two queries
	rather than one per policy. The definition is
	`policy_document.acknowledgement_status`: a policy needs acknowledging when
	it is set to be acknowledged on joining or on a new version, and it is done
	when there is an acknowledgement for the policy AND its current version.

	The filter expression is the list of (policy, version) pairs still needed.
	Both uses read that one list, so the count and the screen cannot drift.
	"""
	available = bool(who.employee) and _may_read("Policy Document",
	                                             "Policy Acknowledgement")
	needed = []
	if available:
		# `get_list`, so this is what the caller may READ - the same set
		# `readable_policy_names` returns, through the same permission path.
		policies = frappe.get_list(
			"Policy Document", filters={"status": "Published"},
			fields=["name", "title", "current_version", "acknowledge_on_joining",
			        "acknowledge_on_new_version", "effective_from", "modified"],
			order_by="title asc", limit_page_length=0)
		wanted = [p for p in policies
		          if p.acknowledge_on_joining or p.acknowledge_on_new_version]
		if wanted:
			done = {
				(a.policy_document, int(a.version or 0))
				for a in frappe.get_all(
					"Policy Acknowledgement",
					filters={"employee": who.employee,
					         "policy_document": ["in", [p.name for p in wanted]]},
					fields=["policy_document", "version"], limit_page_length=0)
			}
			needed = [
				{"name": p.name, "title": p.title,
				 "version": int(p.current_version or 0), "action": "policy",
				 "waiting_since": str(p.effective_from or p.modified)}
				for p in wanted
				if (p.name, int(p.current_version or 0)) not in done
			]

	# A list, not a dict: the "filter expression" for this part really is the
	# set of outstanding pairs. `no_rows()` is not used here because an empty
	# list already matches nothing, and the Part guard only refuses an empty
	# **dict** - which is the shape that means "everything".
	filters = tuple(needed)

	return Part(
		"policies", "#company/policies",
		scope="published policies this caller may READ (get_list), minus the ones "
		      "they have acknowledged at the current version",
		filters=filters,
		count_fn=lambda f: len(f),
		rows_fn=lambda f, limit: list(f[:limit] if limit else f),
		available=available,
		label_one=_("{n} policy to read and accept"),
		label_many=_("{n} policies to read and accept"),
	)


def _part_documents(who):
	"""Documents this person still has to send (slice 100, D13).

	Derived on every call from the checklist - nothing is stored, so there is
	nothing to go stale. Uses the one rule, `employee_can_act`, so a Received or
	Verified document, or one HR collects, never appears. Off until the chase
	switch is on: then it is unavailable and runs no query (042 AC-37)."""
	from hrms.alvoraa_employee_documents.employee_documents import OPEN_STATUSES

	available = bool(who.employee) and cstr(
		frappe.db.get_default("alvoraa_document_chase_on")) == "1"
	needed = []
	if available:
		collected = frappe.get_all("Employee Document Type", filters={"collect_from": "Employee"},
		                           pluck="name")
		if collected:
			needed = [
				{"name": r.name, "title": r.document_type, "action": "document",
				 "waiting_since": str(r.modified)}
				for r in frappe.get_all(
					"Employee Document",
					filters={"parent": who.employee, "parenttype": "Employee",
					         "status": ["in", list(OPEN_STATUSES)],
					         "document_type": ["in", collected]},
					fields=["name", "document_type", "modified"], order_by="idx",
					limit_page_length=0, ignore_permissions=True)
			]
	return Part(
		"documents", "/hrms-employee#my-profile",
		scope="the caller's own open employee-collected document rows",
		filters=tuple(needed),
		count_fn=lambda f: len(f),
		rows_fn=lambda f, limit: list(f[:limit] if limit else f),
		available=available,
		label_one=_("{n} document to send"),
		label_many=_("{n} documents to send"),
	)


def _part_loan_reminders(who):
	"""The loan reminders HR owes (slices 175 and 176): an accepted request whose payment is not recorded (or with no
	deduction), a repaid loan whose documents are still to be given back, and one row per batch of old loans on hold. All the rules (HR Manager only, own companies only, never their own
	request, never an old loan brought in under slice 174) are in `advance_loans.hr_home_rows`. This only lists
	them, so Home, the bell number and the preview page cannot disagree.

	Worked out once per call, like the policies part. A failure here costs this part only: the rest of Home still
	draws, and the Error Log says which part failed."""
	from alvoraa_portal import advance_loans
	try:
		rows = advance_loans.hr_home_rows(who.user)
	except Exception:
		# `message` is passed on purpose: without it Frappe writes every local variable of the failing function
		# (borrower names, ids, amounts) into the Error Log, which a System Manager can read. Frappe still records the
		# signed-in user on every Error Log row; that is normal and is the requester, not a borrower.
		frappe.log_error(title="Loan reminders could not be read for Home", message=frappe.get_traceback())
		rows = []
	needed = [{"name": r["detail"].get("name") or r["detail"].get("batch"), "title": r["title"], "action": r["action"], "route": r["route"],
	           "waiting_since": r.get("waiting_since")} for r in rows]
	return Part(
		"loan_reminders", "/app/employee-advance",
		scope="open loan and advance requests of the caller's own HR Manager companies "
		      "(advance_loans.hr_home_rows), never their own, never an old loan brought in",
		filters=tuple(needed),
		count_fn=lambda f: len(f),
		rows_fn=lambda f, limit: list(f[:limit] if limit else f),
		available=bool(needed),
		label_one=_("{n} loan or advance needs HR"),
		label_many=_("{n} loans or advances need HR"),
	)


def _part_checkin_replies(who):
	"""Goal check-ins waiting for this person's reply: notes written by their CURRENT direct reports (both Active) that
	say something and have no answer. The count is one query; the list is one summary row. Nothing is read for a
	person with no Employee record or on a plan without goals."""
	from alvoraa_portal import goal_checkins
	return Part(
		"checkin_replies", "#team",
		scope="notes of the caller's current direct reports (Employee.reports_to is the caller, both Active) "
		      "with a reply owed and none given; one join, the scope stays in the database",
		filters=("direct reports of", who.employee or ""),
		count_fn=lambda f: goal_checkins.waiting_count(f[1]),
		rows_fn=lambda f, limit: goal_checkins.waiting_rows(f[1], limit),
		available=bool(who.employee) and goal_checkins.feature_on(),
		label_one=_("{n} note is waiting for your reply"),
		label_many=_("{n} notes are waiting for your reply"),
	)


def _part_joiners(who):
	"""New joiners (slice 189). Worked out once per call, like the loan reminders; the rules (the reporting
	manager only, HR of the caller's own companies only, the payroll role) are in `joiner_joined`. A failure
	here costs this part only."""
	from alvoraa_portal import joiner_joined
	try:
		to_act_on, soon = joiner_joined.rows_at_build(who.user, who.employee)
	except Exception:
		frappe.log_error(title="New joiners could not be read for Home", message=frappe.get_traceback())
		to_act_on, soon = [], []
	return Part(
		"joiners", "#home",
		scope="the caller's own Joined rows (they are the reporting manager now), and joiner rows of the "
		      "caller's own HR companies or payroll role; the Leadership line is the caller's own company",
		filters=(tuple(to_act_on), tuple(soon), who.user),
		count_fn=lambda f: len(f[0]),
		rows_fn=lambda f, limit: joiner_joined.rows_to_draw(f[2], f[0], f[1], limit),
		label_one=_("{n} new joiner needs you"),
		label_many=_("{n} new joiners need you"),
	)


def _part_my_requests(who):
	"""This person's own requests that are still waiting on somebody else.

	Leave, attendance corrections and shift changes, their own **Active**
	Employee record only (042 AC-20). A person who is their own leave approver
	sees their request here and NOT under approvals, which is why this is
	counted from the employee and the approvals are counted from the approver.
	"""
	from alvoraa_portal.attendance_correction import DONE_STATES, REQUEST

	available = bool(who.employee) and _may_read("Leave Application", REQUEST)
	filters = {"employee": who.employee} if available else no_rows()
	has_shift = _may_read("Shift Request")

	def _collect(filters, limit):
		"""All three kinds, newest first. One query each, never one per row."""
		employee = filters.get("employee")
		if not employee:
			return []
		out = []
		for r in frappe.get_list(
			"Leave Application",
			filters={"employee": employee, "status": "Open", "docstatus": 0},
			fields=["name", "from_date", "to_date", "creation"],
			order_by="creation desc", limit_page_length=0,
		):
			out.append({
				"name": r.name, "kind": "leave", "title": _("Leave request"),
				"from_date": str(r.from_date) if r.from_date else None,
				"to_date": str(r.to_date) if r.to_date else None,
				"state": "waiting", "says": _("Waiting for your approver"),
				"note": None, "can_withdraw": False, "action": "my_leave",
				"creation": r.creation, "waiting_since": str(r.creation),
			})
		for r in frappe.get_list(
			REQUEST,
			filters={"employee": employee, "docstatus": 0,
			         "alvoraa_review_status": ["not in", list(DONE_STATES)]},
			fields=["name", "from_date", "to_date", "alvoraa_review_note", "creation"],
			order_by="creation desc", limit_page_length=0,
		):
			out.append({
				"name": r.name, "kind": "attendance_fix",
				"title": _("Attendance correction"),
				"from_date": str(r.from_date) if r.from_date else None,
				"to_date": str(r.to_date) if r.to_date else None,
				"state": "waiting", "says": _("Waiting to be decided"),
				"note": r.alvoraa_review_note,
				# `attendance_correction.withdraw` allows it exactly while the
				# document is still a draft. Same condition, named once.
				"can_withdraw": True, "action": "my_attendance_fix",
				"creation": r.creation, "waiting_since": str(r.creation),
			})
		if has_shift:
			for r in frappe.get_list(
				"Shift Request",
				filters={"employee": employee, "docstatus": 0},
				fields=["name", "from_date", "to_date", "creation"],
				order_by="creation desc", limit_page_length=0,
			):
				out.append({
					"name": r.name, "kind": "shift_request",
					"title": _("Shift change request"),
					"from_date": str(r.from_date) if r.from_date else None,
					"to_date": str(r.to_date) if r.to_date else None,
					"state": "waiting", "says": _("Waiting for your approver"),
					"note": None, "can_withdraw": False, "action": "my_shift_request",
					"creation": r.creation, "waiting_since": str(r.creation),
				})
		out.sort(key=lambda r: r.get("creation") or "", reverse=True)
		return out[:limit] if limit else out

	return Part(
		"my_requests", "#time",
		scope="this caller's own Active Employee record, and nobody else's",
		filters=filters,
		count_fn=lambda f: len(_collect(f, None)),
		rows_fn=_collect,
		available=available,
		label_one=_("{n} of your requests is waiting"),
		label_many=_("{n} of your requests are waiting"),
	)


def parts(user=None):
	"""The six parts, in order, for this caller (042 section 6.1).

	The one helper. `get_nav_counts` and `get_inbox` both call it and neither
	writes a filter of its own.

	Returns (parts, corrections_hr_scope).
	"""
	who = _Who(user or frappe.session.user)
	fixes, corrections_hr_scope = _part_attendance_fixes(who)
	built = (
		_part_leave_approvals(who),
		_part_expense_approvals(who),
		_part_goal_updates(who),
		fixes,
		_part_shift_requests(who),
		_part_waiver_requests(who),
		_part_policies(who),
		_part_documents(who),
		_part_my_requests(who),
		_part_loan_reminders(who),
		_part_checkin_replies(who),
		_part_joiners(who),
	)
	# The order and the membership of PARTS is the contract; this proves the
	# builders above still match it rather than assuming they do.
	if tuple(p.key for p in built) != tuple(k for k, _route in PARTS):
		raise PartDefinitionError(
			"parts() built %r but PARTS names %r"
			% ([p.key for p in built], [k for k, _r in PARTS]))
	return built, corrections_hr_scope


# ── The two calls ────────────────────────────────────────────────────────────


def _refuse_guest():
	"""Guest is refused by `frappe.whitelist()` without `allow_guest`. This line
	is what still refuses if somebody ever adds it (SEC-2)."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)


@frappe.whitelist()
def get_nav_counts():
	"""The frame's second and last start-up call (Wave 1 US-6, AC-7, AC-20, AC-24).

	Returns counts and nothing else - no names, no reasons, no document ids
	(PRIV-4). A number tells somebody to go and look; the screen they go to is
	where the permission checks that matter live.

	**The six parts are computed here and only here** (042 AC-38, DevOps
	OPS-W2-6). `get_home` deliberately carries no `counts` key: the frame calls
	this on every load, so a panel supplying its own badge number would be a
	second source of the one number this slice exists to make single.
	"""
	_refuse_guest()

	built, corrections_hr_scope = parts()
	counts = {p.key: p.count() for p in built}

	approvals = sum(counts[key] for key in APPROVAL_PARTS)
	total = approvals + counts["policies"] + counts["documents"] + counts["my_requests"] + counts["checkin_replies"] + counts["joiners"]

	return {
		"total": total,
		"approvals_total": approvals,
		"has_employee": bool(_my_employee(frappe.session.user)),
		# Slice 099 (SEC-1): one yes/no, so the menu can show Approvals to
		# someone who holds the review right and has nothing waiting. A flag,
		# not a permission: every data call still asks the server.
		"may_review": _may_review_flag(),
		# Slice 188: show the Approvals item for an approver whose only open waive-off requests are about her or
		# raised by her. NOT `may_review`: the page calls to_review for that flag, and to_review refuses her.
		"waiver_open": _has_open_waiver_rows(built),
		"parts": [
			{
				"key": p.key,
				"count": counts[p.key],
				"route": p.route,
				# The screen this row links to shows at most `cap` rows. The
				# Inbox page uses it to say "Showing the first 50 of 60" instead
				# of showing 50 and calling it the whole list (N3).
				"cap": CORRECTIONS_CAP if p.key == "attendance_fixes" else None,
				"capped": bool(p.key == "attendance_fixes"
				               and counts[p.key] > CORRECTIONS_CAP),
			}
			for p in built
		],
		"corrections_hr_scope": corrections_hr_scope,
	}


def _has_open_waiver_rows(built):
	"""Slice 188: an approver whose only open waive-off request is about her or raised by her keeps the Approvals
	item, where that request is listed with its reason (a flag for the menu, not a permission)."""
	return any(p.key == "waiver_requests" and p.filters for p in built)


def _may_review_flag():
	from alvoraa_portal.attendance_correction import _may_review
	return bool(_may_review())


@frappe.whitelist()
def get_inbox(rows_per_part=None):
	"""The Inbox screen: the same six parts, with their rows (042 US-4, AC-8 to AC-16).

	Slice 099: `rows_per_part` is for the Approvals page and nobody else. A whole
	number n cuts each part to at most n rows (never above the part's own cap) and
	turns on `balance_after` for leave rows. With it, the attendance fixes are NOT
	read here: the page reads that queue once, through `to_review`, and counts it
	from there, so one whole-queue read is gone from opening the page (OPS-34).
	`None` is exactly what Home and Notifications have always had.

	Every number here comes from `part.count()` and every row from
	`part.rows()`, on the same filter expression. `shown` is what the screen
	draws and `count` is the truth, so a capped part can say
	"Showing the first 50 of 60" rather than quietly showing fewer.

	A part with nothing in it carries `count: 0` and no rows; the screen draws
	no row for it and, when every part is empty, says "All clear." A part is
	never hidden by throwing.
	"""
	_refuse_guest()

	page = rows_per_part is not None
	if page:
		rows_per_part = max(1, min(frappe.utils.cint(rows_per_part), LIST_CAP))
	built, corrections_hr_scope = parts()
	out = []
	total = 0
	approvals = 0
	for p in built:
		n = 0 if page and p.key == "attendance_fixes" else p.count()
		limit = min(rows_per_part, p.cap) if page else p.cap
		# The Approvals page also lists shift requests that started in the past
		# (not counted, so `n` can be 0 while there is a row to show).
		rows = (p.rows(limit=limit, balances=page)
		        if n or p.key == "joiners" or (page and p.key in ("shift_requests", "waiver_requests")) else [])
		total += n
		if p.key in APPROVAL_PARTS:
			approvals += n
		out.append({
			"key": p.key,
			"route": p.route,
			"count": n,
			"shown": len(rows),
			"cap": p.cap,
			"capped": n > len(rows),
			"label": p.label(n),
			"rows": rows,
		})

	return {
		"total": total,
		"approvals_total": approvals,
		"has_employee": bool(_my_employee(frappe.session.user)),
		"may_review": _may_review_flag(),
		# Slice 188: show the Approvals item for an approver whose only open waive-off requests are about her or
		# raised by her. NOT `may_review`: the page calls to_review for that flag, and to_review refuses her.
		"waiver_open": _has_open_waiver_rows(built),
		"parts": out,
		"corrections_hr_scope": corrections_hr_scope,
		# Slice 178: the empty-state line about readings is true only where KRA scoring is switched on.
		"kra_on": int(frappe.get_attr("alvoraa_goals.kra_scoring.new_cycles_on")()),
	}
