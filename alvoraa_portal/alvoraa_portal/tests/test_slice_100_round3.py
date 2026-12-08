"""Slice 100 (ALV-585), round 3: the test engineer's re-check of the second round of fixes.

Allowed case as well as refusal for the by-name scope fix, the unprivileged caller's view of AC-26/27, what is left
on disk when a deletion fails after the commit, and the manager and reader counts side by side with the old rule.
Synthetic people only. Written by the test engineer, not the builder.
"""
import json
import os
import statistics
import time
import urllib.parse
from unittest import mock

import frappe

from alvoraa_portal import employee_documents_read as docs
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import STORE_A, own_employee, own_user, second_company
from alvoraa_portal.tests.test_slice_100_documents import TYPE
from alvoraa_portal.tests.test_slice_100_proof import OPEN, REMOVE, _Http

LOG = "Alvoraa Photo Access Log"


class TestTheByNameScopeFixAllowsAsWellAsRefuses(_Http):
	"""With the new has_permission hook returning None, the refusal test stays green while in-scope HR is locked
	out (Frappe reads None as a refusal). So: the allowed case is asserted first, then the refusals."""
	MARK = "s100r3reasonmarker"

	def setUp(self):
		super().setUp()
		from frappe.utils.password import update_password
		self.other = second_company()
		self.far = own_employee("S100r3Far", branch=STORE_A, company=self.other)
		self.far_rows = fx.give_documents(self.far)
		self.cxo = own_user("s100r3cxo", ("Employee", "System Manager", "HR Manager"))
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
		return [(f"/api/resource/{dt}/{name}", {}),
		        ("/api/method/frappe.client.get", {"doctype": LOG, "name": name}),
		        ("/api/method/frappe.desk.form.load.getdoc", {"doctype": LOG, "name": name})]

	def _remove(self, rows, employee, tag):
		frappe.set_user(self.cxo)
		docs.remove_employee_document(row=next(iter(rows.values())), reason=f"note {self.MARK}{tag}")
		frappe.set_user("Administrator")
		frappe.db.commit()
		return frappe.db.get_value(LOG, {"employee": employee, "reason": ["like", f"%{self.MARK}{tag}%"]}, "name")

	def test_slice100_by_name_scope_in_scope_hr_reads_her_own_and_is_refused_the_other_company_and_hr_user_is_refused(self):
		near = self._remove(fx.give_documents(self.subject), self.subject, "near")
		far = self._remove(self.far_rows, self.far, "far")
		self.assertTrue(near and far)
		# ALLOWED: the company-wide HR Manager reads the in-scope row by all three routes. A hook that returns
		# None or False for everyone would lock her out and fail here.
		hr = self.signed_in(self.hr)
		for url, q in self._routes(near):
			r = self.get(hr, url, **q)
			self.assertEqual(r.status_code, 200, f"in-scope HR Manager refused by {url}: {r.status_code}")
			self.assertIn(f"{self.MARK}near", r.get_data(as_text=True), url)
		# the CXO reads both
		cxo = self.signed_in(self.cxo)
		for log, tag in ((near, "near"), (far, "far")):
			for url, q in self._routes(log):
				self.assertIn(f"{self.MARK}{tag}", self.get(cxo, url, **q).get_data(as_text=True), url)
		# REFUSED: the other company's row, for the in-scope HR Manager, on every route; and the same-shape answer
		# for a made-up name, so the refusal does not say whether the row exists.
		for url, q in self._routes(far):
			r = self.get(hr, url, **q)
			self.assertNotEqual(r.status_code, 200, url)
			self.assertNotIn(f"{self.MARK}far", r.get_data(as_text=True), url)
		for url, q in self._routes("doesnotexist1")[:2]:
			self.assertNotEqual(self.get(hr, url, **q).status_code, 200, url)
		# REFUSED: an HR User who is not an HR Manager (the log's role list does not include HR User)
		hu = self.signed_in(self.hr_user_role)
		for log in (near, far):
			for url, q in self._routes(log):
				r = self.get(hu, url, **q)
				self.assertNotEqual(r.status_code, 200, f"HR User read the log by {url}")
		# REFUSED: the manager, the employee, the peer
		for login in (self.boss_user, self.subject_user, self.peer_user):
			c = self.signed_in(login)
			for url, q in self._routes(near):
				self.assertNotEqual(self.get(c, url, **q).status_code, 200, f"{login}: {url}")


