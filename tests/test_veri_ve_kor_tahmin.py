"""Döngü kurma ve "kör tahmin": analiz, Arıza Defteri üreticisinin gizli β değerlerini veriden bulabiliyor mu?"""
import pytest

from analiz.servis import Analizci
from analiz.veri import donguler, ortalama_sureler

GUN = 86400


def kayit(e, tip, kayip, tur, gun, saat=10, sure=30):
    from datetime import datetime, timedelta, timezone
    an = datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=3))) + timedelta(days=gun, hours=saat)
    return {"ekipman": {"kod": e, "tip": tip}, "kayip": {"kod": kayip}, "tur": {"kod": tur}, "baslangic": an.isoformat(), "sure_dk": sure}


def test_donguler_bakimla_baslar_arizasiz_dongu_sayilir_ilk_bakimdan_oncesi_atilir():
    k = [
        kayit("FL-01", "forklift", "ariza", "FL-HID", 2),        # ilk bakımdan önce: atılır
        kayit("FL-01", "forklift", "planli", "FL-PLN", 5, 9),
        kayit("FL-01", "forklift", "ariza", "FL-HID", 15, 9),    # 10. gün
        kayit("FL-01", "forklift", "planli", "FL-PLN", 35, 9),   # 30 günlük döngü
        kayit("FL-01", "forklift", "planli", "FL-PLN", 65, 9),   # arızasız döngü
    ]
    from analiz.veri import zaman
    son = zaman(k[-1]["baslangic"]) + 10 * GUN
    d = donguler(k, {"FL-01": "forklift"}, son)
    assert d[("forklift", "FL-HID")] == [(30.0, [10.0]), (30.0, []), (10.0, [])]
    tur, bakim = ortalama_sureler(k)
    assert tur == {"FL-HID": 30.0} and bakim == {"forklift": 30.0}


# Gerçek sıklıkta (surum 6) 3 yılda yeterli arızası olan aşınan türler (her biri 30-50 arıza).
GERCEK = {"FL-HID": 1.6, "FL-LAS": 1.8, "SR-TRY": 2.0}


def test_kor_tahmin(ornek, sahte_kaynak):
    a = Analizci(sahte_kaynak(ornek), saat=lambda: ornek["analizAni"])
    r = {t["tur"]: t for t in a.rapor()["turler"]}
    # 30-50 arızası olan aşınan türde sınıf doğru ve nokta tahmini ±%35. Doküman: "Kör deneme".
    for tur, beta in GERCEK.items():
        assert r[tur]["sinif"] == "asinma", tur
        assert abs(r[tur]["beta"] - beta) / beta <= 0.35, f"{tur}: {r[tur]['beta']} [{r[tur]['beta_alt']}, {r[tur]['beta_ust']}] gerçek {beta}"
    # RT-MAS: 3 yılda 13 arıza. Sınıf doğru ama β abartılı (5,2 / gerçek 2,5): az veriyle nokta tahmine güvenilmez.
    assert r["RT-MAS"]["sinif"] == "asinma"
    # KV-MTR (motor/redüktör) gerçekte birkaç yılda bir arızalanır: 3 yılda 3 arıza, yargı yok. Doğru cevap "veri yetersiz".
    assert r["KV-MTR"]["sinif"] == "yetersiz"
    assert r["ST-AYR"]["sinif"] == "erken"
    for tur in ("FL-AKU", "KV-SIK", "FL-SNS", "ST-FLM", "SR-SIK", "SR-OKU", "SR-ACL"):
        assert r[tur]["sinif"] == "rastgele", tur
    # Bilinen yanılgılar (doküman): FL-FRN ve RT-HID aşınıyor ama "rastgele" çıkıyor (RT-HID'de RT-03'ün cuma arızaları
    # zamandan bağımsız ve kayıtların çoğu). KV-BNT rastgele ama "erken" çıkıyor: 22 tür sınanınca beklenen yanlış
    # pozitif. SR-ACL'nin "erken" çıkması hataydı: bakım sürerken bulunan arıza (test_bakimda_bulunan.py). Testler bunları sabitlemez; veri değişince değişebilirler.


def test_bakim_araligi_onerileri(ornek, sahte_kaynak):
    r = {t["tip"]: t for t in Analizci(sahte_kaynak(ornek), saat=lambda: ornek["analizAni"]).rapor()["tipler"]}
    # Gerçek sıklıkta arıza seyrek, planlı bakımın maliyeti ağır basar: öneriler mevcut aralığın çevresinde ya da üstünde.
    assert {"FL-HID", "FL-LAS"} <= set(r["forklift"]["asinanTurler"])
    assert "RT-MAS" in r["reach_truck"]["asinanTurler"] and 20 < r["reach_truck"]["onerilen_gun"] < 60
    assert "SR-TRY" in r["sorter"]["asinanTurler"] and r["sorter"]["onerilen_gun"] < 30
    # Konveyör ve streçte aşınma görünmüyor (motor arızası birkaç yılda bir): öneri sınıra dayanır, "uzatılabilir" gösterilir.
    for tip in ("konveyor", "strec"):
        assert r[tip]["asinanTurler"] == [] and r[tip]["sinirda"], tip
    for t in r.values():
        assert t["maliyet_onerilen"] <= t["maliyet_mevcut"] + 1e-6


