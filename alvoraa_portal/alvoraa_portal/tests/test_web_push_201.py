"""Slice 201: phone notifications (web push with no body).

Every key in this file is made inside the test, in memory. No test reads a key from any site config, and no
test sends a request: `web_push._post` is replaced and records what it was given.

Pin tests (a bad merge that drops the feature fails one of these):
  TestStopAllAndTheKey.test_stop_all_sends_nothing
  TestTheSignedRequest.test_the_request_is_what_rfc_8292_asks_for
"""

import base64
from unittest.mock import patch

import frappe
import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import web_push

HOST = "push.example.test"
ADDRESS = "https://%s/send/abc123" % HOST
CONTACT = "mailto:push-contact@example.test"


def make_keys():
	"""A fresh key pair, made here: (private text, public text)."""
	key = ec.generate_private_key(ec.SECP256R1())
	private = web_push._b64e(key.private_numbers().private_value.to_bytes(32, "big"))
	public = web_push._b64e(key.public_key().public_bytes(
		serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
	return private, public


def config(**over):
	"""A site config with push set up, made in memory."""
	private, public = make_keys()
	base = {web_push.PRIVATE_KEY: private, web_push.PUBLIC_KEY: public, web_push.CONTACT: CONTACT,
	        web_push.HOSTS: [HOST]}
	base.update(over)
	return {k: v for k, v in base.items() if v is not None}


class Sent:
	"""Stands in for the one outgoing request and records every call."""

	def __init__(self, status=201):
		self.calls = []
		self.status = status

	def __call__(self, url, headers):
		self.calls.append((url, dict(headers)))
		return self.status


def with_config(cfg):
	return patch("frappe.config.get_site_config", side_effect=lambda: frappe._dict(cfg))


class TestStopAllAndTheKey(FrappeTestCase):
	"""US-1. Written before any other push code (SEC-1)."""

	def test_stop_all_sends_nothing(self):
		"""AC-1 and AC-2: the same call sends once with stop-all off and never with it on."""
		fake = Sent()
		with with_config(config()), patch.object(web_push, "_post", fake):
			self.assertEqual(web_push.send(ADDRESS, 600), 201)
		self.assertEqual(len(fake.calls), 1, "AC-2: with stop-all off the call goes out once")
		fake = Sent()
		with with_config(config(**{web_push.STOP_ALL: 1})), patch.object(web_push, "_post", fake):
			self.assertIsNone(web_push.send(ADDRESS, 600))
		self.assertEqual(fake.calls, [], "AC-1: with stop-all on nothing leaves the server")

	def test_any_odd_stop_all_value_still_stops(self):
		"""A typo must stop the channel, not leave it running."""
		for value in (1, True, "1", "true", "yes", "on"):
			fake = Sent()
			with with_config(config(**{web_push.STOP_ALL: value})), patch.object(web_push, "_post", fake):
				self.assertIsNone(web_push.send(ADDRESS, 600), value)
			self.assertEqual(fake.calls, [], value)
		for value in (0, False, "0", None, ""):
			self.assertFalse(_stopped_with(value), value)

	def test_no_key_no_contact_or_a_mismatched_public_half_sends_nothing(self):
		"""AC-3."""
		_private, other_public = make_keys()
		for bad in ({web_push.PRIVATE_KEY: None}, {web_push.PUBLIC_KEY: None}, {web_push.CONTACT: None},
		            {web_push.PUBLIC_KEY: other_public}, {web_push.PRIVATE_KEY: "not-a-key"}):
			fake = Sent()
			with with_config(config(**bad)), patch.object(web_push, "_post", fake):
				self.assertIsNone(web_push.send(ADDRESS, 600), bad.keys())
			self.assertEqual(fake.calls, [])

	def test_stop_all_is_read_from_the_config_files_not_from_frappe_conf(self):
		"""A job's `frappe.conf` is fixed when it starts and would never see a stop-all set mid-run."""
		fake = Sent()
		with with_config(config(**{web_push.STOP_ALL: 1})), patch.object(web_push, "_post", fake), \
				patch.dict(frappe.conf, {web_push.STOP_ALL: 0}):
			self.assertIsNone(web_push.send(ADDRESS, 600))
		self.assertEqual(fake.calls, [])


def _stopped_with(value):
	with with_config(config(**{web_push.STOP_ALL: value})):
		return web_push.stopped()


class TestTheAddress(FrappeTestCase):
	"""AC-15: which addresses may be stored and sent to."""

	def test_only_an_https_name_on_the_list_is_acceptable(self):
		bad = ["http://%s/x" % HOST, "https://127.0.0.1/x", "https://[::1]/x", "https://%s:8443/x" % HOST,
		       "https://user:pw@%s/x" % HOST, "https://example.com/x", "https://evil%s/x" % HOST,
		       "https://%s.evil.test/x" % HOST, "https://%s/%s" % (HOST, "a" * 1100), "", None, 5]
		with with_config(config()):
			for address in bad:
				self.assertFalse(web_push.address_ok(address), address)
			self.assertTrue(web_push.address_ok(ADDRESS))
			self.assertTrue(web_push.address_ok("https://sub.%s/x" % HOST), "a sub-domain of a listed host")

	def test_with_no_list_every_address_is_refused(self):
		"""Fail closed: the list is written by hand from the first real subscriptions."""
		with with_config(config(**{web_push.HOSTS: None})):
			self.assertFalse(web_push.address_ok(ADDRESS))

	def test_an_address_off_the_list_is_never_requested(self):
		fake = Sent()
		with with_config(config()), patch.object(web_push, "_post", fake):
			self.assertIsNone(web_push.send("https://example.com/x", 600))
		self.assertEqual(fake.calls, [])


class TestTheSignedRequest(FrappeTestCase):
	"""OPS-65. Verified with `cryptography` directly, so the signer cannot grade itself."""

	def test_the_request_is_what_rfc_8292_asks_for(self):
		cfg = config()
		fake = Sent()
		with with_config(cfg), patch.object(web_push, "_post", fake):
			web_push.send(ADDRESS, 600)
		url, headers = fake.calls[0]
		self.assertEqual(url, ADDRESS)
		# (7) no body words, TTL set, Content-Length 0
		self.assertEqual(headers["TTL"], "600")
		self.assertEqual(headers["Content-Length"], "0")
		self.assertEqual(set(headers), {"Authorization", "TTL", "Content-Length"})
		# (6) the header is exactly `vapid t=<jwt>, k=<public key>`
		prefix, rest = headers["Authorization"].split("vapid t=", 1)
		self.assertEqual(prefix, "")
		token, k = rest.split(", k=", 1)
		self.assertEqual(k, cfg[web_push.PUBLIC_KEY])
		self.assertEqual(len(web_push._b64d(k)), 65, "the uncompressed point")
		self.assertEqual(web_push._b64d(k)[0], 4)
		self.assertNotIn("=", k, "no padding")
		head, body, signature = token.split(".")
		raw = web_push._b64d(signature)
		# (1) 64 raw bytes, and it verifies with the public key
		self.assertEqual(len(raw), 64)
		public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), web_push._b64d(k))
		public.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")),
		              ("%s.%s" % (head, body)).encode(), ec.ECDSA(hashes.SHA256()))
		import json
		header = json.loads(web_push._b64d(head))
		claims = json.loads(web_push._b64d(body))
		self.assertEqual(header["alg"], "ES256")                 # (2)
		self.assertEqual(claims["aud"], "https://%s" % HOST)     # (3) scheme and host only, no path
		self.assertEqual(claims["sub"], CONTACT)                 # (5)
		import time
		self.assertGreater(claims["exp"], time.time())           # (4)
		self.assertLessEqual(claims["exp"], time.time() + 24 * 3600)

	def test_a_timeout_is_no_answer_and_does_not_raise(self):
		def boom(url, headers):
			raise requests.Timeout()
		with with_config(config()), patch.object(web_push, "_post", boom):
			self.assertEqual(web_push.send(ADDRESS, 600), web_push.NO_ANSWER)

	def test_the_real_post_has_no_body_no_redirects_and_short_timeouts(self):
		"""What goes to `requests`: an empty body, redirects off, 3 and 5 seconds."""
		with patch("alvoraa_portal.web_push.requests.post") as post:
			post.return_value.status_code = 201
			self.assertEqual(web_push._post(ADDRESS, {"TTL": "1"}), 201)
		_args, kwargs = post.call_args
		self.assertEqual(kwargs["data"], b"")
		self.assertFalse(kwargs["allow_redirects"])
		self.assertEqual(kwargs["timeout"], (3, 5))

	def test_signing_is_available_in_this_image(self):
		"""A Frappe bump that drops PyJWT or ES256 fails here, loudly, instead of in production."""
		import jwt
		key = ec.generate_private_key(ec.SECP256R1())
		self.assertTrue(jwt.encode({"a": 1}, key, algorithm="ES256"))


# ═════════════════════════════════════════════════════════════════════════════
# Everything below needs people and companies: it uses the same world as the grooming tests (every name ends
# G066), so it runs on an empty site.
# ═════════════════════════════════════════════════════════════════════════════

import json
from datetime import datetime, time as dtime, timedelta

from alvoraa_portal.tests import test_grooming_066 as world
from alvoraa_portal.tests.test_grooming_066 import COMPANY, OFF, OTHER, P, as_user, user

