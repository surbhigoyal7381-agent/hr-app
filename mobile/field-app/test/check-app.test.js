// Slice 013: the app checks must actually fail on what they promise to catch.
// AC-173 (config), AC-174/AC-179 (outside URLs), AC-177 (permissions),
// AC-178 (tracking libraries), AC-223 (HTML from strings), OPS-41 (exact pins).
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const load = () => import(pathToFileURL(path.join(__dirname, "..", "scripts", "check_app.mjs")).href);

const GOOD_CONFIG = {
  appId: "co.alvoraa.app",
  webDir: "web",
  loggingBehavior: "none",
  android: { allowMixedContent: false, webContentsDebuggingEnabled: false },
  plugins: { CapacitorHttp: { enabled: true }, CapacitorCookies: { enabled: false } },
};

const GOOD_MANIFEST = `<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <application android:allowBackup="false" android:label="x"></application>
  <uses-permission android:name="android.permission.INTERNET" />
  <uses-permission android:name="android.permission.CAMERA" />
  <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
</manifest>`;

test("the committed app passes its own checks", async () => {
  const { runAll } = await load();
  const { problems } = runAll();
  assert.deepEqual(problems, []);
});

test("config: a server block, debugging, mixed content, cookies on or native HTTP off fail", async () => {
  const { checkCapacitorConfig } = await load();
  assert.deepEqual(checkCapacitorConfig(GOOD_CONFIG), []);
  const bad = [
    { ...GOOD_CONFIG, server: { url: "https://evil.example" } },
    { ...GOOD_CONFIG, server: { allowNavigation: ["*"] } },
    { ...GOOD_CONFIG, android: { webContentsDebuggingEnabled: true } },
    { ...GOOD_CONFIG, android: { allowMixedContent: true } },
    { ...GOOD_CONFIG, plugins: { CapacitorCookies: { enabled: false } } },
    { ...GOOD_CONFIG, plugins: { CapacitorHttp: { enabled: true }, CapacitorCookies: { enabled: true } } },
    // Native HTTP off again: the WebView would block every tenant call as cross-origin (slice 038).
    { ...GOOD_CONFIG, plugins: { CapacitorHttp: { enabled: false }, CapacitorCookies: { enabled: false } } },
    { ...GOOD_CONFIG, plugins: { CapacitorCookies: { enabled: false } } },
    // SEC-30 (ALV-128): the bridge's log would carry request bodies, a sign-in password among them.
    { ...GOOD_CONFIG, loggingBehavior: "debug" },
    { ...GOOD_CONFIG, loggingBehavior: undefined },
  ];
  for (const config of bad) {
    assert.ok(checkCapacitorConfig(config).length > 0, JSON.stringify(config));
  }
});

test("permissions: background location, storage or phone state fail; the five pass", async () => {
  const { checkManifest } = await load();
  assert.deepEqual(checkManifest(GOOD_MANIFEST), []);
  for (const extra of [
    "android.permission.ACCESS_BACKGROUND_LOCATION",
    "android.permission.READ_EXTERNAL_STORAGE",
    "android.permission.READ_PHONE_STATE",
    "android.permission.RECORD_AUDIO",
  ]) {
    const xml = GOOD_MANIFEST.replace("</manifest>", `<uses-permission android:name="${extra}"/></manifest>`);
    assert.equal(checkManifest(xml).length, 1, extra);
  }
  const sdk23 = GOOD_MANIFEST.replace("</manifest>",
    '<uses-permission-sdk-23 android:name="android.permission.ACCESS_BACKGROUND_LOCATION"/></manifest>');
  assert.equal(checkManifest(sdk23).length, 1);
});

test("manifest: plain HTTP or backup allowed fail", async () => {
  const { checkManifest } = await load();
  assert.equal(checkManifest(GOOD_MANIFEST.replace('android:label="x"', 'android:usesCleartextTraffic="true"')).length, 1);
  assert.equal(checkManifest(GOOD_MANIFEST.replace('android:allowBackup="false"', 'android:allowBackup="true"')).length, 1);
});

test("dependencies: tracking libraries and loose versions fail", async () => {
  const { checkDependencies } = await load();
  const pkg = { dependencies: { "@capacitor/core": "8.5.2" }, devDependencies: { "@capacitor/cli": "8.5.2" } };
  assert.deepEqual(checkDependencies(pkg, { packages: {} }), []);
  assert.equal(checkDependencies({ dependencies: { "@capacitor/core": "^8.5.2" } }, {}).length, 1);
  assert.equal(checkDependencies({ dependencies: { "@capacitor-firebase/analytics": "7.0.0" } }, {}).length, 1);
  assert.equal(checkDependencies(pkg, { packages: { "node_modules/@sentry/capacitor": {} } }).length, 1);
});

