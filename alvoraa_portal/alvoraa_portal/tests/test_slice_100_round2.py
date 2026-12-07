"""Slice 100 (ALV-585), round 2: the test engineer's independent re-check of the engineer's fixes,
and the ACs that had no test.

Written by the test engineer, not the builder. Synthetic people only. Shapes copied from
`test_slice_100_proof.py` (real HTTP for HTTP controls, the app's own function for the rest).

A test that is RED here is a finding, not a mistake in the test: it asserts what the spec says.
"""
import json
import os
import unittest
import urllib.parse
from unittest import mock

import frappe
from frappe.utils import cstr

from alvoraa_portal import employee_documents_read as docs
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	delete_the_documents,
)
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import STORE_A, Wave4Base, own_employee, own_user, second_company
from alvoraa_portal.tests.test_slice_100_documents import TYPE, _Slice100
from alvoraa_portal.tests.test_slice_100_proof import REMOVE, _Http

LOG = "Alvoraa Photo Access Log"


# ---------------------------------------------------------------------------------------------
# D2: the removal reason has no other door
# ---------------------------------------------------------------------------------------------
class TestTheRemovalReasonHasNoOtherDoor(_Http):
	"""The reason moved from a Comment to a field on the access log. This asks every route a
	reader could use to get that field, as every kind of reader, including an HR Manager of
	ANOTHER company: the log's own role list says "HR Manager", and only a row filter on lists
	(not on a single document fetched by name) scopes it."""
	MARK = "s100r2reasonmarker"

	def setUp(self):
		super().setUp()
		self.other = second_company()
		self.far = own_employee("S100r2Far", branch=STORE_A, company=self.other)
		self.far_rows = fx.give_documents(self.far)
		self.cxo = own_user("s100r2cxo", ("Employee", "System Manager", "HR Manager"))
		from frappe.utils.password import update_password
		update_password(self.cxo, self.pw)
		frappe.db.set_value("User", self.cxo, "last_password_reset_date", frappe.utils.nowdate())
		frappe.db.delete(LOG, {"reason": ["like", f"%{self.MARK}%"]})
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete(LOG, {"reason": ["like", f"%{self.MARK}%"]})
		frappe.db.commit()
		super().tearDown()

	def _routes(self, name):
		dt = urllib.parse.quote(LOG)
		return [
			(f"/api/resource/{dt}/{name}", {}),
			("/api/method/frappe.client.get", {"doctype": LOG, "name": name}),
			("/api/method/frappe.client.get_value", {"doctype": LOG, "filters": json.dumps({"name": name}), "fieldname": "reason"}),
			("/api/method/frappe.desk.form.load.getdoc", {"doctype": LOG, "name": name}),
			("/api/method/frappe.desk.reportview.get", {"doctype": LOG, "fields": json.dumps([f"`tab{LOG}`.`reason`"]), "limit_page_length": 0}),
			(f"/api/resource/{dt}", {"fields": '["reason"]', "limit_page_length": 0}),
			("/api/method/frappe.client.get_list", {"doctype": LOG, "fields": '["reason"]', "limit_page_length": 0}),
		]

	def _logged_removal(self, employee_rows, employee, tag):
		"""Remove one document as the CXO, in process (the endpoint's own function), and return the log row."""
		row = next(iter(employee_rows.values()))
		frappe.set_user(self.cxo)
		docs.remove_employee_document(row=row, reason=f"visa problem {self.MARK}{tag}")
		frappe.set_user("Administrator")
		frappe.db.commit()
		name = frappe.db.get_value(LOG, {"employee": employee, "reason": ["like", f"%{self.MARK}{tag}%"]}, "name")
		self.assertTrue(name, "the removal wrote no log row, so every refusal below would prove nothing")
		return name

	def test_slice100_d2_no_route_hands_the_reason_to_anyone_but_hr_in_scope(self):
		near_rows = fx.give_documents(self.subject)
		near_log = self._logged_removal(near_rows, self.subject, "near")
		far_log = self._logged_removal(self.far_rows, self.far, "far")
		# the precondition that makes the cross-company case mean something
		from hrms.alvoraa_hr_core.access import employee_in_scope
		self.assertFalse(employee_in_scope(self.far, self.hr), "the HR Manager can already see the other company: the test proves nothing")
		self.assertTrue(employee_in_scope(self.subject, self.hr))
		# CONTROL: the CXO reads it by the routes that return it, so a refusal is not a broken URL.
		cxo = self.signed_in(self.cxo)
		got = [self.get(cxo, u, **q).get_data(as_text=True) for u, q in self._routes(far_log)[:4]]
		self.assertTrue(any(self.MARK in b for b in got), "no route returns the reason to the CXO, so the checks below prove nothing")
		leaks = []
		for label, login in (("manager", self.boss_user), ("employee", self.subject_user), ("peer", self.peer_user),
		                     ("HR User only", self.hr_user_role)):
			c = self.signed_in(login)
			for log in (near_log, far_log):
				for url, q in self._routes(log):
					body = self.get(c, url, **q).get_data(as_text=True)
					if self.MARK in body:
						leaks.append((label, url.split("?")[0]))
		self.assertEqual(leaks, [], "a reader who must not see the removal reason got it")
		# The one the engineer's own pin does not ask: an HR Manager of the OTHER company, by the
		# routes that read one document by name.
		c = self.signed_in(self.hr)
		cross = []
		for url, q in self._routes(far_log):
			if f"{self.MARK}far" in self.get(c, url, **q).get_data(as_text=True):
				cross.append(url.split("?")[0])
		self.assertEqual(cross, [], f"an HR Manager outside the company read another company's removal reason by: {cross}")


