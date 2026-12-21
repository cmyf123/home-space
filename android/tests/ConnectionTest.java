package cn.home.space;

import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class ConnectionTest {
    private static byte[] read(HttpURLConnection c, int status) throws Exception {
        try {
            if (c.getResponseCode() != status) throw new AssertionError(c.getResponseCode());
            if (status == 401) return null;
            return c.getInputStream().readAllBytes();
        } finally {
            c.disconnect();
        }
    }

    public static void main(String[] args) throws Exception {
        Server home = new Server("test");
        assert home.origin.equals("http://192.168.31.58:2000");
        assert home.password.equals("test");
        assert !home.owns("http://192.168.31.58:3000/");
        assert new Server("192.168.0.8", "").origin.equals("http://192.168.0.8:3000");
        assert new Server("https://Home.local:443/", "").origin.equals("https://home.local");
        for (String bad : new String[]{"", "file:///etc", "http://user@home", "home:70000", "home/a", "home?q"}) {
            try {
                new Server(bad, "");
                throw new AssertionError(bad);
            } catch (IllegalArgumentException expected) {}
        }
        Server s = new Server(args[0], System.getenv("HOME_PASSWORD"));
        assert !s.owns(s.origin + ".evil/");
        assert !s.isFile(s.origin + "/api/media/../file");
        String session = s.origin + "/api/admin/session";
        read(new Server(s.origin, "wrong").open(session), 401);
        assert new String(read(s.open(session), 200), StandardCharsets.UTF_8).contains("\"configured\"");
        read(s.open(s.origin + "/api/media"), 200);
        byte[] data = "安卓文件测试".getBytes(StandardCharsets.UTF_8);
        HttpURLConnection upload = s.open(s.origin + "/api/files?name=android.txt");
        upload.setRequestMethod("POST");
        upload.setDoOutput(true);
        upload.setRequestProperty("X-Home-Space", "1");
        upload.setFixedLengthStreamingMode(data.length);
        try (var out = upload.getOutputStream()) { out.write(data); }
        Matcher id = Pattern.compile("\"id\"\\s*:\\s*\"([a-f0-9]+)\"").matcher(
                new String(read(upload, 201), StandardCharsets.UTF_8));
        assert id.find();
        String file = s.origin + "/api/media/" + id.group(1) + "/file";
        assert s.isFile(file);
        assert Arrays.equals(data, read(s.open(file), 200));
        System.out.println("Android server connection OK");
    }
}
