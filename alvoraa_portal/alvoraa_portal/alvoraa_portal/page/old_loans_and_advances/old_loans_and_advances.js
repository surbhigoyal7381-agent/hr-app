// Slice 174: old loans and advances brought in with a balance. One Desk page, three views.
// ALV-657: the file is a workbook with three sheets (loans and advances, loss recovery, incentives), one batch, two totals.
// The buttons here are a convenience. Every rule is on the server (alvoraa_portal.advance_opening):
// who may do each step, in what order, and every refusal. Nothing typed by a person is put in with
// innerHTML: names and reasons go in with textContent.
frappe.pages["old-loans-and-advances"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({parent: wrapper, title: __("Old loans and advances"), single_column: true});
	new OldLoans(page);
};

const OL = "alvoraa_portal.advance_opening.";

class OldLoans {
	constructor(page) {
		this.page = page;
		this.roles = frappe.user_roles || [];
		this.view = this.can("HR Manager") ? "import" : this.can("Loan Approver") ? "confirm" : "owed";
		this.res = null; this.filter = "all"; this.rpage = 0; this.owedPage = 0; this.file = null;
		this.body = $("<div class='old-loans' style='max-width:960px'></div>").appendTo(page.main);
		this.render();
	}

	can(role) { return this.roles.indexOf(role) >= 0; }

	el(tag, cls, text) {
		const e = document.createElement(tag);
		if (cls) e.className = cls;
		if (text != null) e.textContent = text;
		return e;
	}

	money(n) { return format_currency(n, "INR", 0); }

	// POST a form (with or without a file). Returns the method's value, or shows the server's own words.
	async post(method, fields, file) {
		const fd = new FormData();
		Object.keys(fields || {}).forEach((k) => fd.append(k, fields[k]));
		if (file) fd.append("file", file);
		const res = await fetch("/api/method/" + OL + method, {
			method: "POST", body: fd, headers: {"X-Frappe-CSRF-Token": frappe.csrf_token},
		});
		if (!res.ok) {
			let text = __("The request could not be completed. Nothing was changed.");
			try {
				const j = await res.json();
				const m = j._server_messages ? JSON.parse(JSON.parse(j._server_messages)[0]).message : "";
				text = frappe.utils.html2text(m) || text;
			} catch (e) { /* keep the plain sentence */ }
			throw new Error(text);
		}
		return res;
	}

	async call(method, fields, file) {
		const res = await this.post(method, fields, file);
		return (await res.json()).message;
	}

	say(text, kind) {
		const box = this.el("div", "alert alert-" + (kind || "info"), text);
		box.setAttribute("role", kind === "danger" ? "alert" : "status");
		this.msg.innerHTML = ""; this.msg.appendChild(box);
	}

	fail(e) { this.say(e.message || String(e), "danger"); }

	render() {
		this.body.empty();
		const bar = this.el("div", "btn-group", null);
		const tabs = [["import", __("Bring in old loans and advances"), this.can("HR Manager")],
			["confirm", __("Confirm a batch"), this.can("Loan Approver") || this.can("HR Manager")],
			["owed", __("Loans and advances owed today"), true]];
		tabs.forEach((t) => {
			if (!t[2]) return;
			const b = this.el("button", "btn btn-sm " + (this.view === t[0] ? "btn-primary" : "btn-default"), t[1]);
			b.type = "button"; b.onclick = () => { this.view = t[0]; this.res = null; this.render(); };
			bar.appendChild(b);
		});
		this.body[0].appendChild(bar);
		this.msg = this.el("div", "", null); this.msg.style.margin = "12px 0";
		this.body[0].appendChild(this.msg);
		this.main = this.el("div", "", null);
		this.body[0].appendChild(this.main);
		({import: () => this.viewImport(), confirm: () => this.viewConfirm(), owed: () => this.viewOwed()})[this.view]();
	}

	card(title, text) {
		const c = this.el("div", "frappe-card"); c.style.cssText = "padding:16px;margin-bottom:12px";
		if (title) c.appendChild(this.el("h4", "", title));
		if (text) c.appendChild(this.el("p", "text-muted", text));
		this.main.appendChild(c);
		return c;
	}

