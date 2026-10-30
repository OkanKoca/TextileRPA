# 09 · Geliştirme sırası

[Ana sayfa](../README.md) · [Başarı ölçütleri](08-test-strategy.md)

```mermaid
flowchart TB
    A[1 · Simülasyon ekranları] --> B[2 · Tek sipariş]
    B --> C[3 · Kesintiden dönüş]
    C --> D[4 · Toplu işlemler]
    D --> E[5 · Yönetim ve raporlama]
    E --> F[6 · Deney ve sunum]
    classDef first fill:#08776E,stroke:#075A54,color:#FFFFFF
    class A first
```

**İlk hedef** · Personel aynı siparişi elle hazırlayabilsin. Sonra robot aynı ekranlarda çalışsın.

| Adım | Bittiğini nasıl anlarız? |
|---|---|
| 1 | Örnek sipariş elle hazırlanır ve veri sıfırlanır. |
| 2 | SIP-1001 bir kez faturalanır ve kargoya hazır olur. |
| 3 | Yeniden başlatmada stok 14 kalır. |
| 4 | 20 siparişte 12 gönderi, 11 yeni fatura oluşur. |
| 5 | Zamanlanmış çalışma, inceleme ve Excel özeti izlenir. |
| 6 | Deney sonuçları rapor ve canlı gösterimle sunulur. |

<details>
<summary>Her adımın kapsamı</summary>

1. Yerel servisler, veri modeli, örnek veri üretimi ve e-ticaret ile ERP ekranları.
2. Tarayıcı robotu, sipariş seçimi, ödeme, adres, stok ve fatura kontrolü.
3. Adım günlüğü, hata kaydı ve yarıda kalan işe devam etme.
4. Banka ve kargo ekranları, iptal, havale, transfer, etiket ve gönderim.
5. Görev takvimi, canlı takip, personel kararları ve günlük paket raporu.
6. Manuel karşılaştırma, 200 ve 1.000 siparişlik denemeler, hata analizi ve sınırlamalar.

Pazaryeri ve yurt dışı siparişleri ileride ayrı değerlendirilecek. Gerçek banka, resmî fatura ve fiziksel gönderim kapsam dışı.

</details>
