package co.alvoraa.app;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

/** Slice 193, SEC-8: a payslip is kept, and nothing else. */
public class PayslipRulesTest {
    private static final String HOST = "ppj.alvoraa.co";
    private static final String GOOD = "https://ppj.alvoraa.co" + PayslipRules.PATH + "?name=SAL-SLP-2026-00001";
    private static final byte[] PDF = {'%', 'P', 'D', 'F', '-'};

    @Test
    public void onlyThePayslipAddressOnTheTenantHostIsAccepted() {
        assertTrue(PayslipRules.addressOk(GOOD, HOST));
        assertFalse("http", PayslipRules.addressOk(GOOD.replace("https", "http"), HOST));
        assertFalse("another host", PayslipRules.addressOk(GOOD.replace("ppj.alvoraa.co", "evil.example"), HOST));
        assertFalse("our name inside theirs", PayslipRules.addressOk(GOOD.replace("ppj.alvoraa.co", "ppj.alvoraa.co.evil.com"), HOST));
        assertFalse("another path", PayslipRules.addressOk("https://ppj.alvoraa.co/api/method/alvoraa_portal.hr_api.get_payslips", HOST));
        assertFalse("a file", PayslipRules.addressOk("https://ppj.alvoraa.co/files/secret.pdf", HOST));
        assertFalse("a user part", PayslipRules.addressOk("https://x.alvoraa.co@evil.com" + PayslipRules.PATH, HOST));
        assertFalse("a port", PayslipRules.addressOk("https://ppj.alvoraa.co:8443" + PayslipRules.PATH, HOST));
        assertFalse("a blob", PayslipRules.addressOk("blob:https://ppj.alvoraa.co/abc", HOST));
        assertFalse("nothing", PayslipRules.addressOk(null, HOST));
        assertFalse("no host known", PayslipRules.addressOk(GOOD, null));
    }

    @Test
    public void aRedirectMustStayOnTheSameHostOverHttps() {
        assertTrue(PayslipRules.redirectOk("https://ppj.alvoraa.co/somewhere", HOST));
        assertFalse(PayslipRules.redirectOk("http://ppj.alvoraa.co/somewhere", HOST));
        assertFalse(PayslipRules.redirectOk("https://evil.example/somewhere", HOST));
        assertFalse(PayslipRules.redirectOk("https://other.alvoraa.co/somewhere", HOST));
    }

    @Test
    public void theAnswerMustBeAPdfThatStartsWithPdfAndIsNotTooBig() {
        assertTrue(PayslipRules.answerOk("application/pdf", PDF, 1000));
        assertTrue(PayslipRules.answerOk("application/pdf; charset=binary", PDF, PayslipRules.MAX_BYTES));
        assertFalse("says html", PayslipRules.answerOk("text/html", PDF, 1000));
        assertFalse("no type", PayslipRules.answerOk(null, PDF, 1000));
        assertFalse("starts wrong", PayslipRules.answerOk("application/pdf", new byte[] {'<', 'h', 't', 'm'}, 1000));
        assertFalse("too short", PayslipRules.answerOk("application/pdf", new byte[] {'%', 'P'}, 1000));
        assertFalse("too big", PayslipRules.answerOk("application/pdf", PDF, PayslipRules.MAX_BYTES + 1));
    }
}
