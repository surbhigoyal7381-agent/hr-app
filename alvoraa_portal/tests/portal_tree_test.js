/* Drive the combined Objectives & KPIs view in jsdom against a real
   get_performance_tree payload: hierarchy, colour coding, filters, drag and
   drop, and the type-to-search combobox. */
const fs = require("fs");
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

// Follows the page's Jinja includes (slice 034 US-10, AC-37): the page
// itself is now a short list of includes, so reading it alone would give
// JSDOM a shell with none of the script this test exercises.
const html = readPortalSource(process.argv[2]);
const tree = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
let pass = 0, fail = 0;
const ok  = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };

const calls = [];
let detail = {};
function apiReply(url, body) {
  const m = /performance_api\.(\w+)|goals_api\.(\w+)/.exec(url) || [];
  const fn = m[1] || m[2] || "";
  calls.push({ fn, body });
  if (fn === "get_performance_tree") return tree;
  if (fn === "get_goal_detail") return detail;
  if (fn === "get_performance_context")
    return { employee_id: tree.employee_id, is_hr: !!tree.is_hr, is_manager: true,
             cycles: [{ name: "C1", cycle_name: "Cycle 1", status: "In Progress" }],
             active_cycle: { name: "C1" }, report_count: 2, max_rating: 5 };
  if (fn === "get_linkable_objectives")
    return (tree.flat_goals || []).map(g => ({ ...g, level: "Manager · " + g.employee_name }));
  if (fn === "relink_kpi") return { message: "moved", name: "K", individual_goal: "" };
  if (fn === "get_manageable_employees")
    return [{ name: tree.employee_id, employee_name: "Me", is_self: 1 }];
  return [];
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => Promise.resolve({
      ok: true, status: 200,
      json: () => Promise.resolve({ message: apiReply(String(url), opts && opts.body) }),
      text: () => Promise.resolve(""),
    });
    w.frappe = { csrf_token: "", call: () => Promise.resolve({ message: [] }) };
    w._version_number = "0";
    w.confirm = () => true;
    w.alert = () => {};
  },
});
const { window } = dom, doc = window.document;

