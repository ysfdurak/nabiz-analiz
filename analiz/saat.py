"""Kurumun saat dilimi (ANALIZ_SAAT_DILIMI; boşsa Türkiye). Arıza Defteri ve Nabız ile aynı değer verilir: gün ve vardiya
sınırı üçünde de aynı saate göre kesilir. Vardiya saati duvar saatidir, yaz saatinde kaymaz."""
from __future__ import annotations

import os
from zoneinfo import ZoneInfo

VARSAYILAN = "Europe/Istanbul"


def dilim(ad: str | None = None) -> ZoneInfo:
    """Tanınmayan ad ValueError verir."""
    s = (ad or "").strip() or VARSAYILAN
    try:
        return ZoneInfo(s)
    except (KeyError, ValueError, OSError) as h:   # ZoneInfoNotFoundError bir KeyError'dır
        raise ValueError(f"ANALIZ_SAAT_DILIMI tanınmadı: {s}. Kıta/Şehir biçiminde yazın, ör. Europe/London.") from h


try:
    SAAT = dilim(os.environ.get("ANALIZ_SAAT_DILIMI"))
except ValueError:
    SAAT = dilim()   # sunucu bu durumda başlamaz: iletiyi config.yukle öteki hatalarla birlikte verir
