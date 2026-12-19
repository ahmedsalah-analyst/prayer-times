"""مواعيد الصلاة من Aladhan (حساب الهيئة المصرية العامة للمساحة)، وتخزينها عشان البرنامج يشتغل من غير نت.

بيجيب الشهر الحالي والشهر اللي بعده مرة واحدة ويحفظهم في ملف، فلو النت فصل المواعيد بتفضل موجودة لحد شهرين.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

API = "https://api.aladhan.com/v1"
METHOD = 5                                          # الهيئة المصرية العامة للمساحة (الفجر 19.5° والعشاء 17.5°)
PRAYERS = [("Fajr", "الفجر"), ("Sunrise", "الشروق"), ("Dhuhr", "الظهر"), ("Asr", "العصر"),
           ("Maghrib", "المغرب"), ("Isha", "العشاء")]
NAMES = dict(PRAYERS)
FIVE = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]  # «الصلاة الجاية» من دول بس (الشروق مش صلاة)
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
          "ديسمبر"]
WEEKDAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


class FetchError(RuntimeError):
    pass


@dataclass(frozen=True)
class Location:
    name: str
    lat: float | None = None
    lon: float | None = None
    city: str = ""
    country: str = ""

    @property
    def key(self) -> str:
        return f"{self.lat:.4f},{self.lon:.4f}" if self.lat is not None else f"{self.city.lower()}|{self.country.lower()}"

    def url(self, year: int, month: int) -> str:
        if self.lat is not None:
            q = {"latitude": self.lat, "longitude": self.lon, "method": METHOD}
            return f"{API}/calendar/{year}/{month}?{urllib.parse.urlencode(q)}"
        q = {"city": self.city, "country": self.country, "method": METHOD}
        return f"{API}/calendarByCity/{year}/{month}?{urllib.parse.urlencode(q)}"

    def to_dict(self) -> dict:
        return {"name": self.name, "lat": self.lat, "lon": self.lon, "city": self.city, "country": self.country}

    @classmethod
    def from_dict(cls, d: dict) -> Location:
        return cls(d.get("name", ""), d.get("lat"), d.get("lon"), d.get("city", ""), d.get("country", ""))


def parse_month(js: dict) -> dict:
    """رد Aladhan ← {"timezone", "days": {"2026-12-19": {"Fajr": "05:13", …, "hijri": "10 رجب 1448"}}}.

    (الإحداثيات اللي في الرد مش بيتعتمد عليها للمدن، فمش بنحفظها — المنطقة الزمنية هي اللي بتبيّن المكان.)"""
    if js.get("code") != 200 or not isinstance(js.get("data"), list):
        raise FetchError(str(js.get("data") or js.get("status") or "رد غير متوقع"))
    days, meta = {}, {}
    for item in js["data"]:
        g = item["date"]["gregorian"]["date"]                       # DD-MM-YYYY
        d, m, y = g.split("-")
        h = item["date"]["hijri"]
        day = {k: item["timings"][k].split(" ")[0] for k, _ in PRAYERS}
        day["hijri"] = f'{int(h["day"])} {h["month"]["ar"]} {h["year"]}'
        days[f"{y}-{m}-{d}"] = day
        meta = item["meta"]
    return {"timezone": meta.get("timezone", "Africa/Cairo"), "days": days}


def fetch_month(loc: Location, year: int, month: int, opener=None, timeout: float = 20) -> dict:
    opener = opener or urllib.request.urlopen
    req = urllib.request.Request(loc.url(year, month), headers={"User-Agent": "prayer-times-app"})
    try:
        with opener(req, timeout=timeout) as r:
            return parse_month(json.loads(r.read().decode("utf-8")))
    except FetchError:
        raise
    except Exception as e:                                          # noqa: BLE001 — نت فاصل، سيرفر واقع، رد بايظ…
        raise FetchError(str(e)) from e


def cache_path() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home()) / "PrayerTimes"
    base.mkdir(parents=True, exist_ok=True)
    return base / "cache.json"


def load_cache(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_cache(path: Path, cache: dict):
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)                                               # مايبوظش الملف لو البرنامج اتقفل في النص


def next_month(year: int, month: int) -> tuple:
    return (year + 1, 1) if month == 12 else (year, month + 1)


@dataclass
class Result:
    data: dict | None                                               # {"timezone", "days", "fetched", …}
    source: str                                                     # online / cache / none
    error: str = ""


def get_times(loc: Location, today: dt.date, path: Path | None = None, fetch=fetch_month) -> Result:
    """بيحاول يجيب الشهر الحالي واللي بعده من النت. لو فشل، بيرجع للمحفوظ. ولو مفيش محفوظ، بيقول كده."""
    path = path or cache_path()
    cache = load_cache(path)
    entry = cache.get(loc.key)
    try:
        months = [fetch(loc, today.year, today.month), fetch(loc, *next_month(today.year, today.month))]
    except FetchError as e:
        if entry and str(today) in entry.get("days", {}):
            return Result(entry, "cache", str(e))
        return Result(None, "none", str(e))
    days = dict(entry["days"]) if entry else {}
    for m in months:
        days.update(m["days"])
    keep = str(today - dt.timedelta(days=3))
    entry = {**months[0], "days": {k: v for k, v in sorted(days.items()) if k >= keep},
             "fetched": dt.datetime.now().isoformat(timespec="minutes")}
    cache[loc.key] = entry
    try:
        save_cache(path, cache)
    except OSError:
        pass
    return Result(entry, "online")


def prayer_moments(data: dict, day: dt.date) -> list:
    """[(المفتاح، datetime بتوقيت المدينة)] ليوم معيّن — فاضية لو اليوم مش محفوظ."""
    d = data["days"].get(str(day))
    if not d:
        return []
    tz = ZoneInfo(data.get("timezone") or "Africa/Cairo")
    out = []
    for key, _ in PRAYERS:
        h, m = map(int, d[key].split(":"))
        out.append((key, dt.datetime(day.year, day.month, day.day, h, m, tzinfo=tz)))
    return out


def next_prayer(data: dict, now: dt.datetime):
    """(المفتاح، الوقت، الباقي) للصلاة الجاية من الخمسة — بعد العشاء بتبقى فجر بكره. None لو مفيش بيانات."""
    tz = ZoneInfo(data.get("timezone") or "Africa/Cairo")
    local = now.astimezone(tz)
    for offset in (0, 1):
        for key, when in prayer_moments(data, local.date() + dt.timedelta(days=offset)):
            if key in FIVE and when > local:
                return key, when, when - local
    return None


def due_prayer(data: dict, now: dt.datetime, window: int = 120):
    """(المفتاح، الوقت) لو صلاة من الخمسة دخل وقتها في آخر window ثانية — عشان الأذان.

    الشباك ده عشان لو الجهاز كان نايم ساعة وصحي، مايأذنش متأخر.
    """
    tz = ZoneInfo(data.get("timezone") or "Africa/Cairo")
    local = now.astimezone(tz)
    for key, when in prayer_moments(data, local.date()):
        if key in FIVE and dt.timedelta(0) <= local - when < dt.timedelta(seconds=window):
            return key, when
    return None


def city_now(data: dict | None) -> dt.datetime:
    tz = ZoneInfo((data or {}).get("timezone") or "Africa/Cairo")
    return dt.datetime.now(tz)


def fmt_12h(hhmm: str) -> str:
    """«17:05» ← «5:05 م»."""
    h, m = map(int, hhmm.split(":"))
    return f"{(h % 12) or 12}:{m:02d} {'ص' if h < 12 else 'م'}"


def fmt_left(delta: dt.timedelta) -> str:
    s = max(0, int(delta.total_seconds()))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def fmt_stamp(iso: str) -> str:
    """«2026-12-19T11:55» ← «19 ديسمبر 11:55 ص» (من غير أرقام تتقلب في الواجهة العربي)."""
    try:
        t = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{t.day} {MONTHS[t.month - 1]} {fmt_12h(f'{t.hour}:{t.minute:02d}')}"


def fmt_date(day: dt.date, hijri: str = "") -> str:
    g = f"{WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]} {day.year}"
    return f"{g}  ·  {hijri}" if hijri else g