	actions(parent, buttons) {
		const a = this.el("div", ""); a.style.cssText = "display:flex;gap:8px;justify-content:flex-end;margin-top:12px";
		buttons.forEach((b) => { const x = this.el("button", "btn btn-sm " + (b.cls || "btn-default"), b.label); x.type = "button"; x.onclick = b.fn; a.appendChild(x); });
		parent.appendChild(a);
		return a;
	}

	// ── HR Manager: import ──────────────────────────────────────────────────
	async viewImport() {
		this.main.innerHTML = "";
		let mine = [];
		try { mine = ((await frappe.xcall(OL + "confirm_view", {})).batches || []).filter((b) => b.mine); } catch (e) { /* none */ }
		if (this.res && this.res.rows) { this.showCheck(); return; }
		if (mine.length) { this.showMine(mine[0]); return; }
		this.card(__("Bring in old loans and advances"),
			__("Use this once, at the start. It puts every loan, advance, loss recovery and incentive from your old books into Alvora, so the salary slips know about them. Nothing is paid or taken from salary when you upload. Until a second person confirms, nobody is deducted or paid, and nobody can read these rows in the system. After they confirm, incentives are paid through the salary slips. The second person types two totals before anything goes live."));
		const s1 = this.card(__("1. Download the template and fill the three sheets"),
			__("Take the figures from your old books exactly as they are. Do not work out interest. The sheets are: Loans and advances (one row for each running loan or advance), Loss recovery (one row for each shortage or damage still being recovered) and Incentives (one row for each incentive). Leave a sheet empty if it has nothing. Everything goes in together, or nothing does."));
		this.actions(s1, [{label: __("Download template"), fn: () => this.template()}]);
		const d = this.el("details"); d.appendChild(this.el("summary", "", __("What each column means")));
		[[__("Employee name"), __("Exactly as it is in Alvora, with any number after it, for example Rohit Sharma 2.")],
			[__("Attendance device ID"), __("The number the person uses on the punch machine. It is checked first. The name must be the name of the person it belongs to.")],
			[__("Employee ID (only if no device ID)"), __("Fill this only for a person who has no device ID, for example HR-EMP-00012.")],
			[__("Kind"), __("Loan or Advance.")],
			[__("Started on"), __("The date it was given, from the old books.")], [__("Original amount"), __("What was given.")],
			[__("Monthly amount"), __("The EMI, or the advance recovery, as in the old books.")],
			[__("Months paid"), __("Months already taken before Alvora.")], [__("Months left"), __("Months still to take.")],
			[__("Balance now"), __("What is still owed. Must equal the monthly amount × months left.")],
			[__("Signed sheet held"), __("Yes or No. Do you hold the employee's signed balance sheet? With No, the loan or advance is brought in on hold and nothing is deducted until you confirm a signed acknowledgment slip.")],
			[__("Loss recovery: What for, Date of loss, Total loss, Already recovered"), __("Total loss − already recovered must equal Balance now.")],
			[__("Incentives: Type, Amount each month, From month, To month"), __("Monthly runs from the From month to the To month. One-time is paid in one month, so both months are the same.")]].forEach((r) => {
			const p = this.el("p"); p.appendChild(this.el("b", "", r[0] + ": ")); p.appendChild(document.createTextNode(r[1])); d.appendChild(p);
		});
		s1.appendChild(d);
		const s2 = this.card(__("2. Pick the first deduction month"));
		const sel = this.el("select", "form-control"); sel.id = "ol-month"; sel.style.maxWidth = "260px";
		sel.setAttribute("aria-label", __("First deduction month"));
		for (let i = 0; i < 3; i++) {
			const d0 = frappe.datetime.add_months(frappe.datetime.month_start(), i);
			const o = this.el("option", "", moment(d0).format("MMM YYYY"));
			o.value = d0.slice(0, 7); sel.appendChild(o);
		}
		s2.appendChild(sel);
		s2.appendChild(this.el("p", "text-muted", __("These are old items, not new requests, so the usual rule does not apply (a new advance or loan is taken back from salary, starting after it is paid to the employee). The first deduction is the month you pick here, for loans and advances alike. Each item then runs for its months left.")));
		const s3 = this.card(__("3. Choose the filled file"), __("The filled template, an .xlsx file. Every row of every sheet is checked first. Nothing is saved yet."));
		const inp = this.el("input", "form-control"); inp.type = "file"; inp.accept = ".xlsx"; inp.id = "ol-file";
		inp.setAttribute("aria-label", __("The filled file"));
		s3.appendChild(inp);
		this.actions(s3, [{label: __("Check the file"), cls: "btn-primary", fn: () => this.check(inp, sel)}]);
		s3.appendChild(this.el("p", "text-muted", __("Only an HR Manager can do this.")));
	}

