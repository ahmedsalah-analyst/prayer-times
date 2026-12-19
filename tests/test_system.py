"""ويندوز: أمر التشغيل مع الويندوز، ومشغّل الصوت (من غير ما يطلع صوت)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from prayer_times import system  # noqa: E402

ADHAN = ROOT / "assets" / "adhan.mp3"


def test_startup_command_opens_in_the_tray():
    cmd = system.startup_command()
    assert cmd.endswith("--tray") and "run_app.py" in cmd


def test_player_refuses_missing_file():
    p = system.AdhanPlayer()
    assert p.play(ROOT / "nothing.mp3") is False and not p.playing()


@pytest.mark.skipif(not system.IS_WINDOWS, reason="MCI في ويندوز بس")
def test_windows_can_decode_the_adhan_without_playing_it():
    p = system.AdhanPlayer()
    p._mci(f'open "{ADHAN}" type mpegvideo alias {p.ALIAS}')
    p._open = True
    try:
        p._mci(f"set {p.ALIAS} time format milliseconds")
        length = int(p._mci(f"status {p.ALIAS} length"))
        assert 150_000 < length < 160_000                         # الأذان دقيقتين ونص تقريباً
        assert not p.playing()
    finally:
        p.stop()
