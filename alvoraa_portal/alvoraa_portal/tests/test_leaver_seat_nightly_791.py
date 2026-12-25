"""ALV-791: the nightly check empties the seats of people who have left.

Slice 208 frees a leaver's seat on the Employee save, but only when the last day is already
past. This job comes back for the rest. It is off until a site switch is "1", and it touches
only people whose status is Left (owner, 25 Dec 2026).

The fixtures are slice 208's. A person is made Left with `db.set_value`, which skips the save
hook - that is the state the job is for.
"""

from unittest import mock

import frappe
from frappe.utils import add_days, nowdate

import hrms.alvoraa_org_structure.register as register
import hrms.alvoraa_org_structure.settings as org_settings

from alvoraa_portal import people_settings
from alvoraa_portal.tests.test_leaver_seat_208 import ASSIGNMENT, Seat208

KEY = "alvoraa_leaver_seat_nightly_on"
JOB = "hrms.alvoraa_org_structure.register.free_seats_nightly"
TITLE = "Nightly seat check: seats not ended"


class Nightly791(Seat208):
	def setUp(self):
		super().setUp()
		self._switch_was = frappe.db.get_default(KEY)
		self.switch("1")

	def tearDown(self):
		frappe.set_user("Administrator")
		if self._switch_was is None:
			frappe.defaults.clear_default(key=KEY, parent="__default")
		else:
			frappe.db.set_default(KEY, self._switch_was)
		super().tearDown()

	def switch(self, value):
		frappe.db.set_default(KEY, value)

	def seated(self, name="Anil791", seat=None, **kw):
		seat = seat or self.pos(f"Seat {name}", seats=1)
		person = self.emp(name)
		link = self.assign(person, seat.name, **kw)
		return person, link

	def gone(self, employee, last_day, status="Left"):
		frappe.db.set_value("Employee", employee, {"status": status, "relieving_date": last_day})

	def run_job(self):
		register.free_seats_nightly()

	def to_date(self, link):
		value = frappe.db.get_value(ASSIGNMENT, link.name, "to_date")
		return str(value) if value else None

	def notes(self, doctype, name):
		return frappe.get_all(
			"Comment",
			filters={
				"reference_doctype": doctype,
				"reference_name": name,
				"content": ("like", "Nightly check: %"),
			},
			fields=["content", "owner", "creation"],
		)

	def traces(self, link):
		return (
			self.to_date(link),
			str(frappe.db.get_value(ASSIGNMENT, link.name, "modified")),
			frappe.db.count("Version", {"ref_doctype": ASSIGNMENT, "docname": link.name}),
			len(self.notes(ASSIGNMENT, link.name)),
		)


