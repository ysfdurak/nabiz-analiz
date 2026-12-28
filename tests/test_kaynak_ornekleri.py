"""Yayımlanmış çözülmüş örnekler (28 Aralık 2026, docs/KIYAS.md 5): veri de sonuç da başkasının.

CROW75   : L. H. Crow, "Reliability Analysis for Complex, Repairable Systems", AMSAA TR-138, 1975, Tablo 1 (yöntemin asıl kaynağı)
NIST     : NIST/SEMATECH e-Handbook 8.4.5.2, güvenilirlik iyileştirme deneyi (küçülen arıza hızı)
CROW11   : L. H. Crow, "Practical Methods for Analyzing the Reliability of Repairable Systems" (11 sistem, bakım döngüsü)
UC_SISTEM, BAKIM, SANZIMAN : ReliaSoft Repairable Systems Analysis başvuru sayfası (SANZIMAN verisi: Nelson)
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from analiz.guvenilirlik import (GucYasasi, _kosullu_aralik, beklenen_ariza, en_iyi_aralik, guc_yasasi_benzet,
                                 guc_yasasi_tahmin, maliyet_orani)

CROW75 = [[4.3, 4.4, 10.2, 23.5, 23.8, 26.4, 74.0, 77.1, 92.1, 197.2],
          [0.1, 5.6, 18.6, 19.5, 24.2, 26.7, 45.1, 45.8, 75.7, 79.7, 98.6, 120.1, 161.8, 180.6, 190.8],
          [8.4, 32.5, 44.7, 48.4, 50.6, 73.6, 98.7, 112.2, 129.8, 136.0, 195.8]]
NIST = [(1500, [5, 40, 43, 175, 389, 712, 747, 795, 1299, 1478])]
CROW11 = [(1268, [68, 1137, 1167]), (1300, [682, 744, 831]), (1593, [845]), (1421, [263, 399]), (1574, []), (1415, []),
          (1290, [598]), (1556, []), (1426, []), (1124, [730]), (1568, [])]
UC_SISTEM = [(2000, [1.2, 55.6, 72.7, 111.9, 121.9, 303.6, 326.9, 1568.4, 1913.5]),
             (2000, [1.4, 35.0, 46.8, 65.9, 181.1, 712.6, 1005.7, 1029.9, 1675.7, 1787.5, 1867.0]),
             (2000, [0.3, 32.6, 33.4, 241.7, 396.2, 444.4, 480.8, 588.9, 1043.9, 1136.1, 1288.1, 1408.1, 1439.4, 1604.8])]
BAKIM = [(10000, [1006.3, 2261.2, 2367, 2615.5, 2848.1, 4073, 5708.1, 6464.1, 6519.7, 6799.1, 7342.9, 7736, 8246.1]),
         (10000, [722.7, 1950.9, 3259.6, 4733.9, 5105.1, 5624.1, 5806.3, 5855.6, 6325.2, 6999.4, 7084.4, 7105.9, 7290.9,
                  7614.2, 8332.1, 8368.5, 8947.9, 9012.3, 9135.9, 9147.5, 9601]),
         (10000, [619.1, 1519.1, 2956.6, 3114.8, 3657.9, 4268.9, 6690.2, 6803.1, 7323.9, 7501.4, 7641.2, 7851.6, 8147.6,
                  8221.9, 9560.5, 9575.4])]
SANZIMAN = [(26744, [7068]), (13809, [28]), (29834, [48, 1440]), (25660, [530]), (21762, []), (14235, []), (18228, [1388]),
            (21401, []), (21876, []), (18228, [5094]), (21691, []), (20890, []), (22486, []), (19321, []), (21585, []),
            (18676, []), (23520, []), (17955, []), (19507, []), (24177, []), (22854, []), (17844, []), (22637, []),
            (19607, [375]), (19403, []), (20997, []), (19175, []), (20425, []), (22149, []), (21144, []), (21237, []),
            (14281, []), (21974, [8250]), (21888, [19250])]


def lam(m):
    return m.eta ** -m.beta


@pytest.mark.parametrize("donguler, beta, lamda", [
    ([(200, t) for t in CROW75], 0.615, 0.461),        # gözlem 200 saatte kesiliyor
    ([(max(t), t) for t in CROW75], 0.626, 0.443),     # her sistem son arızasında kesiliyor (döngüler eşit değil)
])
def test_crow_1975_asil_kaynak(donguler, beta, lamda):
    m = guc_yasasi_tahmin(donguler)
    assert m.n == 36
    assert m.beta == pytest.approx(beta, abs=5e-4)
    assert lam(m) == pytest.approx(lamda, abs=5e-4)


def test_nist_kuculen_ariza_hizi():
    """NIST yansızlık düzeltmesi (r-1)/r uygular; aynı düzeltmeyle yayımlanan üç sayı da çıkmalı."""
    m = guc_yasasi_tahmin(NIST)
    b = m.beta * 9 / 10
    a = 10 / 1500 ** b
    assert 1 - b == pytest.approx(0.5165, abs=5e-5)
    assert a == pytest.approx(0.2913, abs=5e-5)
    assert 1 / (a * b * 1500 ** (b - 1)) == pytest.approx(310.234, abs=1e-3)
    assert m.sinif == "erken"


def test_reliasoft_uc_sistem():
    m = guc_yasasi_tahmin(UC_SISTEM)
    assert m.beta == pytest.approx(0.45300, abs=5e-6)
    assert lam(m) == pytest.approx(0.36224, abs=5e-6)


def test_reliasoft_bakim_araligi():
    """Bakım onarımın 4 katı pahalı: yayımlanan en iyi aralık 6303,259 mil."""
    m = guc_yasasi_tahmin(BAKIM)
    assert m.beta == pytest.approx(1.473824, abs=1e-6)
    assert en_iyi_aralik([(m, 1.0)], 4.0, 10000, sinirlar=(100, 50000)).onerilen_gun == pytest.approx(6303.259, abs=0.1)


def test_nelson_sanziman_kucuk_fark_yayinda():
    """ReliaSoft 0,342686 yazıyor, en çok olabilirlik 0,342525 (30 basamaklı ayrı hesapla doğrulandı).
    36.000 mildeki beklenen arıza iki tarafta da 0,3559."""
    m = guc_yasasi_tahmin(SANZIMAN)
    assert m.beta == pytest.approx(0.342525, abs=1e-6)
    assert m.beta == pytest.approx(0.342686, rel=1e-3)
    assert beklenen_ariza(m, 36000) == pytest.approx(0.3559, abs=5e-5)


def test_crow_11_sistem_bakim_maliyeti():
    """Crow β'yı 1,064 yazıyor, tam çözüm 1,0592. Üst güven sınırı 1,774 koşullu aralıkla aynı; onunla bulunan aralık ve
    maliyetler de (3237 saat; 88,60 / 70,68 / 71,88 $) yuvarlama farkı içinde aynı."""
    m = guc_yasasi_tahmin(CROW11)
    assert m.beta == pytest.approx(1.064, rel=5e-3)
    assert _kosullu_aralik(CROW11)[1] == pytest.approx(1.774, abs=5e-4)
    l_ust, b = 0.000002558, 1.774
    ust = GucYasasi(11, 11, b, b, b, l_ust ** (-1 / b), "asinma")
    o = en_iyi_aralik([(ust, 29860.0)], 100000.0, 1500, sinirlar=(100, 20000))
    assert o.onerilen_gun == pytest.approx(3237, rel=2e-3)
    assert o.maliyet_onerilen == pytest.approx(70.68, rel=2e-3)
    assert maliyet_orani(1500, [(ust, 29860.0)], 100000.0) == pytest.approx(88.60, rel=2e-3)
    assert maliyet_orani(4000, [(ust, 29860.0)], 100000.0) == pytest.approx(71.88, rel=2e-3)


@pytest.mark.parametrize("cok_bozulanin_dongusu, digeri", [(40.0, 20.0), (20.0, 40.0)])
def test_farkli_hizda_bozulan_ekipman_yanlis_sinif_vermez(cok_bozulanin_dongusu, digeri):
    """Arıza rastgele (β = 1), ama ekipmanların yarısı 2 kat sık bozuluyor ve bakım aralığı da farklı.
    Yalnız profil aralığıyla 400 denemenin yaklaşık %36'sı "aşınma" ya da "erken" diyordu; kabul edilen toplam %10."""
    rng = np.random.default_rng(28)
    yanlis = 0
    for _ in range(400):
        d = guc_yasasi_benzet(1.0, 15.0, [cok_bozulanin_dongusu] * 60, rng) + guc_yasasi_benzet(1.0, 30.0, [digeri] * 60, rng)
        yanlis += guc_yasasi_tahmin(d).sinif != "rastgele"
    assert yanlis / 400 < 0.10


def test_donem_sonundaki_ariza_kosullu_araligi_bozmaz():
    assert _kosullu_aralik([(30.0, [30.0, 30.0])]) is None
    assert all(math.isfinite(x) for x in _kosullu_aralik([(30.0, [30.0, 10.0])]))
