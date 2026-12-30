"""Ayarlar: ortam değişkenlerinden. Hatalar toplu döner; sunucu eksik ayarla başlamaz."""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

from .saat import dilim


def _sayi(env, ad, varsayilan, alt, ust, tam, hatalar):
    """Boşsa varsayılan. Okunamayan, sonsuz ya da sınır dışı değer sessizce değiştirilmez: hatalar'a yazılır, sunucu başlamaz
    (30 Aralık 2026: NaN 1'e, 'abc' ve '2,5' 2'ye, 50 10'a dönüyordu; bakım önerisi istenmeyen çarpanla hesaplanıyordu)."""
    ham = (env.get(ad) or "").strip()
    if not ham:
        return varsayilan
    try:
        v = int(ham) if tam else float(ham.replace(",", "."))
    except ValueError:
        v = math.nan
    if not (math.isfinite(v) and alt <= v <= ust):
        hatalar.append(f"{ad}: {alt} ile {ust} arasında {'tam sayı' if tam else 'sayı'} olmalı (yazılan: {ham[:40]}).")
        return varsayilan
    return v


def _adres_mi(url):
    """http(s) ve sunucu adı olan adres; "https://" ya da "http://:80" değil."""
    try:
        p = urlparse(url)
        p.port  # geçersiz bağlantı noktası burada ValueError verir
    except ValueError:
        return False
    return p.scheme in ("http", "https") and bool(p.hostname)


@dataclass
class Ayarlar:
    ariza_url: str
    gun: int
    plansiz_carpan: float
    dakikalik_istek: int
    mcp_acik: bool
    mcp_anahtarlari: list[str] = field(default_factory=list)
    hatalar: list[str] = field(default_factory=list)
    sentetik: bool = True  # SENTETIK=false: kurum kurulumu, veri gerçek (MCP talimatı buna göre)


def yukle(env=os.environ) -> Ayarlar:
    hatalar = []
    try:
        dilim(env.get("ANALIZ_SAAT_DILIMI"))
    except ValueError as h:
        hatalar.append(str(h))
    url = (env.get("ARIZA_DEFTERI_URL") or "").strip()
    if not _adres_mi(url):
        hatalar.append("ARIZA_DEFTERI_URL gerekli (ör. http://ariza-defteri:8080).")
    anahtarlar = [a.strip() for a in (env.get("MCP_ANAHTARLARI") or "").split(",") if a.strip()]
    if any(len(a) < 32 or not re.fullmatch(r"[A-Za-z0-9_-]+", a) for a in anahtarlar):
        hatalar.append("MCP_ANAHTARLARI: her anahtar en az 32 karakter, yalnız harf, rakam, tire, alt çizgi (openssl rand -hex 32).")
    mcp_acik = env.get("MCP_ENABLED") == "true"
    if mcp_acik and not anahtarlar:
        hatalar.append("MCP_ENABLED=true için MCP_ANAHTARLARI gerekli.")
    gun = _sayi(env, "ANALIZ_GUN", 1095, 90, 1100, True, hatalar)
    carpan = float(_sayi(env, "PLANSIZ_CARPAN", 2.0, 1, 10, False, hatalar))
    istek = min(1000, _sayi(env, "DAKIKALIK_ISTEK", 60, 5, 10**9, True, hatalar))  # yük testi sınırı kaldırmak için büyük sayı yazar; tavan 1000
    return Ayarlar(url, gun, carpan, istek, mcp_acik, anahtarlar, hatalar,
                   sentetik=env.get("SENTETIK") != "false")
