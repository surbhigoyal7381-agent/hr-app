# Clears the bell on the demo site (alv659 stack only) so the video shows only the change notice.
import frappe
frappe.init(site="demo659.localhost", sites_path="."); frappe.connect()
frappe.db.delete("Notification Log", {}); frappe.db.commit(); print("cleared")