class TestAc26Ac27FromAScopedOutCaller(_Http):
	"""A store HR login out of a row's branch must not tell a real row from a made-up one, by the words, the status,
	or how long the refusal takes. Over real HTTP; the timing is measured and bounded loosely (a clock is noise)."""

	def test_slice100_ac26_ac27_a_real_row_out_of_scope_and_a_made_up_row_answer_alike_over_http(self):
		from frappe.utils.password import update_password
		p = fx.people()
		fx.give_documents(p["other_branch"])
		real = frappe.db.get_value("Employee Document", {"parent": p["other_branch"], "attachment": ["is", "set"]}, "name")
		self.assertTrue(real)
		store = p["hr_store_user"]
		update_password(store, self.pw)
		frappe.db.set_value("User", store, "last_password_reset_date", frappe.utils.nowdate())
		self._clear_limit(store)
		frappe.db.commit()
		c = self.signed_in(store)
		# CONTROL: she can open a document in her own branch, so a refusal is not "she cannot open anything".
		own = fx.give_documents(p["no_photo"])
		ok = self.get(c, OPEN, row=next(iter(own.values())))
		self.assertEqual(ok.status_code, 200, "the scoped HR login cannot open her own branch's document: the refusals prove nothing")
		times = {"real": [], "fake": []}
		seen = {"real": set(), "fake": set()}
		for i in range(25):
			for label, row in (("real", real), ("fake", f"s100r3nope{i}")):
				t = time.perf_counter()
				r = self.get(c, OPEN, row=row)
				times[label].append(time.perf_counter() - t)
				body = json.loads(r.get_data())
				msgs = [json.loads(m).get("message") for m in json.loads(body.get("_server_messages") or "[]")]
				seen[label].add((r.status_code, body.get("exception"), tuple(msgs)))
		self.assertEqual(len(seen["real"]), 1, seen["real"])
		self.assertEqual(seen["real"], seen["fake"], "the refusal differs in status or words")
		med = {k: statistics.median(v) for k, v in times.items()}
		print(f"AC26-27 median over 25 calls each: real out-of-scope row {med['real']*1000:.1f} ms, made-up row {med['fake']*1000:.1f} ms")
		self.assertLess(abs(med["real"] - med["fake"]), 0.05, f"median {med['real']*1000:.1f} ms for the real row, {med['fake']*1000:.1f} ms for a made-up one")
		self._clear_limit(store)


class TestWhatIsLeftWhenTheBytesCannotBeDeleted(_Http):
	def _own_copy(self):
		from hrms.alvoraa_employee_documents import employee_documents as ed
		self._a_row("Pending")
		blob = fx._one_page_pdf() + b"\n% " + frappe.generate_hash(length=24).encode()
		name = ed.store_a_copy(blob, "own.pdf", self.employee)
		url = frappe.db.get_value("File", name, "file_url")
		ed.record_received_copy(self.employee, TYPE, url)
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		frappe.db.commit()
		return row, name, url

	def test_slice100_d1_a_deletion_that_fails_after_the_commit_leaves_orphan_bytes_never_a_row_pointing_at_nothing(self):
		row, fname, url = self._own_copy()
		path = frappe.get_doc("File", fname).get_full_path()
		real = frappe.delete_doc

		def boom(doctype, *a, **k):
			if doctype == "File":
				raise OSError("disk")
			return real(doctype, *a, **k)

		frappe.set_user(self.hr)
		with mock.patch("frappe.delete_doc", side_effect=boom), mock.patch("frappe.log_error") as logged:
			out = docs.remove_employee_document(row=row, reason="disk fails")
		frappe.set_user("Administrator")
		frappe.db.rollback()
		self.assertEqual(out, {"removed": row})
		v = frappe.db.get_value("Employee Document", row, ["attachment", "status"], as_dict=True)
		self.assertEqual((v.attachment, v.status), (None, "Pending"), "the row was not cleared")
		self.assertTrue(os.path.exists(path), "control: the bytes are still on disk, so this is the orphan case")
		self.assertIn(fname, " ".join(str(c) for c in logged.call_args_list), "the orphan's File name is not logged")
		self.assertEqual(frappe.db.exists("Employee Document", {"attachment": url}), None, "a row still points at the orphan")
		# What cleans the orphan up? Nothing in the repo does: a File named empdoc-<employee>- that no row points to.
		self.assertTrue(frappe.db.exists("File", fname), "the orphan File row is not there to be found by a sweep")


