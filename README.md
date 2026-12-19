<div dir="rtl">

# مواعيد الصلاة

**برنامج ديسكتوب صغير بالعربي: مواعيد الصلاة لمحافظتك، والصلاة الجاية، والوقت الباقي عليها بالثانية.**

> **للكمبيوتر بس — ويندوز 10 و 11.** مش تطبيق موبايل.

<p align="center"><img src="docs/screenshot.png" width="330" alt="البرنامج"> <img src="docs/adhan.png" width="330" alt="وقت الأذان"></p>

## بيعمل إيه

- **الصلوات الخمسة والشروق** بنظام 12 ساعة (5:13 ص)، والتاريخ الميلادي والهجري.
- **الصلاة الجاية** متعلّمة، وجنبها عدّاد تنازلي بالثانية. وبعد العشاء بيعدّ لفجر بكره.
- **بيأذّن في وقت كل صلاة** (الخمسة)، ويطلّع إشعار جنب الساعة وزرار «إيقاف الأذان». تقدر تختار صوت أذان من
  عندك (MP3 أو WAV) أو تقفل الأذان من «الإعدادات». ولو الجهاز كان نايم وصحي بعد الوقت، مش بيأذّن متأخر.
- **بيشتغل مع الويندوز** لو علّمت عليها في «الإعدادات»: بيفتح جنب الساعة من غير نافذة. ولما تقفل النافذة بيفضل
  شغّال جنب الساعة عشان يأذّن، و«خروج» من القايمة اللي جنب الساعة هو اللي بيقفله. ومش بيتفتح مرتين.
- **محافظات مصر الـ 27** بإحداثياتها، عشان الحساب يبقى مضبوط. وفيه «مدينة تانية» لو انت برّه مصر،
  والبرنامج بيكتب التوقيت اللي اتحسب عليه عشان تتأكد إنها مدينتك.
- **بيفتكر مدينتك** من مرة للتانية.
- **بيشتغل من غير نت:** بيحفظ الشهر الحالي واللي بعده، فلو النت فصل المواعيد بتفضل موجودة وبيقولك إنها من آخر
  تحديث. ولو مفيش نت ومفيش مواعيد محفوظة، بيقول كده وبيحاول تاني لوحده كل دقيقتين، **ومش بيقف**.
- **التوقيت الصيفي** محسوب، والعدّاد بيتحسب بتوقيت المدينة نفسها حتى لو ساعة الجهاز على توقيت تاني.
- الحساب بطريقة **الهيئة المصرية العامة للمساحة** (الفجر 19.5° والعشاء 17.5°)، من [Aladhan](https://aladhan.com/prayer-times-api).

## التشغيل

**[حمّل PrayerTimes.exe](https://github.com/ahmedsalah-analyst/prayer-times/releases/latest)**: ملف واحد (27 ميجا)، مش محتاج تثبيت.

</div>

```bash
pip install -r requirements-dev.txt
python run_app.py                               # البرنامج
python -m pytest                                # الاختبارات (33) — من غير نت ومن غير صوت
pyinstaller PrayerTimes.spec --noconfirm        # dist/PrayerTimes.exe
```

<div dir="rtl">

## الاختبارات

33 اختبار من غير نت ومن غير ما يطلع صوت، على رد حقيقي محفوظ من Aladhan (المنصورة، ديسمبر 2026). بتختبر:
- قراية الرد، والصلاة الجاية (والشروق مش بيتحسب صلاة)، وفجر بكره بعد العشاء، وآخر الشهر.
- التوقيت الصيفي، والحساب بتوقيت المدينة.
- التخزين لما النت يفصل، والحالة اللي مفيهاش نت ولا مواعيد محفوظة.
- الأذان: بيشتغل مرة واحدة في الوقت، ومش بيشتغل لو مقفول أو لو الجهاز صحي متأخر، والصوت اللي انت اختاره.
- إن ويندوز بيقدر يقرا ملف الأذان (من غير ما يشغّله)، وأمر التشغيل مع الويندوز.
- الواجهة نفسها (من غير شاشة)، وفحص الـ exe.

**صوت الأذان:** [Beautiful adhan](https://commons.wikimedia.org/wiki/File:Beautiful_adhan.ogg) لـ Adam-synagda، رخصة
CC0 (ملكية عامة). اتحوّل لـ MP3 بـ `tools/make_adhan.py`.

**الترخيص:** MIT.

</div>

---

**English:** a small Arabic desktop app (PySide6) for prayer times — **Windows PC only (Windows 10/11), not a mobile app**. It shows the five prayers plus sunrise in 12-hour format, the Gregorian and Hijri date, and the next prayer with a live countdown. It covers Egypt's 27 governorates by coordinates, plus any other city by name (it shows the resolved timezone). It remembers your city, caches two months so it works offline without crashing, and handles daylight saving and the city's own timezone. It plays the adhan at each prayer (CC0 recording, or your own MP3/WAV) through Windows MCI with no extra libraries, can start with Windows in the system tray, and runs as a single instance. Times come from the Aladhan API, Egyptian General Authority of Survey method. 33 offline tests.
