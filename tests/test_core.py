"""الحسابات والتخزين — على رد حقيقي محفوظ من Aladhan (المنصورة، ديسمبر 2026)، من غير نت."""
import datetime as dt
import io
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prayer_times import core  # noqa: E402
from prayer_times.core import FetchError, Location  # noqa: E402

FIX = json.loads((Path(__file__).parent / "fixtures" / "mansoura_2026-12.json").read_text(encoding="utf-8"))
CAIRO = ZoneInfo("Africa/Cairo")
MANSOURA = Location("الدقهلية (المنصورة)", 31.0409, 31.3785)


@pytest.fixture()
def dec():
    return core.parse_month(FIX)


def at(y, m, d, h, mi):
    return dt.datetime(y, m, d, h, mi, tzinfo=CAIRO)


def test_parse_month(dec):
    assert dec["timezone"] == "Africa/Cairo" and len(dec["days"]) == 31
    day = dec["days"]["2026-12-19"]
    assert day["Fajr"] == "05:14" and day["Maghrib"] == "16:56"          # من غير «(EET)»
    assert day["hijri"].endswith("1448") and day["hijri"].startswith("10 ")
    assert set(day) == {"Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha", "hijri"}


def test_bad_reply_is_an_error():
    with pytest.raises(FetchError):
        core.parse_month({"code": 400, "status": "BAD_REQUEST", "data": "Invalid city"})


def test_fetch_uses_coordinates_and_wraps_errors():
    seen = []

    def opener(req, timeout):
        seen.append(req.full_url)
        return io.BytesIO(json.dumps(FIX).encode())

    core.fetch_month(MANSOURA, 2026, 12, opener=opener)
    assert "calendar/2026/12?latitude=31.0409&longitude=31.3785&method=5" in seen[0]

    def broken(req, timeout):
        raise OSError("no internet")

    with pytest.raises(FetchError):
        core.fetch_month(MANSOURA, 2026, 12, opener=broken)


def test_city_location_url():
    loc = Location("Riyadh", city="Riyadh", country="Saudi Arabia")
    assert "calendarByCity/2026/1?city=Riyadh&country=Saudi+Arabia&method=5" in loc.url(2026, 1)
    assert loc.key == "riyadh|saudi arabia" and MANSOURA.key == "31.0409,31.3785"
    assert Location.from_dict(loc.to_dict()) == loc


def test_next_prayer_during_the_day(dec):
    key, when, left = core.next_prayer(dec, at(2026, 12, 19, 13, 0))
    assert key == "Asr" and (when.hour, when.minute) == (14, 37) and left == dt.timedelta(hours=1, minutes=37)


def test_sunrise_is_never_the_next_prayer(dec):
    assert core.next_prayer(dec, at(2026, 12, 19, 6, 0))[0] == "Dhuhr"


def test_after_isha_comes_tomorrows_fajr(dec):
    key, when, _ = core.next_prayer(dec, at(2026, 12, 19, 21, 0))
    assert key == "Fajr" and when.date() == dt.date(2026, 12, 20)


def test_month_end_needs_next_month(dec):
    assert core.next_prayer(dec, at(2026, 12, 31, 23, 0)) is None
    jan = {**dec, "days": {**dec["days"], "2027-01-01": dict(dec["days"]["2026-12-31"])}}
    assert core.next_prayer(jan, at(2026, 12, 31, 23, 0))[1].date() == dt.date(2027, 1, 1)


def test_next_prayer_in_the_city_timezone(dec):
    """ساعة الجهاز على توقيت تاني: الحساب بيتعمل بتوقيت المدينة."""
    utc_noon = dt.datetime(2026, 12, 19, 11, 0, tzinfo=dt.timezone.utc)         # = 1 الظهر في القاهرة
    assert core.next_prayer(dec, utc_noon)[0] == "Asr"


def fake_fetch(months):
    def fetch(loc, year, month, **kw):
        key = (year, month)
        if key not in months:
            raise FetchError("no internet")
        return months[key]
    return fetch


def test_online_saves_and_offline_uses_the_cache(dec, tmp_path):
    cache = tmp_path / "c.json"
    jan = {"timezone": "Africa/Cairo", "days": {"2027-01-01": dec["days"]["2026-12-31"]}}
    r = core.get_times(MANSOURA, dt.date(2026, 12, 19), cache, fake_fetch({(2026, 12): dec, (2027, 1): jan}))
    assert r.source == "online" and "2027-01-01" in r.data["days"] and r.data["fetched"]
    assert "2026-12-15" not in r.data["days"] and "2026-12-16" in r.data["days"]   # بيشيل الأيام القديمة
    off = core.get_times(MANSOURA, dt.date(2026, 12, 20), cache, fake_fetch({}))
    assert off.source == "cache" and off.data["days"]["2026-12-20"]["Fajr"] and off.error


def test_offline_without_cache(tmp_path):
    r = core.get_times(MANSOURA, dt.date(2026, 12, 19), tmp_path / "c.json", fake_fetch({}))
    assert r.source == "none" and r.data is None and r.error


def test_broken_cache_file_is_ignored(dec, tmp_path):
    cache = tmp_path / "c.json"
    cache.write_text("{not json", encoding="utf-8")
    assert core.get_times(MANSOURA, dt.date(2026, 12, 19), cache, fake_fetch({})).source == "none"


def test_summer_time_offset():
    june = {"timezone": "Africa/Cairo", "days": {"2026-06-15": {"Fajr": "04:08", "Sunrise": "05:54", "Dhuhr": "12:56",
                                                                "Asr": "16:32", "Maghrib": "19:58", "Isha": "21:31",
                                                                "hijri": ""}}}
    when = dict(core.prayer_moments(june, dt.date(2026, 6, 15)))["Fajr"]
    assert when.utcoffset() == dt.timedelta(hours=3)                          # التوقيت الصيفي


@pytest.mark.parametrize("hhmm, out", [("00:15", "12:15 ص"), ("05:13", "5:13 ص"), ("12:05", "12:05 م"),
                                       ("17:05", "5:05 م")])
def test_fmt_12h(hhmm, out):
    assert core.fmt_12h(hhmm) == out


def test_other_formats():
    assert core.fmt_left(dt.timedelta(hours=1, minutes=2, seconds=3)) == "01:02:03"
    assert core.fmt_left(dt.timedelta(seconds=-5)) == "00:00:00"
    assert core.fmt_stamp("2026-12-19T17:05") == "19 ديسمبر 5:05 م" and core.fmt_stamp("") == ""
    assert core.fmt_date(dt.date(2026, 12, 19), "10 رجب 1448") == "السبت 19 ديسمبر 2026  ·  10 رجب 1448"


def test_due_prayer_window(dec):
    assert core.due_prayer(dec, at(2026, 12, 19, 14, 37))[0] == "Asr"              # أول ما الوقت يدخل
    assert core.due_prayer(dec, at(2026, 12, 19, 14, 38))[0] == "Asr"              # لسه جوه الدقيقتين
    assert core.due_prayer(dec, at(2026, 12, 19, 14, 40)) is None                  # الجهاز صحي متأخر ← من غير أذان
    assert core.due_prayer(dec, at(2026, 12, 19, 14, 36)) is None
    sunrise = dec["days"]["2026-12-19"]["Sunrise"]
    h, m = map(int, sunrise.split(":"))
    assert core.due_prayer(dec, at(2026, 12, 19, h, m)) is None                     # الشروق مالوش أذان
