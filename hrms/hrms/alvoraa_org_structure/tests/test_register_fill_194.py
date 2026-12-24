"""Filling a seat: who is in it, who could be, and advertising it.

Kept apart from `test_register_194.py`, which is about who may read and change
the SHAPE of the organisation. This file is about who is IN it, and the two
carry different risk: creating a seat draws a box, while putting somebody in
one can rewrite whose approval that employee needs for their leave and their
expenses. That is why `delegate_authority` is never implied and is tested here
twice - off when nobody asked, on only when somebody did.

"Internal" and "external" mean two different things and neither is a guess:

  internal - picking somebody already in the company who suits the role
             (`candidates_for` then `assign_person`)
  external - a Frappe HR job opening, on the careers page or not yet

Surbhi settled that on 15 October 2026: "internal job posting means the
selection of an employee suitable for that role within the company".
"""

import frappe
from frappe.utils import add_days, nowdate

from hrms.alvoraa_org_structure import register
from hrms.alvoraa_org_structure.tests.test_register_194 import RegisterCase


def _designation():
	"""A job role that exists on this site.

	Job Opening requires one, and a position needs it before it can be
	advertised. Made rather than assumed, because a bench built by
	`bench install-app` carries no designations.
	"""
	name = "Org Fill Test Role"
	if not frappe.db.exists("Designation", name):
		frappe.get_doc({"doctype": "Designation",
		                "designation_name": name}).insert(ignore_permissions=True)
	return name


class FillCase(RegisterCase):
	# These run as Administrator, whom Frappe lets do everything.

	def as_somebody_who_may_not_edit(self):
		"""An HR User, whose only row here is Read (see RegisterCase)."""
		frappe.set_user(self.hr_user("fill061.noedit@example.com"))

	def role_of(self, seat):
		return frappe.db.get_value("Alvoraa Position", seat, "designation")

	def seat_row(self, seat):
		rows = register.position_table()["rows"]
		return [r for r in rows if r["id"] == seat][0]


