"""الواجهة من غير شاشة ومن غير نت (fetch مزيّف)."""
import datetime as dt
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from prayer_times import app as ui  # noqa: E402
from prayer_times.core import FetchError, Location, city_now  # noqa: E402

APP = ui.make_app(["test"])
TIMES = {"Fajr": "00:01", "Sunrise": "00:02", "Dhuhr": "00:03", "Asr": "23:56", "Maghrib": "23:57", "Isha": "23:58"}


def fake_data():
    today = city_now(None).date()
    days = {str(today + dt.timedelta(days=k)): {**TIMES, "hijri": "1 رجب 1448"} for k in range(-1, 40)}
    return {"timezone": "Africa/Cairo", "days": days}


def online(loc, year, month, **kw):
    d = fake_data()
    return {**d, "days": {k: v for k, v in d["days"].items() if k.startswith(f"{year}-{month:02d}")}}


def offline(*a, **k):
    raise FetchError("no internet")


@pytest.fixture()
def env(tmp_path):
    return tmp_path / "cache.json", QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)


def window(env, fetch=online):
    cache, settings = env
    w = ui.PrayerWindow(fetch=fetch, cache_file=cache, settings=settings, autostart=False)
    w.refresh(sync=True)
    return w


def test_shows_times_and_the_next_prayer(env):
    w = window(env)
    assert w.source == "online"
    assert w.rows["Fajr"][1].text() == "12:01 ص" and w.rows["Isha"][1].text() == "11:58 م"
    assert w.next_name.text() in {"الفجر", "الظهر", "العصر", "المغرب", "العشاء"}
    assert ":" in w.countdown.text() and "1448" in w.date_lbl.text()
    states = {k: fr.property("state") for k, (fr, _) in w.rows.items()}
    assert list(states.values()).count("next") <= 1


def test_remembers_the_location(env):
    w = window(env)
    w.set_location(Location("أسوان", 24.0889, 32.8998), sync=True)
    w2 = window(env)
    assert w2.location.name == "أسوان" and w2.combo.currentText() == "أسوان"


def test_other_city_shows_the_timezone(env):
    w = window(env)
    w.combo.setCurrentIndex(w.combo.count() - 1)
    w._combo_changed(w.combo.count() - 1)
    assert not w.other_box.isHidden()
    w.city_edit.setText("Riyadh")
    w.country_edit.setText("Saudi Arabia")
    w.loading = False
    w.set_location(Location("Riyadh، Saudi Arabia", city="Riyadh", country="Saudi Arabia"), sync=True)
    assert "اتحسب على توقيت" in w.status.text()
    w2 = window(env)
    assert w2.city_edit.text() == "Riyadh" and not w2.other_box.isHidden()


def test_works_offline_from_the_cache(env):
    window(env)                                               # أول مرة بنت — بيحفظ
    w = window(env, offline)
    assert w.source == "cache" and w.rows["Fajr"][1].text() == "12:01 ص"
    assert "مفيش نت" in w.status.text() and w.status.property("warn") == "true"


def test_offline_with_nothing_saved_does_not_crash(env):
    w = window(env, offline)
    assert w.source == "none" and w.rows["Fajr"][1].text() == "--:--" and w.countdown.text() == "--:--:--"
    assert "هحاول تاني" in w.status.text()
    assert w.auto.interval() == ui.RETRY_MS                   # بيحاول تاني لوحده


def test_selftest():
    assert ui.selftest() == 0
