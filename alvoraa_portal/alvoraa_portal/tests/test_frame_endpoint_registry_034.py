"""Slice 034: the three structural checks the security review asked for.

These do not test behaviour. They test that behaviour tests EXIST, and that two
whole-file rules hold, so the next person to add an endpoint cannot quietly skip
either.

**AC-69 (SEC-2) - the registry.** The preview page is not a data control. Every
whitelisted function in `frame_api.py` and `inbox_api.py` is live on production
from the release that carries it, whatever page calls it. So each one ships with
a Guest-refused test, a wrong-persona test and a scope test IN THE SAME COMMIT.
The registry below names them; the test reads the module source and fails if a
whitelisted function has no entry, and fails again if an entry names a test that
does not exist. `test_portal_call_paths` does not prove this - it checks that a
path exists and is whitelisted, not that the function checks its caller.

**AC-70 (SEC-15) - no module-level state.** One worker serves several sites. A
module-level dict, list or set that is written to at run time is one site's data
in another site's request. Every constant in these modules is a tuple.

**AC-71 (SEC-6) - no `ignore_permissions`.** Not in these files, at all. The
repository-wide counter is a separate piece of work (residual risk R4); this
holds the two new files until it exists.

`inbox_api.py` was named here before it was written, on purpose: the day it
appeared, these three checks already applied to it, and its registry row was
part of the commit that created it. `staff_api.py` was added the same way, by
one line in MODULES - which is the whole point of listing the files rather than
the functions.
"""

import ast
import io
import os
import tokenize

import frappe
from frappe.tests.utils import FrappeTestCase

import alvoraa_portal

MODULES = ("frame_api.py", "inbox_api.py", "staff_api.py", "home_api.py",
           "pay_api.py", "time_api.py", "absent_without_leave.py")

# ── The whole-file rules cover MORE files than the registry does (045) ──────
#
# `MODULES` is the AC-69 registry set: one typed row per whitelisted function,
# naming its Guest, wrong-persona and scope tests. Wave 4's two modules do not
# join it, and that is deliberate rather than an omission: `test_endpoint_
# guards_045.py` gives `team_api` and `growth_api` the same three cases
# DISCOVERED from `frappe.whitelisted` instead of typed out, so an endpoint
# added to either file without guards fails there. Typing them here as well
# would be a second list of the same thing, and two lists drift.
#
# **The AC-70 and AC-71 whole-file rules are a different matter.** They are not
# per-endpoint; they are properties of a file, and nothing else checks them for
# the two modules Wave 4 wrote. Until 045 they did not run on `team_api.py` or
# `growth_api.py` at all - so the five `ignore_permissions` flags those two
# carry were never counted, and a SIXTH could have been added without anything
# going red. They are counted below now, each with the scope it sits behind.
STATE_MODULES = MODULES + ("team_api.py", "growth_api.py")

