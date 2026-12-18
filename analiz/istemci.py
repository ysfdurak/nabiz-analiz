"""Arıza Defteri istemcisi: ana veriler ve ekipman başına kayıtlar (zaman aşımıyla, sunucudan sunucuya)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import httpx

TR = timezone(timedelta(hours=3))
SAYFA = 2000          # Arıza Defteri'nin /v1/arizalar üst sınırı
PENCERE_GUN = 90      # liste kesilirse ekipman bu uzunlukta pencerelerle okunur


class DisServisHatasi(Exception):
    pass


class AnaKaynak:
    def __init__(self, url: str, istemci: httpx.Client | None = None, zaman_asimi: float = 10.0):
        self.kok = url.rstrip("/")
        self.istemci = istemci or httpx.Client(timeout=zaman_asimi, headers={"accept": "application/json"})

    def _al(self, yol: str, **params) -> dict:
        try:
            y = self.istemci.get(self.kok + yol, params=params)
        except httpx.HTTPError as h:
            raise DisServisHatasi(f"Arıza Defteri'ne ulaşılamadı ({type(h).__name__}).") from h
        if y.status_code != 200:
            raise DisServisHatasi(f"Arıza Defteri {y.status_code} döndü.")
        return y.json()

    def ana_veriler(self) -> dict:
        return self._al("/v1/ana-veriler")

    def kayitlar(self, gun: int, ekipmanlar: list[str], bugun: date | None = None) -> list[dict]:
        """Ekipman başına çekilir. Arıza Defteri listeyi yeniden eskiye 2000 kayıtta keser ve bunu devamiVar ile söyler;
        kesilen liste en eski döngüleri arızasız gösterir, β ve aralık sessizce bozulur. Bu yüzden kesilirse ekipman 90 günlük
        pencerelerle yeniden okunur; bir pencere de sığmazsa analiz eksik veriyle yapılmaz, hata söylenir."""
        hepsi: list[dict] = []
        for e in ekipmanlar:
            y = self._al("/v1/arizalar", gun=gun, ekipman=e, limit=SAYFA)
            hepsi += self._pencereli(gun, e, bugun) if y.get("devamiVar") else y["kayitlar"]
        return hepsi

    def _pencereli(self, gun: int, ekipman: str, bugun: date | None) -> list[dict]:
        son = bugun or datetime.now(TR).date()
        bas, out = son - timedelta(days=gun - 1), []
        while bas <= son:
            bit = min(son, bas + timedelta(days=PENCERE_GUN - 1))
            y = self._al("/v1/arizalar", bas=bas.isoformat(), bit=bit.isoformat(), ekipman=ekipman, limit=SAYFA)
            if y.get("devamiVar"):
                raise DisServisHatasi(f"{ekipman}: {bas}–{bit} arasında {y.get('toplam')} kayıt var, bir istekte en çok {SAYFA}; "
                                      "analiz eksik veriyle yapılmadı.")
            out += y["kayitlar"]
            bas = bit + timedelta(days=1)
        return out

    def uretim(self, gun: int, ekipmanlar: list[str]) -> list[dict]:
        """Vardiya üretimi (planli_dk: ekipmanın o vardiyada kullanıldığı süre). Kullanım ekseni için."""
        hepsi: list[dict] = []
        for e in ekipmanlar:
            hepsi += self._al("/v1/uretim", gun=gun, ekipman=e)["satirlar"]
        return hepsi
