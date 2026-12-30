package ir.rahijadeh.app;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.KeyguardManager;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.view.View;
import android.view.WindowManager;
import android.webkit.GeolocationPermissions;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.lang.ref.WeakReference;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;

/**
 * «راوی جاده» — the whole app UI is the web app in assets/www, served from a private https origin
 * (https://appassets.androidplatform.net/www/…) so that fetch, Cache Storage, WebAudio and WebAssembly
 * behave exactly as in a browser. Data that is not inside the APK is downloaded by the web app itself,
 * only after the user agrees, and kept on the phone for offline use.
 */
@SuppressWarnings("deprecation") // onBackPressed: still the right hook for targetSdk 34
public class MainActivity extends Activity {

    private static final String HOST = "appassets.androidplatform.net";
    private static final String START = "https://" + HOST + "/www/index.html";
    private static final int REQ_LOCATION = 7;
    private static final int REQ_GPS = 8;
    private static final int REQ_NOTE = 9;
    private static final int REQ_MUSIC = 10;

    /** the activity on screen (or in the background), for the service to talk to the web app */
    private static WeakReference<MainActivity> current = new WeakReference<>(null);
    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    /** run a line of JavaScript in the web app, from any thread; dropped when there is no page */
    static void js(final String code) {
        MAIN.post(() -> {
            MainActivity a = current.get();
            if (a != null && a.web != null) a.web.evaluateJavascript(code, null);
        });
    }

