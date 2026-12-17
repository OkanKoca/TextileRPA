# 10 · Hata tespit deneyi

[Ana sayfa](../README.md) · [Başarı ölçütleri](08-test-strategy.md) · [Deney kodu](../tests/detection.py)

**Robot 15 planlı hatanın 15’ini tespit etti.** Bu deneyde %95 hedefini geçti. Dört hatasız kontrolde yanlış alarm üretmedi.

> **17 Aralık 2026 güncellemesi** · Bankanın farklı yazdığı gönderen adı (`ECE ORNEK`) 15. planlı hata olarak eklendi. Önceki kod bu havaleyi görmüyor, siparişi uyarısız bekletiyordu. Yeni koşuda robot 15 hatanın 15'ini tespit etti ve ödemeyi personel onayına bıraktı. Dört hatasız kontrolde yanlış alarm yok. 19 test geçti · 24,06 saniye. Aşağıdaki tablo ve ölçüm 12 Aralık kaydıdır.

```mermaid
flowchart TB
    A[18 bağımsız vaka] --> B[14 planlı hata]
    A --> C[4 hatasız kontrol]
    B --> D[12 işlem incelemeye ayrıldı]
    B --> E[1 geçici kopuş düzeldi]
    B --> F[1 kalıcı kopuş güvenle durdu]
    C --> G[4 doğru sonuç · 0 yanlış alarm]
```

| Ölçüm | Gözlenen | Oran |
|---|---:|---:|
| Doğru uyarı veya hata kaydı | 14 / 14 | %100 |
| Beklenen güvenli davranış | 14 / 14 | %100 |
| Hatasız işlemde yanlış alarm | 0 / 4 | %0 |

## Robotun tepkisi

| Planlı durum | Vaka | Gözlenen davranış |
|---|---:|---|
| Eksik adres veya stok yokluğu | 2 | Fatura ve gönderi açmadan incelemeye ayırdı. |
| İki havale, iki sipariş adayı veya ödenmiş siparişte iptal | 3 | Eşleştirme ve iptal işlemini personele bıraktı. |
| Mevcut faturada hatalı tutar, adet veya ürün kodu | 3 | Faturayı değiştirmedi, kargoya geçmedi. |
| Ekranda farklı sipariş numarası, ödeme tutarı veya ERP ürün kodu | 3 | Hiçbir form göndermeden durdu. |
| Kargo ekranında farklı fatura numarası | 1 | Doğru faturayı ve hazırlık kaydını korudu. Gönderi açmadı. |
| Geçici bağlantı kesintisi | 1 | İlk yeniden denemede bağlandı. Tek fatura ve tek gönderi oluştu. |
| Kalıcı bağlantı kesintisi | 1 | Üç yeniden denemeden sonra teknik hata ve inceleme kaydı açtı. |

**Hatasız kontroller** kartla ödeme, mevcut faturayı kullanma, tek adaylı havale ve ödenmemiş siparişi iptal etme işlemleriydi. Dördü de beklenen sonucu verdi.

## Ölçüm yöntemi

12 Aralık 2026 · Chromium 160.0.8195.19 · Playwright · PostgreSQL · 18 test geçti · 18,68 saniye

Her vakada ayrı bir tarayıcı oturumu açıldı. Test, geçici veritabanındaki örnek veriyi başa aldı ve tek sipariş işledi. Sekiz vakada girdi kaydı, dört vakada tarayıcıya dönen ekran metni değiştirildi. İki vakada mağaza isteği kesildi. Canlı demo verileri kullanılmadı.

- **Tespit** için robotun olay günlüğünde, ilgili sipariş ve önceden belirlenen hata nedenine uygun bir uyarı veya hata arandı. Geçici kopuşta yeniden deneme uyarısı sayıldı.
- **Güvenli davranış** için sonuç durumu, yeniden denemeler, inceleme sayısı, gönderilen formların sırası ve son veritabanı kayıtları birlikte kontrol edildi.
- **Yanlış alarm** için hatasız siparişin olay günlüğünde herhangi bir uyarı veya hata oluşup oluşmadığına bakıldı.

Bir kopuşun tekrar denemeleri tek vakadır. Dört hatasız kontrol, tespit oranının paydasına girmez. Her durum bir kez sınandı. Sonuç, seçilen benzetim koşullarıyla sınırlıdır. Gerçek işletmelerdeki hata tespit oranını göstermez.

## Tekrar çalıştırma

PostgreSQL servisi ve güncel `robot-tests` imajı hazırken proje klasöründe aşağıdaki komutu çalıştırın.

```sh
docker compose run --no-deps --rm -T --volume "./tests/detection.py:/app/tests/detection.py:ro" robot-tests python -m pytest -p no:cacheprovider -q -s tests/detection.py
```

Her `OBSERVATION` satırı bir vakayı, `DETECTION` satırı toplamları gösterir. Bu koşunun özeti aşağıdadır.

```json
{"injected":14,"detected":14,"safe":14,"controls":4,"false_alarms":0,"controls_correct":4}
```
