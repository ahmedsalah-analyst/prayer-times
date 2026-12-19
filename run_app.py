"""تشغيل برنامج مواعيد الصلاة (ونقطة البداية لملف الـ exe)."""
import sys

from prayer_times.app import main

if __name__ == "__main__":
    sys.exit(main())
