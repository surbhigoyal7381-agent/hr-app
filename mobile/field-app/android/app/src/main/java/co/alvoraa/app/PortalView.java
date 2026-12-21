package co.alvoraa.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.ConsoleMessage;
import android.webkit.CookieManager;
import android.webkit.GeolocationPermissions;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.Profile;
import androidx.webkit.ProfileStore;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * The My HR view (slice 193): the company's portal in a plain WebView with its own
 * cookie store, NO bridge to the app, and a host lock. It must never import
 * com.getcapacitor and never talk to the page except by loading addresses and
 * answering the page's own requests (gate rules J1 to J24 read this file).
 *
 * The hour, the phone lock and the bar belong to the app page and to MyHrPlugin.
 * This class only draws the portal and cleans up after it.
 */
final class PortalView {
    interface Listener {
        /** kind: ended | payslip-preparing | payslip-failed | download-refused | download-blob */
        void onEvent(String kind);

        void onPayslipReady(File pdf);
    }

    static final String PROFILE = "portal";
    static final int PICK_REQUEST = 4193;
    /** Tells the portal's page it is inside the app. Changes only what the page draws. */
    static final String USER_AGENT_TOKEN = "AlvoraMyHr/1";

    private static final ExecutorService FETCHES = Executors.newSingleThreadExecutor();

    private final Activity activity;
    private final ViewGroup parent;
    private final String tenantHost;
    private final Listener listener;
    private final Handler main = new Handler(Looper.getMainLooper());
    private WebView view;
    private volatile int wipes;
    private ValueCallback<Uri[]> chooser;

    // ── can this phone hold the portal apart from the app? ──────────────────

