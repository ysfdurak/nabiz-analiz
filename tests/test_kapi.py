"""İş kapısı ve bağlantı emniyeti (analiz/kapi.py, ortak şablondan). Emanet'teki 503 uçurumunun (gece yük testi,
19-22 Aralık 2026) türdeşi: limit_concurrency=64 boştaki keep-alive bağlantılarını da saydığı için 64 bağlantıdan
sonra sağlık denetimi dahil her istek 503 alıyordu. İlk test eski kodda kırmızı görüldü."""
import asyncio
import socket
import threading
import time
import urllib.error
import urllib.request

import uvicorn
from fastapi.testclient import TestClient

from analiz import kapi
from analiz.app import olustur
from analiz.config import yukle
from analiz.servis import Analizci


def _uygulama(ornek, sahte_kaynak):
    a = yukle({"ARIZA_DEFTERI_URL": "http://ariza-defteri:8080"})
    assert a.hatalar == []
    return olustur(a, Analizci(sahte_kaynak(ornek), saat=lambda: ornek["analizAni"]))


def _bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _durum(url, zaman_asimi=10):
    try:
        with urllib.request.urlopen(url, timeout=zaman_asimi) as y:
            y.read()
            return y.status
    except urllib.error.HTTPError as h:
        return h.code
    except OSError:
        return None


def test_bostaki_baglantilar_503_doldurmaz(ornek, sahte_kaynak):
    port = _bos_port()
    sunucu = uvicorn.Server(uvicorn.Config(_uygulama(ornek, sahte_kaynak), host="127.0.0.1", port=port,
                                           log_level="warning", limit_concurrency=kapi.baglanti_siniri()))
    t = threading.Thread(target=sunucu.run, daemon=True)
    t.start()
    for _ in range(200):
        if sunucu.started:
            break
        time.sleep(0.05)
    bostakiler = []
    try:
        for _ in range(150):   # eski sınır 64 bağlantıydı
            bostakiler.append(socket.create_connection(("127.0.0.1", port)))
        time.sleep(0.3)
        assert _durum(f"http://127.0.0.1:{port}/healthz") == 200
        assert _durum(f"http://127.0.0.1:{port}/v1/guvenilirlik?tip=reach_truck") == 200
    finally:
        for b in bostakiler:
            b.close()
        sunucu.should_exit = True
        t.join(10)


def test_sirasi_dolan_istek_503_alir_saglik_beklemez(ornek, sahte_kaynak):
    uygulama = _uygulama(ornek, sahte_kaynak)
    uygulama.is_kapisi.sinir, uygulama.is_kapisi.bekleme = 1, 0.2
    with TestClient(uygulama) as c:
        async def doldur():   # kapıdaki tek yeri tut
            await uygulama.is_kapisi.gir()
        c.portal.call(doldur)
        r = c.get("/v1/ozet")
        assert r.status_code == 503 and r.headers.get("retry-after") == "5"
        assert c.get("/healthz").status_code == 200
        c.portal.call(uygulama.is_kapisi.cik)
        assert c.get("/v1/ozet").status_code == 200


def test_kapi_sirada_bekler_bosalinca_girer():
    async def dene():
        k = kapi.Kapi(1, 0.2)
        assert await k.gir()
        assert not await k.gir()
        k.cik()
        assert await k.gir() and k.bekleyen == 0
    asyncio.run(dene())


def test_baglanti_siniri():
    assert kapi.baglanti_siniri({}) > 200
    assert kapi.baglanti_siniri({"BAGLANTI_SINIRI": "64"}) > 200
