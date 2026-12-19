"""الواجهة: المحافظة، والتاريخ (ميلادي وهجري)، والصلاة الجاية والوقت الباقي عليها، ومواعيد اليوم.

    python run_app.py
"""
from __future__ import annotations

import datetime as dt
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget)

from . import __version__
from .cities import GOVERNORATES
from .core import (NAMES, PRAYERS, Location, Result, cache_path, city_now, fetch_month, fmt_12h, fmt_date, fmt_left,
                   fmt_stamp, get_times, load_cache, next_prayer)

OTHER = "مدينة تانية (برّه مصر)…"
REFRESH_EVERY_MS = 6 * 3600 * 1000              # تحديث كل 6 ساعات
RETRY_MS = 2 * 60 * 1000                        # لو مفيش نت ومفيش محفوظ: محاولة كل دقيقتين

QSS = """
QWidget { font-family: "Segoe UI"; font-size: 11pt; color: #1F2A37; }
QWidget#root { background: #F4F6F5; }
QFrame#header { background: #1E5F5B; border-radius: 0; }
QFrame#header QLabel { color: #E8F1EF; }
QComboBox, QLineEdit { padding: 6px 10px; border: 1px solid #B9C7C4; border-radius: 6px; background: white; }
QPushButton { padding: 6px 14px; border: 1px solid #B9C7C4; border-radius: 6px; background: white; }
QPushButton:hover { background: #EEF4F2; }
QLabel#date { color: #4A5B57; font-size: 10.5pt; }
QFrame#next { background: #1E5F5B; border-radius: 14px; }
QFrame#next QLabel { color: white; }
QLabel#nextCaption { color: #CFE3DF; font-size: 10pt; }
QLabel#nextName { font-size: 22pt; font-weight: bold; }
QLabel#nextTime { font-size: 14pt; color: #F2D98C; }
QLabel#countdown { font-size: 26pt; font-weight: bold; font-family: "Consolas", "Segoe UI"; }
QFrame#row { background: white; border: 1px solid #E1E8E6; border-radius: 10px; }
QFrame#row[state="next"] { background: #FBF3D9; border: 2px solid #C9A227; }
QFrame#row[state="past"] QLabel { color: #9AA8A5; }
QLabel#rowName { font-size: 13pt; font-weight: 600; }
QLabel#rowTime { font-size: 13pt; }
QLabel#status { color: #5A6B67; font-size: 9.5pt; }
QLabel#status[warn="true"] { color: #9A5B00; }
"""


class Bridge(QObject):
    done = Signal(object, object)               # (Location، Result) — من thread التحميل للواجهة


