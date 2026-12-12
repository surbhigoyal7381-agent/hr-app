"""Slice 100 (ALV-585): the documents a joiner sent become the employee's own.

Part A, the copy and its door; Part D, the server rule for who may replace a
document. Every test names the slice so a bad merge that drops the feature fails.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import hr_api, joiner_public, joiner_to_employee as j2e
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	delete_the_documents,
)
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests import test_joiner_to_employee_082 as t082
from hrms.alvoraa_employee_documents import employee_documents as ed

TYPE = "S100Passport"


class _Slice100(t082._Base):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		frappe.db.delete("Employee Document", {"parent": self.employee, "document_type": TYPE})
		if not frappe.db.exists("Employee Document Type", TYPE):
			frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": TYPE,
			                "category": "Identity", "collect_from": "Employee",
			                "has_expiry": 1}).insert(ignore_permissions=True)
		# ALV-642: a passport does expire, and only a type with expiry switched on
		# can ever be expired now. Set it on a type an earlier run already made.
		frappe.db.set_value("Employee Document Type", TYPE, "has_expiry", 1, update_modified=False)
		frappe.clear_document_cache("Employee Document Type", TYPE)
		self._was = frappe.db.get_default(joiner_public.TICKED_DOCS_KEY)
		frappe.db.set_default(joiner_public.TICKED_DOCS_KEY, TYPE)
		self._rows = []
		self.addCleanup(self._restore)

	def _restore(self):
		frappe.set_user("Administrator")
		frappe.db.set_default(joiner_public.TICKED_DOCS_KEY, self._was or "")
		# Every row of this type, including the ones the copy itself appended.
		frappe.db.delete("Employee Document", {"parent": self.employee, "document_type": TYPE})
		for name in frappe.get_all("File", filters={"file_name": ["like", f"{ed.COPY_PREFIX}{self.employee}-%"]}, pluck="name"):
			frappe.delete_doc("File", name, force=True, ignore_permissions=True, delete_permanently=True)
		frappe.db.commit()

	def _invite_with_file(self, content=None):
		sub = self._submission()
		row = frappe.get_doc({
			"doctype": "File", "file_name": f"joiner-{sub}-{TYPE}.pdf",
			"attached_to_doctype": "Alvoraa Joiner Submission", "attached_to_name": sub,
			"is_private": 1, "content": content or fx._one_page_pdf(),
		}).insert(ignore_permissions=True)
		self._files.append(row.name)
		return sub, row

	def _link(self, sub):
		frappe.set_user(self.hr)
		try:
			return j2e.link_the_employee(submission=sub, employee=self.employee)
		finally:
			frappe.set_user("Administrator")

	def _a_row(self, status="Pending", attachment=None):
		row = frappe.get_doc({
			"doctype": "Employee Document", "parent": self.employee, "parenttype": "Employee",
			"parentfield": "employee_documents", "document_type": TYPE, "status": status,
			"attachment": attachment}).insert(ignore_permissions=True)
		self._rows.append(row.name)
		return row.name

	def _copy_row(self):
		return frappe.get_all("File", filters={"file_name": ["like", f"{ed.COPY_PREFIX}{self.employee}-%"]},
		                      fields=["name", "file_url", "content_hash", "owner", "attached_to_doctype",
		                              "attached_to_name", "is_private"])


class TestTheCopyAtHire(_Slice100):
	def test_slice100_copy_is_private_unattached_and_owned_by_administrator(self):
		sub, _inv = self._invite_with_file()
		out = self._link(sub)
		self.assertEqual(out["documents_copied"], 1)
		copies = self._copy_row()
		self.assertEqual(len(copies), 1)
		c = copies[0]
		self.assertEqual(c.owner, "Administrator")
		self.assertFalse(c.attached_to_doctype)
		self.assertFalse(c.attached_to_name)
		self.assertEqual(c.is_private, 1)
		self.assertTrue(c.content_hash)

	def test_slice100_copy_bytes_survive_the_invite_delete_when_they_share_an_address(self):
		"""OPS-39 lane 1."""
		import os

		original = fx._one_page_pdf()
		sub, inv = self._invite_with_file(original)
		self._link(sub)
		c = self._copy_row()[0]
		self.assertTrue(frappe.db.exists("File", inv.name), "the invite's file moved")
		delete_the_documents(sub)
		self.assertFalse(frappe.db.exists("File", inv.name))
		f = frappe.get_doc("File", c.name)
		self.assertTrue(os.path.exists(f.get_full_path()), "the copy's bytes went with the invite")
		self.assertEqual(f.get_content(encodings=[]), original)

	def test_slice100_copy_bytes_survive_when_the_invite_has_no_hash(self):
		"""OPS-39 lane 2: no match, so the copy writes its own bytes."""
		import os

		original = fx._one_page_pdf()
		sub, inv = self._invite_with_file(original)
		frappe.db.set_value("File", inv.name, "content_hash", None)
		self._link(sub)
		c = self._copy_row()[0]
		self.assertNotEqual(c.file_url, inv.file_url, "lane 2 should own its address")
		delete_the_documents(sub)
		f = frappe.get_doc("File", c.name)
		self.assertTrue(os.path.exists(f.get_full_path()))
		self.assertEqual(f.get_content(encodings=[]), original)

	def test_slice100_a_source_missing_on_disk_is_counted_and_leaves_no_copy(self):
		import os

		sub, inv = self._invite_with_file()
		os.remove(frappe.get_doc("File", inv.name).get_full_path())
		out = self._link(sub)
		self.assertEqual(out["documents_not_copied"], 1)
		self.assertEqual(out["documents_copied"], 0)
		self.assertEqual(self._copy_row(), [])
		self.assertTrue(frappe.db.get_value(t082.DOCTYPE, sub, "employee"), "the link must still complete")

	def test_slice100_the_checklist_row_becomes_received_not_verified(self):
		row = self._a_row("Pending")
		sub, _inv = self._invite_with_file()
		self._link(sub)
		r = frappe.db.get_value("Employee Document", row, ["status", "attachment", "verified_by"], as_dict=True)
		self.assertEqual(r.status, "Received")
		self.assertTrue(r.attachment)
		self.assertFalse(r.verified_by)

	def test_slice100_saving_the_employee_does_not_attach_the_copy(self):
		self._a_row("Pending")
		sub, _inv = self._invite_with_file()
		self._link(sub)
		c = self._copy_row()[0]
		frappe.get_doc("Employee", self.employee).save(ignore_permissions=True)
		self.assertFalse(frappe.db.get_value("File", c.name, "attached_to_name"))


	def test_slice100_a_type_not_on_the_checklist_gets_a_row_with_the_copy_unattached(self):
		sub, _inv = self._invite_with_file()
		self._link(sub)
		self.assertEqual(frappe.db.count("Employee Document", {"parent": self.employee, "document_type": TYPE}), 1)
		frappe.get_doc("Employee", self.employee).save(ignore_permissions=True)
		c = self._copy_row()[0]
		self.assertFalse(c.attached_to_name, "an Employee save attached the copy to the Employee")


class TestTheDoor(_Slice100):
	"""AC-18: who can fetch the copy's bytes by its address. In-process, through
	Frappe's own gate (`find_file_by_url`, which lists files with the caller's
	permissions and then asks `is_downloadable`), once per person, twice: with
	the invite's file still there, and after it is deleted."""

	def _who_gets_it(self, url):
		from frappe.core.doctype.file.utils import find_file_by_url

		got = {}
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		for label, user in (("employee herself", own), ("an unrelated employee", self.staff),
		                    ("HR Manager", self.hr), ("HR User", self.hr_user_role)):
			frappe.set_user(user)
			try:
				got[label] = bool(find_file_by_url(url))
			finally:
				frappe.set_user("Administrator")
		return got

	def test_slice100_door_while_the_invite_file_exists_and_after_it_is_gone(self):
		sub, inv = self._invite_with_file()
		self._link(sub)
		url = self._copy_row()[0].file_url
		before = self._who_gets_it(url)
		# HR Manager and HR User can read the invite row, and the address is shared: a FINDING,
		# not a defect of this slice (the invite's own files were always open to it).
		self.assertEqual(before, {"employee herself": False, "an unrelated employee": False,
		                          "HR Manager": True, "HR User": True}, before)
		delete_the_documents(sub)
		after = self._who_gets_it(url)
		self.assertEqual(after, {"employee herself": False, "an unrelated employee": False,
		                         "HR Manager": False, "HR User": False}, after)