class TestPuttingSomebodyInASeat(FillCase):
	def setUp(self):
		super().setUp()
		self.seat = self.pos("Counter Staff", seats=1).name
		self.who = self.person("Fillable")

	def test_somebody_can_be_put_in_a_seat(self):
		register.assign_person(self.seat, self.who)
		row = self.seat_row(self.seat)
		self.assertEqual([p["name"] for p in row["people"]], ["Fillable"])
		self.assertEqual(row["open"], 0)

	def test_half_a_person_leaves_half_the_seat_open(self):
		"""Part time, which is the whole reason a share is a percentage and
		not a headcount."""
		register.assign_person(self.seat, self.who, weight=50)
		row = self.seat_row(self.seat)
		self.assertEqual(row["filled"], 0.5)
		self.assertEqual(row["open"], 0.5)

	def test_two_halves_fill_one_seat(self):
		register.assign_person(self.seat, self.who, weight=50)
		register.assign_person(self.seat, self.person("Other Half"), weight=50)
		self.assertEqual(self.seat_row(self.seat)["open"], 0)

	def test_a_share_outside_one_and_a_hundred_is_refused(self):
		for bad in (0, -10, 101):
			with self.assertRaises(frappe.ValidationError):
				register.assign_person(self.seat, self.who, weight=bad)

	def test_cover_with_no_end_date_is_refused(self):
		"""How "acting" quietly becomes permanent. The chart flags it months
		later; refusing at the source costs nothing and is kinder."""
		with self.assertRaises(frappe.ValidationError):
			register.assign_person(self.seat, self.who, assignment_type="Acting")

	def test_cover_with_an_end_date_is_allowed_and_reads_as_covering(self):
		register.assign_person(self.seat, self.who, assignment_type="Acting",
		                       to_date=add_days(nowdate(), 30))
		person = self.seat_row(self.seat)["people"][0]
		self.assertTrue(person["covering"])
		self.assertEqual(person["type"], "Acting")

	def test_a_kind_of_assignment_nobody_has_heard_of_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			register.assign_person(self.seat, self.who,
			                       assignment_type="Sort Of In Charge")

	def test_delegate_authority_is_off_unless_it_is_asked_for(self):
		"""It rewrites who approves that employee's leave and expenses. Done
		from a screen about org structure, nobody would look for it there
		afterwards - so it is never a side effect of adding a person."""
		got = register.assign_person(self.seat, self.who)
		self.assertEqual(frappe.db.get_value(register.ASSIGNMENT, got["name"],
		                                     "delegate_authority"), 0)

	def test_it_can_still_be_asked_for_explicitly(self):
		got = register.assign_person(self.seat, self.who, delegate_authority=1)
		self.assertEqual(frappe.db.get_value(register.ASSIGNMENT, got["name"],
		                                     "delegate_authority"), 1)

	def test_somebody_who_may_not_edit_cannot_fill_a_seat(self):
		self.as_somebody_who_may_not_edit()
		with self.assertRaises(frappe.PermissionError):
			register.assign_person(self.seat, self.who)

	def test_ending_an_assignment_keeps_the_record(self):
		"""Ended, never deleted. "Who was running Ambala in October" has to
		stay answerable a year later, and deleting erases that it was ever
		anybody."""
		# Started in the past, ended later. Leaving the start to default would
		# make it today, and a leaving date in the past is then correctly
		# refused by the rule the next test proves.
		got = register.assign_person(self.seat, self.who, from_date="2026-01-01")
		register.end_assignment(got["name"], on_date="2026-06-30")
		self.assertTrue(frappe.db.exists(register.ASSIGNMENT, got["name"]))
		# Out FROM the 30th, so the 29th was the last day they held it. The two
		# are one day apart on purpose; see `end_assignment`.
		self.assertEqual(str(frappe.db.get_value(register.ASSIGNMENT,
		                                         got["name"], "to_date")),
		                 "2026-06-29")

	def test_somebody_cannot_leave_a_seat_before_they_were_in_it(self):
		got = register.assign_person(self.seat, self.who, from_date="2026-05-01")
		with self.assertRaises(frappe.ValidationError):
			register.end_assignment(got["name"], on_date="2026-04-01")

	def test_the_seat_is_empty_the_same_day_somebody_is_taken_out(self):
		"""THE BUG THIS EXISTS FOR. Surbhi, 15 Oct 2026: "currently the take out
		is not doing anything... the seat should be shown empty".

		It was writing today as the last day held, and every reader keeps a
		person whose last day has not yet passed. So the click worked, the
		record changed, and the screen stayed exactly the same until midnight -
		indistinguishable from a button wired to nothing.
		"""
		got = register.assign_person(self.seat, self.who, from_date="2026-01-01")

		before = self._seat_row()
		self.assertEqual(len(before["people"]), 1,
		                 "they should be in the seat to begin with")

		register.end_assignment(got["name"])        # out from today

		after = self._seat_row()
		self.assertEqual(after["people"], [],
		                 "the seat must read as empty the same day, not tomorrow")
		self.assertEqual(after["open"], after["seats"],
		                 "and the whole seat must read as open again")

	def test_taking_somebody_out_the_day_they_went_in_is_refused(self):
		"""Otherwise `db_set` writes to_date before from_date - which the
		doctype itself forbids - and the next person to open the form gets the
		error instead of whoever caused it."""
		got = register.assign_person(self.seat, self.who)   # from today
		with self.assertRaises(frappe.ValidationError):
			register.end_assignment(got["name"])            # out from today

	def _seat_row(self):
		table = register.position_table()
		return [r for r in table["rows"] if r["id"] == self.seat][0]


