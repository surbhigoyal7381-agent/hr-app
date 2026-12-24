"""Slice 208 (ALV-793): independent tests. A leaver's seat shows as empty, and a joiner fills it.

These go through what each screen and route calls (Desk save, Data Import, the slice-197 press,
the chart, the Positions table, the headline figures, "my view"), not through the helpers alone.
Every person is made up. Kept in alvoraa_portal because CI runs this app's tests.

Tests whose name begins `test_today_` record what the product does now where the owner has not
decided, or where it is a known limit. They are not proof that the behaviour is wanted.
"""

from unittest import mock

import frappe
from frappe.utils import add_days, nowdate

import hrms.alvoraa_org_structure.api as api
import hrms.alvoraa_org_structure.metrics as metrics
import hrms.alvoraa_org_structure.register as register
from alvoraa_portal.tests.test_leaver_seat_208 import Seat208
from hrms.alvoraa_org_structure.tests.test_org_structure import _company, _gender

ASSIGNMENT = register.ASSIGNMENT
POSITION = register.POSITION
PAST = add_days(nowdate(), -3)


class QA208(Seat208):
	def login(self, local, role="Employee", **emp):
		"""A made-up login with an Employee record. Returns (user, employee)."""
		email = "zq208.%s@example.com" % local
		if not frappe.db.exists("User", email):
			u = frappe.get_doc({"doctype": "User", "email": email, "first_name": "Zq208" + local,
			                    "send_welcome_email": 0}).insert(ignore_permissions=True)
			self._cleanup.append(("User", u.name))
		name = self.emp("Zq208" + local, user_id=email, **emp)
		frappe.get_doc("User", email).add_roles(role)
		frappe.db.commit()
		return email, name

	def as_user(self, user, fn, *a, **kw):
		frappe.local._alvoraa_positions_kept = {}
		frappe.local._alvoraa_leads = {}
		frappe.set_user(user)
		try:
			return fn(*a, **kw)
		finally:
			frappe.set_user("Administrator")
			frappe.local._alvoraa_positions_kept = {}
			frappe.local._alvoraa_leads = {}

	def desk_save(self, user, employee, **changes):
		"""The Desk Save button: frappe.desk.form.save.savedocs with strings, as the form sends it."""
		from frappe.desk.form.save import savedocs

		doc = frappe.get_doc("Employee", employee).as_dict(convert_dates_to_str=True)
		doc.update(changes)
		frappe.local.response = frappe._dict(docs=[])
		self.as_user(user, savedocs, frappe.as_json(doc), "Save")

	def to_date(self, employee):
		return [str(r.to_date) if r.to_date else None for r in self.links(employee)]

	def row(self, table, position):
		return next(r for r in table["rows"] if r["id"] == position)

	def node(self, nodes, position):
		return next(n for n in nodes if n["id"] == position)


