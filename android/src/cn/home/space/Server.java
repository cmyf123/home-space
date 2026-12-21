package cn.home.space;

import java.io.IOException;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Locale;

final class Server {
    final String origin;
    final String password;

    Server(String password) {
        this("http://192.168.31.58:2000", password);
    }

    Server(String address, String password) {
        String value = address.trim();
        boolean implicit = !value.contains("://");
        URI uri = URI.create(implicit ? "http://" + value : value);
        int port = uri.getPort();
        String scheme = uri.getScheme().toLowerCase(Locale.ROOT);
        if (!(scheme.equals("http") || scheme.equals("https")) || uri.getHost() == null
                || uri.getRawUserInfo() != null || uri.getRawQuery() != null || uri.getRawFragment() != null
                || !uri.getRawPath().matches("/?") || port == 0 || port > 65535
                || uri.getRawAuthority().endsWith(":") || uri.getHost().contains("%")) {
            throw new IllegalArgumentException();
        }
        if (implicit && port == -1) port = 3000;
        if (port == (scheme.equals("https") ? 443 : 80)) port = -1;
        origin = scheme + "://" + uri.getHost().toLowerCase(Locale.ROOT) + (port < 0 ? "" : ":" + port);
        this.password = password;
    }

    boolean owns(String url) {
        return url != null && url.startsWith(origin + "/");
    }

    boolean isFile(String url) {
        return owns(url) && url.substring(origin.length()).matches("/api/media/[a-zA-Z0-9_-]+/file");
    }

    HttpURLConnection open(String url) throws IOException {
        if (!owns(url)) throw new IOException("地址不匹配");
        HttpURLConnection connection = (HttpURLConnection) new URL(url).openConnection();
        connection.setConnectTimeout(6000);
        connection.setReadTimeout(30000);
        connection.setInstanceFollowRedirects(false);
        connection.setUseCaches(false);
        if (!password.isEmpty()) {
            byte[] pair = ("home:" + password).getBytes(StandardCharsets.UTF_8);
            connection.setRequestProperty("Authorization", "Basic " + Base64.getEncoder().encodeToString(pair));
        }
        return connection;
    }
}
