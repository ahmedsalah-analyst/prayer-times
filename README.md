<div dir="rtl">

# مواعيد الصلاة

**برنامج ديسكتوب صغير بالعربي: مواعيد الصلاة لمحافظتك، والصلاة الجاية، والوقت الباقي عليها بالثانية.**

<p align="center"><img src="docs/screenshot.png" width="360" alt="البرنامج"></p>

## بيعمل إيه

- **الصلوات الخمسة والشروق** بنظام 12 ساعة (5:13 ص)، والتاريخ الميلادي والهجري.
- **الصلاة الجاية** متعلّمة، وجنبها عدّاد تنازلي بالثانية. وبعد العشاء بيعدّ لفجر بكره.
- **محافظات مصر الـ 27** بإحداثياتها، عشان الحساب يبقى مضبوط. وفيه «مدينة تانية» لو انت برّه مصر،
  والبرنامج بيكتب التوقيت اللي اتحسب عليه عشان تتأكد إنها مدينتك.
- **بيفتكر مدينتك** من مرة للتانية.
- **بيشتغل من غير نت:** بيحفظ الشهر الحالي واللي بعده، فلو النت فصل المواعيد بتفضل موجودة وبيقولك إنها من آخر
  تحديث. ولو مفيش نت ومفيش مواعيد محفوظة، بيقول كده وبيحاول تاني لوحده كل دقيقتين، **ومش بيقف**.
- **التوقيت الصيفي** محسوب، والعدّاد بيتحسب بتوقيت المدينة نفسها حتى لو ساعة الجهاز على توقيت تاني.
- الحساب بطريقة **الهيئة المصرية العامة للمساحة** (الفجر 19.5° والعشاء 17.5°)، من [Aladhan](https://aladhan.com/prayer-times-api).

## التشغيل

**[حمّل PrayerTimes.exe](https://github.com/ahmedsalah-analyst/prayer-times/releases/latest)**: ملف واحد (24 ميجا)، مش محتاج تثبيت.

</div>

```bash
pip install -r requirements-dev.txt
python run_app.py                               # البرنامج
python -m pytest                                # الاختبارات (24) — من غير نت
pyinstaller PrayerTimes.spec --noconfirm        # dist/PrayerTimes.exe
```

<div dir="rtl">

## الاختبارات

24 اختبار من غير نت، على رد حقيقي محفوظ من Aladhan (المنصورة، ديسمبر 2026). بتختبر:
- قراية الرد، والصلاة الجاية (والشروق مش بيتحسب صلاة)، وفجر بكره بعد العشاء، وآخر الشهر.
- التوقيت الصيفي، والحساب بتوقيت المدينة.
- التخزين لما النت يفصل، والحالة اللي مفيهاش نت ولا مواعيد محفوظة.
- الواجهة نفسها (من غير شاشة)، وفحص الـ exe.

**الترخيص:** MIT.

</div>

---

**English:** a small Arabic desktop app (PySide6) for prayer times. It shows the five prayers plus sunrise in 12-hour format, the Gregorian and Hijri date, and the next prayer with a live countdown. It covers Egypt's 27 governorates by coordinates, plus any other city by name (it shows the resolved timezone). It remembers your city, caches two months so it works offline without crashing, and handles daylight saving and the city's own timezone. Times come from the Aladhan API, Egyptian General Authority of Survey method. 24 offline tests.
