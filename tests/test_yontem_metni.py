"""Nabız bu cümleyi kendi kataloğundan çevirir (nabiz `i18n.json` ve `web/i18n-en.js`). 0.2.1'de metin değişti, katalog
değişmedi: İngilizce ekranda Türkçe göründü. Metni değiştireceksen önce Nabız kataloğuna ekle, sonra buradaki kopyayı güncelle."""
from pathlib import Path

NABIZDAKI = (
    "Güç yasası süreci (Crow-AMSAA), bakım döngüsü başına minimal onarım; β için %90 aralık (profil olabilirlik ve Crow "
    "koşullu aralığının birleşimi; ekipmanlar farklı hızda bozulsa da geçerli). Bakım aralığı: periyodik bakım + minimal "
    "onarım maliyet oranı (Barlow-Hunter), maliyet birimi duruş dakikası; plansız duruş planlıdan "
)


def test_yontem_metni_nabiz_katalogundakiyle_ayni():
    kaynak = (Path(__file__).parents[1] / "analiz" / "servis.py").read_text(encoding="utf-8")
    assert f'"yontem": "{NABIZDAKI}"' in kaynak, __doc__