setUpModule = world.setUpModule
tearDownModule = world.tearDownModule

SUB = web_push.SUB


def address(n):
	return "https://%s/send/%s" % (HOST, n)


def clean():
	frappe.db.delete(SUB)
	frappe.db.delete("Notification Log", {"for_user": ["like", "%g066.test"]})
	frappe.db.delete("Version", {"ref_doctype": SUB})
	frappe.db.set_value("Company", COMPANY, web_push.SWITCH, 0)
	frappe.db.set_value("Company", OTHER, web_push.SWITCH, 0)
	frappe.cache.delete_value("alvoraa_web_push_any")
	frappe.cache.delete_value(web_push.RESUME)
	# a "Not now" left by an earlier run (or a failed test) must not leak into the next test
	for first in P:
		frappe.defaults.clear_user_default(web_push.QUIET, user(first))
		frappe.cache.delete_value(web_push.COUNTS, user=user(first))
	# a test that failed half-way must not leave a login off or a person left for the next one
	for first in P:
		frappe.db.set_value("User", user(first), "enabled", 1)
		if first != "Lena":                      # Lena is a leaver in the world itself
			frappe.db.set_value("Employee", P[first], {"status": "Active", "relieving_date": None})


class Base(FrappeTestCase):
	"""Each test starts with the switch off, no rows, and a config made in memory (no real key is read)."""

	def setUp(self):
		frappe.set_user("Administrator")
		clean()
		self.cfg = config()
		patcher = with_config(self.cfg)
		patcher.start()
		self.addCleanup(patcher.stop)
		self.fake = Sent()
		post = patch.object(web_push, "_post", self.fake)
		post.start()
		self.addCleanup(post.stop)
		sleep = patch.object(web_push.time, "sleep", lambda s: None)
		sleep.start()
		self.addCleanup(sleep.stop)

	def tearDown(self):
		frappe.set_user("Administrator")
		clean()
		frappe.db.commit()

	def on(self, company=COMPANY):
		frappe.db.set_value("Company", company, web_push.SWITCH, 1)
		frappe.cache.delete_value("alvoraa_web_push_any")

	def subscribe(self, first, n=1):
		with as_user(first):
			web_push.subscribe(address("%s-%s" % (first, n)))
		return address("%s-%s" % (first, n))

	def rows(self, first=None):
		filters = {"user": user(first)} if first else {}
		return frappe.get_all(SUB, filters=filters, fields=["name", "user", "endpoint", "key_id", "last_pushed"],
		                      order_by="creation asc, name asc")


class TestTheStoreAndEndpoints(Base):
	"""US-3 (AC-11 to AC-24)."""

	def test_a_guest_is_refused_and_each_endpoint_takes_post_only(self):
		"""AC-12."""
		frappe.set_user("Guest")
		for fn, args in ((web_push.state, ()), (web_push.subscribe, (address(1),)), (web_push.unsubscribe, ()),
		                 (web_push.hr_card, ()), (web_push.hr_save, (COMPANY, 1))):
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
				fn(*args)
		frappe.set_user("Administrator")
		for name in ("state", "subscribe", "unsubscribe", "hr_card", "hr_save"):
			fn = getattr(web_push, name)
			self.assertIn(fn, frappe.whitelisted, name)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"], name)

	def test_subscribe_stores_the_session_login_and_the_body_cannot_name_another(self):
		"""AC-13: the only argument is the address, so no login, employee id or name can be sent."""
		import inspect
		self.on()
		self.assertEqual(list(inspect.signature(web_push.subscribe.__wrapped__).parameters), ["endpoint"])
		self.subscribe("Rahul")
		(row,) = self.rows()
		self.assertEqual(row.user, user("Rahul"))
		self.assertEqual(row.key_id, web_push.signing_key()[2])
		self.assertEqual(row.name, hashlib_sha256(address("Rahul-1")))

	def test_a_person_the_company_does_not_cover_is_refused_and_no_row_is_made(self):
		"""AC-11, AC-14: switch off; no Active record; a company with the switch off; one record off."""
		with as_user("Rahul"), self.assertRaises(frappe.PermissionError):
			web_push.subscribe(address(1))               # AC-11: switch off
		self.on()
		with as_user("Om"), self.assertRaises(frappe.PermissionError):
			web_push.subscribe(address(2))               # a System Manager with no Employee record
		with as_user("Lena"), self.assertRaises(frappe.PermissionError):
			web_push.subscribe(address(3))               # her only record is Left
		frappe.db.set_value("Employee", P["Deepa"], "company", OFF)
		try:
			with as_user("Deepa"), self.assertRaises(frappe.PermissionError):
				web_push.subscribe(address(4))           # her company's switch is off
		finally:
			frappe.db.set_value("Employee", P["Deepa"], "company", COMPANY)
		self.assertEqual(self.rows(), [])

	def test_a_bad_address_is_refused_and_no_row_is_made(self):
		"""AC-15."""
		self.on()
		for bad in ("http://%s/x" % HOST, "https://127.0.0.1/x", "https://example.com/x",
		            "https://%s:8443/x" % HOST, "https://u:p@%s/x" % HOST, "https://%s/%s" % (HOST, "a" * 1100)):
			with as_user("Rahul"), self.assertRaises(frappe.PermissionError, msg=bad[:40]):
				web_push.subscribe(bad)
		self.assertEqual(self.rows(), [])

	def test_a_second_person_takes_over_a_browser_and_the_first_loses_it(self):
		"""AC-16, and AC-80 on the server side: the first person's row is removed when the second asks."""
		self.on()
		shared = self.subscribe("Rahul", "shared")
		with as_user("Ravi"):
			web_push.subscribe(shared)
		self.assertEqual([r.user for r in self.rows()], [user("Ravi")])
		self.assertEqual(self.rows("Rahul"), [])

	def test_state_for_another_persons_address_says_not_mine_and_removes_it(self):
		"""AC-19 and AC-80."""
		self.on()
		theirs = self.subscribe("Rahul", "theirs")
		with as_user("Ravi"):
			answer = web_push.state(theirs)
			self.assertEqual((answer["mine"], answer["name"]), (False, None))
			self.assertEqual(web_push.state(address("nobody")), dict(answer))      # the same as an unknown one
		self.assertEqual(self.rows("Rahul"), [], "AC-80: the first person's row is gone")
		mine = self.subscribe("Ravi", "mine")
		with as_user("Ravi"):
			answer = web_push.state(mine)
		self.assertEqual((answer["mine"], answer["name"], answer["on"]), (True, "Ravi", True))
		self.assertEqual(answer["key"], self.cfg[web_push.PUBLIC_KEY])         # AC-24

	def test_the_sixth_browser_drops_the_oldest(self):
		"""AC-17."""
		self.on()
		for n in range(1, 7):
			self.subscribe("Rahul", n)
			frappe.db.set_value(SUB, hashlib_sha256(address("Rahul-%s" % n)), "creation",
			                    datetime.now() - timedelta(minutes=10 - n), update_modified=False)
		names = [r.name for r in self.rows("Rahul")]
		self.assertEqual(len(names), 5)
		self.assertNotIn(hashlib_sha256(address("Rahul-1")), names)

	def test_unsubscribe_answers_the_same_whether_the_row_exists_and_leaves_no_copy(self):
		"""AC-18, and the hard delete."""
		self.on()
		gone = self.subscribe("Rahul", "gone")
		with as_user("Rahul"):
			first = web_push.unsubscribe(gone)
			second = web_push.unsubscribe(gone)
			unknown = web_push.unsubscribe(address("never"))
		self.assertEqual(first, second)
		self.assertEqual(second, unknown)
		self.assertEqual(self.rows(), [])
		self.assertEqual(frappe.db.count("Deleted Document", {"deleted_doctype": SUB}), 0)

	def test_nobody_but_the_server_can_read_the_table(self):
		"""AC-20 (SEC-9): no role has a permission row; a list, a read and the REST read give nothing."""
		self.on()
		self.subscribe("Rahul")
		self.assertEqual(frappe.get_meta(SUB).permissions, [])
		for first in ("Ritika", "Om"):                     # an HR Manager and a System Manager
			with as_user(first):
				self.assertFalse(frappe.has_permission(SUB, "read"), first)
				with self.assertRaises(frappe.PermissionError):
					frappe.get_list(SUB, fields=["endpoint"])
				with self.assertRaises(frappe.PermissionError):
					frappe.client.get_list(SUB, fields=["endpoint"])
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": SUB}), 0)

	def test_the_table_holds_only_the_agreed_fields(self):
		"""AC-21 as decided 23 Dec (decision 2): login, address, key id and last pushed time. The work figures are
		NOT here (they live in the cache only), and neither is anything else. A new field fails here."""
		fields = {f.fieldname for f in frappe.get_meta(SUB).fields}
		self.assertEqual(fields, {"user", "endpoint", "key_id", "last_pushed"})
		self.assertNotIn("work_counts", frappe.db.get_table_columns(SUB), "and no such column in the table")

	def test_subscribe_is_limited_to_ten_an_hour_per_person(self):
		"""AC-22: the 11th call in an hour gets the repo's "Too many tries" refusal."""
		self.on()
		cmd = "alvoraa_portal.web_push.subscribe"
		frappe.cache.delete_keys("rl:%s" % cmd)
		old_request, old_cmd = getattr(frappe.local, "request", None), frappe.form_dict.get("cmd")
		frappe.local.request = frappe._dict(method="POST")
		try:
			with as_user("Rahul"):
				frappe.form_dict.cmd = cmd                      # set_user wipes form_dict, so set it after
				for _n in range(10):
					with self.assertRaises(frappe.PermissionError):
						web_push.subscribe("http://not-https.example.test/x")
				with self.assertRaises(Exception) as cm:
					web_push.subscribe("http://not-https.example.test/x")
			self.assertNotIsInstance(cm.exception, frappe.PermissionError, "the limit, not the address check")
			self.assertIn("Too many tries", json.dumps(frappe.local.message_log, default=str))
		finally:
			frappe.local.request = old_request
			frappe.form_dict.cmd = old_cmd
			frappe.cache.delete_keys("rl:%s" % cmd)


