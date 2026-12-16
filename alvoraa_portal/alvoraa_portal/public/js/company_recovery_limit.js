// Slice 181 (ALV-704): the plain-words line under "Recovery limit (% of gross pay)" and the note after
// a change. The server refuses a bad value (recovery_limit.guard_company_settings); this only explains.
const RECOVERY_LIMIT = "alvoraa_recovery_limit_pct";

function recovery_limit_line(value) {
	const v = String(value == null ? "" : value).trim();
	if (v === "") return __("Empty: the limit is 50%.");
	if (/^\d+(\.\d+)?$/.test(v) && parseFloat(v) <= 100) {
		return parseFloat(v) === 0
			? __("0: the warning is off for this company.")
			: __("The limit is {0}%.", [v]);
	}
	return __("Enter a number from 0 to 100, or leave empty for 50.");
}

function recovery_limit_draw(frm) {
	const field = frm.fields_dict[RECOVERY_LIMIT];
	if (!field) return;
	let line = field.$wrapper.find(".alvoraa-recovery-live");
	if (!line.length) {
		line = $('<div class="alvoraa-recovery-live help-box small" role="status"></div>').appendTo(field.$wrapper);
	}
	line.text(recovery_limit_line(frm.doc[RECOVERY_LIMIT]));
}

frappe.ui.form.on("Company", {
	refresh(frm) {
		recovery_limit_draw(frm);
		if (!frm.is_dirty()) frm._recovery_limit_saved = String(frm.doc[RECOVERY_LIMIT] || "").trim();
	},
	[RECOVERY_LIMIT](frm) {
		recovery_limit_draw(frm);
	},
	after_save(frm) {
		if (String(frm.doc[RECOVERY_LIMIT] || "").trim() === frm._recovery_limit_saved) return;
		frappe.show_alert({
			message: __("Saved. Slips are checked against the new limit the next time each is saved."),
			indicator: "green",
		});
	},
});
