package co.alvoraa.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;
import org.junit.Test;

/** Slice 193, SEC-5 and OPS-20: the My HR view opens one host and nothing else. */
public class HostRuleTest {
    private static final String CODE = "AAAAAAAAAAAAAAAAAAAAbbbbbbbbbbbbbbbbbbbbxyz"; // 43 characters
    private static final String OPEN = "https://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE;

    @Test
    public void theSharedHostCasesGiveTheSameAnswerAsTheWebRule() throws Exception {
        List<String> lines = Files.readAllLines(new File("../../test/host-cases.tsv").toPath(), StandardCharsets.UTF_8);
        int cases = 0;
        for (String line : lines) {
            if (line.startsWith("#") || line.isEmpty()) continue;
            String[] part = line.split("\t", -1);
            boolean expected = "1".equals(part[2]);
            assertEquals("host=" + part[0] + " build=" + part[1], expected, HostRule.hostIsAllowed(part[0], part[1]));
            cases++;
        }
        assertTrue("the shared file was not read", cases >= 15);
    }

    @Test
    public void theOpeningAddressIsExactlyTheOpenPathWithAFortyThreeCharacterTicket() {
        assertEquals(OPEN, HostRule.openingAddress(OPEN, "release"));
        String[] bad = {
            "http://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE,
            "https://evil.example" + HostRule.OPEN_PATH + "?t=" + CODE,
            "https://alvoraa.co.evil.com" + HostRule.OPEN_PATH + "?t=" + CODE,
            "https://x.alvoraa.co@evil.com" + HostRule.OPEN_PATH + "?t=" + CODE,
            "https://a:b@ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE,
            "https://ppj.alvoraa.co:8443" + HostRule.OPEN_PATH + "?t=" + CODE,
            "https://ppj.alvoraa.co/login?t=" + CODE,
            "https://ppj.alvoraa.co" + HostRule.OPEN_PATH,
            "https://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE.substring(1),
            "https://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE + "A",
            "https://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE + "&x=1",
            "https://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE + "#frag",
            "https://ppj.alvoraa.co\\@evil.com" + HostRule.OPEN_PATH + "?t=" + CODE,
            "https://ppj.alvoraa.co." + HostRule.OPEN_PATH + "?t=" + CODE,
            "javascript:alert(1)//ppj.alvoraa.co",
            "https://ppj.dev.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE, // a dev host on a release build
            "", null,
        };
        for (String address : bad) {
            assertThrows(String.valueOf(address), IllegalArgumentException.class,
                    () -> HostRule.openingAddress(address, "release"));
        }
        // the same dev host is fine on a pilot build
        String dev = "https://ppj.dev.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + CODE;
        assertEquals(dev, HostRule.openingAddress(dev, "pilot"));
    }

    @Test
    public void everyNavigationIsJudgedAgainstTheOneTenantHost() {
        String host = "ppj.alvoraa.co";
        assertEquals(HostRule.LOAD, HostRule.decide("https://ppj.alvoraa.co/hrms-employee?from=app", host));
        assertEquals(HostRule.REFUSE, HostRule.decide("http://ppj.alvoraa.co/x", host));
        assertEquals(HostRule.REFUSE, HostRule.decide("https://ppj.alvoraa.co:8443/x", host));
        assertEquals(HostRule.REFUSE, HostRule.decide("https://a:b@ppj.alvoraa.co/x", host));
        assertEquals(HostRule.OUTSIDE, HostRule.decide("https://example.com/x", host));
        assertEquals(HostRule.OUTSIDE, HostRule.decide("https://alvoraa.co.evil.com/x", host));
        assertEquals(HostRule.OUTSIDE, HostRule.decide("https://x.alvoraa.co@evil.com/x", host));
        assertEquals(HostRule.OUTSIDE, HostRule.decide("https://other.alvoraa.co/x", host)); // another tenant is not ours
        assertEquals(HostRule.DIALLER, HostRule.decide("tel:+911234567890", host));
        assertEquals(HostRule.MAIL, HostRule.decide("mailto:hr@example.com", host));
        String[] refused = {
            "intent://scan/#Intent;scheme=zxing;end", "file:///data/data/x", "content://x/y",
            "javascript:alert(1)", "data:text/html,x", "blob:https://ppj.alvoraa.co/abc",
            "market://details?id=x", "android-app://x", "sms:123", "ftp://ppj.alvoraa.co/x", "", null,
        };
        for (String address : refused) {
            assertEquals(String.valueOf(address), HostRule.REFUSE, HostRule.decide(address, host));
        }
    }

    @Test
    public void theTwoSignInPagesAreRecognised() {
        assertTrue(HostRule.isSignInPage("https://ppj.alvoraa.co/login"));
        assertTrue(HostRule.isSignInPage("https://ppj.alvoraa.co/login?redirect-to=%2Fhrms-employee"));
        assertTrue(HostRule.isSignInPage("https://ppj.alvoraa.co/alvoraa-login?x=1"));
        assertFalse(HostRule.isSignInPage("https://ppj.alvoraa.co/hrms-employee?from=app"));
        assertFalse(HostRule.isSignInPage("https://ppj.alvoraa.co/login-help"));
    }

    /** The page-start check (security m-3) must not end My HR on the opening page, its portal pages, or the wipe's own address. */
    @Test
    public void thePageStartCheckLetsTheTenantsPagesThroughAndStopsEverythingElse() {
        String host = "ppj.alvoraa.co";
        String opening = "https://ppj.alvoraa.co" + HostRule.OPEN_PATH + "?t=" + "A".repeat(43);
        assertEquals(HostRule.LOAD, HostRule.decide(opening, host));
        assertEquals(HostRule.LOAD, HostRule.decide("https://ppj.alvoraa.co/hrms-employee?from=app", host));
        assertEquals(HostRule.OUTSIDE, HostRule.decide("https://evil.example/", host));
        assertEquals(HostRule.REFUSE, HostRule.decide("http://ppj.alvoraa.co/x", host));
        assertEquals(HostRule.REFUSE, HostRule.decide("about:blank", host));
    }
}
