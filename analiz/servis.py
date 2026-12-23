"""Servis katmanı: web kapısı (/v1) ve MCP kapısı (/mcp) aynı fonksiyonları çağırır.
Rapor saatte bir hesaplanır (veri günde bir değişir); hesap sırasında gelen istekler önceki raporu alır."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone, timedelta

from .guvenilirlik import GucYasasi, en_iyi_aralik, guc_yasasi_tahmin, sayac_karsilastir
from .istemci import AnaKaynak, DisServisHatasi
from collections import defaultdict

from .veri import KullanimSaati, cakisanlari_birlestir, dongu_disi, donguler, izlem_bitisi, ortalama_sureler

TR = timezone(timedelta(hours=3))
YORUM = {
    "asinma": "Bakımdan uzaklaştıkça sıklaşıyor (aşınma). Planlı bakım bu arızayı önler; aralık bu türe göre ayarlanmalı.",
    "rastgele": "Zamandan bağımsız (rastgele). Planlı bakımı sıklaştırmak azaltmaz; kontrol listesi, otonom bakım ve kök neden analizi gerekir.",
    "erken": "Bakımdan hemen sonra sık (erken dönem). Bakım işinin kalitesine bakılmalı: montaj, ayar, son kontrol.",
    "yetersiz": "Güvenilir sonuç için yeterli arıza yok.",
}


class KuralHatasi(Exception):
    def __init__(self, mesaj: str, durum: int = 400):
        super().__init__(mesaj)
        self.durum = durum


class Analizci:
    def __init__(self, kaynak: AnaKaynak, gun: int = 1095, plansiz_carpan: float = 2.0, sure_sn: int = 3600, saat=time.time):
        self.kaynak, self.gun, self.plansiz_carpan, self.sure_sn, self.saat = kaynak, gun, plansiz_carpan, sure_sn, saat
        self._rapor: dict | None = None
        self._zaman = 0.0
        self._kilit = threading.Lock()

    def rapor(self) -> dict:
        if self._rapor is not None and self.saat() - self._zaman < self.sure_sn:
            return self._rapor
        if not self._kilit.acquire(blocking=self._rapor is None):
            return self._rapor  # başka istek hesaplıyor: eskisini ver
        try:
            self._rapor = self._hesapla()
            self._zaman = self.saat()
            return self._rapor
        except DisServisHatasi as h:
            if self._rapor is not None:
                return {**self._rapor, "uyari": f"Güncellenemedi, son rapor gösteriliyor: {h}"}
            raise
        finally:
            self._kilit.release()

    def _hesapla(self) -> dict:
        ana = self.kaynak.ana_veriler()
        tipler = {e["kod"]: e["tip"] for e in ana["ekipmanlar"]}
        ham = self.kaynak.kayitlar(self.gun, list(tipler))
        # Arıza Defteri'nin saydığı gibi: iptal edilen kayıt yok, aynı arızanın ikinci açık kaydı tek arıza (0.5.0)
        kayitlar = cakisanlari_birlestir(ham)
        iptal = sum(1 for k in ham if k.get("durum") == "iptal" or k.get("iptal"))
        birlesen = len(ham) - iptal - len(kayitlar)
        an = self.saat()
        bitis = izlem_bitisi(kayitlar, ana["ekipmanlar"])
        d = donguler(kayitlar, tipler, an, bitis=bitis)
        disarida = dongu_disi(kayitlar, tipler, an)
        tur_sure, bakim_sure = ortalama_sureler(kayitlar)
        # Kullanım ekseni (V3): vardiya üretimi varsa çalışma saatine göre döngüler, sayaç önerisi için
        uretim = self.kaynak.uretim(self.gun, list(tipler)) if hasattr(self.kaynak, "uretim") else []
        ks = KullanimSaati(uretim) if uretim else None
        d_saat = donguler(kayitlar, tipler, an, ks, bitis) if ks else {}
        gunluk: dict[str, list[list[float]]] = defaultdict(list)
        if uretim:
            e_gun: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
            for r in uretim:
                e_gun[r["ekipman"]][r["gun"]] += r["planli_dk"] / 60
            for e, g in e_gun.items():
                gunluk[tipler.get(e, "?")].append([v for _, v in sorted(g.items())])
        tur_bilgi = {t["kod"]: t for t in ana["arizaTurleri"]}

        modeller: dict[str, GucYasasi] = {}
        turler = []
        for (tip, tur), dl in sorted(d.items()):
            m = guc_yasasi_tahmin(dl)
            modeller[tur] = m
            b = tur_bilgi.get(tur, {})
            turler.append({
                "tur": tur, "ad": b.get("ad", tur), "tip": tip, "kayip": b.get("kayip"), **m.sozluk(),
                "ortSureDk": round(tur_sure.get(tur, 0.0), 1), "yorum": YORUM[m.sinif],
                # İlk bakımdan önceki arıza n'e girmez; Arıza Defteri onu da sayar, fark ekranda yazılır (19 Aralık 2026)
                "donguDisi": disarida.get((tip, tur), 0),
            })

        tip_sonuc = []
        for tip, t in ana["tipler"].items():
            bilesen = [(modeller[x["tur"]], tur_sure.get(x["tur"], 0.0) * self.plansiz_carpan) for x in turler if x["tip"] == tip and x["tur"] in modeller]
            cp = bakim_sure.get(tip)
            if not bilesen or cp is None:
                continue
            o = en_iyi_aralik(bilesen, cp, float(t["bakimGun"]))
            sayac = None
            if d_saat:
                bilesen_saat = [(guc_yasasi_tahmin(dl), tur_sure.get(tur, 0.0) * self.plansiz_carpan)
                                for (tp, tur), dl in d_saat.items() if tp == tip]
                k = sayac_karsilastir(bilesen_saat, cp, o.onerilen_gun, gunluk.get(tip, []))
                sayac = k.sozluk() if k else None
            tip_sonuc.append({
                "tip": tip, "ad": t["ad"], "bakimDk": round(cp, 1), **o.sozluk(),
                "asinanTurler": [x["tur"] for x in turler if x["tip"] == tip and x["sinif"] == "asinma"],
                "sayac": sayac,
            })
        # Veri kaynağı ve kalibrasyon (denetim GH-015): sentetik kayıtlardan çıkan β ve aralık gerçek ekipmana
        # genellenemez; rapor bunu her yanıtta söyler, karar önerisini "kalibre edilmedi" diye işaretler.
        kaynak_sayi = {"sentetik": 0, "gercek": 0}
        for k in kayitlar:
            kaynak_sayi["gercek" if k.get("kaynak") == "gercek" else "sentetik"] += 1
        gercek_payi = kaynak_sayi["gercek"] / len(kayitlar) if kayitlar else 0.0
        veri_kaynagi = {
            **kaynak_sayi,
            "gercekPayi": round(gercek_payi, 3),
            "kalibre": gercek_payi >= 0.8 and kaynak_sayi["gercek"] >= 200,
            "not": ("Sonuçlar gerçek arıza kayıtlarından hesaplandı." if gercek_payi >= 0.8 and kaynak_sayi["gercek"] >= 200 else
                    "Kayıtların çoğu sentetik (Arıza Defteri üreticisi). β, sınıf ve bakım aralığı yöntemi gösterir; gerçek ekipman için "
                    "karar vermeden önce en az bir yıllık gerçek arıza kaydıyla yeniden hesaplanmalı ve kör tahmin (geri test) sonucu kontrol edilmeli."),
        }
        return {
            "olusturma": datetime.fromtimestamp(an, TR).isoformat(timespec="seconds"),
            "donemGun": self.gun,
            "kayit": len(kayitlar),
            "birlesenKayit": birlesen,
            "iptalKayit": iptal,
            "donguDisi": sum(disarida.values()),
            "veriKaynagi": veri_kaynagi,
            "plansizCarpan": self.plansiz_carpan,
            "yontem": "Güç yasası süreci (Crow-AMSAA), bakım döngüsü başına minimal onarım; β için %90 profil olabilirlik aralığı. Bakım aralığı: periyodik bakım + minimal onarım maliyet oranı (Barlow-Hunter), maliyet birimi duruş dakikası; plansız duruş planlıdan " + f"{self.plansiz_carpan:g} kat pahalı sayılır.",
            "turler": turler,
            "tipler": tip_sonuc,
        }

    def tur(self, kod: str) -> dict:
        for t in self.rapor()["turler"]:
            if t["tur"] == kod:
                return t
        raise KuralHatasi("Arıza türü raporda yok (kod yanlış ya da veri yok).", 404)

    def ozet(self) -> dict:
        r = self.rapor()
        sayi = {s: sum(1 for t in r["turler"] if t["sinif"] == s) for s in ("asinma", "rastgele", "erken", "yetersiz")}
        return {"olusturma": r["olusturma"], "siniflar": sayi, "tipler": r["tipler"], "veriKaynagi": r.get("veriKaynagi")}