# AC-69. One row per whitelisted function. `guest`, `persona` and `scope` each
# name a test method that must exist in the test file named by `tests`.
#
# "scope" for get_frame means: what this caller is shown is decided by what they
# are, not by what the browser asked for. It takes no arguments at all, so its
# scope case is the persona table itself.
ENDPOINT_REGISTRY = {
	# Slice 194: Absent without leave on Home. It names people, so all three cases are real refusals.
	"absent_without_leave.absent_without_leave": {
		"tests": "alvoraa_portal.tests.test_absent_194_access",
		"guest": "Access194.test_refused_callers",
		"persona": "Access194.test_cxo_gets_no_tile",
		"scope": "Access194.test_manager_sees_direct_reports_only",
	},
	# Slice 197: Mark left. It ends an employment record, so all three cases are real refusals.
	"absent_without_leave.mark_left_from_absent_list": {
		"tests": "alvoraa_portal.tests.test_absent_197_call",
		"guest": "MarkLeftCall197.test_who_may_not",
		"persona": "MarkLeftCall197.test_who_may_not",
		"scope": "MarkLeftCall197.test_scope_matrix",
	},
	"frame_api.get_frame": {
		"tests": "alvoraa_portal.tests.test_frame_api_034",
		"guest": "TestWhoMayCallIt.test_guest_is_refused",
		"persona": "TestThePersonaRules.test_rule_six_needs_no_active_employee_record",
		"scope": "TestWhatEachPersonaMayOpen.test_time_pay_and_growth_need_an_employee_record",
	},
	# The frame's second and last start-up call (US-6). Its "scope" case is the
	# corrections queue, because that is the one part of the count whose scope
	# differs by caller - a store's HR person counts their store, and a reviewer
	# who is not HR keeps their whole queue (W1D-05, W1D-14).
	"inbox_api.get_nav_counts": {
		"tests": "alvoraa_portal.tests.test_inbox_counts_034",
		"guest": "TestTheShapeOfThePayload.test_guest_is_refused",
		"persona": "TestAPlainEmployeeCountsNothingThatIsNotTheirs.test_a_plain_employee_approves_nothing",
		"scope": "TestTheCorrectionsCountEqualsItsScreen.test_store_hr_counts_their_store_and_nobody_elses",
	},
	# Wave 2's Inbox screen (042 AC-41). Same three cases as the count it sits
	# beside, because the rows are where a scope mistake becomes something a
	# person can read rather than a number they can only wonder about.
	"inbox_api.get_inbox": {
		"tests": "alvoraa_portal.tests.test_inbox_parts_042",
		"guest": "TestWhoMayCallTheInbox.test_guest_is_refused",
		"persona": "TestWhoMayCallTheInbox.test_a_plain_employee_gets_an_inbox_with_no_approvals_in_it",
		"scope": "TestStoreHrSeesTheirStore.test_priya_counts_her_store_and_nobody_elses",
	},
	# Wave 2's Home (042 AC-41). Its "scope" case is the team card, because that
	# is the one part of Home that describes anybody but the caller.
	"home_api.get_home": {
		"tests": "alvoraa_portal.tests.test_home_api_042",
		"guest": "TestThePayloadIsTheControl.test_guest_is_refused",
		"persona": "TestACallerWithNoEmployeeRecord.test_asha_gets_a_working_page_and_no_scoped_query_runs",
		"scope": "TestTheTeamCardIsCountsOnly.test_a_person_with_no_manager_gets_no_peer_card",
	},
	# The staff list (W1D-21, SEC-16). Its "persona" case is the one that
	# matters most for this endpoint: the feature switch is checked on the
	# SERVER, so an HR user on a tenant that was never given the feature is
	# refused when they call it by hand (abuse case A14).
	"staff_api.get_staff_list": {
		"tests": "alvoraa_portal.tests.test_staff_list_034",
		"guest": "TestWhoMayCallTheStaffList.test_guest_is_refused",
		# 045 D-10: the persona case is no longer a refusal. A plain employee
		# gets the directory now, and what the persona test has to prove is
		# that they got a SCOPE - their own company - and not everybody.
		"persona": "TestWhoMayCallTheStaffList.test_a_plain_employee_now_gets_their_own_company",
		"scope": "TestWhatTheStaffListShows.test_store_hr_gets_their_store_and_nobody_else",
	},
	# Wave 3's Why? sheet (043 AC-42). Its "scope" case is the only scope this
	# endpoint has: own record, and nothing else, for everybody including HR.
	# There is no wider view of it anywhere in the product, on purpose - a
	# manager may never learn what a report lost in pay.
	# Wave 3's Time screen (043 AC-42). Its "scope" case is the one place this
	# endpoint answers about somebody other than the caller: a manager opening
	# a report's month through `attendance_correction._subject`. The test that
	# carries it proves the answer stops at the month - no leave, no rule, no
	# pay - because that is where a scope mistake here would become a person's
	# leave balance on their manager's screen.
	"time_api.get_time": {
		"tests": "alvoraa_portal.tests.test_time_api_043",
		"guest": "TestWhoMayCallIt.test_guest_is_refused",
		"persona": "TestWhoMayCallIt.test_a_caller_with_no_employee_record_is_refused",
		"scope": "TestSomebodyElsesMonthCarriesNothingElse.test_no_leave_no_rule_and_no_pay_reach_a_manager",
	},
	# Wave 3's Pay screen (043 AC-42). Own record only, for everybody,
	# including HR - there is no wider view of a payslip anywhere in the
	# product, so its "scope" case is the payroll gate and the single refusal
	# sentence that cannot tell a caller what exists.
	"pay_api.get_pay": {
		"tests": "alvoraa_portal.tests.test_pay_screen_043",
		"guest": "TestWhoMayCallThePayScreen.test_guest_is_refused",
		"persona": "TestWhoMayCallThePayScreen.test_a_caller_with_no_employee_record_gets_no_slips",
		"scope": "TestWhoMayCallThePayScreen.test_a_tenant_without_payroll_is_refused",
	},
	"pay_api.get_deduction_explanation": {
		"tests": "alvoraa_portal.tests.test_why_sheet_043",
		"guest": "TestWhoMayCallIt.test_guest_is_refused",
		"persona": "TestWhoMayCallIt.test_a_caller_with_no_employee_record_is_refused",
		"scope": "TestWhoMayCallIt.test_somebody_elses_deduction_is_refused",
	},
}


