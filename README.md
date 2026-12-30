# HARD GAMING AI

نظام YouTube Automation مجاني (Free-first) لبناء محتوى أخبار **Fortnite / الأنمي / الألعاب** بشكل شبه تلقائي، مع بوابة أمان تمنع النشر قبل اختبارك وموافقتك.

> مهم: هذا المشروع لا ينشر أي فيديو تلقائياً إلى YouTube إلا بعد اختبارك اليدوي وتفعيل الموافقة بشكل صريح. الإعداد الافتراضي: `dry_run: true` و `youtube.enabled: false`.

## ماذا يفعل المشروع

1. **جمع الأخبار** من مصادر RSS موثوقة/رسمية (مجاناً) من ملفات الإعداد.
2. **اختيار الموضوع الأهم** بناءً على الحداثة، الصلة، موثوقية المصدر، وتصفية الإشاعات/الأخبار غير المؤكدة.
3. **كتابة سكريبت** باللهجة **السعودية البيضاء** المفهومة عربياً (قالب ذكي بدون API مدفوع). يدعم لاحقاً ربط مزود LLM اختياري.
4. **تعليق صوتي عربي** عبر `edge-tts` (مجاني، يحتاج إنترنت، وقد تكون له حدود/توفر متغير).
5. **إنتاج فيديو** Shorts عمودي (أو طويل أفقي) باستخدام `ffmpeg` + صور/سلايدات مولدة تلقائياً.
6. **ترجمة/كابشن عربي متزامن** (SRT) من توقيت الكلام؛ مع fallback تقريبي إذا لم تتوفر توقيتات الكلمات.
7. **صورة مصغرة + عنوان + وصف + هاشتاقات** جاهزة للنشر.
8. **نشر YouTube** (اختياري) عبر YouTube Data API بعد ربط حسابك وموافقتك.
9. **تحليل بسيط** للأداء من السجل المحلي + (اختياري) سحب إحصاءات YouTube بعد الربط.
10. **تشغيل سحابي** عبر GitHub Actions بجدول زمني (ينتج artifacts بوضع آمن dry-run).

## هيكل المشروع

```text
hard-gaming-ai/
  config/
    config.yaml        # إعدادات التشغيل
    sources.yaml       # مصادر RSS
  src/                 # الكود
  scripts/
    setup_check.py     # فحص البيئة
    run_pipeline.py    # تشغيل سريع
  tests/               # اختبارات
  output/              # مخرجات كل تشغيل (فيديو/صوت/صور/نص)
  data/                # السجل والنتائج
  .github/workflows/   # GitHub Actions
```

## المتطلبات (مجانية)

- Python 3.10+ (موجود على جهازك: Python 3.12)
- `ffmpeg` / `ffprobe` (موجود)
- إنترنت لجلب RSS وTTS (edge-tts)

لا يحتاج API مدفوع. YouTube API مجاني ضمن حصة Google، لكنه يحتاج إعداد OAuth من حسابك.

## التشغيل المحلي (Windows)

من مجلد المشروع:

```powershell
cd "C:\Users\AFRICA GAMING\Documents\Default Project\hard-gaming-ai"
$py = "C:\Users\AFRICA GAMING\AppData\Local\Programs\Python\Python312\python.exe"

# 1) فحص البيئة
& $py scripts/setup_check.py

# 2) تثبيت المتطلبات
& $py -m pip install -r requirements.txt

# 3) تشغيل الاختبارات
& $py -m pytest -q

# 4) تشغيل خط الإنتاج (Dry Run آمن)
& $py -m src.main --mode short
```

> إذا كان `python` في PATH عندك مضبوط، تقدر تستخدم `python` بدل المسار الكامل.

المخرجات تظهر في `output/<timestamp>_<mode>_<topic>/`:
- `video.mp4`
- `voice.mp3`
- `subtitles.srt`
- `thumbnail.png`
- `title.txt` / `description.txt` / `metadata.json`
- `script.txt` / `run_record.json`

## الإعداد

### 1) الإعداد العام
عدّل `config/config.yaml`:
- `content.categories`: fortnite / anime / gaming
- `content.video_mode`: short | long | both
- `content.max_topics_per_run`: عدد المواضيع لكل تشغيل
- `safety.dry_run`: خلّه `true` أثناء الاختبار
- `youtube.enabled`: خلّه `false` حتى توافق

### 2) المصادر
عدّل `config/sources.yaml`.
- استخدم مصادر موثوقة/رسمية.
- إذا مصدر رجّع 403/تعطل، عطّله أو بدّله (المشروع يتجاوز المصدر الفاشل ولا ينهار).
- لا تضف مصادر إشاعات كمصدر موثوق.

### 3) الصوت (المؤثرات والموسيقى)
- **المؤثرات (SFX)**: من earshot (مجاني للاستخدام التجاري بلا نسبة). مولّدة مسبقاً في `assets/sfx/film/` (17 صوت: whoosh / hit / pop / success ...). لإعادة توليدها:
  `python -m earshot make --set film -o assets/sfx/film`
  التوزيع في `config/config.yaml` تحت `audio.sfx` (hook → whoosh، title → hit، كل نقطة → pop، الاشتراك → success).
