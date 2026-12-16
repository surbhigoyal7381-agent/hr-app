// node rec.js <hi|en>  (ONLY=<regex> to test some steps). Records one browser per user, each step paced to its voice line.
// -> <lang>/rec/log.json, <lang>/script.final.json (for footage.py), shots in <lang>/shots
const { chromium } = require('/Users/mac/hrlocal-data/video-kit/tools/node_modules/playwright'); const fs = require('fs');
const S = __dirname + '/' + process.argv[2]; let steps = JSON.parse(fs.readFileSync(S + '/script.json')); if (process.env.ONLY) steps = steps.filter(s => new RegExp(process.env.ONLY).test(s.id));
const dur = JSON.parse(fs.readFileSync(S + '/audio/durations.json')); const BASE = 'http://127.0.0.1:8059'; fs.mkdirSync(S + '/shots', { recursive: true });
const TAP_CSS = `#vtap{position:fixed;z-index:2147483647;pointer-events:none;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;
 background:rgba(91,75,138,.35);border:3px solid rgba(91,75,138,.9);transform:scale(.4);opacity:0;transition:transform .35s ease-out,opacity .35s}
 #vtap.on{transform:scale(1);opacity:1} #vtap.go{transform:scale(1.6);opacity:0} ::-webkit-scrollbar{display:none}`;
(async () => {
  const b = await chromium.launch(); const out = []; let cur = null;
  async function open(st) {
    const vp = { width: 1366, height: 692 };
    const ctx = await b.newContext({ viewport: vp, baseURL: BASE, storageState: __dirname + '/shots/state_' + st.user + '.json', acceptDownloads: true, recordVideo: { dir: S + '/rec', size: vp } });
    await ctx.route('**/assets/alvoraa_portal/js/ess/portal.js*', r => r.fulfill({ path: '/Users/mac/hr-app/.claude/worktrees/alv-659/alvoraa_portal/alvoraa_portal/public/js/ess/portal.js', contentType: 'application/javascript' }));
    const T0 = Date.now(); const p = await ctx.newPage();
    await p.goto('/app/home', { waitUntil: 'networkidle' }); await p.addStyleTag({ content: TAP_CSS }); await p.waitForTimeout(1500);
    return { ctx, p, T0, user: st.user, steps: [] };
  }
  async function close() { if (!cur) return; const v = await cur.p.video().path(); await cur.ctx.close(); out.push({ video: v, steps: cur.steps }); cur = null; }
  for (const st of steps) {
    if (!cur || cur.user !== st.user) { await close(); cur = await open(st); }
    const { p, T0 } = cur; const vis = l => l.filter({ visible: true });
    const now = () => (Date.now() - T0) / 1000;
    async function ripple(loc) {
      const bb = await loc.boundingBox();
      if (bb) { await p.evaluate(([x, y]) => { let d = document.getElementById('vtap'); if (!d) { d = document.createElement('div'); d.id = 'vtap'; document.body.appendChild(d); }
        d.className = ''; d.style.left = x + 'px'; d.style.top = y + 'px'; void d.offsetWidth; d.className = 'on'; }, [bb.x + Math.min(bb.width / 2, 200), bb.y + bb.height / 2]); await p.waitForTimeout(450); }
    }
    async function tap(loc, click = true) { loc = loc.first(); await loc.scrollIntoViewIfNeeded({ timeout: 8000 }); await ripple(loc); if (click) await loc.click({ timeout: 8000 });
      await p.evaluate(() => { const d = document.getElementById('vtap'); if (d) d.className = 'go'; }); }
    const t0 = now(); const endAt = t0 + dur[st.id] + 0.7;
    for (const [a, x, y] of st.do) {
      try {
        if (a === 'wait') await p.waitForTimeout(x);
        if (a === 'goto') { await p.goto(x, { waitUntil: 'networkidle' }); await p.addStyleTag({ content: TAP_CSS }); await p.waitForTimeout(900); }
        if (a === 'tapSel') await tap(vis(p.locator(x)), y !== 'noclick');
        if (a === 'tapText') await tap(vis(p.getByText(x, { exact: false })));
        if (a === 'tapRole') await tap(vis(p.getByRole(x[0], { name: x[1], exact: false })));
        if (a === 'typeIn') { const l = vis(p.locator(x[0])).first(); await tap(l, true); await l.fill(''); await l.pressSequentially(x[1], { delay: 110 }); }
        if (a === 'uploadFile') { const l = p.locator(x[0]).first(); await ripple(l); await l.setInputFiles(x[1]); await p.evaluate(() => { const d = document.getElementById('vtap'); if (d) d.className = 'go'; }); }
        if (a === 'selectOpt') { const l = vis(p.locator(x[0])).first(); await tap(l, false); await l.selectOption({ label: x[1] }); }
        if (a === 'key') await p.keyboard.press(x);
        if (a === 'search') { await tap(vis(p.getByText('Search', { exact: true })), true); await p.waitForTimeout(700); await p.keyboard.type(x, { delay: 90 }); await p.waitForTimeout(1200); await p.keyboard.press('Enter'); await p.waitForLoadState('networkidle'); await p.addStyleTag({ content: TAP_CSS }); await p.waitForTimeout(1200); }
        if (a === 'scrollSel') { const l = vis(p.locator(x)).first(); await l.waitFor({ timeout: 8000 }); await l.evaluate(e => e.scrollIntoView({ behavior: 'smooth', block: 'center' })); await p.waitForTimeout(1000); }
        if (a === 'scrollTop') { await p.evaluate(() => { document.querySelectorAll('*').forEach(e => { if (e.scrollTop > 0) e.scrollTo({ top: 0, behavior: 'smooth' }); }); window.scrollTo({ top: 0, behavior: 'smooth' }); }); await p.waitForTimeout(900); }
      } catch (e) { await p.screenshot({ path: S + '/shots/fail_' + st.id + '.png' }).catch(() => {}); console.log('FAIL', st.id, a, JSON.stringify(x), e.message.split('\n')[0]); }
    }
    const left = endAt - now(); if (left > 0) await p.waitForTimeout(left * 1000); else console.log('OVERRUN', st.id, left.toFixed(2));
    if (process.env.SHOT) await p.screenshot({ path: S + '/shots/s_' + st.id + '.png' });
    cur.steps.push({ id: st.id, from: t0, to: now() });
  }
  await close(); await b.close();
  const map = {}; out.forEach(o => o.steps.forEach(s => map[s.id] = { video: o.video, from: s.from, to: s.to }));
  fs.writeFileSync(S + '/rec/log.json', JSON.stringify(out, null, 1));
  const all = JSON.parse(fs.readFileSync(S + '/script.json')); const fin = all.filter(s => map[s.id]).map(s => Object.assign({}, s, { input: map[s.id].video, src: [[+map[s.id].from.toFixed(2), +map[s.id].to.toFixed(2)]] }));
  fs.writeFileSync(S + '/script.final.json', JSON.stringify(fin, null, 1)); console.log('recorded', fin.length, 'steps');
})();