class TestTheDeleteRefusal(_Slice100):
	def test_slice100_employee_cannot_delete_a_document_file_but_hr_can(self):
		url = "/private/files/s100-legacy.pdf"
		f = frappe.get_doc({"doctype": "File", "file_name": "s100-legacy.pdf",
		                    "attached_to_doctype": "Employee", "attached_to_name": self.employee,
		                    "is_private": 1, "content": fx._one_page_pdf()}).insert(ignore_permissions=True)
		self._files.append(f.name)
		self._a_row("Received", attachment=f.file_url)
		emp_user = frappe.db.get_value("Employee", self.employee, "user_id")
		self.assertFalse(ed.file_has_permission(f, "delete", emp_user))
		self.assertIs(ed.file_has_permission(f, "read", emp_user), True)
		self.assertIs(ed.file_has_permission(f, "write", emp_user), True)
		self.assertIs(ed.file_has_permission(f, "delete", self.hr), True)
		# And through Frappe's own check, so the hook registration is proved too.
		self.assertFalse(frappe.has_permission("File", "delete", doc=f, user=emp_user))

	def test_slice100_the_hook_never_returns_none(self):
		f = frappe._dict(file_name="x.pdf", file_url="/private/files/x.pdf")
		for ptype in ("read", "write", "create", "delete", "share", None):
			self.assertIn(ed.file_has_permission(f, ptype, self.staff), (True, False))


