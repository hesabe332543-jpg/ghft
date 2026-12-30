# 🎮 حارس القلعة ومركز الألعاب العربي

مستودع عام يحتوي على لعبة أكشن رسومية HTML5، وبوت Telegram مكتوب بلغة Python.

## تشغيل اللعبة على الويب

بعد تفعيل GitHub Pages من إعدادات المستودع، افتح:

**https://hesabe332543-jpg.github.io/ghft/**

ملف البداية موجود في `index.html` بجذر المستودع، ومصدر اللعبة الأصلي في `game/index.html`.

## نشر GitHub Pages من الفرع main

1. افتح [إعدادات Pages](https://github.com/hesabe332543-jpg/ghft/settings/pages).
2. في **Build and deployment** اختر **Deploy from a branch**.
3. اختر الفرع **main** والمجلد **/(root)** ثم اضغط **Save**.
4. بعد اكتمال النشر سيظهر رابط الموقع في صفحة Pages.

لا نستخدم GitHub Actions للنشر في هذا المستودع؛ النشر من الفرع لا يحتاج إلى سير عمل Actions.

## مكونات المشروع

- `index.html`: الصفحة الرئيسية المنشورة للعبة.
- `game/index.html`: مصدر لعبة حارس القلعة.
- `bot.py`: نقطة تشغيل بوت Telegram متعدد الملفات.
- `bynux_bot.py`: نسخة Python موحدة للاستيراد في Bynux.
- `build_bynux.py`: أداة توليد النسخة الموحدة من ملفات المصدر.
- `config.py`: إعداد Token ورابط اللعبة.
- `config_local.example.py`: مثال لإعداد محلي.
- `telegram_api.py`: اتصال Telegram Bot API.
- `storage.py`: حفظ بيانات اللاعبين محلياً.
- `games.py`: منطق خمس ألعاب نصية.
- `tests/`: اختبارات منطق اللعبة والربط.

## ربط اللعبة بالبوت

على جهاز Bynux، انسخ `config_local.example.py` باسم `config_local.py`، ثم ضع رمز BotFather ورابط اللعبة داخله:

```python
BOT_TOKEN = "ضع_رمزك_محلياً"
GAME_WEBAPP_URL = "https://hesabe332543-jpg.github.io/ghft/"
```

شغّل `bot.py` مع بقية الملفات، أو استخدم `bynux_bot.py` كنسخة موحدة. بعد تشغيل البوت، أرسل `/start` واضغط زر «🎮 العب الآن».

## الأمان

هذا مستودع عام. لا ترفع أبداً:
- رمز Telegram Bot Token.
- ملف `config_local.py`.
- ملف بيانات اللاعبين `bynux_game_data.json`.

هذه الملفات مستثناة عبر `.gitignore`. ملف المثال لا يحتوي على أي أسرار.

## الاختبارات

لتشغيل اختبارات Python محلياً:

```bash
python -m unittest discover -s tests -v
```

## حدود النسخة الحالية

- «حارس القلعة» لعبة لاعب واحد ضد وحوش يتحكم بها الكمبيوتر.
- اللعب مع صديق لم يُنفذ بعد.
- حفظ نتيجة اللعبة الرسومية على خادم لم يُنفذ بعد.
- يجب إبقاء سكربت البوت قيد التشغيل حتى يستقبل رسائل Telegram.


## مشغّل الموسيقى سكون

أضفنا مشروع **سكون** كمجلد مستقل، دون تغيير ملفات اللعبة أو البوت. افتح المشغّل بعد نشر GitHub Pages:

**https://hesabe332543-jpg.github.io/ghft/sokoon/**

تعليمات المشغّل وملفات ربط Android موجودة في [`sokoon/README.md`](sokoon/README.md).

## تطبيق سكون الأصلي لنظام Android

أُضيف مشروع **سكون الأصلي** بلغة Java داخل [sokoon-android/](sokoon-android/). هذا المشروع مستقل عن لعبة حارس القلعة وبوت Telegram.

لبناء APK:
1. افتح [GitHub Actions](https://github.com/hesabe332543-jpg/ghft/actions/workflows/build-sokoon.yml).
2. اختر **Build Sokoon Android APK** ثم **Run workflow**.
3. بعد نجاح البناء، نزّل ملف `sokoon-debug-apk` من قسم Artifacts.

المجلد القديم `sokoon/` يحتفظ بنسخة الويب التجريبية؛ أما تطوير تطبيق الهاتف الأصلي فيكون داخل `sokoon-android/`.

ملاحظة: بناء APK لم يعد يعمل تلقائيًا عند كل تعديل؛ شغّله يدويًا من GitHub Actions بعد اكتمال مجموعة تغييرات لتوفير دقائق البناء.
