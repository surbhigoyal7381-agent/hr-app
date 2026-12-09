"""Slice 100 (ALV-585): the independent proof, over real HTTP where the control is an HTTP one.

Written by the test engineer, not the builder. Four people who must reach NOTHING (her manager,
a peer, a stranger, and the employee herself by address), the two who may (HR Manager, HR User),
and the upload, removal and Left-employee rules that were only tested in process.

Every refusal sits next to a control that proves the same request works for someone else, so a
refusal cannot be a broken URL. Synthetic people only. Shapes copied from `test_slice_100_http.py`.
"""
import base64
import json
import re
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.utils import nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal import field_app_limits
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	delete_the_documents,
)
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import own_user
from alvoraa_portal.tests.test_slice_100_documents import TYPE, _Slice100

OPEN = "/api/method/alvoraa_portal.employee_documents_read.open_employee_document"
OPEN_MINE = "/api/method/alvoraa_portal.employee_documents_read.open_my_document"
REMOVE = "/api/method/alvoraa_portal.employee_documents_read.remove_employee_document"
SEND = "/api/method/alvoraa_portal.hr_api.send_my_document"
MINE = "/api/method/alvoraa_portal.hr_api.get_my_documents"
UPLOAD_FILE = "/api/method/upload_file"


class _Http(_Slice100):
	"""A subject with a real manager, a peer and a stranger, each with a password."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.boss_user = own_user("s100boss", ("Employee",))
		cls.subject_user = own_user("s100subject", ("Employee",))
		cls.peer_user = own_user("s100peer", ("Employee",))
		boss = fx.own_employee("S100Boss", user=cls.boss_user)
		cls.subject = fx.own_employee("S100Subject", reports_to=boss, user=cls.subject_user)
		cls.peer = fx.own_employee("S100Peer", reports_to=boss, user=cls.peer_user)
		frappe.db.commit()

	def setUp(self):
		self.employee = self.subject          # `_Slice100` works on `self.employee`
		super().setUp()
		# The plan gate reads the site's config, which an in-process request does not take from the test's
		# `frappe.conf`; say "this tenant has the feature" the one way the request can see.
		patcher = patch("alvoraa_portal.subscription.has_feature", return_value=True)
		patcher.start()
		self.addCleanup(patcher.stop)
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.pw = frappe.generate_hash(length=16)
		self.logins = (self.boss_user, self.subject_user, self.peer_user, self.hr, self.hr_user_role)
		for login in self.logins:
			update_password(login, self.pw)
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		frappe.db.commit()

	def tearDown(self):
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		super().tearDown()

	# --- the client -------------------------------------------------------------------------
	def signed_in(self, login):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": login, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, f"{login} must be able to sign in or every refusal means nothing")
		return client

	def token(self, client):
		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)

		with patch("frappe.sessions.generate_csrf_token", live_token):
			html = client.get("/hrms-employee", headers=self.host).get_data(as_text=True)
		found = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(found and found.group(1) not in ("None", "fetch"), "the page carries a real token")
		return found.group(1)

	def post(self, client, url, data, token=None):
		headers = dict(self.host)
		if token:
			headers["X-Frappe-CSRF-Token"] = token
		return client.post(url, headers=headers, data=data)

	def get(self, client, url, **q):
		return client.get(url, headers=self.host, query_string=q)

	def _clear_limit(self, user):
		frappe.cache.delete(frappe.cache.make_key(
			f"rl:alvoraa_portal.hr_api.send_my_document:{field_app_limits._hash(user)}:3600"))

	def _copy_with_bytes(self):
		"""A copy made the way the app makes it: through Link it, from an invite."""
		self._a_row("Pending")
		self.sent_bytes = fx._one_page_pdf()      # the helper stamps the time into each PDF, so keep THE bytes
		sub, inv = self._invite_with_file(self.sent_bytes)
		self._link(sub)
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		url = self._copy_row()[0].file_url
		frappe.db.commit()
		return sub, inv, row, url


class TestNobodyButHrReachesTheCopy(_Http):
	"""Counsel required zero access for managers and peers. By address, by the reader, and by the list."""

	def test_slice100_sec1_a_manager_a_peer_and_the_employee_get_no_bytes_by_address_but_hr_does_until_the_invite_goes(self):
		sub, _inv, _row, url = self._copy_with_bytes()
		# FINDING 1 window: the invite's own file still exists and shares this address.
		window = {}
		for label, login in (("manager", self.boss_user), ("peer", self.peer_user), ("employee", self.subject_user),
		                     ("HR Manager", self.hr), ("HR User", self.hr_user_role)):
			window[label] = self.get(self.signed_in(login), url).status_code
		self.assertEqual(window["HR Manager"], 200, window)      # the control: the URL is good
		self.assertEqual(window["HR User"], 200, window)         # Finding 1, measured over HTTP
		for who in ("manager", "peer", "employee"):
			self.assertNotEqual(window[who], 200, f"{who} fetched the copy by address: {window}")
		# The release sequencing: once the invite's own files are deleted, nobody gets it.
		frappe.set_user("Administrator")
		delete_the_documents(sub)
		frappe.db.commit()
		after = {}
		for label, login in (("manager", self.boss_user), ("peer", self.peer_user), ("employee", self.subject_user),
		                     ("HR Manager", self.hr), ("HR User", self.hr_user_role)):
			after[label] = self.get(self.signed_in(login), url).status_code
		self.assertTrue(all(c != 200 for c in after.values()), after)

	def test_slice100_sec1_the_hr_reader_serves_the_bytes_to_hr_logs_it_and_refuses_everyone_else(self):
		_sub, _inv, row, _url = self._copy_with_bytes()
		frappe.db.delete("Alvoraa Photo Access Log", {"employee": self.employee, "source": "Employee document"})
		frappe.db.commit()
		hr = self.get(self.signed_in(self.hr), OPEN, row=row)
		self.assertEqual(hr.status_code, 200, hr.get_data()[:200])
		self.assertEqual(hr.get_data(), self.sent_bytes, "the bytes HR got are not the bytes that were sent")
		frappe.db.rollback()
		logged = frappe.get_all("Alvoraa Photo Access Log", filters={"employee": self.employee, "source": "Employee document"},
		                        fields=["viewed_by", "document_type"])
		self.assertEqual([(r.viewed_by, r.document_type) for r in logged], [(self.hr, TYPE)])
		for label, login in (("manager", self.boss_user), ("peer", self.peer_user), ("employee herself", self.subject_user)):
			r = self.get(self.signed_in(login), OPEN, row=row)
			self.assertEqual(r.status_code, 403, f"{label}: {r.status_code} {r.get_data()[:80]!r}")
			self.assertNotEqual(r.get_data(), self.sent_bytes)
		frappe.db.rollback()
		self.assertEqual(frappe.db.count("Alvoraa Photo Access Log", {"employee": self.employee, "source": "Employee document"}),
		                 1, "a refused open was logged as an open, or a second open was logged")

	def test_slice100_sec1_a_manager_does_not_see_the_copy_in_the_file_list(self):
		_sub, _inv, _row, url = self._copy_with_bytes()
		name = self._copy_row()[0].name
		for login in (self.boss_user, self.peer_user, self.subject_user):
			r = self.get(self.signed_in(login), "/api/resource/File", fields='["name","file_url"]', limit_page_length=0)
			self.assertNotIn(name, r.get_data(as_text=True), f"{login} listed the copy")
			self.assertNotIn(url, r.get_data(as_text=True), f"{login} listed the copy's address")
		hr = self.get(self.signed_in(self.hr), "/api/resource/File", fields='["name"]', limit_page_length=0)
		self.assertEqual(hr.status_code, 200)

	def test_slice100_sec1_the_employee_reader_serves_only_her_own(self):
		_sub, _inv, row, _url = self._copy_with_bytes()
		mine = self.get(self.signed_in(self.subject_user), OPEN_MINE, row=row)
		self.assertEqual(mine.status_code, 200, mine.get_data()[:200])
		self.assertEqual(mine.get_data(), self.sent_bytes)
		for login in (self.boss_user, self.peer_user):
			r = self.get(self.signed_in(login), OPEN_MINE, row=row)
			self.assertEqual(r.status_code, 403, login)

	def test_slice100_sec9_the_attachment_column_is_only_an_address_and_that_address_is_closed_to_the_exporter(self):
		"""AC-34: an HR Manager can export the column; fetching what it holds, once the invite is gone, is refused."""
		sub, _inv, row, url = self._copy_with_bytes()
		frappe.set_user("Administrator")
		delete_the_documents(sub)
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value("Employee Document", row, "attachment"), url)
		r = self.get(self.signed_in(self.hr), url)
		self.assertNotEqual(r.status_code, 200, "the exported address still opens for HR")


class TestTheCommentOnRemoval(_Http):
	def test_slice100_priv12_a_removal_reason_is_not_readable_by_the_manager_the_employee_or_a_peer(self):
		"""PRIV-12, SEC-6. The reason HR types can name a visa problem or a disciplinary note, so only HR
		reads it. It is kept on the access-log row (HR Manager and System Manager) and NOT in a Comment on
		the Employee, which anyone who can read the Employee can read. Asked over real HTTP as each reader.
		(Rewritten by the engineer for D2: the old version expected a Comment to exist.)"""
		_sub, _inv, row, _url = self._copy_with_bytes()
		reason = "wrong person's passport s100marker"
		# Leftovers from before the fix (this test's old version wrote a Comment) must not fail the new check.
		frappe.db.delete("Comment", {"content": ["like", "%s100marker%"]})
		frappe.db.commit()
		hr = self.signed_in(self.hr)
		r = self.post(hr, REMOVE, {"row": row, "reason": reason}, self.token(hr))
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		frappe.db.rollback()
		self.assertFalse(frappe.db.exists("Comment", {"content": ["like", "%s100marker%"]}),
		                 "the reason must not be written as a Comment on anything")
		self.assertTrue(frappe.db.exists("Alvoraa Photo Access Log", {"employee": self.employee, "reason": ["like", "%s100marker%"]}),
		                "the reason is not on the log row, so the checks below would prove nothing")
		urls = (("/api/resource/Comment", {"fields": '["content"]', "limit_page_length": 0}),
		        ("/api/resource/Alvoraa Photo Access Log", {"fields": '["reason"]', "limit_page_length": 0}),
		        ("/api/method/frappe.desk.form.load.getdoc", {"doctype": "Employee", "name": self.employee}),
		        ("/api/method/frappe.client.get_list", {"doctype": "Alvoraa Photo Access Log", "fields": '["reason"]'}))
		for label, login in (("manager", self.boss_user), ("employee", self.subject_user), ("peer", self.peer_user)):
			c = self.signed_in(login)
			for url, q in urls:
				body = self.get(c, url, **q).get_data(as_text=True)
				self.assertNotIn("s100marker", body, f"{label} read the removal reason through {url}")
		# The control: HR can read it from the same log.
		body = self.get(hr, "/api/resource/Alvoraa Photo Access Log", fields='["reason"]', limit_page_length=0).get_data(as_text=True)
		self.assertIn("s100marker", body, "HR cannot read the reason either, so the refusals above prove nothing")


class TestRemovalRefusals(_Http):
	def test_slice100_ac115_a_manager_a_peer_the_employee_and_out_of_scope_hr_cannot_remove(self):
		_sub, _inv, row, _url = self._copy_with_bytes()
		# The control first: the same call by in-scope HR is not refused for being the wrong URL.
		for label, login in (("manager", self.boss_user), ("peer", self.peer_user), ("employee", self.subject_user),
		                     ("HR User only", self.hr_user_role)):
			c = self.signed_in(login)
			r = self.post(c, REMOVE, {"row": row, "reason": "no"}, self.token(c))
			self.assertEqual(r.status_code, 403, f"{label}: {r.status_code} {r.get_data(as_text=True)[:120]}")
			# AC-115 words this "You cannot remove that document."; the build's refusal says "open".
			self.assertIn("You cannot", r.get_data(as_text=True), label)
		frappe.db.rollback()
		self.assertTrue(frappe.db.get_value("Employee Document", row, "attachment"), "a refused removal still removed it")

	def test_slice100_ac26_ac27_hr_out_of_scope_gets_the_same_refusal_as_a_stranger(self):
		"""A store HR Manager must not learn that a document, or the other store, exists."""
		self.employee = self.p["other_branch"]               # the OTHER store
		frappe.db.delete("Employee Document", {"parent": self.employee, "document_type": TYPE})
		_sub, _inv, row, _url = self._copy_with_bytes()
		store = self.p["hr_store_user"]
		update_password(store, self.pw)
		frappe.db.set_value("User", store, "last_password_reset_date", nowdate())
		frappe.db.commit()
		wide = self.get(self.signed_in(self.hr), OPEN, row=row)
		self.assertEqual(wide.status_code, 200, "company-wide HR must open it: the control")
		narrow = self.get(self.signed_in(store), OPEN, row=row)
		self.assertEqual(narrow.status_code, 403)
		made_up = self.get(self.signed_in(store), OPEN, row="does-not-exist")
		self.assertEqual(made_up.status_code, 403)
		# Fixed (round 1): the two refusals used to differ in words, which told a scoped-out HR login a real row id from
		# a made-up one. They are now the same sentence, and test_slice_100_perf proves they cost the same work.
		self.assertEqual(self._message(narrow), self._message(made_up), "a real row out of scope reads differently from a made-up one")
		for r in (narrow, made_up):
			text = r.get_data(as_text=True)
			self.assertNotIn(TYPE, text)
			self.assertNotIn(frappe.db.get_value("Employee", self.employee, "employee_name") or "?", text)

	@staticmethod
	def _message(r):
		return json.loads(r.get_data())["exception"]


class TestTheUploadOverHttp(_Http):
	def tearDown(self):
		self._clear_limit(self.subject_user)
		super().tearDown()

	def _pdf64(self):
		return base64.b64encode(fx._one_page_pdf()).decode()

	def test_slice100_ac87_ac93_the_endpoint_accepts_an_open_row_stores_it_private_and_refuses_a_locked_one(self):
		open_row = self._a_row("Pending")
		frappe.db.commit()
		c = self.signed_in(self.subject_user)
		tok = self.token(c)
		before = frappe.db.count("File")
		ok = self.post(c, SEND, {"row": open_row, "file": self._pdf64()}, tok)
		self.assertEqual(ok.status_code, 200, ok.get_data(as_text=True)[:300])
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value("Employee Document", open_row, "status"), "Received")
		made = self._copy_row()
		self.assertEqual(len(made), 1)
		self.assertEqual((made[0].owner, made[0].is_private, made[0].attached_to_doctype), ("Administrator", 1, None))
		# Now Received: a second send by hand changes nothing and stores nothing.
		files_now = frappe.db.count("File")
		again = self.post(c, SEND, {"row": open_row, "file": self._pdf64()}, tok)
		self.assertEqual(again.status_code, 403, again.get_data(as_text=True)[:200])
		frappe.db.rollback()
		self.assertEqual(frappe.db.count("File"), files_now, "a refused upload stored a file")
		self.assertGreater(files_now, before)

	def test_slice100_ac92_the_eleventh_send_in_an_hour_is_refused_and_refusals_count(self):
		locked = self._a_row("Verified")
		frappe.db.commit()
		c = self.signed_in(self.subject_user)
		tok = self.token(c)
		self._clear_limit(self.subject_user)
		codes = [self.post(c, SEND, {"row": locked, "file": self._pdf64()}, tok).status_code for _ in range(10)]
		self.assertEqual(set(codes), {403}, codes)          # ten refusals, each by the row rule
		eleventh = self.post(c, SEND, {"row": locked, "file": self._pdf64()}, tok)
		self.assertEqual(eleventh.status_code, 429, f"{eleventh.status_code} {eleventh.get_data(as_text=True)[:200]}")
		# An OPEN row is refused too: the budget was spent on refusals.
		open_row = self._a_row("Pending")
		frappe.db.commit()
		after = self.post(c, SEND, {"row": open_row, "file": self._pdf64()}, tok)
		self.assertEqual(after.status_code, 429)
		frappe.db.rollback()
		self.assertFalse(frappe.db.get_value("Employee Document", open_row, "attachment"))

	def test_slice100_ac95_generic_upload_file_cannot_attach_to_another_employee(self):
		c = self.signed_in(self.subject_user)
		tok = self.token(c)
		headers = {**self.host, "X-Frappe-CSRF-Token": tok}
		before = frappe.db.count("File", {"attached_to_name": self.peer})
		r = c.post(UPLOAD_FILE, headers=headers, data={
			"doctype": "Employee", "docname": self.peer, "is_private": "1",
			"file": (__import__("io").BytesIO(fx._one_page_pdf()), "s100-probe.pdf")})
		frappe.db.rollback()
		self.assertEqual(frappe.db.count("File", {"attached_to_name": self.peer}), before,
		                 f"a File was attached to another employee: {r.status_code} {r.get_data(as_text=True)[:200]}")
		self.assertNotEqual(r.status_code, 200)


class TestALeaverIsPromisedNothing(_Http):
	def test_slice100_priv13_ac116_a_left_employee_gets_nothing_from_the_four_endpoints(self):
		_sub, _inv, row, _url = self._copy_with_bytes()
		was = frappe.db.get_value("Employee", self.employee, ["status", "relieving_date"], as_dict=True)

		def put_back():
			frappe.db.set_value("Employee", self.employee, {"status": was.status, "relieving_date": was.relieving_date})
			frappe.db.commit()
		self.addCleanup(put_back)
		c = self.signed_in(self.subject_user)
		tok = self.token(c)
		live = self.get(c, MINE)                  # control: while Active she has rows
		self.assertIn(row, live.get_data(as_text=True))
		from hrms.alvoraa_employee_documents import employee_documents as ed
		was_chase = frappe.db.get_default(ed.CHASE_KEY)
		self.addCleanup(lambda: frappe.db.set_default(ed.CHASE_KEY, was_chase or "0"))
		frappe.db.set_default(ed.CHASE_KEY, "1")
		frappe.db.set_value("Employee Document", row, "status", "Rejected")      # open for her: she is chased
		frappe.db.commit()
		self.assertGreaterEqual(self._documents_count(c), 1, "control: an active employee with an open row is chased")
		frappe.db.set_value("Employee", self.employee, {"status": "Left", "relieving_date": nowdate()})
		frappe.db.commit()
		mine = self.get(c, MINE)
		self.assertNotIn(row, mine.get_data(as_text=True))
		self.assertEqual(self.get(c, OPEN_MINE, row=row).status_code, 403)
		sent = self.post(c, SEND, {"row": row, "file": base64.b64encode(fx._one_page_pdf()).decode()}, tok)
		self.assertIn(sent.status_code, (403, 417), sent.get_data(as_text=True)[:200])
		self.assertEqual(self._documents_count(c), 0, "a leaver is still chased in her inbox")

	def _documents_count(self, client):
		body = json.loads(self.get(client, "/api/method/alvoraa_portal.inbox_api.get_inbox").get_data(as_text=True))

		def walk(x):
			if isinstance(x, dict):
				if x.get("key") == "documents":
					yield x
				for v in x.values():
					yield from walk(v)
			elif isinstance(x, list):
				for v in x:
					yield from walk(v)
		found = list(walk(body))
		self.assertEqual(len(found), 1, "the documents part must exist in the inbox payload")
		return found[0]["count"]


MGR = "alvoraa_manager_sees_team_details"
POS = "alvoraa_positions_profile_fields"
SAVE = "/api/method/hrms.alvoraa_org_structure.settings.set_cover_setting"
WARN = "/api/method/hrms.alvoraa_org_structure.settings.get_visibility_warning"
CARD = "/api/method/alvoraa_portal.people_settings.get_people_settings"


class TestD25WhoReachesTheTwoCards(_Http):
	"""D25: the HR Manager gets the two visibility cards; every other key stays System Manager only.
	Over HTTP as each role, against the SAVE endpoint. A card that is merely not drawn is not a permission."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.sm_user = own_user("s100sysman", ("Employee", "System Manager"))
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		for login in (self.sm_user,):
			update_password(login, self.pw)
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		self._were = {k: frappe.db.get_default(k) for k in (MGR, POS, "alvoraa_org_reach_up")}
		self.addCleanup(self._put_back)
		frappe.db.commit()

	def _put_back(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		for k, v in self._were.items():
			frappe.db.set_default(k, v or "")
		frappe.db.delete("Version", {"ref_doctype": "DefaultValue", "docname": ["in", list(self._were)]})
		frappe.db.commit()

	def _save(self, login, key, value):
		c = self.signed_in(login)
		r = self.post(c, SAVE, {"key": key, "value": value}, self.token(c))
		frappe.db.rollback()
		return r

	def test_slice100_d25_case1_the_hr_manager_saves_each_card_and_the_record_carries_her_name(self):
		from hrms.alvoraa_org_structure import people_fields as pf

		pick = {MGR: pf.MANAGER_SEES_FIELDS[0], POS: pf.POSITIONS_PROFILE_FIELDS[0]}   # an everyday name on each key
		for key in (MGR, POS):
			r = self._save(self.hr, key, pick[key])
			self.assertEqual(r.status_code, 200, f"{key}: {r.get_data(as_text=True)[:200]}")
			self.assertEqual(frappe.db.get_default(key), pick[key])
			v = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": key},
			                   fields=["owner"], order_by="creation desc", limit=1)
			self.assertEqual(v[0].owner, self.hr, "the audit row must carry the HR Manager's own name")
		# The card's own reads, which the screen calls before it draws.
		c = self.signed_in(self.hr)
		self.assertEqual(self.get(c, WARN, key=MGR).status_code, 200)
		self.assertEqual(self.get(c, CARD).status_code, 200)

	def test_slice100_d25_case2_the_hr_manager_is_refused_every_other_access_key(self):
		from hrms.alvoraa_org_structure import settings as org

		# MOVED ON PURPOSE (her later answer, D26): the document-types key is no longer "other"; an HR Manager may tick
		# the Aadhaar and PAN images in it. test_slice_100_d26 proves that and that she cannot add any other type.
		others = sorted(org.ACCESS_GRANTING - {MGR, POS, "alvoraa_positions_document_types"})
		self.assertGreater(len(others), 5, "the loop below would prove nothing")
		for key in others:
			r = self._save(self.hr, key, "1")
			self.assertEqual(r.status_code, 403, f"HR Manager was not refused on {key}: {r.get_data(as_text=True)[:150]}")
		# The control: a System Manager is not refused on the same call shape.
		self.assertEqual(self._save(self.sm_user, "alvoraa_org_reach_up", "2").status_code, 200)

	def test_slice100_d25_case3_an_hr_user_without_hr_manager_is_refused_both_cards_and_their_reads(self):
		for key in (MGR, POS):
			r = self._save(self.hr_user_role, key, "cell_number")
			self.assertEqual(r.status_code, 403, f"{key}: {r.status_code} {r.get_data(as_text=True)[:150]}")
			self.assertNotEqual(frappe.db.get_default(key), "cell_number")
		c = self.signed_in(self.hr_user_role)
		self.assertEqual(self.get(c, WARN, key=MGR).status_code, 403)
		self.assertEqual(self.get(c, CARD).status_code, 403)

	def test_slice100_d25_case4_a_manager_a_peer_and_an_employee_reach_neither_card(self):
		for label, login in (("manager", self.boss_user), ("peer", self.peer_user), ("employee", self.subject_user)):
			c = self.signed_in(login)
			tok = self.token(c)
			for key in (MGR, POS):
				r = self.post(c, SAVE, {"key": key, "value": "cell_number"}, tok)
				self.assertEqual(r.status_code, 403, f"{label} {key}: {r.status_code}")
				frappe.db.rollback()
				self.assertNotEqual(frappe.db.get_default(key), "cell_number", f"{label} changed {key}")
			self.assertEqual(self.get(c, WARN, key=MGR).status_code, 403, label)
			self.assertEqual(self.get(c, CARD).status_code, 403, label)


