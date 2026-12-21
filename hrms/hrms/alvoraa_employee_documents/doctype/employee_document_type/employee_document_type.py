import frappe
from frappe import _
from frappe.model.document import Document


class EmployeeDocumentType(Document):
	def validate(self):
		# Slice 189: a keep period with no start would be read as "from the joining date" by a careless reader.
		# The daily clean-up ignores such a type, and the form refuses to save one.
		if self.keep_months and not self.counted_from:
			frappe.throw(_("Choose what the keep period is counted from: Joining date or Exit date."),
			             frappe.ValidationError)
