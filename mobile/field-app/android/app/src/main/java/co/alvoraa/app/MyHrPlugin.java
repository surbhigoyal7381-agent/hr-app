package co.alvoraa.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.SystemClock;
import android.util.DisplayMetrics;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebView;

import androidx.core.content.FileProvider;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.io.File;

/**
 * The few things the app's own page may ask of the My HR view (slice 193, SEC-6).
 * Six methods, each checks what it is given and none returns page content, a
 * cookie or an address. The My HR view itself (PortalView) never imports this.
 *
 * The hour lives here, in memory, timed on a clock the worker cannot change. A
 * rebuilt Activity forgets it, which is what makes the phone lock ask again.
 */
@CapacitorPlugin(name = "MyHr")
public class MyHrPlugin extends Plugin implements PortalView.Listener {
    private static final long HOUR_MS = 60L * 60L * 1000L;
    private static final int MAX_BOTTOM_CSS_PX = 300;

    private PortalView portal;
    private Boolean supported;
    private long hourStartedAt = -1;
    private boolean visible;

    /** debug, pilot or release: fixed at build time by the application id, never from the page. */
    private String buildType() {
        String id = getContext().getPackageName();
        if (id.endsWith(".debug")) return "debug";
        if (id.endsWith(".pilot")) return "pilot";
        return "release";
    }

    /** True while the locked screen is what My HR shows, so Back goes to the Check in tab, not out of the app. */
    private boolean lockedShown;

    /**
     * Back from the background (M-1, AC-22): an hour that ended while the app was away is
     * wiped before anything of it can be seen. The hour is timed with elapsedRealtime, a clock
     * that keeps counting in deep sleep and that changing the phone's date or time cannot
     * move. There is no timer while the app stays in front: the hour is judged at the next tap,
     * the next return, and by the server, which ends the session itself at 60 minutes and sends
     * the page to the sign-in page, which the app then stops (that wipes too).
     */
    @Override
    protected void handleOnResume() {
        super.handleOnResume();
        if (portal != null && hourIsOver()) {
            boolean wasOnScreen = visible;
            wipeNow();
            if (wasOnScreen) {
                lockedShown = true;
                tell("ended");
            }
        }
    }

    private boolean hourIsOver() {
        return hourStartedAt >= 0 && SystemClock.elapsedRealtime() - hourStartedAt >= HOUR_MS;
    }

    private void tell(String kind) {
        JSObject data = new JSObject();
        data.put("kind", kind);
        notifyListeners("myhr", data);
    }

    /** CSS pixels from the page, clamped to 0..300 and turned into screen pixels. */
    private int bottomPx(PluginCall call) {
        Integer css = call.getInt("bottom");
        int clamped = css == null ? 0 : Math.max(0, Math.min(MAX_BOTTOM_CSS_PX, css));
        DisplayMetrics m = getActivity().getResources().getDisplayMetrics();
        return Math.round(clamped * m.density);
    }

    /** The space the app's own page leaves above its content (the status bar, if it drew one). */
    private int topPx() {
        WebView app = getBridge().getWebView();
        return app == null ? 0 : app.getTop();
    }

    /** The space below the app's page (the navigation bar, if it left one). */
    private int belowAppPx() {
        WebView app = getBridge().getWebView();
        View parent = app == null ? null : (View) app.getParent();
        return app == null || parent == null ? 0 : Math.max(0, parent.getHeight() - app.getBottom());
    }

    /** One yes/no, asked once: can this phone hold the My HR view apart from the app? */
    private boolean supported() {
        if (supported == null) supported = PortalView.canHold(getBridge().getWebView());
        return supported;
    }

    /** { supported, open } : the hour is judged here, so an old one is wiped before it is reported. */
    @PluginMethod
    public void state(PluginCall call) {
        getActivity().runOnUiThread(() -> {
            boolean ok = supported();
            if (portal != null && hourIsOver()) wipeNow();
            JSObject out = new JSObject();
            out.put("supported", ok);
            out.put("open", portal != null && portal.isBuilt());
            call.resolve(out);
        });
    }