def test_sayac_karsilastirmasi(ornek, sahte_kaynak):
    """V3: takvim ve sayaç politikası. Bu depoda günlük kullanım ±%20 oynar; sayaca geçmenin kazancı küçük olmalı,
    asıl karar aralığın kendisi. Döngü başına çalışma saati yıl içinde oynar (yoğun sezon)."""
    r = Analizci(sahte_kaynak(ornek), saat=lambda: ornek["analizAni"]).rapor()
    fl = next(t for t in r["tipler"] if t["tip"] == "forklift")
    s = fl["sayac"]
    assert s is not None
    assert 12 < s["gunluk_saat"] < 17
    assert s["donem_saat_ust"] > s["donem_saat_alt"] * 1.15, "takvim döngüsünde çalışma saati sezona göre oynamalı"
    assert abs(s["kazanc"]) < 0.05, f"sayaç kazancı {s['kazanc']}"
    assert s["onerilen_saat"] == pytest.approx(fl["onerilen_gun"] * s["gunluk_saat"], rel=0.35)


def test_kullanim_saati():
    from analiz.veri import KullanimSaati
    from datetime import datetime, timedelta, timezone
    ks = KullanimSaati([{"gun": "2026-01-01", "vardiya": 1, "ekipman": "E", "planli_dk": 240},
                        {"gun": "2026-01-01", "vardiya": 2, "ekipman": "E", "planli_dk": 480}])
    t = lambda saat: datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=3))).timestamp() + saat * 3600  # noqa: E731
    assert ks("E", t(8)) == 0
    assert ks("E", t(10)) == pytest.approx(2.0)     # 1. vardiyada 2 saat
    assert ks("E", t(15)) == pytest.approx(4.0)     # 240 dk kullanıldı, vardiya bitmeden de 4 saatte kalır
    assert ks("E", t(20)) == pytest.approx(8.0)     # 4 + 2. vardiyanın 4 saati


def test_veri_kaynagi_ve_kalibrasyon_uyarisi(ornek, sahte_kaynak):
    """GH-015: sentetik veriden çıkan sonuç "kalibre edilmedi" diye işaretlenir; gerçek kayıt çoğunluktaysa kalkar."""
    from analiz.servis import Analizci
    a = Analizci(sahte_kaynak(ornek))
    r = a.rapor()
    vk = r["veriKaynagi"]
    assert vk["sentetik"] + vk["gercek"] == r["kayit"]
    assert vk["kalibre"] is False
    assert "sentetik" in vk["not"] and "gerçek" in vk["not"]
    assert a.ozet()["veriKaynagi"] == vk, "özet de aynı uyarıyı taşır"
    gercek = {**ornek, "kayitlar": [{**k, "kaynak": "gercek"} for k in ornek["kayitlar"]]}
    assert Analizci(sahte_kaynak(gercek)).rapor()["veriKaynagi"]["kalibre"] is True


def test_ayni_arizanin_ikinci_acik_kaydi_ve_iptal_tek_sayilir(sahte_kaynak):
    """Arıza Defteri 0.5.0 (18 Aralık 2026): aynı ekipmanda aynı türden üst üste açılan ikinci kayıt kabul edilir ama
    göstergelerde tek arıza sayılır (analiz.js cakisanlariBirlestir); iptal edilen kayıt hiç sayılmaz. Analiz de öyle saymalı,
    yoksa arıza sayısı ve β Arıza Defteri'nden farklı çıkar."""
    from analiz.veri import cakisanlari_birlestir, zaman
    ilk, ikinci = kayit("FL-01", "forklift", "ariza", "FL-HID", 15, 9, sure=30), kayit("FL-01", "forklift", "ariza", "FL-HID", 15, 9, sure=50)
    ikinci["baslangic"] = ikinci["baslangic"].replace("T09:00", "T09:10")   # ilki sürerken ikinci bildirim
    iptal = {**kayit("FL-01", "forklift", "ariza", "FL-HID", 25, 9), "durum": "iptal"}
    k = [
        kayit("FL-01", "forklift", "planli", "FL-PLN", 5, 9),
        ilk, ikinci, iptal,
        kayit("FL-01", "forklift", "ariza", "FL-HID", 20, 9),   # ayrı arıza (öncekiler kapandıktan sonra)
        kayit("FL-01", "forklift", "planli", "FL-PLN", 35, 9),
    ]
    son = zaman(k[-1]["baslangic"]) + 10 * GUN
    tek = cakisanlari_birlestir(k)
    d = donguler(tek, {"FL-01": "forklift"}, son)
    assert d[("forklift", "FL-HID")][0] == (30.0, [10.0, 15.0]), d
    tur, _ = ortalama_sureler(tek)
    assert tur == {"FL-HID": 45.0}   # birleşen arıza 09:00–10:00 (60 dk) ve 30 dk'lık ayrı arıza
    # Servis de birleştirir: rapor, Arıza Defteri'nin saydığı arızayı sayar
    ana = {"ekipmanlar": [{"kod": "FL-01", "tip": "forklift"}], "arizaTurleri": [{"kod": "FL-HID", "ad": "Hidrolik", "kayip": "ariza"}], "tipler": {"forklift": {"ad": "Forklift", "bakimGun": 30}}}
    a = Analizci(sahte_kaynak({"anaVeriler": ana, "kayitlar": k}), saat=lambda: son)
    r = a.rapor()
    assert {t["tur"]: t["n"] for t in r["turler"]}["FL-HID"] == 2
    assert r["kayit"] == 4 and r["birlesenKayit"] == 1 and r["iptalKayit"] == 1


