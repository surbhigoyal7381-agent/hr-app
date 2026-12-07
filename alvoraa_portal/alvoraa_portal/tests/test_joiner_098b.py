"""Slice 098, wave B: what Send checks, the hard stop, and the words.

The oracles are the shared fixture (`joiner_098b_format_fixture.json`, which the
page test reads too), the stored row, and real HTTP for the one thing a
whitelisted function can do that a direct call cannot: drop an argument it does
not know.
"""

import inspect
import json
import os
import re
from unittest import mock

import frappe

from alvoraa_portal import joiner_invite, joiner_public
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	COLUMN_FOR_TICK,
)
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.test_joiner_079 import _Base as Base079

HERE = os.path.dirname(__file__)
APP = os.path.dirname(HERE)
PAGE = os.path.join(APP, "www", "joining.html")
DOCTYPE = "Alvoraa Joiner Submission"
CMD = "/api/method/alvoraa_portal.joiner_public."


def fixture():
	with open(os.path.join(HERE, "joiner_098b_format_fixture.json")) as f:
		return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def page_source():
	with open(PAGE) as f:
		return f.read()


class TestWhatSendChecks(Base079):
	def test_the_server_agrees_with_every_row_of_the_shared_fixture(self):
		"""AC-62, AC-63, AC-72. One assertion per value, so a failure names it."""
		for tick, rows in fixture().items():
			for value in rows["accepted"]:
				self.assertTrue(joiner_public._looks_right(tick, value), (tick, value))
			for value in rows["refused"]:
				self.assertFalse(joiner_public._looks_right(tick, value), (tick, value))

	def _joiner_with(self, asked, required=""):
		frappe.db.set_default("alvoraa_joiner_fields", asked)
		frappe.db.set_default("alvoraa_joiner_required_fields", required)
		frappe.db.commit()
		doc, _out = self._sign_in()
		self._as_the_joiner(doc)
		return doc

	def test_a_draft_stores_a_wrong_value_and_send_refuses_it_by_label(self):
		"""AC-63, AC-64, SEC-9, SEC-11. The marker is in no sentence."""
		doc = self._joiner_with("cell_number")
		joiner_public.save_draft(values=frappe.as_json({"cell_number": "98100"}))
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, doc.name, "mobile"), "98100")
		self._as_the_joiner(doc)
		with self.assertRaises(frappe.ValidationError) as ctx:
			joiner_public.submit_invite(values=frappe.as_json({"cell_number": "98100"}))
		said = str(ctx.exception)
		self.assertIn("Your mobile number", said)
		self.assertNotIn("98100", said)
		self.assertNotIn("cell_number", said)
		frappe.set_user("Administrator")
		row = frappe.get_doc(DOCTYPE, doc.name)
		self.assertEqual((row.status, bool(row.submitted_at)), ("Invited", False))

	def test_one_refusal_carries_both_lists(self):
		"""AC-67."""
		self._joiner_with("cell_number,personal_email", required="cell_number")
		with self.assertRaises(frappe.ValidationError) as ctx:
			joiner_public.submit_invite(values=frappe.as_json(
				{"cell_number": "", "personal_email": "ravi@"}))
		said = str(ctx.exception)
		self.assertIn("These still need an answer: Your mobile number.", said)
		self.assertIn("These do not look right: Your email.", said)

	def test_an_empty_required_field_is_missing_not_wrong(self):
		"""AC-68, and a value for a field nobody asked for is never named."""
		self._joiner_with("cell_number", required="cell_number")
		with self.assertRaises(frappe.ValidationError) as ctx:
			joiner_public.submit_invite(values=frappe.as_json(
				{"cell_number": "   ", "personal_email": "not an email"}))
		said = str(ctx.exception)
		self.assertIn("These still need an answer", said)
		self.assertNotIn("do not look right", said)
		self.assertNotIn("Your email", said)

	def test_a_good_form_is_sent(self):
		"""AC-62: the other side of the refusals above."""
		doc = self._joiner_with("cell_number,personal_email,current_address")
		joiner_public.submit_invite(values=frappe.as_json({
			"cell_number": "+91 98100 00000", "personal_email": "ravi@x.com",
			"current_address": "Delhi"}))
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, doc.name, "status"), "Submitted")

	def test_the_four_data_fields_carry_no_options(self):
		"""AC-65. `options` would run inside the draft save and refuse a draft."""
		path = os.path.join(APP, "alvoraa_portal", "doctype", "alvoraa_joiner_submission",
		                    "alvoraa_joiner_submission.json")
		with open(path) as f:
			fields = {x["fieldname"]: x for x in json.load(f)["fields"]}
		for name in ("mobile", "personal_email", "emergency_phone", "second_emergency_phone"):
			self.assertFalse(fields[name].get("options"), name)

	def test_the_allow_list_is_the_nine_ticks_and_the_name(self):
		"""AC-71, PRIV-1: nothing new is collected."""
		self.assertEqual(set(COLUMN_FOR_TICK), {
			"cell_number", "personal_email", "current_address", "person_to_be_contacted",
			"relation", "emergency_phone_number", "alvoraa_second_person_to_be_contacted",
			"alvoraa_second_relation", "alvoraa_second_emergency_phone_number"})

	def test_the_page_and_the_server_use_the_same_words_for_each_field(self):
		"""AC-70."""
		page = page_source()
		for tick, label in joiner_public._LABELS.items():
			self.assertRegex(page, re.escape(tick) + r": \[\{\{ _\(\"" + re.escape(label) + r"\"\)", tick)


