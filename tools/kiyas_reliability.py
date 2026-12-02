"""Bağımsız referans üretici: tests/veri/reliability_referans.json.

Nabız Analiz'in matematiği (Crow-AMSAA en çok olabilirlik tahmini ve periyodik bakım + minimal onarım aralığı), ayrı
yazılmış açık kaynak bir kütüphaneyle karşılaştırılır: reliability (Matthew Reid). Kütüphane projenin bağımlılığı değildir;
yalnız referans değerleri üretmek için ayrı bir ortamda çalıştırılır ve sonuç JSON olarak depoya konur.

    python3 -m venv /tmp/rel && /tmp/rel/bin/pip install reliability==0.9.0
    /tmp/rel/bin/python tools/kiyas_reliability.py > tests/veri/reliability_referans.json
"""
import json
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
from reliability.Repairable_systems import optimal_replacement_time, reliability_growth  # noqa: E402

rng = np.random.default_rng(7)
vakalar = []
for i, (n, b) in enumerate([(25, 1.8), (12, 0.7), (40, 1.0), (9, 2.5), (60, 1.3)]):
    T = 300.0 + 50 * i
    t = [round(float(x), 3) for x in np.sort((rng.random(n)) ** (1 / b) * T)]
    rg = reliability_growth(times=t, model="Crow-AMSAA", show_plot=False, print_results=False)
    vakalar.append(dict(zamanlar=t, beta=float(rg.Beta), lam=float(rg.Lambda)))
ort = []
for cp, cc, a, b in [(1, 5, 100, 1.5), (30, 120, 60, 2.2), (10, 25, 200, 3.0), (45, 90, 35, 1.8)]:
    o = optimal_replacement_time(cost_PM=cp, cost_CM=cc, weibull_alpha=a, weibull_beta=b, q=1,
                                 show_time_plot=False, show_ratio_plot=False, print_results=False)
    ort.append(dict(cp=cp, cc=cc, eta=a, beta=b, ORT_kutuphane=float(o.ORT), min_kutuphane=float(o.min_cost)))
json.dump(dict(kaynak="reliability 0.9.0: reliability_growth(model='Crow-AMSAA'), optimal_replacement_time(q=1)",
               crow_amsaa=vakalar, optimal_replacement=ort), sys.stdout, ensure_ascii=False, indent=1)
