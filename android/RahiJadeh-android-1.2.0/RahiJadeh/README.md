# راوی جاده — پروژه‌ی اندروید

راوی صوتی فارسی و آفلاین جاده‌های ایران با GPS واقعی.

## باز کردن و ساخت
1. در Android Studio: **File › Open** و پوشه‌ی `RahiJadeh` را انتخاب کنید (Gradle خودش همگام می‌شود).
2. خروجی نصبی: **Build › Generate Signed App Bundle / APK** یا از ترمینال:
   - ویندوز: `gradlew.bat assembleRelease`
   - خروجی: `app/build/outputs/apk/release/app-release.apk`
3. نسخه‌ی آزمایشی (نصب کنار نسخه‌ی اصلی، با نام بسته‌ی `ir.rahijadeh.app.debug`): `gradlew.bat assembleDebug`

نیازها: JDK 17، Android SDK 35 (Android Gradle Plugin 8.6.1، Gradle 8.11.1). هیچ کتابخانه‌ی جانبی ندارد.

## کلید امضا — مهم
`keystore/rahijadeh.jks` و رمزش در `keystore/keystore.properties` است. همه‌ی نسخه‌های بعدی در بازار و مایکت باید با **همین کلید** امضا شوند؛ از این دو فایل نسخه‌ی پشتیبان جای امن نگه دارید و در مخزن عمومی نگذارید.

## ساختار
- `app/src/main/java/ir/rahijadeh/app/MainActivity.java` — پوسته‌ی اندروید: WebView روی آدرس امن خصوصی `https://appassets.androidplatform.net/www/`، مجوز موقعیت مکانی، روشن ماندن صفحه هنگام سفر، دکمه‌ی برگشت.
- `app/src/main/assets/www/` — خود اپ: `index.html` و داده‌های همراه برنامه (جاده‌های اصلی، روایت‌ها، نقشه‌ی کلی، موتور گفتار).
- `assets/www/data/manifest.json` — فهرست نسخه‌دار همه‌ی فایل‌ها. فهرست `ship` می‌گوید کدام فایل داخل APK است؛ بقیه (نقشه‌ی دقیق، راه‌های فرعی و خاکی، صداها) بعد از نصب و با تأیید کاربر از سرور به‌روزرسانی دانلود و روی گوشی نگه داشته می‌شوند.

## سرور داده و به‌روزرسانی
Supabase، پروژه‌ی `rahi-jadeh`. آدرس سرور در خود داده‌هاست (`latest.json`)، نه در کد؛ جابه‌جایی سرور نیاز به نسخه‌ی جدید اپ ندارد.