test("vendored files: content must match the pinned SHA-256 exactly", async () => {
  const { checkVendoredFiles, VENDORED_FILES } = await load();
  const fs = require("node:fs");
  const allRealContent = {};
  for (const relPath of Object.keys(VENDORED_FILES)) {
    allRealContent[relPath] = fs.readFileSync(path.join(__dirname, "..", relPath), "utf8");
  }
  const [oneRelPath] = Object.keys(VENDORED_FILES);

  // Every real, unmodified file matches its pin.
  assert.deepEqual(checkVendoredFiles(allRealContent), []);
  // One byte different in just one of them, and the pin catches only that one.
  const oneChanged = Object.assign({}, allRealContent, { [oneRelPath]: allRealContent[oneRelPath] + "x" });
  assert.equal(checkVendoredFiles(oneChanged).length, 1);
  // Missing entirely is also a failure, not a silent skip.
  assert.equal(checkVendoredFiles({}).length, Object.keys(VENDORED_FILES).length);
});

const GOOD_GRADLE = `
android {
    buildTypes {
        debug {
            applicationIdSuffix ".debug"
            versionNameSuffix "-debug"
        }
        pilot {
            applicationIdSuffix ".pilot"
            versionNameSuffix "-pilot"
        }
        release {
            minifyEnabled false
        }
    }
}
`;

test("build types: debug and pilot need their own applicationIdSuffix; release needs none", async () => {
  const { checkBuildTypes } = await load();
  assert.deepEqual(checkBuildTypes(GOOD_GRADLE), []);
  assert.equal(checkBuildTypes(GOOD_GRADLE.replace('applicationIdSuffix ".pilot"', "")).length, 1);
  assert.equal(checkBuildTypes(GOOD_GRADLE.replace(/pilot \{[\s\S]*?\}\n/, "")).length, 1);
  assert.equal(
    checkBuildTypes(GOOD_GRADLE.replace("release {\n            minifyEnabled false",
      'release {\n            applicationIdSuffix ".x"\n            minifyEnabled false')).length,
    1);
  assert.equal(
    checkBuildTypes(GOOD_GRADLE.replace('applicationIdSuffix ".pilot"',
      'applicationIdSuffix ".pilot"\n            debuggable true')).length,
    1);
});

test("build types: a Google Services / Firebase plugin reference fails", async () => {
  const { checkBuildTypes } = await load();
  assert.equal(checkBuildTypes(GOOD_GRADLE + "\napply plugin: 'com.google.gms.google-services'\n").length, 1);
  assert.equal(checkBuildTypes("classpath 'com.google.gms:google-services:4.4.4'\n" + GOOD_GRADLE).length, 1);
});

const GOOD_NETWORK_CONFIG = `<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <domain-config cleartextTrafficPermitted="true">
        <domain includeSubdomains="false">localhost</domain>
        <domain includeSubdomains="false">10.0.2.2</domain>
    </domain-config>
</network-security-config>`;

test("debug network config: only localhost and the emulator alias may use cleartext", async () => {
  const { checkDebugNetworkConfig } = await load();
  assert.deepEqual(checkDebugNetworkConfig(GOOD_NETWORK_CONFIG), []);
  assert.equal(
    checkDebugNetworkConfig(GOOD_NETWORK_CONFIG.replace(">localhost<", ">ppj.alvoraa.co<")).length,
    1);
  assert.equal(
    checkDebugNetworkConfig('<network-security-config><base-config cleartextTrafficPermitted="true"/></network-security-config>').length,
    1);
  assert.equal(
    checkDebugNetworkConfig("<network-security-config></network-security-config>").length,
    1);
});

