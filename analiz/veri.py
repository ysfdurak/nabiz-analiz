"""Arıza Defteri kayıtlarından analiz girdisi: bakım döngüleri ve maliyetler. Saf fonksiyonlar.

Bir ekipmanın planlı bakım kayıtları (kayıp = 'planli') döngü sınırlarıdır. Her döngü için:
  T  = bir sonraki bakıma (ya da analiz anına) kadar geçen gün
  ti = o döngüdeki her arızanın bakımdan sonraki günü
Bakım sürerken bulunan arıza biten döngünündür: bakım onu ortaya çıkarmıştır, sonraki döngünün "erken" arızası değildir.
Biten döngünün sonuna (t = T) yazılır; bakım bittikten sonra başlayan arıza yeni döngüde kalır (1 Ocak 2027).
Arızasız döngüler de veriye girer (önemli: yalnız arızalı döngüleri almak β'yı yukarı çeker).
İlk bakımdan önceki arızalar kullanılmaz: o döngünün başlangıcı bilinmiyor.

İki saat ekseni var (V3):
  takvim   : bakımdan beri geçen gün
  kullanım : bakımdan beri ÇALIŞILAN saat (Arıza Defteri'nin vardiya üretimindeki planlı süre). Ekipman yoğun sezonda
             daha çok çalışır; aşınma takvime değil kullanıma bağlıysa doğru eksen budur. Takvimle bakınca yoğun dönemin
             fazla arızası "aşınma" gibi görünebilir (SR-ACL yanılgısı).
"""
from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median
from typing import Callable

from .saat import SAAT

GUN_SN = 86400.0


