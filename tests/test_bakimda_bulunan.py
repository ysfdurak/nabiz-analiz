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


def test_suresi_ve_bitisi_olmayan_ya_da_cakisan_bakim():
    # Kapatılması unutulan bakım en çok 1 gün sayılır; sonraki haftaların arızası yeni döngüdedir
    acik = [bakim(0), bakim(30, None)]
    assert dongu(acik + [ariza(30, 5), ariza(40)], 60) == [(30.0, [30.0]), (30.0, [10.0])]
    # Aynı bakım iki kez girilmiş ya da iki bakım çakışıyor: arıza kaybolmaz, yeni döngünün başına da yazılmaz
    iki = dongu([bakim(0), bakim(30, 60), bakim(30, 120), ariza(30, 1.5)], 60)
    assert iki == [(30.0, [30.0]), (30.0, [])]
    for T, ts in dongu([bakim(0), kayit("FL-01", BAS + 30 * GUN, 120, True), kayit("FL-01", BAS + 30 * GUN + SAAT, 120, True), ariza(30, 1.5)], 60):
        assert all(t == T for t in ts)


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


def rapor(oran, tohum, beta=2.0, eta=45.0):
    """8 forklift, 24'er 30 günlük döngü; gerçek β = 2. Bakımların `oran` kadarında, bakım sürerken bulunan bir arıza da var."""
    rng = np.random.default_rng(tohum)
    ekipman, k = [f"FL-{i:02}" for i in range(1, 9)], []
    for e in ekipman:
        for c in range(24):
            k.append(bakim(c * 30, 120, e))
            k += [ariza(c * 30 + t, 0, 60, e) for t in guc_yasasi_benzet(beta, eta, [30.0], rng)[0][1]]
            if rng.random() < oran:
                k.append(ariza(c * 30, rng.uniform(5, 115) / 60, 45, e))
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