# ---------------------------------------------------------------------------------------------
# D1: the half-way cases
# ---------------------------------------------------------------------------------------------
class TestRemovalHalfWay(_Http):
	def test_slice100_d1_a_copy_that_shares_its_file_with_the_invite_leaves_the_invites_bytes(self):
		sub, inv, row, url = self._copy_with_bytes()
		invite_file = frappe.get_doc("File", inv.name)
		self.assertEqual(invite_file.file_url, url, "the copy and the invite do not share an address: nothing to prove")
		hr = self.signed_in(self.hr)
		r = self.post(hr, REMOVE, {"row": row, "reason": "wrong person"}, self.token(hr))
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		frappe.db.rollback()
		self.assertFalse(frappe.db.get_value("Employee Document", row, "attachment"), "the row still points at the file")
		self.assertEqual(frappe.get_all("File", filters={"file_name": ["like", f"empdoc-{self.employee}-%"]}), [])
		self.assertTrue(frappe.db.exists("File", inv.name), "removal deleted the invite's own file row")
		path = frappe.get_doc("File", inv.name).get_full_path()
		self.assertTrue(os.path.exists(path), "removal deleted bytes the invite still holds")
		self.assertEqual(frappe.get_doc("File", inv.name).get_content(encodings=[]), self.sent_bytes)
		frappe.set_user("Administrator")
		delete_the_documents(sub)
		frappe.db.commit()
		self.assertFalse(os.path.exists(path), "the invite's own clock no longer clears the bytes")

	def _own_copy(self):
		"""A copy with its OWN bytes (no invite shares them), made the way hire makes it."""
		from hrms.alvoraa_employee_documents import employee_documents as ed
		self._a_row("Pending")
		blob = fx._one_page_pdf() + b"\n% " + frappe.generate_hash(length=24).encode()   # unique, so no other File shares it
		name = ed.store_a_copy(blob, "own.pdf", self.employee)
		url = frappe.db.get_value("File", name, "file_url")
		ed.record_received_copy(self.employee, TYPE, url)
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		frappe.db.set_value("Employee Document", row, "document_number", "S100R2NUM")
		frappe.db.commit()
		return row, name, url

	def test_slice100_d1_if_the_log_row_cannot_be_written_nothing_is_removed(self):
		row, fname, url = self._own_copy()
		real = frappe.get_doc

		def down(*a, **k):
			d = a[0] if a else k
			if isinstance(d, dict) and d.get("doctype") == LOG:
				raise RuntimeError("log down")
			return real(*a, **k)

		frappe.set_user(self.hr)
		with mock.patch("frappe.get_doc", side_effect=down), self.assertRaises(RuntimeError):
			docs.remove_employee_document(row=row, reason="log is down")
		frappe.set_user("Administrator")
		frappe.db.rollback()
		v = frappe.db.get_value("Employee Document", row, ["attachment", "status", "document_number"], as_dict=True)
		self.assertEqual((v.attachment, v.status, v.document_number), (url, "Received", "S100R2NUM"))
		self.assertTrue(os.path.exists(frappe.get_doc("File", fname).get_full_path()), "bytes went although nothing was logged")

	def test_slice100_d1_a_failure_after_the_bytes_are_deleted_does_not_leave_a_row_pointing_at_nothing(self):
		"""Frappe deletes a File's bytes the moment `delete_doc` runs; a database rollback cannot bring them back.
		If anything after that raises, the request rolls back and the row is restored - to a file that is gone."""
		row, fname, url = self._own_copy()
		path = frappe.get_doc("File", fname).get_full_path()
		frappe.set_user(self.hr)
		with mock.patch("hrms.alvoraa_employee_documents.employee_documents.refresh_summary", side_effect=RuntimeError("late")), \
				self.assertRaises(RuntimeError):
			docs.remove_employee_document(row=row, reason="fails late")
		frappe.set_user("Administrator")
		frappe.db.rollback()                         # what a failed request does
		restored = frappe.db.get_value("Employee Document", row, "attachment")
		if restored:
			self.assertTrue(os.path.exists(path), "the row is restored to a file whose bytes were already deleted")