test("bundled files: outside URLs, CDNs, local addresses and HTML sinks fail", async () => {
  const { checkWebFile } = await load();
  assert.deepEqual(checkWebFile("a.html",
    '<meta http-equiv="Content-Security-Policy" content="connect-src https://*.alvoraa.co">'), []);
  assert.equal(checkWebFile("a.html", '<script src="https://cdn.example.com/x.js"></script>').length, 1);
  assert.ok(checkWebFile("a.js", 'locateFile: () => "cdn.jsdelivr.net/npm/zxing-wasm"').length >= 1);
  assert.ok(checkWebFile("a.js", 'var BASE = "http://localhost:8010";').length >= 1);
  assert.equal(checkWebFile("a.js", "el.innerHTML = serverText;").length, 1);
  assert.equal(checkWebFile("a.js", "el.insertAdjacentHTML('beforeend', x);").length, 1);
  assert.deepEqual(checkWebFile("a.js", 'el.innerHTML = ""; // safe-html: clearing a node, no data'), []);
  assert.deepEqual(checkWebFile("a.js", "el.textContent = serverText;"), []);
});

// ALV-133: style-src 'self' drops inline styles on the phone, silently.
test("an inline style in the page fails the check; a class does not", async () => {
  const { checkWebFile } = await load();
  assert.equal(checkWebFile("web/index.html", '<p class="x" style="margin:0">a</p>').length, 1);
  assert.equal(checkWebFile("web/index.html", "<style>p{}</style>").length, 1);
  assert.deepEqual(checkWebFile("web/index.html", '<p class="u-mt-4">a</p>'), []);
  // a script that sets a style property through the CSSOM is allowed
  assert.deepEqual(checkWebFile("web/js/x.js", 'el.style.setProperty("--s", "2");'), []);
});

// ── Slice 193: the Java gate (SEC-14). One bad sample per rule, each of which
// must fail with THAT rule's name, and a good sample that passes. ─────────────

const GOOD_PORTAL = `
package co.alvoraa.app;
final class PortalView {
  void build(WebView w) {
    WebViewCompat.setProfile(w, "portal");
    s.setJavaScriptEnabled(true);
    s.setAllowFileAccess(false);
    s.setAllowContentAccess(false);
    s.setGeolocationEnabled(false);
    s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
  }
  void wipe() { emptyProfile(); }
  void open(String a) { view.loadUrl(HostRule.openingAddress(a, "release")); view.loadUrl("about:blank"); }
  public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) { return true; }
  public boolean onConsoleMessage(ConsoleMessage m) { return true; }
  public void onPageStarted(WebView v, String url, Bitmap f) { }
}`;
const GOOD_MAIN = `
public class MainActivity extends BridgeActivity {
  @Override public void onCreate(Bundle b) {
    PortalView.wipeAtStart(this);
    super.onCreate(b);
  }
}`;
const GOOD_PLUGIN = `
public class MyHrPlugin extends Plugin {
  public void open(PluginCall c) { shown(true); }
  public void show(PluginCall c) { shown(true); }
  public void hide(PluginCall c) { shown(false); }
  void wipeNow() { shown(false); }
  void shown(boolean on) { getActivity().setRecentsScreenshotEnabled(!on); }
  @Override protected void handleOnDestroy() { wipeNow(); }
}`;
const GOOD_JAVA = () => ({
  "co/alvoraa/app/PortalView.java": GOOD_PORTAL,
  "co/alvoraa/app/MainActivity.java": GOOD_MAIN,
  "co/alvoraa/app/MyHrPlugin.java": GOOD_PLUGIN,
});
const withExtra = (file, extra) => {
  const files = GOOD_JAVA();
  files[file] += "\n" + extra + "\n";
  return files;
};
const PORTAL = "co/alvoraa/app/PortalView.java";
const PLUGIN = "co/alvoraa/app/MyHrPlugin.java";

test("java gate: the good sample passes, and the committed Java passes", async () => {
  const { checkJava, runAll } = await load();
  assert.deepEqual(checkJava(GOOD_JAVA()), []);
  assert.deepEqual(runAll().problems, []);
});

test("java gate: it fails closed when there is no Java or no PortalView.java", async () => {
  const { checkJava } = await load();
  assert.equal(checkJava({}).length, 1);
  const noPortal = GOOD_JAVA();
  delete noPortal[PORTAL];
  const problems = checkJava(noPortal);
  assert.equal(problems.length, 1);
  assert.match(problems[0], /PortalView\.java was not found/);
});