class TestFillingItFromInside(FillCase):
	def setUp(self):
		super().setUp()
		self.seat = self.pos("Cashier", seats=1,
		                     designation=_designation()).name

	def _same_role(self, name):
		who = self.person(name)
		frappe.db.set_value("Employee", who, "designation", self.role_of(self.seat))
		return who

	def test_it_offers_people_already_doing_that_job(self):
		self._same_role("Already A Cashier")
		names = [r["name"] for r in register.candidates_for(self.seat)["rows"]]
		self.assertIn("Already A Cashier", names)

	def test_it_says_how_much_of_each_person_is_already_committed(self):
		"""The fact somebody needs and cannot get anywhere else. At the first
		tenant every employee is at 100%, so this column IS the answer to "can
		they take this on" - it means they would have to leave something."""
		busy = self._same_role("Fully Booked")
		self.assign(busy, self.pos("Their Current Job", seats=1).name, weight=100)
		row = [r for r in register.candidates_for(self.seat)["rows"]
		       if r["employee"] == busy][0]
		self.assertEqual(row["allocated"], 100)
		self.assertEqual(row["free"], 0)

	def test_a_free_person_reads_as_free(self):
		idle = self._same_role("Nothing On")
		row = [r for r in register.candidates_for(self.seat)["rows"]
		       if r["employee"] == idle][0]
		self.assertEqual(row["free"], 100)

	def test_a_search_term_looks_wider_than_the_one_role(self):
		"""Moving INTO a new kind of job is what a promotion is, so the search
		must not be trapped inside the role the seat already names."""
		other = self.person("Zubin Different")
		found = [r["employee"] for r in
		         register.candidates_for(self.seat, q="Zubin")["rows"]]
		self.assertIn(other, found)

	def test_nobody_is_scored_for_suitability(self):
		"""Deliberate. Ranking people by fitness for a job from the fields on
		an Employee record would be a judgement this has no business making,
		and an automated decision about a person the moment it did."""
		self._same_role("Someone")
		row = register.candidates_for(self.seat)["rows"][0]
		for word in ("score", "rank", "match", "fit", "suitability"):
			self.assertNotIn(word, " ".join(row.keys()).lower())

	def test_somebody_who_may_not_edit_cannot_list_candidates(self):
		"""It is a list of named people with how busy each one is."""
		self.as_somebody_who_may_not_edit()
		with self.assertRaises(frappe.PermissionError):
			register.candidates_for(self.seat)


class TestAdvertisingASeat(FillCase):
	"""The external route. No recruitment is built here - Frappe HR has it."""

	def setUp(self):
		super().setUp()
		# A seat of its own per test. A position is named by its title, so a
		# shared one is the SAME record in every test - and `post_job` commits,
		# so the openings from one test were still hanging off the seat in the
		# next. The same shape of pollution the reprocess tests paid for.
		self.seat = self.pos("Sales Executive " + self._testMethodName[:40],
		                     seats=1, designation=_designation()).name

		# A seat per test was not enough. The seat is named after the test, so
		# the SAME record comes back on the next run of the suite, and
		# `post_job` commits - so an opening created on Monday was still hanging
		# off it on Tuesday. `test_the_seat_says_it_is_already_advertised` opens
		# with "nothing advertised yet", and that was false on every run but the
		# first. A test that only passes once is worse than one that never
		# passes: it teaches everybody to ignore the red.
		if frappe.get_meta("Job Opening").has_field(register.POSITION_LINK):
			for stale in frappe.get_all(
					"Job Opening",
					filters={register.POSITION_LINK: self.seat}, pluck="name"):
				frappe.delete_doc("Job Opening", stale, force=True,
				                  ignore_permissions=True,
				                  delete_permanently=True)
			frappe.db.commit()

	def test_an_opening_is_filled_in_from_the_seat(self):
		got = register.post_job(self.seat, vacancies=2)
		job = frappe.get_doc("Job Opening", got["name"])
		seat = frappe.get_doc("Alvoraa Position", self.seat)
		self.assertEqual(job.job_title, seat.position_title)
		self.assertEqual(job.designation, seat.designation)
		self.assertEqual(job.company, seat.company)
		self.assertEqual(job.vacancies, 2)

	def test_it_is_not_on_the_careers_page_unless_asked(self):
		self.assertFalse(register.post_job(self.seat)["published"])

	def test_publishing_puts_it_there(self):
		self.assertTrue(register.post_job(self.seat, publish=1)["published"])

	def test_the_opening_points_back_at_the_seat(self):
		"""Without it the chart cannot tell a hole somebody is recruiting for
		from a hole nobody has noticed."""
		got = register.post_job(self.seat)
		if frappe.get_meta("Job Opening").has_field(register.POSITION_LINK):
			self.assertEqual(
				frappe.db.get_value("Job Opening", got["name"],
				                    register.POSITION_LINK), self.seat)

	def test_a_seat_with_no_job_role_is_refused_with_a_reason(self):
		"""Job Opening needs a designation. Naming the missing field beats
		failing on Frappe's own mandatory message."""
		bare = self.pos("No Role On It", seats=1).name
		with self.assertRaises(frappe.ValidationError):
			register.post_job(bare)

	def test_the_seat_says_it_is_already_advertised(self):
		"""So the screen can offer a way INTO the opening instead of offering
		to make a second one. Without this an owner raises two openings for
		one job and is never told about the first."""
		row = [r for r in register.position_table()["rows"]
		       if r["id"] == self.seat][0]
		self.assertIsNone(row["opening"], "nothing advertised yet")

		got = register.post_job(self.seat)
		row = [r for r in register.position_table()["rows"]
		       if r["id"] == self.seat][0]
		self.assertEqual(row["opening"], got["name"])

	def test_a_closed_opening_stops_counting(self):
		"""A seat whose advert has been closed is advertisable again."""
		got = register.post_job(self.seat)
		frappe.db.set_value("Job Opening", got["name"], "status", "Closed")
		row = [r for r in register.position_table()["rows"]
		       if r["id"] == self.seat][0]
		self.assertIsNone(row["opening"])

	def test_somebody_who_may_not_edit_cannot_advertise(self):
		self.as_somebody_who_may_not_edit()
		with self.assertRaises(frappe.PermissionError):
			register.post_job(self.seat)


