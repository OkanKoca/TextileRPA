# 08 · Testler ve süre ölçümü

[Ana sayfa](../README.md) · [Senaryolar](06-simulation.md)

```mermaid
flowchart TB
    A[Aynı 20 sipariş] --> B[Personel hazırlar]
    A --> C[Robot hazırlar]
    B --> D[Süre ve sonuçları karşılaştır]
    C --> D
    D --> E[Doğru mu?]
    D --> F[Hızlı mı?]
    D --> G[Her adım izlenebilir mi?]
    classDef sonuc fill:#DCF6EF,stroke:#08776E,color:#085249
    class E,F,G sonuc
```

## İşlev testleri

- Temiz 20 siparişte 11 yeni fatura ve 12 gönderi doğrulandı. İkinci turda robot form göndermedi.
- Geçici bağlantı hatası sonrası robot devam etti. Faturadan sonra duraklatılan sipariş aynı faturayla tamamlandı.
- 20, 200 ve 1.000 sipariş için her sipariş numarasının sonucu, ilgili senaryonun beklenen durumuyla karşılaştırılır.

## Süre deneyi

[Karşılaştırma ve kronometre](deney.html) · [Ham sonuçlar](deney-sonuclari.json) · [Ölçüm kodu](../tests/benchmark.py)

12 Aralık 2026 · Docker Compose, Chromium 160.0.8195.19, PostgreSQL 18, tek robot.

| Sipariş | Süre | Deney |
|---|---|---|
| 20 | 9,848 sn | 3 turun ortancası |
| 200 | 117,231 sn | 1 tur |
| 1.000 | 888,542 sn | 1 tur |

### Sonuç kontrolü

| Ölçüt | 200 sipariş | 1.000 sipariş |
|---|---:|---:|
| Gönderi | 120 | 600 |
| Yeni fatura | 110 | 550 |
| İncelemeye ayrılan sipariş | 50 | 250 |
| İnceleme kaydı | 40 | 200 |
| Bekleyen sipariş | 20 | 100 |
| İptal | 10 | 50 |
| Beklenen durumla eşleşme | 200 / 200 | 1.000 / 1.000 |
| Teknik hata | 0 | 0 |
| Yanlış havale eşleşmesi | 0 | 0 |

Yeni faturalar gönderilerin içindedir. Örneğin 1.000 siparişteki 600 gönderinin 50'sinin faturası başlangıçta hazırdı. Aynı havalenin iki adayına tek inceleme kaydı açıldı.

**Hız değişimi** · 1.000 siparişte ortalama hız dakikada 67,5 siparişti. İlk 100 sipariş 54,9 saniye, son 100 sipariş 117,1 saniye sürdü. [Ek deney](11-performans.md) tarayıcı oturumunun etkisini inceliyor.

**20 sipariş** · 9,895 sn → 9,848 sn → 9,812 sn. Her tur temiz veriyle başlar. 20 siparişlik örüntü daha büyük setlerde ayrı kimliklerle tekrarlanır. Büyük setlerdeki tek ölçüm, farklı günlerde beklenebilecek süre aralığını göstermez.

**Kapsam** · Kronometre tarayıcı hazırken listenin açılmasından hemen önce başlar. Son sonuç ve çalışma durumu kaydedilince durur. Veri üretimi, kuyruk, tarayıcı açılışı, insan kararı ve rapor indirme hariçtir. Robot yalnızca ekranları kullanır. Test kodu sonuçları sonradan geçici veritabanındaki kayıtlarla karşılaştırır.

**Örnek senaryo** · Elle hazırlama için sipariş başına 30 saniye varsayılırsa 20 sipariş 600 saniye sürer. (600 − 9,848) / 600 × 100 = %98,36. Gerçek personel süresi ölçülmediği için bu fark varsayımsaldır.

### Deneyi çalıştır

```sh
docker compose run --rm --build robot-tests python -m pytest -p no:cacheprovider -q -s -x tests/benchmark.py
```

Her `RESULT` satırı, kontrolleri geçen tek bir turdur. Bu komut ayrı bir geçici veritabanı açar ve sonunda kaldırır. Canlı paneldeki siparişler korunur. [Otomatik testlerdeki](../tests/test_batch.py) kesinti deneyleri bu sürelere dahil edilmez.

## Deney hedefleri

[Hata deneyinde](10-hata-deneyi.md) 14 planlı hatanın tamamı kayda geçti. Robot, dört hatasız kontrolde yanlış alarm vermedi. Bu deneyin kapsadığı vakalarda tespit oranı %100 oldu. Gerçek manuel süre tasarrufu henüz ölçülmedi.

| Doğru işlem | Süre tasarrufu | Kayıt kapsamı |
|---|---|---|
| ≥ %98 | ≥ %70 | %100 |

| Hata tespiti | Yanlış ödeme onayı | Mükerrer fatura |
|---|---|---|
| ≥ %95 | 0 | 0 |

<details>
<summary>Deney nasıl tekrarlanır?</summary>

1. Her turda aynı başlangıç verisini kullan. Manuel tur için simülasyonda 20 sipariş seçip örnek veriyi sıfırla. Bu işlem mevcut deneme siparişlerini değiştirir. Önce gereken raporları indir.
2. Manuel ve otomatik turda süreyi sipariş listesinin açılışından son sonuç kaydına kadar ölç. Personel kararını bekleyen iş için inceleme kaydı açılması son adım sayılır.
3. Süre deneyinde yapay kesintileri kapat. Aynı ortamda her yöntemi üç kez dene. Ortanca süreleri karşılaştır. Kesinti deneyini ayrıca yap.
4. SC-10 ve SC-11'i ayrı tetikle. Yeniden başlatma sırasında veriyi sıfırlama. İşlem geçmişini ve ERP'deki gerçek kayıt sayılarını karşılaştır.
5. Düzenli çalışmayı sınamak için art arda üç zamanlanmış görevi izle. Her planlanan zaman için tek çalışma kaydı ve tekrar işlenmeyen faturalar beklenir.

</details>

<details>
<summary>Ölçüm formülleri ve kanıtlar</summary>

| Ölçüm | Hesap veya kontrol |
|---|---|
| Doğruluk | Beklenen sonuca ulaşan siparişler / tüm siparişler |
| Tasarruf | (Manuel süre − robot süresi) / manuel süre |
| Kayıt kapsamı | Sonucu kaydedilen siparişler / tüm siparişler |
| Hata tespiti | Doğru tespit edilen planlı hata sayısı / eklenen hata sayısı |
| Yanlış ödeme | Beklenen eşleşmeden farklı onayların sayısı |
| Mükerrer fatura | Sipariş başına ilk faturayı aşan kayıtların toplamı |

Oranları yüzdeye çevir. Payda sıfırsa sonucu hesaplanamadı olarak işaretle. 20 siparişte bir yanlış sonuç doğruluğu %95'e indirir. Daha ayrıntılı ölçüm için 200 sipariş kullan.

Her ölçüm kaydında veri seti, süre, sonuç sayıları, yeni faturalar, paketler ve yeniden denemeler bulunur. İşlem başına beklenen durum test kodundadır.

</details>