class TestTheSwitch(Nightly791):
	def test_switched_off_nothing_changes(self):
		anil, link = self.seated()
		self.gone(anil, add_days(nowdate(), -5))
		before = self.traces(link)
		for value in ("0", "", "yes"):
			self.switch(value)
			self.run_job()
			self.assertEqual(self.traces(link), before, value)
		frappe.defaults.clear_default(key=KEY, parent="__default")  # never set at all
		self.run_job()
		self.assertEqual(self.traces(link), before)

	def test_it_ships_off_and_only_a_system_manager_may_change_it(self):
		self.assertEqual(org_settings.DEFAULTS[KEY], 0)
		self.assertIn(KEY, org_settings.ACCESS_GRANTING)
		self.assertEqual(org_settings.RULE_FOR_KEY[KEY], "791-SEC-1")
		self.assertTrue(org_settings.LABELS[KEY][0] and org_settings.LABELS[KEY][1])
		self.assertIn(
			"If someone is coming back, make them Active before giving them a seat.",
			org_settings.LABELS[KEY][1],
		)
		user = self.hr_user("scope194.nightly791@example.com")
		frappe.get_doc("User", user).add_roles("HR Manager")
		frappe.set_user(user)
		frappe.clear_messages()
		self.assertRaises(frappe.PermissionError, people_settings.set_people_setting, KEY, "0")
		self.assertIn("switch the nightly emptying of leavers' seats", str(frappe.message_log))
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_default(KEY), "1")

	def test_the_switch_takes_0_or_1_and_nothing_else(self):
		for bad in ("yes", "2", "", "on", "01"):
			self.assertRaises(Exception, people_settings.set_people_setting, KEY, bad)
			self.assertEqual(frappe.db.get_default(KEY), "1", bad)
		for good in ("0", "1"):
			people_settings.set_people_setting(KEY, good)
			self.assertEqual(frappe.db.get_default(KEY), good)

	def test_a_get_is_refused_and_a_post_is_taken(self):
		"""Security F1: a followed link must not flip a switch. Same shape as ALV-513's test."""
		from frappe.handler import is_valid_http_method

		save = org_settings.set_cover_setting
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[save], ["POST"])
		request = getattr(frappe.local, "request", None)

		class _Req:
			method = "GET"

		frappe.local.request = _Req()
		try:
			with self.assertRaises(frappe.PermissionError):
				is_valid_http_method(save)
			_Req.method = "POST"
			is_valid_http_method(save)
		finally:
			frappe.local.request = request

	def test_what_is_saved_is_what_the_job_reads(self):
		"""QA-791-1 and 2: " 1" used to read back as on with the job off; the number 0 was refused."""
		for route in (people_settings.set_people_setting, org_settings.set_cover_setting):
			for sent, stored in ((" 1", "1"), (0, "0"), (1, "1"), ("0 ", "0"), ("1", "1")):
				route(KEY, sent)
				self.assertEqual(frappe.db.get_default(KEY), stored, (route.__name__, sent))
			for bad in (True, 1.5, 2, None):
				self.assertRaises(Exception, route, KEY, bad)
				self.assertEqual(frappe.db.get_default(KEY), "1", (route.__name__, bad))

	def test_a_change_writes_who_and_when(self):
		self.switch("0")
		user = self.hr_user("scope194.history791@example.com")
		frappe.get_doc("User", user).add_roles("System Manager")

		def rows():
			found = frappe.get_all(
				"Version",
				filters={"ref_doctype": "DefaultValue", "docname": KEY},
				fields=["name", "owner", "creation", "data"],
			)
			return {r.name: r for r in found}

		before = rows()
		frappe.set_user(user)
		people_settings.set_people_setting(KEY, "1")
		frappe.set_user("Administrator")
		new = [r for name, r in rows().items() if name not in before]
		self.assertEqual(len(new), 1)
		self.assertEqual(new[0].owner, user)
		self.assertTrue(new[0].creation)
		self.assertEqual(frappe.parse_json(new[0].data)["changed"], [[KEY, "0", "1"]])

	def test_an_hr_user_and_a_plain_employee_are_refused(self):
		self.switch("0")
		hr = self.hr_user("scope194.hruser791@example.com")
		plain = self.hr_user("scope194.plain791@example.com")
		frappe.get_doc("User", plain).remove_roles("HR User", "HR Manager", "System Manager")
		self.assertNotIn("HR User", frappe.get_roles(plain))
		self.assertIn("Employee", frappe.get_roles(plain))
		for user in (hr, plain):
			frappe.set_user(user)
			for route in (people_settings.set_people_setting, org_settings.set_cover_setting):
				with self.assertRaises(frappe.PermissionError):
					route(KEY, "1")
			frappe.set_user("Administrator")
			self.assertEqual(frappe.db.get_default(KEY), "0", user)


class TestWhoItFrees(Nightly791):
	def test_a_left_person_past_their_last_day_is_out_from_the_next(self):
		"""The pin test: Anil's last day was five days ago; the seat reads ended on that day."""
		anil, link = self.seated()
		last = add_days(nowdate(), -5)
		self.gone(anil, last)
		self.run_job()
		self.assertEqual(self.to_date(link), last)
		self.assertEqual(frappe.get_doc(register.POSITION, link.position).vacancy(), 1.0)

	def test_a_future_last_day_waits_and_is_ended_once_the_day_has_passed(self):
		anil, link = self.seated()
		last = add_days(nowdate(), 3)
		self.leave(anil, last)  # the real press: the hook writes nothing
		before = self.traces(link)
		errors = frappe.db.count("Error Log")
		self.run_job()
		self.assertEqual(self.traces(link), before)
		with mock.patch.object(register, "nowdate", return_value=last):
			self.run_job()  # the last day itself: still theirs
		self.assertEqual(self.traces(link), before)
		self.assertEqual(frappe.db.count("Error Log"), errors)
		with mock.patch.object(register, "nowdate", return_value=add_days(last, 1)):
			self.run_job()
		self.assertEqual(self.to_date(link), last)

	def test_left_with_no_last_day_is_ended_as_of_yesterday(self):
		anil, link = self.seated()
		self.gone(anil, None)
		self.run_job()
		self.assertEqual(self.to_date(link), add_days(nowdate(), -1))

	def test_a_person_who_is_not_left_is_never_touched(self):
		"""Owner, 25 Dec 2026: "Left only". A past last day on an Active record means nothing."""
		active, a = self.seated("Active791")
		inactive, b = self.seated("Inactive791")
		self.gone(active, add_days(nowdate(), -5), status="Active")
		self.gone(inactive, add_days(nowdate(), -5), status="Inactive")
		before = self.traces(a), self.traces(b)
		self.run_job()
		self.assertEqual((self.traces(a), self.traces(b)), before)

	def test_a_link_with_a_later_end_date_is_still_open_and_one_already_over_is_not_looked_at(self):
		acting, open_link = self.seated(
			"Acting791", assignment_type="Acting", to_date=add_days(nowdate(), 30)
		)
		old, over = self.seated("Old791", to_date=add_days(nowdate(), -20))
		self.gone(acting, add_days(nowdate(), -5))
		self.gone(old, add_days(nowdate(), -30))
		with mock.patch.object(register, "free_seats", wraps=register.free_seats) as spy:
			self.run_job()
		called = [c.args[0] for c in spy.call_args_list]
		self.assertIn(acting, called)
		self.assertNotIn(old, called)
		self.assertEqual(self.to_date(open_link), add_days(nowdate(), -5))
		self.assertEqual(self.to_date(over), add_days(nowdate(), -20))

	def test_a_second_run_changes_nothing(self):
		anil, link = self.seated()
		self.gone(anil, add_days(nowdate(), -5))
		self.run_job()
		after_first = self.traces(link)
		self.assertEqual(after_first[3], 1)
		self.run_job()
		self.assertEqual(self.traces(link), after_first)


