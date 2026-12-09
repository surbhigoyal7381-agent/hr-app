"""Slice 100 (ALV-585): the document door, over a real HTTP request.

AC-23 (the delete matrix) and the two `zip_files` names. Calling a function in
process skips Frappe's own request checks, so the delete rule and the override of
`zip_files` are proved here the way a browser would meet them. Each refusal has a
control that proves the same URL works, so a refusal cannot be a broken URL.
Synthetic people only.
"""
import json
import re
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.utils import nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.test_slice_100_documents import _Slice100

DELETE = "/api/method/frappe.client.delete"
ZIPS = ("/api/method/frappe.core.api.file.zip_files", "/api/method/frappe.core.doctype.file.file.zip_files")
SEND = "/api/method/alvoraa_portal.hr_api.send_my_document"


class TestTheDoorOverHttp(_Slice100):
	def setUp(self):
		super().setUp()
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.pw = frappe.generate_hash(length=16)
		self.emp_user = frappe.db.get_value("Employee", self.employee, "user_id")
		for login in (self.emp_user, self.hr):
			update_password(login, self.pw)
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		frappe.db.commit()

	def tearDown(self):
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		super().tearDown()

	def signed_in(self, login):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": login, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, "the test login must work or every refusal below means nothing")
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

	def _a_document_file(self):
		f = frappe.get_doc({"doctype": "File", "file_name": "s100-http.pdf",
		                    "attached_to_doctype": "Employee", "attached_to_name": self.employee,
		                    "is_private": 1, "content": fx._one_page_pdf()}).insert(ignore_permissions=True)
		self._files.append(f.name)
		self._a_row("Received", attachment=f.file_url)
		# Her OWN upload. Frappe's own File rule lets an owner delete, so the only thing
		# standing between her and the delete is this slice's hook; a file owned by
		# somebody else would be refused by Frappe whatever the hook did.
		frappe.db.set_value("File", f.name, "owner", self.emp_user)
		frappe.db.commit()
		return f.name

	def _exists(self, name):
		frappe.db.rollback()   # see what the request's own connection committed
		return bool(frappe.db.exists("File", name))

	def test_slice100_the_employee_cannot_delete_her_own_document_file_over_http(self):
		name = self._a_document_file()
		client = self.signed_in(self.emp_user)
		r = self.post(client, DELETE, {"doctype": "File", "name": name}, self.token(client))
		self.assertNotEqual(r.status_code, 200, r.get_data(as_text=True)[:200])
		self.assertTrue(self._exists(name), "the file is still there")

	def test_slice100_hr_can_delete_the_same_file_over_http_the_control(self):
		name = self._a_document_file()
		client = self.signed_in(self.hr)
		r = self.post(client, DELETE, {"doctype": "File", "name": name}, self.token(client))
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertFalse(self._exists(name), "HR removed it, which proves the refusal above is the rule and not the URL")

	def test_slice100_zip_files_is_refused_to_hr_under_both_of_frappes_names(self):
		name = self._a_document_file()
		client = self.signed_in(self.hr)
		token = self.token(client)
		for url in ZIPS:
			r = self.post(client, url, {"files": json.dumps([name])}, token)
			self.assertEqual(r.status_code, 403, f"{url}: {r.get_data()[:60]!r}")

	def test_slice100_uploading_my_document_is_post_only_and_needs_the_token(self):
		client = self.signed_in(self.emp_user)
		token = self.token(client)
		g = client.get(SEND, headers=self.host, query_string={"row": "x", "file": "x"})
		self.assertIn(g.status_code, (403, 405))
		self.assertIn("PermissionError: Not permitted", g.get_data(as_text=True))
		r = self.post(client, SEND, {"row": "x", "file": "x"})   # no token
		self.assertNotEqual(r.status_code, 200)
		# The control: with the token the request reaches the function, which refuses the made-up row
		# in its own words - so the URL itself is good.
		r = self.post(client, SEND, {"row": "x", "file": "x"}, token)
		self.assertNotIn("Not permitted", r.get_data(as_text=True).split("PermissionError: ")[-1][:20])