class TestTheHardStop(Base079):
	def _http(self, user, method, **data):
		from frappe.tests.test_api import make_request
		from frappe.utils import get_test_client

		frappe.set_user("Administrator")
		doc = frappe.get_doc("User", user)
		secret = frappe.generate_hash(length=15)
		doc.api_key = doc.api_key or frappe.generate_hash(length=15)
		doc.api_secret = secret
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		return make_request(
			target=get_test_client().post, args=(CMD + method,),
			kwargs={"headers": {"Authorization": f"token {doc.api_key}:{secret}"}, "data": data},
			site=frappe.local.site)

	def test_an_old_pages_bringing_is_refused_cleanly_and_never_stored(self):
		"""AC-81, AC-84, SEC-6. **Real HTTP**: a direct call cannot show that a
		whitelisted function drops an argument it does not declare."""
		fx.a_document_type(required=True)
		doc, _out = self._sign_in()
		response = self._http(doc.user, "submit_invite",
		                      values=frappe.as_json({}), bringing=frappe.as_json([fx.DOC_NAME]))
		self.assertEqual(response.status_code, 417, response.get_data(as_text=True)[:300])
		body = response.get_data(as_text=True)
		self.assertIn(fx.DOC_NAME, body)
		self.assertNotIn("TypeError", body)
		row = frappe.get_doc(DOCTYPE, doc.name)
		self.assertEqual((row.status, bool(row.submitted_at)), ("Invited", False))
		self.assertFalse(row.bring_on_day_one)

	def test_bringing_on_an_optional_document_changes_nothing(self):
		"""AC-84, the second half."""
		fx.a_document_type(required=False)
		doc, _out = self._sign_in()
		frappe.db.set_value(DOCTYPE, doc.name, "bring_on_day_one", "kept as it was")
		frappe.db.commit()
		frappe.db.set_default("alvoraa_joiner_fields", "cell_number")
		frappe.db.commit()
		response = self._http(doc.user, "submit_invite",
		                      values=frappe.as_json({"cell_number": "+91 98100 00000"}),
		                      bringing=frappe.as_json([fx.DOC_NAME]))
		self.assertEqual(response.status_code, 200, response.get_data(as_text=True)[:300])
		self.assertEqual(frappe.db.get_value(DOCTYPE, doc.name, "bring_on_day_one"),
		                 "kept as it was")

	def test_submit_invite_has_no_bringing_parameter(self):
		"""AC-84."""
		self.assertEqual(list(inspect.signature(joiner_public.submit_invite).parameters),
		                 ["values"])

	def test_a_required_document_with_no_file_refuses_and_with_a_file_sends(self):
		"""AC-81, AC-82."""
		fx.a_document_type(required=True)
		frappe.db.set_default("alvoraa_joiner_fields", "cell_number")
		frappe.db.commit()
		doc, _out = self._sign_in()
		self._as_the_joiner(doc)
		with self.assertRaises(frappe.ValidationError) as ctx:
			joiner_public.submit_invite(values=frappe.as_json({"cell_number": "+91 98100 00000"}))
		self.assertIn(fx.DOC_NAME, str(ctx.exception))
		frappe.set_user("Administrator")
		fx.attach_a_file(doc.name)
		self._as_the_joiner(doc)
		joiner_public.submit_invite(values=frappe.as_json({"cell_number": "+91 98100 00000"}))
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, doc.name, "status"), "Submitted")

	def test_an_old_promise_on_a_row_counts_for_nothing(self):
		"""AC-83. The fixture row exists, or the control is never exercised."""
		fx.a_document_type(required=True)
		doc, _out = self._sign_in()
		frappe.db.set_value(DOCTYPE, doc.name, "bring_on_day_one", fx.DOC_NAME)
		frappe.db.commit()
		self._as_the_joiner(doc)
		self.assertEqual(joiner_public.open_invite()["documents_done"], 0)
		# The document itself is named as missing. Without this the test passed
		# even when the promise counted, because an empty form is refused anyway.
		self.assertIn(fx.DOC_NAME,
		              joiner_public.what_is_still_needed(frappe.get_doc(DOCTYPE, doc.name)))
		with self.assertRaises(frappe.ValidationError):
			joiner_public.submit_invite(values=frappe.as_json({}))
		frappe.set_user("Administrator")

	def test_the_eight_places(self):
		"""AC-86, one assertion per place that can be asserted."""
		page = page_source()
		for gone in ("data-bring", "BRING", "bringing", "summary_bring", "still_works",
		             "I will bring it on my first day", 'id="j4"', 'id="j2-bring"'):
			self.assertNotIn(gone, page, gone)
		self.assertNotIn("bringing", inspect.getsource(joiner_public.submit_invite).split('"""')[2])
		self.assertIn("bring_on_day_one", open(os.path.join(
			APP, "alvoraa_portal", "doctype", "alvoraa_joiner_submission",
			"alvoraa_joiner_submission.json")).read())
		self.assertIn("bringing_on_the_first_day", inspect.getsource(joiner_invite))
		self.assertIn("bring_on_day_one", open(os.path.join(
			APP, "alvoraa_portal", "doctype", "alvoraa_joiner_submission",
			"alvoraa_joiner_submission.py")).read())

	def test_the_old_words_do_not_come_back(self):
		"""AC-87 and the grep guard DevOps asked for."""
		banned = ("I will bring it on my first day", "Must answer for",
		          "Bring the rest on your first day", "must answer for",
		          "must be answered for")
		for rel in (("www", "joining.html"), ("joiner_public.py",),
		            ("public", "js", "ess", "portal.js"),
		            ("..", "..", "hrms", "hrms", "alvoraa_org_structure", "settings.py")):
			with open(os.path.join(APP, *rel)) as f:
				text = f.read()
			for word in banned:
				self.assertNotIn(word, text, f"{word!r} is back in {rel[-1]}")

	def test_help_line_in_four_cases(self):
		"""AC-90."""
		cases = [
			({"phone": "011 111", "email": "hr@x.com"}, "Ring 011 111 or write to hr@x.com."),
			({"phone": "011 111"}, "Ring 011 111."),
			({"email": "hr@x.com"}, "Write to hr@x.com."),
			({}, "Ask the person who sent you the message."),
		]
		for contact, tail in cases:
			with mock.patch.object(joiner_invite, "hr_contact", return_value=contact):
				self.assertEqual(joiner_public.help_line(),
				                 "Cannot find it, or cannot upload it? " + tail)

	def test_the_upload_refusals_end_with_the_help_line_and_never_say_bring(self):
		"""AC-87."""
		with mock.patch.object(joiner_invite, "hr_contact", return_value={"phone": "011 111"}):
			for refuse in (joiner_public._bad_type, joiner_public._too_big):
				with self.assertRaises(frappe.ValidationError) as ctx:
					refuse()
				said = str(ctx.exception)
				self.assertTrue(said.endswith("Ring 011 111."), said)
				self.assertNotIn("first day", said)
				self.assertNotIn("bring", said.lower())

	def test_the_page_is_inside_the_48kb_gate(self):
		"""OPS-26, OPS-44 (the same number is asserted in the page test too)."""
		self.assertLessEqual(os.path.getsize(PAGE), 48 * 1024)
