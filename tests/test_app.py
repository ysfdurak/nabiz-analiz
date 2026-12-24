"""HTTP: başlıklar, hız sınırı, MCP anahtarı, dış servis hatası, kapalı belgeler."""
import json

import pytest
from fastapi.testclient import TestClient

from analiz.app import olustur
from analiz.config import yukle
from analiz.servis import Analizci

MCP = "m" * 40


def istemci(ornek, sahte_kaynak, ag=True, **env):
    a = yukle({"ARIZA_DEFTERI_URL": "http://ariza-defteri:8080", "MCP_ENABLED": "true", "MCP_ANAHTARLARI": MCP, **env})
    assert a.hatalar == []
    kaynak = sahte_kaynak(ornek, ag)
    return TestClient(olustur(a, Analizci(kaynak, saat=lambda: ornek["analizAni"]))), kaynak


def test_okuma_ve_basliklar(ornek, sahte_kaynak):
    c, _ = istemci(ornek, sahte_kaynak)
    with c:
        r = c.get("/v1/guvenilirlik?tip=reach_truck")
        assert r.status_code == 200
        assert {t["tip"] for t in r.json()["turler"]} == {"reach_truck"}
        for b in ("content-security-policy", "x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy"):
            assert b in r.headers
        assert r.headers["content-security-policy"].startswith("default-src 'none'")
        assert c.get("/v1/tur/RT-MAS").json()["sinif"] == "asinma"
        assert c.get("/v1/tur/YOK-1").status_code == 404
        assert c.get("/v1/guvenilirlik?tip=uzay").status_code == 400
        assert c.get("/v1/ozet").json()["siniflar"]["asinma"] >= 3  # gerçek sıklıkta (surum 6) 3 yılda 4 aşınan tür görünür
        for yol in ("/docs", "/redoc", "/openapi.json"):
            assert c.get(yol).status_code == 404


def test_dis_servis_yoksa_503_ve_ayrinti_sizmaz(ornek, sahte_kaynak):
    c, _ = istemci(ornek, sahte_kaynak, ag=False)
    with c:
        r = c.get("/v1/ozet")
        assert r.status_code == 503
        assert "Traceback" not in r.text


def test_rapor_onbellekte(ornek, sahte_kaynak):
    c, k = istemci(ornek, sahte_kaynak)
    with c:
        for _ in range(5):
            c.get("/v1/ozet")
        assert k.cagri == 1


def test_hiz_siniri(ornek, sahte_kaynak):
    c, _ = istemci(ornek, sahte_kaynak, DAKIKALIK_ISTEK="5")
    with c:
        kodlar = [c.get("/v1/durum").status_code for _ in range(7)]
        assert kodlar[-2:] == [429, 429]
        assert c.get("/healthz").status_code == 200
        # Sahte X-Forwarded-For dışarıdan gelirse sınır atlatılamaz (TestClient 'testclient' adresinden gelir: özel ağ değil)
        assert c.get("/v1/durum", headers={"x-forwarded-for": "1.2.3.4"}).status_code == 429


def test_ipv6_blogunda_adres_degistirerek_sinir_asilamaz(ornek, sahte_kaynak, monkeypatch):
    """DIY-02: tek bağlantı bütün bir /64 bloğu alır; her istekte yeni adres sınırı sıfırlamamalı."""
    from fastapi.testclient import TestClient
    c, _ = istemci(ornek, sahte_kaynak, DAKIKALIK_ISTEK="5")
    c = TestClient(c.app, client=("172.18.0.2", 1))   # ters vekil: gerçek adres X-Forwarded-For'dan okunur
    with c:
        kodlar = [c.get("/v1/durum", headers={"x-forwarded-for": f"2001:db8:1:2::{i:x}"}).status_code for i in range(1, 8)]
        assert kodlar[-2:] == [429, 429], kodlar
        assert c.get("/v1/durum", headers={"x-forwarded-for": "2001:db8:1:3::1"}).status_code == 200


def test_mcp(ornek, sahte_kaynak):
    c, _ = istemci(ornek, sahte_kaynak)
    h = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
    with c:
        assert c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=h).status_code == 401
        assert c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={**h, "authorization": "Bearer " + "y" * 40}).status_code == 401
        hh = {**h, "authorization": f"Bearer {MCP}"}
        c.post("/mcp", json={"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}, headers=hh)
        r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=hh)
        assert r.status_code == 200, r.text
        araclar = r.json()["result"]["tools"]
        assert sorted(a["name"] for a in araclar) == ["ariza_turleri", "ariza_turu", "guvenilirlik_ozeti"]
        assert all(a["annotations"]["readOnlyHint"] for a in araclar)
        # Tanınmayan alan her araçta reddedilir (MCP turu, 24 Aralık 2026)
        for a in r.json()["result"]["tools"]:
            y = c.post("/mcp", json={"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": a["name"], "arguments": {"boyle_bir_alan_yok": 1}}}, headers=hh).text
            assert "boyle_bir_alan_yok" in y and '"isError":true' in y.replace(" ", ""), y
        r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "ariza_turu", "arguments": {"kod": "RT-MAS"}}}, headers=hh)
        assert "asinma" in r.text
        assert c.get("/mcp", headers=hh).status_code == 405


def test_mcp_hata_iletisi_ve_tip_suzgeci(ornek, sahte_kaynak):
    """MCP turu 4c: yanlış kod nedeniyle döner (önce yalnız "Error executing tool"), küçük harf kod çalışır,
    tip adı katlanır ve tanınmayan tip sessizce boş liste değil, geçerli tiplerle hata olur."""
    c, kaynak = istemci(ornek, sahte_kaynak)
    hh = {"accept": "application/json, text/event-stream", "content-type": "application/json", "authorization": f"Bearer {MCP}"}

    def cagir(ad, arg):
        r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": ad, "arguments": arg}}, headers=hh)
        assert r.status_code == 200, r.text
        return r.json()["result"]

    def veri(ad, arg):
        y = cagir(ad, arg)
        assert not y.get("isError"), y
        return json.loads(y["content"][0]["text"])

    with c:
        assert veri("ariza_turu", {"kod": "rt-mas"})["sinif"] == "asinma"
        yok = cagir("ariza_turu", {"kod": "YOK-1"})
        assert yok["isError"] and "raporda yok" in yok["content"][0]["text"] and "ariza_turleri" in yok["content"][0]["text"]
        tum = len(veri("ariza_turleri", {})["turler"])
        rt = veri("ariza_turleri", {"tip": "reach_truck"})["turler"]
        assert 0 < len(rt) < tum
        for yazim in ("Reach Truck", "reach-truck", "REACH_TRUCK"):
            assert veri("ariza_turleri", {"tip": yazim})["turler"] == rt, yazim
        assert len(veri("ariza_turleri", {"tip": "Konveyör"})["turler"]) > 0
        bilinmeyen = cagir("ariza_turleri", {"tip": "uzay"})
        assert bilinmeyen["isError"] and "Geçerli tipler" in bilinmeyen["content"][0]["text"] and "reach_truck" in bilinmeyen["content"][0]["text"]


def test_mcp_kapali_ve_ayar_hatalari(ornek, sahte_kaynak):
    assert yukle({}).hatalar
    assert yukle({"ARIZA_DEFTERI_URL": "http://x", "MCP_ENABLED": "true"}).hatalar
    assert yukle({"ARIZA_DEFTERI_URL": "http://x", "MCP_ANAHTARLARI": "kisa"}).hatalar
    c, _ = istemci(ornek, sahte_kaynak, MCP_ENABLED="false")
    with c:
        assert c.post("/mcp", json={}).status_code == 404