const settle = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  await settle(400);

  // ── Render the tree ────────────────────────────────────────────────
  window.tvLoad();
  await settle(300);

  const body = doc.getElementById("tv-body");
  const goalRows = body.querySelectorAll(".tv-row.tv-goal, .tv-row.tv-goal-org");
  const kpiRows  = body.querySelectorAll(".tv-row.tv-kpi");
  goalRows.length ? ok(`tree rendered ${goalRows.length} objective rows`)
                  : bad("no objective rows rendered");
  kpiRows.length  ? ok(`tree rendered ${kpiRows.length} KPI rows`)
                  : bad("no KPI rows rendered");

  // ── Colour coding is distinct per type ─────────────────────────────
  const cs = el => window.getComputedStyle(el).borderLeftColor;
  const goalColour = goalRows.length ? cs(goalRows[0]) : "";
  const kpiColour  = kpiRows.length ? cs(kpiRows[0]) : "";
  (goalColour && kpiColour && goalColour !== kpiColour)
    ? ok(`left-border colours differ (objective ${goalColour} vs KPI ${kpiColour})`)
    : bad(`left-border colours not distinct: objective=${goalColour} kpi=${kpiColour}`);
  const orgRow = body.querySelector(".tv-row.tv-goal-org");
  orgRow ? ok(`organisational objective has its own colour (${cs(orgRow)})`)
         : bad("no organisational objective row found to colour");

  // ── Nesting: a KPI sits inside its objective's subtree ─────────────
  const nested = body.querySelector(".tv-children .tv-row.tv-kpi");
  nested ? ok("KPIs render nested under their objective")
         : bad("no KPI nested inside .tv-children");

  // ── Drag and drop ──────────────────────────────────────────────────
  const draggable = body.querySelector('.tv-row.tv-kpi[draggable="true"]');
  if (!draggable) { bad("no draggable KPI row"); }
  else {
    ok("KPI rows are draggable");
    const targetRow = body.querySelector(".tv-row[data-drop]");
    const dt = { data: {}, setData(k, v) { this.data[k] = v; }, getData(k) { return this.data[k]; } };
    draggable.dispatchEvent(Object.assign(new window.Event("dragstart", { bubbles: true }), { dataTransfer: dt }));
    draggable.classList.contains("tv-dragging")
      ? ok("dragstart marks the row as dragging") : bad("dragstart did not mark the row");

    const over = Object.assign(new window.Event("dragover", { bubbles: true, cancelable: true }), { dataTransfer: dt });
    targetRow.dispatchEvent(over);
    targetRow.classList.contains("tv-drop-target")
      ? ok("dragover highlights the drop target") : bad("dragover did not highlight the target");

    calls.length = 0;
    targetRow.dispatchEvent(Object.assign(new window.Event("drop", { bubbles: true, cancelable: true }), { dataTransfer: dt }));
    await settle(200);
    const relink = calls.find(c => c.fn === "relink_kpi");
    if (relink) {
      const sent = JSON.parse(relink.body || "{}");
      sent.individual_goal === targetRow.getAttribute("data-drop")
        ? ok(`drop calls relink_kpi with the target objective (${sent.individual_goal})`)
        : bad(`relink_kpi got the wrong objective: ${JSON.stringify(sent)}`);
    } else bad("drop did not call relink_kpi");
  }

  // ── Filters ────────────────────────────────────────────────────────
  calls.length = 0;
  window.tvSetShow("objectives");
  await settle(200);
  let sent = JSON.parse((calls.find(c => c.fn === "get_performance_tree") || {}).body || "{}");
  sent.show === "objectives" ? ok("Objectives filter sends show=objectives")
                             : bad("show filter not sent: " + JSON.stringify(sent));
  const afterObjOnly = doc.getElementById("tv-body").querySelectorAll(".tv-row.tv-kpi").length;
  afterObjOnly === 0 ? ok("Objectives-only hides every KPI row")
                     : bad(`Objectives-only still shows ${afterObjOnly} KPI rows`);

  doc.getElementById("tv-from").value = "2026-01-01";
  doc.getElementById("tv-to").value = "2026-12-31";
  doc.getElementById("tv-category").innerHTML = '<option value="Financial">Financial</option>';
  doc.getElementById("tv-category").value = "Financial";
  calls.length = 0;
  window.tvLoad();
  await settle(200);
  sent = JSON.parse((calls.find(c => c.fn === "get_performance_tree") || {}).body || "{}");
  (sent.date_from === "2026-01-01" && sent.date_to === "2026-12-31" && sent.category === "Financial")
    ? ok("date range and category reach the server")
    : bad("filters not sent: " + JSON.stringify(sent));

  window.tvSetShow("all"); await settle(200);
  window.tvSetView("list"); await settle(200);
  doc.getElementById("tvv-list").classList.contains("active")
    ? ok("view toggles to list") : bad("list view button not active");
  window.tvSetView("tree"); await settle(200);
  doc.getElementById("tv-body").querySelector(".tv-children")
    ? ok("view toggles back to hierarchy") : bad("hierarchy not restored");

  window.tvClearFilters(); await settle(200);
  (!doc.getElementById("tv-from").value && !doc.getElementById("tv-category").value)
    ? ok("Clear resets the filters") : bad("Clear did not reset filters");

  // ── Type-to-search combobox ────────────────────────────────────────
  window.pfOpenKpiModal();
  await settle(300);
  const search = doc.getElementById("pf-k-objective-search");
  const list = doc.getElementById("pf-k-objective-list");
  if (!search || !list) { bad("objective combobox missing"); }
  else {
    const first = (tree.flat_goals || [])[0];
    search.value = (first.goal_name || "").slice(0, 4);
    window.cbxFilter("pf-k-objective");
    const opts = list.querySelectorAll(".cbx-opt");
    opts.length > 1 ? ok(`typing filters objectives (${opts.length - 1} match “${search.value}”)`)
                    : bad("combobox produced no matches for a known prefix");
    search.value = "zzz-no-such-objective";
    window.cbxFilter("pf-k-objective");
    list.querySelector(".cbx-empty") ? ok("combobox reports when nothing matches")
                                     : bad("no empty state for an unmatched search");
    window.cbxPick("pf-k-objective", first.name);
    (doc.getElementById("pf-k-objective").value === first.name &&
     search.value === first.goal_name)
      ? ok("picking sets the hidden id and the visible label")
      : bad(`pick failed: id=${doc.getElementById("pf-k-objective").value} label=${search.value}`);
  }

  // ── ALV-748 (B3): a colleague's numbers outside your line arrive blank; say "Not shown", never draw 0% ──
  {
    const blank = (row, fields) => { row.numbers_hidden = 1; fields.forEach(f => { row[f] = null; }); };
    const goal = (tree.flat_goals || [])[0];
    const hiddenGoal = (function find(nodes) {
      for (const n of nodes || []) { if (n.name === goal.name) return n; const r = find(n.children); if (r) return r; }
    })(tree.roots);
    const hiddenKpi = (function find(nodes) {
      for (const n of nodes || []) { if ((n.kpis || []).length) return n.kpis[0]; const r = find(n.children); if (r) return r; }
    })(tree.roots) || (tree.unattached_kpis || [])[0];
    if (!hiddenGoal || !hiddenKpi) { bad("no objective or KPI row to hide in the fixture"); }
    else {
      blank(hiddenGoal, ["target_value", "actual_progress", "progress_pct", "trajectory", "status"]);
      blank(hiddenKpi, ["target_value", "actual_value", "attainment_pct", "trajectory", "status", "baseline_value", "weightage"]);
      window.tvLoad();
      await settle(300);
      const rowOf = sel => doc.getElementById("tv-body").querySelector(sel);
      const gRow = rowOf('.tv-row[data-drop="' + hiddenGoal.name + '"]');
      const kRow = rowOf('.tv-row[data-kpi="' + hiddenKpi.name + '"]');
      gRow && /Not shown/.test(gRow.querySelector(".tv-right").textContent) && !/%/.test(gRow.querySelector(".tv-right").textContent)
        ? ok("a hidden objective says Not shown and draws no percentage")
        : bad("hidden objective: " + (gRow ? gRow.querySelector(".tv-right").textContent : "row missing"));
      kRow && /Not shown/.test(kRow.querySelector(".tv-right").textContent) && !/%/.test(kRow.querySelector(".tv-right").textContent)
        ? ok("a hidden KPI says Not shown and draws no percentage")
        : bad("hidden KPI: " + (kRow ? kRow.querySelector(".tv-right").textContent : "row missing"));
      const why = /Shown only to this person, their manager and HR/g;
      gRow && (gRow.textContent.match(why) || []).length === 1 && !why.test(gRow.querySelector(".tv-right").textContent)
        ? ok("a hidden objective says why, once, as plain text beside its name") : bad("reason on the objective row: " + (gRow ? gRow.textContent : "row missing"));
      kRow && !(kRow.textContent.match(why) || []).length
        ? ok("a hidden KPI does not repeat the reason") : bad("the KPI row repeats the reason");
      gRow && !gRow.querySelector(".tv-bar") ? ok("a hidden objective draws no bar") : bad("a hidden objective still draws a bar");
      gRow && !/target/.test(gRow.querySelector(".tv-meta").textContent)
        ? ok("a hidden objective shows no target") : bad("a hidden objective still shows its target");
      hiddenGoal.target_value = 777;     // a goal held above you: the target comes through, the rest stays blank
      window.tvLoad();
      await settle(300);
      const gRow2 = rowOf('.tv-row[data-drop="' + hiddenGoal.name + '"]');
      gRow2 && /target 777/.test(gRow2.querySelector(".tv-meta").textContent) && /Not shown/.test(gRow2.querySelector(".tv-right").textContent) && !/%/.test(gRow2.querySelector(".tv-right").textContent)
        ? ok("a goal held above you shows its target in the tree and hides the rest") : bad("tree target above: " + (gRow2 ? gRow2.querySelector(".tv-meta").textContent : "row missing"));
      hiddenGoal.target_value = null;
    }
  }

  // ── ALV-748 (L1): the goal detail panel of a goal held above you says Not shown and draws no 0% ──
  {
    detail = {
      name: "G-L1", goal_name: "Manager objective", employee_name: "A Manager", unit: "Orders", numbers_hidden: 1,
      target_value: null, actual_progress: null, progress_pct: null, trajectory: null, status: null,
      start_date: "2026-01-01", end_date: "2026-12-31", evidence: [], child_goals: [],
      linked_kpis: [], contributors: [
        { employee: "E1", employee_name: "A Manager", avg_attainment: null,
          kpis: [{ name: "K1", kpi_name: "Manager measure", numbers_hidden: 1, target_value: null, actual_value: null, attainment_pct: null }] },
        { employee: "E2", employee_name: "Me", avg_attainment: 80,
          kpis: [{ name: "K2", kpi_name: "My measure", numbers_hidden: 0, target_value: 50, actual_value: 40, attainment_pct: 80 }] }],
    };
    window.gpOpenDetail("G-L1");
    await settle(300);
    const text = id => (doc.getElementById(id) || {}).textContent || "";
    ["gp-dp-progress-line", "gp-dp-target", "gp-dp-actual"].every(id => /Not shown/.test(text(id)))
      ? ok("a hidden goal's panel says Not shown for progress, target and actual") : bad("hidden panel: " + text("gp-dp-progress-line") + " | " + text("gp-dp-target"));
    !doc.getElementById("gp-dp-ring").innerHTML && !/%|null|NaN/.test(text("gp-dp-progress-line") + text("gp-dp-trajectory") + text("gp-dp-status"))
      ? ok("a hidden goal's panel draws no ring, no 0% and no status") : bad("hidden panel still draws a number");
    (text("gp-dp-trajectory").match(/Shown only to this person, their manager and HR/g) || []).length === 1
      ? ok("the panel says why the numbers are hidden, once") : bad("panel reason: " + text("gp-dp-trajectory"));
    detail = { ...detail, target_value: 100 };
    window.gpOpenDetail("G-L1");
    await settle(300);
    /100 Orders/.test(text("gp-dp-target")) && /Not shown/.test(text("gp-dp-actual")) && /Not shown/.test(text("gp-dp-progress-line"))
      ? ok("a goal held above you shows its target and hides the rest") : bad("target above: " + text("gp-dp-target") + " | " + text("gp-dp-actual"));
    detail = { ...detail, target_value: null };
    window.gpOpenDetail("G-L1");
    await settle(300);
    const contrib = text("gp-dp-contributors");
    /Manager measure/.test(contrib) && /Not shown/.test(contrib) && /My measure/.test(contrib) && /40\.00 \/ 50\.00/.test(contrib) && !/NaN|null/.test(contrib)
      ? ok("contributors: the other person's measure says Not shown, mine keeps its numbers") : bad("contributors: " + contrib);
    /Not shown/.test(text("gp-dp-evidence")) && !/No evidence/.test(text("gp-dp-evidence"))
      ? ok("a hidden goal's evidence area says Not shown, not 'No evidence submitted yet'") : bad("evidence area: " + text("gp-dp-evidence"));
    detail = { ...detail, numbers_hidden: 0, contributors: [], evidence: [{ evidence_type: "Manual Entry", value: 55, validation_status: "Approved" }] };
    window.gpOpenDetail("G-L1");
    await settle(300);
    /55/.test(text("gp-dp-evidence")) ? ok("a goal you may read shows its evidence value") : bad("evidence value missing: " + text("gp-dp-evidence"));
    window.gpCloseDetail();
  }

  // ── Weight units ───────────────────────────────────────────────────
  const units = Array.from(doc.querySelectorAll("#pf-k-unit option")).map(o => o.textContent);
  const weights = ["Grams", "Kilograms", "Quintals", "Tonnes", "Pounds"];
  weights.every(u => units.includes(u))
    ? ok("weight units present: " + weights.join(", "))
    : bad("missing weight units; have: " + units.join(", "));

  console.log(`### tree DOM test: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