class TestWhereSomebodySits(FillCase):
	"""Name the manager a new seat reports to, and their own seat and branch
	answer the next two questions on the form."""

	def test_it_finds_the_seat_somebody_holds(self):
		seat = self.pos("Store Manager", seats=1)
		who = self.person("The Manager")
		self.assign(who, seat.name)
		self.assertEqual(register.where_does_this_person_sit(who)["position"],
		                 seat.name)

	def test_somebody_in_no_seat_says_so_rather_than_answering_blank(self):
		got = register.where_does_this_person_sit(self.person("Unplaced"))
		self.assertIsNone(got["position"])
		self.assertTrue(got["why"], "a blank reads as 'they have no manager'")

	def test_somebody_in_two_seats_answers_with_the_bigger_one_and_says_so(self):
		big = self.pos("Their Real Job", seats=1)
		small = self.pos("A Side Job", seats=1)
		who = self.person("Two Hats")
		self.assign(who, big.name, weight=70)
		self.assign(who, small.name, weight=30)
		got = register.where_does_this_person_sit(who)
		self.assertEqual(got["position"], big.name,
		                 "the bigger share of their time is their main seat")
		self.assertTrue(got["why"], "it must say that a choice was made")

	def test_the_primary_flag_is_not_trusted_over_the_share(self):
		"""`is_primary` defaults to 1 on the assignment, so every new one
		claims it and demotes the one before. It therefore means "most
		recently added", not "their main job" - and a new seat must not end up
		under whichever role somebody happened to be given last."""
		big = self.pos("Most Of Their Time", seats=1)
		small = self.pos("A Third Of It", seats=1)
		who = self.person("Recently Moved")
		self.assign(who, big.name, weight=70)
		self.assign(who, small.name, weight=30)
		flagged = [r.position for r in frappe.get_all(
			register.ASSIGNMENT, filters={"employee": who},
			fields=["position", "is_primary"]) if r.is_primary]
		self.assertEqual(flagged, [small.name],
		                 "if this fails the flag has been fixed and this "
		                 "function can go back to trusting it")
		self.assertEqual(
			register.where_does_this_person_sit(who)["position"], big.name)


