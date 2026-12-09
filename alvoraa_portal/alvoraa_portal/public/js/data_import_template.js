/* ALV-632 (Surbhi, 9 Dec 2026): a template for NEW records starts without "ID" and "Series".

   Frappe's Download Template box always lists an "ID" column and, for "Insert New Records",
   ticks every compulsory field - "Series" included. Neither is needed to add a record: a new
   row gets its ID and its number by itself. So, right after Frappe ticks its compulsory
   columns, these two are unticked again. Nothing is locked - HR can tick them back - and
   "Update Existing Records" is left exactly as Frappe draws it, because there the ID is how
   a row finds its record.

   Frappe's own files are not changed: this wraps DataExporter.select_mandatory once, after
   the same bundle the Data Import form loads. */
frappe.ui.form.on("Data Import", {
	onload() {
		alvImportTemplateDefaults();
	},
});

const ALV_NOT_FOR_NEW_RECORDS = ["name", "naming_series"];

function alvImportTemplateDefaults() {
	frappe.require("data_import_tools.bundle.js", () => {
		const Exporter = frappe.data_import && frappe.data_import.DataExporter;
		if (!Exporter || Exporter.prototype.alvImportTemplateDefaults) return;
		const original = Exporter.prototype.select_mandatory;
		Exporter.prototype.select_mandatory = function () {
			original.apply(this, arguments);
			const forNew = (this.dialog && this.dialog.get_value("exporting_for")) || this.exporting_for;
			if (forNew !== "Insert New Records") return;
			const units = ALV_NOT_FOR_NEW_RECORDS.map((u) => `input[type=checkbox][data-unit="${u}"]`).join(",");
			this.dialog.$wrapper.find(units).prop("checked", false).trigger("change");
		};
		Exporter.prototype.alvImportTemplateDefaults = true;
	});
}
