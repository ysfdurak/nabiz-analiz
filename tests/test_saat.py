"""Kurumun saat dilimi (ANALIZ_SAAT_DILIMI, 27 Aralık 2026): vardiya başı kurumun duvar saatidir."""
from datetime import datetime, timezone

import pytest

from analiz import veri
from analiz.config import yukle
from analiz.saat import dilim


def bas(gun, vardiya, vardiyalar=None):
    k = veri.KullanimSaati([{"ekipman": "FL-01", "gun": gun, "vardiya": vardiya, "planli_dk": 480}], vardiyalar)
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


def test_gece_yarisindan_once_baslayan_vardiya_yaz_saati_gecisinde(monkeypatch):
    """Berlin 28-29 Mart ve 24-25 Ekim 2026: gece vardiyası önceki günün 23:00'ünde, gündüz 07:00'de başlar."""
    monkeypatch.setattr(veri, "SAAT", dilim("Europe/Berlin"))
    v = {1: (7.0, 15.0), 2: (15.0, 23.0), 3: (-1.0, 7.0)}
    assert bas("2026-03-29", 3, v) == "2026-03-28T22:00:00+00:00"
    assert bas("2026-03-29", 1, v) == "2026-03-29T05:00:00+00:00"
    assert bas("2026-10-25", 3, v) == "2026-10-24T21:00:00+00:00"
    assert bas("2026-10-25", 1, v) == "2026-10-25T06:00:00+00:00"


@pytest.mark.parametrize("ad", [None, "", "  "])
def test_bos_ayar_turkiye(ad):
    assert dilim(ad).key == "Europe/Istanbul"
    assert not any("SAAT" in h for h in yukle({"ARIZA_DEFTERI_URL": "http://a:1", **({} if ad is None else {"ANALIZ_SAAT_DILIMI": ad})}).hatalar)
