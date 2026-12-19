"""الحاجات الخاصة بويندوز: التشغيل مع الويندوز، وتشغيل صوت الأذان، ونسخة واحدة بس من البرنامج.

الصوت بيتشغّل بـ MCI (جزء من ويندوز نفسه) — بيشغّل MP3 و WAV من غير أي مكتبات زيادة.
"""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "PrayerTimes"
IS_WINDOWS = sys.platform == "win32"


# ── التشغيل مع الويندوز ──
def startup_command() -> str:
    """الأمر اللي ويندوز بيشغّله وهو بيفتح — البرنامج بيفتح جنب الساعة من غير نافذة."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe") if exe.with_name("pythonw.exe").exists() else exe
    script = Path(__file__).resolve().parent.parent / "run_app.py"
    return f'"{pythonw}" "{script}" --tray'


def startup_enabled() -> bool:
    if not IS_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            value, _ = winreg.QueryValueEx(k, APP_NAME)
            return bool(value)
    except OSError:
        return False


def set_startup(on: bool) -> bool:
    """True لو اتعمل. بيكتب في HKCU (المستخدم الحالي بس — مش محتاج صلاحيات مدير)."""
    if not IS_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, startup_command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


# ── صوت الأذان ──
class AdhanPlayer:
    ALIAS = "prayer_adhan"

    def __init__(self):
        self._open = False

    def _mci(self, command: str) -> str:
        if not IS_WINDOWS:
            return ""
        buf = ctypes.create_unicode_buffer(256)
        err = ctypes.windll.winmm.mciSendStringW(command, buf, 255, 0)
        if err:
            raise OSError(f"MCI error {err}: {command}")
        return buf.value

    def play(self, path) -> bool:
        """بيشغّل الملف من الأول. False لو الملف مش موجود أو مش بيشتغل."""
        self.stop()
        path = Path(path)
        if not IS_WINDOWS or not path.exists():
            return False
        kind = "waveaudio" if path.suffix.lower() == ".wav" else "mpegvideo"
        try:
            self._mci(f'open "{path}" type {kind} alias {self.ALIAS}')
            self._open = True
            self._mci(f"play {self.ALIAS}")
            return True
        except OSError:
            self.stop()
            return False

    def playing(self) -> bool:
        if not self._open:
            return False
        try:
            return self._mci(f"status {self.ALIAS} mode") == "playing"
        except OSError:
            return False

    def stop(self):
        if self._open:
            try:
                self._mci(f"close {self.ALIAS}")
            except OSError:
                pass
            self._open = False


# ── نسخة واحدة بس ──
_mutex = None


def already_running(name: str = "Local\\PrayerTimesApp") -> bool:
    """لو البرنامج مفتوح بالفعل (مثلاً فتح مع الويندوز وانت فتحته تاني) — عشان الأذان مايتكررش."""
    global _mutex
    if not IS_WINDOWS:
        return False
    kernel32 = ctypes.windll.kernel32
    _mutex = kernel32.CreateMutexW(None, False, name)
    return kernel32.GetLastError() == 183                  # ERROR_ALREADY_EXISTS
