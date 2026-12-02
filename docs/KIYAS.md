# Kıyas: ayrı yazılmış bir güvenilirlik kütüphanesiyle (Aralık 2026)

Sorgu Haritası ile Measure Sieve'in birbirine referans olması gibi, Nabız Analiz'in matematiği de aynı soruyu ayrı
yazılmış koddan cevaplayan bir kütüphaneyle karşılaştırıldı: **reliability** 0.9.0 (Matthew Reid,
https://github.com/MatthewReid854/reliability). Kütüphane projenin bağımlılığı yapılmadı; ayrı bir ortamda referans
değerler üretildi ve `tests/veri/reliability_referans.json` olarak depoya kondu (`tools/kiyas_reliability.py`).

## 1. Crow-AMSAA (güç yasası süreci) tahmini

| Vaka | Arıza | Kütüphane β | Nabız Analiz β |
|---|---|---|---|
| 1 | 25 | 1,670323 | 1,670323 |
| 2 | 12 | 0,658410 | 0,658410 |
| 3 | 40 | 1,041967 | 1,041967 |
| 4 | 9 | 3,454549 | 3,454549 |
| 5 | 60 | 1,370425 | 1,370425 |

λ (ölçek) da 6 basamak aynı. Çok döngülü tahmin ayrıca MIL-HDBK-189C'nin eşit uzunlukta çok sistem için kapalı
formülüyle sınandı: β = N / ΣΣ ln(T / t).

## 2. Bakım aralığı: referansta hata çıktı

Periyodik bakım + minimal onarım (Barlow-Hunter 1960) için en iyi aralığın kapalı çözümü vardır:

    T* = η · (Cp / (Cr · (β − 1)))^(1/β)        Cp: bakım maliyeti, Cr: arıza maliyeti

Nabız Analiz'in sayısal araması dört vakada bu değeri buluyor. Kütüphanenin `optimal_replacement_time(q=1)` sonucu ise
farklı: Cp = 1, Cr = 5, η = 100, β = 1,5 için kütüphane **464 gün**, kapalı çözüm **54 gün** diyor.

Kütüphanenin kaynak koduna bakınca neden görüldü: q = 1 formülü `(cost_PM · (t/α)^β + cost_CM) / t`. Yani bakım
maliyetini arıza sayısıyla çarpıyor, arıza maliyetini döngü başına sayıyor; iki maliyet **yer değiştirmiş**. Test bunu
gösterir: kapalı formülde Cp ile Cr yer değiştirilince kütüphanenin sonucu birebir çıkar. Fark Nabız Analiz'in değil,
referansın hatası. (Kütüphanenin q = 0 "yeni gibi" modeli bu hatadan etkilenmez.)

Kanıt: `tests/test_kiyas_referans.py` (10 test).

## 3. Ders

Bağımsız referans "doğru cevap" değildir; ikinci bir görüştür. İki araç ayrıştığında hangisinin haklı olduğuna kapalı
çözüme ya da kaynak koda bakarak karar verilir. Burada haklı olan bizdik; Sorgu Haritası ile Measure Sieve'de iki tarafın
da hatası çıkmıştı.