class TestSomebodyWorkingTheirNotice(FillCase):
	"""Nothing new is stored for this.

	Somebody is on notice when they are still Active and their last day is
	already known - `relieving_date` and `status` are on every Employee
	record and always have been. The chart could not tell "full" apart from
	"full until the 30th", which is the earlier of the two warnings and the
	one there is still time to act on.
	"""

	def setUp(self):
		super().setUp()
		self.seat = self.pos("Store Manager", seats=1).name

	def _in_seat(self, name, relieving=None, status="Active"):
		who = self.person(name)
		register.assign_person(self.seat, who)
		frappe.db.set_value("Employee", who,
		                    {"relieving_date": relieving, "status": status})
		return who

	def _row(self):
		return [r for r in register.position_table()["rows"]
		        if r["id"] == self.seat][0]

	def test_somebody_with_a_last_day_ahead_of_them_is_on_notice(self):
		ahead = str(add_days(nowdate(), 30))
		self._in_seat("Going Soon", relieving=ahead)
		row = self._row()
		self.assertEqual(row["leaving_on"], ahead)
		self.assertEqual(row["people"][0]["leaving"], ahead)

	def test_somebody_staying_is_not(self):
		self._in_seat("Staying Put")
		row = self._row()
		self.assertIsNone(row["leaving_on"])
		self.assertIsNone(row["people"][0]["leaving"])

	def test_somebody_already_gone_is_not_on_notice(self):
		"""A date in the past is not notice, it is history - and if they are
		still Active with it set, that is a data problem for the data review
		to raise, not a warning on the chart."""
		self._in_seat("Left Already", relieving="2020-01-01")
		self.assertIsNone(self._row()["leaving_on"])

	def test_the_seat_reports_the_soonest_last_day(self):
		"""Two people leaving is one problem with two dates. The nearer one is
		the one there is least time to do anything about."""
		wide = self.pos("Two Of These", seats=2).name
		later, sooner = str(add_days(nowdate(), 30)), str(add_days(nowdate(), 5))
		for name, day in (("Going Later", later), ("Going Sooner", sooner)):
			who = self.person(name)
			register.assign_person(wide, who)
			frappe.db.set_value("Employee", who, "relieving_date", day)
		row = [r for r in register.position_table()["rows"]
		       if r["id"] == wide][0]
		self.assertEqual(row["leaving_on"], sooner)
		self.assertEqual(
			sorted(p["leaving"] for p in row["people"]),
			[sooner, later])

	def test_their_own_manager_is_told(self):
		"""The people who have to cover the gap are exactly the people who
		need to know. This runs as a full-reach role, which is the half of the
		rule HR relies on."""
		going = self.person("Leaving Under Me")
		register.assign_person(self.seat, going)
		ahead = str(add_days(nowdate(), 30))
		frappe.db.set_value("Employee", going, "relieving_date", ahead)
		row = [r for r in register.position_table()["rows"]
		       if r["id"] == self.seat][0]
		self.assertEqual(row["leaving_on"], ahead)