def hashlib_sha256(text):
	import hashlib
	return hashlib.sha256(text.encode()).hexdigest()


class TestTheCompanySwitch(Base):
	"""US-2 (AC-7 to AC-11) and the HR card (AC-84 to AC-91), ."""

	def test_the_switch_is_off_by_default_on_every_company(self):
		"""AC-7."""
		for company in (COMPANY, OTHER, OFF):
			self.assertEqual(frappe.db.get_value("Company", company, web_push.SWITCH), 0)

	def test_the_fields_are_created_by_both_install_paths_and_twice_is_safe(self):
		"""DevOps P1: `after_install` as well as `after_migrate`, and running it again changes nothing."""
		import alvoraa_portal.hooks as hooks
		self.assertIn("alvoraa_portal.web_push.after_migrate", hooks.after_migrate)
		self.assertIn("alvoraa_portal.web_push.after_migrate", hooks.after_install)
		before = frappe.db.count("Custom Field", {"dt": "Company", "fieldname": ["like", "alvoraa_web_push%"]})
		perms = frappe.db.count("Custom DocPerm", {"parent": "Company", "permlevel": 1})
		self.assertTrue(web_push.after_migrate())
		self.assertEqual(frappe.db.count("Custom Field", {"dt": "Company", "fieldname": ["like", "alvoraa_web_push%"]}),
		                 before)
		self.assertEqual(frappe.db.count("Custom DocPerm", {"parent": "Company", "permlevel": 1}), perms)
		self.assertEqual(before, 2, "section and switch; no \"last good send\" (dropped 23 Dec)")

	def test_only_an_hr_manager_of_that_company_or_a_system_manager_changes_the_switch(self):
		"""AC-8 (PRIV-1)."""
		for first, company, allowed in (("Ritika", COMPANY, True), ("Ritika", OTHER, False), ("Hari", COMPANY, False),
		                                ("Rahul", COMPANY, False), ("Om", OTHER, True)):
			with as_user(first):
				try:
					result = web_push.hr_save(company, 1)
					ok = True
				except frappe.PermissionError:
					ok = False
			self.assertEqual(ok, allowed, (first, company))
			self.assertEqual(frappe.db.get_value("Company", company, web_push.SWITCH), 1 if allowed else 0,
			                 (first, company))
			frappe.db.set_value("Company", company, web_push.SWITCH, 0)

	def test_a_direct_save_by_rest_is_refused_too(self):
		"""AC-8: the guard is on the Company save itself, not only on the card's endpoint."""
		with as_user("Hari"):
			doc = frappe.get_doc("Company", COMPANY)
			doc.set(web_push.SWITCH, 1)
			with self.assertRaises(frappe.PermissionError):
				doc.save()

	def test_switching_off_stops_the_next_check_with_no_stale_switch(self):
		"""AC-9 and AC-10: off then on keeps the person's row and the next new thing reaches them."""
		self.on()
		self.subscribe("Rahul")
		frappe.db.set_value("Company", COMPANY, web_push.SWITCH, 0)
		self.assertEqual(web_push.eligible([user("Rahul")]), {})
		self.assertEqual(len(self.rows("Rahul")), 1, "the row is kept")
		self.on()
		self.assertEqual(list(web_push.eligible([user("Rahul")])), [user("Rahul")])

	def test_there_is_no_last_good_send_field_and_no_company_permission_row_for_it(self):
		"""Dropped by her on 23 Dec: the code makes no such field, makes no level-1 permission row on Company, and
		writes nothing to Company on a check."""
		self.assertEqual([f["fieldname"] for f in web_push.FIELDS["Company"]],
		                 ["alvoraa_web_push_section", web_push.SWITCH])
		perms = frappe.db.count("Custom DocPerm", {"parent": "Company"})
		web_push.after_migrate()
		self.assertEqual(frappe.db.count("Custom DocPerm", {"parent": "Company"}), perms,
		                 "after_migrate must not touch the permission rows of Company")
		self.assertFalse(frappe.db.exists("Custom Field", {"dt": "Company", "fieldname": "alvoraa_web_push_last_good"}))

	def test_the_card_for_each_role(self):
		"""AC-84, AC-89, AC-91: who is shown what; the keys are pinned."""
		self.on()
		with as_user("Rahul"):
			self.assertEqual(web_push.hr_card(), {"stopped": False, "companies": []})
		with as_user("Hari"):                                    # an HR User: may not change the switch
			self.assertEqual(web_push.hr_card()["companies"], [])
		with as_user("Ritika"):
			card = web_push.hr_card()
			self.assertEqual([c["company"] for c in card["companies"]], [COMPANY])
			self.assertEqual(set(card["companies"][0]), {"company", "on", "can_edit", "count"},
			                 "no time, no person, no list")
			self.assertEqual(set(card), {"stopped", "companies"})
		with as_user("Om"):
			card = web_push.hr_card()
			self.assertIn(COMPANY, [c["company"] for c in card["companies"]])
			mine = [c for c in card["companies"] if c["company"] == COMPANY][0]
			self.assertEqual(set(mine), {"company", "on", "can_edit", "count"}, "the same four keys for a System Manager")

	def test_the_count_is_hidden_under_five_people_and_counts_people_not_browsers(self):
		"""AC-87, AC-88."""
		self.on()
		five = ("Sunil", "Ravi", "Rahul", "Deepa", "Neha")
		for first in five[:4]:
			for n in (1, 2):                                      # two browsers each
				self.subscribe(first, n)
		with as_user("Ritika"):
			card = web_push.hr_card()["companies"][0]
		self.assertIsNone(card["count"], "four people, eight browsers: still under 5")
		self.assertNotIn("4", json.dumps(card["count"]))
		self.subscribe(five[4])
		with as_user("Ritika"):
			self.assertEqual(web_push.hr_card()["companies"][0]["count"], 5)


# ── the check ────────────────────────────────────────────────────────────────

from datetime import date


def day_at(h, m=0, s=0):
	return datetime.combine(date.today(), dtime(h, m, s))


class CheckBase(Base):
	"""The check with a pinned clock, a fake sender and stubbed work counts (the real counts have their own tests)."""

	def setUp(self):
		super().setUp()
		self.counts = {"leave_approvals": 0, "shift_requests": 0}
		stub = patch.object(web_push, "count_as", side_effect=lambda person: dict(self.counts))
		stub.start()
		self.addCleanup(stub.stop)
		self.log = patch.object(web_push, "_log")
		self.logger = self.log.start().return_value
		self.addCleanup(self.log.stop)
		self.on()
		self.clock = None
		for first, kind in (("Rahul", "Website User"), ("Ravi", "System User")):
			frappe.db.set_value("User", user(first), "user_type", kind)

	def at(self, h, m=0, s=0):
		"""Pin the site clock for what follows."""
		patcher = patch.object(web_push, "now_datetime", return_value=day_at(h, m, s))
		patcher.start()
		self.addCleanup(patcher.stop)

	def move_to(self, h, m=0, s=0):
		self.at(h, m, s)

	def notice(self, first, when, doctype="Announcement", name="N1", subject="Salary 50000 for Anita Verma"):
		row = frappe.get_doc({"doctype": "Notification Log", "for_user": user(first), "type": "Alert",
		                      "subject": subject, "document_type": doctype, "document_name": name})
		row.insert(ignore_permissions=True)
		frappe.db.set_value("Notification Log", row.name, "creation", when, update_modified=False)
		return row.name

	def baseline(self, *people):
		"""Subscribe each person and run the first check, which stores their starting point."""
		self.at(10, 0)
		for first in people:
			self.subscribe(first)
		web_push.run_check()
		self.assertEqual(self.fake.calls, [], "a first check is a baseline and pushes nothing")

	def run_at(self, h, m=0, s=0):
		with patch.object(web_push, "now_datetime", return_value=day_at(h, m, s)):
			return web_push.run_check()

	def kept(self, first):
		"""The work figures the cache holds for this person: {"at": ..., "counts": {...}} or None."""
		return frappe.cache.get_value(web_push.COUNTS, user=user(first), expires=True)