class TestEveryScreenShowsTheSeatEmpty(QA208):
	def setUp(self):
		super().setUp()
		self.top = self.pos("QA Area Head 208", seats=1)
		self.seat = self.pos("QA Store Manager 208", parent=self.top.name, seats=1)
		self.below = self.pos("QA Counter 208", parent=self.seat.name, seats=1)
		# HR Manager as well as HR User: the Positions page is closed to HR User unless a tenant opens it
		self.hr = self.hr_user("scope194.qa208hr@example.com")
		frappe.get_doc("User", self.hr).add_roles("HR Manager")
		self.boss_user, self.boss = self.login("boss")
		self.leaver = self.emp("Zq208Leaver")
		self.peer_user, self.peer = self.login("floor")
		self.assign(self.boss, self.top.name)
		self.assign(self.leaver, self.seat.name)
		self.assign(self.peer, self.below.name)

	def screens(self):
		table = self.as_user(self.hr, register.position_table)
		chart = self.as_user(self.hr, api.get_children, parent=self.top.name, company=_company())
		head = self.as_user(self.hr, metrics.org_health)["headline"]
		team = self.as_user(self.boss_user, api.my_view)["team"]
		return (self.row(table, self.seat.name), self.node(chart, self.seat.name), head,
		        next(t for t in team if t["position"] == self.seat.name))

	def test_mark_left_on_the_desk_form_empties_the_seat_on_every_screen(self):
		row, node, head, team = self.screens()
		# control: before, the seat is full everywhere
		self.assertEqual((row["filled"], row["open"], node["vacancy"], team["open"]), (1.0, 0.0, 0.0, 0.0))
		filled, vacant = head["seats_filled"], head["seats_vacant"]

		self.desk_save(self.hr, self.leaver, status="Left", relieving_date=PAST)

		row, node, head, team = self.screens()
		self.assertEqual((row["filled"], row["open"], row["people"]), (0.0, 1.0, []))
		self.assertEqual((node["filled"], node["vacancy"], node["people"]), (0, 1.0, []))
		self.assertEqual((head["seats_filled"], head["seats_vacant"]), (filled - 1, vacant + 1))
		self.assertEqual((team["people"], team["open"]), ([], 1.0))
		self.assertNotIn("Zq208Leaver", frappe.as_json([row, node, team]))

	def test_a_day_before_the_last_day_still_shows_them_on_the_table_and_the_chart(self):
		self.desk_save(self.hr, self.leaver, status="Left", relieving_date=PAST)
		day = add_days(PAST, -1)
		table = self.as_user(self.hr, register.position_table, as_at=day)
		chart = self.as_user(self.hr, api.get_children, parent=self.top.name, company=_company(), as_at=day)
		self.assertEqual([p["employee"] for p in self.row(table, self.seat.name)["people"]], [self.leaver])
		self.assertEqual([p["employee"] for p in self.node(chart, self.seat.name)["people"]], [self.leaver])
		# and on the last day itself
		table = self.as_user(self.hr, register.position_table, as_at=PAST)
		self.assertEqual(self.row(table, self.seat.name)["filled"], 1.0)

	def test_an_ordinary_employee_gets_no_vacancy_count_from_the_chart_and_no_table_or_figures(self):
		self.desk_save(self.hr, self.leaver, status="Left", relieving_date=PAST)
		for fn in (register.position_table, metrics.org_health):
			with self.assertRaises(frappe.PermissionError):
				self.as_user(self.peer_user, fn)
		try:
			chart = self.as_user(self.peer_user, api.get_children, parent=self.seat.name, company=_company())
		except frappe.PermissionError:
			chart = []
		for n in chart:
			self.assertNotIn("vacancy", n)
		view = self.as_user(self.peer_user, api.my_view)
		self.assertNotIn("Zq208Leaver", frappe.as_json(view))

	def test_today_a_manager_who_is_not_hr_does_see_the_seat_tagged_vacant(self):
		"""Existing rule, unchanged by this slice, but now reached by every leaver: anybody with reach
		is sent the "Vacant" tag and the open count. Recorded for the owner (decision 4)."""
		self.desk_save(self.hr, self.leaver, status="Left", relieving_date=PAST)
		tree = self.as_user(self.boss_user, api.subtree, root=self.top.name, depth=2)
		child = next(c for c in tree["children"] if c["id"] == self.seat.name)
		self.assertEqual(child["open"], 1.0)
		self.assertIn("vacant", [f["code"] for f in child["flags"]])

	def test_the_replacement_is_refused_while_the_leaver_sits_and_accepted_after(self):
		sunita = self.emp("Zq208New")
		frappe.db.savepoint("qa208")
		with self.assertRaisesRegex(frappe.ValidationError, "would be filled"):
			self.as_user(self.hr, register.assign_person, position=self.seat.name, employee=sunita)
		frappe.db.rollback(save_point="qa208")       # as the failed request would
		self.desk_save(self.hr, self.leaver, status="Left", relieving_date=PAST)
		self.as_user(self.hr, register.assign_person, position=self.seat.name, employee=sunita)
		self.assertEqual([p["employee"] for p in api._people_in(self.seat.name, nowdate())], [sunita])


