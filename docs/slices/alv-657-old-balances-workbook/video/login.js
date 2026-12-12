const { chromium } = require('/Users/mac/hrlocal-data/video-kit/tools/node_modules/playwright'); const fs = require('fs');
const BASE = 'http://127.0.0.1:8057', pw = fs.readFileSync('/private/tmp/claude-501/s/474549855806/scratchpad/demo_pw.txt', 'utf8').trim();
(async () => { const b = await chromium.launch();
 for (const [k, e] of [['hr', 'kavita.hr@sample.test'], ['la', 'anil.approver@sample.test']]) {
  const ctx = await b.newContext({ baseURL: BASE }); const r = await ctx.request.post('/api/method/login', { form: { usr: e, pwd: pw } });
  await ctx.storageState({ path: __dirname + '/shots/state_' + k + '.json' }); console.log(k, r.status()); await ctx.close(); }
 await b.close(); })();
