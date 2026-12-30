package ir.rahijadeh.app;

import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.provider.OpenableColumns;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/**
 * The user's own songs, played between narrations. The narrator "ducks" them: while it speaks the music fades down
 * to about 10 % and comes back up smoothly afterwards. Narration also asks Android for a short "may duck" audio focus,
 * so music playing in any other app is lowered by the system the same way.
 * Songs are picked with the system file picker; read access is kept so the list survives a restart.
 */
final class MusicPlayer {

    static final class Track { String uri, title; }

    private static final float DUCKED = 0.10f;
    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    private static Context app;
    private static final List<Track> tracks = new ArrayList<>();
    private static int idx = -1;
    private static MediaPlayer mp;
    private static boolean playing, ducked, pausedByFocus, musicHasFocus, narrHasFocus;
    private static float vol = 1f, target = 1f, scale = 1f; // scale: the user's music volume
    private static AudioManager am;
    private static AudioFocusRequest musicFocus, narrFocus;

    static void init(Context c) {
        if (app != null) return;
        app = c.getApplicationContext();
        am = app.getSystemService(AudioManager.class);
        try {
            JSONObject o = new JSONObject(app.getSharedPreferences("rj", Context.MODE_PRIVATE).getString("music", "{}"));
            JSONArray a = o.optJSONArray("t");
            if (a != null) for (int i = 0; i < a.length(); i++) {
                JSONObject t = a.getJSONObject(i);
                Track k = new Track(); k.uri = t.getString("u"); k.title = t.optString("n", "");
                tracks.add(k);
            }
            idx = Math.min(o.optInt("i", tracks.isEmpty() ? -1 : 0), tracks.size() - 1);
        } catch (Exception ignored) {
        }
    }

    static boolean isPlaying() { return playing; }

    /** the music slider (0..1), on top of the narrator's ducking */
    static void setScale(float v) {
        scale = Math.max(0f, Math.min(1f, v));
        if (mp != null) try { mp.setVolume(vol * scale, vol * scale); } catch (Exception ignored) {}
    }

    static String title() { return idx >= 0 && idx < tracks.size() ? tracks.get(idx).title : ""; }

    /** songs chosen in the system picker */
    static void add(Intent data) {
        if (data == null) return;
        List<Uri> uris = new ArrayList<>();
        if (data.getClipData() != null) for (int i = 0; i < data.getClipData().getItemCount(); i++) uris.add(data.getClipData().getItemAt(i).getUri());
        else if (data.getData() != null) uris.add(data.getData());
        int first = tracks.size();
        for (Uri u : uris) {
            try { app.getContentResolver().takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (Exception ignored) {}
            boolean dup = false;
            for (Track t : tracks) if (t.uri.equals(u.toString())) { dup = true; break; }
            if (dup) continue;
            Track t = new Track(); t.uri = u.toString(); t.title = nameOf(u);
            tracks.add(t);
        }
        save();
        if (!playing && tracks.size() > first) play(first); else changed();
    }

    private static String nameOf(Uri u) {
        String n = null;
        try (Cursor c = app.getContentResolver().query(u, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) n = c.getString(0);
        } catch (Exception ignored) {
        }
        if (n == null) n = u.getLastPathSegment();
        if (n == null) n = "?";
        int dot = n.lastIndexOf('.');
        return (dot > 0 ? n.substring(0, dot) : n).replace('_', ' ').trim();
    }

    static void play(int i) {
        if (tracks.isEmpty()) { stop(); return; }
        idx = ((i % tracks.size()) + tracks.size()) % tracks.size();
        release();
        mp = new MediaPlayer();
        mp.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build());
        mp.setWakeMode(app, PowerManager.PARTIAL_WAKE_LOCK);
        final MediaPlayer p = mp;
        try {
            p.setDataSource(app, Uri.parse(tracks.get(idx).uri));
            p.setOnPreparedListener(x -> {
                if (x != mp) return;
                vol = target = ducked ? DUCKED : 1f;
                x.setVolume(vol * scale, vol * scale);
                if (requestMusicFocus()) { x.start(); playing = true; }
                changed();
            });
            p.setOnCompletionListener(x -> { if (x == mp) play(idx + 1); });
            p.setOnErrorListener((x, w, e) -> { if (x == mp) skipBroken(); return true; });
            p.prepareAsync();
        } catch (Exception e) {
            skipBroken();
        }
        save();
    }

    /** a song that cannot be read any more (deleted, moved): drop it and go on */
    private static void skipBroken() {
        if (idx >= 0 && idx < tracks.size()) tracks.remove(idx);
        save();
        if (tracks.isEmpty()) stop(); else MAIN.post(() -> play(idx));
    }

    static void toggle() {
        if (mp == null || !playing) {
            if (mp != null && !playing) { if (requestMusicFocus()) { mp.start(); playing = true; pausedByFocus = false; } changed(); }
            else play(Math.max(0, idx));
        } else pause();
    }

    static void pause() {
        if (mp != null && playing) { try { mp.pause(); } catch (Exception ignored) {} }
        playing = false; pausedByFocus = false;
        changed();
    }