class TestTheCheck(CheckBase):
	def test_the_first_check_stores_a_starting_point_and_pushes_nothing(self):
		"""AC-109."""
		self.notice("Rahul", day_at(9, 58))
		self.baseline("Rahul")
		(row,) = self.rows("Rahul")
		self.assertEqual(row.last_pushed, day_at(10, 0))
		self.assertEqual(self.kept("Rahul")["counts"], self.counts, "the figures are kept in the cache")

	def test_a_new_notice_pushes_once_and_the_request_carries_nothing_about_it(self):
		"""AC-120 and the common checks: one request, empty body, the same headers whatever the kind."""
		self.baseline("Rahul")
		self.notice("Rahul", day_at(10, 1))
		result = self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1)
		url, headers = self.fake.calls[0]
		self.assertEqual(url, address("Rahul-1"))
		self.assertEqual(set(headers), {"Authorization", "TTL", "Content-Length"})
		self.assertEqual(headers["TTL"], "7200")
		self.assertEqual(result["sent"], 1)
		# The signed header ends in random base64, so a short word such as "N1" can appear in it by chance. Look at what
		# can carry meaning: the address, the TTL, and the decoded header and claims of the signed token (never its
		# signature).
		token = headers["Authorization"].split("vapid t=", 1)[1].split(", k=", 1)[0]
		head, body, _signature = token.split(".")
		meaningful = json.dumps([url, headers["TTL"], headers["Content-Length"],
		                         json.loads(web_push._b64d(head)), json.loads(web_push._b64d(body))])
		for text in ("Salary", "50000", "Anita", "Announcement", "N1", user("Rahul")):
			self.assertNotIn(text, meaningful)
		self.run_at(10, 10)
		self.assertEqual(len(self.fake.calls), 1, "the same row is never pushed twice")

	def test_every_kind_gives_the_same_request(self):
		"""AC-120: the headers differ only in the signed token (which holds the time), not in the kind."""
		from alvoraa_portal import notices
		self.baseline("Rahul")
		shapes = []
		for n, (dt, subject) in enumerate(((notices.ANNOUNCEMENT, "x"), (notices.WAIVER, "w"))):
			self.fake.calls.clear()
			frappe.db.set_value(SUB, {"user": user("Rahul")}, "last_pushed", day_at(10, 0), update_modified=False)
			self.notice("Rahul", day_at(10, 1 + n), dt, "K%d" % n, subject)
			self.run_at(10, 5 + n)
			(url, headers), = self.fake.calls
			shapes.append((url, headers["TTL"], headers["Content-Length"]))
			frappe.db.delete("Notification Log", {"for_user": user("Rahul")})
		self.assertEqual(len(set(shapes)), 1)

	def test_three_rows_and_two_browsers_make_one_push_per_browser(self):
		"""AC-110: at most one push per person per check, to each of their browsers."""
		self.baseline("Rahul")
		self.subscribe("Rahul", 2)
		for n in range(3):
			self.notice("Rahul", day_at(10, 1, n), name="N%d" % n)
		self.run_at(10, 5)
		self.assertEqual(sorted(u for u, _h in self.fake.calls), [address("Rahul-1"), address("Rahul-2")])

	def test_stop_all_set_in_the_middle_of_a_run_ends_it(self):
		"""AC-4 and AC-1: set after the first send, nothing more leaves and the run says why."""
		people = ("Sunil", "Ravi", "Rahul", "Deepa")
		self.baseline(*people)
		for first in people:
			self.notice(first, day_at(10, 1))

		def stop_after_first(url, headers):
			self.fake.calls.append((url, headers))
			self.cfg[web_push.STOP_ALL] = 1
			return 201

		with patch.object(web_push, "_post", stop_after_first), patch.object(web_push, "BATCH", 1):
			result = self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1)
		self.assertEqual(result["halt"], "stopped")
		self.assertEqual(len(self.rows()), 4, "AC-5: nothing is deleted by a stop")

	def test_quiet_hours_are_judged_on_the_row_and_on_the_check(self):
		"""AC-53, AC-54: 07:00:00 to 20:59:59 on both clocks, to the second."""
		cases = ((day_at(6, 59, 59), day_at(7, 0, 0), 0), (day_at(7, 0, 0), day_at(7, 0, 0), 1),
		         (day_at(20, 59, 59), day_at(20, 59, 59), 1), (day_at(20, 59, 59), day_at(21, 0, 0), 0),
		         (day_at(20, 58, 0), day_at(21, 3, 0), 0))
		for made, checked, expect in cases:
			self.fake.calls.clear()
			frappe.db.delete(SUB)
			frappe.db.delete("Notification Log", {"for_user": user("Rahul")})
			self.subscribe("Rahul")
			frappe.db.set_value(SUB, {"user": user("Rahul")}, {"last_pushed": day_at(6, 0)},
			                    update_modified=False)
			self.notice("Rahul", made)
			with patch.object(web_push, "LOOK_BACK_MINUTES", 600):
				self.run_at(checked.hour, checked.minute, checked.second)
			self.assertEqual(len(self.fake.calls), expect, (made.time(), checked.time()))

	def test_the_lifetime_is_two_hours_or_the_time_left_before_nine(self):
		"""AC-55."""
		self.assertEqual(web_push.ttl_for(day_at(10, 0)), 7200)
		self.assertEqual(web_push.ttl_for(day_at(19, 0, 0)), 7200)
		self.assertEqual(web_push.ttl_for(day_at(20, 30)), 1800)
		self.assertEqual(web_push.ttl_for(day_at(20, 59, 30)), 30)

	def test_the_results_are_handled_one_by_one(self):
		"""AC-38 to AC-45: gone is deleted, 429 ends the run, 5xx is retried once, a refusal keeps the row."""
		self.baseline("Rahul", "Ravi")
		for first in ("Rahul", "Ravi"):
			self.notice(first, day_at(10, 1))
		for status, kept, key in ((410, 0, "gone"), (404, 0, "gone"), (401, 1, "rejected"), (403, 1, "rejected"),
		                          (400, 1, "rejected")):
			frappe.db.set_value(SUB, {"user": ["is", "set"]}, "last_pushed", day_at(10, 0), update_modified=False)
			self.fake.status = status
			result = self.run_at(10, 5)
			self.assertEqual(len(self.rows("Rahul")), kept, status)
			self.assertGreaterEqual(result[key], 1, status)
			if not kept:
				self.baseline_again("Rahul", "Ravi")

	def baseline_again(self, *people):
		frappe.db.delete(SUB)
		for first in people:
			self.subscribe(first)
		frappe.db.set_value(SUB, {"user": ["is", "set"]}, {"last_pushed": day_at(10, 0)},
		                    update_modified=False)

	def test_429_ends_the_run_and_a_5xx_is_tried_twice(self):
		"""AC-40, AC-41."""
		self.baseline("Rahul", "Ravi")
		for first in ("Rahul", "Ravi"):
			self.notice(first, day_at(10, 1))
		self.fake.status = 429
		result = self.run_at(10, 5)
		self.assertEqual((len(self.fake.calls), result["halt"]), (1, "rate_limited"))
		self.fake.calls.clear()
		frappe.db.set_value(SUB, {"user": ["is", "set"]}, "last_pushed", day_at(10, 0), update_modified=False)
		self.fake.status = 503
		result = self.run_at(10, 6)
		self.assertEqual(len(self.fake.calls), 4, "two people, each tried twice")
		self.assertEqual(result["failed"], 2)

	def test_ten_attempts_and_no_success_stops_the_run_with_one_warning(self):
		"""The circuit breaker: a wrong key must not fail for 300 people every five minutes."""
		people = ("Sunil", "Ravi", "Rahul", "Deepa", "Neha", "Ritika")
		self.baseline(*people)
		for first in people:
			self.notice(first, day_at(10, 1))
			for n in range(2, 5):                                   # four browsers each: 24 owed, the limit is 10
				self.subscribe(first, n)
				frappe.db.set_value(SUB, hashlib_sha256(address("%s-%s" % (first, n))),
				                    {"last_pushed": day_at(10, 0)},
				                    update_modified=False)
		self.fake.status = 401
		result = self.run_at(10, 5)
		self.assertEqual(result["halt"], "failing")
		self.assertEqual(len(self.fake.calls), web_push.BREAKER, "it stops at the limit")
		self.assertEqual(self.logger.warning.call_count, 1)

	def test_a_row_made_under_another_key_is_never_sent_to(self):
		"""AC-39: a production row restored on dev carries another key id."""
		self.baseline("Rahul")
		frappe.db.set_value(SUB, {"user": user("Rahul")}, "key_id", "00000000", update_modified=False)
		self.notice("Rahul", day_at(10, 1))
		result = self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])
		self.assertEqual(result["skipped_key"], 1)
		self.assertEqual(len(self.rows("Rahul")), 1, "decision 6: a row under another key is skipped and kept, never deleted")

	def test_a_stopped_check_leaves_state_saved_per_chunk(self):
		"""DevOps P2 (OPS-68): a job killed after the first chunk must not push the first chunk again."""
		people = ("Sunil", "Ravi", "Rahul")
		self.baseline(*people)
		for first in people:
			self.notice(first, day_at(10, 1))
		sent = []

		def die_on_the_second_chunk(url, headers):
			if len(sent) >= 1:
				raise SystemExit("the job was killed")
			sent.append(url)
			return 201

		with patch.object(web_push, "_post", die_on_the_second_chunk), patch.object(web_push, "CHUNK", 1):
			with self.assertRaises(SystemExit):
				self.run_at(10, 5)
		frappe.db.rollback()                 # a killed process loses everything it had not committed
		self.fake.calls.clear()
		self.run_at(10, 10)
		pushed_again = [u for u, _h in self.fake.calls]
		self.assertNotIn(sent[0], pushed_again, "the first chunk was saved before the kill")
		self.assertEqual(len(pushed_again), 2, "the other two are still owed")

	def test_the_session_is_never_switched_while_state_is_saved(self):
		"""Never commit, write or log while the session is a person (SEC-19)."""
		seen = []
		real = frappe.db.set_value

		def spy(*a, **k):
			seen.append(frappe.session.user)
			return real(*a, **k)

		self.baseline("Rahul")
		with patch.object(frappe.db, "set_value", spy):
			self.notice("Rahul", day_at(10, 1))
			self.run_at(10, 5)
		self.assertTrue(seen)
		self.assertEqual(set(seen), {"Administrator"})

	def test_state_is_written_only_when_it_changed(self):
		"""OPS-70: a check that learned nothing writes nothing."""
		self.baseline("Rahul")
		writes = []
		real = frappe.db.set_value

		def spy(dt, *a, **k):
			if dt == SUB:
				writes.append(dt)
			return real(dt, *a, **k)

		with patch.object(frappe.db, "set_value", spy):
			self.run_at(10, 5)
			self.run_at(10, 10)
		self.assertEqual(writes, [])


