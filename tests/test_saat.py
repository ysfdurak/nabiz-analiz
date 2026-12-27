"""Kurumun saat dilimi (ANALIZ_SAAT_DILIMI, 27 Aralık 2026): vardiya başı kurumun duvar saatidir."""
from datetime import datetime, timezone

import pytest

from analiz import veri
from analiz.config import yukle
from analiz.saat import dilim


def bas(gun, vardiya):
    k = veri.KullanimSaati([{"ekipman": "FL-01", "gun": gun, "vardiya": vardiya, "planli_dk": 480}])
    return datetime.fromtimestamp(k._e["FL-01"][0][0], timezone.utc).isoformat()


def test_varsayilan_turkiye():
    assert bas("2026-07-01", 1) == "2026-07-01T05:00:00+00:00"


def test_vardiya_basi_yaz_saatinde_kaymaz(monkeypatch):
    monkeypatch.setattr(veri, "SAAT", dilim("America/New_York"))
    assert bas("2027-01-04", 1) == "2027-01-04T13:00:00+00:00"
    assert bas("2027-07-05", 1) == "2027-07-05T12:00:00+00:00"


def test_taninmayan_ad_acik_hata():
    with pytest.raises(ValueError):
        dilim("Londra")
    h = yukle({"ARIZA_DEFTERI_URL": "http://a:1", "ANALIZ_SAAT_DILIMI": "Londra"}).hatalar
    assert any("ANALIZ_SAAT_DILIMI tanınmadı: Londra" in x for x in h)