	async template() {
		try {
			const res = await this.post("template", {});
			const blob = await res.blob();
			const a = document.createElement("a");
			a.href = URL.createObjectURL(blob); a.download = "old-balances-template.xlsx"; a.click();
		} catch (e) { this.fail(e); }
	}

	async check(inp, sel) {
		if (!inp.files.length) { this.say(__("Choose a file first."), "danger"); return; }
		this.say(__("Checking the file. This takes a short while for a big file."), "info");
		try {
			const r = await this.call("check_file", {first_month: sel.value}, inp.files[0]);
			if (!r.ok) { this.say(r.file_error, "danger"); return; }
			this.res = r; this.filter = "all"; this.rpage = 0; this.msg.innerHTML = ""; this.showCheck();
		} catch (e) { this.fail(e); }
	}

	showCheck() {
		const r = this.res; this.main.innerHTML = "";
		const k = this.card(null);
		const kp = this.el("div", ""); kp.style.cssText = "display:flex;gap:24px;flex-wrap:wrap";
		[[r.ready, __("rows ready")], [r.refused, __("rows refused")], [r.plain_count, __("plain deductions to remove")],
			[r.signed + " " + __("of") + " " + r.loans_ready, __("loans with a signed sheet")]].forEach((x) => {
			const d = this.el("div"); d.appendChild(this.el("b", "", String(x[0]))); d.appendChild(this.el("div", "text-muted", x[1])); kp.appendChild(d);
		});
		k.appendChild(kp);
		if (r.on_hold) {
			const hp = this.el("p", "");
			hp.appendChild(this.el("b", "", __("{0} loans or advances have no signed sheet. They will be on hold: shown, but nothing is deducted", [r.on_hold])));
			hp.appendChild(document.createTextNode(" " + __("until you confirm a signed acknowledgment slip for each. Those employees keep their full pay meanwhile.")));
			k.appendChild(hp);
		}
		k.appendChild(this.el("p", "", Object.keys(r.sheets).map((s) => s + ": " + r.sheets[s].ready + " " + __("ready") + ", " + r.sheets[s].refused + " " + __("refused")).join(" · ")));
		k.appendChild(this.el("p", "", __("Loans and advances still owed") + " " + this.money(r.owed) + " · " + __("Loss recovery still owed") + " " + this.money(r.loss_total) + " · " + __("Incentives to pay") + " " + this.money(r.incentive_total) + " · " + __("Monthly deduction") + " " + this.money(r.monthly) + " · " + __("First deduction") + " " + r.first_label));
		k.appendChild(this.el("p", "", __("The second person will type two totals. Money owed: {0}, the Balance now of every loan and advance plus the Balance now of every loss recovery. Incentives paid out: {1}, the Amount each month × the number of months of every incentive.", [this.money(r.money_total), this.money(r.incentive_total)])));
		if (r.refused) {
			const b = this.card(r.refused + " " + __("rows are refused."), __("The whole file goes in together, so fix these and upload it again. The refused rows are listed below with the reason."));
			this.actions(b, [{label: __("Choose a fixed file"), cls: "btn-primary", fn: () => { this.res = null; this.render(); }}]);
		} else {
			this.card(__("All {0} rows passed.", [r.ready]), __("Nothing is saved as live yet. Send the batch to a second person, who confirms the two totals against the old books."));
		}
		const seg = this.el("div", "btn-group"); seg.setAttribute("role", "group"); seg.setAttribute("aria-label", __("Show rows"));
		[["all", __("All") + " " + r.rows.length], ["ref", __("Refused") + " " + r.refused],
			["plain", __("Plain deduction to remove") + " " + r.rows.filter((x) => x.plain.length).length]].forEach((f) => {
			const b = this.el("button", "btn btn-sm " + (this.filter === f[0] ? "btn-primary" : "btn-default"), f[1]); b.type = "button";
			b.onclick = () => { this.filter = f[0]; this.rpage = 0; this.showCheck(); }; seg.appendChild(b);
		});
		this.main.appendChild(seg);
		const list = r.rows.filter((x) => this.filter === "all" || (this.filter === "ref" ? x.reason : x.plain.length));
		const box = this.card(__("Rows"));
		list.slice(this.rpage * 20, this.rpage * 20 + 20).forEach((x) => {
			const row = this.el("div", ""); row.style.cssText = "padding:8px 0;border-top:1px solid var(--border-color)";
			const l1 = this.el("div", "", x.sheet + " · #" + x.n + " " + (x.name || "") + " "); l1.appendChild(this.el("small", "text-muted", x.id));
			l1.appendChild(this.el("span", "pull-right indicator-pill " + (x.reason ? "red" : "green"), x.reason ? __("Refused") : __("Ready")));
			// Slice 176: a loan or advance with no signed sheet goes live on hold, with nothing deducted. Say so on its row.
			if (!x.reason && x.kind !== "Loss" && x.kind !== "Incentive" && !x.signed) l1.appendChild(this.el("span", "pull-right indicator-pill orange", __("On hold: no signed sheet")));
			row.appendChild(l1);
			if (x.kind) row.appendChild(this.el("div", "text-muted", [x.kind === "Incentive" ? __("Incentive") : x.kind === "Loss" ? __("Loss recovery") : x.kind, this.money(x.emi) + " " + __("a month"),
				(x.kind === "Loan" || x.kind === "Advance" ? x.paid + " " + __("paid") + ", " + x.left + " " + __("left") : x.left + " " + (x.left === 1 ? __("month") : __("months")))].concat(x.reason ? [] : [(x.kind === "Incentive" ? __("to pay") : __("owed")) + " " + this.money(x.owed), __("last") + " " + x.last]).join(" · ")));
			if (x.reason) { const w = this.el("div", "text-danger", x.message || x.reason); w.setAttribute("role", "alert"); row.appendChild(w); }
			x.plain.forEach((t) => row.appendChild(this.el("div", "text-warning", t)));
			box.appendChild(row);
		});
		this.pager(box, list.length, this.rpage, 20, (d) => { this.rpage += d; this.showCheck(); });
		const nf = r.not_in_file || {count: 0, ids: []};
		this.card(__("Plain deductions with no row in your file: {0}", [nf.count]),
			nf.count ? __("Loan EMI or Advance Recovery deductions that are still running but are not in this file: {0}. If they are real loans, add rows. They are left alone.", [nf.ids.join(", ")]) : "");
		this.logList(this.card(null), r.log);
		if (r.batch) {
			const a = this.card(null);
			this.actions(a, [{label: __("Delete this draft"), cls: "btn-danger", fn: () => this.askDelete(r.batch, r.rows.length)},
				{label: __("Send for confirmation"), cls: "btn-primary", fn: () => this.send(r.batch)}]);
		}
	}

