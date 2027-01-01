"""1 Ocak 2027: bakım sürerken bulunan arıza "bakımdan hemen sonra" sayılıyor, aşınma gizleniyordu. Bakımların %5'inde böyle bir
kayıt varken β 1,9'dan 0,85'e, sınıf "rastgele"ye düşüyor, öneri 48 günden 180 güne (sınır) çıkıyordu."""
import random
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from analiz.guvenilirlik import guc_yasasi_benzet
from analiz.servis import Analizci
from analiz.veri import dongu_disi, donguler, zaman

TR = timezone(timedelta(hours=3))
SAAT = 3600.0
GUN = 86400.0
BAS = datetime(2024, 1, 1, 8, tzinfo=TR).timestamp()
TIPLER = {"FL-01": "forklift"}
HID = ("forklift", "FL-HID")


def kayit(ekipman, an, dk, planli=False):
    iso = lambda t: datetime.fromtimestamp(t, TR).isoformat()  # noqa: E731
    return {"id": f"{ekipman}-{an}-{planli}", "kaynak": "gercek", "durum": "acik" if dk is None else "kapali", "ekipman": {"kod": ekipman, "tip": "forklift"},
            "kayip": {"kod": "planli" if planli else "ariza"}, "tur": {"kod": "FL-PLN" if planli else "FL-HID"},
            "baslangic": iso(an), "bitis": None if dk is None else iso(an + dk * 60), "sure_dk": dk}


def bakim(gun, dk=120, e="FL-01"):
    return kayit(e, BAS + gun * GUN, dk, True)


def ariza(gun, saat=0.0, dk=30, e="FL-01"):
    return kayit(e, BAS + gun * GUN + saat * SAAT, dk)


def dongu(k, son=90):
    return donguler(k, TIPLER, BAS + son * GUN)[HID]


def test_bakim_surerken_bulunan_ariza_biten_dongunun_sonundadir():
    b = [bakim(0), bakim(30), bakim(60)]
    assert dongu(b + [ariza(30, 1)]) == [(30.0, [30.0]), (30.0, []), (30.0, [])]
    assert dongu(b + [ariza(30, 2)]) == [(30.0, [30.0]), (30.0, []), (30.0, [])]            # bitiş anı: bakıma dahil
    [d1, d2, _] = dongu(b + [ariza(30, 2.5)])                                               # bakım bitti: yeni döngü
    assert d1 == (30.0, []) and d2[1] == [pytest.approx(2.5 / 24)]
    assert dongu(b + [ariza(29, 23)])[0][1] == [pytest.approx(29 + 23 / 24)]                # bakımdan önce: değişmedi


def test_gec_kapatilan_ya_da_acik_kalan_bakim_sonraki_arizalari_cekmez():
    b = [bakim(0), bakim(30), bakim(60)]
    # Olağan bakım 2 saat. 7 gün sonra kapatılan kayıt 2 saat sayılır: 5. günün arızası yeni döngüdedir
    for son in (bakim(90, 7 * 1440), bakim(90, None)):
        d = dongu(b + [son, ariza(90, 1), ariza(95)], 120)
        assert d[2] == (30.0, [30.0]) and d[3] == (30.0, [5.0])
    assert dongu(b + [bakim(90, 960), ariza(90, 15)], 120)[2] == (30.0, [30.0])     # gerçek uzun bakım (16 saat): yazdığı gibi
    assert dongu(b + [bakim(90, 1500), ariza(90, 15)], 120)[2] == (30.0, [])        # 1 günü ve olağanın 4 katını aşan: olağan süre
    # Olağan süre bilinmiyor (hepsinin bitişi boş ya da hepsi günlerce sonra kapatılmış): arıza bakımın başlangıcına göre ayrılır
    for dk in (None, 5 * 1440):
        assert dongu([bakim(0, dk), bakim(30, dk), ariza(30, 5), ariza(29)], 60) == [(30.0, [29.0]), (30.0, [pytest.approx(5 / 24)])]


@pytest.mark.parametrize("ikinci", [bakim(30, 60), bakim(30 + 1 / 48), bakim(30 + 2 / 24), bakim(30 + 3 / 24)])
def test_ayni_bakimin_ikinci_kaydi_ayri_dongu_degildir(ikinci):
    """Üst üste, 30 dk arayla, bitişik ya da bir saat arayla girilen ikinci kayıt: tek bakım; ikisinin içindeki arıza biten döngüde."""
    k = [bakim(0), bakim(30), ikinci, bakim(60)]
    son = max(zaman(x["bitis"]) for x in k[1:3])
    a = kayit("FL-01", son - 60, 30)
    assert dongu(k + [a]) == [(30.0, [30.0]), (30.0, []), (30.0, [])]


def test_ilk_bakim_surerken_bulunan_ariza_dongu_disidir_ve_hicbir_ariza_kaybolmaz():
    k = [bakim(0), ariza(0, 1), ariza(0, 3)]
    assert dongu_disi(k, TIPLER, BAS + 10 * GUN) == {HID: 1}
    assert [len(ts) for _, ts in dongu(k, 10)] == [1]
    r = random.Random(4)
    for _ in range(200):
        k = [bakim(r.randrange(0, 80) + r.random(), r.choice([None, 0, 60, 240, 3000])) for _ in range(r.randrange(0, 6))] + [ariza(r.random() * 89) for _ in range(12)]
        k += [ariza(0, (zaman(b["baslangic"]) - BAS) / SAAT + 0.5) for b in k if b["kayip"]["kod"] == "planli"]
        k = [x for x in k if zaman(x["baslangic"]) <= BAS + 90 * GUN]
        sayilan = sum(len(ts) for _, ts in donguler(k, TIPLER, BAS + 90 * GUN).get(HID, []))
        assert sayilan + dongu_disi(k, TIPLER, BAS + 90 * GUN).get(HID, 0) == sum(1 for x in k if x["kayip"]["kod"] == "ariza")