class PrayerWindow(QWidget):
    def __init__(self, fetch=fetch_month, cache_file: Path | None = None, settings: QSettings | None = None,
                 autostart: bool = True):
        super().__init__()
        self.setObjectName("root")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle("مواعيد الصلاة")
        self.setFixedWidth(440)
        self.fetch = fetch
        self.cache_file = cache_file or cache_path()
        self.settings = settings or QSettings("ahmedsalah-analyst", "PrayerTimes")
        self.data = None
        self.source = "none"
        self.error = ""
        self.loading = False
        self.shown_day = None
        self.bridge = Bridge()
        self.bridge.done.connect(self._loaded)
        self._build()
        self.location = self._saved_location()
        self._select_location(self.location)
        self._from_cache()
        self.tick = QTimer(self, interval=1000, timeout=self._tick)
        self.tick.start()
        self.auto = QTimer(self, timeout=self.refresh)
        if autostart:
            self.refresh()

    # ── البناء ──
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 12)
        root.setSpacing(10)

        header = QFrame(objectName="header")
        hl = QVBoxLayout(header)
        hl.setContentsMargins(16, 12, 16, 12)
        title = QLabel("مواعيد الصلاة")
        f = title.font()
        f.setPointSize(15)
        f.setBold(True)
        title.setFont(f)
        self.combo = QComboBox()
        self.combo.addItems([g[0] for g in GOVERNORATES] + [OTHER])
        self.combo.setMaxVisibleItems(15)
        self.combo.activated.connect(self._combo_changed)
        top = QHBoxLayout()
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.combo)
        hl.addLayout(top)
        self.other_box = QWidget()
        ol = QHBoxLayout(self.other_box)
        ol.setContentsMargins(0, 6, 0, 0)
        self.city_edit = QLineEdit(placeholderText="المدينة بالإنجليزي (Riyadh)")
        self.country_edit = QLineEdit(placeholderText="الدولة (Saudi Arabia)")
        go = QPushButton("تمام")
        go.clicked.connect(self._other_chosen)
        self.country_edit.returnPressed.connect(self._other_chosen)
        for w in (self.city_edit, self.country_edit, go):
            ol.addWidget(w)
        self.other_box.hide()
        hl.addWidget(self.other_box)
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(16, 0, 16, 0)
        body.setSpacing(10)
        self.date_lbl = QLabel(objectName="date", alignment=Qt.AlignCenter)
        body.addWidget(self.date_lbl)

        card = QFrame(objectName="next")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 16)
        cl.setSpacing(2)
        self.next_caption = QLabel("الصلاة الجاية", objectName="nextCaption", alignment=Qt.AlignCenter)
        self.next_name = QLabel("—", objectName="nextName", alignment=Qt.AlignCenter)
        self.next_time = QLabel("", objectName="nextTime", alignment=Qt.AlignCenter)
        self.countdown = QLabel("--:--:--", objectName="countdown", alignment=Qt.AlignCenter)
        self.countdown.setLayoutDirection(Qt.LeftToRight)
        for w in (self.next_caption, self.next_name, self.next_time, self.countdown):
            cl.addWidget(w)
        body.addWidget(card)

        grid = QGridLayout()
        grid.setSpacing(8)
        self.rows = {}
        for i, (key, name) in enumerate(PRAYERS):
            fr = QFrame(objectName="row")
            fl = QHBoxLayout(fr)
            fl.setContentsMargins(14, 8, 14, 8)
            n = QLabel(name, objectName="rowName")
            t = QLabel("--:--", objectName="rowTime")
            fl.addWidget(n)
            fl.addStretch()
            fl.addWidget(t)
            grid.addWidget(fr, i // 2, i % 2)
            self.rows[key] = (fr, t)
        body.addLayout(grid)

        bottom = QHBoxLayout()
        self.status = QLabel(objectName="status", wordWrap=True)
        self.refresh_btn = QPushButton("تحديث")
        self.refresh_btn.clicked.connect(self.refresh)
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.refresh_btn)
        body.addLayout(bottom)
        root.addLayout(body)

    # ── المكان ──
    def _saved_location(self) -> Location:
        try:
            import json
            raw = self.settings.value("location")
            if raw:
                return Location.from_dict(json.loads(raw))
        except Exception:                                          # noqa: BLE001
            pass
        name, lat, lon = GOVERNORATES[0]
        return Location(name, lat, lon)

    def _remember(self, loc: Location):
        import json
        self.settings.setValue("location", json.dumps(loc.to_dict(), ensure_ascii=False))

    def _select_location(self, loc: Location):
        names = [g[0] for g in GOVERNORATES]
        if loc.lat is not None and loc.name in names:
            self.combo.setCurrentIndex(names.index(loc.name))
            self.other_box.hide()
        else:
            self.combo.setCurrentIndex(len(names))
            self.city_edit.setText(loc.city)
            self.country_edit.setText(loc.country)
            self.other_box.show()

    def _combo_changed(self, index: int):
        if index == len(GOVERNORATES):
            self.other_box.show()
            self.city_edit.setFocus()
            return
        self.other_box.hide()
        name, lat, lon = GOVERNORATES[index]
        self.set_location(Location(name, lat, lon))

    def _other_chosen(self):
        city, country = self.city_edit.text().strip(), self.country_edit.text().strip()
        if not city or not country:
            (self.city_edit if not city else self.country_edit).setFocus()
            return
        self.set_location(Location(f"{city}، {country}", city=city, country=country))

    def set_location(self, loc: Location, sync: bool = False):
        self.location = loc
        self._remember(loc)
        self.data, self.source, self.error = None, "none", ""
        self._from_cache()
        self.refresh(sync=sync)

    # ── التحميل ──
    def _from_cache(self):
        """اعرض المحفوظ على طول (قبل ما النت يرد) — البرنامج بيفتح بالمواعيد حتى من غير نت."""
        entry = load_cache(self.cache_file).get(self.location.key)
        if entry and str(city_now(entry).date()) in entry.get("days", {}):
            self.data, self.source = entry, "cache"
        self.render()

    def refresh(self, sync: bool = False):
        if self.loading:
            return
        self.loading = True
        self.refresh_btn.setEnabled(False)
        self.status.setText("بيحدّث المواعيد…")
        loc, today = self.location, city_now(self.data).date()

        def work():
            result = get_times(loc, today, self.cache_file, self.fetch)
            self.bridge.done.emit(loc, result)

        if sync:
            self._loaded(loc, get_times(loc, today, self.cache_file, self.fetch))
        else:
            threading.Thread(target=work, daemon=True).start()

    def _loaded(self, loc: Location, result: Result):
        self.loading = False
        self.refresh_btn.setEnabled(True)
        if loc != self.location:                                   # المستخدم غيّر المكان وهو بيحمّل
            return
        if result.data:
            self.data = result.data
        self.source, self.error = result.source, result.error
        self.auto.start(RETRY_MS if result.source == "none" else REFRESH_EVERY_MS)
        self.render()

    # ── العرض ──
    def render(self):
        now = city_now(self.data)
        self.shown_day = now.date()
        day = self.data["days"].get(str(now.date())) if self.data else None
        self.date_lbl.setText(fmt_date(now.date(), day["hijri"] if day else ""))
        nxt = next_prayer(self.data, now) if self.data else None
        for key, (fr, t) in self.rows.items():
            t.setText(fmt_12h(day[key]) if day else "--:--")
            state = ""
            if day:
                h, m = map(int, day[key].split(":"))
                if nxt and key == nxt[0] and nxt[1].date() == now.date():
                    state = "next"
                elif (h, m) <= (now.hour, now.minute):
                    state = "past"
            fr.setProperty("state", state)
            fr.style().unpolish(fr)
            fr.style().polish(fr)
            for lbl in fr.findChildren(QLabel):
                lbl.style().unpolish(lbl)
                lbl.style().polish(lbl)
        if nxt:
            key, when, left = nxt
            self.next_name.setText(NAMES[key])
            tomorrow = " (بكره)" if when.date() != now.date() else ""
            self.next_time.setText(fmt_12h(f"{when.hour}:{when.minute:02d}") + tomorrow)
            self.countdown.setText(fmt_left(left))
        else:
            self.next_name.setText("—")
            self.next_time.setText("")
            self.countdown.setText("--:--:--")
        self._status()

    def _status(self):
        warn = False
        if self.source == "online":
            text = f"اتحدّثت {fmt_stamp(self.data.get('fetched', ''))} · {self.location.name}"
        elif self.source == "cache":
            text = f"مفيش نت — المواعيد من آخر تحديث ({fmt_stamp(self.data.get('fetched', ''))})"
            warn = True
        else:
            text = ("مفيش نت ومفيش مواعيد محفوظة للمكان ده — هحاول تاني كمان دقيقتين"
                    if self.error else "")
            warn = bool(self.error)
        if self.data and self.location.lat is None:                # مدينة بالاسم: وريه اتحسب على أنهي مكان
            text += f"\nاتحسب على توقيت: {self.data.get('timezone')} — اتأكد إنها مدينتك"
        self.status.setText(text)
        self.status.setProperty("warn", "true" if warn else "false")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def _tick(self):
        now = city_now(self.data)
        if now.date() != self.shown_day:
            self.render()
            return
        nxt = next_prayer(self.data, now) if self.data else None
        if not nxt:
            return
        if self.next_name.text() != NAMES[nxt[0]]:                 # الصلاة دخلت ← اللي بعدها
            self.render()
        else:
            self.countdown.setText(fmt_left(nxt[2]))


