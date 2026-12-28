# Nabız Analiz: kurumda kurulum (Docker)

Nabız Analiz kurumun kendi sunucusunda Docker ile çalışan bir iç servistir. Arıza Defteri'nin kayıtlarını okur; her arıza türünün
aşınma mı rastgele mi olduğunu ve ekipman tipi başına bakım aralığı önerisini hesaplar. Kendi ekranı ve kalıcı verisi yoktur:
sonuçları Nabız'ın Bakım ekranında görünür.

> **Kısaca:** [Sürümler](https://github.com/ysfdurak/nabiz-analiz/releases) sayfasından `nabiz-analiz-<sürüm>-kurulum-kiti.zip`
> indirin → `.env.ornek`'i `.env` olarak kopyalayıp doldurun → `docker compose up -d` → Nabız'a adresini yazın. Dışarı açmayın.

**Tek başına kurmayın:** bu servis Arıza Defteri'ne ağdan ulaşmalı ve ekranı Nabız'dadır. Üçünü birlikte kuran tek kit
Nabız'ın kurulum kitindedir: [`bakim-seti/`](https://github.com/ysfdurak/nabiz/tree/main/kurulum/bakim-seti) → `bash kur.sh`. Aşağıdaki adımlar yalnız
ayrı sunucuda ya da var olan bir kuruluma eklerken gerekir; o durumda `ARIZA_DEFTERI_URL` sunucudan açılan gerçek adres olmalı
(ör. `https://ariza.kurum.local`), çünkü ayrı compose'ların kapları birbirini adıyla bulamaz.

## 1. Gerekenler

| Gereken | Not |
|---|---|
| Linux sunucu (ya da Windows Server + Docker) | 1 çekirdek, 512 MB bellek |
| Docker Engine 24+ ve Compose | `docker compose version` |
| Çalışan Arıza Defteri ve Nabız | Servis tek başına bir şey göstermez |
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
| `ANALIZ_SAAT_DILIMI` | Kurumun saat dilimi, ör. `Europe/London` (boşsa Türkiye). Arıza Defteri ve Nabız'daki değerin aynısı; tanınmayan ad yazılırsa servis başlamaz / Time zone of the organisation (default Turkey) |

**Kullanıcı hesabı yok:** Nabız uygulaması bu servisi iç ağdan çağırır.

## 4. Nabız'a bağlama (dışarı açılmaz)

Bu servise alan adı ve HTTPS gerekmez: onu yalnız Nabız sunucudan sunucuya çağırır, telefonlar ve tarayıcılar ona hiç gelmez.
Uygulama `127.0.0.1:8000` dinler.

- **Bakım setiyle kurduysanız** yapılacak bir şey yok; Nabız'ın `ANALIZ_URL` ayarı hazır gelir.
- **Ayrı kurduysanız** Nabız'ın `.env`'ine `ANALIZ_URL` yazın. Ayrı compose'ların kapları birbirini adıyla bulamaz: ikisini aynı
  Docker ağına alın (`docker network create bakim`, sonra `docker network connect bakim nabiz-analiz` ve
  `docker network connect bakim nabiz`) ve adresi `http://nabiz-analiz:8000` yazın.
  Kap yeniden oluşunca (güncelleme) bu bağ düşer, iki `connect` komutu yeniden çalıştırılır; bakım setinde bu dert yoktur.

Denemek için Nabız'da Bakım ekranını açın: "Bakım aralığı önerisi" bölümü görünüyorsa bağlantı tamamdır.

## 5. BT için: veri nerede, dışarıya ne gider?

| Soru | Cevap |
|---|---|
| Veri nerede? | Kalıcı veri yok. Rapor bellekte durur, saatte bir Arıza Defteri'nden yeniden hesaplanır. |
| Yedek | Gerekmez. Yedeklenecek kayıtlar Arıza Defteri'ndedir (onun kılavuzu, bölüm 5). |
| Dışarıya ne gider? | Yalnız tanımladığınız Arıza Defteri adresine (okuma). |
| Kap güvenliği | Kök dosya sistemi salt okunur, Linux yetkileri kapalı, yetki yükseltme yok, bellek ve süreç sınırlı (`compose.yml`). |
| Güncelleme | `.env`'de `SURUM`'u yeni sürüme yazın → `docker compose pull && docker compose up -d` (internetsiz: yeni imaj arşivini `docker load`). |
| Claude bağlantısı (MCP) | Varsayılan **kapalı** (`MCP_ENABLED=false`). Açılırsa erişim anahtarla; ayrıntı depodaki `docs/SUNUCU_KURULUMU.md`. Bakım seti kurulumunda gerekmez: Claude bu sonuçlara Nabız'ın kapısından ulaşır. |

Ayrıntılı sunucu notları: depodaki [docs/SUNUCU_KURULUMU.md](https://github.com/ysfdurak/nabiz-analiz/blob/main/docs/SUNUCU_KURULUMU.md).

## 6. Kullanıyorsanız haber verin (isteğe bağlı)

Uygulama kendiliğinden bildirim göndermez. Kurumunuzda kullanıyorsanız [bir e-posta](mailto:iletisim@ysfdurak.com?subject=Nabız%20Analiz%20kurumda%20kullan%C4%B1l%C4%B1yor)
bizi sevindirir ve güvenlik güncellemelerinden haberdar olmanızı sağlar.

## 7. Lisans

PolyForm Shield 1.0.0: kişisel, okul ve kurum içi kullanım ücretsizdir ve izin gerektirmez; satış ve rakip ürün yazılı
izne bağlıdır (`LICENSE.md`).

---

## English summary

Nabız Analiz is an internal service that runs on your own server with Docker. It reads failure records from Arıza Defteri, keeps no
data of its own and has no screen: results appear on Nabız's Maintenance screen. Download the install kit
from [Releases](https://github.com/ysfdurak/nabiz-analiz/releases), copy `.env.ornek` to `.env` and fill in the required
settings, then `docker compose up -d` and set `ANALIZ_URL` in Nabız. Do not expose it: only Nabız calls it (it listens on `127.0.0.1:8000`).
No internet needed: load the image archive with `docker load`. Each release is smoke-tested in CI in a container with
no network, a read-only root and no Linux capabilities. MCP (Claude connection) is off by default. Nothing is sent out
unless you configure it. Licence: PolyForm Shield 1.0.0 (free for personal, school and internal use).