test("java gate: each forbidden pattern fails with its own rule name (J1 to J6, J9 to J13, J16 to J19, J22)", async () => {
  const { checkJava } = await load();
  const cases = [
    ["J1", PORTAL, "w.addJavascriptInterface(x, \"a\");"],
    ["J2", PORTAL, "w.addWebMessageListener(\"a\", set, l);"],
    ["J2", PLUGIN, "port.postWebMessage(m);"],
    ["J3", PORTAL, "w.evaluateJavascript(\"1\", null);"],
    ["J3", PLUGIN, "w.loadUrl(\"javascript:alert(1)\");"],
    ["J4", PORTAL, "public boolean onJsPrompt(WebView v) { return true; }"],
    ["J5", PLUGIN, "WebView.setWebContentsDebuggingEnabled(true);"],
    ["J6", PORTAL, "import com.getcapacitor.Plugin;"],
    ["J9", PORTAL, "s.setAllowFileAccess(true);"],
    ["J9", PORTAL, "s.setAllowUniversalAccessFromFileURLs(true);"],
    ["J10", PORTAL, "s.setGeolocationEnabled(true);"],
    ["J10", PORTAL, "s.setSupportMultipleWindows(true);"],
    ["J10", PORTAL, "public boolean onCreateWindow(WebView v) { return false; }"],
    ["J11", PORTAL, "request.grant(request.getResources());"],
    ["J11", PORTAL, "callback.invoke(origin, true, false);"],
    ["J12", PLUGIN, "Intent i = Intent.parseUri(u, 0);"],
    ["J13", PORTAL, "view.loadUrl(address);"],
    ["J16", PLUGIN, "context.getExternalFilesDir(null);"],
    ["J16", PLUGIN, "DownloadManager dm;"],
    ["J17", PLUGIN, "i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION);"],
    ["J18", PORTAL, "String n = c.getHeaderField(\"Content-Disposition\");"],
    ["J19", PLUGIN, "new Intent(MediaStore.ACTION_IMAGE_CAPTURE);"],
    ["J22", PORTAL, "android.util.Log.d(\"x\", \"y\");"],
    ["J22", PLUGIN, "Log.i(\"x\", url);"],
    ["J22", PLUGIN, "Logger.debug(url);"],
  ];
  for (const [rule, file, line] of cases) {
    const problems = checkJava(withExtra(file, line));
    assert.ok(problems.some((p) => p.includes(`${rule},`) || p.includes(`${rule})`) || p.includes(` ${rule} `)),
      `${rule} should fail on: ${line}; got ${JSON.stringify(problems)}`);
  }
});

test("java gate: the rule's own name in a comment is not a hit", async () => {
  const { checkJava } = await load();
  assert.deepEqual(checkJava(withExtra(PORTAL, "// never addJavascriptInterface here\n/* evaluateJavascript is banned */")), []);
});

test("java gate: setJavaScriptEnabled(true) in a second file fails (J14)", async () => {
  const { checkJava } = await load();
  assert.ok(checkJava(withExtra(PLUGIN, "s.setJavaScriptEnabled(true);")).some((p) => p.includes("J14")));
});

test("java gate: each missing line fails with its own rule name (J7, J8, J10, J14b, J15, J20, J21, J23, J25, J26, J28)", async () => {
  const { checkJava } = await load();
  const without = (file, text) => {
    const files = GOOD_JAVA();
    assert.ok(files[file].includes(text), `the good sample must hold: ${text}`);
    files[file] = files[file].replace(text, "");
    return checkJava(files);
  };
  const MAIN = "co/alvoraa/app/MainActivity.java";
  const cases = [
    ["J7", without(PORTAL, "s.setAllowFileAccess(false);")],
    ["J7", without(PORTAL, "s.setAllowContentAccess(false);")],
    ["J8", without(PORTAL, "s.setGeolocationEnabled(false);")],
    ["J14b", without(PORTAL, 'WebViewCompat.setProfile(w, "portal");')],
    ["J15", without(PORTAL, "onRenderProcessGone")],
    ["J23", without(PORTAL, "onConsoleMessage")],
    ["J20", without(MAIN, "PortalView.wipeAtStart(this);")],
    ["J21", without(PLUGIN, "getActivity().setRecentsScreenshotEnabled(!on);")],
    ["J25", without(PLUGIN, "handleOnDestroy")],
    ["J25", without(PLUGIN, "wipeNow(); }\n}")],
    ["J10", without(PORTAL, "s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);")],
    ["J28", without(PORTAL, "onPageStarted")],
    ["J21", without(PLUGIN, "public void hide(PluginCall c) { shown(false); }")],
    ["J26", without(PORTAL, "emptyProfile();")],
  ];
  for (const [rule, problems] of cases) {
    assert.ok(problems.some((p) => p.includes(`${rule},`)), `${rule} should be reported; got ${JSON.stringify(problems)}`);
  }
  // J20 wants the call INSIDE onCreate, not merely somewhere in the file.
  const outside = GOOD_JAVA();
  outside["co/alvoraa/app/MainActivity.java"] = GOOD_MAIN.replace("PortalView.wipeAtStart(this);", "")
    + "\n void later() { PortalView.wipeAtStart(this); }";
  assert.ok(checkJava(outside).some((p) => p.includes("J20,")));
});