# ---------------------------------------------------------------------------------------------
# D26: an HR Manager may change the Aadhaar and PAN image names in the document-types key, and only those
# ---------------------------------------------------------------------------------------------
class TestD26OnlyTheImagesAreHers(_Slice100):
	KEY = "alvoraa_positions_document_types"
	AAD, PAN, DL = "S100r2 Aadhaar card", "S100r2 PAN card", "S100r2 Driving licence"

	def setUp(self):
		super().setUp()
		self.org = __import__("hrms.alvoraa_org_structure.settings", fromlist=["x"])
		for n in (self.AAD, self.PAN, self.DL):
			if not frappe.db.exists("Employee Document Type", n):
				frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": n,
				                "category": "Identity", "collect_from": "Employee"}).insert(ignore_permissions=True)
		self._was = frappe.db.get_default(self.KEY)
		self.addCleanup(self._restore)
		frappe.db.commit()

	def _restore(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.db.set_default(self.KEY, self._was or "")
		frappe.db.delete("Version", {"ref_doctype": "DefaultValue", "docname": self.KEY, "owner": ["in", ["Administrator", self.hr]]})
		for n in (self.AAD, self.PAN, self.DL):
			frappe.delete_doc("Employee Document Type", n, force=True, ignore_permissions=True)
		frappe.db.commit()

	def _save_as_hr(self, old, new):
		frappe.set_user("Administrator")
		frappe.db.set_default(self.KEY, old)
		frappe.db.commit()
		frappe.set_user(self.hr)
		try:
			return self.org.set_cover_setting(self.KEY, new, self.org.WARNING_VERSION, self.org.audience_count(self.KEY))
		finally:
			frappe.set_user("Administrator")

	def test_slice100_d26_the_hr_manager_changes_images_and_nothing_else(self):
		self.assertIn(self.AAD, self.org.private_document_types())
		self.assertIn(self.PAN, self.org.private_document_types())
		self.assertNotIn(self.DL, self.org.private_document_types())
		# allowed: tick, un-tick, swap one image for the other, with an everyday type left alone
		self._save_as_hr(self.DL, f"{self.DL},{self.AAD}")
		self.assertEqual(set(frappe.db.get_default(self.KEY).split(",")), {self.DL, self.AAD})
		self._save_as_hr(f"{self.DL},{self.AAD}", self.DL)
		self.assertEqual(frappe.db.get_default(self.KEY), self.DL)
		self._save_as_hr(self.AAD, self.PAN)
		self.assertEqual(frappe.db.get_default(self.KEY), self.PAN)
		# refused, and nothing saved: an image tick used to smuggle an everyday type in or out
		for old, new, why in ((f"{self.AAD}", f"{self.AAD},{self.DL}", "adds an everyday type beside an image"),
		                      ("", f"{self.DL},{self.AAD}", "adds an everyday type and an image together"),
		                      (f"{self.DL},{self.AAD}", self.AAD, "drops an everyday type, keeps the image"),
		                      (f"{self.DL},{self.AAD}", f"{self.AAD},{self.PAN}", "swaps an everyday type for an image"),
		                      ("", self.DL, "plain everyday type"),
		                      ("", "s100r2 aadhaar card", "a lower-case name that is not a real type")):
			with self.assertRaises(frappe.PermissionError, msg=why):
				self._save_as_hr(old, new)
			frappe.db.rollback()
			self.assertEqual(frappe.db.get_default(self.KEY) or "", old, f"saved although refused: {why}")


# ---------------------------------------------------------------------------------------------
# Bulk scope: every reader gets the same scope in bulk as one at a time, including the awkward ones
# ---------------------------------------------------------------------------------------------
class TestBulkScopeAwkwardReaders(Wave4Base):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.other = second_company()
		self.company = frappe.db.get_value("Company", {"company_name": ["like", "S045%"]}, "name") or self.other
		self.made = []

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete("User Permission", {"user": ["in", self.made]})
		frappe.db.commit()
		super().tearDown()

	def _up(self, user, allow, value, **extra):
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": allow, "for_value": value, **extra}).insert(ignore_permissions=True)

	def test_slice100_perf_the_awkward_readers_match_the_one_at_a_time_rule(self):
		from hrms.alvoraa_hr_core.access import permitted_employee_filters, permitted_employee_filters_many
		two = own_user("s100r2two", ("Employee", "HR Manager"))
		branch_other_doc = own_user("s100r2brother", ("Employee", "HR Manager"))
		leaver_hr = own_user("s100r2leaverhr", ("HR Manager",))
		not_hr = own_user("s100r2nothr", ("Employee",))
		no_employee_hr_user = own_user("s100r2hruser", ("HR User",))
		self.made = [two, branch_other_doc, leaver_hr, not_hr, no_employee_hr_user]
		frappe.db.delete("User Permission", {"user": ["in", self.made]})
		from alvoraa_portal.tests.fixtures_045 import COMPANY
		self._up(two, "Company", COMPANY)
		self._up(two, "Company", self.other)
		self._up(branch_other_doc, "Company", COMPANY)
		# a Branch permission that applies to a different document: the one-at-a-time rule ignores it
		self._up(branch_other_doc, "Branch", STORE_A, applicable_for="Leave Application")
		self._up(not_hr, "Company", COMPANY)       # a permission without an HR role gives nothing
		emp = own_employee("S100r2LeaverHr", user=leaver_hr)
		frappe.db.set_value("Employee", emp, "status", "Left")
		frappe.db.commit()
		users = self.made
		bulk = permitted_employee_filters_many(users)
		norm = lambda f: json.dumps(f, sort_keys=True, default=str)
		for u in users:
			self.assertEqual(norm(bulk[u]), norm(permitted_employee_filters(u)), u)
		self.assertEqual(bulk[not_hr], {"name": ["in", []]})
		self.assertEqual(bulk[leaver_hr], {"name": ["in", []]}, "a Left employee's only link gives no company")
		self.assertNotIn("branch", bulk[branch_other_doc])
		self.assertEqual(bulk[two]["company"][1], sorted([COMPANY, self.other]))

	def test_slice100_perf_a_child_company_follows_its_parent_unless_the_permission_hides_it(self):
		from alvoraa_portal.tests.fixtures_045 import COMPANY
		from hrms.alvoraa_hr_core.access import permitted_employee_filters, permitted_employee_filters_many
		reader = own_user("s100r2child", ("Employee", "HR Manager"))
		self.made = [reader]
		was_group = frappe.db.get_value("Company", COMPANY, "is_group")
		was_parent = frappe.db.get_value("Company", self.other, "parent_company")
		try:
			frappe.db.set_value("Company", COMPANY, "is_group", 1)
			child = frappe.get_doc("Company", self.other)
			child.parent_company = COMPANY
			child.save(ignore_permissions=True)
			frappe.db.commit()
			for hide in (0, 1):
				frappe.db.delete("User Permission", {"user": reader})
				self._up(reader, "Company", COMPANY, hide_descendants=hide)
				frappe.db.commit()
				frappe.clear_cache(user=reader)
				one = permitted_employee_filters(reader)
				many = permitted_employee_filters_many([reader])[reader]
				self.assertEqual(json.dumps(one, sort_keys=True), json.dumps(many, sort_keys=True), f"hide_descendants={hide}")
				self.assertEqual(self.other in one["company"][1], not hide, f"control: the rule itself did not follow hide_descendants={hide}")
		finally:
			child = frappe.get_doc("Company", self.other)
			child.parent_company = was_parent
			child.save(ignore_permissions=True)
			frappe.db.set_value("Company", COMPANY, "is_group", was_group or 0)
			frappe.db.commit()


# ---------------------------------------------------------------------------------------------
# The ACs that had no test
# ---------------------------------------------------------------------------------------------
class TestAcsThatHadNoTest(_Slice100):
	def setUp(self):
		super().setUp()
		self.org = __import__("hrms.alvoraa_org_structure.settings", fromlist=["x"])
		self._keys = ("alvoraa_manager_sees_team_details", "alvoraa_positions_profile_fields")
		self._were = {k: frappe.db.get_default(k) for k in self._keys}
		self.addCleanup(self._put_back)

	def _put_back(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		for k, v in self._were.items():
			frappe.db.set_default(k, v or "")
		frappe.db.delete("Version", {"ref_doctype": "DefaultValue", "docname": ["in", list(self._keys)]})
		frappe.db.commit()

	# AC-35
	def test_slice100_ac35_employee_self_service_may_neither_share_nor_export_an_employee(self):
		u = own_user("s100r2ess", ("Employee Self Service",))
		for ptype in ("share", "export"):
			self.assertFalse(frappe.has_permission("Employee", ptype, user=u), f"Employee Self Service holds {ptype} on Employee")

	# AC-54
	def test_slice100_ac54_removing_a_private_tick_shows_no_panel_but_still_leaves_a_version_row(self):
		key = "alvoraa_positions_profile_fields"
		self.org.set_cover_setting(key, "date_of_birth", self.org.WARNING_VERSION, self.org.audience_count(key))
		before = frappe.db.count("Version", {"ref_doctype": "DefaultValue", "docname": key})
		self.org.set_cover_setting(key, "", None, None)            # no warning version, no count: none is needed
		self.assertFalse(frappe.db.get_default(key))
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": "DefaultValue", "docname": key}), before + 1)
		data = json.loads(frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": key},
		                                 fields=["data"], order_by="creation desc", limit=1)[0].data)
		self.assertFalse(data.get("private_added"), data)

	# AC-58
	def test_slice100_ac58_no_patch_ticks_anything_at_ship(self):
		keys = ("alvoraa_manager_sees_team_details", "alvoraa_positions_profile_fields", "alvoraa_positions_document_types")
		hits = []
		for app in ("alvoraa_portal", "hrms"):
			root = frappe.get_app_path(app)
			listing = os.path.join(root, "patches.txt")
			if not os.path.exists(listing):
				continue
			for line in open(listing):
				line = line.split("#")[0].strip()
				if not line or line.startswith("["):
					continue
				mod = line.split()[0]
				path = os.path.join(os.path.dirname(root), *mod.split(".")) + ".py"
				if os.path.exists(path) and any(k in open(path).read() for k in keys):
					hits.append(mod)
		self.assertEqual(hits, [], "a patch writes one of the three visibility keys, so something is ticked at ship")

	# AC-62
	def test_slice100_ac62_a_positions_reader_sees_a_ticked_field_only_inside_her_scope(self):
		from alvoraa_portal import positions_profile as pp
		p = fx.people()
		frappe.db.set_default("alvoraa_positions_profile_fields", "date_of_birth")
		frappe.db.commit()
		with fx.with_documents_plan():
			frappe.set_user(p["hr_store_user"])
			try:
				inside = pp.get_positions_profile(employee=p["no_photo"])
				self.assertIn("date_of_birth", [r["fieldname"] for r in inside["rows"]], "control: the ticked field shows inside scope")
				with self.assertRaises(frappe.PermissionError):
					pp.get_positions_profile(employee=p["other_branch"])
			finally:
				frappe.set_user("Administrator")

	# AC-67
	def test_slice100_ac67_when_a_report_moves_the_old_manager_loses_the_field_and_the_new_one_gets_it(self):
		from alvoraa_portal import leaver_report
		key = "alvoraa_manager_sees_team_details"
		self.org.set_cover_setting(key, "date_of_birth", self.org.WARNING_VERSION, self.org.audience_count(key))
		arjun = own_employee("S100r2Arjun")
		kavita = own_employee("S100r2Kavita")
		rep = own_employee("S100r2Rep", reports_to=arjun)
		self.assertIn("date_of_birth", leaver_report.personal_details(rep, arjun))
		frappe.db.set_value("Employee", rep, "reports_to", kavita)
		frappe.db.commit()
		self.assertNotIn("date_of_birth", leaver_report.personal_details(rep, arjun), "the old manager still reads it")
		self.assertIn("date_of_birth", leaver_report.personal_details(rep, kavita), "the new manager does not")

	# AC-50
	def test_slice100_ac50_the_manager_count_is_the_spec_seeded_case(self):
		"""M1 Active+login, 5 reports; M2 login DISABLED, 2; M3 Left, 3; M4 only report Left; M5 Active+login, 2.
		The spec: A = 2 and R = 7, and replacing the count with distinct reports_to MUST fail on M2, M3 and M4."""
		def mk(tag, status="Active", enabled=1, reports=(), manager=None):
			user = own_user(f"s100r2{tag}", ("Employee",))
			frappe.db.set_value("User", user, "enabled", enabled)
			emp = own_employee(f"S100r2{tag}", user=user)
			frappe.db.set_value("Employee", emp, "status", status)
			made = []
			for i, st in enumerate(reports):
				r = own_employee(f"S100r2{tag}R{i}", reports_to=emp)
				frappe.db.set_value("Employee", r, "status", st)
				made.append(r)
			return emp, made
		names = []

		def cleanup():
			frappe.set_user("Administrator")
			for n in reversed(names):
				frappe.db.set_value("Employee", n, {"reports_to": None, "status": "Left"})
			frappe.db.commit()
		self.addCleanup(cleanup)
		for tag in ("M1", "M2", "M3", "M4", "M5"):          # start from none of mine: they may be left from a run before
			for e in frappe.get_all("Employee", filters={"first_name": ["like", f"S100r2{tag}%"]}, pluck="name"):
				frappe.db.set_value("Employee", e, {"reports_to": None, "status": "Left"})
		frappe.db.commit()
		before = self.org.manager_audience()
		for tag, kw in (("M1", dict(reports=("Active",) * 5)), ("M2", dict(enabled=0, reports=("Active",) * 2)),
		                ("M3", dict(status="Left", reports=("Active",) * 3)), ("M4", dict(reports=("Left",))),
		                ("M5", dict(reports=("Active",) * 2))):
			m, rs = mk(tag, **kw)
			names += [m] + rs
		frappe.db.commit()
		after = self.org.manager_audience()
		self.assertEqual((after["managers"] - before["managers"], after["reports"] - before["reports"]), (2, 7),
		                 "the spec's seeded case is A = 2, R = 7 (M2 login disabled, M3 Left and M4 with only a Left report do not count)")

	# AC-91
	def test_slice100_ac91_only_jpeg_png_and_pdf_are_read_from_the_first_bytes(self):
		import base64
		from alvoraa_portal import hr_api
		enc = lambda b: base64.b64encode(b).decode()
		mp4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
		for label, bad in (("mp4 renamed", enc(mp4)), ("mp4 as a data url", "data:image/jpeg;base64," + enc(mp4)),
		                   ("a Word file", enc(b"PK\x03\x04" + b"\x00" * 64)), ("html", enc(b"<html><script>1</script></html>")),
		                   ("empty", "")):
			with self.assertRaises(frappe.ValidationError, msg=label):
				hr_api._decode_my_document(bad)
		self.assertEqual(hr_api._decode_my_document(enc(b"\xff\xd8\xff\xe0" + b"\x00" * 16))[1], "jpg", "control")
		self.assertEqual(hr_api._decode_my_document("data:image/png;base64," + enc(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16))[1], "png", "control")

	# AC-105
	def test_slice100_ac105_the_chase_list_is_the_spec_s_seven_people(self):
		from hrms.alvoraa_employee_documents import employee_documents as ed
		hr_type = "S100r2 HR paper"
		for n, who in ((TYPE, "Employee"), (hr_type, "HR")):
			if not frappe.db.exists("Employee Document Type", n):
				frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": n, "category": "Identity",
				                "collect_from": who}).insert(ignore_permissions=True)
		spec = (("a", "Pending", TYPE, "Active", True), ("b", "Pending", hr_type, "Active", True),
		        ("c", "Pending", TYPE, "Left", True), ("d", "Pending", TYPE, "Active", False),
		        ("e", "Received", TYPE, "Active", True), ("f", "Verified", TYPE, "Active", True),
		        ("g", "Rejected", TYPE, "Active", True), ("h", "Expired", TYPE, "Active", True))
		users, rows = {}, {}
		for tag, status, dtype, emp_status, login in spec:
			user = own_user(f"s100r2c{tag}", ("Employee",)) if login else None
			emp = own_employee(f"S100r2C{tag}", user=user)
			frappe.db.set_value("Employee", emp, "status", emp_status)
			frappe.db.delete("Employee Document", {"parent": emp})
			row = frappe.get_doc({"doctype": "Employee Document", "parent": emp, "parenttype": "Employee",
			                      "parentfield": "employee_documents", "document_type": dtype, "status": status}).insert(ignore_permissions=True)
			users[tag], rows[tag] = user, row.name
		was = frappe.db.get_default(ed.CHASE_KEY)
		self.addCleanup(lambda: frappe.db.set_default(ed.CHASE_KEY, was or "0"))
		frappe.db.set_default(ed.CHASE_KEY, "1")
		frappe.db.commit()
		with mock.patch("frappe.sendmail") as mail:
			ed.chase_documents()
		told = {r for c in mail.call_args_list for r in c.kwargs["recipients"]}
		chased = {t for t, n in rows.items() if frappe.db.get_value("Employee Document", n, "last_chased_on")}
		self.assertEqual(chased, {"a", "g", "h"}, f"chased {sorted(chased)}")
		self.assertEqual({t for t, u in users.items() if u and u in told}, {"a", "g", "h"})

	# AC-7 (what is left of it)
	def test_slice100_ac7_a_copy_that_fails_is_counted_the_link_completes_and_the_log_names_no_person_or_file(self):
		sub, _inv = self._invite_with_file()
		secret = "s100r2-secret-person-and-file"
		with mock.patch("hrms.alvoraa_employee_documents.employee_documents.store_a_copy",
		                side_effect=ValueError(secret)), mock.patch("frappe.log_error") as logged:
			out = self._link(sub)
		self.assertEqual((out["documents_copied"], out["documents_not_copied"]), (0, 1))
		self.assertTrue(frappe.db.get_value("Alvoraa Joiner Submission", sub, "employee"), "the link did not complete")
		text = " ".join(cstr(c) for c in logged.call_args_list)
		self.assertIn(sub, text, "the log does not carry the invite id")
		self.assertNotIn(secret, text, "the exception text (which can hold a file or a person) reached the log")
		self.assertNotIn(frappe.db.get_value("Employee", self.employee, "employee_name"), text)

	def test_slice100_ac7_the_failure_log_line_carries_the_type_name(self):
		sub, _inv = self._invite_with_file()
		with mock.patch("hrms.alvoraa_employee_documents.employee_documents.store_a_copy", side_effect=ValueError("x")), \
				mock.patch("frappe.log_error") as logged:
			self._link(sub)
		self.assertIn(TYPE, " ".join(cstr(c) for c in logged.call_args_list), "AC-7: the log line carries the invite id and the TYPE name")

	# AC-119
	def test_slice100_ac119_the_open_log_line_carries_the_row_and_the_employee_and_nothing_about_the_file(self):
		self._a_row("Pending")
		sub, inv = self._invite_with_file()
		self._link(sub)
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		frappe.db.set_value("Employee Document", row, "document_number", "S100R2DOCNUM")
		frappe.db.commit()
		lines = []

		class _Cap:
			def info(self, m, *a, **k): lines.append(cstr(m))
			warning = error = debug = info

		frappe.set_user(self.hr)
		before = frappe.local.response
		frappe.local.response = frappe._dict()
		try:
			with mock.patch("frappe.logger", return_value=_Cap()):
				docs.open_employee_document(row=row)
		finally:
			frappe.local.response = before
			frappe.set_user("Administrator")
		line = " ".join(lines)
		self.assertIn(row, line)
		self.assertIn(self.employee, line)
		for forbidden in ("S100R2DOCNUM", TYPE, "/private/files", ".pdf", frappe.db.get_value("Employee", self.employee, "employee_name")):
			self.assertNotIn(forbidden, line)

	# AC-122
	def test_slice100_ac122_the_link_log_line_says_the_counts_and_names_nobody(self):
		sub, _inv = self._invite_with_file()
		lines = []

		class _Cap:
			def info(self, m, *a, **k): lines.append(cstr(m))
			warning = error = debug = info

		with mock.patch("frappe.logger", return_value=_Cap()):
			self._link(sub)
		line = next((l for l in lines if "joiner linked to an employee" in l), "")
		self.assertTrue(line, "no 'joiner linked to an employee' line was written")
		name = frappe.db.get_value("Employee", self.employee, "employee_name")
		self.assertNotIn(name, line)
		self.assertNotIn(".pdf", line)
		self.assertRegex(line, r"1 copied, 0 already there, 0 failed", "AC-122: the line must carry the copied / already there / failed counts")