class TestTheRoutesThatMarkSomeoneLeft(QA208):
	def setUp(self):
		super().setUp()
		self.seat = self.pos("QA Route Seat 208", seats=1)
		self.anil = self.emp("Zq208Anil")
		self.link = self.assign(self.anil, self.seat.name, from_date="2026-01-01")

	def trace(self):
		"""Everything a stored future date could have been written into."""
		return (
			frappe.db.get_value(ASSIGNMENT, self.link.name, ["to_date", "modified"]),
			frappe.db.count("Version", {"ref_doctype": ASSIGNMENT}),
			frappe.db.count("Comment", {"reference_doctype": ASSIGNMENT}),
			frappe.db.count("Comment", {"reference_doctype": POSITION}),
			frappe.db.count("Error Log"),
			frappe.db.count("Deleted Document", {"deleted_doctype": ASSIGNMENT}),
		)

	def test_data_import_update_row_frees_the_seat(self):
		from frappe.core.doctype.data_import.importer import Importer

		di = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "Employee",
		                     "import_type": "Update Existing Records"})
		di.name = "zq208-import"
		imp = Importer.__new__(Importer)
		imp.doctype, imp.data_import, imp.import_type = "Employee", di, di.import_type
		imp.update_record(frappe._dict(name=self.anil, status="Left", relieving_date=PAST))
		self.assertEqual(self.to_date(self.anil), [PAST])

	def test_data_import_insert_of_a_person_already_left_saves_and_makes_no_seat(self):
		from frappe.core.doctype.data_import.importer import Importer

		di = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "Employee",
		                     "import_type": "Insert New Records"})
		di.name = "zq208-import"
		imp = Importer.__new__(Importer)
		imp.doctype, imp.data_import, imp.import_type = "Employee", di, di.import_type
		errors = frappe.db.count("Error Log")
		made = imp.insert_record(frappe._dict(
			first_name="Zq208Old", company=_company(), gender=_gender(), date_of_birth="1990-01-01",
			date_of_joining="2020-01-01", status="Left", relieving_date=PAST))
		self._people.append(made.name)
		self.assertEqual(self.links(made.name), [])
		self.assertEqual(frappe.db.count("Error Log"), errors)

	def test_today_a_direct_database_write_does_not_free_the_seat(self):
		"""db.set_value runs no hook. Employee Transfer uses this kind of write."""
		frappe.db.set_value("Employee", self.anil, {"status": "Left", "relieving_date": PAST})
		self.assertEqual(self.to_date(self.anil), [None])
		# and the way out: the call the nightly job will make
		register.free_seats(self.anil)
		self.assertEqual(self.to_date(self.anil), [PAST])

	def test_desk_refuses_left_with_no_last_day(self):
		"""Control: from a screen, "no last day" cannot happen, so that rule serves only direct writes."""
		doc = frappe.get_doc("Employee", self.anil)
		doc.status, doc.relieving_date = "Left", None
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def _leave_later(self, last_day):
		logger = mock.MagicMock()
		before = self.trace()
		with mock.patch.object(frappe, "logger", return_value=logger):
			self.desk_save("Administrator", self.anil, status="Left", relieving_date=last_day)
		self.assertEqual(frappe.db.get_value("Employee", self.anil, "status"), "Left")
		self.assertEqual(self.trace(), before)
		self.assertNotIn(last_day, str(logger.mock_calls))

	def test_a_last_day_next_week_leaves_no_trace_on_the_seat(self):
		self._leave_later(add_days(nowdate(), 7))

	def test_a_last_day_of_today_leaves_no_trace_on_the_seat(self):
		self._leave_later(nowdate())

	def test_today_a_future_leaver_is_still_drawn_after_the_day_until_something_calls_free_seats(self):
		"""Slice 208 alone: the date passes, an ordinary save does not free the seat."""
		self.desk_save("Administrator", self.anil, status="Left", relieving_date=add_days(nowdate(), 2))
		with mock.patch.object(register, "nowdate", return_value=add_days(nowdate(), 5)):
			doc = frappe.get_doc("Employee", self.anil)
			doc.first_name = "Zq208AnilB"
			doc.save()
			self.assertEqual(self.to_date(self.anil), [None])
			# the nightly job's call, after the day
			out = register.free_seats(self.anil)
		self.assertEqual(out["ended"], 1)
		self.assertEqual(self.to_date(self.anil), [add_days(nowdate(), 2)])

	def test_inactive_then_left_frees_the_seat(self):
		self.desk_save("Administrator", self.anil, status="Inactive")
		self.assertEqual(self.to_date(self.anil), [None])
		self.desk_save("Administrator", self.anil, status="Left", relieving_date=PAST)
		self.assertEqual(self.to_date(self.anil), [PAST])

	def test_left_again_after_coming_back_ends_the_new_seat_and_leaves_the_old_history(self):
		first_end = add_days(nowdate(), -30)
		self.desk_save("Administrator", self.anil, status="Left", relieving_date=first_end)
		self.desk_save("Administrator", self.anil, status="Active", relieving_date=None)
		other = self.pos("QA Second Seat 208", seats=1)
		self.assign(self.anil, other.name, from_date=add_days(nowdate(), -20))
		self.desk_save("Administrator", self.anil, status="Left", relieving_date=PAST)
		by = {r.position: str(r.to_date) for r in self.links(self.anil)}
		self.assertEqual(by, {self.seat.name: first_end, other.name: PAST})

	def test_the_call_on_a_rehired_person_with_an_old_last_day_spares_the_new_seat(self):
		"""The nightly job contract: Active again, relieving_date never cleared."""
		old = add_days(nowdate(), -100)
		frappe.db.set_value(ASSIGNMENT, self.link.name, "to_date", old)
		other = self.pos("QA Second Seat 208", seats=1)
		self.assign(self.anil, other.name, from_date=add_days(nowdate(), -10))
		frappe.db.set_value("Employee", self.anil, "relieving_date", old)
		out = register.free_seats(self.anil)
		self.assertEqual((out["ended"], out["deleted"]), (0, 0))
		self.assertEqual({r.position: r.to_date for r in self.links(self.anil)}[other.name], None)

	def test_none_of_the_seat_functions_can_be_called_from_a_browser(self):
		from frappe.handler import execute_cmd, run_doc_method

		for cmd in ("free_seats", "_end", "free_seats_of_leaver"):
			frappe.local.form_dict = frappe._dict(employee=self.anil, last_day=PAST)
			with mock.patch.object(frappe.local, "request", frappe._dict(method="POST"), create=True):
				with self.assertRaises(frappe.PermissionError, msg=cmd):
					execute_cmd("hrms.alvoraa_org_structure.register." + cmd)
		for dt, dn, method in (("Employee", self.anil, "free_seats_of_leaver"),
		                       (ASSIGNMENT, self.link.name, "free_seats")):
			with self.assertRaises(Exception, msg=method):
				run_doc_method(method=method, dt=dt, dn=dn)
		frappe.local.form_dict = frappe._dict()
		self.assertEqual(self.to_date(self.anil), [None])