class TestWhichRowsPush(CheckBase):
	"""US-23 and US-25: the page's own filter decides, and an office login also gets its office rows."""

	def test_a_portal_only_login_gets_nothing_for_a_row_its_bell_does_not_show(self):
		"""AC-155, AC-156: a Desk-only row (the 3 am "document expired" kind) pushes an office login only."""
		self.baseline("Rahul", "Ravi")
		for first in ("Rahul", "Ravi"):
			self.notice(first, day_at(10, 1), doctype="Employee", name="HR-EMP-X", subject="Document expired")
		self.run_at(10, 5)
		self.assertEqual([u for u, _h in self.fake.calls], [address("Ravi-1")])

	def test_a_row_the_page_hides_is_not_pushed(self):
		"""AC-33 and the filter: a ToDo row that is not a leaver outcome line is not on the page, so not pushed."""
		self.baseline("Rahul")
		self.notice("Rahul", day_at(10, 1), doctype="ToDo", name="NOT-OURS", subject="Mentioned you")
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])

	def test_the_push_and_the_page_ask_one_function_and_agree(self):
		"""AC-131: for rows of every kind, the pushable set is what `notices_feed(see_all=1)` shows unread."""
		from alvoraa_portal import notices
		kinds = [(notices.ANNOUNCEMENT, "a"), (notices.HELD, "h"), (notices.WAIVER, "w"), (notices.CHECKIN, "c"),
		         (notices.ADVANCE, "adv"), (notices.LEAVER, "l"), ("ToDo", "plain"), ("Attendance", "plain"),
		         (notices.grooming.MARK, "nope")]
		rows = []
		for n, (dt, subject) in enumerate(kinds * 2):
			rows.append(self.notice("Rahul", day_at(10, 1, n), doctype=dt, name="P%d" % n, subject=subject))
		with as_user("Rahul"):
			page = {i["name"] for i in notices.notices_feed(see_all=1)["items"] if not i["read"]}
		recent = frappe.get_all("Notification Log", filters={"for_user": user("Rahul"), "name": ["in", rows]},
		                        fields=["name", "for_user", "subject", "link", "creation", "read", "document_type",
		                                "document_name", "type", "description"])
		ours = [r for r in recent if r.document_type in notices.NOTICE_DOCTYPES]
		shown = {r.name for r in notices.bell_rows(user("Rahul"), ours, [])[0]}
		self.assertEqual(shown, page)
		self.assertTrue(page, "the test must have something to compare")

	def test_the_held_day_renewal_pushes_again_each_morning(self):
		"""AC-130: the reminder is renewed by a direct write (read 0, creation now); the check reads `creation`."""
		from alvoraa_portal import held_reminders
		self.baseline("Rahul")
		name = self.notice("Rahul", day_at(10, 1), doctype="Attendance", name=held_reminders.MARKER, subject="held")
		for minute in (5, 25):
			self.fake.calls.clear()
			frappe.db.set_value("Notification Log", name, {"read": 0, "creation": day_at(10, minute - 3)},
			                    update_modified=False)
			self.run_at(10, minute)
			self.assertEqual(len(self.fake.calls), 1, "renewed, so it pushes again")

	def test_a_row_that_is_already_read_is_not_pushed(self):
		self.baseline("Rahul")
		name = self.notice("Rahul", day_at(10, 1))
		frappe.db.set_value("Notification Log", name, "read", 1, update_modified=False)
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])


class TestWorkWaiting(CheckBase):
	"""US-24 and decision (e): one stored count per kind of work."""

	def test_a_rise_in_any_kind_pushes_even_when_the_total_does_not_move(self):
		"""The flipped AC-145: a leave request decided and a shift request arriving is a push."""
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.baseline("Ravi")
		self.counts = {"leave_approvals": 0, "shift_requests": 1}
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_fall_pushes_nothing_and_is_stored_so_the_next_rise_counts(self):
		"""AC-146."""
		self.counts = {"leave_approvals": 3, "shift_requests": 0}
		self.baseline("Ravi")
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])
		self.assertEqual(self.kept("Ravi")["counts"]["leave_approvals"], 1)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}
		self.run_at(10, 10)
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_kind_not_stored_yet_is_a_starting_point_for_that_kind_only(self):
		"""AC-151, AC-158: a part that is new to the stored JSON pushes nothing."""
		self.counts = {"leave_approvals": 1}
		self.baseline("Ravi")
		self.counts = {"leave_approvals": 1, "policies": 4}
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])
		self.counts = {"leave_approvals": 1, "policies": 5}
		self.run_at(10, 10)
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_new_browser_inherits_the_people_state_and_pushes_nothing_old(self):
		"""A second phone must not repeat what the first one already knows (the figures are per login, in the cache,
		so a new browser shares them with no copy)."""
		self.counts = {"leave_approvals": 2}
		self.baseline("Ravi")
		self.subscribe("Ravi", 2)
		second = [r for r in self.rows("Ravi") if r.endpoint == address("Ravi-2")][0]
		self.assertEqual(second.last_pushed, day_at(10, 0))
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])

	def test_one_person_whose_count_fails_does_not_stop_the_others(self):
		self.baseline("Rahul", "Ravi")
		self.notice("Rahul", day_at(10, 1))
		self.notice("Ravi", day_at(10, 1))

		def broken(person):
			if person == user("Rahul"):
				raise ValueError("a broken part")
			return {}

		with patch.object(web_push, "count_as", side_effect=broken):
			self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 2, "the stored half still reached both")


class TestCountingAsThePerson(FrappeTestCase):
	"""SEC-19. The session is switched for one call, always put back, never for Administrator."""

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def fake_parts(self, seen, fail=False):
		class Part:
			def __init__(self, key):
				self.key = key

			def count(self):
				seen.append(frappe.session.user)
				if fail:
					raise RuntimeError("a broken part")
				return 2

		return lambda: ([Part("leave_approvals"), Part("my_requests"), Part("policies")], None)

	def test_the_parts_are_counted_as_the_person_and_my_requests_is_left_out(self):
		"""AC-148, AC-149."""
		seen = []
		with patch("alvoraa_portal.inbox_api.parts", self.fake_parts(seen)):
			counts = web_push.count_as(user("Ravi"))
		self.assertEqual(counts, {"leave_approvals": 2, "policies": 2})
		self.assertEqual(set(seen), {user("Ravi")}, "counted with the person's rights, not the job's")
		self.assertEqual(frappe.session.user, "Administrator", "and put back")

	def test_the_session_is_put_back_when_a_part_fails(self):
		"""AC-150: the restore is in a `finally`. Break it and the next person is counted as this one."""
		seen = []
		with patch("alvoraa_portal.inbox_api.parts", self.fake_parts(seen, fail=True)):
			with self.assertRaises(RuntimeError):
				web_push.count_as(user("Ravi"))
		self.assertEqual(frappe.session.user, "Administrator")

	def test_administrator_and_guest_are_never_switched_to(self):
		with patch("alvoraa_portal.inbox_api.parts", side_effect=AssertionError("must not count")):
			self.assertEqual(web_push.count_as("Administrator"), {})
			self.assertEqual(web_push.count_as("Guest"), {})

	def test_nothing_is_written_while_the_session_is_a_person(self):
		"""AC-150: no write, no commit, no queue call, no log line while switched."""
		touched = []
		real = frappe.db.sql

		def watch(query, *a, **k):
			if str(query).lstrip().lower().startswith(("insert", "update", "delete", "replace")):
				touched.append(str(query)[:60])
			return real(query, *a, **k)

		with patch.object(frappe.db, "sql", watch):
			web_push.count_as(user("Ravi"))        # the real parts, as the person
		self.assertEqual(touched, [])

	def test_the_real_count_is_what_the_persons_own_bell_counts(self):
		"""The same parts, the same numbers: counted by the job, or by the person's own session."""
		from alvoraa_portal import inbox_api
		via_job = web_push.count_as(user("Ravi"))
		with as_user("Ravi"):
			built, _scope = inbox_api.parts()
			own = {p.key: p.count() for p in built if p.key != "my_requests"}
		self.assertEqual(via_job, own)
		self.assertEqual(frappe.session.user, "Administrator")
		self.assertNotIn("my_requests", via_job)