class TestWhoMayBeToldSomebodyIsLeaving(FillCase):
	"""Reading the organisation's SHAPE and reading who is about to leave it
	are different permissions, and this screen had been treating them as one.

	The decision itself is tested here rather than through the whole endpoint.
	Who may read which seats already has eight tests of its own in
	`test_company_scope_194`; what is new is which of those readers may be
	told a date, and that is one function.
	"""

	def _full_reach(self, roles):
		frappe.db.set_default("alvoraa_org_full_reach_roles", roles)

	def setUp(self):
		super().setUp()
		self._saved_reach = frappe.db.get_default("alvoraa_org_full_reach_roles")

	def tearDown(self):
		self._full_reach(self._saved_reach if self._saved_reach is not None else "")
		super().tearDown()

	def test_a_full_reach_role_sees_the_whole_company(self):
		"""None means "no limit" - HR cannot plan a replacement otherwise."""
		self._full_reach("System Manager")
		self.assertIsNone(register._my_reporting_line())
		self.assertTrue(register._may_see_who_is_leaving())

	def test_a_manager_sees_only_their_own_line(self):
		self._full_reach("A Role Nobody Holds")
		me = frappe.db.get_value("Employee",
		                         {"user_id": frappe.session.user}, "name")
		if not me:
			self.skipTest("the test user has no Employee record")
		mine = self.person("Under Me")
		frappe.db.set_value("Employee", mine, "reports_to", me)
		theirs = self.person("Somebody Else's")
		line = register._my_reporting_line()
		self.assertIn(mine, line)
		self.assertNotIn(theirs, line,
		                 "a peer's people are not this manager's to know about")

	def test_it_reaches_down_the_whole_line_not_just_one_level(self):
		"""A manager covers for their whole line, not only their direct
		reports."""
		self._full_reach("A Role Nobody Holds")
		me = frappe.db.get_value("Employee",
		                         {"user_id": frappe.session.user}, "name")
		if not me:
			self.skipTest("the test user has no Employee record")
		mid = self.person("In The Middle")
		frappe.db.set_value("Employee", mid, "reports_to", me)
		deep = self.person("Two Levels Down")
		frappe.db.set_value("Employee", deep, "reports_to", mid)
		self.assertIn(deep, register._my_reporting_line())

	def test_somebody_who_manages_nobody_is_told_nothing(self):
		"""Which is the case the whole rule exists for: this screen is open to
		any manager once `alvoraa_org_managers_see_all` is on, and reading the
		shape of the company is not a reason to be told who is resigning."""
		self._full_reach("A Role Nobody Holds")
		me = frappe.db.get_value("Employee",
		                         {"user_id": frappe.session.user}, "name")
		if me:
			frappe.db.sql("""UPDATE tabEmployee SET reports_to = NULL
			                 WHERE reports_to = %s""", me)
		self.assertEqual(register._my_reporting_line(), set())
		self.assertFalse(register._may_see_who_is_leaving())


class TestASeatWithPeopleUnderItCanStillBeEdited(FillCase):
	"""Surbhi, 16 Oct 2026: "when I made changes in the rporting of a position,
	it didnt allow me to save it usin Save and close button."

	`Alvoraa Position` is a NestedSet, and `NestedSet.validate_ledger` refuses
	to save a node that has children while `is_group` is 0:

	    Alvoraa Position <name> cannot be a leaf node as it has children

	Nothing ever set `is_group`, so a seat became uneditable the moment another
	seat was pointed at it. On the PPJ tenant that was 38 of 120 positions -
	every manager seat in the company - and the message named a field the
	dialog does not even show.
	"""

	def setUp(self):
		super().setUp()
		self.boss = self.pos("Regional Head 194b").name
		self.under = self.pos("Shop Assistant 194b", parent=self.boss).name
		self.elsewhere = self.pos("Another Branch Head 194b").name

	def test_a_seat_that_others_report_to_can_be_saved(self):
		"""THE BUG. Nothing about the save is unusual - it is the same call the
		dialog makes when somebody changes the reporting line."""
		register.save_position(name=self.boss, position_title=self.boss,
		                       status="Active")
		self.assertTrue(frappe.db.exists("Alvoraa Position", self.boss))

	def test_a_seat_with_children_is_marked_as_a_group(self):
		"""Derived from the data, never typed: it is not a decision somebody
		makes about a seat, it is whether anything reports to it."""
		self.assertTrue(
			frappe.db.get_value("Alvoraa Position", self.boss, "is_group"))

	def test_a_seat_with_nobody_under_it_is_not_a_group(self):
		self.assertFalse(
			frappe.db.get_value("Alvoraa Position", self.under, "is_group"))

	def test_moving_a_seat_makes_its_new_parent_a_group(self):
		"""Otherwise the seat it moved under becomes the next one that cannot
		be saved, and the person who finds out is whoever edits it."""
		self.assertFalse(
			frappe.db.get_value("Alvoraa Position", self.elsewhere, "is_group"))
		register.save_position(name=self.under, position_title=self.under,
		                       reports_to_position=self.elsewhere)
		self.assertTrue(
			frappe.db.get_value("Alvoraa Position", self.elsewhere, "is_group"),
			"the new parent must become a group, or it cannot be saved either")