class TestCoverAndApprovals(QA208):
	def setUp(self):
		super().setUp()
		self.seat = self.pos("QA Cover Boss 208", seats=2)     # one for the holder, one for the cover
		self.team = self.pos("QA Cover Team 208", parent=self.seat.name, seats=1)
		self.holder = self.emp("Zq208Holder")
		self.old_user, _n = self.login("oldappr")
		self.cover_user, self.cover = self.login("cover")
		self.under = self.emp("Zq208Under", leave_approver=self.old_user, expense_approver=self.old_user)
		self.assign(self.holder, self.seat.name)
		self.assign(self.under, self.team.name)

	def approvers(self):
		return tuple(frappe.db.get_value("Employee", self.under, ["leave_approver", "expense_approver"]))

	def acting(self, **kw):
		kw.setdefault("from_date", add_days(nowdate(), -5))
		return self.assign(self.cover, self.seat.name, assignment_type="Acting", delegate_authority=1,
		                   covering_for=self.holder, to_date=add_days(nowdate(), 30), **kw)

	def test_the_covering_person_leaves_and_the_approvals_go_back(self):
		self.acting()
		self.assertEqual(self.approvers(), (self.cover_user, self.cover_user), "control: handed over")
		self.desk_save("Administrator", self.cover, status="Left", relieving_date=PAST)
		self.assertEqual(self.approvers(), (self.old_user, self.old_user))

	def test_a_cover_that_began_after_the_last_day_is_removed_and_the_approvals_go_back(self):
		self.acting(from_date=add_days(nowdate(), -1))
		self.assertEqual(self.approvers(), (self.cover_user, self.cover_user), "control: handed over")
		self.desk_save("Administrator", self.cover, status="Left", relieving_date=PAST)
		self.assertEqual(self.links(self.cover), [])
		self.assertEqual(self.approvers(), (self.old_user, self.old_user))

	def test_today_the_person_being_covered_leaves_and_the_cover_carries_on(self):
		self.acting()
		self.desk_save("Administrator", self.holder, status="Left", relieving_date=PAST)
		self.assertEqual(self.to_date(self.holder), [PAST])
		self.assertEqual(self.to_date(self.cover), [add_days(nowdate(), 30)])
		self.assertEqual(self.approvers(), (self.cover_user, self.cover_user))


