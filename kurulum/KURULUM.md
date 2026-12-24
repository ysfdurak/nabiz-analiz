# Nabız Analiz: kurumda kurulum (Docker)

Nabız Analiz kurumun kendi sunucusunda Docker ile çalışır; veri kurum ağında, `/data` biriminde kalır. Arıza Defteri verisinden MTBF, MTTR ve plansız duruş analizleri (Python servisi).

> **Kısaca:** [Sürümler](https://github.com/ysfdurak/nabiz-analiz/releases) sayfasından `nabiz-analiz-<sürüm>-kurulum-kiti.zip`
> indirin → `.env.ornek`'i `.env` olarak kopyalayıp doldurun → `docker compose up -d` → önüne HTTPS veren ters vekil koyun.

**Tek başına kurmayın:** bu servis Arıza Defteri'ne ağdan ulaşmalı ve ekranı Nabız'dadır. Üçünü birlikte kuran tek kit
Nabız'ın kurulum kitindedir: [`bakim-seti/`](https://github.com/ysfdurak/nabiz/tree/main/kurulum/bakim-seti) → `bash kur.sh`. Aşağıdaki adımlar yalnız
ayrı sunucuda ya da var olan bir kuruluma eklerken gerekir; o durumda `ARIZA_DEFTERI_URL` sunucudan açılan gerçek adres olmalı
(ör. `https://ariza.kurum.local`), çünkü ayrı compose'ların kapları birbirini adıyla bulamaz.

## 1. Gerekenler

| Gereken | Not |
|---|---|
| Linux sunucu (ya da Windows Server + Docker) | 1 çekirdek, 512 MB bellek |
| Docker Engine 24+ ve Compose | `docker compose version` |
| HTTPS veren ters vekil | Caddy, nginx ya da IIS (ARR). Uygulama yalnız `127.0.0.1:8000` dinler. |
| İnternet | **Gerekmez.** İnternetsiz sunucuda imaj arşivi kullanılır (aşağıda). |

## 2. Paketi indirip doğrulayın

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
unzip nabiz-analiz-<sürüm>-kurulum-kiti.zip && cd nabiz-analiz-<sürüm>-kurulum-kiti
```

**İnternetsiz sunucu:** imajı arşivden yükleyin; compose aynı adı bulur ve dışarıdan çekmez.

```bash
gunzip -c nabiz-analiz-<sürüm>-docker-imaji.tar.gz | docker load
```

## 3. Ayarlar ve çalıştırma

```bash
cp .env.ornek .env
nano .env        # aşağıdaki tablodaki zorunlu alanlar
docker compose up -d
docker compose ps            # "healthy" görünmeli
curl -s http://127.0.0.1:8000/healthz
```

| Ayar | Ne yazılır |
|---|---|
| `ARIZA_DEFTERI_URL` | Arıza Defteri'nin bu kaptan ulaşılan adresi (ayrı kurulumda `https://ariza.kurum.local`; bakım setinde `http://ariza-defteri:8080`) |
| `ANALIZ_GUN` | Geriye kaç günlük veri (varsayılan 1095) |

**Kullanıcı hesabı yok:** Nabız uygulaması bu servisi iç ağdan çağırır.

## 4. HTTPS (ters vekil)

```caddy
# Caddyfile örneği
nabiz.kurum.local {
    reverse_proxy 127.0.0.1:8000
}
```

nginx'te `proxy_pass http://127.0.0.1:8000;` ile `proxy_set_header Host $host; proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-For $remote_addr;` satırları yeter; sonuncusu olmazsa bütün çalışanlar tek adres görünür. `APP_URL` bu adresle aynı olmalı (çerezler buna göre `Secure` olur).

## 5. BT için: veri nerede, dışarıya ne gider?

| Soru | Cevap |
|---|---|
| Veri nerede? | `/data` Docker biriminde (kalıcı veri tutmaz; her istekte Arıza Defteri'nden okur). |
| Yedek | Birimi yedekleyin: `docker run --rm -v nabiz-analiz_veri:/v -v $PWD:/y alpine tar czf /y/nabiz-yedek.tgz -C /v .` |
| Dışarıya ne gider? | Yalnız tanımladığınız Arıza Defteri adresine (okuma). |
| Kap güvenliği | Kök dosya sistemi salt okunur, Linux yetkileri kapalı, yetki yükseltme yok, bellek ve süreç sınırlı (`compose.yml`). |
| Güncelleme | `.env`'de `SURUM`'u yeni sürüme yazın → `docker compose pull && docker compose up -d` (internetsiz: yeni imaj arşivini `docker load`). Veri birimi korunur. |
| Claude bağlantısı (MCP) | Varsayılan **kapalı** (`MCP_ENABLED=false`). Açılırsa erişim anahtarla; ayrıntı depodaki `docs/MCP.md`. |

Ayrıntılı sunucu notları ve kurum hesabıyla giriş (OIDC): depodaki [docs/SUNUCU_KURULUMU.md](https://github.com/ysfdurak/nabiz-analiz/blob/main/docs/SUNUCU_KURULUMU.md).

## 6. Kullanıyorsanız haber verin (isteğe bağlı)

Uygulama kendiliğinden bildirim göndermez. Kurumunuzda kullanıyorsanız [bir e-posta](mailto:iletisim@ysfdurak.com?subject=Nabız%20Analiz%20kurumda%20kullan%C4%B1l%C4%B1yor)
bizi sevindirir ve güvenlik güncellemelerinden haberdar olmanızı sağlar.

## 7. Lisans

PolyForm Shield 1.0.0: kişisel, okul ve kurum içi kullanım ücretsizdir ve izin gerektirmez; satış ve rakip ürün yazılı
izne bağlıdır (`LICENSE.md`).

---

## English summary

Nabız Analiz runs on your own server with Docker; data stays in the `/data` volume on your network. Download the install kit
from [Releases](https://github.com/ysfdurak/nabiz-analiz/releases), copy `.env.ornek` to `.env` and fill in the required
settings, then `docker compose up -d` and put an HTTPS reverse proxy in front (the app listens on `127.0.0.1:8000`).
No internet needed: load the image archive with `docker load`. Each release is smoke-tested in CI in a container with
no network, a read-only root and no Linux capabilities. MCP (Claude connection) is off by default. Nothing is sent out
unless you configure it. Licence: PolyForm Shield 1.0.0 (free for personal, school and internal use).
