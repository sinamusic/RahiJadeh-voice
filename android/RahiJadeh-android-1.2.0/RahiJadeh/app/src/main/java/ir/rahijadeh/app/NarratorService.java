package ir.rahijadeh.app;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;

/**
 * Keeps a trip alive while the app is not on screen: a foreground service with an ongoing notification
 * (place being told + pause/resume and end buttons), a partial wake lock while the trip is moving, a once-a-second
 * heartbeat for the web app (animation frames stop when the page is hidden) and, in GPS mode, the location fixes.
 * Everything is handed to the web app in {@link MainActivity}; the web app decides what to say.
 */
public class NarratorService extends Service {

    static final String ACTION_START = "ir.rahijadeh.app.START";
    static final String ACTION_TOGGLE = "ir.rahijadeh.app.TOGGLE";
    static final String ACTION_END = "ir.rahijadeh.app.END";
    private static final String CHANNEL = "trip";
    private static final int NOTE_ID = 11;

    /** the running instance (same process as the activity); null when stopped */
    static NarratorService instance;
    /** the trip state the web app last reported, kept here so a fresh service starts with it */
    static TripState state = new TripState();
    static boolean gpsWanted;

    static final class TripState {
        boolean on, playing, gps;
        String title = "", text = "", pause = "توقف", play = "ادامه", end = "پایان سفر";
    }

    private final Handler main = new Handler(Looper.getMainLooper());
    private PowerManager.WakeLock wake;
    private LocationManager lm;
    private boolean listening, foreground;
    private int fgType = -1;

    private final Runnable beat = new Runnable() {
        @Override
        public void run() {
            if (state.playing) MainActivity.js("window.RJTick&&RJTick()");
            main.postDelayed(this, 1000);
        }
    };

    private final LocationListener fixes = new LocationListener() {
        @Override
        public void onLocationChanged(Location l) { deliver(l); }
        @Override
        public void onProviderDisabled(String provider) { MainActivity.js("window.RJGpsErr&&RJGpsErr(2)"); }
        @Override
        public void onProviderEnabled(String provider) {}
        @Override
        public void onStatusChanged(String provider, int status, Bundle extras) {}
    };

    /** start (from the app, while it is on screen) or refresh the running service */
    static void sync(Context c) {
        if (instance != null) { instance.refresh(); return; }
        if (!state.on && !gpsWanted) return;
        Intent i = new Intent(c, NarratorService.class).setAction(ACTION_START);
        try {
            c.startForegroundService(i);
        } catch (RuntimeException e) {
            // not allowed from the background: it is started again the next time the app is shown
        }
    }

    static void stop(Context c) {
        c.stopService(new Intent(c, NarratorService.class));
    }

    @Override
    public void onCreate() {
        super.onCreate();
        instance = this;
        NotificationManager nm = getSystemService(NotificationManager.class);
        NotificationChannel ch = new NotificationChannel(CHANNEL, getString(R.string.app_name), NotificationManager.IMPORTANCE_LOW);
        ch.setShowBadge(false);
        ch.setSound(null, null);
        nm.createNotificationChannel(ch);
        PowerManager pm = getSystemService(PowerManager.class);
        wake = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "RahiJadeh:trip");
        wake.setReferenceCounted(false);
        lm = getSystemService(LocationManager.class);
        main.post(beat);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String a = intent != null ? intent.getAction() : null;
        refresh(); // always go foreground first: the system demands it within seconds of the start
        if (ACTION_TOGGLE.equals(a)) MainActivity.js("window.RJCmd&&RJCmd('toggle')");
        else if (ACTION_END.equals(a)) MainActivity.js("window.RJCmd&&RJCmd('end')");
        return START_NOT_STICKY; // without the web app there is nothing to narrate: never restart alone
    }

    /** apply the current state: notification, foreground type, wake lock, location */
    void refresh() {
        if (!state.on && !gpsWanted) {
            if (!foreground) startForeground(NOTE_ID, note(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK); // a started service must go foreground once
            stopForeground(STOP_FOREGROUND_REMOVE);
            foreground = false;
            stopSelf();
            return;
        }
        boolean loc = (state.gps || gpsWanted) && hasLocation();
        int type = loc ? ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION | ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK
                : ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK;
        Notification n = note();
        if (!foreground || type != fgType) {
            try {
                startForeground(NOTE_ID, n, type);
            } catch (RuntimeException e) {
                // e.g. location type refused while in the background: keep the narration going without it
                type = ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK;
                startForeground(NOTE_ID, n, type);
            }
            foreground = true;
            fgType = type;
        } else {
            getSystemService(NotificationManager.class).notify(NOTE_ID, n);
        }
        if (state.playing || gpsWanted) wake.acquire(6 * 60 * 60 * 1000L);
        else if (wake.isHeld()) wake.release();
        setListening(gpsWanted && (fgType & ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION) != 0);
    }

    private Notification note() {
        Intent open = new Intent(this, MainActivity.class).setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT);
        int f = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        PendingIntent content = PendingIntent.getActivity(this, 0, open, f);
        PendingIntent toggle = PendingIntent.getService(this, 1, new Intent(this, NarratorService.class).setAction(ACTION_TOGGLE), f);
        PendingIntent end = PendingIntent.getService(this, 2, new Intent(this, NarratorService.class).setAction(ACTION_END), f);
        Notification.Builder b = new Notification.Builder(this, CHANNEL)
                .setSmallIcon(R.drawable.ic_stat_road)
                .setColor(0xFFFF9F43)
                .setContentTitle(state.title.isEmpty() ? getString(R.string.app_name) : state.title)
                .setContentText(state.text)
                .setContentIntent(content)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setShowWhen(false)
                .setCategory(Notification.CATEGORY_NAVIGATION)
                .setVisibility(Notification.VISIBILITY_PUBLIC); // readable on the lock screen
        if (state.on) {
            b.addAction(new Notification.Action.Builder(android.graphics.drawable.Icon.createWithResource(this,
                    state.playing ? R.drawable.ic_n_pause : R.drawable.ic_n_play), state.playing ? state.pause : state.play, toggle).build());
            b.addAction(new Notification.Action.Builder(android.graphics.drawable.Icon.createWithResource(this, R.drawable.ic_n_stop), state.end, end).build());
            b.setStyle(new Notification.MediaStyle().setShowActionsInCompactView(0, 1));
        }
        if (Build.VERSION.SDK_INT >= 31) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        return b.build();
    }

    private void setListening(boolean on) {
        if (on == listening) return;
        try {
            if (on) {
                lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000, 0, fixes, Looper.getMainLooper());
                Location last = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER);
                if (last != null && System.currentTimeMillis() - last.getTime() < 30000) deliver(last);
                if (!lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) MainActivity.js("window.RJGpsErr&&RJGpsErr(2)");
            } else {
                lm.removeUpdates(fixes);
            }
            listening = on;
        } catch (SecurityException e) {
            listening = false;
            MainActivity.js("window.RJGpsErr&&RJGpsErr(1)");
        }
    }

    private void deliver(Location l) {
        MainActivity.js("window.RJFix&&RJFix(" + l.getLatitude() + "," + l.getLongitude() + "," + (l.hasAccuracy() ? l.getAccuracy() : 30)
                + "," + (l.hasSpeed() ? l.getSpeed() : -1) + "," + (l.hasBearing() ? l.getBearing() : -1) + "," + l.getTime() + ")");
    }

    private boolean hasLocation() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    @Override
    public void onDestroy() {
        main.removeCallbacks(beat);
        setListening(false);
        if (wake.isHeld()) wake.release();
        instance = null;
        foreground = false;
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }
}