	// The batch history, one plain sentence a line (text only, never HTML).
	logList(parent, lines) {
		if (!lines || !lines.length) return;
		parent.appendChild(this.el("h5", "", __("What has happened to this batch")));
		const ul = this.el("ul"); ul.setAttribute("aria-label", __("Batch history"));
		lines.forEach((t) => ul.appendChild(this.el("li", "", t)));
		parent.appendChild(ul);
	}

	pager(parent, total, page, per, go) {
		const p = this.el("div", ""); p.style.cssText = "display:flex;gap:8px;align-items:center;justify-content:flex-end;margin-top:8px";
		p.appendChild(this.el("span", "text-muted", total ? (page * per + 1) + "–" + Math.min(total, page * per + per) + " " + __("of") + " " + total : "0"));
		const prev = this.el("button", "btn btn-xs btn-default", __("Previous")); prev.disabled = page === 0; prev.onclick = () => go(-1);
		const next = this.el("button", "btn btn-xs btn-default", __("Next")); next.disabled = (page + 1) * per >= total; next.onclick = () => go(1);
		p.appendChild(prev); p.appendChild(next); parent.appendChild(p);
	}

	async send(batch) {
		try {
			const r = await this.call("send_batch", {batch});
			if (!r.ok) { this.say(r.reason, "danger"); return; }
			this.res = null; this.render();
			this.say(__("The batch was sent to a second person to confirm. Nobody is deducted until they confirm."), "success");
		} catch (e) { this.fail(e); }
	}