    /** Opens the My HR view on one address. Only the checked opening address is accepted. */
    @PluginMethod
    public void open(PluginCall call) {
        String url = call.getString("url");
        int bottom = bottomPx(call);
        getActivity().runOnUiThread(() -> {
            if (!supported()) {
                call.reject("UNSUPPORTED");
                return;
            }
            try {
                String host = HostRule.tenantHostOf(url, buildType());
                if (host == null) {
                    call.reject("BAD_ADDRESS");
                    return;
                }
                lockedShown = false;
                if (portal != null) wipeNow();
                ViewGroup parent = (ViewGroup) getBridge().getWebView().getParent();
                portal = new PortalView(getActivity(), parent, host, this);
                portal.open(url, buildType(), topPx(), belowAppPx() + bottom);
                hourStartedAt = SystemClock.elapsedRealtime();
                shown(true);
                call.resolve();
            } catch (IllegalArgumentException e) {
                call.reject("BAD_ADDRESS");
            } catch (RuntimeException e) {
                // Whatever else went wrong building the view: leave nothing half-built, and let
                // the page show "could not open" instead of the app dying.
                wipeNow();
                call.reject("FAILED");
            }
        });
    }

    /** Brings the kept page back (the My HR tab) and sets the bar's height. */
    @PluginMethod
    public void show(PluginCall call) {
        int bottom = bottomPx(call);
        getActivity().runOnUiThread(() -> {
            if (portal == null || !portal.isBuilt() || hourIsOver()) {
                if (portal != null) wipeNow();
                call.reject("LOCKED");
                return;
            }
            portal.setFrame(topPx(), belowAppPx() + bottom);
            portal.show();
            shown(true);
            call.resolve();
        });
    }

    /** Hides the page for the Check in tab. The page is kept, paused. */
    @PluginMethod
    public void hide(PluginCall call) {
        getActivity().runOnUiThread(() -> {
            lockedShown = false;
            if (portal != null) portal.hide();
            shown(false);
            call.resolve();
        });
    }

    /** The bar's height changed (a strip appeared or went). */
    @PluginMethod
    public void setBottom(PluginCall call) {
        int bottom = bottomPx(call);
        getActivity().runOnUiThread(() -> {
            if (portal != null) portal.setFrame(topPx(), belowAppPx() + bottom);
            call.resolve();
        });
    }

    /** Sign out, a block, the hour's end: destroys the view and empties the portal's data. */
    @PluginMethod
    public void wipe(PluginCall call) {
        getActivity().runOnUiThread(() -> {
            lockedShown = false;
            wipeNow();
            call.resolve();
        });
    }

    private void wipeNow() {
        if (portal != null) portal.wipe();
        else {
            PortalView.emptyProfile();     // no view, but the profile may still hold a page's data (F-2)
            PortalView.deletePayslips(getContext());
        }
        portal = null;
        hourStartedAt = -1;
        shown(false);
    }

    /** The Activity is going (Back on Android 11 and older, a rebuild): nothing of the page may outlast it. */
    @Override
    protected void handleOnDestroy() {
        wipeNow();
        super.handleOnDestroy();
    }

    /** The recent-apps picture is switched off while pay can be on screen (Android 13 and newer). */
    private void shown(boolean on) {
        visible = on;
        if (Build.VERSION.SDK_INT >= 33) {
            getActivity().setRecentsScreenshotEnabled(!on);
        }
    }

    /** Back: the page goes back inside itself first. */
    boolean goBack() {
        return visible && portal != null && portal.goBack();
    }

    /** Back on a page with no history: the app page switches to the Check in tab. */
    void backToCheckIn() {
        lockedShown = false;
        tell("back");
    }

    boolean showing() {
        return lockedShown || (visible && portal != null && portal.isBuilt());
    }

    void chooserResult(int resultCode, Intent data) {
        if (portal != null) portal.chooserResult(resultCode, data);
    }

    // ── what the My HR view tells us ─────────────────────────────────────────

    @Override
    public void onEvent(String kind) {
        if ("ended".equals(kind)) {
            wipeNow();
            lockedShown = true;
        }
        tell(kind);
    }

    @Override
    public void onPayslipReady(File pdf) {
        Activity activity = getActivity();
        try {
            Uri uri = FileProvider.getUriForFile(activity, activity.getPackageName() + ".fileprovider", pdf);
            Intent view = new Intent(Intent.ACTION_VIEW);
            view.setDataAndType(uri, "application/pdf");
            view.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            activity.startActivity(view);
            tell("payslip-ready");
        } catch (ActivityNotFoundException | IllegalArgumentException e) {
            tell("payslip-no-viewer");
        }
    }
}