class TestWhoMayReplaceADocument(_Slice100):
	def test_slice100_only_open_statuses_can_be_replaced_on_the_server(self):
		for status, ok in (("Pending", True), ("Rejected", True), ("Expired", True),
		                   ("Received", False), ("Verified", False)):
			row = self._a_row(status)
			if ok:
				ed.attach_document(row, "/private/files/a.pdf", self.employee)
				self.assertEqual(frappe.db.get_value("Employee Document", row, "status"), "Received")
			else:
				with self.assertRaises(frappe.PermissionError):
					ed.attach_document(row, "/private/files/a.pdf", self.employee)
				self.assertFalse(frappe.db.get_value("Employee Document", row, "attachment"),
				                 f"a {status} document was overwritten")

	def test_slice100_a_renewal_clears_the_past_expiry(self):
		row = self._a_row("Expired")
		frappe.db.set_value("Employee Document", row, "expiry_date", "2020-01-01")
		ed.attach_document(row, "/private/files/a.pdf", self.employee)
		self.assertFalse(frappe.db.get_value("Employee Document", row, "expiry_date"))

	def test_slice100_a_replaced_file_is_kept_for_hr(self):
		import json

		row = self._a_row("Rejected")
		ed.attach_document(row, "/private/files/a.pdf", self.employee, previous={"file": "F-1"})
		kept = json.loads(frappe.db.get_value("Employee Document", row, "earlier_copies"))
		self.assertEqual(kept[0]["file"], "F-1")

	def test_slice100_the_upload_decoder_refuses_before_storing(self):
		import base64

		for bad in (None, "", "not base64!!", base64.b64encode(b"GIF89a....").decode(),
		            base64.b64encode(b"%PDF-" + b"0" * (hr_api.DOC_MAX_BYTES + 1)).decode()):
			with self.assertRaises(frappe.ValidationError):
				hr_api._decode_my_document(bad)
		blob, ext = hr_api._decode_my_document(base64.b64encode(fx._one_page_pdf()).decode())
		self.assertEqual(ext, "pdf")

	def test_slice100_zip_files_is_for_system_manager_only(self):
		from alvoraa_portal import employee_documents_read as r

		frappe.set_user(self.hr)
		try:
			with self.assertRaises(frappe.PermissionError):
				r.zip_files("[]")
		finally:
			frappe.set_user("Administrator")
		hooks = frappe.get_hooks("override_whitelisted_methods")
		for name in ("frappe.core.api.file.zip_files", "frappe.core.doctype.file.file.zip_files"):
			self.assertEqual(hooks[name][-1], "alvoraa_portal.employee_documents_read.zip_files")


class TestTheRetentionCount(_Slice100):
	"""D18: the counting half only. It reports and deletes nothing."""

	def test_slice100_counts_leavers_past_the_years_and_deletes_nothing(self):
		from alvoraa_portal import joiner_housekeeping as hk

		url = self._copy_url()
		self._a_row("Received", attachment=url)
		was = frappe.db.get_value("Employee", self.employee, "relieving_date")
		self.addCleanup(lambda: frappe.db.set_value("Employee", self.employee, "relieving_date", was))
		self.addCleanup(lambda: frappe.db.set_default(hk.EMPLOYEE_DOCUMENT_YEARS_KEY, ""))
		frappe.db.set_value("Employee", self.employee, "relieving_date", "2015-01-01")
		before = frappe.db.count("File")
		counted = hk._count_documents_past_retention()
		self.assertGreaterEqual(counted, 1)
		self.assertEqual(frappe.db.count("File"), before, "the count deleted a file")
		self.assertTrue(frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "attachment"))
		frappe.db.set_value("Employee", self.employee, "relieving_date", frappe.utils.today())
		self.assertEqual(hk._count_documents_past_retention(), counted - 1, "a recent leaver was counted")

	def test_slice100_an_unreadable_setting_does_nothing(self):
		from alvoraa_portal import joiner_housekeeping as hk

		self.addCleanup(lambda: frappe.db.set_default(hk.EMPLOYEE_DOCUMENT_YEARS_KEY, ""))
		frappe.db.set_default(hk.EMPLOYEE_DOCUMENT_YEARS_KEY, "five")
		self.assertEqual(hk._count_documents_past_retention(), 0)

	def _copy_url(self):
		return "/private/files/s100-retention.pdf"