class TestMovingSomebodyWhoAlreadyHoldsASeat(FillCase):
	"""Surbhi, 16 Oct 2026: "when I assigned a person in full time to a
	position, and he was in some other position earlier, it should be visible
	in the warning and confirmation box... the person should be removed from
	the previous position or adjusted (e.g. if the person is only holding te
	new position for 50% then the previous position should show 100-50 =50%
	occupency)."
	"""

	def setUp(self):
		super().setUp()
		self.old = self.pos("Old Seat 194c", seats=1).name
		self.new = self.pos("New Seat 194c", seats=1).name
		self.spare = self.pos("Spare Seat 194c", seats=1).name
		self.who = self.person("Mover")
		register.assign_person(self.old, self.who, weight=100)

	def test_it_says_what_they_already_hold(self):
		"""Asked while there is still a choice, not after the save is refused."""
		held = register.what_they_hold(self.who)
		self.assertEqual([r["position"] for r in held["rows"]], [self.old])
		self.assertEqual(held["held"], 100.0)
		self.assertEqual(held["free"], 0.0)

	def test_the_seat_being_filled_is_left_out_of_the_count(self):
		"""Otherwise topping somebody up in a seat they are already in reads as
		a clash with themselves."""
		held = register.what_they_hold(self.who, ignore_position=self.old)
		self.assertEqual(held["rows"], [])

	def test_without_a_choice_it_is_still_refused(self):
		"""The default does not change. Moving somebody out of a job is not a
		side effect of filling another one."""
		with self.assertRaises(frappe.ValidationError):
			register.assign_person(self.new, self.who, weight=50)

	def test_shrinking_the_old_seat_to_fit_the_new_one(self):
		"""Her example exactly: 100%, then 50% wanted here, so 100 - 50 = 50."""
		register.assign_person(self.new, self.who, weight=50, resolve="reduce")
		held = {r["position"]: r["weight"] for r in
		        register.what_they_hold(self.who)["rows"]}
		self.assertEqual(held[self.old], 50.0)
		self.assertEqual(held[self.new], 50.0)

	def test_taking_them_out_of_the_old_seat_altogether(self):
		register.assign_person(self.new, self.who, weight=100, resolve="end")
		held = {r["position"]: r["weight"] for r in
		        register.what_they_hold(self.who)["rows"]}
		self.assertNotIn(self.old, held)
		self.assertEqual(held[self.new], 100.0)

	def test_the_old_seat_reads_as_half_open_afterwards(self):
		"""The point of the whole thing: the seat they left shows the hole."""
		register.assign_person(self.new, self.who, weight=50, resolve="reduce")
		self.assertEqual(self.seat_row(self.old)["open"], 0.5)

	def test_more_than_two_seats_all_give_up_a_share(self):
		"""Surbhi: "a person can be assigned more than two positions as well."
		Each gives up the same share of itself rather than the first one giving
		up everything."""
		# Two seats first: the 100% from setUp shrinks to 60 to let 40 in.
		register.assign_person(self.spare, self.who, weight=40, resolve="reduce")
		held = {r["position"]: r["weight"] for r in
		        register.what_they_hold(self.who)["rows"]}
		self.assertEqual(held[self.old], 60.0)
		self.assertEqual(held[self.spare], 40.0)

		# Now a third, and BOTH of the others give up the same share of
		# themselves - 60 and 40 become 30 and 20, not 10 and 40.
		register.assign_person(self.new, self.who, weight=50, resolve="reduce")
		held = {r["position"]: r["weight"] for r in
		        register.what_they_hold(self.who)["rows"]}
		self.assertEqual(held[self.new], 50.0)
		self.assertAlmostEqual(held[self.old] + held[self.spare], 50.0, 1)
		self.assertGreater(held[self.old], held[self.spare],
		                   "the bigger seat keeps the bigger share")

	def test_cover_needs_no_room_made_and_says_so(self):
		"""Cover is extra duty on top of their own job. Clearing it would take
		away the job they go back to."""
		with self.assertRaises(frappe.ValidationError):
			register.assign_person(self.new, self.who, weight=50,
			                       assignment_type="Acting",
			                       to_date=add_days(nowdate(), 30),
			                       resolve="reduce")

	def test_a_made_up_way_to_make_room_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			register.assign_person(self.new, self.who, weight=50,
			                       resolve="delete_everything")

	def test_moving_somebody_the_same_day_they_were_put_in_a_seat(self):
		"""Ordinary work, not an error. HR puts somebody in the wrong seat and
		moves them an hour later.

		`end_assignment` refuses this - the day before today is before the day
		they started, which would be a record that ends before it begins - and
		for a human pressing "Take out" that refusal is right. Here it is not:
		there is no history worth keeping in a seat nobody ever sat in, so the
		assignment goes rather than the move being blocked.
		"""
		register.assign_person(self.new, self.who, weight=100, resolve="end")
		held = register.what_they_hold(self.who)
		self.assertEqual([r["position"] for r in held["rows"]], [self.new])
		self.assertFalse(
			frappe.db.exists(register.ASSIGNMENT,
			                 {"employee": self.who, "position": self.old}),
			"a seat they were never really in leaves no record")