def _files(names):
	"""The named files, skipping any not written yet."""
	root = os.path.dirname(os.path.abspath(alvoraa_portal.__file__))
	found = []
	for name in names:
		path = os.path.join(root, name)
		if os.path.isfile(path):
			found.append((name, path))
	return found


def _module_files():
	"""The registry set (AC-69)."""
	return _files(MODULES)


def _state_module_files():
	"""The whole-file-rule set (AC-70, AC-71) - wider than the registry set."""
	return _files(STATE_MODULES)


def _source(path):
	return io.open(path, encoding="utf-8").read()


def _dotted_name(node):
	"""`frappe.db.count` for the node behind that call, or "" for anything that
	is not a plain dotted name. An AST walk rather than a text search, because
	`_code_only` puts spaces around every dot and a dotted name would never
	match."""
	parts = []
	while isinstance(node, ast.Attribute):
		parts.append(node.attr)
		node = node.value
	if not isinstance(node, ast.Name):
		return ""
	parts.append(node.id)
	return ".".join(reversed(parts))


def _code_only(path):
	"""The file with every comment and every string literal removed.

	The `ignore_permissions` check below has to look at CODE. Reading the raw
	text would fail on the sentence in frame_api's own docstring that promises
	the flag is not used - which is the opposite of what the check is for. A
	plain text search is still the right shape for the check itself, because it
	catches getattr tricks and kwargs dicts that an AST walk would miss; it just
	has to be told what is prose.
	"""
	kept = []
	with io.open(path, "rb") as handle:
		for tok in tokenize.tokenize(handle.readline):
			if tok.type in (tokenize.COMMENT, tokenize.STRING):
				continue
			kept.append(tok.string)
	return " ".join(kept)


def _whitelisted_functions(tree):
	"""Top-level functions carrying @frappe.whitelist(...)."""
	names = []
	for node in tree.body:
		if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
			continue
		for dec in node.decorator_list:
			call = dec.func if isinstance(dec, ast.Call) else dec
			if isinstance(call, ast.Attribute) and call.attr == "whitelist":
				names.append(node.name)
				break
	return names


class TestEveryNewEndpointHasItsThreeCases(FrappeTestCase):
	def test_at_least_one_module_is_present(self):
		"""If neither file exists, the checks below pass by doing nothing. Say so."""
		self.assertTrue(_module_files(), "frame_api.py is missing - the rest of this file is vacuous")

	def test_every_whitelisted_function_is_in_the_registry(self):
		for name, path in _module_files():
			module = name[:-3]
			for fn in _whitelisted_functions(ast.parse(_source(path))):
				key = f"{module}.{fn}"
				self.assertIn(
					key, ENDPOINT_REGISTRY,
					f"{key} is whitelisted and has no registry entry. Add it, with its "
					f"Guest-refused, wrong-persona and scope tests, in the same commit (SEC-2).",
				)

	def test_the_registry_names_no_function_that_has_gone(self):
		live = set()
		for name, path in _module_files():
			module = name[:-3]
			live.update(f"{module}.{fn}" for fn in _whitelisted_functions(ast.parse(_source(path))))
		for key in ENDPOINT_REGISTRY:
			if key.split(".")[0] + ".py" in [n for n, _ in _module_files()]:
				self.assertIn(key, live, f"{key} is in the registry but is no longer whitelisted")

	def test_every_named_case_is_a_test_that_exists(self):
		"""A registry of names nobody runs would be worse than no registry."""
		for key, row in ENDPOINT_REGISTRY.items():
			module = frappe.get_module(row["tests"])
			for kind in ("guest", "persona", "scope"):
				cls_name, method = row[kind].split(".")
				cls = getattr(module, cls_name, None)
				self.assertIsNotNone(cls, f"{key}: {row[kind]} names a class that does not exist")
				self.assertTrue(
					callable(getattr(cls, method, None)),
					f"{key}: {row[kind]} names a test method that does not exist",
				)


