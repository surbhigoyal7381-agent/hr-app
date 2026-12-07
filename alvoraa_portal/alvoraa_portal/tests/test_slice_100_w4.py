"""Slice 100, D27 (W4): the joining-form retention sentence.

The sentence is derived from counsel's written answer 3 and was approved by the owner as
wording; counsel did not approve the wording (the owner chose not to send the letter).
All three numbers must come from the employer's settings. Rendered through the real
template and the real `open_invite` reply, with numbers a tenant would change, so a
hardcoded figure cannot hide behind the defaults. Synthetic data only.
"""
import json
import os
import re

import frappe

from alvoraa_portal import joiner_public
from alvoraa_portal.tests.test_joiner_079 import _Base

PAGE = os.path.join(os.path.dirname(__file__), "..", "www", "joining.html")
YEARS, NOT_HIRED, DOC_DAYS = "alvoraa_employee_document_years", "alvoraa_joiner_not_hired_days", "alvoraa_joiner_document_days"
SENTENCE = ("If you join, your details become your staff record, and a copy of each identity photograph "
            "is kept with it until {2} years after you leave. If you do not join, your employer keeps your "
            "details for {0} days and then deletes them. Either way, the photographs you upload on this "
            "form are deleted after {1} days.")


def _fill(text, args):
	"""The page's own `fill`: split on {i}, join the value."""
	for i, a in enumerate(args):
		text = str(text).replace("{%d}" % i, str(a))
	return text


class TestW4TheJoiningSentence(_Base):
	def setUp(self):
		super().setUp()
		self._were = {k: frappe.db.get_default(k) for k in (YEARS, NOT_HIRED, DOC_DAYS)}
		self.addCleanup(self._put_back)

	def _put_back(self):
		frappe.set_user("Administrator")
		for k, v in self._were.items():
			frappe.db.set_default(k, v or "")
		frappe.db.commit()

	def _page_sentence(self):
		src = open(PAGE, encoding="utf-8").read()
		rendered = frappe.render_template(src, {})
		m = re.search(r"\bkeeps:\s*(\".*?\"),\n", rendered)
		self.assertTrue(m, "the rendered page carries the keeps sentence")
		return json.loads(m.group(1)), src

	def _numbers_a_joiner_is_sent(self, doc):
		self._as_the_joiner(doc)
		try:
			page = joiner_public.open_invite()
		finally:
			frappe.set_user("Administrator")
		return [page["not_hired_days"], page["document_days"], page["employee_document_years"]]

	def test_slice100_w4_the_page_says_the_approved_sentence_and_all_three_numbers_follow_the_settings(self):
		text, src = self._page_sentence()
		self.assertEqual(text, SENTENCE, "the approved wording, word for word, with {2} for the years")
		self.assertIn("fill(S.keeps, [D.not_hired_days, D.document_days, D.employee_document_years])", src,
		              "the page fills all three placeholders from what the server sent")
		self.assertNotRegex(text, r"\b(five|5|45)\b", "no retention figure is typed into the sentence")
		doc, _out = self._sign_in()
		for years, not_hired, docs in (("5", "180", "30"), ("7", "90", "20"), ("8", "60", "10")):
			frappe.db.set_default(YEARS, years)
			frappe.db.set_default(NOT_HIRED, not_hired)
			frappe.db.set_default(DOC_DAYS, docs)
			frappe.db.commit()
			sent = self._numbers_a_joiner_is_sent(doc)
			self.assertEqual(sent, [int(not_hired), int(docs), int(years)], "the server sends the tenant's own numbers")
			shown = _fill(text, sent)
			self.assertIn(f"until {years} years after you leave", shown)
			self.assertIn(f"keeps your details for {not_hired} days", shown)
			self.assertIn(f"deleted after {docs} days", shown)
			self.assertNotIn("{", shown, "no placeholder is left unfilled")

	def test_slice100_w4_the_old_sentence_that_read_as_a_non_joiner_rule_is_gone(self):
		_text, src = self._page_sentence()
		self.assertNotIn("A photograph of an identity card is deleted sooner", src)
		self.assertNotIn("HR keeps a copy on your staff record", src)
