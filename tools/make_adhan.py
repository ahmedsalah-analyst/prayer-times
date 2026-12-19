"""يحوّل تسجيل الأذان (OGG) لـ MP3 صغير — ويندوز بيشغّل MP3 من غير أي مكتبات زيادة.

    python tools/make_adhan.py Beautiful_adhan.ogg     →  assets/adhan.mp3

المصدر: https://commons.wikimedia.org/wiki/File:Beautiful_adhan.ogg — Adam-synagda، رخصة CC0 (ملكية عامة).
الأدوات دي للتطوير بس (soundfile و lameenc) ومش بتدخل في الـ exe.
"""
import sys
from pathlib import Path

import lameenc
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent


def main(src: str) -> int:
    audio, rate = sf.read(src, dtype="float32", always_2d=True)
    mono = audio.mean(axis=1)
    peak = float(np.abs(mono).max()) or 1.0
    pcm = (mono / peak * 0.95 * 32767).astype(np.int16)        # صوت مظبوط من غير ما يقطّع
    enc = lameenc.Encoder()
    enc.set_bit_rate(96)
    enc.set_in_sample_rate(rate)
    enc.set_channels(1)
    enc.set_quality(2)
    data = enc.encode(pcm.tobytes()) + enc.flush()
    out = ROOT / "assets" / "adhan.mp3"
    out.write_bytes(data)
    print(f"✓ {out}  {len(data) // 1024} KB  {len(mono) / rate:.0f} ث")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
