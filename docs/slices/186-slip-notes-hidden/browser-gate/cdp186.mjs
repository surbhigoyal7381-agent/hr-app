import { spawn } from "node:child_process";
import fs from "node:fs";
const S = process.env.GATE_DIR; // folder holding gate186.json (user names, password, slip names) and shots186/
const cfg = JSON.parse(fs.readFileSync(S + "/gate186.json"));
const BASE = "http://127.0.0.1:18186";
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function run(label, user, slip, port, throttle) {
  const dir = fs.mkdtempSync("/private/tmp/claude-501/s/491756322270/scratchpad/chrome-");
  const proc = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, "--no-first-run",
    "--window-size=1280,1400", "--disable-gpu", "--no-sandbox", "about:blank"], { stdio: "ignore" });
  let targets;
  for (let i = 0; i < 50; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); if (targets.find((t) => t.type === "page")) break; } catch {} await sleep(200); }
  const t = targets.find((x) => x.type === "page");
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0; const pending = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
  const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); return r.result?.result?.value; };
  await send("Page.enable"); await send("Network.enable"); await send("Runtime.enable");
  await send("Page.navigate", { url: BASE + "/login" }); await sleep(3000);
  const login = await ev(`fetch('/api/method/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({usr:${JSON.stringify(user)},pwd:${JSON.stringify(cfg.pw)}})}).then(r=>r.status)`);
  // sampler injected on every new document: one sample per animation frame
  await send("Page.addScriptToEvaluateOnNewDocument", { source: `
    window.__s = []; const t0 = performance.now();
    const vis = (e) => !!e && e.getClientRects().length > 0;
    function tick() {
      const f = document.querySelector('.form-footer'); const cb = document.querySelector('.comment-box');
      const hint = document.querySelector('.alvoraa-slip-notes-hint');
      const head = Array.from(document.querySelectorAll('.form-footer .timeline-head, .form-footer h4, .form-footer .form-footer-title')).filter(vis).map(e=>e.textContent.trim());
      const doc = window.cur_frm && cur_frm.doc && cur_frm.doc.name;
      const formShown = vis(document.querySelector('.form-layout'));
      window.__s.push({t: Math.round(performance.now()-t0), doc: !!doc, formShown, footerVisible: vis(f), commentBox: vis(cb), hint: vis(hint), hintText: hint ? hint.textContent : null, head});
      requestAnimationFrame(tick);
    } requestAnimationFrame(tick);` });
  if (throttle) {
    await send("Network.emulateNetworkConditions", { offline: false, latency: 600, downloadThroughput: 120 * 1024, uploadThroughput: 60 * 1024 });
    await send("Emulation.setCPUThrottlingRate", { rate: 6 });
  }
  const shots = [];
  await send("Page.navigate", { url: `${BASE}/app/salary-slip/${slip}` });
  const start = Date.now();
  let n = 0;
  while (Date.now() - start < (throttle ? 60000 : 20000)) {
    await sleep(throttle ? 1500 : 800);
    const st = await ev(`(function(){const s=window.__s||[];const l=s[s.length-1]||{};return JSON.stringify({formShown:l.formShown,doc:l.doc})})()`);
    if (st) { const o = JSON.parse(st); if (o.formShown && o.doc) { n++; if (n >= (throttle ? 4 : 3)) break; } }
    if (throttle && n === 0 && Date.now() - start > 3000 && shots.length < 6) {
      const sh = await send("Page.captureScreenshot", { format: "png" }); const p = `${S}/shots186/${label}-mid${shots.length}.png`; fs.writeFileSync(p, Buffer.from(sh.result.data, "base64")); shots.push(p);
    }
  }
  await sleep(2500);
  const sh = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
  const p = `${S}/shots186/${label}-final.png`; fs.writeFileSync(p, Buffer.from(sh.result.data, "base64"));
  const samples = JSON.parse(await ev("JSON.stringify(window.__s)"));
  const firstForm = samples.findIndex((x) => x.formShown && x.doc);
  const sum = {
    label, user, slip, loginStatus: login, frames: samples.length, firstFormFrame: firstForm, firstFormMs: firstForm >= 0 ? samples[firstForm].t : null,
    framesWithFooterVisible: samples.filter((x) => x.footerVisible).length,
    framesWithCommentBoxVisible: samples.filter((x) => x.commentBox).length,
    framesWithFooterVisibleBeforeFormShown: samples.filter((x, i) => x.footerVisible && (firstForm < 0 || i < firstForm)).length,
    framesWithFooterVisibleAfterFormShown: firstForm >= 0 ? samples.slice(firstForm).filter((x) => x.footerVisible).length : null,
    framesAfterFormShown: firstForm >= 0 ? samples.length - firstForm : 0,
    hintFrames: samples.filter((x) => x.hint).length, hintTexts: [...new Set(samples.map((x) => x.hintText).filter(Boolean))],
    headings: [...new Set(samples.flatMap((x) => x.head))],
    finalBodyHasActivityWord: await ev(`!!Array.from(document.querySelectorAll('.form-footer')).filter(e=>e.getClientRects().length>0).find(e=>/Activity/.test(e.textContent))`),
    hintCountInDom: await ev(`document.querySelectorAll('.alvoraa-slip-notes-hint').length`),
    screenshot: p, midShots: shots,
  };
  ws.close(); proc.kill();
  return sum;
}
const out = [];
const mode = process.argv[2] || "both";
const jobs = [];
for (const [status, slip] of Object.entries(cfg.slips)) {
  jobs.push(["employee-status" + status, cfg.employee, slip]);
  jobs.push(["hr-status" + status, cfg.hr, slip]);
}
let port = 9400;
for (const throttle of [true, false]) {
  for (const [label, user, slip] of jobs) {
    if (mode === "one" && !label.endsWith("status0")) continue;
    out.push(await run((throttle ? "slow-" : "fast-") + label, user, slip, port++, throttle));
  }
}
fs.writeFileSync(S + "/cdp186.out.json", JSON.stringify(out, null, 1));
console.log(JSON.stringify(out.map((o) => ({ l: o.label, login: o.loginStatus, firstFormMs: o.firstFormMs, footerVisibleFrames: o.framesWithFooterVisible, beforeForm: o.framesWithFooterVisibleBeforeFormShown, afterForm: o.framesWithFooterVisibleAfterFormShown, cb: o.framesWithCommentBoxVisible, hint: o.hintFrames, hintCount: o.hintCountInDom, act: o.finalBodyHasActivityWord })), null, 1));