- **الموسيقى**: من Openverse (`https://api.openverse.org/v1/audio/`) — مجانية لكن **كل مقطع له رخصته**. الكود يقبل فقط الرخص الآمنة تجارياً: `cc0`, `by`, `by-sa` (يرفض NC/ND)، ويحفظ الرخصة في `*.license.json` مع الملف، ويضيف سطر النسبة تلقائياً في وصف الفيديو. إن فشل التحميل يكمل الفيديو بالصوت والمؤثرات فقط.
- للتحكم: `audio.sfx.enabled` و `audio.music.enabled` (أو غيّر `audio.music.query`) في `config/config.yaml`.

### 4) تستعمل صوتك الخاص (بلا TTS)
1. افتح `input/script.txt` وسجّل النص بصوتك (wav/mp3/m4a، بلا موسيقى خلفية).
2. حط الملف فـ `input/voice.wav`.
3. شغّل: `python scripts/use_my_voice.py`
   يصاوب `output/<وقت>_own_voice_<عنوان>/video.mp4` مع الترجمة (توقيت تقديري على طول الصوت) + المؤثرات + الموسيقى، **بلا رفع**.
4. باش تبدّل النص: عدّل `input/script.json` (سطر `script` = الكلام المنطوق، `sections` = اللي كيبان فـ السلايدات).

## ربط YouTube (يتطلب تدخل منك)

النشر **لا يعمل** تلقائياً. هذا مقصود. لتفعيله لاحقاً:

1. أنشئ مشروع في Google Cloud وفعّل **YouTube Data API v3**.
2. أنشئ OAuth Client (Desktop App) وحمّل ملف `client_secret.json`.
3. ضع الملف هنا: `config/client_secret.json`.
4. شغّل مرة محلية لعمل تسجيل دخول OAuth (سيُنشئ `config/token.json`).
5. راجع فيديو تجريبي من مجلد `output/` بنفسك.
6. بعد الموافقة فقط:
   - انسخ `data/approval.example.json` إلى `data/approval.json` وعبّئ بيانات الموافقة.
   - في `.env` ضع `YOUTUBE_CHANNEL_APPROVED=true`.
   - في `config/config.yaml` اجعل `safety.dry_run: false` و `youtube.enabled: true`.
   - أبقِ `privacy_status: private` لأول رفع حقيقي.

بدون هذه الخطوات، سيبقى النشر محظوراً (وهذا سلوك آمن).

## التشغيل السحابي (GitHub Actions)

الملف: `.github/workflows/run-pipeline.yml`

- يعمل يدوياً (workflow_dispatch) وبجدول يومي.
- يثبّت ffmpeg والمتطلبات ويشغّل الاختبارات ثم pipeline.
- يرفع المخرجات كـ Artifact.
- **لا ينشر** على YouTube افتراضياً.

لتشغيله على GitHub:
1. ارفع المشروع إلى مستودع GitHub.
2. تأكد أن Actions مفعّلة.
3. (اختياري) أضف Secrets فقط إذا قررت النشر لاحقاً: `YOUTUBE_CHANNEL_APPROVED`, `YOUTUBE_PRIVACY_STATUS`, `PEXELS_API_KEY`.

ملاحظة: GitHub Actions مجاني ضمن حدود الاستخدام (دقائق/تخزين). راقب الاستهلاك.

## حدود وأمان (مهم)

- **لا API مدفوع مفترض**: النظام يعمل بالوضع المجاني/المحلي.
- **الخدمات المجانية ليست بلا حدود**: RSS/edge-tts/GitHub/YouTube quota قد تتغير أو تُحد.
- **حقوق النشر**: لا تستخدم لقطات/موسيقى/شخصيات محمية بدون ترخيص. الإعداد الافتراضي يولّد سلايدات أصلية بسيطة.
- **لا أخبار غير مؤكدة**: selector يرشّح الإشاعات/التسريبات ويُفضّل المصادر الرسمية/الموثوقة.
- **لا نشر قبل الموافقة**: محمي في الكود + الإعدادات.
- **مراجعة بشرية**: راجع العنوان/الوصف/الفيديو قبل أي رفع عام.

## ما الذي يحتاج تدخل منك فقط

1. **مراجعة أول فيديو تجريبي** (الموجود في `output/`) والموافقة على الأسلوب.
2. **ربط قناة YouTube** (OAuth + client_secret.json) إذا بغيت النشر.
3. **قرار النشر**: متى تتحول من private إلى public.
4. (اختياري) إضافة خط عربي أجمل في `assets/fonts/` أو مفتاح Pexels مجاني للصور.
5. (اختياري) تعديل مصادر RSS لتناسب المحتوى الذي تريده بالضبط.

## استكشاف الأخطاء

- مصدر RSS يعطي 403: هذا يحدث أحياناً مع حماية المواقع. غيّر المصدر في `sources.yaml`.
- لا يوجد SRT دقيق 100%: edge-tts قد لا يعيد توقيت كلمات لبعض الأصوات؛ النظام يستخدم fallback تقريبي.
- خط عربي متقطع: ثبّت خط عربي TTF في `assets/fonts/` وثبّت `arabic-reshaper` و`python-bidi` (موجودان في requirements).
- فشل الرفع: تأكد من صلاحيات OAuth وحصة YouTube API وأن الموافقة مفعّلة.