    private WebView web;
    private GeolocationPermissions.Callback geoCallback;
    private String geoOrigin;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        MusicPlayer.init(this);
        web = new WebView(this);
        current = new WeakReference<>(this);
        web.setBackgroundColor(0xFF0E1116);
        // keep the page's renderer as important as the app while it is hidden: the narrator may still be speaking
        web.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, false);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setGeolocationEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);

        web.addJavascriptInterface(new Bridge(), "RJAndroid");
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());

        if (savedInstanceState == null || web.restoreState(savedInstanceState) == null) {
            web.loadUrl(START);
        }
    }

    /** Serves assets/www/** for the private origin; everything else (the update server) goes to the network. */
    private class Client extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (!HOST.equals(u.getHost())) return null;
            String path = u.getPath();
            if (path == null || !path.startsWith("/www/") || path.contains("..")) return notFound();
            return asset(path.substring(1));
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (HOST.equals(u.getHost())) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, u)); // e.g. Wikipedia source links open in the browser
            } catch (ActivityNotFoundException e) {
                // Myket not installed: open its web page instead
                if ("myket".equals(u.getScheme())) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://myket.ir/app/" + getPackageName()))); } catch (ActivityNotFoundException ignored) {}
                }
            }
            return true;
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            // the renderer was killed (low memory): rebuild the WebView instead of crashing the app
            if (view.getParent() instanceof android.view.ViewGroup) ((android.view.ViewGroup) view.getParent()).removeView(view);
            if (view == web) web = null;
            view.destroy();
            recreate();
            return true;
        }
    }

    private class Chrome extends WebChromeClient {
        @Override
        public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
            if (hasLocation()) {
                callback.invoke(origin, true, false);
            } else {
                geoCallback = callback;
                geoOrigin = origin;
                requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, REQ_LOCATION);
            }
        }
    }

    /** Small native helpers the web app may call (window.RJAndroid). */
    private class Bridge {
        @JavascriptInterface
        public void keepScreenOn(final boolean on) {
            runOnUiThread(() -> {
                if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            });
        }

        /** the trip as the web app sees it (JSON): drives the background service and its notification */
        @JavascriptInterface
        public void trip(String json) {
            try {
                JSONObject o = new JSONObject(json);
                NarratorService.TripState t = new NarratorService.TripState();
                t.on = o.optBoolean("on"); t.playing = o.optBoolean("playing"); t.gps = o.optBoolean("gps");
                t.title = o.optString("title"); t.text = o.optString("text");
                t.pause = o.optString("pause", t.pause); t.play = o.optString("play", t.play); t.end = o.optString("end", t.end);
                runOnUiThread(() -> {
                    boolean starting = t.on && !NarratorService.state.on;
                    NarratorService.state = t;
                    if (starting) askNotifications();
                    NarratorService.sync(MainActivity.this);
                });
            } catch (Exception ignored) {
            }
        }

        /** GPS through the app's own location service, so fixes keep coming with the screen off */
        @JavascriptInterface
        public void gpsStart() {
            runOnUiThread(() -> {
                if (!hasLocation()) {
                    requestPermissions(Build.VERSION.SDK_INT >= 33
                            ? new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.POST_NOTIFICATIONS}
                            : new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, REQ_GPS);
                    return;
                }
                NarratorService.gpsWanted = true;
                NarratorService.sync(MainActivity.this);
            });
        }

        @JavascriptInterface
        public void gpsStop() {
            runOnUiThread(() -> {
                NarratorService.gpsWanted = false;
                NarratorService.sync(MainActivity.this);
            });
        }

        /* ---- the user's music ---- */
        @JavascriptInterface
        public void musicPick() {
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("audio/*")
                        .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
                try { startActivityForResult(i, REQ_MUSIC); } catch (ActivityNotFoundException ignored) {}
            });
        }
        @JavascriptInterface public String musicState() { return MusicPlayer.state(); }
        @JavascriptInterface public void musicToggle() { runOnUiThread(MusicPlayer::toggle); }
        @JavascriptInterface public void musicNext() { runOnUiThread(MusicPlayer::next); }
        @JavascriptInterface public void musicPrev() { runOnUiThread(MusicPlayer::prev); }
        @JavascriptInterface public void musicPlay(final int i) { runOnUiThread(() -> MusicPlayer.play(i)); }
        @JavascriptInterface public void musicRemove(final int i) { runOnUiThread(() -> MusicPlayer.remove(i)); }
        @JavascriptInterface public void musicClear() { runOnUiThread(MusicPlayer::clear); }
        @JavascriptInterface public void musicVolume(final float v) { runOnUiThread(() -> MusicPlayer.setScale(v)); }
        /** the narrator starts or stops speaking: fade the music down/up, and let Android lower other apps */
        @JavascriptInterface public void narrating(final boolean on, final boolean duckOthers) { runOnUiThread(() -> MusicPlayer.narrating(on, duckOthers)); }

        /** 'fine' (precise), 'coarse' (approximate only) or 'none' */
        @JavascriptInterface
        public String locState() {
            if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) return "fine";
            if (checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED) return "coarse";
            return "none";
        }

        /** the app's page in the phone settings (permissions are changed there) */
        @JavascriptInterface
        public void openSettings() {
            runOnUiThread(() -> {
                try {
                    startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName())));
                } catch (ActivityNotFoundException ignored) {
                }
            });
        }

        /** true once if the last GPS trip ended because the system took the location permission away
         *  (an "only this time" grant is revoked when the phone is locked, and the app is stopped with it) */
        @JavascriptInterface
        public boolean lostLocation() {
            android.content.SharedPreferences p = getSharedPreferences("rj", MODE_PRIVATE);
            boolean was = p.getBoolean(NarratorService.PREF_GPS_TRIP, false);
            if (!was) return false;
            p.edit().remove(NarratorService.PREF_GPS_TRIP).apply();
            return !hasPreciseLocation();
        }

        /** light or dark app theme: system bars follow it (background colour + dark/light icons) */
        @JavascriptInterface
        public void theme(final boolean light) {
            runOnUiThread(() -> {
                int c = light ? 0xFFE8ECF0 : 0xFF0E1116;
                getWindow().setStatusBarColor(c);
                getWindow().setNavigationBarColor(c);
                getWindow().getDecorView().setBackgroundColor(c);
                View d = getWindow().getDecorView();
                int f = d.getSystemUiVisibility();
                if (light) f |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                else f &= ~(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
                d.setSystemUiVisibility(f);
            });
        }

        @JavascriptInterface
        public String version() {
            try {
                return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            } catch (Exception e) {
                return BuildConfigHolder.VERSION;
            }
        }

        /** system share sheet (text + link) */
        @JavascriptInterface
        public void share(final String text) {
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text);
                try { startActivity(Intent.createChooser(i, getString(R.string.app_name))); } catch (ActivityNotFoundException ignored) {}
            });
        }
    }

    private boolean hasPreciseLocation() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean hasLocation() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    /** the trip notification needs this permission from Android 13 on; asked once, on the first trip */
    private void askNotifications() {
        if (Build.VERSION.SDK_INT < 33 || checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return;
        android.content.SharedPreferences p = getSharedPreferences("rj", MODE_PRIVATE);
        if (p.getBoolean("askedNote", false)) return;
        p.edit().putBoolean("askedNote", true).apply();
        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTE);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_MUSIC && resultCode == RESULT_OK) MusicPlayer.add(data);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_GPS) {
            if (hasLocation()) {
                if (!hasPreciseLocation()) js("window.RJGpsErr&&RJGpsErr(3)");
                NarratorService.gpsWanted = true;
                NarratorService.sync(this);
            } else {
                js("window.RJGpsErr&&RJGpsErr(1)");
            }
            return;
        }
        if (requestCode == REQ_LOCATION && geoCallback != null) {
            geoCallback.invoke(geoOrigin, hasLocation(), false);
            geoCallback = null;
            geoOrigin = null;
        }
    }

    private WebResourceResponse asset(String path) {
        try {
            InputStream in = getAssets().open(path);
            String mime = mime(path);
            WebResourceResponse r = new WebResourceResponse(mime, mime.startsWith("text/") || mime.endsWith("json") ? "utf-8" : null, in);
            Map<String, String> h = new HashMap<>();
            h.put("Access-Control-Allow-Origin", "*");
            h.put("Cache-Control", "no-cache");
            r.setResponseHeaders(h);
            return r;
        } catch (IOException e) {
            return notFound();
        }
    }

    private static WebResourceResponse notFound() {
        Map<String, String> h = new HashMap<>();
        h.put("Access-Control-Allow-Origin", "*");
        return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", h, new ByteArrayInputStream(new byte[0]));
    }

    private static String mime(String p) {
        String e = p.substring(p.lastIndexOf('.') + 1).toLowerCase();
        switch (e) {
            case "html": return "text/html";
            case "js": return "text/javascript";
            case "css": return "text/css";
            case "json": return "application/json";
            case "wasm": return "application/wasm";
            case "woff2": return "font/woff2";
            case "mp3": return "audio/mpeg";
            case "png": return "image/png";
            case "svg": return "image/svg+xml";
            case "txt": return "text/plain";
            default: return "application/octet-stream";
        }
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        // let the web app close its open sheet/planner first; leave the app only when nothing is open
        web.evaluateJavascript("(window.RJBack && window.RJBack()) ? 1 : 0", v -> {
            if (!"1".equals(v)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onResume() {
        super.onResume();
        current = new WeakReference<>(this);
        js("window.RJBg&&RJBg('')");
        NarratorService.sync(this); // a trip that could not start its service from the background starts it now
    }

    @Override
    protected void onStop() {
        super.onStop();
        // why the app left the screen: the screen went off / the phone locked, or the user went to another app
        PowerManager pm = getSystemService(PowerManager.class);
        KeyguardManager km = getSystemService(KeyguardManager.class);
        boolean lock = !pm.isInteractive() || (km != null && km.isKeyguardLocked());
        js("window.RJBg&&RJBg('" + (lock ? "lock" : "away") + "')");
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }

    @Override
    protected void onDestroy() {
        if (isFinishing()) {
            NarratorService.state = new NarratorService.TripState();
            NarratorService.gpsWanted = false;
            MusicPlayer.stop();
            NarratorService.stop(this);
        }
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }

    /** Version string without depending on the generated BuildConfig class (disabled by default in AGP 8). */
    static final class BuildConfigHolder {
        static final String VERSION = "1.0.0 (" + Build.VERSION.SDK_INT + ")";
    }
}
