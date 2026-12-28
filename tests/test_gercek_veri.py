"""Gerçek arıza verisiyle sınama (22 Aralık 2026): bizim üretmediğimiz veri, yayımlanmış sonuç.

Veri: 41 dizel motorun supap yuvası değişim günleri (Nelson 1995; SAS/QC RELIABILITY belgesindeki VALVE örneği).
Onarılan sistem, farklı uzunlukta gözlem, aynı günde iki değişim: depo ekipmanının arıza kaydıyla aynı yapı.
SAS'ın yayımladığı güç yasası sonucu: şekil 1,3996, ölçek 553,643; %95 aralık 1,0570-1,8533.
"""
from __future__ import annotations

import math

import pytest

from analiz.guvenilirlik import GUVEN, beklenen_ariza, guc_yasasi_tahmin

# Motor başına: gözlem sonu (gün), değişim günleri
SUPAP = [
    (761, []), (759, []), (667, [98]), (667, [326, 653, 653]), (665, []), (667, [84]), (663, [87]), (653, [646]), (653, [92]), (651, []),
    (650, [258, 328, 377, 621]), (648, [61, 539]), (644, [254, 276, 298, 640]), (642, [76, 538]), (641, [635]), (649, [349, 404, 561]),
    (631, []), (596, []), (614, [120, 479]), (582, [323, 449]), (589, [139, 139]), (593, []), (589, [573]), (606, [165, 408, 604]),
    (594, [249]), (613, [344, 497]), (595, [265, 586]), (389, [166, 206, 348]), (601, []), (601, [410, 581]), (611, []), (608, []), (587, []),
    (603, [367]), (585, [202, 563, 570]), (587, []), (578, []), (578, []), (586, []), (585, []), (582, []),
]


def test_yayimlanmis_sonucla_ayni():
    m = guc_yasasi_tahmin(SUPAP)
    assert (m.dongu, m.n) == (41, 48)
    assert m.beta == pytest.approx(1.3996, abs=1e-4)
    assert m.eta == pytest.approx(553.643, abs=0.01)
    # Bizim aralık %90; profil ve koşullu aralığın birleşimidir (28 Aralık 2026), o yüzden biraz daha geniştir. SAS'ın yayımladığı standart hata (0,2005) %90'a çevrilince
    # normal yaklaşımla 1,106-1,772 çıkar: yöntem farklı, sonuç yakın olmalı.
    assert GUVEN == 0.90
    alt, ust = (1.3996 * math.exp(k * 1.6449 * 0.2005 / 1.3996) for k in (-1, 1))
    assert m.beta_alt == pytest.approx(alt, abs=0.03) and m.beta_ust == pytest.approx(ust, abs=0.05)
    assert m.sinif == "asinma"


def test_beklenen_ariza_gozlenenle_tutar():
    """Ortalama işlev: 41 motorun gözlem sürelerinde beklenen değişim toplamı, gözlenen 48'e eşittir (en çok olabilirliğin özelliği)."""
    m = guc_yasasi_tahmin(SUPAP)
    assert sum(beklenen_ariza(m, T) for T, _ in SUPAP) == pytest.approx(48, rel=1e-9)
