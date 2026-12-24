"""Kuruma hazırlık (F paketi, 24 Aralık 2026): NBA-02 az kayıtlı kurumun verisine "sentetik" denmez; AD-08 vardiya saatleri takvimden."""
from datetime import datetime, timedelta, timezone

import pytest

from analiz.servis import Analizci
from analiz.veri import KullanimSaati, vardiya_saatleri

TR = timezone(timedelta(hours=3))
ANA = {"ekipmanlar": [{"kod": "FL-01", "tip": "forklift"}], "arizaTurleri": [{"kod": "FL-FREN", "ad": "Fren", "kayip": "ariza"}],
       "tipler": {"forklift": {"ad": "Forklift", "bakimGun": 30}}}


def kayit(tur, kayip, bas, kaynak="gercek"):
    return {"id": bas, "kaynak": kaynak, "durum": "kapali", "ekipman": {"kod": "FL-01", "tip": "forklift"}, "tur": {"kod": tur}, "kayip": {"kod": kayip},
            "baslangic": f"{bas}T10:00:00+03:00", "bitis": f"{bas}T11:00:00+03:00", "sure_dk": 60}


class Kaynak:
    def __init__(self, kayitlar):
        self._k = kayitlar

    def ana_veriler(self):
        return ANA

    def kayitlar(self, gun, ekipmanlar):
        return self._k


def notu(kayitlar):
    an = datetime(2026, 12, 24, 12, tzinfo=TR).timestamp()
    return Analizci(Kaynak(kayitlar), saat=lambda: an).rapor()["veriKaynagi"]


def test_az_gercek_kayitta_sentetik_denmez_sayilar_yazilir():
    v = notu([kayit("FL-FREN", "ariza", "2026-12-20"), kayit("FL-FREN", "ariza", "2026-12-22")])
    assert "sentetik" not in v["not"].lower()
    assert "0 planlı bakım, 2 arıza" in v["not"]
    assert not v["kalibre"]


def test_hic_kayit_yoksa_ne_yapilacagi_yazilir():
    assert "Henüz kayıt yok" in notu([])["not"]


def test_demo_verisi_yine_sentetik():
    assert "sentetik" in notu([kayit("FL-FREN", "ariza", "2026-12-20", "sentetik")])["not"]


def test_vardiya_saatleri_takvimden():
    v = vardiya_saatleri({"vardiyalar": [{"no": 1, "basSaat": 7, "bitSaat": 19}, {"no": 2, "basSaat": -5, "bitSaat": 7}]})
    ks = KullanimSaati([{"gun": "2026-01-02", "vardiya": 2, "ekipman": "E", "planli_dk": 720}, {"gun": "2026-01-02", "vardiya": 1, "ekipman": "E", "planli_dk": 720}], v)
    an = lambda g, s: datetime(2026, 1, g, s, tzinfo=TR).timestamp()  # noqa: E731
    assert ks("E", an(1, 21)) == pytest.approx(2.0)   # gece vardiyası önceki gün 19:00'da başlar
    assert ks("E", an(2, 17)) == pytest.approx(22.0)  # 12 saatlik vardiyanın 10. saati: 480 dk'da kesilmez
    assert vardiya_saatleri({}) == {1: (8.0, 16.0), 2: (16.0, 24.0), 3: (0.0, 8.0)}


def test_yeterli_ariza_yokken_bakim_araligi_onerilmez():
    an = datetime(2026, 12, 24, 12, tzinfo=TR).timestamp()
    k = [kayit("FL-PLN", "planli", "2026-12-01"), kayit("FL-FREN", "ariza", "2026-12-12")]
    r = Analizci(Kaynak(k), saat=lambda: an).rapor()
    assert r["tipler"] == []
    assert [x["tip"] for x in r["yetersizTipler"]] == ["forklift"]
