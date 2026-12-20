/* Slice 188: the marks on the attendance month, and asking to waive them. Prefix: wv.

   The server decides everything. `month()` carries `waivers` (the marks of each judged day and the state of
   each request) and the screen only draws it; a hidden button is not a permission, and every press asks the
   server again. This file draws, sends the four calls below and shows the server's own sentences. It keeps
   nothing in the browser: no storage, no timer. Every word a person typed or the server sent reaches the page
   through esc(), never as markup.

   Loaded after portal.js, whose top-level names it uses (esc, drT, acState, acLoad, acPaint, EV, evInit,
   evPaint, evFileId, evOpen, AP, apLoad). A tenant with no enabled pay rule set gets no `waivers` key, so
   every function here returns nothing for it. */
(function () {
  "use strict";
  var API = "alvoraa_portal.attendance_waiver.";
  var S = {form: null, confirm: null, sending: false, told: {}, card: null};

  function T(text, args) { return typeof drT === "function" ? drT(text, args) : String(text); }
  function h(s) { return esc(s); }
  function W() { return acState && acState.data && acState.data.waivers ? acState.data.waivers : null; }
  function dayData(x) { var w = W(); return w && x ? w.days[x.date] || null : null; }
  function plural(n, one, many) { return T(n === 1 ? one : many, [n]); }
  function reds(n) { return plural(n, "{0} red", "{0} reds"); }
  function quarters(n) { return plural(n, "{0} quarter lost", "{0} quarters lost"); }
  function charge(r, q) {
    var bits = [];
    if (r) bits.push(reds(r));
    if (q) bits.push(quarters(q));
    return bits.join(" \u00b7 ");
  }
  function dayName(iso) { return typeof acFullDay === "function" ? acFullDay(iso) : iso; }
  function shortDay(iso) { return typeof fmtDate === "function" ? fmtDate(iso).replace(/ \d{4}$/, "") : iso; }
  function firstName() { var n = acState.data && acState.data.employee_name || ""; return n.split(" ")[0] || T("the employee"); }
  function cap1(t) { t = String(t); return t.charAt(0).toUpperCase() + t.slice(1); }
  function fullName() { return acState.data && acState.data.employee_name || T("the employee"); }
  function viewLink(name, label) {
    return '<button type="button" class="ev-link" data-evopen="waiver" data-name="' + h(name) + '">' + h(T(label || "View full size")) + "</button>";
  }
  function mk(cls, sym, words) {
    return '<span class="wv-mk ' + cls + '"><span aria-hidden="true">' + sym + "</span>" + h(words) + "</span>";
  }

  /* ── the chips on a day ─────────────────────────────────────────────── */
  function chips(x) {
    var d = dayData(x);
    if (!d) return "";
    var out = "";
    if (d.reds) out += mk("red", "\u25cf ", reds(d.reds));
    if (d.quarters) out += mk("qtr", "\u25d4 ", quarters(d.quarters));
    if (d.greens) out += mk("grn", "\u2713 ", plural(d.greens, "{0} green", "{0} greens"));
    var q = d.request;
    if (q) {
      if (q.status === "Waived") out += mk("wv", "\u21ba ", T("Waived"));
      else if (q.status === "Waiting" && !q.closed) out += mk("wait", "\u2026 ", T("Waiting for the approver"));
      else if (q.status === "Waiting" && q.closed) out += mk("", "", T("Closed, no answer"));
      else if (q.status === "Declined") out += mk("", "", T("Not waived"));
    }
    return out ? '<span class="wv-mks">' + out + "</span>" : "";
  }

  /* ── the line above the month ───────────────────────────────────────── */
  function monthLine(d) {
    var w = d && d.waivers;
    if (!w) return "";
    var t = w.totals, m = T(AC_MONTHS[d.month - 1]);
    var bits = "";
    if (t.reds) bits += mk("red", "\u25cf ", reds(t.reds));
    if (t.quarters) bits += mk("qtr", "\u25d4 ", quarters(t.quarters));
    if (t.greens) bits += mk("grn", "\u2713 ", plural(t.greens, "{0} green", "{0} greens"));
    if (t.waived_days) bits += mk("wv", "\u21ba ", plural(t.waived_days, "{0} day waived", "{0} days waived"));
    var head = d.is_self ? T("Your marks in {0}:", [m]) : T("Marks in {0}:", [m]);
    var l1 = bits ? head + " " + bits : h(T("No marks this month yet."));
    return '<div class="wv-mline" id="wv-mline"><div class="l1">' + (bits ? h(head) + " " + bits : l1) + "</div>"
      + (bits && (w.free_reds || t.quarters) ? '<div class="l2">'
        + h((w.free_reds ? T("The first {0} reds each month are free.", [w.free_reds]) + " " : "")
          + T("A lost quarter is a quarter of a day's pay.")) + "</div>" : "") + "</div>";
  }

  /* ── the day panel ──────────────────────────────────────────────────── */
  function marksSection(x, d) {
    if (!d.reds && !d.quarters && !d.greens && !d.request) return "";
    var gone = d.request && d.request.status === "Waived";
    var rr = gone ? d.request.charged_reds : d.reds, qq = gone ? d.request.charged_quarters : d.quarters;
    var rows = "";
    if (rr) rows += '<div class="wv-mrow' + (gone ? " gone" : "") + '">' + mk("red", "\u25cf ", reds(rr)) + "<p>"
      + h(T("Counts toward your reds for the month.") + (acState.data.waivers.free_reds
        ? " " + T("The first {0} each month are free.", [acState.data.waivers.free_reds]) : "")) + "</p></div>";
    if (qq) rows += '<div class="wv-mrow' + (gone ? " gone" : "") + '">' + mk("qtr", "\u25d4 ", quarters(qq)) + "<p>"
      + h(T("A quarter of a day's pay is taken off for each one.")) + "</p></div>";
    if (d.greens) rows += '<div class="wv-mrow">' + mk("grn", "\u2713 ", plural(d.greens, "{0} green", "{0} greens")) + "<p>"
      + h(T("Earned for this day. Green marks cannot be waived.")) + "</p></div>";
    if (gone && d.reds) rows += '<div class="wv-mrow">' + mk("red", "\u25cf ", reds(d.reds)) + "<p>"
      + h(T("Counts toward your reds for the month.")) + "</p></div>";
    if (gone && d.quarters) rows += '<div class="wv-mrow">' + mk("qtr", "\u25d4 ", quarters(d.quarters)) + "<p>"
      + h(T("A quarter of a day's pay is taken off for each one.")) + "</p></div>";
    if (gone) rows += '<div class="wv-mrow">' + mk("wv", "\u21ba ", T("Waived")) + "<p>"
      + h(T("These marks were removed by a waive-off. The record keeps what was charged.")) + "</p></div>";
    return '<section class="wv-sec" aria-labelledby="wv-m-' + h(x.date) + '"><h3 id="wv-m-' + h(x.date) + '">'
      + h(T("Marks on this day")) + "</h3>" + rows + "</section>";
  }

  function box(cls, title, lines, acts) {
    return '<div class="wv-box ' + cls + '" role="status"><h3>' + h(title) + "</h3>"
      + lines.map(function (l) { return "<p>" + h(l) + "</p>"; }).join("")
      + (acts ? '<div class="wv-acts">' + acts + "</div>" : "") + "</div>";
  }
  function btn(act, label, cls, extra) {
    return '<button type="button" class="btn ' + (cls || "btn-outline") + ' wv-rowbtn" data-wv="' + act + '"' + (extra || "") + ">" + h(T(label)) + "</button>";
  }

  function requestBox(x, d) {
    var q = d.request, name = q.name, own = acState.data.is_self, first = firstName();
    var c = charge(q.charged_reds, q.charged_quarters);
    var who = W().approver || T("the approver");
    if (!q.readable) {
      if (q.status === "Waived") return box("ok", T("Waived"), [T("A waive-off was approved for this day. Pay for the month is worked out without these marks.")]);
      return box("wait", T("A waive-off was asked"), [
        T("{0} asked on {1} to waive {2}. You do not need to do anything.", [first, shortDay(q.asked_on), c]),
        T("The approver decides. The reason and the file are seen only by the approver, HR and the person who raised it.")]);
    }
    var mine = q.mine && !own;       /* a manager or HR who raised it for the person */
    var mineLine = mine && q.reason != null
      ? "<p>" + h(T("Your reason:")) + " \u201c" + h(q.reason) + "\u201d \u00b7 " + h(T("Proof attached")) + " \u00b7 " + viewLink(name) + "</p>" : "";
    if (q.status === "Waived") {
      return '<div class="wv-box ok" role="status"><h3>' + h(T("Waived")) + "</h3>"
        + "<p>" + h(T("Approved by {0} on {1}.", [q.decided_by_name, shortDay(q.decided_on)])) + "</p>"
        + "<p>" + h(T("These marks were removed: {0}.", [c])) + "</p>" + mineLine + "</div>";
    }
    if (q.status === "Declined") {
      return box("bad", T("Not waived"), [
        T("{0} said: \u201c{1}\u201d", [q.decided_by_name, q.decline_reason || ""]),
        own ? T("You cannot ask again for this day.") : T("A waive-off cannot be asked for this day again.")]);
    }
    if (q.status === "Pay Worked Out") {
      return box("bad", T("Pay already worked out"), [
        T("Pay for this month was worked out before the request was decided, so nothing changed. HR has been told.")]);
    }
    if (q.closed) {
      return box("bad", T("Closed, no answer"), [
        q.closed === "left" ? T("The request closed because the person left or moved. Nothing was waived.")
          : T("Nobody decided by {0}, so nothing was waived.", [shortDay(q.cutoff)]),
        T("If you still think it was not fair, ask HR.")]);
    }
    /* Waiting. The raiser, the person and HR may read it; the person or the raiser may withdraw it. */
    var title = mine ? T("You raised a waive-off for {0}", [first]) : T("Waiting for the approver");
    var lines = [];
    if (mine) {
      lines.push(T("You raised this on {0}. {1} decides. You will be told the answer.", [shortDay(q.asked_on), cap1(who)]));
    } else if (q.raised_as === "Employee") {
      lines.push(T("Asked on {0} to waive {1}. If nobody answers by {2}, the request closes and nothing is waived.",
        [shortDay(q.asked_on), c, shortDay(q.cutoff)]));
    } else {
      lines.push(T("{0} raised this for you on {1}, to waive {2}. If nobody answers by {3}, the request closes and nothing is waived.",
        [q.by_name, shortDay(q.asked_on), c, shortDay(q.cutoff)]) + (own ? " " + T("If you do not want it, you can withdraw it.") : ""));
    }
    var acts = "";
    if (q.can_withdraw) {
      if (S.confirm === name) {
        lines.push(own ? T("Withdraw this request? The red and the quarter stay. You can ask again until {0}.", [shortDay(q.cutoff)])
          : T("Withdraw this request? The red and the quarter stay. {0} will be told. You can raise it again until {1}.", [first, shortDay(q.cutoff)]));
        acts = btn("withdraw-go", "Withdraw", "btn-primary", ' data-name="' + h(name) + '"') + btn("withdraw-keep", "Keep waiting");
      } else acts = btn("withdraw", "Withdraw request", "btn-outline", ' data-name="' + h(name) + '"');
    }
    var proof = own
      ? "<p>" + h(T("Your reason:")) + " \u201c" + h(q.reason || "") + "\u201d \u00b7 " + h(T("Proof attached")) + " \u00b7 " + viewLink(name) + "</p>"
      : mineLine;
    return '<div class="wv-box wait" role="status"><h3>' + h(title) + "</h3>"
      + lines.map(function (l) { return "<p>" + h(l) + "</p>"; }).join("") + proof
      + (acts ? '<div class="wv-acts">' + acts + "</div>" : "") + "</div>";
  }

  /* HR's record of one request, as the prototype's hrBlock draws it (AC-132). Only HR in scope has it. */
  function hrBlock(x, d) {
    var q = d.request, w = W();
    if (!q || !q.readable || w.as !== "HR") return "";
    var st = q.closed ? T("Closed, no answer at the cut-off")
      : {"Waiting": T("Waiting for the approver"), "Waived": T("Waived"), "Declined": T("Declined"),
         "Pay Worked Out": T("Approved, but pay was already worked out. Nothing was changed.")}[q.status] || q.status;
    var c = charge(q.charged_reds, q.charged_quarters), name = fullName();
    function row(label, html) { return "<dt>" + h(label) + "</dt><dd>" + html + "</dd>"; }
    var raised = (q.raised_as === "Employee" ? h(name) : h(q.by_name) + ", " + h(T("for {0}", [name]))) + ", " + h(shortDay(q.asked_on));
    var out = row(T("Raised by"), raised)
      + row(T("Charged by the engine"), h(q.charged_why || c))
      + row(T("Reason"), h(q.reason || ""))
      + row(T("Proof"), h(T("1 file")) + " \u00b7 " + viewLink(q.name, "View"))
      + row(T("Status"), h(st));
    if (q.status === "Waived") {
      out += row(T("Approved by"), h(q.decided_by_name + ", " + shortDay(q.decided_on)))
        + row(T("Now on the day"), h(T("{0} (was {1})", [reds(d.reds || 0) + " \u00b7 " + quarters(d.quarters || 0), c])));
    } else if (q.status === "Declined") {
      out += row(T("Declined by"), h(q.decided_by_name + ", " + shortDay(q.decided_on) + ". ") + "\u201c" + h(q.decline_reason || "") + "\u201d")
        + row(T("Marks on the day"), h(T("Unchanged")));
    }
    return '<section class="wv-sec" aria-labelledby="wv-hr-' + h(x.date) + '"><h3 id="wv-hr-' + h(x.date) + '">'
      + h(T("Waive-off record (audit trail)")) + '</h3><dl class="wv-kv">' + out + "</dl><p class=\"wv-help\">"
      + h(T("Openings are recorded, once a day per person.")) + "</p></section>";
  }

  function askBox(x, d) {
    var a = d.ask, w = W(), own = acState.data.is_self;
    if (a.why === "green") return box("", T("Nothing to waive on this day."), [T("Green marks are good for you and are never charged.")]);
    if (a.why === "no_approver") return box("", T("A waive-off cannot be asked here yet"), [T("Nobody has been set up to decide waive-offs at your company yet. Ask HR about this day.")]);
    if (a.why === "paid") return box("bad", T("Pay already worked out"), [T("Pay for this month is already worked out, so a waive-off cannot be asked here. Ask HR about this day.")]);
    if (a.why === "late") return box("bad", T("Too late to ask"), [T("The last day to ask for this day was {0}. Ask HR.", [shortDay(a.last_day)])]);
    if (!a.ok) return "";
    var who = w.approver || T("the approver");
    if (S.form && S.form.date === x.date) return formHtml(x, d);
    if (own) {
      return '<div class="wv-sec"><h3>' + h(T("What is wrong with this day?")) + "</h3>"
        + '<div class="wv-path"><div><b>' + h(T("A punch is missing or wrong")) + "</b><span>"
        + h(T("Fix the punch. The day is worked out again, and the red may go away by itself.")) + "</span></div>"
        + btn("fix", "Fix a punch", "btn-outline", ' data-date="' + h(x.date) + '"') + "</div>"
        + '<div class="wv-path"><div><b>' + h(T("My punches are right, but this was not fair")) + "</b><span>"
        + h(T("Ask {0} to waive it. A waive-off puts the quarter's pay back and removes the red. You need proof. You can ask until {1}.", [who, shortDay(a.last_day)]))
        + "</span></div>" + btn("ask", "Ask to waive this", "btn-primary", ' data-date="' + h(x.date) + '"') + "</div></div>";
    }
    var care = w.as === "Manager" ? T("{0} is in your direct team.", [firstName()]) + " " : "";
    return '<div class="wv-sec"><div class="wv-path"><div><b>' + h(T("Raise a waive-off for {0}", [firstName()])) + "</b><span>"
      + h(care + T("Use this if the punches are right but the red or the quarter was not fair. You write the reason and attach proof. {0} decides. You can raise it until {1}.",
        [cap1(who), shortDay(a.last_day)])) + "</span></div>"
      + btn("ask", T("Raise for {0}", [firstName()]), "btn-primary", ' data-date="' + h(x.date) + '"') + "</div></div>";
  }

  function formHtml(x, d) {
    var a = d.ask, own = acState.data.is_self, who = W().approver || T("the approver"), f = S.form;
    var errs = f.errors || [];
    return '<form class="wv-form wv-sec" id="wv-form" aria-labelledby="wv-form-t" novalidate>'
      + '<h3 id="wv-form-t" tabindex="-1">' + h(own ? T("Ask to waive {0}", [dayName(x.date)]) : T("Raise a waive-off for {0}", [firstName()])) + "</h3>"
      + '<div class="wv-box"><p><b>' + h(T("What would be waived:")) + "</b> " + h(charge(d.reds, d.quarters)) + "</p><p>"
      + h(own ? T("A lost quarter is a quarter of a day's pay. If it is waived, that pay is put back and the red is removed. Your hours and Present do not change.")
              : T("A lost quarter is a quarter of a day's pay. If {0} waives it, that pay is put back and the red is removed. {1} will be told you raised this, and can follow it or withdraw it. You cannot decide it.",
                  [who, firstName()])) + "</p></div>"
      + '<label class="wv-lab" for="wv-reason">' + h(own ? T("Why was this not fair?") : T("Why was this not fair to {0}?", [firstName()]))
      + ' <span class="wv-req">' + h(T("Required")) + "</span></label>"
      + '<textarea id="wv-reason" maxlength="500"' + (errs.indexOf("reason") >= 0 ? ' class="bad" aria-invalid="true"' : "")
      + ' placeholder="' + h(T("For example: the road was closed. A line or two is enough.")) + '">' + h(f.reason || "") + "</textarea>"
      + '<div class="ev-block" id="wv-file"></div>'
      + '<div class="wv-err" id="wv-err" role="alert" tabindex="-1"' + (errs.length ? "" : " hidden") + ">"
      + errs.filter(function (e) { return e !== "reason" && e !== "file"; }).concat(
          errs.indexOf("reason") >= 0 ? [T("Say in a line what happened.")] : [],
          errs.indexOf("file") >= 0 ? [own ? T("Proof is needed. Attach one photo or PDF, or ask HR to raise it for you.") : T("Proof is needed. Attach one photo or PDF.")] : [])
        .map(function (e) { return "<span>" + h(e) + "</span>"; }).join("") + "</div>"
      + '<div class="wv-bar"><div class="sum">' + h(charge(d.reds, d.quarters)) + "</div>"
      + btn("cancel", "Cancel", "btn-outline") + btn("send", f.lost ? "Try again" : (own ? T("Send to {0}", [who]) : T("Raise for {0}", [firstName()])),
        "btn-primary", f.busy ? " disabled" : "") + "</div></form>";
  }

  function panel(x) {
    var d = dayData(x);
    if (!d) return "";
    setTimeout(after, 0);
    var html = marksSection(x, d);
    if (d.request) html += requestBox(x, d) + hrBlock(x, d);
    else if (d.ask) html += askBox(x, d);
    return html;
  }

  /* After a paint: draw the proof block again (a repaint wipes it), keep what was typed, and for a request
     that closed by the calendar ask the server once, so the person is told on this visit. */
  function after() {
    var w = W();
    if (!w) return;
    if (S.form && document.getElementById("wv-file")) {
      var st = EV["wv-file"];
      if (!st || st.date !== S.form.date) { evInit("wv-file", "waiver", {required: true, who: acState.data.is_self ? "" : firstName()}); EV["wv-file"].date = S.form.date; }
      else evPaint("wv-file", st.fileId ? "attached" : "empty");
    }
    var ta = document.getElementById("wv-reason");
    if (ta && !ta._wv) { ta._wv = 1; ta.addEventListener("input", function () { if (S.form) S.form.reason = ta.value; }); }
    Object.keys(w.days).forEach(function (date) {
      var q = w.days[date].request;
      if (q && q.closed && q.readable && !S.told[q.name]) {
        S.told[q.name] = 1;
        window.gpFetch(API + "waivers", {name: q.name}).then(function () {}, function () {});
      }
    });
  }

  /* ── what the buttons send ──────────────────────────────────────────── */
  function sayErr(msg) {
    var box = document.getElementById("wv-err");
    if (!box) { toast(msg, "err"); return; }
    box.innerHTML = "<span>" + h(msg) + "</span>";
    box.hidden = false;
    box.focus();
    if (box.scrollIntoView) box.scrollIntoView({block: "center"});   /* the send bar and tab bar are fixed over the page */
  }
  function reload() { return acLoad(); }

  function send() {
    var f = S.form, d = acState.data;
    if (!f || S.sending) return;
    var ta = document.getElementById("wv-reason");
    f.reason = ta ? ta.value : f.reason;
    var errs = [];
    if (!String(f.reason || "").trim()) errs.push("reason");
    if (!window.evFileId("wv-file")) errs.push("file");
    if (errs.length) {
      var st = EV["wv-file"] || {};
      f.errors = errs;
      acPaint();
      if (errs.indexOf("file") >= 0 && (st.state === "sending" || st.state === "shrinking")) {
        sayErr(T("Wait for the picture to finish sending, then press Send again."));
      } else { var b = document.getElementById("wv-err"); if (b) { b.focus(); if (b.scrollIntoView) b.scrollIntoView({block: "center"}); } }
      return;
    }
    S.sending = true; f.busy = true; f.errors = [];
    var who = W().approver || T("the approver");
    window.gpFetch(API + "raise_waiver", {employee: d.employee, date: f.date, reason: String(f.reason).trim(),
                                          file_id: window.evFileId("wv-file")}).then(function () {
      S.sending = false; S.form = null; delete EV["wv-file"];
      toast(d.is_self ? T("Sent to {0}. Nothing changes until they decide.", [who])
                      : T("Raised. {0} will be told and can follow it.", [firstName()]), "ok");
      return reload();
    }, function (e) {
      S.sending = false; f.busy = false;
      if (e && (e.kind === "offline" || e.kind === "network" || e.kind === "timeout")) {
        f.lost = true;
        acPaint();
        sayErr(T("Not yet sent. Your words and your file are kept on this phone. Check your connection and press Try again."));
        return;
      }
      acPaint();
      sayErr((e && e.message) || T("The request could not be sent. Nothing was changed."));
    });
  }

  function withdraw(name) {
    window.gpFetch(API + "withdraw_waiver", {name: name}).then(function () {
      S.confirm = null; toast(T("Withdrawn. The marks stay as they were."), "ok"); return reload();
    }, function (e) { S.confirm = null; toast((e && e.message) || T("Could not withdraw. Nothing was changed."), "err"); reload(); });
  }

  /* ── the approver's card ────────────────────────────────────────────── */
  function closeCard() {
    var el = document.getElementById("wv-sheet");
    if (el) el.remove();
    S.card = null;
  }
  function paintCard(msg) {
    var c = S.card && S.card.data, el = document.getElementById("wv-sheet");
    if (!c || !el) return;
    var first = (c.employee_name || "").split(" ")[0];
    var own = S.card.declining;
    el.firstChild.innerHTML = '<div class="wv-card" id="wv-card"><h2 id="wv-sh-t" tabindex="-1">' + h(T("Waive-off request")) + "</h2>"
      + '<dl class="wv-kv"><dt>' + h(T("Person")) + "</dt><dd>" + h(c.employee_name) + "</dd>"
      + "<dt>" + h(T("Day")) + "</dt><dd>" + h(dayName(c.attendance_date)) + "</dd>"
      + "<dt>" + h(T("Charged")) + "</dt><dd>" + h(charge(c.charged_reds, c.charged_quarters)) + "</dd>"
      + "<dt>" + h(T("The engine said")) + "</dt><dd>" + h(c.charged_why || "") + "</dd>"
      + "<dt>" + h(T("Raised by")) + "</dt><dd>" + h(c.raised_by_name) + " (" + h(c.raised_as) + ")</dd>"
      + "<dt>" + h(T("Asked")) + "</dt><dd>" + h(shortDay(c.asked_on)) + "</dd>"
      + "<dt>" + h(T("Closes")) + "</dt><dd>" + h(T("{0} if nobody decides", [shortDay(c.cutoff_date)])) + "</dd></dl>"
      + '<div class="wv-box"><p><b>' + h(T("What approving does:")) + "</b> "
      + h(T("removes the {0} for this day and puts a quarter of a day's pay back (if a quarter is lost). Hours and Present do not change. It cannot be undone from this page.", [charge(c.charged_reds, c.charged_quarters)])) + "</p></div>"
      + '<div class="wv-sec"><h3>' + h(T("The reason")) + "</h3><p>\u201c" + h(c.reason) + "\u201d</p></div>"
      + '<div class="wv-sec"><h3>' + h(T("Proof")) + "</h3>"
      + (c.has_file ? '<button type="button" class="btn btn-outline wv-rowbtn" data-wv="view" data-name="' + h(c.name) + '">' + h(T("View full size")) + "</button>"
        : "<p>" + h(T("No file is attached.")) + "</p>")
      + '<div class="wv-err" id="wv-view-err" role="alert" hidden></div></div>'
      + (c.can_decide && c.status === "Waiting" && !c.closed ? decisionHtml(c, first, own) : closedLine(c))
      + '<div class="wv-err" id="wv-card-err" role="alert" tabindex="-1"' + (msg ? "" : " hidden") + ">" + (msg ? "<span>" + h(msg) + "</span>" : "") + "</div>"
      + '<div class="wv-acts">' + btn("card-close", "Close", "btn-outline") + "</div></div>";
    var hd = document.getElementById("wv-sh-t");
    if (hd) hd.focus();
  }
  function closedLine(c) {
    if (c.status !== "Waiting") return '<div class="wv-box"><p>' + h(T("Already decided. Nothing is left for you to do.")) + "</p></div>";
    if (c.closed) return '<div class="wv-box"><p>' + h(T("This request has closed. Nothing is left for you to do.")) + "</p></div>";
    return '<div class="wv-box"><p>' + h(T("This request is about you, or you raised it. Someone else must decide it.")) + "</p></div>";
  }
  function decisionHtml(c, first, declining) {
    if (declining) {
      return '<div class="wv-sec"><label class="wv-lab" for="wv-why">' + h(T("Tell {0} why. They will read this.", [first]))
        + ' <span class="wv-req">' + h(T("Required")) + '</span></label><textarea id="wv-why" maxlength="500"></textarea>'
        + '<div class="wv-acts">' + btn("decline-back", "Back", "btn-outline") + btn("decline-go", "Decline and send reason", "btn-primary") + "</div></div>";
    }
    return '<div class="wv-chk"><input type="checkbox" id="wv-tick"><label for="wv-tick">' + h(T("I have looked at the file")) + "</label></div>"
      + '<div class="wv-acts">' + btn("decline", "Decline", "btn-outline") + btn("approve", "Verify and approve", "btn-primary") + "</div>";
  }
  function openCard(r) {
    closeCard();
    var sheet = document.createElement("div");
    sheet.className = "wv-sheet"; sheet.id = "wv-sheet";
    sheet.setAttribute("role", "dialog"); sheet.setAttribute("aria-modal", "true"); sheet.setAttribute("aria-labelledby", "wv-sh-t");
    sheet.innerHTML = "<div><p>" + h(T("Loading\u2026")) + "</p></div>";
    document.body.appendChild(sheet);
    S.card = {name: r.name, data: null, declining: false, pressedView: false};
    window.gpFetch(API + "waivers", {name: r.name}).then(function (c) {
      if (!S.card) return;
      S.card.data = c; paintCard(); refreshBadges();
    }, function (e) {
      if (!S.card) return;
      sheet.firstChild.innerHTML = '<div class="wv-err" role="alert">' + h((e && e.message) || T("The request could not be opened. Check your connection and try again.")) + "</div>"
        + '<div class="wv-acts">' + btn("card-close", "Close", "btn-outline") + "</div>";
    });
  }
  function decide(approve) {
    var c = S.card && S.card.data;
    if (!c) return;
    var args = {name: c.name, approve: approve ? 1 : 0};
    if (approve) {
      var tick = document.getElementById("wv-tick");
      if (!S.card.pressedView && !c.opened) return paintCard(T("Open the file first (View full size), then tick the box."));
      if (!tick || !tick.checked) return paintCard(T("Tick \"I have looked at the file\" first."));
    } else {
      var why = document.getElementById("wv-why");
      args.decline_reason = why ? why.value.trim() : "";
      if (!args.decline_reason) return sayCard(T("Say why, in a line. Without a reason the person cannot understand the answer."));
    }
    window.gpFetch(API + "decide_waiver", args).then(function (out) {
      if (out && out.message) { paintCard(); sayCard(out.message); afterDecision(); return; }
      toast(approve ? T("Waived. The marks are removed.") : T("Declined. {0} will be told.", [(c.employee_name || "").split(" ")[0]]), "ok");
      closeCard(); afterDecision();
    }, function (e) { sayCard((e && e.message) || T("Could not save. Nothing was changed.")); afterDecision(); });
  }
  function refreshBadges() {      /* the bell and the Approvals count are read again, so neither waits for a reload */
    if (window.HM && window.ntBellBoot) { HM.askedNotes = 0; HM.askedPend = 0; window.ntBellBoot(); }
  }
  function afterDecision() { refreshBadges(); if (typeof apLoad === "function" && window.AP && hmEl("ap-body")) apLoad(); }
  function sayCard(msg) {
    var b = document.getElementById("wv-card-err");
    if (!b) return;
    b.innerHTML = "<span>" + h(msg) + "</span>"; b.hidden = false; b.focus();
  }

  /* ── one delegated handler; nothing a person typed ever picks what runs ── */
  document.addEventListener("click", function (e) {
    var t = e.target && e.target.closest ? e.target.closest("[data-wv]") : null;
    if (!t) return;
    var act = t.getAttribute("data-wv"), date = t.getAttribute("data-date"), name = t.getAttribute("data-name");
    if (act === "ask") { S.form = {date: date, reason: "", errors: []}; delete EV["wv-file"]; acPaint(); var f = document.getElementById("wv-form-t"); if (f) f.focus(); }
    else if (act === "fix") { var p = document.getElementById("pfx-" + date); if (p && p.scrollIntoView) p.scrollIntoView({block: "start"}); }
    else if (act === "cancel") { S.form = null; delete EV["wv-file"]; acPaint(); }
    else if (act === "send") { e.preventDefault(); send(); }
    else if (act === "withdraw") { S.confirm = name; acPaint(); }
    else if (act === "withdraw-keep") { S.confirm = null; acPaint(); }
    else if (act === "withdraw-go") { withdraw(name); }
    else if (act === "view") {
      S.card.pressedView = true;
      var er = document.getElementById("wv-view-err");
      if (er) er.hidden = true;
      var ce = document.getElementById("wv-card-err");
      if (ce) ce.hidden = true;
      evOpen("waiver", name, t, "#wv-sheet", function () {
        S.card.pressedView = false;
        if (er) { er.textContent = T("The file could not be opened. Check your connection and press View full size again. If it still will not open, decline and ask for it to be sent again."); er.hidden = false; }
      });
    }
    else if (act === "approve") decide(true);
    else if (act === "decline") { S.card.declining = true; paintCard(); }
    else if (act === "decline-back") { S.card.declining = false; paintCard(); }
    else if (act === "decline-go") decide(false);
    else if (act === "card-close") closeCard();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && S.card) closeCard(); });

  window.wv = {chips: chips, monthLine: monthLine, panel: panel, openCard: openCard, state: S};
})();
