# هوية قناة HARD GAMING AI (Banner + Logo + الصورة)

ألوان الهوية (نفس ألوان الفيديوهات):
- خلفية: `#0B0F1A`
- أخضر نيون: `#7CFF00`
- أبيض: `#FFFFFF`

## الملفات

| الملف | المقاس | الاستعمال |
|---|---|---|
| `banner_2560x1440.png` | 2560×1440 | بانر القناة (كل النص داخل المنطقة الآمنة 1546×423) |
| `banner_safe_preview.png` | 2560×1440 | معاينة فقط: الإطار الأحمر = المنطقة الآمنة (لا ترفعه) |
| `profile_800.png` | 800×800 | صورة القناة (دائرية وآمنة للقص) |
| `logo.png` | 1024×1024 | اللوغو (للماء/المتجر/تويتر...) |
| `logo_512.png` | 512×512 | نسخة أصغر |

## كيفاش تحطهم فـ YouTube Studio
1. افتح [studio.youtube.com](https://studio.youtube.com) → **Customization** (التخصيص) → **Branding** (الهوية).
2. **Picture**: ارفع `assets/brand/profile_800.png`.
3. **Banner image**: ارفع `assets/brand/banner_2560x1440.png`.
4. اضغط **Publish** فـ الأعلى.

## إعادة التوليد
```
python scripts/make_brand_assets.py
```
السكريبت `scripts/make_brand_assets.py` يرسم كلشي محلياً بـ Pillow (بلا خدمات مدفوعة).
الخطوط: Impact للإنجليزي + Tahoma Bold للعربي (خطوط النظام).
