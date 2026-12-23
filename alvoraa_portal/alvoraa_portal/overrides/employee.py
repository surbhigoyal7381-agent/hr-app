"""ALV-724: an Employee save no longer empties the site cache in the middle of its own work.

ERPNext's `Employee.on_update` calls `frappe.clear_cache()` with no arguments
(`erpnext/setup/doctype/employee/employee.py:174`). That deletes every Redis key for the
site and empties `frappe.local.cache`, so everything the SAME request does afterwards -
`update_user`, `update_user_permissions`, our own eight `on_update` handlers
(`hooks.py:396`), the rest of the press - rebuilds what it needs from the database. One
joiner link press rebuilt **65 DocType metas** and spent 1.76 s doing it.

So the clear is kept in full and moved to **after the commit**. Measured on this branch's
own bench, three presses each: 2,210 ms as shipped, 937 ms deferred (-58%).

**Why this is safe, not a shortcut.**

- The cache is still cleared completely. Nothing is skipped; it happens a moment later.
- A login's own cache is cleared regardless: `User.on_update`
  (`frappe/core/doctype/user/user.py:325`) calls `frappe.clear_cache(user=self.name)`
  itself, and the tail of `clear_cache` resets `frappe.local.role_permissions` on every
  branch. Deferring the GLOBAL clear cannot leave a new login's roles or user type stale.
- Clearing after the commit is if anything more correct than before it: a clear that runs
  before the commit can be refilled with pre-commit rows by a concurrent request.
- On a rollback Frappe resets the `after_commit` queue
  (`frappe/database/database.py:1200-1202`), so the clear never runs - which is right,
  because nothing was written.

**Why it is queued once.** `CallbackManager.add` does not deduplicate
(`frappe/utils/__init__.py:1129`). Without the flag a payroll run that saves 400
employees would clear the whole site cache 400 times after the commit. The flag is reset
when the clear runs, and on a rollback, so a later save in the same request queues again
instead of silently skipping the clear.

**The body of `on_update` is copied from upstream** and must stay in step with it. That is
what `test_employee_save_speed_724.test_the_upstream_method_still_has_the_shape_we_copied`
is for: it fails if ERPNext changes that method, so the copy cannot drift in silence.
"""

import frappe
from erpnext.setup.doctype.employee.employee import Employee

#: Set on `frappe.local`, so it lasts exactly one request.
QUEUED = "alvoraa_employee_cache_clear_queued"


def _clear_the_site_cache():
	"""Clear it, then let the next save in this request queue its own clear."""
	try:
		frappe.clear_cache()
	finally:
		setattr(frappe.local, QUEUED, False)


def _forget_it_was_queued():
	setattr(frappe.local, QUEUED, False)


def queue_the_site_cache_clear():
	"""Queue one whole-site clear for after the commit. A second call does nothing."""
	if getattr(frappe.local, QUEUED, False):
		return
	setattr(frappe.local, QUEUED, True)
	frappe.db.after_commit.add(_clear_the_site_cache)
	# A full rollback drops the queued clear, so the flag must go back too, or a later
	# save in the same request would skip its clear and leave the cache stale.
	frappe.db.before_rollback.add(_forget_it_was_queued)


class AlvoraEmployee(Employee):
	def on_update(self):
		# Copied from erpnext Employee.on_update. The ONLY change is that the blanket
		# `frappe.clear_cache()` is queued for after the commit instead of run here.
		self.update_nsm_model()
		try:
			if self.user_id:
				self.update_user()
				self.update_user_permissions()
				self.update_user_status()
			self.reset_employee_emails_cache()
		finally:
			# Last, not first: update_user_status can commit mid-save (deleting a switched-off login's
			# sessions), and a clear queued earlier would fire then and empty the cache under the rest of the save.
			queue_the_site_cache_clear()
