package co.alvoraa.app;

import java.net.URI;
import java.net.URISyntaxException;

/**
 * Which download the My HR view may keep (slice 193, SEC-8): a payslip, and
 * nothing else. Pure, so a JUnit test proves each refusal.
 */
final class PayslipRules {
    static final String PATH = "/api/method/alvoraa_portal.hr_api.download_payslip";
    static final long MAX_BYTES = 5L * 1024 * 1024;

    private PayslipRules() {}

    private static URI parse(String address) {
        if (address == null || address.length() > 600) return null;
        try {
            return new URI(address);
        } catch (URISyntaxException e) {
            return null;
        }
    }

    private static boolean onTheTenantHost(URI uri, String tenantHost) {
        return uri != null && tenantHost != null && "https".equals(uri.getScheme())
                && uri.getRawUserInfo() == null && uri.getPort() == -1
                && tenantHost.equals(uri.getHost());
    }

    /** The address the page asked to download: https, the tenant host, the payslip path. */
    static boolean addressOk(String address, String tenantHost) {
        URI uri = parse(address);
        return onTheTenantHost(uri, tenantHost) && PATH.equals(uri.getRawPath());
    }

    /** Where a redirect may lead: https and the same host. */
    static boolean redirectOk(String address, String tenantHost) {
        return onTheTenantHost(parse(address), tenantHost);
    }

    /** The answer: it says PDF, it starts with %PDF, and it is small enough. */
    static boolean answerOk(String contentType, byte[] firstBytes, long length) {
        if (contentType == null || !contentType.toLowerCase().startsWith("application/pdf")) return false;
        if (length < 0 || length > MAX_BYTES) return false;
        return firstBytes != null && firstBytes.length >= 4
                && firstBytes[0] == '%' && firstBytes[1] == 'P' && firstBytes[2] == 'D' && firstBytes[3] == 'F';
    }
}