class TestPartAScreensAndHr(_Slice100):
	def _linked(self):
		sub, inv = self._invite_with_file()
		self._link(sub)
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		return sub, inv, row

	def test_slice100_the_confirm_read_names_types_and_returns_no_address(self):
		sub, _inv = self._invite_with_file()
		frappe.set_user(self.hr)
		try:
			out = j2e.what_will_be_copied(submission=sub, employee=self.employee)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(out["documents"], [TYPE])
		self.assertNotIn("/private/", str(out))
		self.assertFalse(frappe.db.get_value(t082.DOCTYPE, sub, "employee"), "the read linked the employee")

	def test_slice100_hr_removes_a_document_with_a_reason_and_the_employee_cannot(self):
		from alvoraa_portal import employee_documents_read as r

		sub, inv, row = self._linked()
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		frappe.set_user(own)
		try:
			with self.assertRaises(frappe.PermissionError):
				r.remove_employee_document(row=row, reason="because")
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(frappe.db.get_value("Employee Document", row, "attachment"), "the employee removed it")
		logs_before = frappe.db.count("Alvoraa Photo Access Log", {
			"employee": self.employee, "source": "Employee document removed", "reason": "wrong document"})
		comments_before = frappe.db.count("Comment", {"reference_doctype": "Employee", "reference_name": self.employee,
		                                              "content": ["like", "%wrong document%"]})
		frappe.set_user(self.hr)
		try:
			with self.assertRaises(frappe.ValidationError):
				r.remove_employee_document(row=row, reason="  ")
			r.remove_employee_document(row=row, reason="wrong document")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Employee Document", row, "status"), "Pending")
		self.assertFalse(frappe.db.get_value("Employee Document", row, "attachment"))
		self.assertEqual(self._copy_row(), [], "the copy row was left behind")
		self.assertTrue(frappe.db.exists("File", inv.name), "removing the copy deleted the invite's file")
		import os
		self.assertTrue(os.path.exists(frappe.get_doc("File", inv.name).get_full_path()),
		                "removing the copy took the invite's bytes with it")
		# D41: the reason lives on ONE access-log row (HR-only read), never on a Comment, which anybody who can
		# read the Employee can read. This used to assert the Comment of an earlier design; it passed on a site that
		# still held such a Comment from an old run and failed on a fresh one.
		self.assertEqual(frappe.db.count("Alvoraa Photo Access Log", {
			"employee": self.employee, "source": "Employee document removed", "reason": "wrong document"}), logs_before + 1)
		self.assertEqual(frappe.db.count("Comment", {"reference_doctype": "Employee", "reference_name": self.employee,
		                                              "content": ["like", "%wrong document%"]}), comments_before)

	def test_slice100_the_employee_opens_her_own_and_nobody_elses(self):
		from alvoraa_portal import employee_documents_read as r

		_sub, _inv, row = self._linked()
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		frappe.set_user(own)
		try:
			r.open_my_document(row=row)
			self.assertTrue(frappe.local.response.filecontent)
		finally:
			frappe.set_user("Administrator")
		frappe.set_user(self.staff)
		try:
			with self.assertRaises(frappe.PermissionError):
				r.open_my_document(row=row)
		finally:
			frappe.set_user("Administrator")

	def test_slice100_a_forged_earlier_copy_entry_is_refused(self):
		import json
		from alvoraa_portal import employee_documents_read as r

		_sub, _inv, row = self._linked()
		other = frappe.get_doc({"doctype": "File", "file_name": "empdoc-SOMEONE-ELSE-x.pdf", "is_private": 1,
		                        "content": fx._one_page_pdf()}).insert(ignore_permissions=True)
		self._files.append(other.name)
		frappe.db.set_value("File", other.name, "owner", "Administrator")
		frappe.db.set_value("Employee Document", row, "earlier_copies", json.dumps([{"file": other.name}]))
		frappe.set_user(self.hr)
		try:
			with self.assertRaises(frappe.PermissionError):
				r.open_earlier_copy(row=row, which=0)
		finally:
			frappe.set_user("Administrator")

	def test_slice100_hr_bell_says_the_copy_is_safe_when_there_is_one(self):
		from alvoraa_portal import joiner_housekeeping as hk

		sub, _inv, _row = self._linked()
		frappe.db.delete("Notification Log", {"document_name": sub})
		hk._tell_hr_the_documents_went(sub, 1, 45)
		subjects = frappe.get_all("Notification Log", filters={"document_name": sub}, pluck="subject")
		self.assertIn("Joiner invite copies deleted", subjects)

	def test_slice100_the_joining_page_carries_the_approved_w4_sentence(self):
		"""W4 settled (D27). MOVED ON PURPOSE from "the old sentence stays": the page now says the
		approved sentence, and the render test with changed numbers is in test_slice_100_w4."""
		import os
		page = open(os.path.join(os.path.dirname(__file__), "..", "www", "joining.html"), encoding="utf-8").read()
		self.assertIn("a copy of each identity photograph is kept with it until {2} years after you leave", page)
		self.assertNotIn("A photograph of an identity card is deleted sooner", page)


class TestTheChaseAndTheTask(_Slice100):
	"""D13, shipped OFF (D14). The switch is a System Manager setting."""

	def setUp(self):
		super().setUp()
		# The plan feature the job checks, the way the hrms test turns it on.
		self._features = frappe.conf.get("features")
		frappe.conf.features = list(self._features or []) + ["employee_documents"]
		self.addCleanup(lambda: setattr(frappe.conf, "features", self._features))
		self._chase_was = frappe.db.get_default(ed.CHASE_KEY)
		self.addCleanup(lambda: frappe.db.set_default(ed.CHASE_KEY, self._chase_was or "0"))
		frappe.db.set_default(ed.CHASE_KEY, "0")

	def _chase(self):
		from unittest import mock
		with mock.patch("frappe.sendmail") as mail:
			out = ed.chase_documents()
		return out, mail

	def test_slice100_the_chase_does_nothing_while_switched_off(self):
		self._a_row("Pending")
		out, mail = self._chase()
		self.assertIn("skipped", out)
		mail.assert_not_called()

	def test_slice100_the_chase_reminds_once_a_day_and_only_for_open_rows(self):
		open_row = self._a_row("Pending")
		frappe.db.set_default(ed.CHASE_KEY, "1")
		out, mail = self._chase()
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		sent_to = [c.kwargs["recipients"] for c in mail.call_args_list]
		self.assertIn([own], sent_to)
		for c in mail.call_args_list:
			self.assertNotIn("Employee Document", c.kwargs["message"])
		self.assertEqual(str(frappe.db.get_value("Employee Document", open_row, "last_chased_on")), frappe.utils.today())
		again, mail2 = self._chase()
		self.assertNotIn([own], [c.kwargs["recipients"] for c in mail2.call_args_list], "reminded twice in one day")

	def test_slice100_a_received_or_verified_row_is_never_chased(self):
		self._a_row("Received")
		frappe.db.set_default(ed.CHASE_KEY, "1")
		_out, mail = self._chase()
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		self.assertNotIn([own], [c.kwargs["recipients"] for c in mail.call_args_list])

	def test_slice100_the_inbox_part_is_zero_when_off_and_the_list_when_on(self):
		from alvoraa_portal import inbox_api

		self._a_row("Pending")
		own = frappe.db.get_value("Employee", self.employee, "user_id")

		def part():
			built, _s = inbox_api.parts(own)
			return next(p for p in built if p.key == "documents")

		self.assertEqual(part().count(), 0)
		frappe.db.set_default(ed.CHASE_KEY, "1")
		p = part()
		self.assertEqual(p.count(), len(p.rows()), "the badge and the list disagree")
		self.assertGreaterEqual(p.count(), 1)
		self.assertEqual(set(p.rows()[0]), set(inbox_api.row_keys("documents")))