test("java gate: a second mixed-content call, other page-loading calls, and an app-side POST fail (security m-4)", async () => {
  const { checkJava } = await load();
  const two = checkJava(withExtra(PORTAL, "void late(WebSettings s) { s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW); }"));
  assert.ok(two.some((p) => p.includes("J10,") && p.includes("2 times")), JSON.stringify(two));
  assert.ok(checkJava(withExtra(PORTAL, "void a(){ view.loadDataWithBaseURL(null, h, null, null, null); }")).some((p) => p.includes("J13,")));
  assert.ok(checkJava(withExtra(PORTAL, "void a(){ view.postUrl(u, b); }")).some((p) => p.includes("J13,")));
  assert.ok(checkJava(withExtra(PORTAL, "void a(){ s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE); }")).some((p) => p.includes("J10,")));
  for (const call of ["loadData(h, null, null)", "loadDataWithBaseURL(null, h, null, null, null)", "postUrl(u, b)"]) {
    assert.ok(checkJava(withExtra(PLUGIN, `void x(){ getBridge().getWebView().${call}; }`)).some((p) => p.includes("J27,")), call);
  }
});

test("java gate: loadUrl outside PortalView fails (J27, SEC-1); the config's server block is the other half (SEC-16)", async () => {
  const { checkJava } = await load();
  assert.ok(checkJava(withExtra(PLUGIN, 'void x(){ getBridge().getWebView().loadUrl("https://a.alvoraa.co/"); }')).some((p) => p.includes("J27,")));
  assert.ok(checkJava(withExtra("co/alvoraa/app/MainActivity.java", 'void x(){ bridge.getWebView().loadUrl(u); }')).some((p) => p.includes("J27,")));
  assert.deepEqual(checkJava(GOOD_JAVA()), []);
});

test("java gate: manifest rules M1, M2, M3 and J24", async () => {
  const { checkPortalManifest } = await load();
  const GOOD = `<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application android:allowBackup="false">
    <activity android:name=".MainActivity" android:exported="true"></activity>
    <meta-data android:name="android.webkit.WebView.MetricsOptOut" android:value="true" />
  </application></manifest>`;
  assert.deepEqual(checkPortalManifest(GOOD), []);
  const bad = [
    ["M1", GOOD.replace('android:exported="true"', 'android:exported="true" android:process=":portal"')],
    ["M2", GOOD.replace("</application>", '<activity android:name=".Other" android:exported="true"></activity></application>')],
    ["M3", GOOD.replace("</application>", '<meta-data android:name="android.webkit.WebView.EnableSafeBrowsing" android:value="false" /></application>')],
    ["J24", GOOD.replace('android:value="true" />', 'android:value="false" />')],
    ["J24", GOOD.replace(/<meta-data[^>]*>/, "")],
  ];
  for (const [rule, xml] of bad) {
    assert.ok(checkPortalManifest(xml).some((p) => p.includes(`(${rule}`)), rule);
  }
});

test("java gate: file_paths.xml may hold only the old two paths and payslips/ (M4)", async () => {
  const { checkFilePaths } = await load();
  const GOOD = `<paths><external-path name="my_images" path="." /><cache-path name="my_cache_images" path="." /><cache-path name="payslips" path="payslips/" /></paths>`;
  assert.deepEqual(checkFilePaths(GOOD), []);
  assert.equal(checkFilePaths(GOOD.replace("</paths>", '<files-path name="x" path="docs/" /></paths>')).length, 1);
  assert.equal(checkFilePaths(GOOD.replace('path="payslips/"', 'path="."')).length, 1);
});

test("config: the server-block message names the My HR view (SEC-16, slice 193)", async () => {
  const { checkCapacitorConfig } = await load();
  const out = checkCapacitorConfig({ ...GOOD_CONFIG, server: { url: "https://evil.example" } });
  assert.equal(out.length, 1);
  assert.match(out[0], /separate My HR view/);
});