def test_kesilen_liste_pencerelerle_okunur_sigmazsa_hata():
    """Arıza Defteri /v1/arizalar 2000 kayıtta keser (yeniden eskiye) ve devamiVar der. Kesilen liste eski döngüleri
    arızasız gösterirdi: istemci pencerelerle tamamını okur, okuyamazsa hata verir (sessiz eksik analiz yok)."""
    from datetime import date
    import httpx
    from analiz.istemci import AnaKaynak, DisServisHatasi

    def sunucu(cok):
        istekler = []
        def isle(r):
            q = dict(r.url.params); istekler.append(q)
            if "gun" in q:   # ilk istek: toplam 2500, liste kesildi
                return httpx.Response(200, json={"toplam": 2500, "limit": 2000, "devamiVar": True, "kayitlar": [{"id": f"Y{i}"} for i in range(2000)]})
            n = 2500 if cok else 10
            return httpx.Response(200, json={"toplam": n, "limit": 2000, "devamiVar": n > 2000, "kayitlar": [{"id": f'{q["bas"]}-{i}'} for i in range(min(n, 2000))]})
        return AnaKaynak("http://x", istemci=httpx.Client(transport=httpx.MockTransport(isle))), istekler

    k, ist = sunucu(cok=False)
    r = k.kayitlar(365, ["SR-01"], bugun=date(2026, 12, 18))
    pencereler = [(q["bas"], q["bit"]) for q in ist if "bas" in q]
    assert pencereler[0][0] == "2025-12-19" and pencereler[-1][1] == "2026-12-18" and len(pencereler) == 5
    assert len(r) == 50 and not any(x["id"].startswith("Y") for x in r)
    k, _ = sunucu(cok=True)
    with pytest.raises(DisServisHatasi, match="eksik veriyle"):
        k.kayitlar(365, ["SR-01"], bugun=date(2026, 12, 18))


def test_pasif_ekipmanin_hurdada_gecen_suresi_arizasiz_sayilmaz():
    """23 Aralık 2026: hurdaya ayrılan forkliftin son döngüsü bugüne kadar uzuyor, β düşüp bakım aralığı uzuyordu."""
    from analiz.veri import izlem_bitisi, zaman
    k = [
        kayit("FL-01", "forklift", "planli", "FL-PLN", 5, 9), kayit("FL-01", "forklift", "ariza", "FL-HID", 15, 9),
        kayit("FL-02", "forklift", "planli", "FL-PLN", 5, 9), kayit("FL-02", "forklift", "ariza", "FL-HID", 25, 9),
    ]
    simdi = zaman(k[0]["baslangic"]) + 365 * GUN
    tip = {"FL-01": "forklift", "FL-02": "forklift"}
    ekipman = [{"kod": "FL-01", "tip": "forklift"}, {"kod": "FL-02", "tip": "forklift", "pasif": True}]
    d = donguler(k, tip, simdi, bitis=izlem_bitisi(k, ekipman))
    assert d[("forklift", "FL-HID")] == [(365.0, [10.0]), (20.0, [20.0])]
    # Pasife alındığı gün biliniyorsa son kayıt değil o gün esas alınır
    ekipman[1]["pasifTarih"] = kayit("FL-02", "forklift", "ariza", "x", 40, 9)["baslangic"]
    assert donguler(k, tip, simdi, bitis=izlem_bitisi(k, ekipman))[("forklift", "FL-HID")][1] == (35.0, [20.0])
