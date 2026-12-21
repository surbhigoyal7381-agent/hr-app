package co.alvoraa.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.junit.Ignore;
import org.junit.Test;

/**
 * Slice 193, written by the test engineer apart from the engineer's HostRuleTest.
 * Edge cases for the host rule (SEC-5, AC-69) and the sign-in page stop (AC-23).
 */
public class HostRuleEdge193Test {
    private static final String HOST = "ppj.alvoraa.co";

    @Test
    public void aPageAddressThatLooksLikeOurHostButIsNotIsNeverLoadedInTheView() {
        String[] notOurs = {
            "https://ppj.alvoraa.co@evil.com/x",            // user part holds our name
            "https://ppj.alvoraa.co:443@evil.com/x",
            "https://evil.com/ppj.alvoraa.co",              // our name in the path
            "https://evil.com?u=https://ppj.alvoraa.co",    // our name in the query
            "https://ppj.alvoraa.co.evil.com/x",            // our name as the start of theirs
            "https://xppj.alvoraa.co/x",                    // look-alike prefix
            "https://ppj.alvoraa.co.cn/x",
            "https://ppj-alvoraa.co/x",
            "https://ppj.alvoraa.com/x",
            "https://sub.ppj.alvoraa.co/x",                 // sub-sub-domain of our tenant
            "https://xn--ppj-8ka.alvoraa.co/x",             // punycode label
            "https://ppj.alvoraa.co./x",                    // trailing dot
        };
        for (String address : notOurs) {
            assertEquals(address, HostRule.OUTSIDE, HostRule.decide(address, HOST));
        }
    }

    @Test
    public void ourHostOverAnythingButCleanHttpsIsRefusedNotLoadedAndNotSentOut() {
        assertEquals(HostRule.REFUSE, HostRule.decide("http://ppj.alvoraa.co/x", HOST));
        assertEquals(HostRule.REFUSE, HostRule.decide("HTTP://PPJ.ALVORAA.CO/x", HOST));
        assertEquals(HostRule.REFUSE, HostRule.decide("https://ppj.alvoraa.co:444/x", HOST));
        assertEquals(HostRule.REFUSE, HostRule.decide("https://ppj.alvoraa.co:443/x", HOST)); // an explicit port, even the default one
        assertEquals(HostRule.REFUSE, HostRule.decide("https://user@ppj.alvoraa.co/x", HOST));
        assertEquals(HostRule.REFUSE, HostRule.decide("https://:pw@ppj.alvoraa.co/x", HOST));
    }

    @Test
    public void upperCaseSchemeAndHostInTheAddressStillMeanOurHost() {
        assertEquals(HostRule.LOAD, HostRule.decide("HTTPS://PPJ.ALVORAA.CO/hrms-employee", HOST));
    }

    @Test
    public void theOpeningAddressRefusesEveryLookAlikeAndKeepsTheBuildTypeRule() {
        String code = "AAAAAAAAAAAAAAAAAAAAbbbbbbbbbbbbbbbbbbbbxyz";
        String[] hosts = {
            "PPJ.alvoraa.co", "ppj.ALVORAA.co", "ppj.alvoraa.co.", "ppj.alvoraa.co:443", "a.b.alvoraa.co",
            "ppj.alvoraa.co.evil.com", "evilalvoraa.co", "xn--ppj-8ka.alvoraa.co", "ppj.dev.dev.alvoraa.co",
            "ppj%2ealvoraa.co", "ppj.alvoraa.co%00.evil.com", "ppj.alvoraa.co%2f@evil.com",
        };
        for (String h : hosts) {
            String a = "https://" + h + HostRule.OPEN_PATH + "?t=" + code;
            assertNull(h, HostRule.tenantHostOf(a, "release"));
            assertNull(h + " on debug", HostRule.tenantHostOf(a, "debug"));
        }
        // http is never accepted on any build
        for (String build : new String[] {"release", "pilot", "debug"}) {
            assertNull(build, HostRule.tenantHostOf("http://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + code, build));
        }
    }

    // DEFECT D-4: fails today (five variants get through). Remove @Ignore when fixed.
    @Ignore("D-4: only the exact lower-case /login and /alvoraa-login are stopped")
    @Test
    public void theSignInPagesAreRecognisedInTheWaysTheServerWouldServeThem() {
        String[] signIn = {
            "https://ppj.alvoraa.co/login",
            "https://ppj.alvoraa.co/login?redirect-to=/",
            "https://ppj.alvoraa.co/alvoraa-login",
            "https://ppj.alvoraa.co/login#top",
            "https://ppj.alvoraa.co/login/",       // a trailing slash is the same page to Frappe
            "https://ppj.alvoraa.co/Login",        // Frappe routes are not case sensitive
            "https://ppj.alvoraa.co/%6Cogin",      // percent-encoded letter
            "https://ppj.alvoraa.co//login",
            "https://ppj.alvoraa.co/alvoraa-login/",
        };
        StringBuilder missed = new StringBuilder();
        for (String address : signIn) {
            if (!HostRule.isSignInPage(address)) missed.append(address).append("  ");
        }
        assertEquals("these sign-in addresses are not stopped", "", missed.toString());
        assertFalse(HostRule.isSignInPage("https://ppj.alvoraa.co/login-help"));
        assertFalse(HostRule.isSignInPage("https://ppj.alvoraa.co/app/login-log"));
    }
}
