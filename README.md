# 🎮 حارس القلعة ومركز الألعاب العربي

بوت Telegram مع لعبة أكشن رسومية HTML5 تعمل داخل Telegram Mini App.

## افتح اللعبة
https://hesabe332543-jpg.github.io/ghft/

ملف اللعبة: [game/index.html](game/index.html)

## مكونات المشروع
- `game/index.html`: لعبة حارس القلعة بشاشة رسومية وتحكم باللمس، وهجوم ومهارة وخصوم يتحكم بهم الكمبيوتر.
- `bot.py`: بوت Telegram وزر فتح اللعبة.
- `bynux_bot.py`: نسخة Python واحدة قابلة للاستيراد في Bynux.
- `games.py`: منطق الألعاب النصية.
- `config.py`: إعداد Token ورابط Mini App.
- `telegram_api.py`: اتصال Telegram Bot API.
- `storage.py`: حفظ ملفات اللاعبين محلياً.
- `tests/`: اختبارات.

## نشر GitHub Pages
1. افتح **Settings → Pages**.
2. في **Build and deployment → Source** اختر **GitHub Actions**.
3. افتح **Actions** وتابع مهمة **Deploy Telegram Mini App**.
4. عند نجاح النشر افتح الرابط أعلاه.

## تشغيل Bynux
1. استخدم `bot.py` مع الملفات الأخرى أو `bynux_bot.py` وحده.
2. انسخ `config_local.example.py` باسم `config_local.py` محلياً.
3. أدخل رمز BotFather في `BOT_TOKEN` واترك رابط اللعبة كما هو.
4. شغّل البوت، ثم أرسل `/start` في Telegram واضغط **🎮 العب الآن**.

لا ترفع رمز Telegram أو ملف إعدادك المحلي أو بيانات اللاعبين إلى GitHub.

## ملاحظات
- اللعبة الحالية لاعب واحد ضد وحوش الكمبيوتر.
- اللعب مع صديق يحتاج مرحلة تطوير لاحقة وخادماً للغرف.
- استمرار البوت يحتاج بقاء Python قيد التشغيل.
- بيانات اللاعبين محفوظة محلياً حالياً.
