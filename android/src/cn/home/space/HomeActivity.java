package cn.home.space;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.webkit.*;
import android.widget.*;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public final class HomeActivity extends Activity {
    private static final int UPLOAD = 1, SAVE = 2;
    private final ExecutorService worker = Executors.newCachedThreadPool();
    private FrameLayout root;
    private WebView web;
    private View fullscreen;
    private WebChromeClient.CustomViewCallback exitVideo;
    private ValueCallback<Uri[]> chooser;
    private String pendingUrl;
    private Server server;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        root.setFitsSystemWindows(true);
        setContentView(root);
        connectScreen("");
    }

    private void connectScreen(String message) {
        closeWeb();
        root.removeAllViews();
        getLayoutInflater().inflate(R.layout.connect, root);
        EditText address = findViewById(R.id.address);
        EditText password = findViewById(R.id.password);
        TextView status = findViewById(R.id.status);
        Button connect = findViewById(R.id.connect);
        address.setText(getPreferences(0).getString("address", ""));
        status.setText(message);
        password.setOnEditorActionListener((v, action, event) -> {
            if (action != EditorInfo.IME_ACTION_DONE) return false;
            return connect.performClick();
        });
        connect.setOnClickListener(v -> {
            Server target;
            try {
                target = new Server(address.getText().toString(), password.getText().toString());
            } catch (IllegalArgumentException e) {
                status.setText("请填写主机和端口，例如 192.168.1.10:3000");
                return;
            }
            getSystemService(InputMethodManager.class).hideSoftInputFromWindow(v.getWindowToken(), 0);
            connect.setEnabled(false);
            address.setEnabled(false);
            password.setEnabled(false);
            status.setText("正在连接…");
            worker.execute(() -> {
                String error = probe(target);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    if (error == null) {
                        getPreferences(0).edit().putString("address", target.origin).apply();
                        password.setText("");
                        openSite(target);
                    } else {
                        connect.setEnabled(true);
                        address.setEnabled(true);
                        password.setEnabled(true);
                        status.setText(error);
                    }
                });
            });
        });
    }

    private String probe(Server target) {
        HttpURLConnection c = null;
        try {
            c = target.open(target.origin + "/api/admin/session");
            c.setReadTimeout(8000);
            if (c.getResponseCode() == 401) return "请检查家庭访问密码（HOME_PASSWORD）。";
            if (c.getResponseCode() == 200) {
                try (BufferedReader reader = new BufferedReader(new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
                    JSONObject session = new JSONObject(reader.readLine());
                    if (session.has("admin") && session.has("configured")) return null;
                }
            }
            return "未找到拾光小家服务，请检查端口。";
        } catch (Exception e) {
            return "连接失败，请检查 Wi-Fi、服务地址和端口。";
        } finally {
            if (c != null) c.disconnect();
        }
    }

    private void openSite(Server target) {
        server = target;
        root.removeAllViews();
        web = new WebView(this);
        root.addView(web);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setUserAgentString(settings.getUserAgentString() + " HomeSpaceAndroid/1");
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                String url = request.getUrl().toString();
                if (request.isForMainFrame() && target.isFile(url)) {
                    download(target, url, null, null);
                    return true;
                }
                return !target.owns(url);
            }

            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                if (target.owns(request.getUrl().toString())) return null;
                return new WebResourceResponse("text/plain", "UTF-8", null);
            }

            @Override public void onReceivedHttpAuthRequest(WebView view, HttpAuthHandler handler,
                                                            String host, String realm) {
                if (view == web && target.owns(view.getUrl()) && "Home".equals(realm) && !target.password.isEmpty()
                        && host.equalsIgnoreCase(Uri.parse(target.origin).getHost())) {
                    handler.proceed("home", target.password);
                } else handler.cancel();
            }

            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame() && view == web)
                    view.post(() -> { if (view == web) connectScreen("页面加载失败，请重新连接。"); });
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (chooser != null || !target.owns(view.getUrl())) return false;
                chooser = callback;
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                        .setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE,
                                params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                startActivityForResult(intent, UPLOAD);
                return true;
            }

            @Override public void onShowCustomView(View view, CustomViewCallback callback) {
                fullscreen = view;
                exitVideo = callback;
                root.addView(view);
                web.setVisibility(View.GONE);
            }

            @Override public void onHideCustomView() { closeVideo(); }
        });
        web.setDownloadListener((url, agent, disposition, type, size) ->
                download(target, url, disposition, type));
        web.loadUrl(target.origin + "/");
    }

    private void download(Server target, String url, String disposition, String type) {
        if (server != target || !target.isFile(url) || pendingUrl != null) return;
        pendingUrl = url;
        web.evaluateJavascript("Array.from(document.querySelectorAll('a[download]')).find(a=>a.href==="
                + JSONObject.quote(url) + ")?.download", result -> {
            if (server != target) return;
            String name = URLUtil.guessFileName(url, disposition, type);
            try {
                String title = new JSONArray("[" + result + "]").optString(0, "");
                if (!title.isEmpty() && !title.equals("null")) name = title;
            } catch (Exception ignored) {}
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE,
                            name.replace('/', '_').replace((char)92, '_')), SAVE);
        });
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK) data = null;
        if (request == UPLOAD && chooser != null) {
            ArrayList<Uri> files = new ArrayList<>();
            if (data != null && data.getClipData() != null) {
                for (int i = 0; i < data.getClipData().getItemCount(); i++)
                    files.add(data.getClipData().getItemAt(i).getUri());
            } else if (data != null) files.add(data.getData());
            files.removeIf(uri -> uri == null || !"content".equals(uri.getScheme()));
            chooser.onReceiveValue(files.isEmpty() ? null : files.toArray(new Uri[0]));
            chooser = null;
        } else if (request == SAVE && pendingUrl != null) {
            String url = pendingUrl;
            pendingUrl = null;
            if (data == null || data.getData() == null || !"content".equals(data.getScheme())) return;
            Uri output = data.getData();
            Server target = server;
            toast("正在保存，请保持应用打开");
            worker.execute(() -> save(target, url, output));
        }
    }

    private void save(Server target, String url, Uri output) {
        HttpURLConnection c = null;
        try {
            c = target.open(url);
            if (c.getResponseCode() != 200) throw new IOException();
            long size = c.getContentLengthLong();
            try (InputStream in = c.getInputStream();
                 OutputStream out = getContentResolver().openOutputStream(output, "w")) {
                if (out == null) throw new IOException();
                byte[] buffer = new byte[65536];
                long total = 0;
                int n;
                while ((n = in.read(buffer)) != -1) {
                    out.write(buffer, 0, n);
                    total += n;
                }
                if (size >= 0 && size != total) throw new IOException();
            }
            toast("已保存文件");
        } catch (IOException | SecurityException e) {
            toast("保存失败，请检查网络和存储空间后重新下载");
        } finally {
            if (c != null) c.disconnect();
        }
    }

    private void toast(String message) {
        runOnUiThread(() -> Toast.makeText(getApplicationContext(), message, Toast.LENGTH_LONG).show());
    }

    private void closeVideo() {
        if (fullscreen == null) return;
        root.removeView(fullscreen);
        fullscreen = null;
        web.setVisibility(View.VISIBLE);
        exitVideo.onCustomViewHidden();
        exitVideo = null;
    }

    @Override public void onBackPressed() {
        if (fullscreen != null) { closeVideo(); return; }
        if (web == null) { finish(); return; }
        web.evaluateJavascript("(()=>{const m=document.querySelector(':popover-open');"
                + "if(m){m.hidePopover();return true}const d=Array.from(document.querySelectorAll('dialog[open]')).pop();"
                + "if(!d)return false;if(d.dispatchEvent(new Event('cancel',{cancelable:true})))d.close();return true})()",
                closed -> {
                    if (web == null || "true".equals(closed)) return;
                    if (web.canGoBack()) { web.goBack(); return; }
                    new AlertDialog.Builder(this).setTitle("拾光小家").setMessage(server.origin)
                            .setPositiveButton("继续浏览", null)
                            .setNeutralButton("更换服务器", (d, which) -> connectScreen(""))
                            .setNegativeButton("退出", (d, which) -> finish()).show();
                });
    }

    private void closeWeb() {
        if (web == null) return;
        closeVideo();
        if (chooser != null) chooser.onReceiveValue(null);
        chooser = null;
        pendingUrl = null;
        server = null;
        root.removeView(web);
        web.destroy();
        web = null;
    }

    @Override protected void onDestroy() {
        closeWeb();
        worker.shutdown();
        super.onDestroy();
    }
}