    /**
     * Fail closed: yes only when the WebView supports separate profiles AND the
     * page code runs in a process of its own. Asked of the app's own page
     * view, which is already running, so the tenant's site is not touched to find out.
     */
    static boolean canHold(WebView appView) {
        if (Build.VERSION.SDK_INT < 26 || appView == null) return false;
        try {
            return WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)
                    && WebViewFeature.isFeatureSupported(WebViewFeature.GET_WEB_VIEW_RENDERER)
                    && WebViewCompat.getWebViewRenderProcess(appView) != null;
        } catch (RuntimeException e) {
            return false;
        }
    }

    // ── the wipe ─────────────────────────────────────────────────────────────

    /**
     * Every time the Activity is created, before anything loads. A new process has
     * not touched the profile yet, so Android lets it be deleted whole (proven on
     * the spike). If the process is old, the delete is refused ("in use") and the
     * by-hand wipe at the end of each hour is what protects the data.
     */
    static void wipeAtStart(Context context) {
        deletePayslips(context);
        try {
            if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
                ProfileStore.getInstance().deleteProfile(PROFILE);
            }
        } catch (RuntimeException e) {
            // in use (a warm process): the delete is refused, so empty it by hand
            emptyProfile();
        }
    }

    /**
     * Empties the portal profile's cookies and web storage. It needs no view, so it
     * runs on every exit path, including a dead page and a closed Activity (F-2).
     * Never throws.
     */
    static void emptyProfile() {
        try {
            if (!WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) return;
            Profile p = ProfileStore.getInstance().getProfile(PROFILE);
            if (p == null) return;
            p.getCookieManager().removeAllCookies(null);
            p.getCookieManager().flush();
            p.getWebStorage().deleteAllData();
        } catch (RuntimeException e) {
            // nothing more can be done here
        }
    }

    static File payslipFolder(Context context) {
        return new File(context.getCacheDir(), "payslips");
    }

    static void deletePayslips(Context context) {
        File[] files = payslipFolder(context).listFiles();
        if (files != null) {
            for (File f : files) f.delete();
        }
    }

    // ── building it ──────────────────────────────────────────────────────────

    PortalView(Activity activity, ViewGroup parent, String tenantHost, Listener listener) {
        this.activity = activity;
        this.parent = parent;
        this.tenantHost = tenantHost;
        this.listener = listener;
    }

    boolean isBuilt() {
        return view != null;
    }

    /** Builds the view, points it at the one checked opening address, and shows it. */
    void open(String address, String buildType, int top, int bottom) {
        // Check the address first: a bad one must not leave an empty view on screen.
        HostRule.openingAddress(address, buildType);   // throws before anything is built
        if (view == null) build();
        setFrame(top, bottom);
        view.setVisibility(View.VISIBLE);
        view.loadUrl(HostRule.openingAddress(address, buildType));
    }

    private void build() {
        WebView w = new WebView(activity);
        WebViewCompat.setProfile(w, PROFILE);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setGeolocationEnabled(false);
        s.setSupportMultipleWindows(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setUserAgentString(s.getUserAgentString() + " " + USER_AGENT_TOKEN);
        w.setWebViewClient(new Client());
        w.setWebChromeClient(new Chrome());
        w.setDownloadListener((url, userAgent, contentDisposition, mime, length) -> download(url));
        view = w;
        // The parent is Capacitor's CoordinatorLayout, which only keeps its own layout settings.
        // Margin settings are the common base of every layout type, so they are converted, not refused.
        parent.addView(w, new ViewGroup.MarginLayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    /** top and bottom are pixels left free above and below the view (the status bar; the bar and strip). */
    void setFrame(int top, int bottom) {
        if (view == null) return;
        ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) view.getLayoutParams();
        lp.topMargin = Math.max(0, top);
        lp.bottomMargin = Math.max(0, bottom);
        view.setLayoutParams(lp);
    }

    void show() {
        if (view != null) {
            view.setVisibility(View.VISIBLE);
            view.onResume();
        }
    }

    /** Hidden and paused, not destroyed: the page is kept for the rest of the hour. */
    void hide() {
        if (view != null) {
            view.onPause();
            view.setVisibility(View.GONE);
        }
    }

    boolean goBack() {
        if (view != null && view.getVisibility() == View.VISIBLE && view.canGoBack()) {
            view.goBack();
            return true;
        }
        return false;
    }

    // ── the end of the hour, sign out, a block, a dead page ─────────────────

    /**
     * Sends the page away, empties the portal profile by hand and destroys the
     * view. The profile FOLDER cannot be deleted inside a live process on this
     * WebView (proven on the spike); it is deleted whole at the next cold start.
     */
    void wipe() {
        wipes++;                       // a payslip started before this is dropped when it ends (F-4)
        emptyProfile();                // first, and on its own, so a dead page cannot skip it (F-2)
        deletePayslips(activity);
        WebView w = view;
        view = null;
        if (chooser != null) {
            chooser.onReceiveValue(null);
            chooser = null;
        }
        if (w == null) return;
        try {
            w.stopLoading();
            w.loadUrl("about:blank");
            w.clearHistory();
            w.clearCache(true);
            w.clearFormData();
        } catch (RuntimeException e) {
            // keep going: the view is destroyed below whatever happened
        }
        try {
            parent.removeView(w);
            w.destroy();
        } catch (RuntimeException e) {
            // already gone
        }
    }

    // ── the file chooser ─────────────────────────────────────────────────────

    void chooserResult(int resultCode, Intent data) {
        if (chooser != null) {
            chooser.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data));
            chooser = null;
        }
    }

    // ── what the page may do ─────────────────────────────────────────────────

    private final class Client extends WebViewClient {
        /**
         * shouldOverrideUrlLoading is not called for a form POST, so a page that starts anywhere
         * but the tenant's host (or reaches a sign-in page) ends My HR here too (security m-3).
         * about:blank is the wipe's own address and is ignored.
         */
        @Override
        public void onPageStarted(WebView v, String url, android.graphics.Bitmap favicon) {
            if (v != view || url == null || "about:blank".equals(url)) return;
            if (HostRule.decide(url, tenantHost) != HostRule.LOAD || HostRule.isSignInPage(url)) {
                listener.onEvent("ended");
            }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest request) {
            String address = request.getUrl().toString();
            switch (HostRule.decide(address, tenantHost)) {
                case HostRule.LOAD:
                    if (HostRule.isSignInPage(address)) {
                        listener.onEvent("ended");
                        return true;
                    }
                    return false;
                case HostRule.OUTSIDE:
                    startOutside(Intent.ACTION_VIEW, address);
                    return true;
                case HostRule.DIALLER:
                    startOutside(Intent.ACTION_DIAL, address);
                    return true;
                case HostRule.MAIL:
                    startOutside(Intent.ACTION_SENDTO, address);
                    return true;
                default:
                    return true;
            }
        }

        @Override
        public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail detail) {
            // The portal's page process died. Returning true keeps the app alive;
            // the app page shows the locked screen and Check In carries on.
            listener.onEvent("ended");
            return true;
        }
    }

    private void startOutside(String action, String address) {
        try {
            Intent intent = new Intent(action, Uri.parse(address));
            if (Intent.ACTION_VIEW.equals(action)) intent.addCategory(Intent.CATEGORY_BROWSABLE);
            activity.startActivity(intent);
        } catch (ActivityNotFoundException e) {
            // no app for it: nothing happens, which is the safe answer
        }
    }

    private final class Chrome extends WebChromeClient {
        @Override
        public boolean onConsoleMessage(ConsoleMessage message) {
            return true; // page text may hold personal data: never into the phone's log
        }

        @Override
        public void onPermissionRequest(PermissionRequest request) {
            request.deny();
        }

        @Override
        public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
            callback.invoke(origin, false, false);
        }

        @Override
        public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (chooser != null) chooser.onReceiveValue(null);
            chooser = callback;
            try {
                activity.startActivityForResult(params.createIntent(), PICK_REQUEST);
                return true;
            } catch (ActivityNotFoundException e) {
                chooser = null;
                callback.onReceiveValue(null);
                return true;
            }
        }
    }

    // ── a payslip, and nothing else ──────────────────────────────────────────

    private void download(String address) {
        if (address != null && address.startsWith("blob:")) {
            listener.onEvent("download-blob");
            return;
        }
        if (!PayslipRules.addressOk(address, tenantHost)) {
            listener.onEvent("download-refused");
            return;
        }
        listener.onEvent("payslip-preparing");
        final String cookie = cookieOf(address);
        final int startedAt = wipes;
        FETCHES.execute(() -> {
            File pdf = fetch(address, cookie);
            main.post(() -> {
                if (wipes != startedAt || view == null) {
                    // wiped while it downloaded: it must not open, and must not stay on disk
                    deletePayslips(activity);
                    return;
                }
                if (pdf == null) listener.onEvent("payslip-failed");
                else listener.onPayslipReady(pdf);
            });
        });
    }

    private String cookieOf(String address) {
        try {
            Profile p = ProfileStore.getInstance().getProfile(PROFILE);
            return p == null ? null : p.getCookieManager().getCookie(address);
        } catch (RuntimeException e) {
            return null;
        }
    }

    /**
     * Fetches the PDF with the portal's own cookie. Java's default cookie handler is
     * process-wide and feeds the app's DEFAULT store, so any cookie the answer sets
     * is expired there afterwards (proven on the spike: without this, a later
     * Check In would carry it).
     */
    private File fetch(String first, String cookie) {
        List<String> setCookieNames = new ArrayList<>();
        File folder = payslipFolder(activity);
        File out = new File(folder, "payslip.pdf");
        try {
            folder.mkdirs();
            deletePayslips(activity);
            String current = first;
            HttpURLConnection c = null;
            for (int hop = 0; hop < 4; hop++) {
                c = (HttpURLConnection) new URL(current).openConnection();
                c.setInstanceFollowRedirects(false);
                c.setConnectTimeout(10000);
                c.setReadTimeout(20000);
                if (cookie != null) c.setRequestProperty("Cookie", cookie);
                int status = c.getResponseCode();
                List<String> set = c.getHeaderFields().get("Set-Cookie");
                if (set != null) {
                    for (String one : set) setCookieNames.add(one.split("=")[0]);
                    // Expire them now, not after the whole PDF: punches share this store.
                    expireInDefaultStore(first, setCookieNames);
                }
                if (status >= 300 && status < 400) {
                    String next = c.getHeaderField("Location");
                    if (next == null) return null;
                    next = new URL(new URL(current), next).toString();
                    if (!PayslipRules.redirectOk(next, tenantHost)) return null;
                    current = next;
                    c.disconnect();
                    continue;
                }
                break;
            }
            if (c == null || c.getResponseCode() != 200) return null;
            long declared = c.getContentLengthLong();
            if (declared > PayslipRules.MAX_BYTES) return null;
            byte[] head = new byte[4];
            try (InputStream in = c.getInputStream(); FileOutputStream file = new FileOutputStream(out)) {
                int got = 0;
                while (got < 4) {
                    int n = in.read(head, got, 4 - got);
                    if (n < 0) break;
                    got += n;
                }
                if (!PayslipRules.answerOk(c.getContentType(), head, Math.max(declared, 0))) {
                    return cleanup(out);
                }
                file.write(head, 0, got);
                byte[] buffer = new byte[8192];
                long total = got;
                int n;
                while ((n = in.read(buffer)) > 0) {
                    total += n;
                    if (total > PayslipRules.MAX_BYTES) return cleanup(out);
                    file.write(buffer, 0, n);
                }
            }
            return out;
        } catch (Exception e) {
            return cleanup(out);
        } finally {
            expireInDefaultStore(first, setCookieNames);   // backstop
        }
    }

    private static void expireInDefaultStore(String address, List<String> names) {
        CookieManager defaults = CookieManager.getInstance();
        for (String name : names) defaults.setCookie(address, name + "=; Max-Age=0; Path=/");
        defaults.flush();
    }

    private static File cleanup(File out) {
        out.delete();
        return null;
    }
}