	askDelete(batch, count) {
		const d = new frappe.ui.Dialog({
			title: __("Delete this draft?"),
			fields: [{fieldtype: "HTML", options: "<p></p>"}],
			primary_action_label: __("Delete the draft"),
			primary_action: async () => {
				d.hide();
				try { await this.call("delete_draft", {batch}); this.res = null; this.render(); this.say(__("The draft was deleted. Nothing else changed."), "success"); } catch (e) { this.fail(e); }
			},
			secondary_action_label: __("Keep it"), secondary_action() { d.hide(); },
		});
		d.show();
		d.$body.find("p").text(__("The {0} rows in this draft are removed. Nothing else changes: no one was deducted and the plain deductions stay as they are. You can upload the file again.", [count]));
	}

	showMine(b) {
		const c = this.card(b.state === "Sent" ? __("Waiting for a second person") : __("A draft is saved: {0}", [b.batch]));
		c.appendChild(this.el("p", "", this.countsText(b) + ", " + __("money owed") + " " + this.money(b.owed) + ", " + __("incentives paid out") + " " + this.money(b.incentive_total) + ", " + __("first deduction") + " " + b.first_label + "."));
		c.appendChild(this.el("p", "text-muted", b.state === "Sent"
			? __("Nothing is live. Nobody is deducted or paid yet, and nobody can read these rows in the system until they are confirmed. A second person, not you, types the two totals from the old books and confirms. The plain deductions are removed only then.")
			: __("Nothing is live. Nobody is deducted or paid yet, and nobody can read these rows in the system until they are confirmed. Send it to a second person, or delete it.")));
		const btns = [{label: __("Delete this draft"), cls: "btn-danger", fn: () => this.askDelete(b.batch, b.count)}];
		if (b.state === "Draft") btns.push({label: __("Send for confirmation"), cls: "btn-primary", fn: () => this.send(b.batch)});
		this.actions(c, btns);
	}

	countsText(b) {
		const c = b.counts || {loans: b.count, loss: 0, incentives: 0};
		return c.loans + " " + __("loans and advances") + ", " + c.loss + " " + __("loss recovery") + ", " + c.incentives + " " + __("incentives");
	}

	// ── Loan Approver: confirm ──────────────────────────────────────────────
	async viewConfirm() {
		this.main.innerHTML = "";
		let r;
		try { r = await frappe.xcall(OL + "confirm_view", {}); } catch (e) { this.fail(e); return; }
		const list = (r.batches || []).filter((b) => !b.mine && b.state === "Sent");
		if (!list.length) {
			this.card(__("Nothing is waiting for you"), __("When an HR Manager sends a batch of old loans and advances, it appears here. You check its two totals against the old books and confirm."));
			return;
		}
		list.forEach((b) => (b.blocked ? this.blockedCard(b) : this.confirmCard(b)));
	}

	blockedCard(b) {
		const c = this.card(__("Batch {0}", [b.batch]), __("Sent by {0}, {1}.", [b.sent_by, moment(b.sent_on).format("D MMM YYYY, h:mm a")]));
		const err = this.el("div", "text-danger", __("This batch has people from a company you are not a Loan Approver for."));
		err.setAttribute("role", "alert");
		c.appendChild(err);
	}

