"""Hoyrat istemci: bu serviste ekran yok, o yüzden ortak hoyrat testinin (ysfdurak.com/sablonlar/ekran-testleri) karşılığı uçlara
absürt istektir. Hızlı olduğu için haftada bir değil her PR'da koşar. Beklenen: anlaşılır ret (4xx), iç ayrıntı sızmaması, 5xx olmaması."""
import asyncio
import json
import random
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import pytest
from test_app import MCP, istemci

ABSURT = ["W" * 600, "çok uzun yazı " * 1400, "👩‍👩‍👧‍👦🏴‍☠️\u202eters", '"><img src=x onerror=alert(1)>', "'; DROP TABLE x;--", "${7*7}{{7*7}}", "%00", "\n\r\t",
          "../../etc/passwd", "1e308", "-999999999", "NaN", "null", " ", "RT-MAS\u0000"]


def saglam(r, izinli=(200, 400, 404, 405, 406, 413, 415, 422)):
    assert r.status_code in izinli, (r.status_code, r.text[:200])
    assert "Traceback" not in r.text and 'File "' not in r.text
    assert "content-security-policy" in r.headers


@pytest.mark.parametrize("deger", ABSURT)
def test_absurt_deger(ornek, sahte_kaynak, deger):
    c, _ = istemci(ornek, sahte_kaynak, DAKIKALIK_ISTEK="100000")
    with c:
        saglam(c.get("/v1/guvenilirlik", params={"tip": deger}))
        saglam(c.get("/v1/tur/" + quote(deger, safe="")))
        saglam(c.request("POST", "/v1/ozet", content=deger.encode()))
        assert c.get("/v1/ozet").status_code == 200   # sonraki kullanıcı etkilenmez


def ham_istek(uygulama, yol, basliklar):
    """TestClient başlığı UTF-8'e çevirip gönderir; sunucuya gelen ham bayt ancak ASGI katmanında denenir."""
    async def calis():
        gelen = []

        async def al():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def gonder(m):
            gelen.append(m)
        await uygulama({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "path": yol, "raw_path": yol.encode(),
                        "query_string": b"", "root_path": "", "headers": basliklar, "client": ("10.0.0.5", 1), "server": ("x", 80)}, al, gonder)
        return gelen[0]["status"]
    return asyncio.run(calis())


@pytest.mark.parametrize("ad", ["authorization", "x-forwarded-for", "x-dil", "user-agent", "cookie"])
def test_utf8_olmayan_baslik(ornek, sahte_kaynak, ad):
    """UTF-8 olmayan başlık baytı (eski istemci, tarayıcı eklentisi, saldırı aracı) 500 üretmez."""
    c, _ = istemci(ornek, sahte_kaynak)
    for deger in (b"\xff\xfe\xe7", b"Bearer \xff\xfe", b"," * 5000):
        assert ham_istek(c.app, "/v1/ozet", [(ad.encode(), deger)]) == 200
        assert ham_istek(c.app, "/mcp", [(ad.encode(), deger)]) in (401, 404)


def test_mcp_absurt_govde(ornek, sahte_kaynak):
    c, _ = istemci(ornek, sahte_kaynak, DAKIKALIK_ISTEK="100000")
    bas = {"authorization": f"Bearer {MCP}", "content-type": "application/json", "accept": "application/json, text/event-stream"}
    arac = lambda ad, arg: json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": ad, "arguments": arg}})
    with c:
        for govde in ("", "null", "{", "[" * 20000, "[]", '{"jsonrpc":"2.0"}', json.dumps({"a": "W" * 60000}), "x" * 200_000,
                      *(arac("ariza_turu", {"kod": x}) for x in ABSURT), *(arac("ariza_turleri", {"tip": x}) for x in ABSURT),
                      arac("ariza_turu", {}), arac("ariza_turu", {"kod": {"a": [1]}}), arac("yok_boyle", {})):
            saglam(c.post("/mcp", content=govde.encode(), headers=bas), (200, 202, 400, 404, 406, 413, 415, 422))


def test_es_zamanli_rastgele(ornek, sahte_kaynak):
    c, k = istemci(ornek, sahte_kaynak, DAKIKALIK_ISTEK="100000")
    r = random.Random(20261222)
    yollar = ["/v1/ozet", "/v1/durum", "/v1/guvenilirlik", "/v1/tur/RT-MAS", *("/v1/tur/" + quote(x[:50], safe="") for x in ABSURT)]
    with c, ThreadPoolExecutor(8) as p:
        for y in p.map(lambda _: c.get(r.choice(yollar)), range(200)):
            saglam(y)
    assert k.cagri <= 8   # aynı anda gelen ilk istekler dışında rapor yeniden hesaplanmaz
