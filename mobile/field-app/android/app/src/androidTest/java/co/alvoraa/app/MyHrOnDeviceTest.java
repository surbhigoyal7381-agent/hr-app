package co.alvoraa.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.view.ViewGroup;
import com.getcapacitor.JSObject;
import com.getcapacitor.PluginCall;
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
 * MainActivity on a device. RUN IT WITH THE DEVICE OFFLINE (aeroplane mode): every *.alvoraa.co name
 * resolves, so an online run would send one made-up, refused ticket to the dev site. The page is not needed;
 * what is proven is that building the view, framing it, showing, hiding and wiping do not
 * throw. Test code only: it is not part of any APK that is handed out. The host rule is untouched:
 * the address is a well-formed company address on a debug build.
 */
@RunWith(AndroidJUnit4.class)
public class MyHrOnDeviceTest {
    @Rule public ActivityScenarioRule<MainActivity> rule = new ActivityScenarioRule<>(MainActivity.class);

    private static final String TICKET = "A".repeat(43);
    private static final String ADDRESS =
            "https://dev.alvoraa.co/api/method/alvoraa_portal.field_app_portal_bridge.open_my_hr?t=" + TICKET;

    /** A plugin call that records how it ended, so the real plugin methods can be driven without the page. */
    private static final class Recorder extends PluginCall {
        final CountDownLatch done = new CountDownLatch(1);
        volatile String outcome;
        volatile JSObject answer;

        Recorder(JSObject data) { super(null, "MyHr", "test", "test", data); }

        @Override public void resolve(JSObject data) { answer = data; outcome = "resolved"; done.countDown(); }
        @Override public void resolve() { resolve(new JSObject()); }
        @Override public void reject(String msg) { outcome = "rejected:" + msg; done.countDown(); }
        @Override public void reject(String msg, Exception ex) { reject(msg); }
        @Override public void reject(String msg, String code) { reject(msg); }
    }

    private String callPlugin(String method, JSObject data) throws Exception {
        final AtomicReference<MyHrPlugin> plugin = new AtomicReference<>();
        final CountDownLatch have = new CountDownLatch(1);
        rule.getScenario().onActivity(a -> {
            plugin.set((MyHrPlugin) a.getBridge().getPlugin("MyHr").getInstance());
            have.countDown();
        });
        assertTrue(have.await(60, TimeUnit.SECONDS));
        Recorder call = new Recorder(data);
        switch (method) {
            case "state": plugin.get().state(call); break;
            case "open": plugin.get().open(call); break;
            case "setBottom": plugin.get().setBottom(call); break;
            case "hide": plugin.get().hide(call); break;
            case "show": plugin.get().show(call); break;
            default: plugin.get().wipe(call);
        }
        assertTrue(method + " answered", call.done.await(120, TimeUnit.SECONDS));
        return call.outcome + (call.answer == null ? "" : " " + call.answer);
    }

    @Test
    public void openShowHideWipeThroughThePluginDoNotCrashAndDrawAViewInTheRightPlace() throws Exception {
        String state = callPlugin("state", new JSObject());
        assertTrue("the phone can hold the portal apart: " + state, state.contains("\"supported\":true"));
        assertTrue(callPlugin("open", new JSObject().put("url", ADDRESS).put("bottom", 56)).startsWith("resolved"));
        assertTrue(callPlugin("state", new JSObject()).contains("\"open\":true"));
        assertTrue(callPlugin("setBottom", new JSObject().put("bottom", 80)).startsWith("resolved"));
        assertTrue(callPlugin("hide", new JSObject()).startsWith("resolved"));
        assertTrue(callPlugin("show", new JSObject().put("bottom", 56)).startsWith("resolved"));
        assertTrue(callPlugin("wipe", new JSObject()).startsWith("resolved"));
        assertTrue(callPlugin("state", new JSObject()).contains("\"open\":false"));
        // a second hour: after the wipe the kept page is gone, so show says LOCKED
        assertEquals("rejected:LOCKED", callPlugin("show", new JSObject().put("bottom", 56)));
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
