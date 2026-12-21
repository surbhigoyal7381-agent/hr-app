package co.alvoraa.app;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.regex.Pattern;

/**
 * Which addresses the My HR view may open (slice 193, SEC-5). Pure: no Android
 * class, so the same hostile cases that test web/js/host-check.js run here as a
 * plain JUnit test (test/host-cases.tsv).
 *
 * The host rule is the same one host-check.js uses: <tenant>.alvoraa.co on every
 * build, <tenant>.dev.alvoraa.co on debug and pilot builds only. A node test reads
 * BASE_DOMAIN and LABEL_PATTERN from this file and compares them with host-check.js.
 */
final class HostRule {
    static final String BASE_DOMAIN = "alvoraa.co";
    static final String LABEL_PATTERN = "^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$";
    static final String OPEN_PATH = "/api/method/alvoraa_portal.field_app_portal_bridge.open_my_hr";
    static final String TICKET_PATTERN = "^[A-Za-z0-9_-]{43}$";

    static final int LOAD = 0;      // inside the My HR view
    static final int OUTSIDE = 1;   // another web site: the phone's browser, plain
    static final int DIALLER = 2;   // tel:
    static final int MAIL = 3;      // mailto:
    static final int REFUSE = 4;    // everything else

    private static final Pattern LABEL = Pattern.compile(LABEL_PATTERN);
    private static final Pattern TICKET = Pattern.compile(TICKET_PATTERN);

    private HostRule() {}

    static boolean hostIsAllowed(String host, String buildType) {
        if (!"debug".equals(buildType) && !"pilot".equals(buildType) && !"release".equals(buildType)) return false;
        if (host == null) return false;
        String suffix = "." + BASE_DOMAIN;
        if (host.length() <= suffix.length() || !host.endsWith(suffix)) return false;
        String[] labels = host.substring(0, host.length() - suffix.length()).split("\\.", -1);
        for (String label : labels) {
            if (!LABEL.matcher(label).matches() || label.startsWith("xn--")) return false;
        }
        if (labels.length == 1) return true;
        return labels.length == 2 && "dev".equals(labels[1]) && !"release".equals(buildType);
    }

    private static URI parse(String address) {
        if (address == null || address.length() > 600) return null;
        try {
            return new URI(address);
        } catch (URISyntaxException e) {
            return null;
        }
    }

    /** The host of a plain https address with no user part and no port, else null. */
    static String tenantHostOf(String address, String buildType) {
        URI uri = parse(address);
        if (uri == null || !"https".equals(uri.getScheme())) return null;
        if (uri.getRawUserInfo() != null || uri.getPort() != -1 || uri.getHost() == null) return null;
        String host = uri.getHost();
        return hostIsAllowed(host, buildType) ? host : null;
    }

    /**
     * The one address the My HR view is ever first pointed at: https, an allowed
     * host, the open path, and a query that is exactly t=<43 characters>.
     * Returns the address, or throws IllegalArgumentException.
     */
    static String openingAddress(String address, String buildType) {
        String host = tenantHostOf(address, buildType);
        URI uri = parse(address);
        if (host == null || uri == null || !OPEN_PATH.equals(uri.getRawPath())
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("not the My HR opening address");
        }
        String query = uri.getRawQuery();
        if (query == null || !query.startsWith("t=") || !TICKET.matcher(query.substring(2)).matches()) {
            throw new IllegalArgumentException("not the My HR opening address");
        }
        return address;
    }

    /** What to do with an address the page wants to go to. */
    static int decide(String address, String tenantHost) {
        URI uri = parse(address);
        if (uri == null || uri.getScheme() == null) return REFUSE;
        String scheme = uri.getScheme().toLowerCase();
        if ("tel".equals(scheme)) return DIALLER;
        if ("mailto".equals(scheme)) return MAIL;
        if (!"https".equals(scheme) && !"http".equals(scheme)) return REFUSE;
        if (uri.getHost() == null) return REFUSE;
        boolean ours = tenantHost != null && tenantHost.equals(uri.getHost().toLowerCase());
        if (ours) {
            // Never over plain http, never with a user part or a port.
            boolean clean = "https".equals(scheme) && uri.getRawUserInfo() == null && uri.getPort() == -1;
            return clean ? LOAD : REFUSE;
        }
        return OUTSIDE;
    }

    /** The sign-in pages. Reaching one means the session is over. */
    static boolean isSignInPage(String address) {
        URI uri = parse(address);
        if (uri == null) return false;
        String path = uri.getPath();   // percent-escapes decoded once, as the server does
        if (path == null) return false;
        // The same page however it is spelled: case, doubled or trailing slashes.
        path = path.toLowerCase(java.util.Locale.ROOT).replaceAll("/{2,}", "/");
        if (path.length() > 1 && path.endsWith("/")) path = path.substring(0, path.length() - 1);
        return "/login".equals(path) || "/alvoraa-login".equals(path);
    }
}
