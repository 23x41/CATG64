package io.github.catg64.trainer;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.HapticFeedbackConstants;
import android.webkit.JavascriptInterface;
import android.webkit.JsResult;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

/** One WebView showing the files in assets/.  The page does everything; this adds
 *  the back button, a tap of the vibrator, and saving and opening a backup file. */
public class MainActivity extends Activity {
    static final int SAVE = 1, OPEN = 2;
    static final int MAX_BACKUP = 8 << 20;
    WebView web;
    String saving;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xFF05070D);
        web.setOverScrollMode(WebView.OVER_SCROLL_NEVER);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onJsConfirm(WebView v, String url, String text, JsResult r) {     // without "The page at file:// says"
                new AlertDialog.Builder(MainActivity.this).setMessage(text)
                    .setPositiveButton(android.R.string.ok, (d, w) -> r.confirm())
                    .setNegativeButton(android.R.string.cancel, (d, w) -> r.cancel())
                    .setOnCancelListener(d -> r.cancel()).show();
                return true;
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return true; }   // only our own page
        });
        web.addJavascriptInterface(new Phone(), "Phone");
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override public void onBackPressed() {
        web.evaluateJavascript("window.goBack ? goBack() : false", r -> { if (!"true".equals(r)) finish(); });
    }
    @Override protected void onPause() { super.onPause(); web.onPause(); }
    @Override protected void onResume() { super.onResume(); web.onResume(); }
    @Override protected void onDestroy() { web.destroy(); super.onDestroy(); }

    class Phone {
        @JavascriptInterface public void buzz(boolean ok) {
            int k = Build.VERSION.SDK_INT >= 30 ? (ok ? HapticFeedbackConstants.CONFIRM : HapticFeedbackConstants.REJECT) : HapticFeedbackConstants.KEYBOARD_TAP;
            runOnUiThread(() -> web.performHapticFeedback(k));
        }
        @JavascriptInterface public void save(String name, String text) {
            runOnUiThread(() -> {
                saving = text;
                ask(new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/json").putExtra(Intent.EXTRA_TITLE, name), SAVE);
            });
        }
        @JavascriptInterface public void open() {
            runOnUiThread(() -> ask(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*"), OPEN));
        }
    }

    void ask(Intent i, int code) {
        try { startActivityForResult(i.addCategory(Intent.CATEGORY_OPENABLE), code); }
        catch (android.content.ActivityNotFoundException e) { js("phoneSaved(false)"); }
    }
    void js(String s) { web.evaluateJavascript(s, null); }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        Uri u = result == RESULT_OK && data != null ? data.getData() : null;
        if (u == null) return;
        try {
            if (code == SAVE && saving != null) {
                try (OutputStream o = getContentResolver().openOutputStream(u, "wt")) { o.write(saving.getBytes(StandardCharsets.UTF_8)); }
                js("phoneSaved(true)");
            } else if (code == OPEN) {
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                try (InputStream in = getContentResolver().openInputStream(u)) {
                    byte[] buf = new byte[65536];
                    for (int n; (n = in.read(buf)) > 0 && b.size() <= MAX_BACKUP; ) b.write(buf, 0, n);
                }
                String text = b.size() > MAX_BACKUP ? "" : new String(b.toByteArray(), StandardCharsets.UTF_8);
                js("phoneOpened(" + JSONObject.quote(text) + ")");
            }
        } catch (Exception e) { js(code == SAVE ? "phoneSaved(false)" : "phoneOpened('')"); }
        finally { saving = null; }
    }
}
