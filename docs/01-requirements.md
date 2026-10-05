# 01 · Gereksinimler

[Ana sayfa](../README.md)

```mermaid
flowchart LR
    A[Yönetici] -->|Görevi başlatır| B[Robot]
    B -->|Ekranları kullanır| C[E-ticaret · ERP · Banka]
    B -->|Belirsiz siparişi iletir| D[Operasyon personeli]
    B -->|Sonucu kaydeder| E[İşlem raporu]
```

Robot yalnızca simülasyon ekranlarında çalışır. İade ve sipariş değişikliği kararlarını personel verir.

| Görev | Kural |
| --- | --- |
| RPA-01 · İptal | Onay bekleyen siparişi durdur. |
| RPA-02 · Fatura | Bir sipariş, tek fatura. |
| RPA-03 · Havale | Yalnızca kesin eşleşmeyi onayla. |
| RPA-04 · Stok | Renk, beden ve adedi kontrol et. |
| RPA-05 · Kargo | Faturayı doğrula, tek gönderi oluştur. |
| RPA-06 · Rapor | Her sonucu kaydet, paketleri taşıyıcıya göre say. |

[İş süreçleri](02-business-processes.md) · [Simülasyon](06-simulation.md)
