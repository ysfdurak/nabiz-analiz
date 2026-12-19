"""19 Aralık 2026 kararı (tur 2 sorusu, A): analiz ilk bakımdan önceki arızaları yöntem gereği saymaz; yanıta donguDisi
alanı eklenir, Nabız "47 arıza (2'si ilk bakımdan önce, hesaba girmedi)" yazar. Sayı doğru kalır, fark yazılır."""
from analiz.servis import Analizci
from analiz.veri import dongu_disi, zaman

from test_veri_ve_kor_tahmin import GUN, kayit

ANA = {"ekipmanlar": [{"kod": "FL-01", "tip": "forklift"}, {"kod": "FL-02", "tip": "forklift"}],
       "arizaTurleri": [{"kod": "FL-HID", "ad": "Hidrolik", "kayip": "ariza"}, {"kod": "FL-LAS", "ad": "Lastik", "kayip": "ariza"}],
       "tipler": {"forklift": {"ad": "Forklift", "bakimGun": 30}}}


def _kayitlar():
    return [
        kayit("FL-01", "forklift", "ariza", "FL-HID", 2),          # ilk bakımdan önce: döngü dışı
        kayit("FL-01", "forklift", "ariza", "FL-HID", 3),          # ilk bakımdan önce: döngü dışı
        kayit("FL-01", "forklift", "planli", "FL-PLN", 5, 9),
        kayit("FL-01", "forklift", "ariza", "FL-HID", 15, 9),
        kayit("FL-01", "forklift", "ariza", "FL-LAS", 16, 9),
        kayit("FL-01", "forklift", "planli", "FL-PLN", 35, 9),
        kayit("FL-02", "forklift", "ariza", "FL-LAS", 20, 9),      # FL-02'nin hiç bakımı yok: döngü dışı
    ]


def test_dongu_disi_ilk_bakimdan_onceki_ve_bakimsiz_ekipmandaki_arizalari_sayar():
    k = _kayitlar()
    son = zaman(k[5]["baslangic"]) + 10 * GUN
    assert dongu_disi(k, {"FL-01": "forklift", "FL-02": "forklift"}, son) == {("forklift", "FL-HID"): 2, ("forklift", "FL-LAS"): 1}


def test_rapor_tur_basina_donguDisi_ve_toplam_verir():
    k = _kayitlar()
    son = zaman(k[5]["baslangic"]) + 10 * GUN
    from conftest import SahteKaynak
    r = Analizci(SahteKaynak({"anaVeriler": ANA, "kayitlar": k}), saat=lambda: son).rapor()
    turler = {t["tur"]: t for t in r["turler"]}
    assert (turler["FL-HID"]["n"], turler["FL-HID"]["donguDisi"]) == (1, 2)
    assert (turler["FL-LAS"]["n"], turler["FL-LAS"]["donguDisi"]) == (1, 1)
    assert r["donguDisi"] == 3
    # Arıza Defteri'nin sayısı = analizin saydığı + döngü dışı
    ariza = sum(1 for x in k if x["kayip"]["kod"] != "planli")
    assert sum(t["n"] + t["donguDisi"] for t in r["turler"]) == ariza


def test_dongu_disi_yokken_sifir():
    k = [kayit("FL-01", "forklift", "planli", "FL-PLN", 5, 9), kayit("FL-01", "forklift", "ariza", "FL-HID", 15, 9)]
    son = zaman(k[-1]["baslangic"]) + 10 * GUN
    from conftest import SahteKaynak
    r = Analizci(SahteKaynak({"anaVeriler": ANA, "kayitlar": k}), saat=lambda: son).rapor()
    assert {t["tur"]: t["donguDisi"] for t in r["turler"]}["FL-HID"] == 0
    assert r["donguDisi"] == 0


def test_mcp_talimati_kurumda_sentetik_demez():
    """Arıza Defteri'nde 18 Aralık'ta düzeltilen hatanın tekrarı (MCP turu, 19 Aralık 2026)."""
    from analiz import app
    from analiz.config import yukle
    kurum = yukle({"ARIZA_DEFTERI_URL": "http://x:8080", "SENTETIK": "false"})
    demo = yukle({"ARIZA_DEFTERI_URL": "http://x:8080"})
    assert kurum.sentetik is False and demo.sentetik is True
    assert "SENTETİK" not in app.TALIMAT_KURUM and "gerçek" in app.TALIMAT_KURUM
    assert "SENTETİK" in app.TALIMAT_DEMO
