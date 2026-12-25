"""ALV-782: an Employee save forgets only what depends on that employee.

The change is in `alvoraa_portal/overrides/employee.py`; the reasoning is in
`docs/slices/alv-782-narrow-cache-clear/00-impact-analysis.md`.

**How the "what is forgotten" tests work.** Each one saves, THEN puts a marker in
everybody's `portal_ctx_<user>`, THEN commits. The older hook deletes during the save, so
whatever disappears after the marker was put there was removed by the after-commit forget,
and nothing else.
"""

import os
import re
from unittest import mock

import frappe

from alvoraa_portal import hr_api, web_push
from alvoraa_portal.overrides import employee as ov
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import COMPANY, Wave4Base, ensure_gender, own_employee, own_user

MARK = "s782-marker"

# Every place in our three apps that keeps a value beyond one request.
# (file, how many writing lines, does the answer depend on an Employee, who clears it)
# A new cache line fails `test_every_cache_is_listed`: add it here only after deciding whether
# an Employee save can make it stale. If it can, clear it in overrides/employee.py and test it.
CACHES = {
	"alvoraa_portal/auth.py": (2, False, "User hooks, joiner_login"),
	"alvoraa_portal/inbox_api.py": (1, False, "build number in the key"),
	"alvoraa_portal/ess_parts.py": (1, False, "build number in the key"),
	"alvoraa_portal/field_app_housekeeping.py": (1, False, "counters, expire"),
	"alvoraa_portal/data_review.py": (1, False, "rate limit, expires"),
	"alvoraa_portal/field_app_join.py": (2, False, "join throttle and marker, expire"),
	"alvoraa_portal/field_app_pwa.py": (2, False, "drawn icons, in memory"),
	"alvoraa_portal/hr_api.py": (2, True, "portal_ctx: overrides/employee.py; features: its own hooks"),
	"alvoraa_portal/web_push.py": (3, True, "work figures: kept on purpose, replaced by the next check"),
	"performance_management/doctype/pms_company_value/pms_company_value.py": (1, False, "on save"),
	"payroll/doctype/salary_slip/salary_slip.py": (1, False, "holiday list hook"),
	"payroll/doctype/payroll_period/payroll_period.py": (1, False, "keyed by dates and company"),
	"payroll/utils.py": (1, False, "salary components, not employees"),
}

WRITES = re.compile(
	r"cache(\(\))?\.(set_value|hset|incr|incrby|setex|lpush|rpush|sadd|hincrby)\(|generator=|^\s*@(redis_cache|site_cache|lru_cache)")


