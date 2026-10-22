# راوی جاده (Rahi Jadeh)

راوی صوتی فارسی و آفلاین جاده‌های ایران با GPS واقعی. اپ اندروید است: یک پوسته‌ی Java که یک وب‌اپ تک‌فایلی (`index.html`) را در WebView اجرا می‌کند. گفتار با Piper TTS (ONNX/WASM) روی خود گوشی ساخته می‌شود. محل انتشار: مایکت.

این پروژه تا نسخه‌ی 1.2.0 در یک جلسه‌ی Cowork در Claude Desktop ساخته شد. تاریخچه‌ی آن گفتگو روی claude.ai است و اینجا نیست؛ این فایل از روی خود فایل‌های پروژه بازسازی شده است (۲۰۲۶-۱۰-۲۳).

## نسخه‌ی فعلی
- **کد اصلی و فعلی:** `android/RahiJadeh-android-1.2.0/RahiJadeh/` (versionCode 12، versionName 1.2.0). در `index.html` هم `APP_VER = '1.2.0'` است. هر دو را با هم بالا ببرید.
- `android/RahiJadeh/` نسخه‌ی قدیمی 1.0.0 است. به آن دست نزنید.
- `android/v11` … `v120c` و `vdbg`: کپی کامل پروژه در هر نسخه (عکس لحظه‌ای قبل از هر انتشار). در Git نیستند. `v120c` با نسخه‌ی فعلی یکی است.
- `android/RahiJadeh-1.x.x.apk` و `RahiJadeh-android-1.x.x.zip`: خروجی‌های منتشرشده. `android/a.0`…`z.2` تکه‌های zip برای انتقال‌اند.
- روال انتشار تا امروز: قبل از هر نسخه یک کپی `android/vNNN` گرفته شده و APK با نام `RahiJadeh-<ver>.apk` در `android/` گذاشته شده. حالا که Git هست، به‌جای کپی پوشه یک tag مثل `v1.2.1` بزنید.

## ساخت
نیازها: JDK 17، Android SDK 35، AGP 8.6.1، Gradle 8.11.1. هیچ کتابخانه‌ی جانبی ندارد.
```
cd android/RahiJadeh-android-1.2.0/RahiJadeh
gradlew.bat assembleRelease   # app/build/outputs/apk/release/app-release.apk
gradlew.bat assembleDebug     # بسته‌ی ir.rahijadeh.app.debug، کنار نسخه‌ی اصلی نصب می‌شود
```
- namespace / applicationId: `ir.rahijadeh.app`، minSdk 26، targetSdk 34.
- فایل‌های `txt`، `wasm`، `woff2` و `mp3` فشرده نمی‌شوند (`noCompress`)، چون داده‌ها از قبل gzip+base64 شده‌اند.

## کلید امضا (حیاتی)
- `keystore/rahijadeh.jks` و `keystore/keystore.properties` در ریشه‌ی همین پوشه‌اند. `build.gradle` آن‌ها را از `RJ_KEYSTORE` یا `~/Documents/RahiJadeh-voice/keystore` می‌خواند، یعنی بیرون از پوشه‌ی اپ.
- همه‌ی نسخه‌های بعدی باید با **همین کلید** امضا شوند، وگرنه مایکت آپدیت را قبول نمی‌کند.
- هرگز وارد Git یا zip اشتراکی نشود (در `.gitignore` هست).

## ساختار اپ (`app/src/main/`)
- `java/ir/rahijadeh/app/MainActivity.java`: WebView روی `https://appassets.androidplatform.net/www/`، مجوز موقعیت، روشن ماندن صفحه، دکمه‌ی برگشت.
- `java/ir/rahijadeh/app/NarratorService.java`: سرویس پیش‌زمینه (`location|mediaPlayback`) تا روایت با صفحه‌ی خاموش یا اپ دیگر ادامه پیدا کند. آیکون‌های اعلان در `res/drawable/ic_n_*.xml`.
- `assets/www/index.html` (حدود ۵۵۰ کیلوبایت): کل اپ، شامل انتخاب مسیر، روایت، نقشه‌ی مسیر، «جلوتر چه خبر است»، بازی «این کجاست؟»، انتخاب استان‌ها، تم روشن، تنظیمات و onboarding. فونت Vazirmatn.
- `assets/www/data/`: `roads.txt`، `places.txt`، `pois.txt`، `rivers.txt`، `texts.txt` (روایت‌های فارسی)، `en.txt` و `entexts.txt` (انگلیسی)، `names.txt`، `extra.txt`، `r/m*.txt` (راه‌ها به تفکیک خانه). همه gzip+base64.
- `assets/www/data/manifest.json`: فهرست نسخه‌دار فایل‌ها با اندازه (`sz`) و هش (`h`). فهرست `ship` می‌گوید چه چیزی داخل APK است. بقیه (نقشه‌ی دقیق، راه‌های فرعی، صداها) بعد از نصب و با تأیید کاربر دانلود می‌شوند.
- `assets/www/tiles/`: نقشه‌ی کلی. `assets/www/tts/`: موتور ONNX Runtime WASM و piper_phonemize.