class TestTheManagerAndReaderCountsSideBySide(_Http):
	def test_slice100_ac50_old_rule_against_new_rule_on_the_seeded_case(self):
		import hrms.alvoraa_org_structure.settings as org

		def mk(tag, status="Active", enabled=1, reports=()):
			user = own_user(f"s100r3{tag}", ("Employee",))
			emp = own_employee(f"S100r3{tag}", user=user)
			frappe.db.set_value("Employee", emp, "status", status)
			# AFTER the employee is saved: saving an Active Employee switches a disabled linked login back on
			# (ERPNext `update_user_status`), which would make M2 look enabled on every run after the first.
			frappe.db.set_value("User", user, "enabled", enabled)
			made = [emp]
			for i, st in enumerate(reports):
				r = own_employee(f"S100r3{tag}R{i}", reports_to=emp)
				frappe.db.set_value("Employee", r, "status", st)
				made.append(r)
			return made

		made = []

		def clean():
			frappe.set_user("Administrator")
			for n in made:
				frappe.db.set_value("Employee", n, {"reports_to": None, "status": "Left"})
			frappe.db.commit()
		self.addCleanup(clean)
		for tag in ("M1", "M2", "M3", "M4", "M5"):
			for e in frappe.get_all("Employee", filters={"first_name": ["like", f"S100r3{tag}%"]}, pluck="name"):
				frappe.db.set_value("Employee", e, {"reports_to": None, "status": "Left"})
		frappe.db.commit()

		def old_rule():
			rows = frappe.get_all("Employee", filters={"status": "Active", "reports_to": ["is", "set"]}, pluck="reports_to", limit_page_length=0)
			return len(set(rows)), len(rows)
		o0, n0 = old_rule(), org.manager_audience()
		for tag, kw in (("M1", dict(reports=("Active",) * 5)), ("M2", dict(enabled=0, reports=("Active",) * 2)),
		                ("M3", dict(status="Left", reports=("Active",) * 3)), ("M4", dict(reports=("Left",))),
		                ("M5", dict(reports=("Active",) * 2))):
			made += mk(tag, **kw)
		frappe.db.commit()
		o1, n1 = old_rule(), org.manager_audience()
		old = (o1[0] - o0[0], o1[1] - o0[1])
		new = (n1["managers"] - n0["managers"], n1["reports"] - n0["reports"])
		self.assertEqual(old, (4, 12), "the old rule's figure on this case: M1, M2, M3 and M5 counted, with their 12 reports")
		self.assertEqual(new, (2, 7), "the spec's figure: M1 and M5 only, with their 7 reports")

	def test_slice100_reach_the_reader_count_is_people_not_role_rows(self):
		import hrms.alvoraa_org_structure.settings as org
		roles = org.position_readers()["roles"]
		self.assertGreaterEqual(len(roles), 2, "the Positions page is read by one role only: nothing to test")
		user = own_user("s100r3twoseats", ("Employee", roles[0], roles[1]))
		frappe.db.set_value("User", user, "enabled", 0)         # start from a login that is switched off
		frappe.db.commit()
		before = org.position_readers()["people"]
		frappe.db.set_value("User", user, "enabled", 1)
		frappe.db.commit()
		self.assertEqual(org.position_readers()["people"] - before, 1, "a login holding two reader roles counted twice, or a live login not at all")
		frappe.db.set_value("User", user, "enabled", 0)
		frappe.db.commit()
		self.assertEqual(org.position_readers()["people"], before, "a disabled login still counts")