class TestTheExpiryNoticeIsScoped(_Slice100):
	def test_slice100_an_hr_manager_hears_only_about_people_in_their_scope(self):
		other = self.p["other_branch"]               # the OTHER store
		frappe.db.delete("Employee Document", {"parent": other, "document_type": TYPE})
		row = frappe.get_doc({"doctype": "Employee Document", "parent": other, "parenttype": "Employee",
		                      "parentfield": "employee_documents", "document_type": TYPE,
		                      "status": "Received", "expiry_date": "2020-01-01"}).insert(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("Employee Document", {"name": row.name}))
		old = frappe.conf.get("features")
		frappe.conf.features = list(old or []) + ["employee_documents"]
		self.addCleanup(lambda: setattr(frappe.conf, "features", old))
		frappe.db.delete("Notification Log", {"document_name": other})
		ed.expire_documents()
		heard = set(frappe.get_all("Notification Log", filters={"document_name": other}, pluck="for_user"))
		self.assertIn(self.p["hr_wide_user"], heard, "company-wide HR did not hear")
		self.assertNotIn(self.p["hr_store_user"], heard, "a store's HR heard about another store")
		frappe.db.delete("Notification Log", {"document_name": other})


MGR = "alvoraa_manager_sees_team_details"
POS = "alvoraa_positions_profile_fields"


class TestPartBVisibility(_Slice100):
	"""Two keys, three private details tickable, three locked names refused."""

	def setUp(self):
		super().setUp()
		self._keys_were = {k: frappe.db.get_default(k) for k in (MGR, POS)}
		self.addCleanup(self._put_back)
		for k in (MGR, POS):
			frappe.db.set_default(k, "")
		_o = __import__("hrms.alvoraa_org_structure.settings", fromlist=["x"])
		# What the browser does: send the number the panel printed, which is the live count.
		self._set = lambda key, value, version=None: _o.set_cover_setting(key, value, version, _o.audience_count(key))
		self._fields = __import__("hrms.alvoraa_org_structure.people_fields", fromlist=["x"])
		self._org = __import__("hrms.alvoraa_org_structure.settings", fromlist=["x"])

	def _put_back(self):
		frappe.set_user("Administrator")
		for k, v in self._keys_were.items():
			frappe.db.set_default(k, v or "")
		frappe.db.delete("Version", {"ref_doctype": "DefaultValue", "docname": ["in", [MGR, POS]], "owner": "Administrator"})
		frappe.db.commit()

	def test_slice100_the_three_locked_names_are_refused_by_name_and_nothing_is_saved(self):
		for name in ("ctc", "pan_number", "bank_ac_no"):
			for key in (MGR, POS):
				with self.assertRaises(frappe.PermissionError, msg=f"{name} on {key}") as c:
					self._set(key, name, self._org.WARNING_VERSION)
				self.assertIn("This cannot be shown yet", str(c.exception))
				self.assertFalse(frappe.db.get_default(key))

	def test_slice100_the_private_names_must_be_warned_for_and_the_record_holds_the_audience(self):
		import json
		with self.assertRaises(frappe.PermissionError):
			self._set(MGR, "date_of_birth")
		self.assertFalse(frappe.db.get_default(MGR), "saved without the warning")
		self._set(MGR, "date_of_birth,personal_email", self._org.WARNING_VERSION)
		self.assertEqual(frappe.db.get_default(MGR), "date_of_birth,personal_email")
		v = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": MGR},
		                   fields=["data"], order_by="creation desc", limit=1)[0]
		data = json.loads(v.data)
		self.assertEqual(data["private_added"], ["date_of_birth", "personal_email"])
		self.assertEqual(data["warning_version"], self._org.WARNING_VERSION)
		self.assertEqual(data["audience"], self._org.manager_audience())

	def test_slice100_the_two_keys_are_independent(self):
		self._set(MGR, "date_of_birth", self._org.WARNING_VERSION)
		self.assertFalse(frappe.db.get_default(POS))

	def test_slice100_the_locked_names_are_pinned_to_level_1_and_the_private_ones_are_not(self):
		from alvoraa_portal import employee_field_rights as efr
		for n in self._fields.LOCKED_FIELDS:
			self.assertIn(n, efr.LEVEL_1)
		for n in self._fields.PRIVATE_FIELDS:
			self.assertNotIn(n, efr.LEVEL_1)

	def test_slice100_a_locked_name_written_straight_into_the_setting_reaches_nothing(self):
		"""The reader's own intersection is the control, not the setter."""
		from alvoraa_portal import leaver_report
		frappe.db.set_default(MGR, "ctc,bank_ac_no,pan_number")
		boss = self.p["gps"]
		rep = fx.own_employee("S100Rep", reports_to=boss)
		# Real values, so a reader that DID reach them would have something to return.
		frappe.db.set_value("Employee", rep, {"ctc": 123456, "bank_ac_no": "000111222", "pan_number": "ABCDE1234F"})
		self.assertEqual(leaver_report.personal_details(rep, boss), {})

	def test_slice100_a_manager_reads_a_ticked_private_detail_and_it_is_recorded(self):
		from alvoraa_portal import leaver_report
		self._set(MGR, "date_of_birth", self._org.WARNING_VERSION)
		boss = self.p["gps"]
		rep = fx.own_employee("S100Rep", reports_to=boss)
		frappe.db.delete("Alvoraa Photo Access Log", {"employee": rep, "source": "Private detail"})
		out = leaver_report.personal_details(rep, boss)
		self.assertIn("date_of_birth", out)
		self.assertEqual(frappe.db.count("Alvoraa Photo Access Log", {"employee": rep, "source": "Private detail"}), 1)

	def test_slice100_if_the_log_cannot_be_written_the_private_detail_is_withheld(self):
		from unittest import mock
		from alvoraa_portal import leaver_report
		self._set(MGR, "date_of_birth,cell_number", self._org.WARNING_VERSION)
		boss = self.p["gps"]
		rep = fx.own_employee("S100Rep", reports_to=boss)
		frappe.db.delete("Alvoraa Photo Access Log", {"employee": rep, "source": "Private detail"})
		real = frappe.get_doc

		def down(*a, **k):
			doc = a[0] if a else k
			if isinstance(doc, dict) and doc.get("doctype") == "Alvoraa Photo Access Log":
				raise RuntimeError("log down")
			return real(*a, **k)

		with mock.patch("frappe.get_doc", side_effect=down):
			out = leaver_report.personal_details(rep, boss)
		self.assertNotIn("date_of_birth", out)
		self.assertIn("cell_number", out)

	def test_slice100_the_manager_audience_is_the_distinct_managers_not_the_rows(self):
		a = self._org.manager_audience()
		# The spec's rule (7.5): a manager is an Active employee with an ENABLED login whom an Active
		# employee reports to. A left manager or a disabled login does not count, nor do their reports.
		rows = [r for r in frappe.get_all("Employee", filters={"status": "Active", "reports_to": ["is", "set"]},
		                                  fields=["name", "reports_to"]) if r.reports_to != r.name]
		active = {e.name: e.user_id for e in frappe.get_all("Employee", filters={"status": "Active", "user_id": ["is", "set"]},
		                                                    fields=["name", "user_id"])}
		on = set(frappe.get_all("User", filters={"enabled": 1}, pluck="name"))
		counted = {r.reports_to for r in rows if active.get(r.reports_to) in on}
		self.assertEqual(a, {"managers": len(counted), "reports": sum(1 for r in rows if r.reports_to in counted)})