	confirmCard(b) {
		const c = this.card(__("Batch {0}", [b.batch]), __("Sent by {0}, {1}.", [b.sent_by, moment(b.sent_on).format("D MMM YYYY, h:mm a")]));
		const kp = this.el("p", "", this.countsText(b) + " · " + this.money(b.monthly) + " " + __("taken each month") + " · " + __("first deduction") + " " + b.first_label);
		c.appendChild(kp);
		c.appendChild(this.el("h5", "", __("What happens when you confirm")));
		const ul = this.el("ul");
		[__("All {0} rows go live together: the loans and advances, the loss recoveries and the incentives. People can see them. The one-loan rule counts the loans.", [b.count]),
			__("{0} plain deductions already imported for the same people are removed, so nobody is deducted twice.", [b.plain_count]),
			__("No loan or advance money is paid out: the old books already paid it. Incentives ARE paid out, through the salary slips from the first month."),
			__("You cannot delete the batch after this. A wrong row is fixed on its own page.")].forEach((t) => ul.appendChild(this.el("li", "", t)));
		c.appendChild(ul);
		const box = (id, text) => {
			const lab = this.el("label", "control-label", text); lab.htmlFor = id;
			const i = this.el("input", "form-control"); i.id = id; i.inputMode = "numeric"; i.style.maxWidth = "280px";
			i.setAttribute("aria-describedby", "ol-err-" + b.batch);
			c.appendChild(lab); c.appendChild(i);
			return i;
		};
		const inp = box("ol-total-" + b.batch, __("Money owed: type the Balance now of every loan and advance plus the Balance now of every loss recovery, from the old books"));
		const inc = box("ol-inc-" + b.batch, __("Incentives paid out: type the Amount each month × the number of months of every incentive (a One-time incentive counts as one month). Type 0 if there are none"));
		const err = this.el("div", "text-danger"); err.id = "ol-err-" + b.batch; err.setAttribute("role", "alert");
		c.appendChild(err);
		c.appendChild(this.el("p", "text-muted", __("Typing them yourself is the check. Alvora compares both with the batch. A wrong figure in either one changes nothing.")));
		if (b.in_it) err.textContent = __("You are in this batch, so you cannot confirm it. Another Loan Approver must confirm.");
		this.actions(c, [{label: __("See the rows"), fn: () => this.rows(b.batch, 0)},
			{label: __("Confirm and make live"), cls: "btn-primary", fn: async () => {
				err.textContent = "";
				try {
					const r = await this.call("confirm_batch", {batch: b.batch, total: inp.value.replace(/[^0-9]/g, ""), incentive_total: inc.value.replace(/[^0-9]/g, "")});
					if (!r.ok) {
						err.textContent = r.reason; inp.focus();
						if (c.logBox) c.logBox.remove();
						c.logBox = this.el("div"); c.appendChild(c.logBox); this.logList(c.logBox, r.log);
						return;
					}
					this.main.innerHTML = "";
					const done = this.card(__("Confirmed"), __("Batch is live. {0} rows are now in Alvora ({1} loans and advances, {2} loss recovery, {3} incentives). {4} plain deductions were removed in the same step. No loan or advance money was paid out. Incentives will be paid through the salary slips.", [r.count, r.counts.loans, r.counts.loss, r.counts.incentives, r.removed]));
					this.logList(done, r.log);
				} catch (e) { err.textContent = e.message; }
			}}]);
	}

	async rows(batch, page) {
		const r = await frappe.xcall(OL + "confirm_view", {batch: batch, page: page});
		const d = new frappe.ui.Dialog({title: __("Rows in this batch"), fields: [{fieldtype: "HTML", fieldname: "h"}]});
		const box = d.get_field("h").$wrapper[0]; box.innerHTML = "";
		r.rows.forEach((x) => {
			const row = this.el("div", ""); row.style.cssText = "padding:6px 0;border-top:1px solid var(--border-color)";
			row.appendChild(this.el("div", "", (x.name || "") + " " + x.id));
			row.appendChild(this.el("div", "text-muted", x.kind));
			box.appendChild(row);
		});
		this.pager(box, r.total_rows || 0, page, 15, (dir) => { d.hide(); this.rows(batch, page + dir); });
		this.logList(box, r.log);
		d.show();
	}