class TestWhatASaveForgets782(Wave4Base):
	def setUp(self):
		super().setUp()
		setattr(frappe.local, ov.QUEUED, None)
		self.boss_user = own_user("s782boss", ("Employee",))
		self.other_user = own_user("s782other", ("Employee",))
		self.mid_user = own_user("s782mid", ("Employee",))
		self.report_user = own_user("s782report", ("Employee",))
		self.new_login = own_user("s782newlogin", ("Employee",))
		self.boss = own_employee("S782Boss", user=self.boss_user)
		self.other = own_employee("S782Other", user=self.other_user)
		self.mid = own_employee("S782Mid", reports_to=self.boss, user=self.mid_user)
		self.report = own_employee("S782Report", reports_to=self.mid, user=self.report_user)
		self.everyone = [self.boss_user, self.other_user, self.mid_user, self.report_user,
		                 self.new_login, self.kamal_user, self.priya_user, self.rahul_user]
		self.addCleanup(self._put_back)

	def _put_back(self):
		frappe.db.rollback()
		frappe.db.set_value("Employee", self.mid, {"first_name": "S782Mid", "employee_name": "S782Mid S045",
		                                           "designation": None, "user_id": self.mid_user})
		frappe.clear_document_cache("Employee", self.mid)
		frappe.db.commit()

	def _forgotten_after(self, change):
		"""Run `change` (a save), mark every page, commit, and say whose marker went."""
		change()
		for user in self.everyone:
			frappe.cache.set_value(f"portal_ctx_{user}", MARK)
		frappe.db.commit()
		gone = {u for u in self.everyone if frappe.cache.get_value(f"portal_ctx_{u}") != MARK}
		frappe.cache.delete_value([f"portal_ctx_{u}" for u in self.everyone])
		return gone

	def _change(self, **values):
		def run():
			doc = frappe.get_doc("Employee", self.mid)
			doc.update(values)
			doc.create_user_permission = 0
			doc.save(ignore_permissions=True)
		return self._forgotten_after(run)

	def test_an_ordinary_change_forgets_the_person_and_their_manager_only(self):
		gone = self._change(cell_number="9000000782")
		self.assertEqual(gone, {self.mid_user, self.boss_user})

	def test_a_rename_also_forgets_the_direct_reports(self):
		gone = self._change(first_name="S782Renamed")
		self.assertEqual(gone, {self.mid_user, self.boss_user, self.report_user})

	def test_the_report_then_reads_the_new_manager_name(self):
		"""Through the real reader, not a marker."""
		frappe.set_user(self.report_user)
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.cache.delete_value(f"portal_ctx_{self.report_user}")
		self.assertIn("S782Mid", hr_api.get_portal_context()["manager_name"])
		frappe.set_user("Administrator")
		self._change(first_name="S782Renamed")
		frappe.set_user(self.report_user)
		self.assertIn("S782Renamed", hr_api.get_portal_context()["manager_name"])

	def test_a_new_manager_forgets_the_old_and_the_new_one(self):
		gone = self._change(reports_to=self.other)
		self.addCleanup(own_employee, "S782Mid", reports_to=self.boss, user=self.mid_user)
		self.assertEqual(gone, {self.mid_user, self.boss_user, self.other_user})

	def test_a_blank_manager_tells_hr(self):
		gone = self._change(reports_to=None)
		self.addCleanup(own_employee, "S782Mid", reports_to=self.boss, user=self.mid_user)
		self.assertEqual(gone, {self.mid_user, self.boss_user, self.kamal_user, self.priya_user})

	def test_a_status_change_forgets_reports_and_hr(self):
		gone = self._change(status="Inactive")
		self.addCleanup(own_employee, "S782Mid", reports_to=self.boss, user=self.mid_user)
		self.assertEqual(gone, {self.mid_user, self.boss_user, self.report_user,
		                        self.kamal_user, self.priya_user})

	def test_a_changed_login_forgets_the_old_and_the_new_one(self):
		gone = self._change(user_id=self.new_login)
		self.assertEqual(gone, {self.mid_user, self.new_login, self.boss_user})

	def test_a_new_employee_and_a_deleted_one_forget_the_manager_and_hr(self):
		made = []

		def insert():
			doc = frappe.get_doc({"doctype": "Employee", "first_name": "S782New", "company": COMPANY,
			                      "gender": ensure_gender(), "date_of_birth": "1990-01-01",
			                      "date_of_joining": "2020-01-01", "reports_to": self.boss,
			                      "create_user_permission": 0})
			doc.insert(ignore_permissions=True)
			made.append(doc.name)

		expected = {self.boss_user, self.kamal_user, self.priya_user}
		self.assertEqual(self._forgotten_after(insert), expected)
		# The manager's permission row for the new person would block the delete (manager_scope.py).
		frappe.db.delete("User Permission", {"allow": "Employee", "for_value": made[0]})
		frappe.db.commit()
		self.assertEqual(
			self._forgotten_after(lambda: frappe.delete_doc("Employee", made[0], ignore_permissions=True)),
			expected)

	def test_fifty_saves_in_one_request_forget_in_one_go(self):
		for n in range(50):
			doc = frappe.get_doc("Employee", self.mid)
			doc.create_user_permission = 0
			doc.save(ignore_permissions=True)
		with mock.patch.object(frappe.cache, "delete_value", wraps=frappe.cache.delete_value) as spy:
			frappe.db.commit()
		ours = [c for c in spy.call_args_list
		        if c.args and isinstance(c.args[0], list) and any(str(k).startswith("portal_ctx_") for k in c.args[0])]
		self.assertEqual(len(ours), 1)

	def test_nothing_unrelated_is_thrown_away(self):
		"""The pin against anybody putting the whole-site clear back: a rate-limit counter,
		somebody's web-push work figures and a bystander's page all survive a save."""
		counter = "rl:s782:test"
		frappe.cache.set_value(counter, 7)
		now = frappe.utils.now_datetime().replace(hour=10)
		web_push._remember(self.other_user, {"leave": 2}, now)
		self.addCleanup(frappe.cache.delete_value, counter)
		self.addCleanup(frappe.cache.delete_value, web_push.COUNTS, user=self.other_user)
		with mock.patch.object(frappe, "clear_cache", wraps=frappe.clear_cache) as spy:
			gone = self._change(status="Inactive")
		self.addCleanup(own_employee, "S782Mid", reports_to=self.boss, user=self.mid_user)
		self.assertEqual([c for c in spy.call_args_list if not c.args and not c.kwargs], [])
		self.assertEqual(frappe.cache.get_value(counter), 7)
		self.assertEqual(web_push._baseline(self.other_user, now), {"leave": 2})
		self.assertNotIn(self.other_user, gone)