class TestTheEmployeeUploadEndToEnd(_Slice100):
	"""`send_my_document` as the employee herself (in-process, her own session)."""

	def _as_her(self, fn, *a, **k):
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		frappe.set_user(own)
		try:
			return fn(*a, **k)
		finally:
			frappe.set_user("Administrator")

	def _pdf64(self):
		import base64
		return base64.b64encode(fx._one_page_pdf()).decode()

	def test_slice100_a_refused_upload_writes_no_file_in_any_locked_status(self):
		from alvoraa_portal import hr_api
		for status in ("Received", "Verified"):
			row = self._a_row(status)
			before = frappe.db.count("File")
			with self.assertRaises(frappe.PermissionError):
				self._as_her(hr_api.send_my_document, row=row, file=self._pdf64())
			self.assertEqual(frappe.db.count("File"), before, f"a {status} refusal stored a file")
		row = self._a_row("Pending")
		before = frappe.db.count("File")
		with self.assertRaises(frappe.ValidationError):
			self._as_her(hr_api.send_my_document, row=row, file="aGVsbG8=")
		self.assertEqual(frappe.db.count("File"), before, "a wrong-type refusal stored a file")

	def test_slice100_a_good_upload_is_owned_by_administrator_and_cannot_be_deleted_by_her(self):
		from alvoraa_portal import hr_api
		row = self._a_row("Pending")
		out = self._as_her(hr_api.send_my_document, row=row, file=self._pdf64())
		self.assertEqual(out["status"], "Received")
		c = self._copy_row()
		self.assertEqual(len(c), 1)
		self.assertEqual(c[0].owner, "Administrator")
		self.assertFalse(c[0].attached_to_doctype)
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		frappe.set_user(own)
		try:
			with self.assertRaises(frappe.PermissionError):
				frappe.delete_doc("File", c[0].name)
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("File", c[0].name))

	def test_slice100_a_replacement_keeps_the_earlier_file_for_hr(self):
		import json
		from alvoraa_portal import hr_api
		row = self._a_row("Pending")
		self._as_her(hr_api.send_my_document, row=row, file=self._pdf64())
		frappe.db.set_value("Employee Document", row, "status", "Rejected")
		self._as_her(hr_api.send_my_document, row=row, file=self._pdf64())
		kept = json.loads(frappe.db.get_value("Employee Document", row, "earlier_copies"))
		self.assertEqual(len(kept), 1)
		self.assertTrue(frappe.db.exists("File", kept[0]["file"]))

	def test_slice100_someone_elses_row_is_refused(self):
		from alvoraa_portal import hr_api
		row = self._a_row("Pending")
		frappe.set_user(self.staff)
		try:
			with self.assertRaises(frappe.PermissionError):
				hr_api.send_my_document(row=row, file=self._pdf64())
		finally:
			frappe.set_user("Administrator")


