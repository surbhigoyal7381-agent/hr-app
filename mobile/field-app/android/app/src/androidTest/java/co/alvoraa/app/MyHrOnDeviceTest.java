package co.alvoraa.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.view.ViewGroup;
import android.webkit.WebView;
import androidx.test.ext.junit.rules.ActivityScenarioRule;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;

/**
 * Slice 193, review B-1: drives the REAL MyHr plugin and the REAL PortalView inside the REAL
 * MainActivity on a device. The page itself is never reached (the name does not resolve here);
 * what is proven is that building the view, framing it, showing, hiding and wiping do not
 * throw. Test code only: it is not part of any APK that is handed out. The host rule is untouched:
 * the address is a well-formed company address on a debug build.
 */
@RunWith(AndroidJUnit4.class)
public class MyHrOnDeviceTest {
    @Rule public ActivityScenarioRule<MainActivity> rule = new ActivityScenarioRule<>(MainActivity.class);

    private static final String TICKET = "A".repeat(43);
    private static final String ADDRESS =
            "https://ppj.alvoraa.co/api/method/alvoraa_portal.field_app_portal_bridge.open_my_hr?t=" + TICKET;

    /** Runs a script in the app's own page and waits for the string it leaves in window.__out. */
    private String page(String script) throws Exception {
        final AtomicReference<WebView> web = new AtomicReference<>();
        final CountDownLatch have = new CountDownLatch(1);
        rule.getScenario().onActivity(a -> { web.set(a.getBridge().getWebView()); have.countDown(); });
        assertTrue(have.await(20, TimeUnit.SECONDS));
        final AtomicReference<String> out = new AtomicReference<>("");
        rule.getScenario().onActivity(a -> web.get().evaluateJavascript("window.__out=null;" + script, null));
        for (int i = 0; i < 80; i++) {
            Thread.sleep(250);
            final CountDownLatch got = new CountDownLatch(1);
            rule.getScenario().onActivity(a -> web.get().evaluateJavascript("window.__out", v -> { out.set(v); got.countDown(); }));
            got.await(5, TimeUnit.SECONDS);
            if (out.get() != null && !"null".equals(out.get())) return out.get();
        }
        return "TIMEOUT";
    }

    private static String call(String method, String arg) {
        return "Capacitor.registerPlugin('MyHr')." + method + "(" + arg + ")";
    }

    @Test
    public void openShowHideWipeThroughThePluginDoNotCrashAndDrawAViewInTheRightPlace() throws Exception {
        // wait for the bundled page and its Capacitor bridge
        for (int i = 0; i < 80 && !page("window.__out=String(typeof Capacitor)").contains("object"); i++) { /* retry */ }
        String steps = "(async function(){var P=Capacitor.registerPlugin('MyHr');var r=[];"
                + "try{var s=await P.state();r.push('state:'+s.supported+'/'+s.open);"
                + "if(!s.supported){window.__out=JSON.stringify(r);return;}"
                + "await P.open({url:'" + ADDRESS + "',bottom:56});r.push('open');"
                + "var s2=await P.state();r.push('open?'+s2.open);"
                + "await P.setBottom({bottom:80});r.push('setBottom');"
                + "await P.hide();r.push('hide');"
                + "await P.show({bottom:56});r.push('show');"
                + "await P.wipe();r.push('wipe');"
                + "var s3=await P.state();r.push('after:'+s3.open);"
                + "}catch(e){r.push('ERR:'+(e&&e.message||e));}"
                + "window.__out=JSON.stringify(r);})()";
        String result = page(steps);
        assertTrue("the plugin answered: " + result, result.contains("state:true"));
        assertTrue(result, result.contains("\"open\""));
        assertTrue(result, result.contains("open?true"));
        assertTrue(result, result.contains("\"setBottom\"") && result.contains("\"hide\"") && result.contains("\"show\""));
        assertTrue(result, result.contains("after:false"));
        assertTrue("no step failed: " + result, !result.contains("ERR"));
    }

    @Test
    public void theViewKeepsOneChildOfTheBridgeLayoutAndLeavesItWhenWiped() throws Exception {
        final AtomicReference<String> seen = new AtomicReference<>("");
        rule.getScenario().onActivity(a -> {
            ViewGroup parent = (ViewGroup) a.getBridge().getWebView().getParent();
            int before = parent.getChildCount();
            PortalView v = new PortalView(a, parent, "ppj.alvoraa.co", new PortalView.Listener() {
                @Override public void onEvent(String kind) { }
                @Override public void onPayslipReady(java.io.File pdf) { }
            });
            v.open(ADDRESS, "debug", 40, 120);
            int during = parent.getChildCount();
            v.setFrame(10, 20);
            v.hide();
            v.show();
            v.wipe();
            seen.set(before + "/" + during + "/" + parent.getChildCount());
        });
        String[] n = seen.get().split("/");
        assertEquals(Integer.parseInt(n[0]) + 1, Integer.parseInt(n[1]));
        assertEquals(n[0], n[2]);
    }
}