class TestChangingHowManySeats(FillCase):
	"""Surbhi, 16 Oct 2026: "allow to edit number of seats for each position
	from the UI."

	A shop that takes on two more cashiers should not need a developer. The
	one rule is that it cannot go below what is already filled, or the seat
	reads as over-full the moment it saves.
	"""

	def setUp(self):
		super().setUp()
		self.seat = self.pos("Cashier Seats 194d", seats=2).name
		self.a = self.person("Seat Taker A")
		self.b = self.person("Seat Taker B")

	def test_the_count_can_be_raised(self):
		register.save_position(name=self.seat, position_title=self.seat, seats=5)
		self.assertEqual(self.seat_row(self.seat)["seats"], 5.0)

	def test_raising_it_opens_the_new_seats(self):
		register.assign_person(self.seat, self.a, weight=100)
		register.save_position(name=self.seat, position_title=self.seat, seats=4)
		self.assertEqual(self.seat_row(self.seat)["open"], 3.0)

	def test_it_can_be_lowered_to_what_is_filled(self):
		register.assign_person(self.seat, self.a, weight=100)
		register.save_position(name=self.seat, position_title=self.seat, seats=1)
		row = self.seat_row(self.seat)
		self.assertEqual(row["seats"], 1.0)
		self.assertEqual(row["open"], 0)

	def test_it_cannot_be_lowered_below_what_is_filled(self):
		"""Two people in it and one seat left would make the chart say the
		position is over-full for ever."""
		register.assign_person(self.seat, self.a, weight=100)
		register.assign_person(self.seat, self.b, weight=100)
		with self.assertRaises(frappe.ValidationError):
			register.save_position(name=self.seat, position_title=self.seat,
			                       seats=1)

	def test_a_negative_count_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			register.save_position(name=self.seat, position_title=self.seat,
			                       seats=-1)

	def test_leaving_it_out_does_not_change_it(self):
		"""Saving the dialog without touching the count must not reset it."""
		register.save_position(name=self.seat, position_title=self.seat,
		                       status="Active")
		self.assertEqual(self.seat_row(self.seat)["seats"], 2.0)

	def test_the_count_is_the_same_whichever_way_the_chart_is_grouped(self):
		"""Surbhi: "the same positions can be identified in two different
		reporting heirarchies."

		Branch and department are arrangements OF one position record, not
		copies of it. So there is one answer to "how many cashiers does this
		branch have", not one per way of looking at it.
		"""
		register.save_position(name=self.seat, position_title=self.seat, seats=7)
		plain = self.seat_row(self.seat)["seats"]
		rows = register.position_table()["rows"]
		everywhere = {r["seats"] for r in rows if r["id"] == self.seat}
		self.assertEqual(everywhere, {plain},
		                 "one seat count, however the chart is grouped")
