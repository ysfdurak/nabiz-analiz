"""24 Aralık 2026 denetimi. Her test düzeltmeden önce kırmızıydı.
NBA-05: 30 günden 79 güne öneriye "biraz uzatılınca" deniyordu. NBA-04: kurulum kılavuzunda başka uygulamadan kalma satırlar.
Durum belgesi: yapılmış işi "sonraki adım" diye gösteriyordu (Kalkan KAL-08 türdeşi)."""
import re
from pathlib import Path

import pytest

from analiz.guvenilirlik import GucYasasi, en_iyi_aralik
from analiz.servis import Analizci

KOK = Path(__file__).resolve().parent.parent
oku = lambda yol: (KOK / yol).read_text(encoding="utf-8")  # noqa: E731


def oneri(cp, cr, mevcut):
    return en_iyi_aralik([(GucYasasi(100, 50, 2.0, 1.7, 2.4, 60.0, "asinma"), cr)], cp, mevcut_gun=mevcut)


def test_uzatma_kac_kat_oldugunu_soyler():
    o = oneri(120.0, 70.0, 30.0)
    assert o.onerilen_gun == pytest.approx(78.6, abs=0.5)  # T* = η·√(Cp/Cr)
    assert "30 günden 79 güne (2,6 katı)" in o.gerekce
    assert "biraz" not in o.gerekce


@pytest.mark.parametrize("cp,cr,mevcut", [(120.0, 70.0, 30.0), (120.0, 5.0, 30.0), (120.0, 70.0, 60.0)])
def test_uzatma_onerisinde_kademe_ve_emniyet_notu_hep_var(cp, cr, mevcut):
    o = oneri(cp, cr, mevcut)
    assert o.onerilen_gun > mevcut * 1.1
    assert "kademeli" in o.gerekce and "Emniyet muayenesi" in o.gerekce
    assert o.gerekce.count("kademeli") == 1


def test_asinma_yokken_de_uzatma_notu_var_kisaltmada_ve_yakinda_yok():
    rastgele = en_iyi_aralik([(GucYasasi(100, 50, 1.0, 0.9, 1.1, 10.0, "rastgele"), 50.0)], 120.0, mevcut_gun=45.0)
    assert "üst sınırda" in rastgele.gerekce and "kademeli" in rastgele.gerekce and "Emniyet muayenesi" in rastgele.gerekce
    for o in (oneri(120.0, 700.0, 60.0), oneri(120.0, 120.0, 60.0)):  # kısalt; mevcut en iyiye yakın
        assert "kademeli" not in o.gerekce


def test_ornek_depoda_her_uzatma_onerisi_notu_tasir(ornek, sahte_kaynak):
    tipler = Analizci(sahte_kaynak(ornek)).rapor()["tipler"]
    uzatan = [t for t in tipler if t["onerilen_gun"] > t["mevcut_gun"] * 1.1]
    assert uzatan
    for t in uzatan:
        assert "kademeli" in t["gerekce"] and "Emniyet muayenesi" in t["gerekce"], t["tip"]


def test_kilavuz_bu_servisi_anlatir():
    k = oku("kurulum/KURULUM.md")
    assert "nabiz.kurum.local" not in k, "Nabız'ın adresi bu servise bağlanmaz"
    assert "reverse_proxy" not in k, "servis dışarı açılmaz"
    assert not re.search(r"\bMTTR\b|\bMTBF\b", k), "bu analizleri yapmıyor"
    assert "tar czf" not in k and "/data" not in k, "kalıcı veri yok, yedeklenecek birim de yok"
    compose = oku("kurulum/compose.yml")
    assert "volumes:" not in compose
    assert "ters vekil" not in compose
    for yol in re.findall(r"`(docs/[\w./-]+\.md)`", k):
        assert (KOK / yol).exists(), yol


def test_durum_belgesi_yapilmis_isi_sonraki_adim_gostermez():
    d = oku("DURUM.md")
    alan = lambda ad: re.search(rf"^\| \*\*{ad}\*\* \| (.*) \|$", d, re.M).group(1)  # noqa: E731
    assert "ysf-guncelle" in alan("Yayın") and "elle `docker compose" not in alan("Yayın")
    assert "ilk kez derle" not in alan("Sonraki adım")