class TestTheOtherEmployeeCaches782(Wave4Base):
	"""Three caches Frappe and ERPNext clear themselves. Before ALV-782 the whole-site
	clear would have hidden it if they stopped."""

	def setUp(self):
		super().setUp()
		self.employee = fx.people()["no_photo"]

	def _save(self, **values):
		doc = frappe.get_doc("Employee", self.employee)
		doc.update(values)
		doc.save(ignore_permissions=True)
		frappe.db.commit()

	def test_the_cached_employee_record_is_fresh(self):
		frappe.get_cached_doc("Employee", self.employee)
		old = frappe.get_cached_value("Employee", self.employee, "cell_number")
		self.addCleanup(self._save, cell_number=old)
		self._save(cell_number="9000000783")
		self.assertEqual(frappe.get_cached_value("Employee", self.employee, "cell_number"), "9000000783")

	def test_the_phone_number_map_forgets_both_numbers(self):
		old = frappe.db.get_value("Employee", self.employee, "cell_number")
		self.addCleanup(self._save, cell_number=old)
		for number in (old, "9000000784"):
			frappe.cache.hset("employees_with_number", number, ["stale"])
		self._save(cell_number="9000000784")
		for number in (old, "9000000784"):
			self.assertIsNone(frappe.cache.hget("employees_with_number", number))

	def test_the_persons_user_permissions_are_fresh(self):
		from frappe.permissions import get_user_permissions

		user = frappe.db.get_value("Employee", self.employee, "user_id")

		def put_back():
			self._save(create_user_permission=0)
			frappe.db.delete("User Permission", {"user": user})
			frappe.clear_cache(user=user)
			frappe.db.commit()

		put_back()
		self.addCleanup(put_back)
		self.assertNotIn("Employee", get_user_permissions(user))
		self._save(create_user_permission=1)
		self.assertIn("Employee", get_user_permissions(user))


class TestEveryCacheIsListed782(Wave4Base):
	def test_every_cache_is_listed(self):
		found = {}
		for app in ("alvoraa_portal", "alvoraa_goals", "hrms"):
			root = frappe.get_app_path(app)
			for folder, dirs, files in os.walk(root):
				dirs[:] = [d for d in dirs if d not in ("tests", "patches", "public", "node_modules")]
				for name in files:
					if not name.endswith(".py") or name.startswith("test_"):
						continue
					path = os.path.join(folder, name)
					with open(path, encoding="utf-8") as f:
						hits = sum(1 for line in f if WRITES.search(line))
					if hits:
						rel = os.path.relpath(path, root)
						key = f"alvoraa_portal/{rel}" if app == "alvoraa_portal" else rel
						found[key] = hits
		self.assertEqual(found, {path: row[0] for path, row in CACHES.items()},
		                 "a cache was added or removed: see the note above CACHES")
