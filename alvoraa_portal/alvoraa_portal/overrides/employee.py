"""ALV-724 and ALV-782: an Employee save no longer empties the whole site cache.

ERPNext's `Employee.on_update` calls `frappe.clear_cache()` with no arguments
(`erpnext/setup/doctype/employee/employee.py:174`). That deletes every Redis key of the
site: one save removed 631 of 635 keys on dev (25 Dec 2026), and every signed-in person
rebuilt their pages from the database. ALV-724 moved it to after the commit. ALV-782
removes it and forgets only the page data that depends on the saved employee.

**What else depends on an Employee, and who clears it** (the full list is in
`docs/slices/alv-782-narrow-cache-clear/00-impact-analysis.md`, and
`tests/test_employee_cache_782.py` fails if a new cache is added and not listed):

- the Employee document cache - Frappe clears it on every save;
- `user_permissions` - Frappe clears it on every User Permission save or delete;
- the phone-number map - ERPNext clears it in `reset_employee_emails_cache`;
- a login's own roles and boot data - `User.on_update`, which `update_user` triggers;
- web-push work figures - deliberately KEPT. The whole-site clear used to drop them,
  and the next check then took figures only and pushed nothing (`web_push._decide`);
- `portal_ctx_<user>`, the portal's "who am I" data - ours, cleared below.

**Whose `portal_ctx` is cleared**, after the commit, once per request:

| Who | When |
|---|---|
| the person's own login, old and new | every save and delete |
| their manager, old and new | every save and delete |
| their direct reports ("my manager is ...") | name or status changed |
| HR Manager, HR User and System Manager logins ("is anyone without a manager") | new, deleted, status changed, or manager went blank or filled |

One accepted gap (her decision, ALV-782 comment 7-1204): a person with no manager is
shown the HR manager's name, and may see the old one for up to 1 hour (the lifetime of
`portal_ctx`) after that HR manager changes. A label only, never a permission.

**The body of `on_update` is copied from upstream** and must stay in step with it. That is
what `test_employee_save_speed_724.test_the_upstream_method_still_has_the_shape_we_copied`
is for: it fails if ERPNext changes that method, so the copy cannot drift in silence.
"""

import frappe
from erpnext.setup.doctype.employee.employee import Employee

#: Set on `frappe.local`, so it lasts exactly one request.
QUEUED = "alvoraa_employee_pages_to_forget"

#: The roles `get_portal_context` treats as HR: only they are told that somebody has no manager.
HR_ROLES = ("HR Manager", "HR User", "System Manager")


def queue_portal_forget(doc, deleted=False):
	"""Note whose portal page data this save or delete makes stale; forget it after the commit.

	One callback per request however many employees are saved. A rollback drops it,
	because nothing was written."""
	todo = getattr(frappe.local, QUEUED, None)
	if todo is None:
		todo = {"users": set(), "employees": set(), "reports_of": set(), "hr": False}
		setattr(frappe.local, QUEUED, todo)
		frappe.db.after_commit.add(_forget_portal_pages)
		frappe.db.before_rollback.add(_drop_the_list)

	before = None if deleted else doc.get_doc_before_save()
	todo["users"].update(filter(None, [doc.user_id, before and before.user_id]))
	todo["employees"].update(filter(None, [doc.reports_to, before and before.reports_to]))
	if before and (before.employee_name != doc.employee_name or before.status != doc.status):
		todo["reports_of"].add(doc.name)
	# `before` is None for a new record and for a delete.
	if not before or before.status != doc.status or bool(before.reports_to) != bool(doc.reports_to):
		todo["hr"] = True


def _drop_the_list():
	setattr(frappe.local, QUEUED, None)


def _forget_portal_pages():
	"""Runs after the commit, so a page loaded meanwhile cannot put the old answer back."""
	todo = getattr(frappe.local, QUEUED, None)
	_drop_the_list()
	if not todo:
		return
	users = set(todo["users"])
	# At most three reads, whether one employee was saved or five hundred.
	if todo["employees"]:
		users.update(frappe.get_all("Employee", filters={"name": ["in", list(todo["employees"])]}, pluck="user_id"))
	if todo["reports_of"]:
		users.update(frappe.get_all("Employee", filters={"reports_to": ["in", list(todo["reports_of"])]}, pluck="user_id"))
	if todo["hr"]:
		users.update(frappe.get_all("Has Role", filters={"parenttype": "User", "role": ["in", HR_ROLES]}, pluck="parent"))
		users.add("Administrator")
	frappe.cache.delete_value([f"portal_ctx_{user}" for user in users if user])


class AlvoraEmployee(Employee):
	def on_update(self):
		# Copied from erpnext Employee.on_update. The ONLY change is that the blanket
		# `frappe.clear_cache()` is replaced by `queue_portal_forget`.
		self.update_nsm_model()
		try:
			if self.user_id:
				self.update_user()
				self.update_user_permissions()
				self.update_user_status()
			self.reset_employee_emails_cache()
		finally:
			# Last, not first: update_user_status can commit mid-save (deleting a switched-off login's
			# sessions), and a forget queued earlier would fire before the rest of the save.
			queue_portal_forget(self)

	def on_trash(self):
		super().on_trash()
		queue_portal_forget(self, deleted=True)
