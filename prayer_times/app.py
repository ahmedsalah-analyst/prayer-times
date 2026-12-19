"""الواجهة: المحافظة، والتاريخ (ميلادي وهجري)، والصلاة الجاية والوقت الباقي عليها، ومواعيد اليوم.
بيقعد جنب الساعة، وبيأذّن في وقت كل صلاة، وممكن يفتح مع الويندوز.

    python run_app.py            # عادي
    python run_app.py --tray     # يفتح جنب الساعة من غير نافذة (ده اللي بيتعمل مع الويندوز)
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QSystemTrayIcon,
                               QVBoxLayout, QWidget)

from . import __version__, system
from .cities import GOVERNORATES
from .core import (NAMES, PRAYERS, Location, Result, cache_path, city_now, due_prayer, fetch_month, fmt_12h,
                   fmt_date, fmt_left, fmt_stamp, get_times, load_cache, next_prayer)

OTHER = "مدينة تانية (برّه مصر)…"
REFRESH_EVERY_MS = 6 * 3600 * 1000              # تحديث كل 6 ساعات
RETRY_MS = 2 * 60 * 1000                        # لو مفيش نت ومفيش محفوظ: محاولة كل دقيقتين

QSS = """
QWidget { font-family: "Segoe UI"; font-size: 11pt; color: #1F2A37; }
QWidget#root, QDialog { background: #F4F6F5; }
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
QFrame#adhan { background: #FBF3D9; border: 2px solid #C9A227; border-radius: 10px; }
QLabel#adhanText { font-weight: bold; color: #7A5A00; }
QFrame#row { background: white; border: 1px solid #E1E8E6; border-radius: 10px; }
QFrame#row[state="next"] { background: #FBF3D9; border: 2px solid #C9A227; }
QFrame#row[state="past"] QLabel { color: #9AA8A5; }
QLabel#rowName { font-size: 13pt; font-weight: 600; }
QLabel#rowTime { font-size: 13pt; }
QLabel#status { color: #5A6B67; font-size: 9.5pt; }
QLabel#status[warn="true"] { color: #9A5B00; }
QLabel#hint { color: #5A6B67; font-size: 9.5pt; }
"""


class Bridge(QObject):
    done = Signal(object, object)               # (Location، Result) — من thread التحميل للواجهة


def resource(*parts) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base.joinpath(*parts)


DEFAULT_ADHAN = resource("assets", "adhan.mp3")


class SettingsDialog(QDialog):
    """التشغيل مع الويندوز، والأذان (شغّال ولا لأ، وصوته)."""

    def __init__(self, win: "PrayerWindow"):
        super().__init__(win)
        self.win = win
        self.setWindowTitle("الإعدادات")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumWidth(400)
        lay = QVBoxLayout(self)
        self.startup = QCheckBox("يشتغل مع الويندوز (يفتح جنب الساعة)")
        self.startup.setChecked(system.startup_enabled())
        self.adhan = QCheckBox("أذّن في وقت كل صلاة")
        self.adhan.setChecked(win.adhan_on)
        lay.addWidget(self.startup)
        lay.addWidget(self.adhan)
        self.file_lbl = QLabel(objectName="hint", wordWrap=True)
        lay.addWidget(self.file_lbl)
        row = QHBoxLayout()
        pick, default, test, stop = (QPushButton(t) for t in ("اختار صوت", "الصوت الأصلي", "جرّب", "وقّف"))
        pick.clicked.connect(self._pick)
        default.clicked.connect(lambda: self._set_file(""))
        test.clicked.connect(lambda: self.win.play_adhan(test=True))
        stop.clicked.connect(self.win.stop_adhan)
        for b in (pick, default, test, stop):
            row.addWidget(b)
        lay.addLayout(row)
        note = QLabel("البرنامج لازم يكون مفتوح أو جنب الساعة عشان يأذّن. لو قفلت النافذة بيفضل شغّال جنب الساعة.",
                      objectName="hint", wordWrap=True)
        lay.addWidget(note)
        ok = QPushButton("تمام")
        ok.clicked.connect(self._save)
        lay.addWidget(ok, alignment=Qt.AlignLeft)
        self._show_file()

    def _show_file(self):
        f = self.win.adhan_file
        self.file_lbl.setText("الصوت: الأذان الأصلي" if not f else f"الصوت: {Path(f).name}")

    def _set_file(self, path: str):
        self.win.settings.setValue("adhan_file", path)
        self._show_file()

    def _pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "اختار صوت الأذان", str(Path.home()), "صوت (*.mp3 *.wav)")
        if path:
            self._set_file(path)

    def _save(self):
        self.win.settings.setValue("adhan_on", self.adhan.isChecked())
        if self.startup.isChecked() != system.startup_enabled():
            if not system.set_startup(self.startup.isChecked()):
                QMessageBox.warning(self, "الإعدادات", "مقدرتش أغيّر التشغيل مع الويندوز.")
        self.accept()


class PrayerWindow(QWidget):
    def __init__(self, fetch=fetch_month, cache_file: Path | None = None, settings: QSettings | None = None,
                 autostart: bool = True, player=None, clock=None, tray: bool = True):
        super().__init__()
        self.setObjectName("root")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle("مواعيد الصلاة")
        self.setFixedWidth(440)
        self.fetch = fetch
        self.cache_file = cache_file or cache_path()
        self.settings = settings or QSettings("ahmedsalah-analyst", "PrayerTimes")
        self.player = player or system.AdhanPlayer()
        self.clock = clock or city_now
        self.data = None
        self.source = "none"
        self.error = ""
        self.loading = False
        self.shown_day = None
        self.announced = set()                                     # (التاريخ، الصلاة) اللي اتأذّن لها
        self.quitting = False
        self.bridge = Bridge()
        self.bridge.done.connect(self._loaded)
        self._build()
        self.tray = self._make_tray() if tray and QSystemTrayIcon.isSystemTrayAvailable() else None
        self.location = self._saved_location()
        self._select_location(self.location)
        self._from_cache()
        self.tick = QTimer(self, interval=1000, timeout=self._tick)
        self.tick.start()
        self.auto = QTimer(self, timeout=self.refresh)
        if autostart:
            self.refresh()

    # ── الإعدادات ──
    @property
    def adhan_on(self) -> bool:
        return str(self.settings.value("adhan_on", True)).lower() not in ("false", "0")

    @property
    def adhan_file(self) -> str:
        return str(self.settings.value("adhan_file", "") or "")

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

        self.adhan_box = QFrame(objectName="adhan")                # بيظهر والأذان شغّال
        al = QHBoxLayout(self.adhan_box)
        al.setContentsMargins(12, 6, 12, 6)
        self.adhan_lbl = QLabel(objectName="adhanText")
        stop = QPushButton("إيقاف الأذان")
        stop.clicked.connect(self.stop_adhan)
        al.addWidget(self.adhan_lbl)
        al.addStretch()
        al.addWidget(stop)
        self.adhan_box.hide()
        body.addWidget(self.adhan_box)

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
        settings_btn = QPushButton("الإعدادات")
        settings_btn.clicked.connect(lambda: SettingsDialog(self).exec())
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.refresh_btn)
        bottom.addWidget(settings_btn)
        body.addLayout(bottom)
        root.addLayout(body)

    def _make_tray(self) -> QSystemTrayIcon:
        tray = QSystemTrayIcon(QApplication.windowIcon(), self)
        menu = QMenu()
        menu.setLayoutDirection(Qt.RightToLeft)
        for text, slot in (("إظهار", self.show_window), ("إيقاف الأذان", self.stop_adhan), ("خروج", self.quit)):
            act = QAction(text, menu)
            act.triggered.connect(slot)
            menu.addAction(act)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: self.show_window()
                               if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        tray.setToolTip("مواعيد الصلاة")
        tray.show()
        self._menu = menu
        return tray

    def show_window(self):
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def quit(self):
        self.quitting = True
        self.stop_adhan()
        if self.tray:
            self.tray.hide()
        QApplication.instance().quit()

    def closeEvent(self, event):
        """قفل النافذة = يفضل شغّال جنب الساعة عشان الأذان. «خروج» من قايمة الساعة هو اللي بيقفله."""
        if self.tray and not self.quitting:
            event.ignore()
            self.hide()
            if not self.settings.value("tray_hint_shown"):
                self.tray.showMessage("مواعيد الصلاة", "البرنامج لسه شغّال جنب الساعة وهيأذّن في الوقت.",
                                      QSystemTrayIcon.Information, 5000)
                self.settings.setValue("tray_hint_shown", True)
            return
        self.stop_adhan()
        event.accept()

    # ── الأذان ──
    def play_adhan(self, key: str | None = None, test: bool = False) -> bool:
        path = self.adhan_file or str(DEFAULT_ADHAN)
        ok = self.player.play(path)
        if not ok and path != str(DEFAULT_ADHAN):                 # الملف اللي اختاره اتمسح؟ ← الأصلي
            ok = self.player.play(str(DEFAULT_ADHAN))
        name = NAMES.get(key, "")
        self.adhan_lbl.setText("تجربة صوت الأذان" if test else f"حان الآن موعد أذان {name}")
        self.adhan_box.setVisible(ok)
        if key and self.tray:
            self.tray.showMessage("مواعيد الصلاة", f"حان الآن موعد أذان {name}", QSystemTrayIcon.Information, 10000)
        return ok

    def stop_adhan(self):
        self.player.stop()
        self.adhan_box.hide()

    # ── المكان ──
    def _saved_location(self) -> Location:
        try:
            raw = self.settings.value("location")
            if raw:
                return Location.from_dict(json.loads(raw))
        except Exception:                                          # noqa: BLE001
            pass
        name, lat, lon = GOVERNORATES[0]
        return Location(name, lat, lon)

    def _remember(self, loc: Location):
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
        if entry and str(self.clock(entry).date()) in entry.get("days", {}):
            self.data, self.source = entry, "cache"
        self.render()

    def refresh(self, sync: bool = False):
        if self.loading:
            return
        self.loading = True
        self.refresh_btn.setEnabled(False)
        self.status.setText("بيحدّث المواعيد…")
        loc, today = self.location, self.clock(self.data).date()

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
        now = self.clock(self.data)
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
            if self.tray:
                self.tray.setToolTip(f"{NAMES[key]} {fmt_12h(f'{when.hour}:{when.minute:02d}')}")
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
        now = self.clock(self.data)
        if not self.adhan_box.isHidden() and not self.player.playing():   # (isVisible غلط والنافذة مستخبية)
            self.adhan_box.hide()                                  # الأذان خلص
        if self.data:
            due = due_prayer(self.data, now)
            if due and (str(now.date()), due[0]) not in self.announced:
                self.announced.add((str(now.date()), due[0]))
                if self.adhan_on:
                    self.play_adhan(due[0])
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
    """فحص الـ exe من غير نت ومن غير نافذة: SSL والمناطق الزمنية وملف الأذان والواجهة نفسها."""
    import ssl
    import tempfile
    from zoneinfo import ZoneInfo
    ssl.create_default_context()
    ZoneInfo("Africa/Cairo")
    if not DEFAULT_ADHAN.exists():
        return 2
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
        w = PrayerWindow(fetch=fetch, cache_file=Path(tmp) / "c.json", settings=settings, autostart=False, tray=False)
        w.refresh(sync=True)
        ok = w.source == "online" and w.rows["Fajr"][1].text() == "5:00 ص"
    return 0 if ok else 1


def main(argv=None) -> int:
    argv = sys.argv if argv is None else argv
    app = make_app(argv)
    if len(argv) > 1 and argv[1] == "--selftest":
        return selftest()
    if system.already_running():
        if "--tray" not in argv:
            QMessageBox.information(None, "مواعيد الصلاة", "البرنامج شغّال بالفعل — دوس على أيقونته جنب الساعة.")
        return 0
    app.setQuitOnLastWindowClosed(False)
    w = PrayerWindow()
    if "--tray" not in argv or not w.tray:
        w.show()
    return app.exec()
