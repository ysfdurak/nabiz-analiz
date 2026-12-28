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

## 4. Gerçek arıza verisi, yayımlanmış sonuç (22 Aralık 2026)

Önceki kıyaslarda veri de bizimdi. Bu kez veri de sonuç da başkasının: 41 dizel motorun supap yuvası değişim kaydı (Nelson 1995, SAS/QC belgesindeki VALVE örneği; 48 değişim, motorlar 389-761 gün izlenmiş).

| | SAS/QC RELIABILITY | Nabız Analiz |
|---|---|---|
| Şekil (β) | 1,3996 | 1,3996 |
| Ölçek (η, gün) | 553,643 | 553,643 |
| %90 aralık | 1,11 – 1,77 (yayımlanan standart hatadan, normal yaklaşım) | 1,09 – 1,76 (profil olabilirlik) |
| Karar | — | Aşınma |

Kanıt: `tests/test_gercek_veri.py`.

**Demo verisi sahaya benziyor mu?** Bir yıllık örnek veri, bir lojistik şirketinin yayımlanmış yıllık kaydıyla (DSV Endonezya, 2023) karşılaştırıldı:

| | Yayımlanan | Arıza Defteri demosu |
|---|---|---|
| Forklift: arızalar arası süre / onarım | 599 saat / 85 dk | 1.284 saat / 90 dk |
| Reach truck: arızalar arası süre / onarım | 448 saat / 95 dk | 519 saat / 158 dk |

Aynı büyüklük mertebesi. Forkliftin daha seyrek bozulması (8 araç, yılda 4,3 arıza) planlı bakım yapılan depoya uyuyor; yayımlanan depo yalnız arıza olunca onarım yapıyordu. Reach truck onarımının uzunluğu RT-03'ün bilerek konan hidrolik hikâyesinden gelir. Değişiklik gerekmedi.

## 5. Yayımlanmış çözülmüş örnekler (28 Aralık 2026)

| Örnek | Ne sınandı | Yayımlanan | Nabız Analiz |
|---|---|---|---|
| [Crow 1975, AMSAA TR-138](https://archive.org/details/DTIC_ADA020296), Tablo 1: 3 sistem, 36 arıza | yöntemin asıl kaynağı | β 0,615, λ 0,461; son arızada kesilince 0,626 ve 0,443 | aynı |
| [NIST e-Handbook 8.4.5.2](https://www.itl.nist.gov/div898/handbook/apr/section4/apr452.htm): 10 arıza, 1500 saat | küçülen arıza hızı | büyüme eğimi 0,5165; a = 0,2913; MTBF 310,234 | aynı (NIST'in yansızlık düzeltmesi uygulanınca) |
| [ReliaSoft](https://help.reliasoft.com/reference/reliability_growth_and_repairable_system_analysis/rg_rsa/repairable_systems_analysis.html): 3 sistem, 34 arıza | çok ekipman | β 0,45300; λ 0,36224 | aynı |
| ReliaSoft: 3 sistem, 50 arıza | en iyi bakım aralığı | β 1,473824; 6303,259 mil | 1,473824; 6303,26 |
| Nelson şanzıman (ReliaSoft): 34 araç, 10 arıza | arızasız ekipman çoğunlukta | β 0,342686; 36.000 milde 0,3559 | 0,342525; 0,3559 |
| [Crow](https://www.hbkworld.com/en/knowledge/resource-center/articles/practical-methods-for-analyzing-the-reliability-of-repairable-systems): 11 sistem, farklı uzunlukta bakım döngüsü | bizim veri yapımızın aynısı | β 1,064; üst sınır 1,774; 3237 saat | 1,0592; 1,774; 3237 (±%0,2) |

**İki küçük fark bizden değil.** Şanzıman ve Crow örneğinde β'yı program kodunu kullanmayan 30 basamaklı bir hesap da bizim
bulduğumuz yerde buluyor; yayımlanan değerlerin olabilirliği çok az daha düşük. Kararı değiştirmiyor.

**Kullanılamayan örnek.** MIL-HDBK-189C Tablo VI: metin 45 arızadan söz ediyor, tabloda 27 arıza var; yayımlanan β 0,826 tablodan üretilemiyor.

### Örneklerin gösterdiği eksik: ekipmanlar aynı değilse

Crow, sistemlerin aynı bakım ve kullanım koşulunda olmasını şart koşuyor. Program bu şartı denetlemiyordu. Arıza rastgele
(β = 1) üretildi, ekipmanların yarısı 2 kat sık bozuldu (her satır 4000 deneme). Yanlış "aşınma" ya da "erken" oranı:

| Durum | Eski | Yeni |
|---|---|---|
| Bakım araları aynı (30 gün) | %9,9 | %9,1 |
| Çok bozulan 35, öteki 25 günde bir, 30 döngü | %13,8 | %7,1 |
| Çok bozulan 40, öteki 20 günde bir, 30 döngü | %17,3 | %6,2 |
| Aynısı, 120 döngü | %38,2 | %4,9 |
| Çok bozulan 20, öteki 40 günde bir, 120 döngü | %36,0 | %5,1 |

Kabul edilen toplam %10 (iki yöne %5). **Veri arttıkça hata azalmıyor, artıyordu.**

**Çözüm.** Koşullu aralık (Crow 1974, 1993) her döngünün arıza sayısını verilmiş kabul eder, yalnız arızanın döngü içindeki
yerine bakar: 2β·Σ ln(T/t) ~ χ²(2M). Ekipmanın ne kadar sık bozulduğu denklemden düşer. Verilen aralık artık iki aralığın
birleşimi. **Bedeli:** 30 döngüde β = 1,6 aşınmasını yakalama %84'ten %79'a indi.

**Kalan sınırlar.** β'nın kendisi hâlâ en çok olabilirlik tahminidir, bakım aralığı onunla hesaplanır. Modelin veriye uyup
uymadığı (Cramér-von Mises) raporda gösterilmiyor; supap verisinde 0,227, KV-BNT'de 0,284 çıkıyor, ReliaSoft örneğinin
%10 sınırı 0,172. Kanıt: `tests/test_kaynak_ornekleri.py`.
