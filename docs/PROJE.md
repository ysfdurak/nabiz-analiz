# Nabız Analiz: proje dokümanı

Bu doküman, kodu ben yazmamış olsam bile projeyi baştan sona anlatabilmem ve savunabilmem için tutulur. Ortak altyapı ve güvenlik: [ysfdurak.com → docs/](https://github.com/ysfdurak/ysfdurak.com/tree/main/docs) (Python için 3b bölümü). Kardeşleri: [Arıza Defteri](https://github.com/ysfdurak/ariza-defteri) (veri), [Nabız](https://github.com/ysfdurak/nabiz) (ekranlar).

Son güncelleme: 24 Aralık 2026.

---

## 1. Bir bakışta

| | |
| --- | --- |
| **Ne** | Arıza kayıtlarından arıza türü başına güvenilirlik sınıfı (aşınma / rastgele / erken dönem) ve ekipman tipi başına bakım aralığı önerisi |
| **Kimin için** | Bakım şefi, depo yöneticisi. Ekranı Nabız'da (Bakım sekmesi, A3 taslakları). |
| **Dil** | Python 3.13: FastAPI, scipy, numpy, MCP Python SDK |
| **Adres** | Yalnız iç ağ: `http://nabiz-analiz:8000` |
| **Depo** | github.com/ysfdurak/nabiz-analiz |
| **Durum** | Yayında (iç servis). Kurumda Nabız'ın bakım setiyle kurulur. Gerçek bir depoda pilot henüz yok; güncel durum: `DURUM.md` |

## 2. Sorun ve verdiğim kararlar

**Sorun.** Depoda planlı bakım "her ekipman 30 günde bir" diye yapılır. Ama her arıza bakımla önlenmez. Hangi arızanın bakımdan etkilendiğini bilmeden bakımı sıklaştırmak duruş ekler, seyreltmek de arızayı artırır.

| Karar | Neden | Bedeli |
| --- | --- | --- |
| Ayrı bir **Python** servisi | İstatistik ve optimizasyon (scipy) Python'da doğal. Node'da elle yazmak hem uzun hem hataya açık. | İkinci bir dil, ikinci bir kurulum. Şablonla hafifletildi. |
| **Weibull değil, güç yasası süreci** | Ekipman onarılır, yenilenmez. Klasik Weibull "yenileme" varsayar ve yanlış model olur (aşağıda). | Daha az bilinen model; anlatmak gerekir. |
| Saati **planlı bakım** sıfırlar | TPM'in sorusu "planlı bakım işe yarıyor mu?" | Bakım kaydı olmayan dönem kullanılamaz |
| Tip içindeki ekipmanlar **birlikte** tahmin edilir | Tek forkliftte veri az. 8 forklift birlikte güçlü. | Ekipmanlar arası fark (yaş, kullanım) β'yı 1'e doğru çeker (kör denemede görüldü) |
| Sınıfı **güven aralığı** belirler, nokta tahmin değil | β = 1,1 bulmak "aşınma var" demek değildir; az veride tesadüf olabilir | Az veride sınıf "rastgele" kalır (ST-MTR örneği) |
| Maliyet birimi **duruş dakikası** | Para verisi yok; dakika herkesin anladığı birim | Gerçek maliyet farkı `PLANSIZ_CARPAN` ile yaklaşık |
| Dışarı açık değil, MCP Nabız'dan | Saldırı yüzeyi küçük; tek giriş noktası | Doğrudan Claude bağlantısı yok (istenirse açılır) |

### Veri nasıl akar?

```mermaid
flowchart LR
  A[Arıza Defteri<br>ana veriler, arızalar, üretim] -->|istemci.py<br>ekipman başına| V[veri.py<br>çift kayıt, iptal, hurda<br>bakım döngüleri]
  V --> G[guvenilirlik.py<br>β, η, sınıf, aralık]
  G --> S[servis.py<br>saatlik rapor, bellekte]
  S -->|/v1/guvenilirlik| N[Nabız<br>Bakım ekranı, A3]
  S -->|/mcp, varsayılan kapalı| C[Claude]
```

Servis veri saklamaz: rapor bellekte durur, saatte bir yeniden hesaplanır. Arıza Defteri o an kapalıysa son rapor "Güncellenemedi"
uyarısıyla verilir; hiç rapor yoksa 503 döner. Hesap sürerken gelen istek beklemez, önceki raporu alır.

## 3. Matematik: içeride gerçekte ne oluyor?

### 3.1 Neden "Weibull" değil?

Klasik Weibull analizi bir parçanın **ömrünü** modeller. Parça bozulur, yenisi takılır ve saat sıfırlanır (yenileme). Forkliftte hortum patlayınca hortum değişir ama forklift **aynı yaşta kalır**. Buna "minimal onarım" denir. Bir sonraki arızanın olasılığı, forkliftin bakımdan bu yana geçen süresine bağlıdır, son arızaya değil.

Bu durumda doğru model, arıza **yoğunluğu** zamanla değişen bir Poisson sürecidir (NHPP). En yaygın biçimi güç yasasıdır (Crow-AMSAA):

```
λ(t) = (β/η)·(t/η)^(β−1)      t: planlı bakımdan sonra geçen gün
Λ(t) = (t/η)^β                 0..t arasında beklenen arıza sayısı
```

- **β > 1:** yoğunluk zamanla artar (aşınma). Bakım saati sıfırladığı için işe yarar.
- **β = 1:** yoğunluk sabittir (rastgele). Bakım bu arızayı etkilemez.
- **β < 1:** yoğunluk başta yüksektir (erken dönem). Bakım yapılınca arıza artar: bakım işinde sorun vardır.

> **Bu yapı uygun değil, şöyle uygulanır:** "Arızalar arası süreye Weibull uydurmak" sık yapılan bir hatadır. Onarılan sistemde arızalar arası süreler bağımsız değildir. Doğrusu: zamanı bakımdan ölçmek ve süreci (NHPP) modellemek.

### 3.2 Tahmin (en çok olabilirlik)

Veri, döngülerden oluşur: her ekipmanın iki planlı bakımı arası bir döngüdür. Son döngü bugünde kesilir. Bakım sürerken bulunan arıza biten döngünün sonuna (t = T) yazılır: bakım onu ortaya çıkarmıştır, yeni döngünün erken arızası değildir. Kapatılması unutulmuş bakım (bitişi boş ya da olağan sürenin 4 katından uzun) olağan süre kadar sayılır; olağan süre, ekipman tipinin kapanmış bakımlarının ortancasıdır. 4 kat, örnek verideki 577 bakımın yayılımından gelir (en uzunu ortancanın 3,6 katı). Ortanca 1 günü aşıyorsa kayıtlar toplu hâlde geç kapatılıyordur, süreye güvenilmez ve arıza bakımın başlangıcına göre ayrılır. Çakışan, bitişik ya da arası olağan bir bakımdan kısa olan kayıtlar tek bakımdır.

```
döngü j:  uzunluk T_j,  içindeki arızaların bakımdan sonraki günleri t_ij
log-olabilirlik:  ℓ(β, η) = N·ln β − N·β·ln η + (β−1)·Σ ln t_ij − Σ_j (T_j/η)^β
η'ya göre türev = 0  →  η^β = Σ T_j^β / N
yerine koyunca tek değişkenli "profil" ℓ(β); türevinin kökü scipy.optimize.brentq ile bulunur
```

- **Arızasız döngüler de girer.** Yalnız arızalı döngüleri almak arıza sıklığını olduğundan yüksek gösterir (η küçülür). Sonuçta bakım aralığı önerisi gereksiz yere kısalır. Test, arızasız döngü eklenince η'nın büyüdüğünü denetler.
- **Döngüler eşit uzunluktaysa** sonuç kapalı formla aynıdır: β = N / Σ ln(T/t). Test bunu da denetler. Bakım gecikince döngüler eşit olmaz, bu yüzden genel çözüm gerekir.

### 3.3 Güven aralığı

Profil olabilirlik oranı: 2·[ℓ(β̂) − ℓ(β)] ≤ χ²₁(0,90). Aralığın iki ucu yine `brentq` ile bulunur. Test, 200 benzetimde aralığın gerçeği yaklaşık %90 kapsadığını doğrular. Gözlenen kapsama %84–96 bandında, yani aralık ne dar ne geniş.

**Ekipmanlar aynı değilse (28 Aralık 2026).** Profil aralığı bütün ekipmanların aynı hızda bozulduğunu varsayar. Çok bozulan
forklift aynı zamanda seyrek bakım görüyorsa uzun döngülerde çok arıza birikir ve bu, aşınma gibi görünür. İkinci bir aralık
(Crow'un koşullu aralığı: 2β·Σ ln(T/t) ~ χ²(2M)) yalnız arızanın döngü içindeki yerine bakar, bu farktan etkilenmez. Verilen
aralık ikisinin birleşimidir. Bedeli: az veride gerçek aşınma biraz daha zor yakalanır. Ayrıntı: [KIYAS.md](KIYAS.md) §5.

### 3.4 Bakım aralığı (Barlow-Hunter)

T günde bir planlı bakım, arada minimal onarım. Gün başına maliyet:

```
C(T) = ( Cp + Σ_k Cr_k · (T/η_k)^β_k ) / T
Cp: bir planlı bakımın ortalama süresi (dk)
Cr_k: k türü arızanın ortalama duruşu × PLANSIZ_CARPAN (varsayılan 2)
```

`scipy.optimize.minimize_scalar` ile 7–180 gün arasında en küçük değer bulunur. Tek aşınan türde analitik çözüm vardır, test sayısal sonucu onunla karşılaştırır:

```
T* = η · ( Cp / ((β−1)·Cr) )^(1/β)
```

Rastgele türün maliyeti T'den bağımsızdır, aralığı değiştirmez. Hiç aşınan tür yoksa öneri üst sınıra gider ve gerekçe "bakımı sıklaştırmak arızayı azaltmaz" der.

### 3.5 Öneri nasıl söylenir? (24 Aralık 2026)

Doğru sayı yanlış cümleyle yanlış karara gider. Forklift önerisi 30 günden 79 güneydi ve gerekçe "aralık **biraz** uzatılınca"
diyordu; değişim 2,6 kattır. Artık oran yazılır ve uzatma önerisi notsuz verilmez:

```python
gerekce = (f"Aşınma var ama yavaş: aralık {mevcut_gun:.0f} günden {T_star:.0f} güne "
           f"({_kat(T_star / mevcut_gun)} katı) çıkınca toplam duruş azalıyor.")
...
if T_star > mevcut_gun * 1.1:
    gerekce += UZATMA_NOTU   # kademeli geçiş + emniyet muayenesi ve üretici talimatı bu hesapta yok
```

- **Neden kademeli?** Model 30 günlük döngüleri gördü. 79. günde ne olacağı gözlem değil, eğrinin uzatılmasıdır.
- **Neden emniyet notu?** Model yalnız arıza duruşunu sayar. Periyodik kontrol yasal bir süredir, duruş hesabıyla uzatılamaz.
- 1,1 katın altındaki değişim öneri sayılmaz: "Mevcut aralık en iyiye yakın."

### 3.6 Hangi kayıt sayılır, hangisi sayılmaz?

| Durum | Ne yapılır | Yapılmasaydı |
| --- | --- | --- |
| Aynı arıza sürerken ikinci kez açılmış | Tek arıza (`cakisanlari_birlestir`) | Arıza sayısı şişer |
| İptal edilmiş kayıt | Sayılmaz | Yanlış kayıt β'yı bozar |
| Hurdaya ayrılmış ekipman | İzlem pasife alındığı gün biter (`izlem_bitisi`) | İki hurda forklift bir yıl "arızasız çalışmış" sayılıp öneriyi 52 günden 180 güne çıkarıyordu |
| İlk bakımdan önceki arıza | Hesaba girmez, sayısı `donguDisi` alanında söylenir | Arıza Defteri 49, Analiz 47 der; kullanıcı farkı hata sanır |
| Hiçbir türünde 8 arıza olmayan ekipman tipi | Aralık önerilmez (`yetersizTipler`) | Bir bakım ve bir arızası olan kuruma "180 güne uzatılabilir" deniyordu |
| Liste 2.000 kayıtta kesilmiş | 90 günlük pencerelerle yeniden okunur; yine sığmazsa hata | En eski döngüler arızasız görünür |
| Kurumun vardiyası 07-15-23 | Saatler Arıza Defteri'nin takviminden gelir | Çalışma saati yanlış vardiyaya yazılır |

## 4. Kör deneme: gerçeği bulabiliyor mu?

Arıza Defteri'nin üreticisinde her türün **gizli** bir β değeri var (`katalog.js` → `asinma`). Bu değer API'den verilmez. Nabız Analiz yalnız kayıtlara bakarak tahmin eder.

### 4.0 Gerçek sıklık (surum 6, 26.11.2026): önce veriyi düzelttik

surum 5'e kadar sentetik veri sahadakinin **10-20 katıydı**: forklift başına yılda ~160 kayıt (gerçekte ~10), tek bir reach truckta yılda 68 cuma hidrolik arızası. Nedeni senaryodaki `yogunluk: 3` çarpanı ve yüksek tür oranlarıydı. Analiz o veride çok iyi görünüyordu (24/24 doğru, "forklift bakımı 30 → 13 gün"), ama bu sonuçlar **şişirilmiş verinin ürünüydü**.

- **Bu yapı uygun değil, şöyle uygulanır:** Bir modeli, ancak gerçeğe benzeyen veride gösterdiği başarıyla anlat. Kolay veride %100 başarı, modelin değil verinin özelliğidir. Önce verinin sahaya uyduğunu (alan uzmanı gözüyle) doğrula, sonra modeli dene.
- Arıza Defteri surum 6'da her türün sıklığı sahadaki düzeyle gerekçelendirildi (katalogda tür başına "yılda ~N / ekipman" notu). Forklift başına yılda ~9 kayıt, bunun ~4'ü teknisyen gerektiren arıza.
- Gerçek sıklıkta **bir yıllık veri yetmiyor**: 23 türün yalnız 9'u doğru, 7'si "veri yetersiz", 2'si yanlış pozitif. Bakım yazılımları gerçekte de yılları saklar. Bu yüzden Arıza Defteri artık 3 yıl üretiyor (`GECMIS_GUN=1095`) ve analiz 3 yılı kullanıyor (`ANALIZ_GUN=1095`).

### 4.1 Kör deneme (surum 6, 3 yıl, 1.445 kayıt)

| Tür | Arıza | Gerçek β | Takvim β (90%) | Çalışma saati β (90%) | Sınıf (takvim / saat) |
| --- | --- | --- | --- | --- | --- |
| FL-AKU akü soketi / kablosu hasarlı | 16 | 1,00 | 1,18 (0,77–1,70) | 1,13 (0,74–1,64) | rastgele / rastgele |
| FL-CAT çatal hasarı / yükte hasar | 17 | 1,00 | 1,21 (0,80–1,74) | 1,21 (0,80–1,73) | rastgele / rastgele |
| FL-FRN fren ayarı bozuk | 25 | 1,40 | 1,24 (0,80–1,67) | 1,23 (0,81–1,65) | rastgele ✗ / rastgele ✗ |
| FL-HID hidrolik kaçak | 50 | 1,60 | 1,63 (1,30–2,01) | 1,62 (1,29–2,00) | aşınma / aşınma |
| FL-LAS lastik hasarı | 33 | 1,80 | 1,57 (1,18–2,03) | 1,60 (1,20–2,06) | aşınma / aşınma |
| FL-SNS uyarı ışığı / sensör hatası | 44 | 1,00 | 0,82 (0,63–1,03) | 0,81 (0,63–1,02) | rastgele / rastgele |
| KV-BNT bant kayması | 37 | 1,00 | 0,77 (0,58–0,99) | 0,76 (0,57–0,98) | erken ✗ / erken ✗ |
| KV-FTS fotosel arızası | 26 | 1,00 | 0,98 (0,70–1,32) | 0,98 (0,70–1,32) | rastgele / rastgele |
| KV-HIZ hat yavaş çalışıyor | 15 | 1,00 | 0,71 (0,45–1,05) | 0,71 (0,45–1,04) | rastgele / rastgele |
| KV-MTR motor / redüktör arızası | 3 | 2,20 | — | — | yetersiz / yetersiz |
| KV-SIK koli sıkışması | 186 | 1,00 | 0,98 (0,86–1,11) | 0,99 (0,86–1,11) | rastgele / rastgele |
| RT-AKU akü soketi / kablosu hasarlı | 6 | 1,00 | — | — | yetersiz / yetersiz |
| RT-AYR kaldırma yüksekliği ayarı | 12 | 0,70 | 0,68 (0,41–1,05) | 0,67 (0,40–1,04) | rastgele ✗ / rastgele ✗ |
| RT-HID hidrolik kaçak / basınç düşük | 84 | 1,50 | 1,14 (0,95–1,35) | 1,16 (0,97–1,37) | rastgele ✗ / rastgele ✗ |
| RT-MAS direk zinciri / kaldırma sorunu | 13 | 2,50 | 5,21 (3,55–7,12) | 5,35 (3,76–7,15) | aşınma / aşınma |
| RT-SNS yükseklik sensörü hatası | 18 | 1,00 | 1,07 (0,71–1,53) | 1,07 (0,72–1,53) | rastgele / rastgele |
| SR-ACL açılışta ısınma / test turu uzun sürdü | 19 | 1,00 | 0,92 (0,53–1,29) | 0,91 (0,53–1,29) | rastgele / rastgele |
| SR-OKU barkod okuyucu hatası (yanlış oluk) | 34 | 1,00 | 1,07 (0,81–1,43) | 1,07 (0,79–1,40) | rastgele / rastgele |
| SR-SIK sıkışma | 62 | 1,00 | 0,88 (0,71–1,07) | 0,90 (0,73–1,09) | rastgele / rastgele |
| SR-TRY tray / klape arızası | 51 | 2,00 | 2,19 (1,77–2,66) | 2,30 (1,87–2,79) | aşınma / aşınma |
| ST-AYR gerginlik ayarı bozuk | 26 | 0,60 | 0,63 (0,45–0,85) | 0,61 (0,43–0,82) | erken / erken |
| ST-FLM film kopması | 67 | 1,00 | 0,95 (0,77–1,15) | 0,96 (0,78–1,16) | rastgele / rastgele |

**Sonuç: 22 türün 16'sı doğru, 2'si "veri yetersiz", 4'ü yanlış.** (1 Ocak 2027'ye kadar 15 doğru, 5 yanlıştı: bakım sürerken bulunan arıza sonraki döngünün başına yazılıyordu. Düzeltmeden etkilenen dört satır, FL-FRN, KV-SIK, SR-ACL ve SR-OKU, yeni hesapladır.) (ST-MTR 3 yılda hiç arızalanmadı, tabloda yok.) Tablo 26 Kasım 2026 verisiyledir; canlı veri her gün uzadığı için sayılar oynar. 24 Aralık'ta yerelde üretilen raporda dağılım 4 aşınma, 14 rastgele, 2 erken dönem, 2 yetersizdi.

- **Ana aşınan türler bulunuyor:** forklift hidrolik kaçak (50 arıza, 1,63 / gerçek 1,60), lastik (33, 1,57 / 1,80), sorter tray (51, 2,19 / 2,00). 30-50 arıza, aşınmayı görmek için gereken en az veri gibi duruyor.
- **RT-MAS sınıfı doğru, sayı değil:** 13 arızayla β 5,21 (gerçek 2,50). Az veriyle nokta tahmine güvenilmez; aralık (3,55-7,12) bunu söylüyor.
- **"Veri yetersiz" doğru cevap:** Konveyör motoru gerçekte birkaç yılda bir arızalanır; 3 yılda 3 arızayla hiçbir model aşınma söyleyemez. Böyle parçaların bakımı veriyle değil, üretici talimatıyla belirlenir.
- **Yanlışlar ve nedenleri:**
  - FL-FRN (25 arıza, gerçek 1,40 → 1,24 rastgele) ve RT-AYR (12 arıza, erken → rastgele): etki küçük, veri az.
  - RT-HID (84 arıza, gerçek 1,50 → 1,14 rastgele): kayıtların çoğu RT-03'ün cuma arızası, zamandan bağımsız. Analiz yanılmıyor, verinin çoğu gerçekten rastgele. A3 bu türde bakım aralığını değil, kök nedeni önerir.
  - KV-BNT (rastgele → erken): 22 tür aynı anda %90 güvenle sınanınca beklenen yanlış pozitif. SR-ACL de böyle sanılıyordu; asıl nedeni bakım sürerken bulunan tek bir arızanın "bakımdan hemen sonra" sayılmasıydı (1 Ocak 2027'de düzeltildi).
- **Burada bir test daha yapalım:** Aynı katalogla 20 farklı tohumda kör deneme; her türün kaç kez doğru çıktığını say. Tek bir veri setindeki 16/22, şanslı ya da şanssız olabilir.

### 4.2 Bakım aralığı önerileri: yön değişti

Plansız duruş çarpanına duyarlılık (gün; parantezde günlük duruş maliyetindeki düşüş; `*` arama sınırına, 180 güne, dayandı):

| Tip | Mevcut | ×1 | ×1,5 | ×2 (varsayılan) | ×3 | ×4 |
| --- | --- | --- | --- | --- | --- | --- |
| Forklift | 30 | 116 (%38) | 90 (%27) | 75 (%20) | 59 (%11) | 49 (%6) |
| Reach truck | 30 | 38 (%6) | 35 (%2) | 33 (%1) | 31 (%0) | 29 (%0) |
| Sorter | 30 | 29 (%0) | 24 (%2) | 21 (%5) | 18 (%11) | 15 (%16) |
| Konveyör | 45 | 180* | 180* | 180* | 180* | 180* |
| Streç | 60 | 180* | 180* | 180* | 180* | 180* |

- **Şişirilmiş veride "forklift 30 → 13 gün" çıkıyordu; gerçek sıklıkta "30 gün yeterli, uzatılabilir".** Arıza seyrekleşince planlı bakımın kendi maliyeti ağır basıyor. Yalnız sorterde (tray aşınması, ayda ~2) kısaltma çıkıyor.
- **Bu yapı uygun değil, şöyle uygulanır:** Model yalnız arıza duruşunu görür. Planlı bakımın başka işleri de var: yasal periyodik kontrol (iş ekipmanı), üretici talimatı ve garanti, yağlama ve temizlik, emniyet. Bu yüzden "uzatılabilir" önerisi bir karar değil, "mevcut aralık bu arızalar için aşırı değil" demektir. Nabız ekranı ve A3 bu notu yazıyor.
- **Sayaç:** Takvimden sayaca geçmenin kazancı yine %1'den az (forklift −%0,4, reach truck %1,0, sorter %0,2). Aşınan türü olmayan tiplerde (konveyör, streç) karşılaştırma yapılmıyor.
- **Rastgele türler β = 1 (karar 26.11.2026):** Sınıfı rastgele olan türün anlamlı olmayan β̂'sı maliyete girince öneri oynuyordu. Bu türler β = 1 alınır; η, mevcut aralıktaki beklenen arıza korunacak biçimde yeniden hesaplanır (`guvenilirlik._anlamli`).

<details><summary>Önceki sürümler (şişirilmiş veri, surum 4-5): neden artık geçerli değil</summary>

surum 4-5'te kör deneme 23-24/24 doğruydu ve öneriler "forklift 30 → 12-13, reach truck 30 → 9-10 gün" idi. SR-ACL'nin yanlış "aşınma" çıkması ve tohum değişince kaybolması, çoklu karşılaştırma açıklamasını desteklemişti; bu ders hâlâ geçerli. Sayıların kendisi geçerli değil: veri sahadakinin 10-20 katıydı.
</details>

## 5. Kod turu

| Dosya | Ne yapar | Dikkat |
| --- | --- | --- |
| `analiz/guvenilirlik.py` | Matematik: `guc_yasasi_tahmin`, `en_iyi_aralik`, `maliyet_orani`, test için `guc_yasasi_benzet` | Saf: ağ, saat, veritabanı yok |
| `analiz/veri.py` | Kayıtlardan döngüler: bakım = sınır, arızasız döngü de girer, ilk bakımdan öncesi atılır | Zaman ISO metninden; vardiya başı kurumun saat diliminde (`analiz/saat.py`) |
| `analiz/istemci.py` | Arıza Defteri'nden ana veri + ekipman başına 1.095 gün; 2.000'de kesilen listeyi pencerelerle okur | httpx, 10 sn zaman aşımı |
| `analiz/servis.py` | Raporu birleştirir, saatlik önbellek, kilit (aynı anda iki hesap yok), dış hata olursa son rapor + uyarı | Web ve MCP aynı `Analizci`'yi çağırır |
| `analiz/app.py` | FastAPI uçları + MCP + dış katman (başlıklar, hız sınırı, MCP anahtarı) | Kural içermez; şablonla aynı katman |
| `analiz/kapi.py` | Aynı anda en çok 32 iş; fazlası sırada bekler, 20 sn'den sonra 503 | Bağlantı sayısını değil işi sınırlar: boştaki 64 bağlantı sınırı doldurunca sağlık denetimi bile 503 alıyordu |
| `analiz/gercek_ip.py` | Node'daki `gercek-ip.js`'in Python karşılığı | |

**Python'u bilmiyorsan, okuma sırası:** önce `tests/test_guvenilirlik.py` (ne beklendiği), sonra `guvenilirlik.py` (nasıl hesaplandığı), en son `servis.py` (verinin nereden geldiği).

## 6. Sunucu ve yayın

[docs/SUNUCU_KURULUMU.md](SUNUCU_KURULUMU.md). Özetle: `kurulum-nabiz-analiz.sh`, dışarı açık değil, Nabız'a `ANALIZ_URL` yazılır. Birleşen ve testleri yeşil değişikliği sunucudaki `ysf-guncelle` kendiliğinden kurar. Kurumda ayrı kurmak yerine Nabız'ın bakım seti (`kurulum/bakim-seti/kur.sh`) üç uygulamayı birlikte kurar. Bağımlılıklar özetle sabit (`pip install --require-hashes`), CI'da `pip-audit`.

## 7. Testler

`pytest -q`: 85 test (24 Aralık 2026). Başlıcaları:

| Dosya | Neyi kanıtlıyor |
| --- | --- |
| `test_guvenilirlik.py` | β = 2,5 / 1 / 0,6 benzetimde geri bulunur; güven aralığı kapsaması yaklaşık %90; eşit döngüde kapalı formla aynı; az veride sınıf yok; arızasız döngü η'yı büyütür; bakım aralığı analitik çözümle aynı; aşınma yoksa aralık uzar |
| `test_bakimda_bulunan.py` | Bakım sürerken bulunan arıza biten döngüde; bitişten sonraki yeni döngüde; geç kapatılan ve açık kalan bakım uydurma aşınma çıkarmaz; iki kayıtla girilmiş bakım tek bakımdır; hiçbir arıza kaybolmaz; bakımların %5-10'unda böyle kayıt varken gerçek β = 2 hâlâ aşınma |
| `test_veri_ve_kor_tahmin.py` | Döngü kurma kuralları; kör tahmin (5 aşınan sınıf doğru ve ±%35, 2 erken, 5 rastgele); öneriler maliyeti düşürür; sayaç karşılaştırması (takvim döngüsü sezona göre oynar, kazanç küçük); çalışma saati fonksiyonu |
| `test_app.py` | Güvenlik başlıkları, kapalı `/docs`, 400/404/503, önbellek (5 istek → 1 hesap), hız sınırı ve sahte `X-Forwarded-For`, MCP anahtarı ve salt okuma |
| `test_gercek_veri.py` | Bizim üretmediğimiz veri: 41 dizel motorun supap yuvası kaydında SAS'ın yayımladığı β = 1,3996 aynen çıkar |
| `test_kiyas_referans.py` | Ayrı yazılmış kütüphane ve kapalı formülle aynı sonuç |
| `test_kuruma_hazir.py` | Az kayıtta öneri yok ve nedeni yazar; vardiya saatleri takvimden |
| `test_denetim_24.py` | Uzatma önerisi oranı ve notu taşır; kurulum kılavuzu bu servisi anlatır |
| `test_kapi.py`, `test_hoyrat.py` | Boştaki bağlantılar 503 doğurmaz; absürt istek 500 üretmez |
| `test_gercek_ip.py` | Vekil ve Cloudflare başlık kuralları |

Örneklem (24 Kasım 2026, yerel): Arıza Defteri (360 gün) → Nabız Analiz → Nabız "Analiz" ve A3 ekranları açıldı, tablo yukarıdaki gibi. Güvenlik taraması (`tara.py --audit`, `pip-audit` dahil) temiz. Docker imajı her PR'da Nabız'ın bakım seti testinde kurulur ve sunucuda çalışır.

## 7b. Kıyas: ayrı yazılmış kütüphaneyle (2 Aralık 2026)

Ayrıntı: [KIYAS.md](KIYAS.md). Crow-AMSAA tahmini `reliability` kütüphanesiyle 5 vakada 6 basamak aynı. Bakım aralığı
Barlow-Hunter kapalı çözümüyle aynı; kütüphanenin `optimal_replacement_time(q=1)` fonksiyonunda maliyetlerin yer
değiştirdiği görüldü (test bunu kanıtlar). Mülakat cümlesi: "Referansla ayrıştığımda kapalı formüle ve kaynak koda
baktım; hata referanstaydı."

## 8. Bilinen sınırlar

- Sınıflandırma takvim günüyle. Çalışma saati ekseni de var (V3) ama bu veride sınıflandırmayı iyileştirmedi; politika karşılaştırmasında kullanılıyor.
- 22 tür aynı anda sınanıyor; yanlış pozitif denetimi yok (KV-BNT "erken" çıkıyor).
- Gerçek sıklıkta 3 yıl bile seyrek arızalar (motor, akü soketi) için yetmiyor: "veri yetersiz".
- Maliyet modeli planlı bakımın arıza dışı amaçlarını (yasal kontrol, üretici talimatı, yağlama) görmüyor; uzatma önerileri bu yüzden karar değil, işaret.
- Tip içi farklılık β'yı 1'e çekiyor (hiyerarşik model yok).
- Vardiya süresi duvar saatinden alınır: saatin geri alındığı gece (yılda bir) 9 saatlik gece vardiyası 8 saat sayılır, son saatinde çalışma saati en çok 1 saat ileri okunur ve vardiya bitince düzelir. Takvim ekseni etkilenmez.
- Bakım aralığı tüm tip için tek değer. Ekipman başına (yaşlı forklifte daha sık) öneri yok.
- Maliyet duruş dakikası. Parça ve işçilik maliyeti yok.
- Duyarlılık analizi ekranda yok (`PLANSIZ_CARPAN` sabit).
- İlk planlı bakımdan önceki (ya da o bakım sürerken bulunan) arıza bir döngüye ait değildir, β ve aralık hesabına girmez. Arıza Defteri onu sayar; fark kaybolmasın diye yanıtta `donguDisi` (tür başına ve toplam) var, Nabız "47 arıza (2'si ilk bakımdan önce, hesaba girmedi)" yazar (19 Aralık 2026 kararı). Neden hesaba katmıyoruz: başlangıcı bilinmeyen bir döngünün süresi yok; ekipmanın devreye alma tarihini döngü başı saymak bir seçenek, ama devreye almadan sonraki ilk bakım çoğu zaman alıştırma bakımıdır, erken arıza sınıfını bozar.

## 9. Mülakat soruları

1. **Neden Weibull değil?** Ekipman onarılıyor, yenilenmiyor. Onarılan sistemde arızalar arası süreler bağımsız değildir. Doğru model, zamanı bakımdan ölçen güç yasası sürecidir.
2. **β ne anlatıyor, yöneticiye nasıl söylersin?** "Bu arıza bakımdan uzaklaştıkça artıyor mu?" β > 1 ise evet, bakım işe yarar. β ≈ 1 ise bakım bu arızayı etkilemez, başka önlem gerekir.
3. **Az veride ne yapıyorsun?** Sınıfı nokta tahmin değil güven aralığı belirler. 9 arızalık bir türde aralık 1'i kestiği için "aşınma" demiyoruz.
4. **Modelin doğru çalıştığını nasıl bildin?** İki yolla: bilinen β ile benzetim (kapsama ~%90), ve Arıza Defteri'nin gizli β'larına karşı kör deneme Gerçek sıklıktaki 3 yıllık veride 22 türün 15'i doğru, 2'si "veri yetersiz". Ama önce verinin kendisini sorguladım: ilk sürümde veri sahadakinin 10-20 katıydı ve model %100 başarılı görünüyordu. Kolay veride başarı, modelin değil verinin özelliğidir.
5. **SR-ACL neden yanlış çıktı?** İlk açıklamam "takvim günüyle ölçüyoruz" idi; çalışma saatine geçip test ettim, sonuç değişmedi. İkinci açıklama: 24 türün aynı anda %90 güvenle sınanması; 13 rastgele türde ~1 yanlış pozitif beklenir. Veri tohumu değişince (surum 5) SR-ACL doğru çıktı: yanılgı şansa bağlıydı. Üçüncü ve asıl açıklama (1 Ocak 2027): 3 yıllık veride bakım sürerken bulunan tek bir arıza yeni döngünün ilk saatine yazılıyordu; 19 arızalı türde bu tek kayıt β'yı 0,92'den 0,69'a çekiyordu. Kalan yanlış pozitifler (KV-BNT) için çözüm yanlış pozitif denetimi (Benjamini-Hochberg), bedeli zayıf aşınmayı kaçırmak.
5b. **Bakımı sayaca mı bağlamalı?** Bu depoda hayır: kullanım ±%20 oynuyor, sayacın kazancı %1'den az.
5c. **Neden öneri "kısalt"tan "uzatılabilir"e döndü?** Şişirilmiş veride arıza çoktu, sık bakım kârlıydı. Gerçek sıklıkta forkliftte yılda ~4 teknisyen arızası var; planlı bakımın maliyeti ağır basıyor. Ama model bakımın yasal kontrol ve üretici talimatı gibi amaçlarını görmüyor; bu yüzden "uzat" değil "mevcut aralık aşırı değil" diye okunur. Sayaç, kullanımı çok oynayan ekipmanda (yedek, sezonluk) değer.
6. **Bakım aralığı nasıl hesaplanıyor?** Periyodik bakım ve minimal onarım politikasında gün başına maliyet en aza indiriliyor. Tek türde analitik çözüm var, test sayısal sonucu onunla karşılaştırıyor.
7. **Neden ayrı servis, neden Python?** scipy'nin kök bulma, optimizasyon ve dağılım fonksiyonları hazır. Diğer servisler Node'da. HTTP ve MCP dil bağımsız olduğu için ikisi sorunsuz konuşuyor.
8. **Güvenlik?** Dışarı açık değil. Yine de şablondaki her önlem var: başlıklar, hız sınırı, sabit sürede anahtar karşılaştırması, özetle sabitlenmiş bağımlılıklar ve `pip-audit`.
9. **Gerçek depoda ilk ne değişirdi?** Ekipmanın kendi saat sayacı (burada vardiya üretiminden tahmin ediliyor), parça maliyeti, ekipman başına öneri.
10. **Bu sonuçla ne yapılır?** Aşınan türler bakım talimatına girer ve aralık ayarlanır. Rastgele türler kontrol listesine ve otonom bakıma gider. Erken dönem türleri için bakım sonrası kontrol yazılır. Nabız'daki A3 taslağı bunu otomatik önerir.

11. **"Forklift bakımını 79 güne çıkaralım mı?" diye sorulursa?** Hayır, bir seferde değil. Model 30 günlük döngülerle kuruldu, 79 gün bir tahmin. Önce 40-45 güne çıkılır, arıza izlenir. Emniyet muayenesi ve üretici talimatının süresi hiç değişmez. Demoda ayrıca veri sentetik: gerçek karar için en az bir yıllık gerçek kayıt gerekir.
12. **Hangi hatayı en geç fark ettin?** Hurdaya ayrılan ekipmanı. Kayıtları duruyordu, arızası olmadığı için "çok sağlam" görünüyordu ve öneriyi 180 güne itiyordu. Ders: veride susmak ile sağlam olmak aynı şey değil.

## 10. Kendini test et

- β = 1,15, aralık 0,92–1,40: hangi sınıf?
- Bir türün bütün arızaları bakımdan sonraki ilk 3 günde: β 1'den büyük mü küçük mü?
- `PLANSIZ_CARPAN` 2'den 4'e çıkarsa önerilen aralık kısalır mı, uzar mı?
- Arızasız döngüleri atarsak ne olur?
- Streç için neden sayı değil "uzatılabilir" yazıyor?

Cevaplar (önce kendin dene): rastgele (aralık 1'i kesiyor) · küçük (erken dönem) · kısalır (arıza daha pahalı, daha sık bakım değer) · arıza olduğundan sık görünür (η küçülür), bakım aralığı önerisi gereksiz kısalır · aşınma kanıtı yok, en iyi değer arama sınırının (180 gün) dışında; sayı sınırdır, bu yüzden "uzatılabilir" denir.

## 11. Elle yapılacak alıştırma

**Değişiklik (20 dakika):** `PLANSIZ_CARPAN` için duyarlılık. `tools/duyarlilik.py` diye küçük bir betik yaz:

1. `tests/veri/ariza-defteri-3yil.json.gz`'yi oku (bak: `tests/conftest.py`).
2. `Analizci(SahteKaynak(ornek), plansiz_carpan=c)` ile c = 1,5, 2, 3, 4 için raporu al.
3. Her tip için önerilen aralığı tablo olarak yazdır.

Beklenen: aşınan tiplerde çarpan büyüdükçe aralık kısalır. Sonucunu yukarıdaki duyarlılık tablosuyla karşılaştır; streçte neden değiştiğini açıklayabiliyor musun?

**5 dakikalık demo:**
1. Nabız → Bakım: RT-MAS kırmızı (aşınma), FL-AKU gri (rastgele), ST-AYR sarı (erken dönem). Güven çizgilerini göster.
2. "Neden Weibull değil" sorusunu bir cümleyle cevapla.
3. Bakım aralığı: sorter 30 → 22 gün (kısalt), forklift 30 → 79 gün (kademeli uzat), streç "uzatılabilir". Neden zıt yönler?
4. Kör deneme: önce verinin gerçekçi olmadığını fark edip düzelttiğin (sahadakinin 10-20 katı); gerçek sıklıkta 3 yılla 16/22 doğru ve "veri yetersiz"in neden doğru cevap olduğu. Öneri yönünün değişmesi (kısalt → yeterli) ve modelin görmediği bakım amaçları. Takvim-sayaç tablosu: "sayaç bu depoda gerekmiyor" sonucu.
5. RT-MAS'ın A3 taslağı: karşı önlemde bakım aralığı önerisi otomatik geliyor.

## 12. Değişiklik günlüğü

| Tarih | Değişiklik |
| --- | --- |
| 01.01.2027 | Bakım sürerken bulunan arıza biten döngüye yazılır (`veri._bakim_araliklari`, `tests/test_bakimda_bulunan.py`). Önceden sonraki döngünün ilk saatine düşüyor, aşınmayı gizleyip bakım aralığını uzatıyordu. Bakımın süresi olağan süreyle denetlenir, aynı bakımın iki kaydı birleşir (`veri._olagan_bakim`). Örnek veride SR-ACL "erken" yerine doğru sınıfa (rastgele) geçti, sorter önerisi 22 → 21 gün. |
| 28.12.2026 | 0.2.1: β aralığı, profil ile Crow koşullu aralığının birleşimi; farklı hızda bozulan ekipmanlar yanlış sınıf vermez. Altı yayımlanmış örnekle kıyas (docs/KIYAS.md §5, `tests/test_kaynak_ornekleri.py`). |
| 28.12.2026 | 0.2.0: kurumun saat dilimi (`ANALIZ_SAAT_DILIMI`, boşsa Türkiye; `analiz/saat.py`, `tests/test_saat.py`). 0.1.1 ayarı uyarısız yok sayıyordu. Tanınmayan ad servisi başlatmaz. Sürüm notları artık `RELEASE_NOTES.md`'de (TR/EN). |
| 24.12.2026 | DIY-02 türdeşi: istek ve giriş sınırı IPv6'da adres değil /64 bloğu başına sayılır; tek bağlantı adres değiştirerek sınırı aşamaz (`analiz/gercek_ip.py` → `sinir_anahtari`, `tests/test_app.py`). |
| 24.12.2026 | Uzatma önerisi kaç kat olduğunu, kademeli geçişi ve emniyet notunu yazar (§3.5); kurulum kılavuzu bu servise göre yeniden yazıldı (ters vekil, yedek ve MTBF satırları başka uygulamadan kalmıştı). 83 test. |
| 24.12.2026 | Kuruma hazırlık: az kayıtta öneri verilmez, vardiya saatleri takvimden. |
| 23.12.2026 | Hurdaya ayrılan ekipman aralığı uzatmaz; iş kapısı (`kapi.py`). |
| 22.12.2026 | Yayımlanmış gerçek arıza verisiyle sınama (docs/KIYAS.md §4). |
| 19.12.2026 | Yanıta `donguDisi`: ilk bakımdan önceki (ya da bakımı olmayan ekipmandaki) arıza sayısı, tür başına ve toplam (`veri.dongu_disi`). Nabız bu sayıyı arıza sayısının yanında yazar. 39 test. |
| 26.11.2026 | Gerçek sıklık (Arıza Defteri surum 6): veri sahadakinin 10-20 katıydı, düzeltildi. Analiz dönemi 3 yıl (`ANALIZ_GUN=1095`); test verisi `ariza-defteri-3yil.json.gz`. Kör deneme 15/22 + 2 yetersiz; öneriler "kısalt"tan "mevcut yeterli"ye döndü (yalnız sorter kısalt). Testler gerçek sıklığa göre yeniden yazıldı. 23 test. |
| 26.11.2026 | Arıza Defteri surum 5 (akü şarjı arıza sayılmıyor): test verisi ve tablolar yenilendi. Kör deneme takvimde 24/24; SR-ACL yanılgısı kayboldu (çoklu karşılaştırma açıklamasını destekliyor). Streç testi sabit sayı yerine aralık (30-90 gün). 23 test. |
| 26.11.2026 | V3: kullanım ekseni (`KullanimSaati`, Arıza Defteri vardiya üretiminden) ve takvim-sayaç karşılaştırması (`sayac_karsilastir`, tip başına `sayac` alanı). Kör deneme surum 4 verisiyle yenilendi (takvim 23/24, çalışma saati 22/24). SR-ACL açıklaması düzeltildi (çalışma saati düzeltmedi; küçük örneklem + çoklu karşılaştırma). Kör deneme testi "sınıf doğru, tahmin ±%35"; test verisi `tools/ornek_al.py` ile yeniden üretilir. 23 test. |
| 26.11.2026 | Rastgele sınıfındaki türler bakım aralığı hesabında β = 1 alınır (streç önerisi artık çarpana göre oynamıyor); sınıra dayanan öneri `sinirda` alanıyla işaretlenir. Duyarlılık tablosu yenilendi; 21 test. |
| 25.11.2026 | İlk CI: çalışma bağımlılıkları da kurulur (requirements-dev yalnız pytest içeriyordu); Dependabot yalnız Python yama sürümü önerir. Plansız duruş çarpanı duyarlılık tablosu (×1-×4); üst sınıra dayanan öneri gerekçede belirtilir (+1 test kontrolü). |
| 24.11.2026 | V1: güç yasası tahmini (profil olabilirlik, %90 aralık), sınıflandırma, Barlow-Hunter bakım aralığı, Arıza Defteri istemcisi, saatlik önbellek, FastAPI + MCP (3 salt okuma aracı), güvenlik katmanı (Python şablonuyla aynı), özetle sabit bağımlılıklar, 20 test (kör deneme dahil), Docker ve kurulum betiği. Güvenlik taraması ve `pip-audit` temiz. |
| 02.12.2026 | Kıyas: `reliability` 0.9.0 ile Crow-AMSAA 6 basamak aynı; bakım aralığı kapalı çözümle aynı, kütüphanede q=1 maliyet yer değiştirmesi bulundu; `tests/test_kiyas_referans.py`, `tools/kiyas_reliability.py`, docs/KIYAS.md |
