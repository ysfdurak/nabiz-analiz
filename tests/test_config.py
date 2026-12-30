"""Ayar denetimi (30 Aralık 2026): yanlış ayar sessizce başka değere dönmez, sunucu nedenini söyleyip başlamaz."""
import pytest

from analiz.config import yukle

A = {"ARIZA_DEFTERI_URL": "http://ariza-defteri:8080"}


@pytest.mark.parametrize("url", ["", "https://", "http://", "http:abc", "http://:80", "http://a:99999", "http://[bozuk", "ftp://a"])
def test_eksik_adres_reddedilir(url):
    assert any("ARIZA_DEFTERI_URL" in h for h in yukle({"ARIZA_DEFTERI_URL": url}).hatalar)


@pytest.mark.parametrize("url", ["http://ariza-defteri:8080", "https://ariza.ornek.com", "http://127.0.0.1:8080/", "http://[::1]:8080"])
def test_gecerli_adres(url):
    assert yukle({"ARIZA_DEFTERI_URL": url}).hatalar == []


@pytest.mark.parametrize("ad,deger", [("PLANSIZ_CARPAN", d) for d in ("nan", "inf", "-inf", "1e400", "abc", "0", "50")]
                         + [("ANALIZ_GUN", d) for d in ("abc", "30", "5000", "365.5")] + [("DAKIKALIK_ISTEK", d) for d in ("0", "x")])
def test_gecersiz_sayi_acik_hata(ad, deger):
    h = yukle({**A, ad: deger}).hatalar
    assert len(h) == 1 and ad in h[0] and deger in h[0]


def test_gecerli_ve_bos_sayi():
    assert yukle({**A, "PLANSIZ_CARPAN": "2,5"}).plansiz_carpan == 2.5
    a = yukle({**A, "PLANSIZ_CARPAN": "", "ANALIZ_GUN": " ", "DAKIKALIK_ISTEK": ""})
    assert (a.hatalar, a.plansiz_carpan, a.gun, a.dakikalik_istek) == ([], 2.0, 1095, 60)


def test_istek_siniri_tavanda_kalir():
    a = yukle({**A, "DAKIKALIK_ISTEK": "100000"})
    assert (a.hatalar, a.dakikalik_istek) == ([], 1000)