# ---------------------------------------------------------------------------------------------
# PRIV-2, AC-17, AC-75: no shipped string claims OUR copy is masked, hidden, protected or secure
# ---------------------------------------------------------------------------------------------
ADVICE_079 = ("Sending an identity card? Use the masked copy if the issuer offers one. For Aadhaar, download the masked "
              "Aadhaar from the UIDAI website. Do not black out the numbers yourself — the code printed on an older "
              "card can still carry them.")


def _strings_a_person_sees(path, text):
	"""The quoted strings of one shipped file, with the comments nobody sees taken out first."""
	import re
	if path.endswith(".html"):
		text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
		text = re.sub(r"\{#.*?#\}", "", text, flags=re.S)
	else:
		text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
		text = re.sub(r"(?m)^\s*//.*$", "", text)
	return [m.group(2) for m in re.finditer(r"""(["'])((?:\\.|(?!\1)[^\\\n])+)\1""", text)]


def claims_our_copy_is_safe(path, text):
	"""Strings that carry one of the banned words and are not one of the two permitted kinds."""
	import re
	bad = re.compile(r"\b(mask|masked|hidden|protected|secure[d]?)\b", re.I)
	about_a_copy = re.compile(r"aadhaar|aadhar|\bPAN\b|copy|copies|document|identity|photograph", re.I)
	out = []
	for s in _strings_a_person_sees(path, text):
		if s == ADVICE_079 or not about_a_copy.search(s):
			continue
		# AC-17 (c), D29: the Positions warning that the reader gets the whole image, "not a masked number"
		cleaned = re.sub(r"the whole document image, not a masked number", "", s, flags=re.I)
		cleaned = re.sub(r"(nothing is masked|not masked)", "", cleaned, flags=re.I)
		if bad.search(cleaned):
			out.append(s[:140])
	return out


class TestNoShippedStringClaimsOurCopyIsMasked(_Http):
	def _shipped(self):
		app = frappe.get_app_path("alvoraa_portal")
		for rel in ("public/js/ess/portal.js", "public/js/alvoraa_joiner_submission.js", "www/joining.html"):
			path = os.path.join(app, rel)
			if os.path.exists(path):
				yield rel, open(path, encoding="utf-8").read()

	def test_slice100_priv2_ac17_ac75_no_shipped_string_claims_our_copy_is_masked_hidden_protected_or_secure(self):
		# The break-it from AC-17, and the two permitted kinds, asked of the checker itself first
		self.assertEqual(claims_our_copy_is_safe("x.js", '__("Your Aadhaar copy is masked.")'), ["Your Aadhaar copy is masked."])
		self.assertEqual(claims_our_copy_is_safe("x.js", '__("Aadhaar - Not masked. Shown exactly as sent.")'), [])
		self.assertEqual(claims_our_copy_is_safe("x.js", '__("Nothing is masked")'), [])
		# D29: the two Positions warnings stay allowed; a claim next to one of them does not
		self.assertEqual(claims_our_copy_is_safe("x.js", '__("shows {0} the whole document image, not a masked number.")'), [])
		self.assertEqual(claims_our_copy_is_safe("x.js", '__("A reader given one of these opens the whole document image, not a masked number. ")'), [])
		self.assertEqual(len(claims_our_copy_is_safe("x.js", '__("Your Aadhaar copy is masked. A reader opens the whole document image, not a masked number.")')), 1)
		self.assertEqual(claims_our_copy_is_safe("x.html", '{{ _("%s") }}' % ADVICE_079), [])
		self.assertEqual(claims_our_copy_is_safe("x.html", '<!-- the masked download is genuinely masked --><p>{{ _("Your documents") }}</p>'), [])
		found = []
		seen_advice = False
		for rel, text in self._shipped():
			seen_advice = seen_advice or ADVICE_079 in text
			found += [(rel, s) for s in claims_our_copy_is_safe(rel, text)]
		self.assertTrue(seen_advice, "the slice 079 advice is no longer shipped: it must not be deleted (AC-17)")
		self.assertEqual(found, [], "a shipped string claims our copy is masked, hidden, protected or secure")
