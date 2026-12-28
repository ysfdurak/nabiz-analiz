# Durum

Bu tablo projenin şu anki gerçek durumudur; ayrıntı `docs/` altındaki proje rehberindedir.
Her sürümde ya da doğrulamada güncellenir; `tools/durum-kontrol.mjs` CI'da tutarlılığını denetler (şablon: ysfdurak.com/sablonlar/durum).

| Alan | Değer |
|---|---|
| **Sürüm** | 0.2.0 (`analiz/__init__.py`): kurumun saat dilimi ayarlanır (`ANALIZ_SAAT_DILIMI`, boşsa Türkiye); 0.1.1 ayarı uyarısız yok sayıyordu. Notlar: `RELEASE_NOTES.md`; 9 Aralık 2026 öncesi paketler tarihle anılıyordu |
| **Son doğrulama** | 2026-12-28 · 0.2.0: 97.732 arıza ve bakım, 58.320 vardiya satırı, 3 yıl: ayar boşken rapor 0.1.1 ile birebir aynı; Berlin, Londra, New York, Lord Howe ve Tokyo'da 3.288 vardiya başı Arıza Defteri 0.9.0 ile aynı; Arıza Defteri 0.9.0 ve Nabız 0.6.0 ile yerelde birlikte; 92 test · önceki: 2026-12-24 · bakım aralığı uzatma önerisi kaç kat olduğunu, kademeli geçişi ve emniyet muayenesini yazar; kurulum kılavuzu bu servise göre; 83 test (tests/test_denetim_24.py) · önceki: kuruma hazırlık: az kayıtta öneri verilmez ve nedeni sayıyla yazılır, vardiya saatleri takvimden, tek kurulum kiti; 75 test · önceki: 2026-12-23 · bağlantı sınırı (64) boştaki keep-alive bağlantılarıyla doluyordu, sağlık denetimi dahil her istek 503 alıyordu (Emanet'teki gece yük testi hatasının türdeşi); iş kapısı eklendi (analiz/kapi.py, ortak şablondan): aynı anda 32 istek, fazlası bekler, 20 sn sonra 503; bağlantı sınırı yalnız emniyet (tests/test_kapi.py, eski kodda kırmızı); 69 test · önceki: 2026-12-19 · 19 Aralık kararı: yanıta `donguDisi` (tür başına ve toplam: ilk bakımdan önceki ya da bakımı olmayan ekipmandaki arıza); 39 test (tests/test_karar_19.py: n + donguDisi = Arıza Defteri'nin saydığı); Arıza Defteri 0.6.0 (kişi alanları anahtarsız boş) ve Nabız 0.3.2 ile yerelde birlikte: 3 yıllık örnekte FL-HID 47 + 2, toplam 13 döngü dışı, Nabız Bakım ekranı metni 390/1280 px TR/EN · önceki: 2026-12-18 · gece ön testi: Arıza Defteri 0.5.0 ile canlı uyum (yerelde iki servis), çift kayıt ve iptal Arıza Defteri gibi sayılıyor; β (eşit döngülü kapalı biçim MLE) ve bakım aralığı (Barlow-Hunter kapalı çözüm) bağımsız hesapla aynı; 36 test; liste 2000 kayıtta kesilirse 90 günlük pencerelerle okunur · önceki: 2026-12-02 · kıyas: Crow-AMSAA ayrı kütüphaneyle 6 basamak aynı, bakım aralığı kapalı çözümle aynı; 34 test (docs/KIYAS.md) |
| **Test** | `pytest -q` |
| **Demo** | yok: Nabız içinden “Analiz” ekranıyla açılır |
| **Yayın** | VPS, Docker Compose; yalnız iç ağ (Caddy bloğu yok). Birleşen ve testleri yeşil değişikliği sunucudaki `ysf-guncelle` 5 dakika içinde kendiliğinden kurar; kap sağlıksızsa eski imaja döner (21 Aralık 2026) |
| **Bilinen sınır** | Veri kaynağı (canlı/örnek) her yanıtta yazılı; gerçek depoda pilot yok. Saatin geri alındığı gece (yılda bir) uzayan gece vardiyasının son bir saatinde sayaç ekseni en çok 1 saat ileri okur, vardiya bitince düzelir; takvim ekseni etkilenmez. |
| **Sonraki adım** | Gerçek bir depoda pilot: en az bir yıllık gerçek arıza ve bakım kaydıyla yeniden hesap. |

Commit bilgisi bilerek bu tabloda yok: belge kendi commit'ini yazamaz; doğrulanan commit, CI çalıştırmasının özetinde görünür.