## صداها (TTS)
- مدل‌های Piper در `tts/`: فارسی `amir`، `ganji`، `ganji_adabi`، `gyro`، `reza_ibrahim`؛ انگلیسی `en_US-amy` و `en_US-ryan`. فایل‌های `.onnx` (هر کدام حدود ۶۱ مگابایت) و تکه‌هایشان در Git نیستند.
- روی سرور به‌صورت `tts/<voice>.part0.txt` و `.part1.txt` به‌علاوه‌ی `preview_<voice>.mp3` هستند.
- `sample_*.wav` و `*.mp3` در ریشه نمونه‌های اولیه‌ی صدا و روایت‌اند (دماوند، پلور، رینه، لار، ملک بهمن، میر، پل، دره).

## سرور داده و به‌روزرسانی
- Supabase، پروژه‌ی `rahi-jadeh` (`https://xjsaciwyrigvfqnjtiuu.supabase.co`)، bucket عمومی `rahi`. آپلود از طریق Edge Function `rahi-upload` با هدر `x-rahi-token`.
- توکن در `server/rahi-upload.token` است (در Git نیست).
- `server/pub/` نسخه‌ی آماده‌ی انتشار داده‌هاست (`data/`، `tiles/`، `tts/`).
- انتشار داده: `python server/upload.py server/pub --ver YYYY-MM-DD --notes "..."`. این دستور فقط آبجکت‌های جدید را می‌فرستد (آدرس‌دهی بر اساس هش: `o/<h[:2]>/<hash><ext>`) و `latest.json` را آخر از همه، تا گوشی‌ها هیچ‌وقت فهرستی نبینند که به فایل ناموجود اشاره کند.
- آدرس سرور داخل `latest.json` است، نه در کد. جابه‌جایی سرور نیاز به نسخه‌ی جدید اپ ندارد.

## خط تولید داده (`iran/`، `map/`)
- منبع: `iran/iran.osm.pbf` (OpenStreetMap)، به‌علاوه‌ی DEM (`iran/dem10`، `dem11`) و ویکی‌پدیا/ویکی‌داده (`wiki.py`، `wiki2.py`، `wd_extra.py`).
- اسکریپت‌ها: `extract*.py` و `full.py` (استخراج راه‌ها، مکان‌ها و POIها)، `areas.py` و `prov.py` (استان‌ها)، `tiles.py` و `tiles11.py` (کاشی‌های نقشه).
- خروجی‌های JSON میانی: `places.json`، `pois_osm.json`، `road_names*.json`، `rivers.json`، `areas.json` و غیره.
- `map/`: نمونه‌ی اولیه‌ی مسیر هراز و لار (پرس‌وجوی Overpass در `q.txt`).

## مایکت و تبلیغات
- `myket-screenshots/` (PNG) و `myket-916/` (JPG 9:16). `myket-916/srv.py` یک سرور محلی روی پورت 8899 برای ساخت اسکرین‌شات‌هاست.
- `promo/`: ویدیوهای تبلیغاتی (`RahiJadeh-promo*.mp4`، در Git نیستند)، آواتار و voice-over (`vo1.mp3`، `vo2.mp3`).

## دیباگ روی گوشی
- `tools/scrcpy-win64-v5.0.1/`: نمایش و کنترل گوشی از ویندوز.
- `dbg/watch.js`: watchdog از طریق CDP (`127.0.0.1:9222`، با `adb forward`) که کنسول WebView را لاگ می‌کند و وقتی صفحه هنگ کند، stack را در `hang.txt` می‌نویسد.
- آخرین مشکل ثبت‌شده (۲۰۲۶-۱۰-۲۱، نسخه‌ی 1.1.6): هنگ‌های حدود ۲.۵ ثانیه‌ای در `MutationObserver` روی `tr`/`doEl`، یعنی تبدیل متن فارسی در DOM. احتمالاً در 1.1.7 به بعد رفع شده؛ اگر هنگ برگشت، از اینجا شروع کنید.

## قواعد کار
- زبان رابط و روایت فارسی و راست‌به‌چپ است. انگلیسی زبان دوم است.
- کتابخانه‌ی جانبی اضافه نکنید. اپ عمداً بدون وابستگی است.
- بعد از تغییر داده‌ها، `manifest.json` (هش‌ها و اندازه‌ها) باید دوباره ساخته شود، وگرنه دانلود روی گوشی خراب می‌شود.
