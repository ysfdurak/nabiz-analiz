"""Bağımsız referansla kıyas (docs/KIYAS.md).

1) Crow-AMSAA: tek döngüde Nabız Analiz'in en çok olabilirlik tahmini, ayrı yazılmış açık kaynak `reliability`
   kütüphanesinin (0.9.0, reliability_growth) sonucuyla 6 basamak aynı olmalı. Kütüphane arızada kesilen veri kullanır;
   aynı veri Nabız Analiz'e son arızada biten bir döngü olarak verilir.
2) Bakım aralığı: periyodik bakım + minimal onarım (Barlow-Hunter 1960) için en iyi aralığın kapalı çözümü vardır:
       T* = η · (Cp / (Cr · (β − 1)))^(1/β)
   Sayısal arama bu değeri bulmalı. Kütüphanenin optimal_replacement_time(q=1) fonksiyonu maliyetleri yer değiştirmiş
   kullanıyor (Cp'yi arıza sayısıyla çarpıyor); bu, kapalı formülde Cp ile Cr yer değiştirilince kütüphanenin sonucunun
   çıkmasıyla gösterilir. Yani iki araç arasındaki fark Nabız Analiz'in değil, referansın hatasıdır.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from analiz.guvenilirlik import GucYasasi, en_iyi_aralik, guc_yasasi_tahmin

REF = json.loads((Path(__file__).parent / "veri" / "reliability_referans.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("vaka", REF["crow_amsaa"], ids=lambda v: f"n{len(v['zamanlar'])}")
def test_crow_amsaa_kutuphaneyle_ayni(vaka):
    t = vaka["zamanlar"]
    m = guc_yasasi_tahmin([(t[-1], t)])
    assert m.beta == pytest.approx(vaka["beta"], rel=1e-6)
    # Kütüphanenin λ'sı: Λ(t) = λ t^β ; bizde Λ(t) = (t/η)^β → λ = η^(−β)
    assert m.eta ** (-m.beta) == pytest.approx(vaka["lam"], rel=1e-6)


def test_crow_amsaa_cok_dongu_kapali_formulle_ayni():
    """Eşit uzunlukta q döngü (MIL-HDBK-189C, çok sistem, zamanda kesilen): β = N / ΣΣ ln(T / t)."""
    import math
    donguler = [(200.0, [20.0, 75.0, 140.0, 190.0]), (200.0, [60.0, 110.0, 170.0]), (200.0, [35.0, 150.0, 180.0, 195.0])]
    n = sum(len(ts) for _, ts in donguler)
    beklenen = n / sum(math.log(T / t) for T, ts in donguler for t in ts)
    assert guc_yasasi_tahmin(donguler).beta == pytest.approx(beklenen, rel=1e-9)
    assert guc_yasasi_tahmin(donguler * 2).beta == pytest.approx(beklenen, rel=1e-9)   # veri ikiye katlanınca β değişmez


@pytest.mark.parametrize("o", REF["optimal_replacement"], ids=lambda o: f"cp{o['cp']}-cr{o['cc']}-b{o['beta']}")
def test_bakim_araligi_kapali_cozumle_ayni(o):
    cp, cr, eta, beta = o["cp"], o["cc"], o["eta"], o["beta"]
    m = GucYasasi(100, 10, beta, beta, beta, eta, "asinma")
    oneri = en_iyi_aralik([(m, cr)], cp, mevcut_gun=eta, sinirlar=(1, 5000))
    kapali = eta * (cp / (cr * (beta - 1))) ** (1 / beta)
    assert oneri.onerilen_gun == pytest.approx(kapali, rel=2e-3)
    # Kütüphanenin sonucu, kapalı formülde maliyetler yer değiştirilince çıkar: referansın hatası
    yer_degismis = eta * (cr / (cp * (beta - 1))) ** (1 / beta)
    assert o["ORT_kutuphane"] == pytest.approx(yer_degismis, rel=1e-9)
    assert o["ORT_kutuphane"] != pytest.approx(kapali, rel=1e-2)
