# 08 · Başarıyı nasıl ölçeceğiz?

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

**Hedefler** · Bunlar deney öncesi eşiklerdir. Henüz ölçüm yapılmadı.

| Doğru işlem | Süre tasarrufu | Kayıt kapsamı |
|---|---|---|
| ≥ %98 | ≥ %70 | %100 |

| Hata tespiti | Yanlış ödeme onayı | Mükerrer fatura |
|---|---|---|
| ≥ %95 | 0 | 0 |

<details>
<summary>Deney nasıl tekrarlanır?</summary>

1. Aynı veri üretim tohumunu, başlangıç zamanını ve siparişleri kullan. İki uygulama arasında başlangıç durumunu geri yükle.
2. Manuel ve otomatik turda süreyi ilk siparişin açılışından son sonuç kaydına kadar ölç. Personel kararını bekleyen iş için inceleme kaydı açılması son adım sayılır.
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

Her çalışma için veri seti, beklenen ve gözlenen sonuç, süre, deneme sayısı ve insan müdahalesi saklanır. Excel'deki paket sayıları kargo ekranındaki benzersiz gönderilerle karşılaştırılır.

</details>