class TestTheEntryAndTheLog(Base):
	"""DevOps P3 (OPS-78) and the one log line (SEC-14)."""

	def setUp(self):
		super().setUp()
		self.log = patch.object(web_push, "_log")
		self.logger = self.log.start().return_value
		self.addCleanup(self.log.stop)

	def test_a_site_with_nobody_opted_in_writes_no_log_line_asks_the_database_nothing_and_queues_nothing(self):
		"""Fix 4: the flag is read first. With stop-all on AND nobody subscribed, still nothing is logged."""
		self.cfg[web_push.STOP_ALL] = 1
		with patch("frappe.enqueue") as enqueue:
			web_push.enqueue_check()               # cold: one look
			self.on()
			frappe.cache.delete_value("alvoraa_web_push_any")
			web_push.enqueue_check()               # a switched-on company, no rows
			statements = []
			real = frappe.db.sql
			with patch.object(frappe.db, "sql", lambda q, *a, **k: statements.append(q) or real(q, *a, **k)):
				web_push.enqueue_check()           # warm
		self.assertEqual(statements, [], "a warm flag costs no statement")
		self.assertEqual(self.logger.info.call_count + self.logger.warning.call_count, 0)
		enqueue.assert_not_called()

	def test_when_somebody_has_opted_in_stop_all_logs_one_line_and_queues_nothing(self):
		self.on()
		self.subscribe("Rahul")
		self.cfg[web_push.STOP_ALL] = 1
		with patch("frappe.enqueue") as enqueue:
			web_push.enqueue_check()
		enqueue.assert_not_called()
		self.assertEqual(self.logger.info.call_count, 1)

	def test_the_job_is_queued_once_on_the_long_queue_with_no_arguments(self):
		"""AC-116, OPS-52: one job, a fixed id, deduplicated, a timeout; nothing personal in its arguments."""
		self.on()
		self.subscribe("Rahul")
		with patch("frappe.enqueue") as enqueue:
			web_push.enqueue_check()
		enqueue.assert_called_once_with("alvoraa_portal.web_push.run_check", queue="long", timeout=300,
		                                job_id="web-push-check", deduplicate=True)

	def test_the_log_line_holds_counts_only(self):
		"""AC-49, AC-50: no address, login, text, kind or per-kind count, even when a send raises."""
		self.on()
		self.subscribe("Rahul")
		with patch.object(web_push, "count_as", return_value={"leave_approvals": 0}):
			with patch.object(web_push, "now_datetime", return_value=day_at(10, 0)):
				web_push.run_check()
		text = " ".join(str(c) for c in self.logger.info.call_args_list + self.logger.warning.call_args_list)
		self.assertTrue(text, "the check wrote its one line")
		for secret in (address("Rahul-1"), user("Rahul"), "Announcement", "leave_approvals", HOST,
		               self.cfg[web_push.PUBLIC_KEY], self.cfg[web_push.PRIVATE_KEY]):
			self.assertNotIn(secret, text)

	def test_a_check_that_looked_at_nobody_writes_no_line(self):
		self.on()
		with patch.object(web_push, "now_datetime", return_value=day_at(10, 0)):
			web_push.run_check()
		self.assertEqual(self.logger.info.call_count, 0)


class TestLeaversAndDisabledLogins(Base):
	"""US-13 (AC-97 to AC-99)."""

	def test_a_disabled_login_loses_its_rows(self):
		self.on()
		self.subscribe("Rahul")
		doc = frappe.get_doc("User", user("Rahul"))
		doc.enabled = 0
		doc.save()
		try:
			self.assertEqual(self.rows("Rahul"), [])
		finally:
			doc.enabled = 1
			doc.save()

	def test_a_leaver_loses_rows_but_a_person_with_another_active_record_keeps_them(self):
		self.on()
		self.subscribe("Rahul")
		emp = frappe.get_doc("Employee", P["Rahul"])
		other = frappe.db.get_value("Employee", {"user_id": user("Rahul"), "name": ["!=", emp.name]})
		self.assertFalse(other)
		emp.status = "Left"
		emp.relieving_date = date.today()
		emp.save()
		try:
			self.assertEqual(self.rows("Rahul"), [])
		finally:
			frappe.db.set_value("Employee", emp.name, "status", "Active")

	def test_a_failing_delete_never_stops_the_save(self):
		self.on()
		self.subscribe("Rahul")
		doc = frappe.get_doc("User", user("Rahul"))
		doc.enabled = 0
		with patch.object(web_push, "_delete_rows", side_effect=RuntimeError("down")):
			doc.save()                              # must not raise
		doc.enabled = 1
		doc.save()

	def test_a_login_disabled_by_a_direct_write_is_not_pushed_at_send_time(self):
		"""AC-98: the rows stay, and the send-time check still says no."""
		self.on()
		self.subscribe("Rahul")
		frappe.db.set_value("User", user("Rahul"), "enabled", 0)
		try:
			self.assertEqual(web_push.eligible([user("Rahul")]), {})
			self.assertEqual(len(self.rows("Rahul")), 1)
		finally:
			frappe.db.set_value("User", user("Rahul"), "enabled", 1)


class TestTheWorker(FrappeTestCase):
	"""US-4 (AC-25 to AC-30), AC-163. The text is read as served."""

	def served(self):
		from alvoraa_portal import field_app_pwa
		response = field_app_pwa.portal_service_worker()
		return response.get_data(as_text=True), response.headers

	def test_the_worker_shows_one_fixed_line_and_never_reads_the_push(self):
		"""AC-25: title W-27, line W-28 (v4), one tag, no renotify, no event data, one constant tap address."""
		body, headers = self.served()
		self.assertIn("addEventListener('push'", body)
		self.assertIn("showNotification('Alvora'", body)
		self.assertIn("body: 'You have something new'", body)
		self.assertEqual(body.count("tag: '"), 1)
		for forbidden in ("renotify", "e.data", "event.data", ".json()", ".text()", "payload"):
			self.assertNotIn(forbidden, body, forbidden)
		self.assertEqual(body.count("openWindow('/hrms-employee#notifications')"), 1)
		self.assertEqual(headers["Service-Worker-Allowed"], "/hrms-employee")
		self.assertEqual(headers["Cache-Control"], "no-cache, no-store, must-revalidate")

	def test_the_worker_still_caches_nothing_and_the_checkin_worker_has_no_push(self):
		"""AC-29 and the existing rule."""
		from alvoraa_portal import field_app_pwa
		for forbidden in ("caches", "cache.put", "respondWith", "CacheStorage"):
			self.assertNotIn(forbidden, field_app_pwa._PORTAL_SERVICE_WORKER)
		checkin = [v for k, v in vars(field_app_pwa).items() if k.endswith("SERVICE_WORKER") and k != "_PORTAL_SERVICE_WORKER"]
		for text in checkin:
			self.assertNotIn("showNotification", text)