class TestJoiners(QA208):
	def seat(self, title, seats=1, **kw):
		kw.setdefault("designation", self.role)
		kw.setdefault("branch", self.here)
		return self.pos(title, seats=seats, **kw)

	def joiner(self, name="Zq208Joiner", **kw):
		kw.setdefault("designation", self.role)
		kw.setdefault("branch", self.here)
		kw.setdefault("joined", nowdate())
		return self.emp(name, **kw)

	def test_an_hr_user_with_no_right_on_positions_adds_a_joiner_who_is_seated(self):
		seat = self.seat("QA Store Manager 208")
		user = self.hr_user("scope194.qa208join@example.com")
		self.assertFalse(frappe.has_permission(POSITION, "write", user=user))
		made = self.as_user(user, lambda: frappe.get_doc({
			"doctype": "Employee", "first_name": "Zq208ByHr", "company": _company(), "gender": _gender(),
			"date_of_birth": "1990-01-01", "date_of_joining": nowdate(), "status": "Active",
			"designation": self.role, "branch": self.here}).insert())
		self._people.append(made.name)
		self.assertEqual([r.position for r in self.links(made.name)], [seat.name])

	def test_a_data_import_row_for_a_joiner_is_seated(self):
		from frappe.core.doctype.data_import.importer import Importer

		seat = self.seat("QA Store Manager 208")
		di = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "Employee",
		                     "import_type": "Insert New Records"})
		di.name = "zq208-import"
		imp = Importer.__new__(Importer)
		imp.doctype, imp.data_import, imp.import_type = "Employee", di, di.import_type
		made = imp.insert_record(frappe._dict(
			first_name="Zq208Imported", company=_company(), gender=_gender(), date_of_birth="1990-01-01",
			date_of_joining=nowdate(), status="Active", designation=self.role, branch=self.here))
		self._people.append(made.name)
		self.assertEqual([r.position for r in self.links(made.name)], [seat.name])

	def test_a_seat_of_another_company_is_never_taken(self):
		# Only the company field is moved: making a real second Company would change what
		# `_company()` returns for every test module that runs after this one.
		seat = self.pos("QA Other Co Seat 208", designation=self.role, branch=self.here)
		frappe.db.set_value(POSITION, seat.name, "company", "Zq208 Another Company")
		self.pos("QA Own Co Cashier 208", designation=self.other_role, branch=self.here)
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_joiner_with_no_department_and_two_department_seats_waits(self):
		self.seat("QA SM Sales 208", department=self.dept("Zq208 Sales"))
		self.seat("QA SM Office 208", department=self.dept("Zq208 Office"))
		self.assertEqual(self.links(self.joiner()), [])

	def test_today_a_joiner_with_a_department_is_not_put_in_a_seat_that_has_none(self):
		self.seat("QA SM Ambala 208")
		self.assertEqual(self.links(self.joiner(department=self.dept("Zq208 Sales"))), [])

	def test_a_manager_seat_waits_for_hr(self):
		"""Owner, 24 Dec 2026: HR seats manager seats by hand. Was `..is_filled_by_itself` (changed
		because the decision changed, not to make it pass)."""
		boss = self.seat("QA SM Boss 208")
		under = self.pos("QA Under 208", parent=boss.name, designation=self.other_role, branch=self.here)
		self.assign(self.emp("Zq208Under"), under.name)
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_seat_with_a_dotted_line_pointing_at_it_waits_for_hr(self):
		"""Owner, 24 Dec 2026. The old test drew the line the other way round (the seat as `from`),
		which is an ordinary seat; kept below as a control. The risk is the seat a line points AT:
		its holder owes the feedback (`dotted_line.dotted_line_managers`)."""
		seat = self.seat("QA SM Dotted 208")
		below = self.pos("QA Function Report 208", designation=self.other_role, branch=self.here)
		line = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": below.name,
		                       "to_position": seat.name, "line_type": "Functional",
		                       "from_date": "2026-01-01"}).insert(ignore_permissions=True)
		self.assertTrue(line.name)
		self.assertEqual(self.links(self.joiner()), [])

	def test_a_seat_with_a_dotted_line_going_out_of_it_is_filled_by_itself(self):
		seat = self.seat("QA SM Out 208")
		boss = self.pos("QA Function Head 208", designation=self.other_role, branch=self.here)
		line = frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": seat.name,
		                       "to_position": boss.name, "line_type": "Functional",
		                       "from_date": "2026-01-01"}).insert(ignore_permissions=True)
		self.assertTrue(line.name)
		self.assertEqual([r.position for r in self.links(self.joiner())], [seat.name])

	def test_two_joiners_entered_ahead_never_overfill_a_one_place_seat(self):
		"""The one who starts later is entered first. Every day must have at most one person."""
		seat = self.seat("QA SM Ambala 208")
		self.joiner("Zq208Later", joined=add_days(nowdate(), 20))
		self.joiner("Zq208Sooner", joined=add_days(nowdate(), 10))
		self.assertLessEqual(len(api._people_in(seat.name, add_days(nowdate(), 25))), 1)

	def test_an_inactive_new_record_is_not_seated(self):
		self.seat("QA SM Ambala 208")
		self.assertEqual(self.links(self._inactive()), [])

	def _inactive(self):
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": "Zq208Idle", "company": _company(), "gender": _gender(),
			"date_of_birth": "1990-01-01", "date_of_joining": nowdate(), "status": "Inactive",
			"designation": self.role, "branch": self.here}).insert(ignore_permissions=True)
		self._people.append(doc.name)
		return doc.name


