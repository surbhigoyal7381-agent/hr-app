"""ALV-724: the whole-site cache clear on an Employee save waits until after the commit.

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
		self.assertIn("queue_the_site_cache_clear()", ours)

	def test_the_employee_doctype_really_uses_our_class(self):
		"""A hooks entry nobody loads is not a fix."""
		self.assertIsInstance(frappe.get_doc("Employee", fx.employee_without_a_login()),
		                      ov.AlvoraEmployee)


class TestWhenTheCacheIsCleared724(Wave4Base):
	def setUp(self):
		super().setUp()
		self.employee = fx.employee_without_a_login()
		setattr(frappe.local, ov.QUEUED, False)
		self.addCleanup(setattr, frappe.local, ov.QUEUED, False)

	def _save(self, times=1):
		for n in range(times):
			doc = frappe.get_doc("Employee", self.employee)
			doc.db_set("employee_name", doc.employee_name)   # a real save, no field fight
			doc.save(ignore_permissions=True)

	def test_the_save_does_not_clear_the_whole_cache_while_it_runs(self):
		"""The point of the ticket: nothing empties the cache mid-save any more."""
		with mock.patch.object(frappe, "clear_cache") as spy:
			self._save()
			whole_site = [c for c in spy.call_args_list if not c.args and not c.kwargs]
			self.assertEqual(whole_site, [],
			                 "something still cleared the whole site cache during the save")

	def test_but_it_is_queued_and_runs_after_the_commit(self):
		with mock.patch.object(frappe, "clear_cache") as spy:
			self._save()
			self.assertTrue(getattr(frappe.local, ov.QUEUED), "the clear was never queued")
			frappe.db.commit()
			whole_site = [c for c in spy.call_args_list if not c.args and not c.kwargs]
			self.assertEqual(len(whole_site), 1,
			                 "the whole-site clear did not run exactly once after the commit")

	def test_many_saves_in_one_request_clear_the_cache_once(self):
		"""A payroll run saves hundreds of employees. `CallbackManager.add` does not
		deduplicate, so without the flag this would be one site-wide clear per employee."""
		with mock.patch.object(frappe, "clear_cache") as spy:
			self._save(times=4)
			frappe.db.commit()
			whole_site = [c for c in spy.call_args_list if not c.args and not c.kwargs]
			self.assertEqual(len(whole_site), 1)

	def test_a_rollback_drops_the_clear_and_lets_the_next_save_queue_again(self):
		"""Nothing was written, so nothing needs clearing - but the flag must not stay
		stuck, or a later save in the same request would silently skip its clear."""
		with mock.patch.object(frappe, "clear_cache") as spy:
			self._save()
			frappe.db.rollback()
			whole_site = [c for c in spy.call_args_list if not c.args and not c.kwargs]
			self.assertEqual(whole_site, [], "a rolled-back save still cleared the cache")
			self.assertFalse(getattr(frappe.local, ov.QUEUED, False),
			                 "the flag stayed set, so the next save would skip its clear")
			self._save()
			self.assertTrue(getattr(frappe.local, ov.QUEUED),
			                "the save after a rollback did not queue its own clear")
