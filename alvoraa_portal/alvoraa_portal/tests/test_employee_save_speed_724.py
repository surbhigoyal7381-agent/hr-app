"""ALV-724: nothing empties the cache while an Employee save is running.

ALV-782 then removed the whole-site clear altogether; what is forgotten instead is tested
in `test_employee_cache_782.py`.

The override lives in `alvoraa_portal/overrides/employee.py` and the measurements are in
`docs/slices/ALV-724-employee-save-speed/00-impact-analysis.md`.

The pin test here is the mitigation for the one thing this change makes worse: seven
lines of `Employee.on_update` are copied from ERPNext, and a copy can drift. It pins the
METHOD, not the file: `employee.py` is around 700 lines and changes for reasons that have
nothing to do with us, so a file hash (the mechanism
`scripts/check_email_template_overrides.py --check-upstream-shape` uses for whole-file
copies) would cry wolf on every ERPNext upgrade and teach us to ignore it.
"""

import inspect
import re
from unittest import mock

import frappe
from erpnext.setup.doctype.employee.employee import Employee

from alvoraa_portal.overrides import employee as ov
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import Wave4Base

# `Employee.on_update` as it stood in ERPNext when the override was written, 19 Dec 2026.
# Whitespace is normalised before comparing; nothing else is.
UPSTREAM_ON_UPDATE = """
def on_update(self):
	self.update_nsm_model()
	frappe.clear_cache()
	if self.user_id:
		self.update_user()
		self.update_user_permissions()
		self.update_user_status()
	self.reset_employee_emails_cache()
"""


def _normalised(source: str) -> str:
	return re.sub(r"\s+", " ", source).strip()


def _code_only(source: str) -> str:
	"""The code, without comment lines - a comment that quotes a call is not a call."""
	lines = [ln for ln in source.splitlines() if not ln.strip().startswith("#")]
	return _normalised("\n".join(lines))


class TestTheCopyIsStillTrue724(Wave4Base):
	def test_the_upstream_method_still_has_the_shape_we_copied(self):
		"""If this fails, ERPNext changed `Employee.on_update`. Read the new upstream
		method, decide whether our copy still makes sense, update the copy AND the
		string above - do not just re-record the string."""
		self.assertEqual(
			_normalised(inspect.getsource(Employee.on_update)),
			_normalised(UPSTREAM_ON_UPDATE),
			"ERPNext's Employee.on_update has changed. See the docstring above.",
		)

	def test_our_override_runs_the_same_five_steps(self):
		"""The copy must not quietly drop one of upstream's steps."""
		ours = _code_only(inspect.getsource(ov.AlvoraEmployee.on_update))
		for step in ("update_nsm_model", "update_user", "update_user_permissions",
		             "update_user_status", "reset_employee_emails_cache"):
			self.assertIn(step, ours)
		self.assertNotIn("frappe.clear_cache()", ours)
		self.assertIn("queue_portal_forget(self)", ours)

	def test_the_employee_doctype_really_uses_our_class(self):
		"""A hooks entry nobody loads is not a fix."""
		self.assertIsInstance(frappe.get_doc("Employee", fx.employee_without_a_login()),
		                      ov.AlvoraEmployee)


class TestWhenTheCacheIsForgotten724(Wave4Base):
	def setUp(self):
		super().setUp()
		self.employee = fx.employee_without_a_login()
		setattr(frappe.local, ov.QUEUED, None)
		self.addCleanup(setattr, frappe.local, ov.QUEUED, None)

	def _save(self, times=1):
		for n in range(times):
			doc = frappe.get_doc("Employee", self.employee)
			doc.db_set("employee_name", doc.employee_name)   # a real save, no field fight
			doc.save(ignore_permissions=True)

	def _whole_site(self, spy):
		return [c for c in spy.call_args_list if not c.args and not c.kwargs]

	def test_neither_the_save_nor_the_commit_clears_the_whole_cache(self):
		with mock.patch.object(frappe, "clear_cache") as spy:
			self._save()
			self.assertTrue(getattr(frappe.local, ov.QUEUED), "nothing was queued")
			frappe.db.commit()
			self.assertEqual(self._whole_site(spy), [])
			self.assertIsNone(getattr(frappe.local, ov.QUEUED), "the list was not used up")

	def test_many_saves_in_one_request_queue_one_callback(self):
		"""`CallbackManager.add` does not deduplicate, so without the check this would be
		one callback per employee."""
		frappe.db.commit()
		self._save(times=4)
		queued = [f for f in frappe.db.after_commit._functions if f is ov._forget_portal_pages]
		self.assertEqual(len(queued), 1)
		frappe.db.commit()

	def test_a_rollback_drops_the_list_and_lets_the_next_save_queue_again(self):
		"""Nothing was written, so nothing needs forgetting - but the list must not stay,
		or a later save in the same request would never queue its callback."""
		self._save()
		frappe.db.rollback()
		self.assertIsNone(getattr(frappe.local, ov.QUEUED, None))
		self._save()
		self.assertIn(ov._forget_portal_pages, frappe.db.after_commit._functions)
		frappe.db.commit()
