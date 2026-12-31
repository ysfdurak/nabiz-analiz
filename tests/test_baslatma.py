"""Başlatma: hızlı HTTP katmanı kurulu, istek başına erişim günlüğü yok (31 Aralık 2026).

Neden: Emanet'te uvicorn saf Python ayrıştırıcı (h11) ve asyncio ile çalışıyor, her isteğe bir günlük satırı yazıyordu; tek
süreç komşu yükünde kuyruğa çöktü (ortak gece yük testi, p95 1,4 sn). Yeni proje bu şablondan doğduğu için baştan doğru açılır.
"""
import sys

import pytest

from analiz import __main__ as baslat


def test_erisim_gunlugu_kapali(monkeypatch):
    alinan = {}
    monkeypatch.setattr(baslat.uvicorn, "run", lambda uyg, **k: alinan.update(k))
    monkeypatch.setattr(baslat, "yukle", _ayar)
    baslat.main()
    assert alinan.get("access_log") is False


def _ayar():
    from analiz.config import yukle
    return yukle({"ARIZA_DEFTERI_URL": "http://ariza-defteri:8080"})


@pytest.mark.skipif(sys.platform == "win32", reason="uvloop Windows'ta yok")
def test_hizli_katman_kurulu():
    import httptools  # noqa: F401
    import uvloop  # noqa: F401