	// ── owed today ──────────────────────────────────────────────────────────
	async viewOwed() {
		this.main.innerHTML = "";
		let r;
		try { r = await frappe.xcall(OL + "owed_today", {page: this.owedPage, q: this.q || ""}); } catch (e) { this.say(__("This page is not available to you."), "danger"); return; }
		if (r.view === "totals") { this.showTotals(r); return; }
		if (!r.count && !this.q) {
			const c = this.card(__("Nobody owes anything yet"), __("This list shows every loan and advance that is still being paid back: who, how much is left and when the last deduction is. It is empty because no loan or advance is running. Loans and advances appear here when they are approved and paid, or brought in from your old books."));
			if (this.can("HR Manager")) this.actions(c, [{label: __("Bring in old loans and advances"), fn: () => { this.view = "import"; this.render(); }}]);
			return;
		}
		this.card(null, __("As on {0}", [frappe.datetime.str_to_user(r.as_on)])).appendChild(this.el("p", "", __("Owed today") + " " + this.money(r.owed) + " · " + r.people + " " + __("people") + " · " + __("Taken each month") + " " + this.money(r.monthly)));
		const find = this.el("input", "form-control"); find.placeholder = __("Name or employee ID"); find.value = this.q || "";
		find.setAttribute("aria-label", __("Find a person")); find.style.maxWidth = "280px";
		find.onchange = () => { this.q = find.value; this.owedPage = 0; this.viewOwed(); };
		this.main.appendChild(find);
		const box = this.card(__("Loans and advances"));
		r.rows.forEach((x) => {
			const row = this.el("div", ""); row.style.cssText = "padding:8px 0;border-top:1px solid var(--border-color)";
			const l1 = this.el("div", "", x.name + " "); l1.appendChild(this.el("small", "text-muted", x.id));
			if (x.opening) l1.appendChild(this.el("span", "pull-right indicator-pill gray", __("Started before Alvora")));
			if (x.on_hold) l1.appendChild(this.el("span", "pull-right indicator-pill orange", __("On hold")));
			if (x.left) l1.appendChild(this.el("span", "pull-right indicator-pill gray", __("Left")));
			row.appendChild(l1);
			const l2 = this.el("div", "text-muted"); l2.appendChild(document.createTextNode([x.kind, this.money(x.emi) + " " + __("a month"), x.paid + " " + __("of") + " " + x.months + " " + __("paid")].join(" · ") + " · "));
			l2.appendChild(this.el("b", "", __("owes") + " " + this.money(x.owed))); if (x.last) l2.appendChild(document.createTextNode(" · " + __("last") + " " + x.last));   // a loan on hold has no last month yet
			row.appendChild(l2);
			const a = this.el("a", "btn btn-xs btn-default", __("Open")); a.href = "/app/employee-advance/" + encodeURIComponent(x.record);
			row.style.cssText += ";display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap";
			const info = this.el("div", ""); info.style.cssText = "min-width:0;flex:1 1 auto";
			while (row.firstChild) info.appendChild(row.firstChild);
			row.appendChild(info); row.appendChild(a);
			box.appendChild(row);
		});
		this.pager(box, r.count, this.owedPage, r.per_page, (d) => { this.owedPage += d; this.viewOwed(); });
		this.main.appendChild(this.el("p", "text-muted", __("Names are shown to an HR Manager and a Loan Approver. Line managers and the CXO do not see names. The list is sorted by name, never by amount.")));
	}

	showTotals(r) {
		if (r.owed == null) { this.card(__("Loans and advances owed"), __("There are too few people to show totals without pointing at someone.")); return; }
		this.card(null, __("As on {0}. Totals only: no names.", [frappe.datetime.str_to_user(r.as_on)])).appendChild(this.el("p", "", __("Owed today") + " " + this.money(r.owed)));
		const box = this.card(__("By company"));
		r.groups.forEach((g) => {
			const row = this.el("div", ""); row.style.cssText = "padding:8px 0;border-top:1px solid var(--border-color)";
			row.appendChild(this.el("div", "", g.label + (g.together ? ", " + __("together") : "")));
			row.appendChild(this.el("div", "text-muted", g.people + " " + __("people") + " · " + __("owed") + " " + this.money(g.owed)));
			box.appendChild(row);
		});
		if (r.merged) this.card(__("Why are some shown together?"), __("One of them has too few people to show on its own without pointing at someone. Alvora joins it with the next smallest, so nobody can work out a person's figure by subtracting."));
		this.main.appendChild(this.el("p", "text-muted", __("This page shows how much is owed, not who owes it. HR and finance see names.")));
	}
}
