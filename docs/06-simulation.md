# 06 · Simülasyon

[Ana sayfa](../README.md)

## Tam akışta beklenen sonuç

```mermaid
flowchart TD
    A[20 kurgusal sipariş] --> B[12 gönderi]
    A --> C[8 sipariş gönderilmez]
    B --> D[11 yeni fatura]
    B --> E[1 mevcut fatura]
    C --> F[2 iptal · 3 ödeme bekliyor]
    C --> G[2 stok sorunu · 1 eksik adres]
```

**İlk demo** · SIP-1001 · 1 siyah M tişört · 850 TL · Kartla ödendi

```mermaid
flowchart LR
    A[15 adet stok] --> B[1 fatura]
    B --> C[14 adet stok]
    C --> D[Kargo Hazır]
```

Tekrar çalıştırıldığında stok 14, fatura sayısı 1 kalmalı.

<details>
<summary>12 senaryo ve beklenen sonuçlar</summary>

| Senaryo ve sipariş | Durum | Beklenti |
| --- | --- | --- |
| SC-01 · SIP-1001 | Kartla ödendi, adres tam | Tek fatura, stok 15 → 14 |
| SC-02 · SIP-1002 | Kesin iptal, ödeme ve fatura yok | ERP iptali, gönderi yok |
| SC-03 · SIP-1003 | Havale 72 saattir bekliyor | Müşteri hizmetlerine bildirim |
| SC-04 · SIP-1004 | Ece Örnek, açıklamasız 1.250 TL | Tek aday, ödeme onaylanır |
| SC-05 · SIP-1005 | Deniz Örnek, açıklamasız 970 TL | İki aday, ödeme incelemeye gider |
| SC-06 · SIP-1006 | Depo ve mağazada stok yok | Ürün korunur, personel inceler |
| SC-07 · SIP-1007 | Depoda 0, mağazada 2, talep 1 | Tek transfer talebi, fatura bekler |
| SC-08 · SIP-1008 | Mevcut fatura, stok düşülmüş | Ek fatura ve stok düşümü yok |
| SC-09 · SIP-1009 | İptal sonrası havale | İptal korunur, iadeyi personel inceler |
| SC-10 · SIP-1010 | Stok sorgusunda bağlantı kopar | Yeniden bağlanır, bir kez işler |
| SC-11 · SIP-1011 | Robot fatura kaydından sonra kapanır | Mevcut faturayla devam eder |
| SC-12 · SIP-1012 | Adres eksik | İnceleme, fatura ve gönderi yok |

**SIP-1013**, SC-05'in ikinci adayıdır. Farklı müşteri kimliklerine sahip iki Deniz Örnek'in de 970 TL'lik siparişi bekler. **SIP-1014–SIP-1020** kartla ödenmiş yedi normal sipariştir. Her biri için tek gönderi beklenir.

</details>

<details>
<summary>20, 200 ve 1.000 siparişle deneme</summary>

| Sipariş | Amaç | Bağımsız grup |
| --- | --- | --- |
| 20 | Canlı demo | 1 |
| 200 | İşlev ve süre ölçümü | 10 |
| 1.000 | Yük ve kesinti deneyi | 50 |

Her grup ayrı müşteri adları, kayıt kimlikleri ve stoklarla hazırlanır. SIP-1001'in varyantı başka siparişte kullanılmaz. Manuel ve otomatik deneyler aynı başlangıç verisiyle çalışır.

- 72 saat dolmadan gecikme bildirimi çıkmaz. Eşik dolduğunda tek bildirim beklenir.
- Bağlantı düzelmezse robot en fazla üç kez yeniden dener, hatayı kaydeder ve sıradaki siparişe geçer.
- SC-11'de veriyi sıfırlamadan robotu yeniden başlatın. Fatura sayısını ve stoğu doğrulayın.

</details>

[Gereksinimler](01-requirements.md) · [İş süreçleri](02-business-processes.md)