def light_palette() -> QPalette:
    pal = QPalette()
    for role, color in ((QPalette.Window, "#F4F6F5"), (QPalette.WindowText, "#1F2A37"), (QPalette.Base, "#FFFFFF"),
                        (QPalette.Text, "#1F2A37"), (QPalette.Button, "#FFFFFF"), (QPalette.ButtonText, "#1F2A37"),
                        (QPalette.Highlight, "#CFE3DF"), (QPalette.HighlightedText, "#1F2A37")):
        pal.setColor(role, QColor(color))
    return pal


def resource(*parts) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base.joinpath(*parts)


def make_app(argv=None) -> QApplication:
    app = QApplication.instance() or QApplication(sys.argv if argv is None else argv)
    app.setStyle("Fusion")
    app.setPalette(light_palette())
    app.setFont(QFont("Segoe UI", 11))
    app.setStyleSheet(QSS)
    app.setApplicationName("Prayer Times")
    app.setApplicationVersion(__version__)
    icon = resource("assets", "icon.png")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    return app


def selftest() -> int:
    """فحص الـ exe من غير نت ومن غير نافذة: SSL والمناطق الزمنية والواجهة نفسها."""
    import ssl
    import tempfile
    from zoneinfo import ZoneInfo
    ssl.create_default_context()
    ZoneInfo("Africa/Cairo")
    today = dt.datetime.now(ZoneInfo("Africa/Cairo")).date()
    fake = {"timezone": "Africa/Cairo", "days": {}}
    for k in range(3):
        d = today + dt.timedelta(days=k)
        fake["days"][str(d)] = {"Fajr": "05:00", "Sunrise": "06:30", "Dhuhr": "12:00", "Asr": "15:00",
                                "Maghrib": "17:30", "Isha": "19:00", "hijri": "1 رجب 1448"}

    def fetch(loc, year, month, **kw):
        return {**fake, "days": {k: v for k, v in fake["days"].items() if k.startswith(f"{year}-{month:02d}")}}

    with tempfile.TemporaryDirectory() as tmp:
        settings = QSettings(str(Path(tmp) / "s.ini"), QSettings.IniFormat)
        w = PrayerWindow(fetch=fetch, cache_file=Path(tmp) / "c.json", settings=settings, autostart=False)
        w.refresh(sync=True)
        ok = w.source == "online" and w.rows["Fajr"][1].text() == "5:00 ص"
    return 0 if ok else 1


def main(argv=None) -> int:
    argv = sys.argv if argv is None else argv
    app = make_app(argv)
    if len(argv) > 1 and argv[1] == "--selftest":
        return selftest()
    w = PrayerWindow()
    w.show()
    return app.exec()