    static void next() { if (!tracks.isEmpty()) play(idx + 1); }

    static void prev() {
        if (tracks.isEmpty()) return;
        if (mp != null && playing && mp.getCurrentPosition() > 4000) { mp.seekTo(0); return; }
        play(idx - 1);
    }

    static void remove(int i) {
        if (i < 0 || i >= tracks.size()) return;
        boolean cur = i == idx;
        try { app.getContentResolver().releasePersistableUriPermission(Uri.parse(tracks.get(i).uri), Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (Exception ignored) {}
        tracks.remove(i);
        if (i < idx) idx--;
        if (tracks.isEmpty()) { stop(); return; }
        if (cur) { if (playing) play(idx); else { release(); idx = Math.min(idx, tracks.size() - 1); } }
        save(); changed();
    }

    static void clear() {
        for (Track t : tracks) try { app.getContentResolver().releasePersistableUriPermission(Uri.parse(t.uri), Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (Exception ignored) {}
        tracks.clear();
        stop();
    }

    static void stop() {
        playing = false;
        release();
        idx = tracks.isEmpty() ? -1 : Math.max(0, Math.min(idx, tracks.size() - 1));
        save(); changed();
    }

    private static void release() {
        if (mp != null) { try { mp.release(); } catch (Exception ignored) {} mp = null; }
        if (musicFocus != null && !playing) { am.abandonAudioFocusRequest(musicFocus); musicHasFocus = false; }
    }

    /* ---------- narration: duck our music, and other apps' music through audio focus ---------- */

    private static final Runnable RAMP = new Runnable() {
        @Override
        public void run() {
            float step = target < vol ? 0.06f : 0.025f; // fade down in ~0.5 s, back up in ~1.2 s
            if (Math.abs(target - vol) <= step) vol = target; else vol += target < vol ? -step : step;
            if (mp != null) try { mp.setVolume(vol * scale, vol * scale); } catch (Exception ignored) {}
            if (vol != target) MAIN.postDelayed(this, 33);
        }
    };

    /** the narrator starts (true) or has finished (false) speaking */
    static void narrating(boolean on, boolean duckOthers) {
        if (app == null) return;
        ducked = on;
        target = on ? DUCKED : 1f;
        MAIN.removeCallbacks(RAMP);
        MAIN.post(RAMP);
        // Android lowers EVERY player of the app that loses focus. While our own music holds the focus, asking for the
        // narrator's focus would make the system duck our app as a whole, the narrator's voice included (it went
        // silent). Our music is already faded by hand above, and other apps lost the focus to it, so do not ask then.
        if (on && duckOthers && !musicHasFocus && !narrHasFocus) {
            if (narrFocus == null) narrFocus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
                    .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
                    .setWillPauseWhenDucked(false)
                    .setOnAudioFocusChangeListener(f -> {})
                    .build();
            narrHasFocus = am.requestAudioFocus(narrFocus) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
        } else if (!on && narrHasFocus && narrFocus != null) {
            am.abandonAudioFocusRequest(narrFocus);
            narrHasFocus = false;
        }
    }

    private static boolean requestMusicFocus() {
        if (musicFocus == null) musicFocus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
                .setOnAudioFocusChangeListener(f -> {
                    if (f == AudioManager.AUDIOFOCUS_LOSS) { musicHasFocus = false; pause(); }
                    else if (f == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) { // a call, another app's short sound
                        if (playing) { try { mp.pause(); } catch (Exception ignored) {} playing = false; pausedByFocus = true; changed(); }
                    } else if (f == AudioManager.AUDIOFOCUS_GAIN && pausedByFocus && mp != null) {
                        pausedByFocus = false; mp.start(); playing = true; changed();
                    } // LOSS_TRANSIENT_CAN_DUCK: our own narrator; the ramp already handles it
                }, MAIN)
                .build();
        if (narrHasFocus && narrFocus != null) { am.abandonAudioFocusRequest(narrFocus); narrHasFocus = false; } // our music takes over
        musicHasFocus = am.requestAudioFocus(musicFocus) != AudioManager.AUDIOFOCUS_REQUEST_FAILED;
        return musicHasFocus;
    }

    /* ---------- state ---------- */

    private static void save() {
        try {
            JSONArray a = new JSONArray();
            for (Track t : tracks) a.put(new JSONObject().put("u", t.uri).put("n", t.title));
            app.getSharedPreferences("rj", Context.MODE_PRIVATE).edit().putString("music", new JSONObject().put("t", a).put("i", idx).toString()).apply();
        } catch (Exception ignored) {
        }
    }

    static String state() {
        try {
            JSONArray a = new JSONArray();
            for (Track t : tracks) a.put(t.title);
            return new JSONObject().put("t", a).put("i", idx).put("p", playing).toString();
        } catch (Exception e) {
            return "{}";
        }
    }

    private static void changed() {
        MainActivity.js("window.RJMusic&&RJMusic(" + JSONObject.quote(state()) + ")");
        NarratorService.sync(app);
    }
}