class TestNoModuleLevelStateAndNoIgnorePermissions(FrappeTestCase):
	def test_no_global_statement(self):
		"""AC-70. `global` in a web worker is one request writing another's data."""
		for name, path in _state_module_files():
			for node in ast.walk(ast.parse(_source(path))):
				self.assertNotIsInstance(node, ast.Global, f"{name} uses `global`")

	def test_no_module_level_dict_list_or_set(self):
		"""AC-70. A tuple cannot be appended to; a list, dict or set can be, and
		a worker serves several sites. Constants in these modules are tuples."""
		for name, path in _state_module_files():
			for node in ast.parse(_source(path)).body:
				if not isinstance(node, (ast.Assign, ast.AnnAssign)):
					continue
				value = node.value
				if isinstance(value, (ast.Dict, ast.List, ast.Set, ast.ListComp,
				                      ast.DictComp, ast.SetComp)):
					targets = node.targets if isinstance(node, ast.Assign) else [node.target]
					label = ", ".join(getattr(t, "id", "?") for t in targets)
					self.fail(f"{name}: module-level mutable `{label}` (line {node.lineno}). "
					          f"Use a tuple, or build it inside the function.")

	# AC-71 / SEC-6. **Zero is still the rule; a declared count is the
	# exception, and the exception has to be written down here by a person.**
	#
	# Wave 4's two modules carry five between them. Every one of them raises the
	# flag AFTER the scope has been built and on a filter that already carries
	# it - that is why they are not an exposure - but "not an exposure today"
	# is not a control. Counting them is: a sixth turns this red, and whoever
	# adds it has to come here and say what scope it sits behind.
	IGNORE_PERMISSIONS_DECLARED = {
		# team_api - FOUR, all inside a scope `covered_conditions` or
		# `_own_scope_filters` already decided, none of them ever reached with
		# an empty filter (`test_no_wave_four_helper_can_return_an_empty_filter`
		# in test_endpoint_guards_045 proves that half):
		#
		#   `_section` x3 (one get_all + two db.count, :208 :212 :218-225) -
		#     the rows and the total of one section. `conds` always carries
		#     `status = Active` plus the section's own conditions; the flag is
		#     on the read, not on the scope.
		#   `relationship` :294 - one existence check, `name = <employee>` AND
		#     the caller's HR conditions. It answers "is this person inside my
		#     HR scope", which is the scope question itself.
		#   `get_team` :353 - the same question asked once for the whole drawn
		#     page instead of once per row, filtered to names already drawn.
		#
		# Why the flag at all: `frappe.get_list` would drop a row a tenant's own
		# User Permissions narrow away, and the section totals would then stop
		# matching the section lists - the exact defect §F5 of the Wave 3 review
		# was about. The loss is a tenant's extra narrowing, which is recorded
		# here as a known difference rather than being invisible.
		"team_api.py": 4,
		# growth_api - ONE, and it is pre-existing (AC-54 declares it).
		#
		#   `company_values_for` :193 - the tenant's own `Company Value` rows,
		#     filtered to the CALLER'S OWN company, which is read from their own
		#     Employee record two lines above. A Company Value is a policy
		#     statement, not a person, and it is the content of a step the
		#     caller is being asked to answer.
		"growth_api.py": 1,
		# inbox_api - ONE (slice 100, D41). `_part_documents`: the CALLER'S OWN open
		# Employee Document rows, filtered to `parent = who.employee`, their own Employee
		# record. Read around permissions on purpose: a child table's own read
		# rule is not what decides whether a person may see their own to-do. The part only counts
		# and titles those rows.
		"inbox_api.py": 1,
	}

	def test_ignore_permissions_is_counted_and_declared(self):
		"""AC-71 / SEC-6, first half. Not "few". None, unless declared here."""
		for name, path in _state_module_files():
			found = _code_only(path).count("ignore_permissions")
			self.assertEqual(
				found, self.IGNORE_PERMISSIONS_DECLARED.get(name, 0),
				f"{name} uses ignore_permissions {found} time(s); "
				f"{self.IGNORE_PERMISSIONS_DECLARED.get(name, 0)} are declared. "
				f"Adding one? Say here what scope it sits behind. Removing one? "
				f"Take it out of IGNORE_PERMISSIONS_DECLARED.")

	def test_that_count_can_actually_fail(self):
		"""The counter is a string count over `_code_only`, and `_code_only`
		throws away comments and strings. If it threw away too much, every file
		would read zero and this class would pass by seeing nothing."""
		self.assertGreater(sum(self.IGNORE_PERMISSIONS_DECLARED.values()), 0)
		root = os.path.dirname(os.path.abspath(alvoraa_portal.__file__))
		for name in self.IGNORE_PERMISSIONS_DECLARED:
			path = os.path.join(root, name)
			if os.path.isfile(path):
				self.assertGreater(_code_only(path).count("ignore_permissions"), 0,
				                   f"the counter cannot see {name}'s flags")

	def test_every_other_way_past_the_permission_layer_is_declared(self):
		"""AC-71 / SEC-6, second half (F7).

		The check above is a string search for one flag, and the claim on it used
		to be the much larger "these files do not bypass permissions". They do.
		`frappe.get_all`, `frappe.db.count` and `frappe.db.sql` all skip Frappe's
		own permission layer by definition, and a search for `ignore_permissions`
		walks straight past every one of them.

		Nothing leaks today: every call below sits inside the shared scope filter,
		which is explicit and fails closed. What IS lost is any extra narrowing a
		tenant has configured - a User Permission on Employee by department would
		be honoured by `frappe.get_list` and is ignored by these. That is a real
		difference and it should be a decision, not an accident.

		So the ban stays absolute for the flag, and every other route past the
		permission layer is COUNTED here. Add one and this test goes red until
		somebody writes it down. What the check proves is "no UNDECLARED bypass",
		which is what it has always actually been able to prove.
		"""
		declared = {
			# frame_api: one count of a person's own reports, to decide whether
			# they see a Team entry. No rows, no fields, one boolean.
			"frame_api.py": ("frappe.db.count",),
			# inbox_api, after slice 042 reshaped it into parts. THREE now, down
			# from six: the five counts became `frappe.get_list` through
			# `_count_rows`, because a count and its list must be the same
			# query and the list was already a get_list. What is left:
			#
			#   `_leave_contexts`   - the "2 other people are away on those
			#     days" aggregate. Under get_list a plain employee who happens
			#     to be a named approver would read 0, because they may not see
			#     a colleague's leave row, and a wrong number is worse than no
			#     number. Only the COUNT leaves the function; no name, no leave
			#     type, no row.
			#   `_part_goal_updates` - one Employee name lookup for ids that are
			#     already inside `goals_api._pending_approvals_scope`. The scope
			#     decided who; this only turns ids into names.
			#   `_part_policies`    - the caller's OWN Policy Acknowledgement
			#     rows, filtered to their own employee id. The readable policies
			#     beside it are a get_list, which is where the permission
			#     question actually is.
			# ...plus the four `frappe.qb.from_` queries in the goal-updates
			# part. They were always here; this test could not see them until
			# 044 R4 added `frappe.qb.get_query` to the watched list and the
			# blind spot became obvious. Two count them and two list them, and
			# all four take the SAME scope subquery out of the part's one filter
			# expression - which is the control, not the call.
			# +3 in slice 063: the companies whose pay rule set is on, and the
			# leave types marked leave without pay (read twice). Configuration
			# records, never a person's - the HR scope itself stays on the
			# Leave Application query, which is get_list.
			# +1 in slice 076 Part C: the first line (type, date, note) of the
			# expense claims on the page. The claims themselves came from a
			# get_list filtered to `expense_approver = the caller`; this reads
			# only the child rows of those parents, by name.
			# +2 in slice 100 (`_part_documents`): the document types HR collects from the
			# employee, then the caller's OWN open Employee Document rows (parent = their own
			# Employee record). Both only when the chase switch is on.
			# +2 in slice 188 (`_part_waiver_requests`): the waiting waive-off requests of the
			# companies the caller holds the Attendance Waiver Approver role for, then the status
			# and company of those requests' own employees. The scope is
			# `attendance_waiver.approver_companies(user)`: the role, then her Company User
			# Permissions, else her own Active Employee record's company. Not the DocType's read
			# rule, because an approver decides requests she could not otherwise list. Empty for
			# anyone without the role, and the part is then unavailable. No reason and no file
			# leaves it.
			"inbox_api.py": ("frappe.get_all",) * 11 + ("frappe.qb.from_",) * 4,
			# home_api (slice 042, re-counted for 044 R1/D6, and again when
			# Wave 4 rebased onto the fixed Wave 3). EIGHT reads and one
			# aggregate, and all but one are the CALLER'S OWN record:
			#
			#   own: Shift Assignment, Employee Checkin, Holiday, Attendance,
			#     Leave Application, Attendance Request, Individual Goal - every
			#     one filtered to `employee = the caller's own Active record`,
			#     which `_me` resolved. get_list would add nothing: a tenant
			#     cannot narrow a person out of their own attendance.
			#   `_reports` - Employee ids by `reports_to`, used only to decide
			#     which group the team card is about. No name and no field
			#     leaves it.
			#   `_presence_counts` - the team card, now two aggregates instead
			#     of a name list plus a row-per-person lookup (044 D6). The
			#     group is a condition on Employee built from
			#     `permitted_employee_filters()`, the shared scope helper: one
			#     statement counts the group, one counts today's Attendance by
			#     status, and "still to come" is the subtraction. The status is
			#     collapsed into in / away / due, so no name, no row and no
			#     leave type can reach a caller even by accident. Two
			#     `frappe.qb.get_query` (the group count and the scope subquery)
			#     and one `frappe.qb.from_`. **All three are new to this list.**
			#     They bypass the permission layer exactly as `frappe.get_all`
			#     does, and until 044 this test did not watch them, so a scope
			#     written in the query builder was an undeclared route. It is
			#     declared now.
			# **The team goal summary is gone, and with it the ninth read.**
			# It was one integer over a scope `permitted_employees()` had
			# already decided. Slice 045 turned it from a `frappe.db.count`
			# into a ninth `frappe.get_all`, because the two do not agree on a
			# negation - `get_all` writes `IFNULL(`status`,'') <> 'Cancelled'`
			# and `db.count` writes a bare `<>`, and `NULL <> 'Cancelled'` is
			# NULL in SQL, so the count dropped every goal with a NULL status
			# while the Goals screen listed it. Then the 042 review's F3
			# deleted the whole summary: the number was wrong for a second
			# reason as well, it read every permitted employee id into Python,
			# and no screen drew it. So the route is not narrowed or re-scoped
			# here - it does not exist. Nine became eight.
			#
			# `_peers` is gone: the peer group is one of the three conditions
			# `_scope_filters` returns, so it is no longer a separate read.
			#
			# The HR scope itself is never read here: it comes from
			# `permitted_employees()` and `permitted_employee_filters()`, which
			# are the shared definitions.
			"home_api.py": (("frappe.get_all",) * 8
			                + ("frappe.qb.get_query",) * 2 + ("frappe.qb.from_",)),
			# staff_api: the staff list itself and its total. Both take the same
			# filters dict, built by the shared scope helper.
			"staff_api.py": ("frappe.db.count", "frappe.get_all"),
			# Slice 194 (absent_without_leave.py). One more `frappe.get_all` (Amendment 1): the names of the companies with the
			# Absence Follow-up tick on, a list of company names and nothing about a person. Every other read is for people the scope has already chosen:
			#   `_candidates` - one `frappe.qb.get_query` (the caller's scope as a condition on Employee,
			#     built from `permitted_employee_filters()` or `reports_to = the caller`, never from an
			#     argument) and one `frappe.qb.from_` (Absent rows of those people, grouped). Nothing but
			#     employee ids leaves it.
			#   `_read` - four `frappe.get_all` (Employee, Attendance, Leave Application, Attendance
			#     Request) and, in `_read` and `_off_days`, two `frappe.db.sql` (check-in days, Holiday
			#     rows), all filtered to the ids `_candidates` returned. Only dates and statuses are read.
			# A get_list would add nothing here: it would drop a leave or a punch the caller may not see,
			# and the tile must count the day as the records say, not as the caller may read them.
			# Slice 197 (`mark_left_from_absent_list`) adds, all for the ONE person the call was asked about, after
			# `_who`'s scope condition is part of the filter: one `frappe.get_all` (Employee, the scope lookup, with
			# NO status filter), one `frappe.db.sql` (check-ins after the date), `frappe.get_all` x3
			# (Attendance, Leave Application, Attendance Request after the date) and one `frappe.db.count`
			# (people still reporting to the person). Counted from the AST scan.
			"absent_without_leave.py": (("frappe.get_all",) * 9 + ("frappe.db.sql",) * 3 + ("frappe.db.count",)
			                            + ("frappe.qb.get_query", "frappe.qb.from_")),
			# time_api (slice 043). FIVE reads, and every one of them is
			# filtered to a SINGLE employee id that `attendance_correction.
			# _subject` already decided the caller may open:
			#
			#   `_shift_card`       - today's Shift Assignment, `employee = me`.
			#   `_days_off`         - the weekly-off rows of the holiday list
			#     ERPNext says this person is on. A Holiday row holds a date and
			#     a description and says nothing about anybody.
			#   `_past_leave`       - the caller's own Leave Applications, and
			#     their own Leave Ledger Entry rows. Both `employee = me`.
			#   `_record_this_year` - the caller's own Attendance Deduction
			#     rows, `employee = me`, bounded by the financial year and
			#     capped, with the cap declared in the payload.
			#
			# `get_list` would add nothing to any of them: a tenant cannot
			# narrow a person out of their own attendance, and these are only
			# ever reached on the `is_self` branch. The month calendar itself
			# is `attendance_correction`'s, which uses `frappe.get_list`
			# throughout and is not this file.
			"time_api.py": ("frappe.get_all",) * 5,
			# team_api (slice 045). SEVEN - four reads and three counts, and
			# every one of them takes `covered_conditions` or
			# `_own_scope_filters`, the file's own scope helpers, which always
			# carry `status = Active` and can never return an empty filter
			# (`test_no_wave_four_helper_can_return_an_empty_filter`):
			#
			#   `_section` - the rows of one section (`frappe.get_all`) and its
			#     totals. THREE counts, not one, because the direct reports are
			#     subtracted from the covered total using two equalities rather
			#     than a `reports_to != me` the two query paths disagree about
			#     on NULL. That defect drew nine cards under a heading of four.
			#   `relationship` - one existence check with `limit=1, pluck=name`.
			#     No field leaves it; the answer is a boolean.
			#   `get_team` - one read for the whole drawn page instead of a
			#     `relationship()` per row, which would be an N+1 at fifty
			#     reports. Filtered to names already drawn.
			"team_api.py": ("frappe.get_all",) * 4 + ("frappe.db.count",) * 3,
			# growth_api (slice 045). FIVE reads, and four of the five are the
			# CALLER'S OWN record - there is no `employee` argument anywhere on
			# the Growth panel, so there is nobody else to ask about:
			#
			#   `company_values_for` - the tenant's active Company Values for
			#     the caller's own company. A policy statement, not a person.
			#   `running_cycles`     - the tenant's open Appraisal Cycles. A
			#     date window, not a person.
			#   `_pending_for`       - the caller's own pending goal updates.
			#   `get_growth` x2      - the caller's own Individual Goals and
			#     their KPI rows.
			#
			# `get_list` would add nothing to the own-record four: a tenant
			# cannot narrow a person out of their own goals.
			"growth_api.py": ("frappe.get_all",) * 5,
		}
		# `frappe.qb.get_query` and `frappe.qb.from_` join the list in 044.
		# A query written in the query builder skips Frappe's permission layer
		# just as `frappe.get_all` does, and this test used to walk past every
		# one of them - so "no undeclared bypass" was not true for the four in
		# the Inbox's goal-updates part. It is true now.
		watched = ("frappe.get_all", "frappe.db.get_all", "frappe.db.count",
		           "frappe.db.sql", "frappe.db.sql_list", "frappe.db.multisql",
		           "frappe.qb.get_query", "frappe.qb.from_")

		for name, path in _state_module_files():
			found = []
			for node in ast.walk(ast.parse(_source(path))):
				if not isinstance(node, ast.Call):
					continue
				dotted = _dotted_name(node.func)
				if dotted in watched:
					found.append(dotted)
			self.assertEqual(
				sorted(found), sorted(declared.get(name, ())),
				f"{name}: the calls that get past Frappe's permission layer are not the "
				f"ones declared in this test. Found {sorted(found)}. If you added one, "
				f"say here why the scope filter around it is enough - or use "
				f"frappe.get_list, which honours a tenant's own User Permissions.")
