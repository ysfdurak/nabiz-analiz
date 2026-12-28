# Sürüm notları

## 0.2.1 · 28 Aralık 2026

- **Ekipmanlar farklı hızda bozuluyorsa sınıf artık yanılmıyor.** Aynı tipteki ekipmanların bir kısmı daha sık bozuluyor ve bakım araları da farklıysa, rastgele arızaya "aşınma" ya da "erken dönem" denebiliyordu; bu da bakım aralığı önerisini değiştirebiliyordu. Sınıf artık ekipman farkından etkilenmeyen ikinci bir hesap da aynı sonucu verirse yazılır.
- **Ne değişir?** Bazı türlerin güven aralığı biraz genişler, sınırdaki türler "rastgele"ye dönebilir. Az kayıtta (30 döngü, 30-40 arıza) gerçek aşınmayı yakalama oranı benzetimde %84'ten %79'a iner. Örnek veride hiçbir türün sınıfı değişmedi.
- **English.** When machines of one type fail at different rates and are also serviced at different intervals, random failures could be labelled "wear-out" or "early failure". A label is now given only if a second method, which is not affected by such differences, agrees. Some confidence intervals become slightly wider. No label changed in the sample data.

## 0.2.0 · 28 Aralık 2026

- **Kurumun saat dilimi ayarlanır (`ANALIZ_SAAT_DILIMI`).** 0.1.1 bu ayarı tanımıyor, uyarı da vermiyordu: Türkiye dışındaki kurulumda Arıza Defteri ve Nabız yerel saatle, Nabız Analiz Türkiye saatiyle çalışıyordu. Artık vardiya başları, "bugün" ve raporun saati kurumun saatine göredir; yaz saatinde vardiya kaymaz. Arıza Defteri 0.9.0 ve Nabız 0.6.0'daki değerin aynısını yazın (ör. `Europe/Berlin`); bakım setinde tek `SAAT_DILIMI` üçüne birden gider.
- **Türkiye'deki kurulumda yapılacak bir şey yok.** Ayar boşsa sonuçlar 0.1.1 ile aynıdır.
- **Tanınmayan ad sessiz kalmaz.** `Londra` gibi bir ad yazılırsa servis başlamaz ve doğru biçimi söyler. Büyük ve küçük harf önemlidir: `europe/berlin` kabul edilmez.
- **English.** The organisation's time zone can now be set with `ANALIZ_SAAT_DILIMI`. Version 0.1.1 silently ignored it and always used Turkish time, so outside Turkey this service disagreed with Arıza Defteri and Nabız. Shift starts, "today" and the report time now follow the organisation's clock, including daylight saving time. Use the same value as in Arıza Defteri 0.9.0 and Nabız 0.6.0 (for example `Europe/Berlin`); in the maintenance bundle a single `SAAT_DILIMI` sets all three. If the setting is empty, results are identical to 0.1.1. An unknown name stops the service at startup with a clear message; names are case-sensitive.
