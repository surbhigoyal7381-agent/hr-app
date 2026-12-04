"""ALV-577: hide the Documents tab on sites where Employee Documents is off.

`module_access.sync_feature_fields` now runs inside `sync_site`, but nothing
runs `sync_site` on a deploy. This patch runs only the field step once, so a
site already on a plan without the feature (grace, tft on 4 Dec 2026) loses
the tab without anyone ticking anything in the console.

Same rule as resync_access_after_attendance_switches: only on a site that is
in a deny state now, never on the control plane, and a failure is logged
without stopping the migrate. Safe to run twice.

Rollback: delete the Property Setters "Employee-documents_tab-hidden" and
"Employee Onboarding-documents_section-hidden", then clear the cache.
"""

import frappe


def execute():
	from alvoraa_portal.patches.v1_0.resync_access_after_attendance_switches import should_resync

	if not should_resync():
		return
	from alvoraa_portal import module_access as ma

	try:
		ma.sync_feature_fields()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="module_access: ALV-577 feature field sync failed",
		                 message=frappe.get_traceback())