class TestCostAndCache(QA208):
	"""The hook runs on EVERY Employee save and insert."""

	def queries(self, fn):
		real, seen = frappe.db.sql, []

		def counting(*a, **kw):
			seen.append(1)
			return real(*a, **kw)

		with mock.patch.object(frappe.db, "sql", side_effect=counting):
			fn()
		return len(seen)

	def save_queries(self, employee, without_slice):
		doc = frappe.get_doc("Employee", employee)
		doc.cell_number = "90000%05d" % (10 if without_slice else 20)
		if without_slice:
			with mock.patch.object(register, "free_seats_of_leaver", lambda *a, **kw: None):
				return self.queries(doc.save)
		return self.queries(doc.save)

	def test_an_ordinary_save_costs_no_extra_query_even_for_a_left_person(self):
		seat = self.pos("QA Cost Seat 208", seats=1)
		anil = self.emp("Zq208Cost")
		self.assign(anil, seat.name)
		for state in ("Active", "Left"):
			if state == "Left":
				self.desk_save("Administrator", anil, status="Left", relieving_date=PAST)
			self.save_queries(anil, False)        # warm the caches
			with mock.patch.object(register, "free_seats", wraps=register.free_seats) as called:
				after = self.save_queries(anil, False)
			self.assertFalse(called.called, state)
			self.assertEqual(after, self.save_queries(anil, True), state)

	def test_marking_left_clears_no_more_cache_than_an_employee_save_already_does(self):
		"""ALV-724: an Employee save once wiped the whole site cache."""
		seat = self.pos("QA Cost Seat 208", seats=1)

		def clears(with_seat, without_slice):
			person = self.emp("Zq208Cache%d%d" % (with_seat, without_slice))
			if with_seat:
				self.assign(person, self.pos("QA Cache %d%d" % (with_seat, without_slice)).name)
			doc = frappe.get_doc("Employee", person)
			doc.status, doc.relieving_date = "Left", PAST
			calls = []
			with mock.patch.object(frappe, "clear_cache", side_effect=lambda *a, **kw: calls.append((a, tuple(kw)))):
				if without_slice:
					with mock.patch.object(register, "free_seats_of_leaver", lambda *a, **kw: None):
						doc.save()
				else:
					doc.save()
			return len(calls)

		self.assertTrue(seat)
		self.assertEqual(clears(1, 0), clears(1, 1))