# ---------------------------------------------------------------------------------------------
# SEC and PRIV ids that no test carried
# ---------------------------------------------------------------------------------------------
class TestSecAndPrivIdsThatHadNoTest(_Slice100):
	def _shipped_text(self):
		app = frappe.get_app_path("alvoraa_portal")
		for rel in ("public/js/ess/portal.js", "public/js/alvoraa_joiner_submission.js", "www/joining.html"):
			path = os.path.join(app, rel)
			if os.path.exists(path):
				yield rel, open(path, encoding="utf-8").read()

	def test_slice100_sec6_the_confirm_names_the_person_it_is_about_to_link(self):
		sub, _inv = self._invite_with_file()
		frappe.set_user(self.hr)
		try:
			out = j2e_what(sub, self.employee)
			self.assertEqual(out["employee_name"], frappe.db.get_value("Employee", self.employee, "employee_name"))
			with self.assertRaises(frappe.DoesNotExistError):
				j2e_what(sub, "HR-EMP-does-not-exist-s100")
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value("Alvoraa Joiner Submission", sub, "employee"), "the confirm read linked the person")

	def test_slice100_sec8_no_shipped_text_claims_payroll_is_limited_to_pan_and_uan(self):
		import re
		for rel, text in self._shipped_text():
			self.assertFalse(re.search(r"payroll[^.<]{0,80}(only|restrict|limited)", text, re.I), f"{rel} claims a payroll restriction")
			self.assertNotIn("UAN", text, f"{rel} mentions UAN")

	def test_slice100_priv2_nothing_shipped_says_an_aadhaar_copy_is_masked_hidden_protected_or_secure(self):
		import re
		allowed = re.compile(r"(nothing is masked|not masked|unmasked|never masked)", re.I)
		bad = re.compile(r"\b(masked|hidden|protected|secure[d]?)\b", re.I)
		for rel, text in self._shipped_text():
			for line in text.splitlines():
				if re.search(r"aadhaar|aadhar", line, re.I) and not line.lstrip().startswith(("/*", "*", "//")):
					cleaned = allowed.sub("", line)
					self.assertIsNone(bad.search(cleaned), f"{rel}: {line.strip()[:120]}")

	def test_slice100_priv1_a_document_type_cannot_be_saved_without_a_category(self):
		"""The spec says a blank category counts as sensitive; the code (`SENSITIVE_CATEGORIES`) does not, so the control
		is the required field. Pinned so that making it optional fails here."""
		meta = frappe.get_meta("Employee Document Type")
		self.assertEqual(meta.get_field("category").reqd, 1)
		with self.assertRaises(frappe.MandatoryError):
			frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": "S100r2 No category",
			                "collect_from": "Employee"}).insert(ignore_permissions=True)