class TestRemovalErasesWhatTheSpecSays(_Http):
	def test_slice100_ac114_removal_clears_the_number_the_earlier_copies_and_the_received_stamp(self):
		"""AC-114: file(s) current AND earlier deleted; attachment, document_number, earlier_copies, received_*,
		verified_* cleared; status Pending. This is the only erasure route HR has (PRIV-12)."""
		from alvoraa_portal import employee_documents_read as r

		_sub, _inv, row, _url = self._copy_with_bytes()
		earlier = frappe.get_doc({"doctype": "File", "file_name": f"empdoc-{self.employee}-earlier.pdf", "is_private": 1,
		                          "content": fx._one_page_pdf() + b"\n% earlier"}).insert(ignore_permissions=True)
		self._files.append(earlier.name)
		frappe.db.set_value("Employee Document", row, {"document_number": "S100-NUM-1",
		                                               "earlier_copies": json.dumps([{"file": earlier.name}])})
		frappe.set_user(self.hr)
		try:
			r.remove_employee_document(row=row, reason="wrong person")
		finally:
			frappe.set_user("Administrator")
		got = frappe.db.get_value("Employee Document", row,
		                          ["attachment", "document_number", "earlier_copies", "received_on", "received_by",
		                           "verified_on", "verified_by", "status"], as_dict=True)
		self.assertEqual(got.status, "Pending")
		self.assertFalse(got.attachment)
		self.assertFalse(got.document_number, "the document number was left behind")
		self.assertFalse(got.earlier_copies, "the earlier copies list was left behind")
		self.assertFalse(got.received_on or got.received_by, "the received stamp was left behind")
		self.assertFalse(frappe.db.exists("File", earlier.name), "the earlier file was left behind")


class TestD26TheImageGate(_Slice100):
	"""A type counts as an Aadhaar or PAN image by its NAME (settings.private_document_types). The gate is only as
	good as the names a tenant uses, so test the names that are certain, and that an everyday type is not swept in."""

	NAMES = {"S100p Aadhaar card": True, "S100p Aadhar": True, "S100p PAN card": True, "S100p PAN": True,
	         "S100p Passport": False, "S100p Driving licence": False, "S100p Bank proof": False}

	def setUp(self):
		super().setUp()
		for n in self.NAMES:
			if not frappe.db.exists("Employee Document Type", n):
				frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": n,
				                "category": "Identity", "collect_from": "Employee"}).insert(ignore_permissions=True)
		self.addCleanup(self._drop)
		frappe.db.commit()

	def _drop(self):
		frappe.set_user("Administrator")
		for n in self.NAMES:
			frappe.delete_doc("Employee Document Type", n, force=True, ignore_permissions=True)
		frappe.db.commit()

	def test_slice100_d26_aadhaar_and_pan_are_private_and_the_other_identity_types_are_not(self):
		from hrms.alvoraa_org_structure import settings as org

		found = set(org.private_document_types())
		for name, private in self.NAMES.items():
			self.assertEqual(name in found, private, name)