class TestPartBSettingsPage(_Slice100):
	"""What the Org Setup cards are fed, and the words that must stay true."""

	def setUp(self):
		super().setUp()
		self._org = __import__("hrms.alvoraa_org_structure.settings", fromlist=["x"])
		keys = (MGR, POS, "alvoraa_employee_document_years", "alvoraa_document_chase_on")
		self._were = {k: frappe.db.get_default(k) for k in keys}
		self.addCleanup(self._put_back)

	def _put_back(self):
		frappe.set_user("Administrator")
		for k, v in self._were.items():
			frappe.db.set_default(k, v or "")
		frappe.db.delete("Version", {"ref_doctype": "DefaultValue", "owner": "Administrator",
		                             "docname": ["in", list(self._were)]})
		frappe.db.commit()

	def test_slice100_the_retention_years_accept_5_to_8_only(self):
		for bad in ("4", "9", "", "five", "5.5", "-5"):
			with self.assertRaises(frappe.PermissionError, msg=bad):
				self._org.set_cover_setting("alvoraa_employee_document_years", bad)
		for good in ("5", "8"):
			self._org.set_cover_setting("alvoraa_employee_document_years", good)
			self.assertEqual(frappe.db.get_default("alvoraa_employee_document_years"), good)

	def test_slice100_the_chase_switch_accepts_0_or_1_only(self):
		for bad in ("2", "", "on", "-1", "yes"):
			with self.assertRaises(frappe.PermissionError, msg=bad):
				self._org.set_cover_setting("alvoraa_document_chase_on", bad)
		self._org.set_cover_setting("alvoraa_document_chase_on", "1")
		self.assertEqual(frappe.db.get_default("alvoraa_document_chase_on"), "1")

	def test_slice100_the_card_data_carries_each_keys_own_standing_line(self):
		from alvoraa_portal import people_settings
		self._org.set_cover_setting(MGR, "date_of_birth", self._org.WARNING_VERSION, self._org.audience_count(MGR))
		data = people_settings.get_people_settings()
		stand = data["visibility_standing"]
		self.assertEqual(stand[MGR]["private"], ["date_of_birth"])
		self.assertIsNone(stand[POS], "nothing private is shown on the other card")
		self.assertEqual(stand[MGR]["then"], stand[MGR]["now"], "nothing has grown yet")
		self.assertTrue(stand[MGR]["by"])
		self.assertEqual(data["private_fields"], list(self._fields_mod().PRIVATE_FIELDS))
		# Un-tick: the standing line goes.
		self._org.set_cover_setting(MGR, "", None)
		self.assertIsNone(people_settings.get_people_settings()["visibility_standing"][MGR])

	def test_slice100_the_standing_line_sees_the_audience_grow(self):
		from alvoraa_portal import people_settings
		from unittest import mock
		with mock.patch.object(self._org, "audience_for", return_value={"managers": 41, "reports": 300}):
			self._org.set_cover_setting(MGR, "date_of_birth", self._org.WARNING_VERSION, self._org.audience_count(MGR))
			with mock.patch.object(self._org, "audience_for", return_value={"managers": 44, "reports": 312}):
				st = people_settings.get_people_settings()["visibility_standing"][MGR]
		self.assertEqual((st["then"]["managers"], st["now"]["managers"]), (41, 44))

	def test_slice100_the_fallback_labels_no_longer_say_never_chosen(self):
		for key in (MGR, POS):
			label, why = self._org.LABELS[key]
			self.assertNotIn("can never be chosen", why)
			self.assertIn("three private details", why)

	def test_slice100_the_two_screens_use_none_of_the_words_counsel_would_not(self):
		"""W-wording rule (AC-60, AC-75): no consent, informed, hidden, protected, secure."""
		import re, os
		here = os.path.dirname(frappe.get_app_path("alvoraa_portal"))
		src = open(os.path.join(frappe.get_app_path("alvoraa_portal"), "public/js/ess/portal.js")).read()
		start = src.index("Slice 100, Part B: the three private details")
		end = src.index("function ocsWord(key, field)")
		block = src[start:end].replace("aria-hidden", "")   # an attribute, not a word on screen
		# AC-60 / D29: the one allowed sentence is removed, whole and exact, before the words are looked for.
		block = block.replace("This is not consent. It is a record of your choice.", "")
		for word in ("consent", "informed", "your responsibility", "answer for", "hidden", "protected", "secure"):
			self.assertIsNone(re.search(word, block, re.I), word)

	def _fields_mod(self):
		return __import__("hrms.alvoraa_org_structure.people_fields", fromlist=["x"])

	def test_slice100_a_number_that_moved_while_she_read_is_refused_and_nothing_is_saved(self):
		"""AC-51. The panel printed a figure; the server recounts at Save."""
		live = self._org.audience_count(MGR)
		before = frappe.db.count("Version", {"ref_doctype": "DefaultValue", "docname": MGR})
		for shown in (live + 1, live - 1, None, "", "abc"):
			with self.assertRaises(frappe.PermissionError, msg=str(shown)) as c:
				self._org.set_cover_setting(MGR, "date_of_birth", self._org.WARNING_VERSION, shown)
			self.assertIn("changed while you were reading", str(c.exception))
		self.assertFalse(frappe.db.get_default(MGR))
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": "DefaultValue", "docname": MGR}), before)
		self._org.set_cover_setting(MGR, "date_of_birth", self._org.WARNING_VERSION, live)
		self.assertEqual(frappe.db.get_default(MGR), "date_of_birth")

	def test_slice100_the_count_is_not_asked_for_when_no_private_detail_is_added(self):
		self._org.set_cover_setting(MGR, "cell_number")
		self.assertEqual(frappe.db.get_default(MGR), "cell_number")
		self._org.set_cover_setting(MGR, "")

	def test_slice100_the_positions_warning_carries_a_reach_and_the_record_holds_no_user_names(self):
		import json
		from unittest import mock
		# This test is about the figure, not the cap (the next test covers the cap). On a site with more than
		# REACH_READER_CAP readers the figure is dropped on purpose, so lift the cap here or the test depends on
		# how many HR users the site happens to hold.
		with mock.patch.object(self._org, "REACH_READER_CAP", 10 ** 6):
			w = self._org.get_visibility_warning(POS)
		reach = w["audience"]["reach"]
		self.assertIsInstance(reach, int)
		self.assertLessEqual(reach, frappe.db.count("Employee", {"status": "Active"}))
		self.assertNotIn("users", w["audience"])
		self._org.set_cover_setting(POS, "date_of_birth", self._org.WARNING_VERSION, self._org.audience_count(POS))
		v = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": POS},
		                   fields=["data"], order_by="creation desc", limit=1)[0]
		self.assertNotIn("users", json.loads(v.data)["audience"])

	def test_slice100_too_many_readers_drops_the_figure_rather_than_guess(self):
		from unittest import mock
		many = {"people": 999, "roles": ["HR Manager"], "users": [f"u{i}@x.com" for i in range(self._org.REACH_READER_CAP + 1)]}
		with mock.patch.object(self._org, "position_readers", return_value=many):
			self.assertIsNone(self._org.position_reach())

	def test_slice100_the_employees_own_sheet_gets_fields_and_a_date_and_never_who(self):
		import json
		from alvoraa_portal import employee_documents_read as r
		self._org.set_cover_setting(MGR, "date_of_birth", self._org.WARNING_VERSION, self._org.audience_count(MGR))
		self._org.set_cover_setting(POS, "personal_email", self._org.WARNING_VERSION, self._org.audience_count(POS))
		own = frappe.db.get_value("Employee", self.employee, "user_id")
		old = frappe.conf.get("features")
		frappe.conf.features = list(old or []) + ["employee_documents"]
		self.addCleanup(lambda: setattr(frappe.conf, "features", old))
		frappe.set_user(own)
		try:
			out = r.what_is_shown_about_me()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(out["manager"]["fields"], ["date_of_birth"])
		self.assertEqual(out["positions"]["fields"], ["personal_email"])
		self.assertRegex(out["manager"]["on"], r"^\d{4}-\d{2}-\d{2}$")
		self.assertEqual(out["hr_roles"], ["System Manager", "HR Manager"])
		self.assertEqual(out["years"], 5)
		blob = json.dumps(out)
		self.assertNotIn("Administrator", blob)

	def test_slice100_every_new_sentence_on_the_two_sheets_has_a_hindi_row(self):
		import csv, os
		path = os.path.join(frappe.get_app_path("alvoraa_portal"), "translations", "hi.csv")
		have = {row[0] for row in csv.reader(open(path, encoding="utf-8")) if row}
		for s in ("Who can open your documents", "Opening private details is recorded.",
		          "Need something not shown here? Ask HR.", "Review and save — {0}",
		          "Kept for at least {0} years after you leave.",
		          "You have not told us what these hold, so check before you turn this on."):
			self.assertIn(s, have, s)