def zaman(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


VARDIYALAR = {1: (8.0, 16.0), 2: (16.0, 24.0), 3: (0.0, 8.0)}  # kurumun saati; 3. vardiya günün 00-08'i


def vardiya_saatleri(ana: dict) -> dict[int, tuple[float, float]]:
    """Vardiya saatleri Arıza Defteri'nin takviminden (0.7.0: kurumda 07-15-23 olabilir; -1 önceki günün 23:00'ü).
    Eski sürüm ya da bozuk alan: varsayılan 08-16-24."""
    s = {}
    for v in ana.get("vardiyalar") or []:
        try:
            if float(v["bitSaat"]) > float(v["basSaat"]):
                s[int(v["no"])] = (float(v["basSaat"]), float(v["bitSaat"]))
        except (KeyError, TypeError, ValueError):
            continue
    return s or dict(VARDIYALAR)


class KullanimSaati:
    """Ekipman başına "o ana kadar çalışılan saat" fonksiyonu (vardiya üretiminden).
    Vardiyada çalışılan süre (planli_dk) vardiyanın başından itibaren kullanılmış sayılır; arıza o aralıkta olur."""

    def __init__(self, uretim: list[dict], vardiyalar: dict[int, tuple[float, float]] | None = None):
        vardiyalar = vardiyalar or VARDIYALAR
        sirali: dict[str, list[tuple[float, float, float]]] = defaultdict(list)
        for r in uretim:
            # Takvim sonradan değişti ve o vardiya artık yoksa (üçten ikiye geçiş) eski satır varsayılan saatiyle okunur
            bas, bit = vardiyalar.get(r["vardiya"]) or VARDIYALAR[r["vardiya"]]
            g = datetime.fromisoformat(r["gun"]).replace(tzinfo=SAAT) + timedelta(hours=bas)
            sirali[r["ekipman"]].append((g.timestamp(), float(r["planli_dk"]), (bit - bas) * 60))
        self._e: dict[str, tuple[list[float], list[float], list[float], float]] = {}
        self._uzunluk: dict[str, list[float]] = {}  # vardiyanın süresi (dk)
        for e, l in sirali.items():
            l.sort()
            baslar, dk, toplam, t = [], [], [], 0.0
            self._uzunluk[e] = [u for _, _, u in l]
            for b, d, _ in l:
                baslar.append(b); dk.append(d); toplam.append(t); t += d
            gun = (l[-1][0] - l[0][0]) / GUN_SN + 1
            self._e[e] = (baslar, dk, toplam, t / gun)  # son öğe: günlük ortalama dakika

    def gunluk_saat(self, ekipman: str) -> float | None:
        v = self._e.get(ekipman)
        return v[3] / 60 if v else None

    def __call__(self, ekipman: str, an: float) -> float:
        """Kayıt başından `an`a kadar çalışılan saat. Veri dışındaki an için ortalama kullanımla uzatılır."""
        baslar, dk, toplam, gunluk = self._e[ekipman]
        i = bisect_right(baslar, an) - 1
        if i < 0:
            return (an - baslar[0]) / GUN_SN * gunluk / 60
        gecen = (an - baslar[i]) / 60
        uzunluk = self._uzunluk[ekipman][i]
        if gecen >= uzunluk:  # vardiya verisi yok (bitmemiş vardiya ya da sonrası): ortalamayla uzat
            return (toplam[i] + dk[i] + (an - baslar[i] - uzunluk * 60) / GUN_SN * gunluk) / 60
        return (toplam[i] + min(dk[i], gecen)) / 60


# Kaydı olağan sürenin (ekipman tipinin ortanca bakımı) kaç katına kadar yazdığı gibi sayılır. Örnek verinin 577 bakımında en uzun
# bakım, tipine göre ortancanın 2,3-3,6 katıdır: 4 kat olağan yayılımın hemen dışıdır.
BAKIM_KATI = 4


def _olagan_bakim(kayitlar: list[dict]) -> dict[str, float]:
    """Ekipman tipi → planlı bakımın olağan süresi (sn): kapanmış kayıtların ortancası. Geç kapatılan birkaç kayıt ortancayı oynatmaz.
    Ortanca 1 günü aşıyorsa kayıtlar toplu hâlde geç kapatılıyordur: süre bilinmiyor sayılır (0), arıza bakımın başlangıcına göre ayrılır."""
    sure: dict[str, list[float]] = defaultdict(list)
    for k in kayitlar:
        son = _bitis(k) if k["kayip"]["kod"] == "planli" else None
        if son is not None and son > (bas := zaman(k["baslangic"])):
            sure[k["ekipman"].get("tip")].append(son - bas)
    return {tip: m if (m := median(l)) <= GUN_SN else 0.0 for tip, l in sure.items()}


def _bakim_araliklari(kayitlar: list[dict]) -> dict[str, list[tuple[float, float]]]:
    """Ekipman → sıralı, ayrık planlı bakımlar: (başlangıç, bakımın bittiği an).
    - Bitişi yazılmamış ya da hem 1 günü hem olağanın BAKIM_KATI katını aşan kayıt (kapatılması unutulmuş) olağan süre kadar sayılır:
      günlerce açık kalan kayıt, bakımdan sonraki arızaları biten döngüye çekip uydurma aşınma çıkarıyordu. 1 gün sınırı, çoğu kısa
      olan bakımların arasındaki gerçek uzun bakımı (yıllık, 8-16 saat) korur.
    - Çakışan, bitişik ya da arası olağan bir bakımdan kısa olan kayıtlar tek bakımdır (aynı iş iki kez ya da iki parça girilmiş);
      yoksa aradaki birkaç dakika ayrı döngü olur, içindeki arıza "erken" sayılır."""
    olagan = _olagan_bakim(kayitlar)
    ham: dict[str, list[tuple[float, float, float]]] = defaultdict(list)
    for k in kayitlar:
        if k["kayip"]["kod"] == "planli":
            bas, son, o = zaman(k["baslangic"]), _bitis(k), olagan.get(k["ekipman"].get("tip"), 0.0)
            if son is None or son - bas > max(BAKIM_KATI * o, GUN_SN):
                son = bas + o
            ham[k["ekipman"]["kod"]].append((bas, max(bas, son), o))
    sonuc: dict[str, list[tuple[float, float]]] = {}
    for e, l in ham.items():
        birlesik: list[tuple[float, float]] = []
        for bas, son, o in sorted(l):
            if birlesik and bas <= birlesik[-1][1] + o:
                birlesik[-1] = (birlesik[-1][0], max(birlesik[-1][1], son))
            else:
                birlesik.append((bas, son))
        sonuc[e] = birlesik
    return sonuc


def donguler(kayitlar: list[dict], ekipman_tipleri: dict[str, str], analiz_ani: float,
             saat: Callable[[str, float], float] | None = None,
             bitis: dict[str, float] | None = None) -> dict[tuple[str, str], list[tuple[float, list[float]]]]:
    """(tip, arıza türü) → döngüler. Tip içindeki bütün ekipmanların döngüleri birleştirilir (ortak β, η).
    saat verilmezse takvim (gün), verilirse kullanım ekseni: saat(ekipman, an) o ana kadar çalışılan saat.
    bitis: hizmetten çıkan ekipmanın son günü (izlem_bitisi); son döngü orada kesilir, hurdada geçen süre "arızasız" sayılmaz."""
    olc = (lambda e, an: an / GUN_SN) if saat is None else saat
    bakimlar = _bakim_araliklari(kayitlar)
    arizalar: dict[str, list[tuple[str, float]]] = defaultdict(list)
    turler: dict[str, set[str]] = defaultdict(set)
    for k in kayitlar:
        e = k["ekipman"]["kod"]
        if k["kayip"]["kod"] != "planli":
            arizalar[e].append((k["tur"]["kod"], zaman(k["baslangic"])))
            turler[ekipman_tipleri.get(e, "?")].add(k["tur"]["kod"])
    sonuc: dict[tuple[str, str], list[tuple[float, list[float]]]] = defaultdict(list)
    for e, tip in ekipman_tipleri.items():
        b = bakimlar.get(e, [])
        for i, (bas, bakim_sonu) in enumerate(b):
            bit = b[i + 1][0] if i + 1 < len(b) else min(analiz_ani, (bitis or {}).get(e, analiz_ani))
            if bit <= bas:
                continue
            if saat is not None and e not in getattr(saat, "_e", {e: 1}):
                continue
            o_bas = olc(e, bas)
            T = olc(e, bit) - o_bas
            if T <= 0:
                continue
            # Döngüyü bitiren bakım sürerken bulunan arıza da bu döngünündür (son döngüyü bitiren bakım yok)
            dahil = b[i + 1][1] if i + 1 < len(b) else bit
            for tur in turler.get(tip, ()):
                ts = [min(T, max(0.0, olc(e, an) - o_bas)) for t, an in arizalar.get(e, []) if t == tur and bakim_sonu < an <= dahil]
                sonuc[(tip, tur)].append((T, ts))
    return dict(sonuc)


def izlem_bitisi(kayitlar: list[dict], ekipmanlar: list[dict]) -> dict[str, float]:
    """Pasif (hurda, satılmış) ekipman → izlemin bittiği an: pasife alındığı gün biliniyorsa o, yoksa son kaydı.
    23 Aralık 2026: iki hurda forklift bir yıl "arızasız çalışmış" sayılınca bakım önerisi 52 günden 180 güne çıkıyordu."""
    pasif = {e["kod"]: e.get("pasifTarih") for e in ekipmanlar if e.get("pasif")}
    son = {kod: zaman(t) for kod, t in pasif.items() if t}
    for k in kayitlar:
        kod = k["ekipman"]["kod"]
        if kod in pasif and not pasif[kod]:
            son[kod] = max(son.get(kod, 0.0), zaman(k.get("bitis") or k["baslangic"]))
    return son


def dongu_disi(kayitlar: list[dict], ekipman_tipleri: dict[str, str], analiz_ani: float) -> dict[tuple[str, str], int]:
    """(tip, arıza türü) → bakım döngülerine girmeyen arıza sayısı: ekipmanın ilk planlı bakımından önceki, o bakım sürerken
    bulunan ya da hiç bakımı olmayan ekipmandaki arızalar. Yöntem (bakım döngüsü başına minimal onarım) bunları sayamaz; Arıza Defteri sayar.
    Fark ekranda yazılsın diye ayrıca verilir (19 Aralık 2026 kararı: "47 arıza (2'si ilk bakımdan önce, hesaba girmedi)")."""
    ilk = {e: b[0][1] for e, b in _bakim_araliklari(kayitlar).items() if b[0][0] < analiz_ani}
    sonuc: dict[tuple[str, str], int] = defaultdict(int)
    for k in kayitlar:
        e = k["ekipman"]["kod"]
        if k["kayip"]["kod"] == "planli" or e not in ekipman_tipleri:
            continue
        an = zaman(k["baslangic"])
        # donguler() ile aynı sınır: döngü (bakımın bitişi, sonraki bakımın bitişi] aralığıdır, ilk bakım bitmeden bulunan arıza da dışarıda
        if e not in ilk or an <= ilk[e] or an > analiz_ani:
            sonuc[(ekipman_tipleri[e], k["tur"]["kod"])] += 1
    return dict(sonuc)


def _bitis(k: dict) -> float | None:
    """Kaydın bitişi (sn). Açık kayıt None; bitis alanı yoksa başlangıç + süre."""
    if k.get("bitis"):
        return zaman(k["bitis"])
    if k.get("sure_dk") is not None and k.get("durum") != "acik":
        return zaman(k["baslangic"]) + k["sure_dk"] * 60
    return None


def cakisanlari_birlestir(kayitlar: list[dict]) -> list[dict]:
    """Arıza Defteri'nin sayım kuralı (src/cekirdek/analiz.js cakisanlariBirlestir, 18 Aralık 2026): aynı ekipmanda aynı
    türden, öncekisi sürerken açılan kayıt ayrı arıza değildir; küme ilk kaydın başlangıcından son bitişe tek arıza sayılır.
    İptal edilen kayıt (durum: iptal) hiç sayılmaz. Planlı bakım birleştirilmez. Sıra ve öteki kayıtlar değişmez."""
    gecerli = [k for k in kayitlar if k.get("durum") != "iptal" and not k.get("iptal")]
    sirali = sorted((k for k in gecerli if k["kayip"]["kod"] != "planli"), key=lambda k: (zaman(k["baslangic"]), str(k.get("id", ""))))
    son: dict[str, dict] = {}
    kume_bas: dict[int, dict] = {}
    katilan: set[int] = set()
    for k in sirali:
        a = f'{k["ekipman"]["kod"]}|{k["tur"]["kod"]}'
        c, bas, bit = son.get(a), zaman(k["baslangic"]), _bitis(k)
        if c and (c["bit"] is None or bas < c["bit"]):
            c["uyeler"].append(k)
            c["bit"] = None if c["bit"] is None or bit is None else max(c["bit"], bit)
            katilan.add(id(k))
            continue
        yeni = {"bas": bas, "bit": bit, "uyeler": [k]}
        son[a] = yeni
        kume_bas[id(k)] = yeni
    if not katilan:
        return gecerli
    sonuc = []
    for k in gecerli:
        if id(k) in katilan:
            continue
        c = kume_bas.get(id(k))
        if not c or len(c["uyeler"]) == 1:
            sonuc.append(k)
            continue
        sure = None if c["bit"] is None else max(1, round((c["bit"] - c["bas"]) / 60))
        sonuc.append({**k, "sure_dk": sure, "birlesen": [x.get("id") for x in c["uyeler"][1:]]})
    return sonuc


def ortalama_sureler(kayitlar: list[dict]) -> tuple[dict[str, float], dict[str, float]]:
    """Arıza türü başına ve (planlı bakım için) ekipman tipi başına ortalama duruş dakikası (yalnız kapanmış kayıtlar)."""
    tur_t: dict[str, list[int]] = defaultdict(list)
    bakim_t: dict[str, list[int]] = defaultdict(list)
    for k in kayitlar:
        if k.get("sure_dk") is None:
            continue
        if k["kayip"]["kod"] == "planli":
            bakim_t[k["ekipman"]["tip"]].append(k["sure_dk"])
        else:
            tur_t[k["tur"]["kod"]].append(k["sure_dk"])
    ort = lambda d: {a: sum(v) / len(v) for a, v in d.items() if v}  # noqa: E731
    return ort(tur_t), ort(bakim_t)