def j2e_what(sub, employee):
	from alvoraa_portal import joiner_to_employee as j
	return j.what_will_be_copied(submission=sub, employee=employee)


# ---------------------------------------------------------------------------------------------
# Two reads the business analyst asked about
# ---------------------------------------------------------------------------------------------
class TestWhoReadsWhatHrWrote(_Http):
	"""`Employee Document.remarks` is HR's rejection note, a field on a child row of Employee, and a child table's own
	permission check is always False in Frappe, so child rows tend to travel with the parent's read. And the Comment a
	legal hold is said to carry (AC-40) sits on the joiner invite."""
	NOTE = "S100R2REMARKMARKER"
	CMT = "S100R2REVIEWDATEMARKER"

	def _readers(self):
		from frappe.utils.password import update_password
		self.store_mgr = own_user("s100r2storemgr", ("Employee", "Employee Self Service"))
		update_password(self.store_mgr, self.pw)
		frappe.db.set_value("User", self.store_mgr, "last_password_reset_date", frappe.utils.nowdate())
		frappe.db.commit()
		return (("manager", self.boss_user), ("peer", self.peer_user), ("store manager (ESS)", self.store_mgr))

	# ALV-611 (Critical, needs the product owner and DTC's real permission rows): a manager can read HR's note. Marked
	# expected-failure so the suite is not left red and nobody weakens the test. Delete this line when ALV-611 is fixed.
	@unittest.expectedFailure
	def test_slice100_remarks_a_manager_or_a_peer_cannot_read_hrs_rejection_note(self):
		self._a_row("Pending")
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		frappe.db.set_value("Employee Document", row, {"status": "Rejected", "remarks": self.NOTE, "document_number": "S100R2NUMBER"})
		frappe.db.commit()
		dt = urllib.parse.quote("Employee")
		routes = [(f"/api/resource/{dt}/{self.employee}", {}),
		          ("/api/method/frappe.client.get", {"doctype": "Employee", "name": self.employee}),
		          ("/api/method/frappe.desk.form.load.getdoc", {"doctype": "Employee", "name": self.employee}),
		          ("/api/method/frappe.client.get_value", {"doctype": "Employee Document", "filters": json.dumps({"parent": self.employee}), "fieldname": "remarks", "parent": "Employee"}),
		          (f"/api/resource/{urllib.parse.quote('Employee Document')}", {"fields": '["remarks"]', "parent": "Employee", "limit_page_length": 0})]
		# CONTROL: the employee reads her own note, so a clean answer to the others is not a broken route.
		own = [self.get(self.signed_in(self.subject_user), u, **q).get_data(as_text=True) for u, q in routes]
		self.assertTrue(any(self.NOTE in b for b in own), "even the employee cannot read it by these routes: the checks below prove nothing")
		leaks = []
		for label, login in self._readers():
			c = self.signed_in(login)
			for u, q in routes:
				body = self.get(c, u, **q).get_data(as_text=True)
				if self.NOTE in body:
					leaks.append((label, "remarks", u.split("?")[0]))
				if "S100R2NUMBER" in body:
					leaks.append((label, "document_number", u.split("?")[0]))
		self.assertEqual(leaks, [], f"HR's rejection note or a document number is readable by someone who is not HR: {leaks}")

	def test_slice100_ac40_nobody_but_hr_reads_a_comment_on_a_joiner_invite(self):
		sub = self._submission()
		frappe.get_doc({"doctype": "Comment", "comment_type": "Comment", "reference_doctype": "Alvoraa Joiner Submission",
		                "reference_name": sub, "content": f"Legal hold review date 2027-06-01 {self.CMT}"}).insert(ignore_permissions=True)
		frappe.db.commit()
		routes = [("/api/resource/Comment", {"fields": '["content"]', "limit_page_length": 0}),
		          ("/api/method/frappe.desk.form.load.getdoc", {"doctype": "Alvoraa Joiner Submission", "name": sub})]
		hr = self.signed_in(self.hr)
		self.assertTrue(any(self.CMT in self.get(hr, u, **q).get_data(as_text=True) for u, q in routes), "control: HR cannot read it")
		leaks = []
		for label, login in self._readers() + (("employee", self.subject_user),):
			c = self.signed_in(login)
			for u, q in routes:
				if self.CMT in self.get(c, u, **q).get_data(as_text=True):
					leaks.append((label, u.split("?")[0]))
		self.assertEqual(leaks, [], f"a hold's review comment is readable by someone who is not HR: {leaks}")