class Kaynak:
    def __init__(self, kayitlar, ekipman):
        self.k, self.e = kayitlar, ekipman

    def ana_veriler(self):
        return {"ekipmanlar": [{"kod": e, "tip": "forklift"} for e in self.e], "arizaTurleri": [{"kod": "FL-HID", "ad": "Hidrolik", "tip": "forklift", "kayip": "ariza"}],
                "tipler": {"forklift": {"ad": "Forklift", "bakimGun": 30}}}

    def kayitlar(self, gun, ekipmanlar):
        return self.k

    def uretim(self, gun, ekipmanlar):  # her vardiya 6 saat kullanım: sayaç (çalışma saati) ekseni de kurulsun
        return [{"ekipman": e, "gun": (datetime.fromtimestamp(BAS, TR) + timedelta(days=g)).date().isoformat(), "vardiya": v, "planli_dk": 360} for e in self.e for g in range(720) for v in (1, 2, 3)]


def rapor(oran, tohum, beta=2.0, eta=45.0, gec=0.0, cift=0.0):
    """8 forklift, 24'er 30 günlük döngü; gerçek β = 2. Bakımların `oran` kadarında, bakım sürerken bulunan bir arıza da var."""
    rng = np.random.default_rng(tohum)
    ekipman, k = [f"FL-{i:02}" for i in range(1, 9)], []
    for e in ekipman:
        for c in range(24):
            k.append(bakim(c * 30, 120 if rng.random() >= gec else round(rng.uniform(3, 10) * 1440), e))
            if ikinci := rng.random() < cift:
                k.append(bakim(c * 30 + 1 / 48, 120, e))
            k += [ariza(c * 30 + t, 0, 60, e) for t in guc_yasasi_benzet(beta, eta, [30.0], rng)[0][1]]
            if rng.random() < oran:
                k.append(ariza(c * 30, rng.uniform(35 if ikinci else 5, 115) / 60, 45, e))
    r = Analizci(Kaynak(k, ekipman), saat=lambda: BAS + 720 * GUN).rapor()
    return r["turler"][0], r["tipler"][0]


@pytest.mark.parametrize("tohum", [7, 11])
def test_bakimda_bulunan_arizalar_asinmayi_gizlemez(tohum):
    _, temiz = rapor(0, tohum)
    tur, tip = rapor(0.05, tohum)
    assert tur["sinif"] == "asinma" and 1.6 <= tur["beta"] <= 2.6, tur      # gerçek 2,0
    assert tip["asinanTurler"] == ["FL-HID"] and not tip["sinirda"]
    assert tip["onerilen_gun"] == pytest.approx(temiz["onerilen_gun"], rel=0.25)
    # Daha çok bakımda bulunursa döngü sonunda arıza gerçekten çoğalmıştır: öneri kısalabilir, uzamaz
    tur, tip = rapor(0.10, tohum)
    assert tur["sinif"] == "asinma" and tip["onerilen_gun"] <= temiz["onerilen_gun"]


def test_gec_kapatilan_bakim_rastgele_arizayi_asinma_gostermez():
    """Gerçek β = 1, kayıtların %30'u 3-10 gün geç kapatılmış: 12 denemenin çoğunda aşınma çıkıyordu."""
    sinif = [rapor(0, t, beta=1.0, gec=0.3)[0]["sinif"] for t in range(12)]
    assert sinif.count("asinma") <= 2, sinif


def test_cift_girilen_bakim_asinmayi_gizlemez():
    """Gerçek β = 3,5, bakımların yarısı iki kayıt, %5'inde bakımda bulunan arıza: β 1,5'e düşüyordu."""
    beta = [rapor(0.05, t, beta=3.5, cift=0.5)[0]["beta"] for t in range(6)]
    assert min(beta) > 2.8, beta


def test_cogu_kisa_olan_bakimlarin_arasindaki_uzun_bakim_gec_kapatilmis_sayilmaz():
    """Bakımların dörtte biri 8 saat, ötekiler 30 dk; %10'unda bakımda bulunan arıza. Uzun bakımlar 30 dakikaya kısaltılınca
    içlerindeki arıza yeniden "erken" sayılıyor, öneri 36 günden 71 güne çıkıyordu."""
    for tohum in range(4):
        rng = np.random.default_rng([tohum, 5])
        ekipman, k = [f"FL-{i:02}" for i in range(1, 9)], []
        for e in ekipman:
            for c in range(24):
                dk = 480 if rng.random() < 0.25 else 30
                k.append(bakim(c * 30, dk, e))
                k += [ariza(c * 30 + t, 0, 60, e) for t in guc_yasasi_benzet(2.0, 60.0, [30.0], rng)[0][1] if t * 1440 > dk]
                if rng.random() < 0.10:
                    k.append(ariza(c * 30, rng.uniform(0.05, 0.95) * dk / 60, 45, e))
        r = Analizci(Kaynak(k, ekipman), saat=lambda: BAS + 720 * GUN).rapor()
        assert r["turler"][0]["sinif"] == "asinma" and r["turler"][0]["beta"] > 1.6, r["turler"][0]
