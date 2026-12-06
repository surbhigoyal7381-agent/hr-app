"""ALV-594 (6 Dec 2026), found while writing slice 099's security requirements (SEC-4).

`hr_api.action_leave` approves or declines a leave. It was whitelisted with no
`methods=`, so it answered GET, and Frappe does not check the CSRF token on GET:
a link clicked by a signed-in approver decided a leave as them. It now answers
POST only, as ALV-411 did for the attendance writes. Every caller in the portal
already sends POST (`frappe.call`).
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import hr_api


class ALV594LeaveDecisionIsPostOnly(FrappeTestCase):
	def test_approving_or_declining_a_leave_answers_post_only(self):
		self.assertEqual(
			frappe.allowed_http_methods_for_whitelisted_func.get(hr_api.action_leave), ["POST"])