class TestRoundTwoJoiners(QA208):
	"""Edges of the two fixes: who counts as "already in the seat", and which seats wait for HR."""

	def seat(self, title, seats=1):
		return self.pos(title, seats=seats, designation=self.role, branch=self.here)

	def joiner(self, name="Zq208Joiner", joined=None):
		return self.emp(name, designation=self.role, branch=self.here, joined=joined or nowdate())

	def test_a_place_that_is_free_before_the_joining_day_is_not_counted(self):
		seat = self.seat("QA R2 Free 208")
		gone = self.emp("Zq208Gone")
		self.assign(gone, seat.name, to_date=add_days(nowdate(), 5))
		self.assertEqual([r.position for r in self.links(self.joiner(joined=add_days(nowdate(), 6)))], [seat.name])

	def test_a_place_still_held_on_the_joining_day_is_counted(self):
		seat = self.seat("QA R2 Held 208")
		self.assign(self.emp("Zq208Sitting"), seat.name, to_date=add_days(nowdate(), 5))
		self.assertEqual(self.links(self.joiner(joined=add_days(nowdate(), 5))), [])

	def test_today_a_reporting_line_that_has_ended_still_keeps_the_seat_for_hr(self):
		"""Dates on the line are not read. The dotted-line feedback code does read them."""
		seat = self.seat("QA R2 Ended Line 208")
		below = self.pos("QA R2 Below 208", designation=self.other_role, branch=self.here)
		frappe.get_doc({"doctype": "Alvoraa Reporting Line", "from_position": below.name,
		                "to_position": seat.name, "line_type": "Functional", "from_date": "2024-01-01",
		                "to_date": "2024-12-31"}).insert(ignore_permissions=True)
		self.assertEqual(self.links(self.joiner()), [])

	def test_today_a_seat_whose_only_report_is_closed_still_waits_for_hr(self):
		seat = self.seat("QA R2 Closed Child 208")
		self.pos("QA R2 Gone Child 208", parent=seat.name, designation=self.other_role, branch=self.here,
		         status="Closed")
		self.assertEqual(self.links(self.joiner()), [])

	def test_today_hr_can_still_fill_a_one_place_seat_twice_by_hand(self):
		"""Old, on origin/dev too: the over-fill check counts who is in the seat TODAY only."""
		seat = self.seat("QA R2 By Hand 208")
		later, now = self.emp("Zq208Later"), self.emp("Zq208Now")
		hr = self.hr_user("scope194.qa208r2@example.com")
		frappe.get_doc("User", hr).add_roles("HR Manager")
		self.as_user(hr, register.assign_person, position=seat.name, employee=later,
		             from_date=add_days(nowdate(), 20))
		self.as_user(hr, register.assign_person, position=seat.name, employee=now)
		self.assertEqual(len(api._people_in(seat.name, add_days(nowdate(), 25))), 2)
