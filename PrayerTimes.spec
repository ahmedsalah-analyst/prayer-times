# بناء ملف exe واحد:   .venv\Scripts\pyinstaller PrayerTimes.spec --noconfirm
# الناتج: dist\PrayerTimes.exe — اتأكد منه بـ:  dist\PrayerTimes.exe --selftest  (0 = تمام)
# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files

a = Analysis(
    ["run_app.py"],
    pathex=["."],
    datas=[("assets/icon.png", "assets"), ("assets/adhan.mp3", "assets")]
          + collect_data_files("tzdata"),                                     # المناطق الزمنية (zoneinfo على ويندوز)
    hiddenimports=["tzdata"],
    excludes=["tkinter", "matplotlib", "PIL", "pytest", "IPython", "numpy", "pandas", "sqlite3",
              "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtSvg",
              "PySide6.QtOpenGL", "PySide6.QtDBus"],
    noarchive=False,
)

# اللي البرنامج مش محتاجه: OpenGL الاحتياطي وإضافات الصور والشبكة في Qt (الـ SSL بتاع بايثون فاضل — النت HTTPS)
DROP = ("opengl32sw", "qdirect2d", "qtiff", "qjpeg", "qwebp", "qgif", "qicns", "qwbmp", "qpdf", "qsvg", "qtga",
        "qnetworklistmanager", "qcertonlybackend", "qschannelbackend", "qopensslbackend", "Qt6Network", "Qt6Svg",
        "Qt6Pdf", "sqlite3", "_sqlite3")
keep = lambda entry: not any(d.lower() in entry[0].lower().replace("\\", "/").split("/")[-1] for d in DROP)
a.binaries = [b for b in a.binaries if keep(b)]
a.datas = [d for d in a.datas if not d[0].replace("\\", "/").startswith("PySide6/translations")]

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="PrayerTimes",
    icon="assets/icon.ico",
    console=False,
    upx=False,
)