class TestTheMarkItLeaves(Nightly791):
	def test_the_history_says_who_when_and_that_it_was_the_nightly_job(self):
		"""SEC-4. The Version row carries the change; the note carries the route."""
		anil, link = self.seated()
		self.gone(anil, add_days(nowdate(), -5))
		self.run_job()
		version = frappe.get_all(
			"Version", filters={"ref_doctype": ASSIGNMENT, "docname": link.name}, fields=["data", "owner"]
		)
		self.assertTrue([v for v in version if "to_date" in v.data and v.owner == "Administrator"], version)
		note = self.notes(ASSIGNMENT, link.name)
		self.assertEqual(
			[(n.content, n.owner) for n in note],
			[("Nightly check: seat ended because this person has left.", "Administrator")],
		)
		self.assertTrue(note[0].creation)

	def test_a_link_it_removes_is_noted_on_the_seat_with_no_name_or_date(self):
		anil, link = self.seated(from_date=add_days(nowdate(), -2))
		self.gone(anil, add_days(nowdate(), -5))
		self.run_job()
		self.assertFalse(frappe.db.exists(ASSIGNMENT, link.name))
		notes = self.notes(register.POSITION, link.position)
		self.assertEqual(
			[n.content for n in notes],
			[
				f"Nightly check: removed seat link {link.name} because this person has left and it began "
				"after their last day. A copy is in Deleted Documents."
			],
		)


class TestOneBadRecord(Nightly791):
	def two_leavers(self):
		people = [self.seated("First791"), self.seated("Second791")]
		for person, _link in people:
			self.gone(person, add_days(nowdate(), -5))
		return people

	def logged(self):
		"""The job's Error Log rows, by name. A test looks only at the rows it caused."""
		rows = frappe.get_all("Error Log", filters={"method": TITLE}, fields=["name", "error"])
		return {r.name: r.error for r in rows}

	def test_it_rolls_back_that_person_only_and_logs_the_id_only(self):
		(first, a), (second, b) = self.two_leavers()
		real = register.free_seats
		bad = []

		def fails_after_writing_for_the_first_one_reached(employee, last_day=None):
			out = real(employee, last_day)
			if not bad:
				bad.append(employee)
				raise RuntimeError("First791 boom")
			return out

		before = set(self.logged())
		with mock.patch.object(
			register, "free_seats", side_effect=fails_after_writing_for_the_first_one_reached
		):
			self.run_job()
		links = {first: a, second: b}
		failed = links.pop(bad[0])
		((_other, fine),) = links.items()
		self.assertIsNone(self.to_date(failed))  # rolled back
		self.assertEqual(self.notes(ASSIGNMENT, failed.name), [])
		self.assertEqual(self.to_date(fine), add_days(nowdate(), -5))  # the next one still done
		new = [error for name, error in self.logged().items() if name not in before]
		self.assertEqual(new, [f"Employee {bad[0]}: RuntimeError"])  # the id and the class, nothing else

	def test_nothing_escapes_when_the_whole_check_fails(self):
		self.two_leavers()
		before = set(self.logged())
		with mock.patch.object(register, "_free_one_nightly", side_effect=RuntimeError("boom")):
			self.run_job()
		new = [error for name, error in self.logged().items() if name not in before]
		self.assertEqual(new, ["The check stopped before it finished: RuntimeError"])


class TestHowItIsRun(Nightly791):
	def test_it_is_in_the_daily_list(self):
		from hrms import hooks

		self.assertIn(JOB, hooks.scheduler_events["daily"])
		self.assertIs(frappe.get_attr(JOB), register.free_seats_nightly)

	def test_it_cannot_be_called_from_the_client(self):
		self.assertNotIn(register.free_seats_nightly, frappe.whitelisted)
		self.assertNotIn(register._free_one_nightly, frappe.whitelisted)