class TestSlice100TheRemoveCallSendsWhatTheServerDeclares(FrappeTestCase):
	"""D41. `test_browser_call_args_045` cannot see the Remove call in portal.js: a regex literal
	earlier in the file (the Content-Disposition one in `mpfOpenDoc`, which holds a double quote)
	throws its string tracking off, so every call after it goes unread. That test lists the
	endpoint as not read (NO_ARG_CALL). This one reads the call straight from the source."""

	def test_slice100_the_remove_call_sends_row_and_reason_and_the_server_takes_both(self):
		import inspect, os, re
		path = os.path.join(frappe.get_app_path("alvoraa_portal"), "public", "js", "ess", "portal.js")
		src = open(path, encoding="utf-8-sig").read()
		m = re.search(r'gpFetch\(\s*"alvoraa_portal\.employee_documents_read\.remove_employee_document",\s*\{([^}]*)\}', src)
		self.assertIsNotNone(m, "the Remove call is no longer in portal.js")
		sent = set(re.findall(r"(\w+)\s*:", m.group(1)))
		from alvoraa_portal import employee_documents_read as r
		declared = set(inspect.signature(r.remove_employee_document).parameters)
		self.assertEqual(sent, {"row", "reason"})
		self.assertLessEqual(sent, declared, "the browser sends a name the server does not declare")
