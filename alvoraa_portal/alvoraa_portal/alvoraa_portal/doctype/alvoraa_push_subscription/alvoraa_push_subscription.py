"""Slice 201: one browser address a person turned phone notifications on for.

No permission row, so no role reads, lists, exports or opens it through Desk or the API. The server writes it
(`web_push.subscribe`), reads it (the check) and deletes it (`unsubscribe`, a leaver, a gone address). The name
is a SHA-256 of the address, set by `web_push`, so one address is one row whoever holds it.
"""

from frappe.model.document import Document


class AlvoraaPushSubscription(Document):
	pass