class TestFixRound1(CheckBase):
	"""ALV-764 fix round 1: OPS-69 (stop on runaway error rows), D-10 (a kill repeats one person at most),
	D-13 (an off-list row is dropped; an empty list is not a mass delete)."""

	def test_ops69_a_broken_part_writes_a_few_error_rows_then_the_run_stops_counting(self):
		"""The count of error rows starts at zero in every run, so the next run writes the same few rows again:
		there is no memory between runs (the review asked for this to stay written down)."""
		people = ("Rahul", "Ravi", "Sunil")
		self.baseline(*people)
		with patch.object(web_push, "count_as", side_effect=RuntimeError("part broke")), \
				patch.object(web_push, "ERROR_STOP", 1), patch.object(web_push, "ERROR_LOOK", 1):
			since = frappe.utils.now()
			self.run_at(10, 5)
		rows = frappe.get_all("Error Log", filters={"creation": [">=", since]}, pluck="name")
		self.assertEqual(len(rows), 2, "two rows, then the third person is not counted (without OPS-69: three)")
		warned = [c for c in self.logger.warning.mock_calls if "stopped counting" in str(c)]
		self.assertEqual(len(warned), 1)

	def test_d10_a_kill_after_one_person_was_pushed_does_not_push_that_person_again(self):
		people = ("Rahul", "Ravi", "Sunil")
		self.baseline(*people)
		for first in people:
			self.notice(first, day_at(10, 1), name="K-" + first)
		frappe.db.commit()                                    # the notices are real work that survives the kill
		real = web_push._deliver
		state = {"n": 0}

		def die_on_second(rows, total):
			state["n"] += 1
			if state["n"] == 2:
				raise SystemExit("killed")
			return real(rows, total)

		with patch.object(web_push, "_deliver", die_on_second):
			with self.assertRaises(SystemExit):
				self.run_at(10, 5)
		frappe.db.rollback()
		first_run = [u for u, _h in self.fake.calls]
		self.fake.calls.clear()
		self.run_at(10, 6)
		self.assertEqual(len(first_run), 1)
		self.assertEqual(set(first_run) & {u for u, _h in self.fake.calls}, set(), "the one already pushed is not repeated")

	def test_d13_the_off_list_row_is_skipped_and_kept_and_the_run_goes_on(self):
		"""Decision 6 (D-15): a host not on the list is skipped and counted, never deleted."""
		self.baseline("Rahul", "Ravi")
		frappe.db.set_value(SUB, {"user": user("Rahul")}, "endpoint", "https://gone.example.org/x", update_modified=False)
		for first in ("Rahul", "Ravi"):
			self.notice(first, day_at(10, 1), name="H-" + first)
		result = self.run_at(10, 5)
		self.assertEqual(len(self.rows("Rahul")), 1, "kept")
		self.assertEqual((len(self.fake.calls), result["skipped_host"], result["gone"]), (1, 1, 0))

	def test_d13_an_empty_host_list_deletes_nothing_and_stops_the_run(self):
		self.baseline("Rahul")
		self.notice("Rahul", day_at(10, 1))
		with with_config(dict(self.cfg, **{web_push.HOSTS: []})):
			result = self.run_at(10, 5)
		self.assertEqual((result["halt"], len(self.rows("Rahul")), self.fake.calls), ("stopped", 1, []))

	def test_a_failing_count_leaves_no_login_in_the_error_log(self):
		"""SEC-14: the default Error Log row holds every local variable, and the counting step's is the login."""
		self.baseline("Rahul")
		since = frappe.utils.now()
		with patch.object(web_push, "count_as", side_effect=RuntimeError("part broke")):
			self.run_at(10, 5)
		rows = frappe.get_all("Error Log", filters={"creation": [">=", since]}, fields=["method", "error"])
		self.assertTrue(rows)
		self.assertNotIn(user("Rahul"), " ".join("%s %s" % (r.method, r.error) for r in rows))

	def test_not_now_is_kept_on_the_server_for_that_login_only(self):
		"""D-4: the page no longer writes "Not now" to the browser; the server keeps it, per login."""
		self.on()
		with as_user("Rahul"):
			self.assertFalse(web_push.state()["quiet"])
			self.assertTrue(web_push.state(quiet=1)["quiet"])
			self.assertTrue(web_push.state()["quiet"], "it stays")
		with as_user("Ravi"):
			self.assertFalse(web_push.state()["quiet"], "another login is not affected")
		with as_user("Rahul"):
			self.assertFalse(web_push.state(quiet=0)["quiet"], "turning it on again clears it")


