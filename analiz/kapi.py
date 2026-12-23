"""İş kapısı ve bağlantı emniyeti. Kaynak: ysfdurak.com/sablonlar/python-servis/servis/kapi.py

Neden (Emanet, gece yük testi 19-22 Aralık 2026; hata defteri "Boştaki bağlantılar 200'lük sınırı doldurdu"):
uvicorn'un `limit_concurrency` ayarı iş değil AÇIK BAĞLANTI sayar, boşta bekleyen keep-alive bağlantısı da sayılır.
Sınır dolunca sunucu sağlık denetimi dahil her isteği 503 ile geri çevirir; Emanet'te üç gece %5,8-11,1 hata verdi.
Ayrıca eşzamanlı (sync) uçlar iş parçacığı havuzunda çalışır; havuz dolunca hafif istekler de sıraya girer.

Bu modül: aynı anda işlenen istek GENEL_SINIR ile sınırlıdır, fazlası iş parçacığı tutmadan olay döngüsünde bekler;
BEKLEME_SN'den uzun bekleyen istek 503 alır. Sağlık denetimi kapıdan geçmez. uvicorn bağlantı sınırı yalnız emniyettir
(baglanti_siniri: en az 1000, açık dosya tavanının altında).

Ayarlar: ISTEK_ESZAMANLI (32), ISTEK_BEKLEME_SN (20), BAGLANTI_SINIRI (4000).
Test: tests/test_kapi.py. Bu dosya projeye aynen kopyalanır; değişiklik önce burada yapılır.
"""
from __future__ import annotations

import asyncio
import os

HAVUZ = 48          # iş parçacığı havuzu (anyio varsayılanı 40); ilk istekte kurulur (havuz_kur)
SAGLIGA_KALAN = 8   # kapıdaki işlerin hiçbir zaman kullanamadığı iş parçacığı


def _sayi(ortam, ad: str, varsayilan: int, en_az: int = 1) -> int:
    try:
        return max(en_az, int(ortam.get(ad) or varsayilan))
    except ValueError:
        return varsayilan


GENEL_SINIR = min(_sayi(os.environ, "ISTEK_ESZAMANLI", 32), HAVUZ - SAGLIGA_KALAN)
BEKLEME_SN = float(_sayi(os.environ, "ISTEK_BEKLEME_SN", 20))
YOGUN = '{"hata": "Sistem şu an çok yoğun. Birkaç saniye sonra yeniden dene."}'.encode()


class Kapi:
    """asyncio semaforu ve bekleme süresi. Semafor ilk kullanıldığı döngüye bağlanır (testte farklı döngüler)."""

    def __init__(self, sinir: int, bekleme: float):
        self.sinir, self.bekleme = sinir, bekleme
        self._sem: asyncio.Semaphore | None = None
        self._dongu = None
        self.bekleyen = 0

    def _semafor(self) -> asyncio.Semaphore:
        dongu = asyncio.get_running_loop()
        if self._sem is None or self._dongu is not dongu:
            self._sem, self._dongu = asyncio.Semaphore(self.sinir), dongu
        return self._sem

    async def gir(self) -> bool:
        sem = self._semafor()
        self.bekleyen += 1
        try:
            await asyncio.wait_for(sem.acquire(), timeout=self.bekleme)
            return True
        except asyncio.TimeoutError:
            return False
        finally:
            self.bekleyen -= 1

    def cik(self) -> None:
        if self._sem is not None:
            self._sem.release()


_havuz_kuruldu = False


def havuz_kur() -> None:
    """İş parçacığı havuzunu HAVUZ'a sabitler (olay döngüsü içinde, ilk istekte bir kez)."""
    global _havuz_kuruldu
    if not _havuz_kuruldu:
        import anyio.to_thread
        anyio.to_thread.current_default_thread_limiter().total_tokens = HAVUZ
        _havuz_kuruldu = True


async def kapidan(kapi: Kapi, uygulama, scope, receive, send, yanit) -> None:
    """İsteği kapıdan geçirir: yer açılınca uygulama çalışır, süre dolarsa yanit(send, 503, ...) döner."""
    havuz_kur()
    if not await kapi.gir():
        return await yanit(send, 503, YOGUN, [(b"retry-after", b"5")])
    try:
        return await uygulama(scope, receive, send)
    finally:
        kapi.cik()


def _tanitici_tavani() -> int:
    """Açık dosya sınırı; yumuşak sınır sert sınıra (en çok 65536) yükseltilir. resource yoksa (Windows) sınır yok."""
    try:
        import resource
    except ImportError:
        return 10 ** 6
    yumusak, sert = resource.getrlimit(resource.RLIMIT_NOFILE)
    hedef = 65536 if sert == resource.RLIM_INFINITY else min(sert, 65536)
    if yumusak != resource.RLIM_INFINITY and yumusak < hedef:
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (hedef, sert))
            yumusak = hedef
        except (ValueError, OSError):
            pass
    return 10 ** 6 if yumusak == resource.RLIM_INFINITY else yumusak


def baglanti_siniri(ortam=os.environ) -> int:
    """uvicorn limit_concurrency: en az 1000 (daha düşüğü boştaki bağlantılarla dolar), tanıtıcı tavanının altında."""
    return min(_sayi(ortam, "BAGLANTI_SINIRI", 4000, en_az=1000), _tanitici_tavani() - 200)
