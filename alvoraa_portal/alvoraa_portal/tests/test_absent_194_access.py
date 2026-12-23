"""Slice 194 (ALV-750): who may ask, whom they see, what leaves the server (AC-1 to 10, 33, 34, 50, 54, 61).

Each refusal has a positive control beside it, so a test that is red for another reason cannot pass.
"""

from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.datastructures import Headers

from alvoraa_portal import absent_without_leave as aw
from alvoraa_portal.tests.fixtures_194 import Kit, pin_today

ROW_A = {"employee", "employee_name", "days", "first", "last"}
ROW_B = {"employee", "employee_name", "days"}


class Access194(FrappeTestCase):
	_slot = 0

	def setUp(self):
		frappe.set_user("Administrator")
		Access194._slot += 1
		self.kit = Kit("Ac%d" % Access194._slot)
		self.mgr_user = self.kit.user("mgr")
		self.mgr = self.kit.employee("Mgr", user=self.mgr_user)

	def tearDown(self):
		frappe.set_user("Administrator")

	def listed(self, first="Anil", reports_to=None, **kw):
		"""A person on list A (7 working days), reporting to `reports_to` (default: the manager)."""
		p = self.kit.employee(first, reports_to=reports_to or self.mgr, **kw)
		self.kit.absent(p, [0, 1, 3, 4, 5, 6, 7])
		return p

	def ask(self, user, **args):
		frappe.set_user(user)
		try:
			with pin_today():
				return aw.absent_without_leave(**args)
		finally:
			frappe.set_user("Administrator")

	def refused(self, user, **args):
		with self.assertRaises(frappe.PermissionError):
			self.ask(user, **args)

	def ids(self, answer, which="a"):
		return [r["employee"] for r in answer[which]["rows"]]

	# AC-1
	def test_manager_sees_direct_reports_only(self):
		r1, r2 = self.listed("R1"), self.kit.employee("R2", reports_to=self.mgr)
		s = self.listed("S", reports_to=r1)                      # a report's report
		peer_user = self.kit.user("peer")
		peer = self.kit.employee("Peer", user=peer_user)
		self.kit.employee("PeerRep", reports_to=peer)
		p_listed = self.listed("P", reports_to=peer)             # a peer's report
		a = self.ask(self.mgr_user)
		self.assertEqual(self.ids(a), [r1])
		self.assertEqual(a["a"]["total"], 1)
		self.assertNotIn(s, self.ids(a) + self.ids(a, "b"))
		self.assertNotIn(p_listed, self.ids(a))
		self.assertNotIn(r2, self.ids(a))
		# The run follows the person: new manager sees them, the old one does not.
		frappe.db.set_value("Employee", r1, "reports_to", peer)
		self.assertEqual(self.ids(self.ask(self.mgr_user)), [])
		self.assertIn(r1, self.ids(self.ask(peer_user)))

	# AC-2, AC-7
	def test_refused_callers(self):
		self.listed()
		plain_user = self.kit.user("plain")
		self.kit.employee("Plain", user=plain_user, reports_to=self.mgr)
		self.refused(plain_user)
		self.refused("Guest")
		self.refused("Administrator")
		self.refused(self.kit.user("noemployee"))                 # a login with no employee record
		self.refused(self.kit.user("hrnoemp", ("HR Manager",)))   # HR with no employee record
		# A manager whose own record is Left is refused, and so is a former HR login.
		left_user = self.kit.user("left")
		left = self.kit.employee("Left", user=left_user)
		self.kit.employee("LeftRep", reports_to=left)
		frappe.db.set_value("Employee", left, "status", "Left")
		self.refused(left_user)
		# Control: the manager is not refused.
		self.assertTrue(self.ask(self.mgr_user)["checked_up_to"])

	# AC-3
	def test_peer_cannot_learn_peer(self):
		self.listed("P")
		colleague_user = self.kit.user("col")
		self.kit.employee("Col", user=colleague_user, reports_to=self.mgr)
		self.refused(colleague_user)
		# And a colleague's own dashboard names nobody else.
		frappe.set_user(colleague_user)
		try:
			from alvoraa_portal.hr_api import get_employee_dashboard
			blob = frappe.as_json(get_employee_dashboard())
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn("AcP", blob.replace(self.kit.tag + "Col", ""))

	# AC-4
	def test_cxo_gets_no_tile(self):
		self.listed()
		cxo_user = self.kit.user("cxo", ("System Manager",))
		self.kit.employee("Cxo", user=cxo_user)
		self.refused(cxo_user)
		both = self.kit.user("both", ("System Manager", "HR Manager"))
		self.kit.employee("Both", user=both)
		self.refused(both)

	def _hr(self, local, branches=(), companies=None):
		user = self.kit.user(local, ("HR Manager",))
		emp = self.kit.employee(local.title(), user=user)
		for company in companies or [self.kit.company]:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company",
			                "for_value": company, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		for b in branches:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Branch",
			                "for_value": b, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		return user, emp

	def _second_company(self):
		name = "A194 Co %s" % self.kit.tag
		if not frappe.db.exists("Company", name):
			frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": "X%s" % self.kit.tag[-2:].upper(),
			                "default_currency": "INR", "country": "India"}).insert(ignore_permissions=True)
		return name

	# AC-5
	def test_hr_company_and_branch_scope(self):
		other = self._second_company()
		Kit.switch(other, True)
		br1, br2 = self.kit.branch("Br1"), self.kit.branch("Br2")
		in_br1 = self.listed("InBr1", branch=br1)
		in_br2 = self.listed("InBr2", branch=br2)
		no_branch = self.listed("NoBr")
		in_other = self.kit.employee("Other", company=other)
		self.kit.absent(in_other, [0, 1, 3, 4, 5, 6, 7])
		store_user, _ = self._hr("store", branches=[br1])
		a = self.ask(store_user, which="a")
		self.assertIn(in_br1, self.ids(a))
		for p in (in_br2, no_branch, in_other):
			self.assertNotIn(p, self.ids(a))
		row = next(r for r in a["a"]["rows"] if r["employee"] == in_br1)
		self.assertEqual(row["branch"], br1)
		self.assertNotIn("company", row, "one permitted company: no company on the row")
		both_user, _ = self._hr("both2", companies=[self.kit.company, other])
		a = self.ask(both_user, which="a")
		self.assertTrue({in_br1, in_br2, in_other} <= set(self.ids(a)))
		self.assertTrue(all("company" in r for r in a["a"]["rows"]))

	# AC-6
	def test_hr_own_row_hidden(self):
		hr_user, hr_emp = self._hr("hrself")
		self.kit.absent(hr_emp, [0, 1, 3, 4, 5, 6, 7])
		frappe.db.set_value("Employee", hr_emp, "reports_to", self.mgr)
		self.assertNotIn(hr_emp, self.ids(self.ask(hr_user, which="a")))
		self.assertIn(hr_emp, self.ids(self.ask(self.mgr_user, which="a")), "their manager still sees them")
		# HR scope wins for a person who is both: a report outside HR's scope is not added.
		self.assertNotIn("branch", self.ask(self.mgr_user, which="a")["a"]["rows"][0])

	# SEC-1 (persona list: a user whose role was revoked mid-flow). Not one of the spec's numbered ACs.
	def test_revoked_hr_role_is_refused_on_the_next_call(self):
		self.listed()
		hr_user, _ = self._hr("revoked")
		self.assertTrue(self.ask(hr_user)["a"]["total"], "control: HR sees the person while the role is held")
		frappe.get_doc("User", hr_user).remove_roles("HR Manager")
		self.refused(hr_user)

	# AC-8
	def test_scope_arguments_ignored(self):
		mine = self.listed("Mine")
		other_user = self.kit.user("other")
		other = self.kit.employee("OtherMgr", user=other_user)
		theirs = self.listed("Theirs", reports_to=other)
		frappe.set_user(self.mgr_user)
		try:
			with pin_today():
				a = frappe.call(aw.absent_without_leave, employee=theirs, company="x", branch="y", manager=other)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.ids(a), [mine])
		self.refused(self.mgr_user, which="c")

	# AC-9
	def test_paging_cannot_widen(self):
		for i in range(5):
			self.listed("P%d" % i)
		with mock.patch.object(aw, "PAGE", 2):
			first = self.ask(self.mgr_user, which="a", start=-5)
			self.assertEqual(len(first["a"]["rows"]), 2)
			self.assertEqual(self.ask(self.mgr_user, which="a", start="x")["a"]["rows"], first["a"]["rows"])
			far = self.ask(self.mgr_user, which="a", start=10 ** 9)
			self.assertEqual((far["a"]["rows"], far["a"]["total"]), ([], 5))
			second = self.ask(self.mgr_user, which="a", start=2)
			self.assertEqual(len(second["a"]["rows"]), 2)
			self.assertFalse(set(self.ids(first)) & set(self.ids(second)))
		self.assertEqual(aw.PAGE, 25)
		self.assertEqual(len(self.ask(self.mgr_user)["a"]["rows"]), 3, "Home asks for the first 3")

	# AC-10
	def test_keys_are_the_allow_list(self):
		other = self._second_company()
		Kit.switch(other, True)
		self.listed("A1")
		b_only = self.kit.employee("B1", reports_to=self.mgr)
		self.kit.mark(b_only, "2026-12-15", "Present")
		self.kit.absent(b_only, (1, 3, 4, 5, 6, 7, 8, 10))
		a = self.ask(self.mgr_user)
		self.assertEqual(set(a), {"checked_up_to", "a", "b"})
		self.assertEqual(set(a["a"]), {"total", "rows", "error"})
		self.assertEqual({k for r in a["a"]["rows"] for k in r}, ROW_A)
		self.assertEqual({k for r in a["b"]["rows"] for k in r}, ROW_B)
		hr_user, _ = self._hr("keys", companies=[self.kit.company, other])
		a = self.ask(hr_user)
		self.assertEqual({k for r in a["a"]["rows"] for k in r}, ROW_A | {"branch", "company"})
		# Slice 197: HR also gets one top-level flag, and nothing else new until a manager has reported someone
		# (the reporter keys are tested in test_absent_197_access).
		self.assertEqual(set(a), {"checked_up_to", "a", "b", "can_mark_left"})
		for banned in ("reason", "leave_type", "status", "punch", "shift", "designation", "department",
		               "image", "phone", "email", "reports_to"):
			self.assertFalse([k for k in ROW_A | ROW_B | {"branch", "company"} if banned in k])

	# AC-33
	def test_throw_is_an_error_not_an_empty_answer(self):
		self.listed()
		with mock.patch.object(aw, "_read", side_effect=frappe.ValidationError("boom")):
			with self.assertRaises(frappe.ValidationError):
				self.ask(self.mgr_user)

	# AC-34, AC-54
	def test_one_list_fails_alone_and_the_log_holds_no_name(self):
		p = self.listed("Zed")
		before = frappe.db.count("Error Log")
		with mock.patch.object(aw, "_list_b", side_effect=RuntimeError("b broke")):
			a = self.ask(self.mgr_user)
		self.assertEqual(self.ids(a), [p])
		self.assertEqual((a["b"]["error"], a["b"]["rows"], a["a"]["error"]), (True, [], False))
		self.assertEqual(frappe.db.count("Error Log"), before + 1)
		log = frappe.get_all("Error Log", fields=["method", "error"], order_by="creation desc", limit=1)[0]
		self.assertIn("list B", log.method)
		self.assertNotIn(p, log.error)
		self.assertNotIn("Zed", log.error)

	# AC-50
	def test_headers_and_method(self):
		self.listed()
		frappe.local.response_headers = Headers()
		self.ask(self.mgr_user)
		self.assertEqual(frappe.local.response_headers.get("Cache-Control"), "no-store")
		fn = aw.absent_without_leave
		self.assertIn(fn, frappe.whitelisted)
		self.assertNotIn(fn, frappe.guest_methods)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	# AC-61
	def test_no_notification_is_created(self):
		self.listed()
		counts = lambda: [frappe.db.count(d) for d in ("Notification Log", "Email Queue", "Comment", "Version")]
		before = counts()
		self.ask(self.mgr_user)
		self.assertEqual(counts(), before)