class TestFixRound2(CheckBase):
	"""ALV-764 fix round 2 (after the architect, security and DevOps reviews). One test group per finding; each was
	seen to fail with its fix taken out."""

	def _news(self, people, name="R2-"):
		for first in people:
			self.notice(first, day_at(10, 1), name=name + first)

	# ── M2 / D-14: one person's bad data does not stop the others; a stopped run resumes where it stopped ──

	def test_m2_one_person_whose_data_throws_is_skipped_and_the_error_row_names_no_one(self):
		people = ("Rahul", "Ravi", "Sunil")
		self.baseline(*people)
		self._news(people)
		real = web_push._decide

		def picky(person, *a, **k):
			if person == user("Ravi"):
				raise ValueError("odd data for %s %s" % (person, address("Ravi-1")))
			return real(person, *a, **k)

		since = frappe.utils.now()
		with patch.object(web_push, "_decide", picky):
			self.run_at(10, 5)
		pushed = {frappe.db.get_value(SUB, web_push._name(u), "user") for u, _h in self.fake.calls}
		self.assertEqual(pushed, {user("Rahul"), user("Sunil")}, "Sunil, sorted after Ravi, is still pushed")
		rows = frappe.get_all("Error Log", filters={"creation": [">=", since], "method": "web_push: one person skipped"},
		                      fields=["error", "metadata"])
		self.assertEqual(len(rows), 1)
		text = "%s %s" % (rows[0].error, rows[0].metadata)
		self.assertIn("ValueError", text)
		for secret in (user("Ravi"), address("Ravi-1"), "odd data"):
			self.assertNotIn(secret, text)

	def test_n1_slow_sends_stop_the_run_before_the_next_push_not_fifty_sends_later(self):
		"""The clock is read before every push, with no query. Each send here "takes" 130 seconds, so after two the
		240 second stop is passed: the third person is not pushed, the place is saved, and the next run starts
		there. (The stop used to be looked at only every 50 sends, and the job is killed at 300 seconds.)"""
		people = ("Rahul", "Ravi", "Sunil")
		self.baseline(*people)
		self._news(people)
		clock = {"t": 1000.0}
		real = web_push._deliver

		def slow(rows, total):
			clock["t"] += 130
			return real(rows, total)

		with patch.object(web_push.time, "monotonic", lambda: clock["t"]), patch.object(web_push, "_deliver", slow):
			first = self.run_at(10, 5)
		self.assertEqual((first["halt"], first["pushed"]), ("out_of_time", 2))
		self.assertEqual(frappe.cache.get_value(web_push.RESUME), user("Sunil"), "the place is the third person")
		self.fake.calls.clear()
		self.run_at(10, 6)
		self.assertEqual([u for u, _h in self.fake.calls], [address("Sunil-1")], "the next run reaches the one who was not pushed")

	def test_m2_a_run_that_stops_early_is_picked_up_by_the_next_run_where_it_stopped(self):
		people = ("Rahul", "Ravi", "Sunil")
		self.baseline(*people)
		self._news(people)
		real_halted = web_push._halted
		looks = {"n": 0}

		def halted(started, total):
			looks["n"] += 1
			if looks["n"] >= 3:                      # the third look comes just before the second person's push
				total["halt"] = "out_of_time"
				return True
			return real_halted(started, total)

		with patch.object(web_push, "BATCH", 1), patch.object(web_push, "_halted", halted):
			first = self.run_at(10, 5)
		self.assertEqual(first["halt"], "out_of_time")
		self.assertEqual(first["pushed"], 1, "only the first person was reached")
		order = []
		real = web_push._decide

		def spy(person, *a, **k):
			order.append(person)
			return real(person, *a, **k)

		with patch.object(web_push, "_decide", spy):
			self.run_at(10, 6)
		self.assertEqual(order[0], user("Ravi"), "the next run starts at the person the last run did not reach")
		self.assertEqual(set(order), {user("Ravi"), user("Sunil"), user("Rahul")}, "and still covers everybody")
		self.assertIsNone(frappe.cache.get_value(web_push.RESUME), "a run that finishes clears the place")

	# ── m1: a stop right after a send still saves that person ──

	def test_m1_a_stop_between_two_browsers_of_one_person_does_not_push_the_person_again(self):
		self.baseline("Rahul")
		self.subscribe("Rahul", 2)                   # a second browser starts from the first one's state
		self.notice("Rahul", day_at(10, 1))
		answers = iter([201, 429])

		def two_answers(url, headers):
			self.fake.calls.append((url, dict(headers)))
			return next(answers, 201)

		with patch.object(web_push, "_post", two_answers):
			result = self.run_at(10, 5)
		self.assertEqual((result["halt"], len(self.fake.calls)), ("rate_limited", 2))
		self.assertEqual({r.last_pushed for r in self.rows("Rahul")}, {day_at(10, 1)}, "the person is saved as pushed")
		self.fake.calls.clear()
		self.run_at(10, 10)
		self.assertEqual(self.fake.calls, [], "the next check does not push the same news again")

	def test_m1_a_stop_before_anything_reached_the_person_keeps_their_news_for_the_next_check(self):
		self.baseline("Rahul")
		self.notice("Rahul", day_at(10, 1))
		self.fake.status = 429
		self.run_at(10, 5)
		self.fake.status = 201
		self.run_at(10, 10)
		self.assertEqual(len(self.fake.calls), 2, "the 429 run tried once; the next run delivers it")

	# ── m2: quiet hours at each send ──

	def test_m2_the_ttl_is_read_at_each_send_and_a_send_after_nine_pm_never_leaves(self):
		self.baseline("Rahul")
		self.subscribe("Rahul", 2)
		self.notice("Rahul", day_at(20, 58))
		now = {"t": day_at(20, 59, 30)}
		sent = self.fake

		def slow(url, headers):
			sent.calls.append((url, dict(headers)))
			now["t"] = day_at(21, 1, 30)             # the push service took two minutes
			return 201

		with patch.object(web_push, "now_datetime", lambda: now["t"]), patch.object(web_push, "_post", slow):
			result = web_push.run_check()
		self.assertEqual(len(sent.calls), 1, "the second browser is not sent to after 21:00")
		self.assertEqual(sent.calls[0][1]["TTL"], "30")
		self.assertEqual(result["halt"], "night")

	# ── m3 / D-15 (part): a host list that is not a list is "not set up" ──

	def test_m3_a_host_list_typed_as_a_plain_string_refuses_everything_and_deletes_nothing(self):
		self.baseline("Rahul")
		self.notice("Rahul", day_at(10, 1))
		self.cfg[web_push.HOSTS] = HOST                      # what `bench set-config web_push_hosts <host>` stores
		self.assertFalse(web_push.address_ok(address("Rahul-1")))
		result = self.run_at(10, 5)
		self.assertEqual((result["halt"], len(self.rows("Rahul")), self.fake.calls), ("stopped", 1, []))

	def test_m3_a_misspelt_list_an_empty_name_and_a_dropped_host_send_nothing_and_delete_nothing(self):
		"""Decision 6 (D-15): a mistake in the host list must not wipe subscriptions."""
		for hosts in (["push.misspelt.test"], [""], ["other.example.test"]):
			self.baseline("Rahul")
			self.notice("Rahul", day_at(10, 1))
			self.cfg[web_push.HOSTS] = hosts
			result = self.run_at(10, 5)
			self.assertEqual((len(self.rows("Rahul")), self.fake.calls, result["skipped_host"], result["gone"]),
			                 (1, [], 1, 0), hosts)
			self.cfg[web_push.HOSTS] = [HOST]
			frappe.db.delete(SUB)
			frappe.db.delete("Notification Log", {"for_user": user("Rahul")})

	# ── security m1: a server error in an endpoint leaves no push address in the Error Log ──

	def test_sec_m1_a_server_error_in_the_endpoints_keeps_no_error_row_and_one_log_line_with_the_error_type_only(self):
		"""F1 (23 Dec): not even a deferred Error Log row, because it would keep the login (owner, metadata) and the
		form data. One file-log line with the error type, nothing else."""
		self.on()
		self.subscribe("Rahul")
		addr = address("Rahul-1")
		old_request = getattr(frappe.local, "request", None)
		frappe.cache.delete_keys("rl:None")          # with a request set the limiter counts; earlier runs must not use the allowance
		self.addCleanup(frappe.cache.delete_keys, "rl:None")
		from frappe import deferred_insert
		deferred_insert.save_to_db()                  # anything queued by an earlier test goes first
		for name, call in (("state", lambda: web_push.state(endpoint=addr, quiet=1)),
		                   ("subscribe", lambda: web_push.subscribe(addr)),
		                   ("unsubscribe", lambda: web_push.unsubscribe(endpoint=addr))):
			since = frappe.utils.now()
			frappe.local.request = frappe._dict(method="POST", path="/api/method/alvoraa_portal.web_push." + name, referrer="")
			self.logger.reset_mock()
			try:
				with as_user("Rahul"), patch.object(web_push, "_name", side_effect=RuntimeError("db said no: " + addr)):
					frappe.form_dict["endpoint"] = addr        # what Frappe keeps from the request (set_user wipes it, so set it here)
					frappe.form_dict["quiet"] = 1
					with self.assertRaises(frappe.PermissionError, msg=name):
						call()
			finally:
				frappe.local.request = old_request
				frappe.form_dict.pop("endpoint", None)
				frappe.form_dict.pop("quiet", None)
			self.assertEqual(frappe.get_all("Error Log", filters={"creation": [">=", since]}, pluck="name"), [], name)
			deferred_insert.save_to_db()
			self.assertEqual(frappe.get_all("Error Log", filters={"creation": [">=", since]}, pluck="name"), [],
			                 name + ": nothing was queued for later either")
			(call_args,) = self.logger.error.call_args_list
			line = call_args[0][0] % call_args[0][1:]
			self.assertEqual(line, "web_push: an endpoint failed: RuntimeError", name)
			for text in (addr, user("Rahul"), "db said no", "Rahul"):
				self.assertNotIn(text, line, name)

	def test_sec_m1_frappes_own_refusals_still_pass_through_unchanged(self):
		since = frappe.utils.now()
		with as_user("Rahul"), self.assertRaises(frappe.PermissionError):
			web_push.subscribe("http://%s/x" % HOST)          # refused: not https; no Error Log row for it
		self.assertEqual(frappe.db.count("Error Log", {"method": "web_push: an endpoint failed", "creation": [">=", since]}), 0)

	# ── security m2: a bad port is "no", never an error ──

	def test_sec_m2_a_bad_port_is_refused_and_one_such_row_in_the_table_cannot_stop_a_check(self):
		for bad in ("https://%s:99999/x" % HOST, "https://%s:abc/x" % HOST, "https://%s:0/x" % HOST):
			self.assertFalse(web_push.address_ok(bad), bad)
		self.assertTrue(web_push.address_ok(address("fine")))
		people = ("Rahul", "Ravi")
		self.baseline(*people)
		frappe.db.set_value(SUB, {"user": user("Rahul")}, "endpoint", "https://%s:99999/x" % HOST, update_modified=False)
		self._news(people)
		result = self.run_at(10, 5)
		pushed = {frappe.db.get_value(SUB, web_push._name(u), "user") for u, _h in self.fake.calls}
		self.assertEqual(pushed, {user("Ravi")}, "Ravi is still pushed")
		self.assertEqual((len(self.rows("Rahul")), result["skipped_host"]), (1, 1),
		                 "the unreadable row is skipped and counted, not deleted (decision 6: nothing is deleted for its address)")

	# ── security m5 (PRIV-7): people who stopped qualifying lose their rows; a switch merely off keeps them ──

	def test_sec_m5_rows_of_people_who_no_longer_qualify_are_deleted_and_a_switched_off_company_keeps_its_rows(self):
		people = ("Rahul", "Ravi", "Sunil", "Deepa", "Neha")
		self.baseline(*people)
		frappe.db.set_value("User", user("Rahul"), "enabled", 0)               # login off by a direct write
		frappe.db.set_value("Employee", P["Ravi"], "status", "Left")           # left by a direct write
		old_login = frappe.db.get_value("Employee", P["Sunil"], "user_id")
		frappe.db.set_value("Employee", P["Sunil"], "user_id", None)           # record moved to no login
		old_company = frappe.db.get_value("Employee", P["Deepa"], "company")
		frappe.db.set_value("Employee", P["Deepa"], "company", OFF)            # her company's switch is off
		try:
			self.run_at(10, 5)
			kept = {r.user for r in self.rows()}
		finally:
			frappe.db.set_value("Employee", P["Sunil"], "user_id", old_login)
			frappe.db.set_value("Employee", P["Deepa"], "company", old_company)
		self.assertEqual(kept, {user("Deepa"), user("Neha")},
		                 "disabled, left and unlinked are gone for good; switched-off Deepa and normal Neha stay")
		self.assertFalse(frappe.db.exists("Deleted Document", {"deleted_doctype": SUB}), "a hard delete, no copy")

	# ── security m6: "Not now" is cleared when the person leaves ──

	def test_sec_m6_a_disabled_login_loses_its_not_now(self):
		"""A real save of a User. (The Employee-left half was dropped from here: ERPNext switches a leaver's login off
		in the same save, so the User hook cleared it and the Employee hook was never seen to matter. Each hook is
		called on its own in `test_web_push_201_qa_r3.QaEachLeaverHookOnItsOwn`.)"""
		self.on()
		self.subscribe("Ravi")
		with as_user("Ravi"):
			web_push.state(quiet=1)
		self.assertTrue(frappe.defaults.get_user_default(web_push.QUIET, user("Ravi")))
		doc = frappe.get_doc("User", user("Ravi"))
		doc.enabled = 0
		doc.save()
		try:
			self.assertFalse(frappe.defaults.get_user_default(web_push.QUIET, user("Ravi")))
		finally:
			doc.enabled = 1
			doc.save()

	def test_n3_the_not_now_is_cleared_only_when_there_is_one(self):
		"""Clearing a default empties the person's defaults cache; the hooks run on every save of a disabled login or
		a person who is not Active, so they must leave the cache alone when there is nothing to clear."""
		login = "nobody.n3@g066.test"        # no User and no Employee behind it: only the two hooks are looked at
		off = frappe._dict(name=login, enabled=0)
		gone = frappe._dict(name="no-such-employee", user_id=login, status="Left")
		for hook, doc in ((web_push.drop_for_disabled_user, off), (web_push.drop_for_leaver, gone)):
			with patch.object(frappe.defaults, "clear_user_default") as clear:
				hook(doc)
				clear.assert_not_called()
			frappe.defaults.set_user_default(web_push.QUIET, "1", login)
			with patch.object(frappe.defaults, "clear_user_default") as clear:
				hook(doc)
				clear.assert_called_once_with(web_push.QUIET, login)
			frappe.defaults.clear_user_default(web_push.QUIET, login)

	# ── D-16: the stop counts only this check's own rows ──

	def test_d16_error_rows_made_by_other_jobs_do_not_switch_off_work_counting(self):
		people = ("Rahul", "Ravi", "Sunil")
		self.baseline(*people)

		def fails(person):
			for n in range(5):
				frappe.log_error(title="some other job failed", message="other %d" % n)
			raise RuntimeError("part broke")

		since = frappe.utils.now()
		with patch.object(web_push, "count_as", side_effect=fails), \
				patch.object(web_push, "ERROR_STOP", 3), patch.object(web_push, "ERROR_LOOK", 2):
			self.run_at(10, 5)
		ours = frappe.db.count("Error Log", {"creation": [">=", since], "method": "web_push: counting waiting work failed"})
		self.assertEqual(ours, 3, "all three people were still counted (3 of ours is not above the stop's 3)")

	def test_d16_the_titles_the_stop_counts_are_the_ones_the_code_really_writes(self):
		from alvoraa_portal import inbox_api
		mine, theirs = open(web_push.__file__).read(), open(inbox_api.__file__).read()
		for title in web_push.ERROR_TITLES:
			quoted = '"%s"' % title
			# in web_push.py the list itself holds the title once, so a real use is a second one
			self.assertTrue(mine.count(quoted) >= 2 or quoted in theirs, title)
