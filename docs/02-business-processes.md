# 02 · Sipariş hazırlama

[Ana sayfa](../README.md)

## Bugün

```mermaid
flowchart LR
    A[Çalışan] --> B[Toplu faturayı başlatır]
    B --> C[Kargo Hazır işaretler]
    C --> D[Eksik stoğu araştırır]
```

Çalışan, faturalandırma sürerken siparişleri topluca kargoya hazır işaretliyor.

## Simülasyonda

```mermaid
flowchart LR
    A[Aktif sipariş] --> B{Ödeme, adres ve stok uygun mu?}
    B -->|Evet| C[Faturayı doğrula]
    B -->|Hayır| D[Siparişi beklet]
    C -->|Doğrulandı| E[Kargo Hazır]
    C -->|Belirsiz| D
```

Robot her siparişi ayrı kontrol eder. Bir sipariş beklerken diğerleri ilerler.

<details>
<summary>İptal, havale ve stok kuralları</summary>

| Durum | Robotun kararı |
| --- | --- |
| İptal onay bekliyor | Siparişi durdurur, evrakı silmez. |
| İptal kesinleşmiş | Ödeme ve fatura yoksa ERP'ye işler. Aksi halde personele yönlendirir. |
| Açıklamalı havale | Kullanılmamış hareketi sipariş numarası ve tutarla eşleştirir. |
| Açıklamasız havale | Tam ad ve tutarla tek aday arar. Birden fazla adayda dekontu personel inceler. |
| Gönderen adı farklı yazılmış | `ECE ORNEK` ile `Ece Örnek` gibi büyük harf, Türkçe karakter ve boşluk farkını tanır. Ödemeyi onaylamaz, dekontu personele gönderir. 72 saat dolduysa gecikme bildirimi de açar. |
| Havale 72 saattir bekliyor | Müşteri hizmetlerine bildirir, otomatik iptal etmez. |
| Depo stoğu eksik | Mağazada varsa transfer ister. Yoksa ürünü silmeden personele iletir. |
| Fatura kaydında kesinti | ERP ekranında mevcut faturayı arar. Belirsizse yeniden kesmez. |

</details>

<details>
<summary>Kaynak belgede etiket ve gönderim sırası</summary>

Çalışan standart etiketleri nihai toplu e-fatura ve e-arşiv işlemlerinden önce basar. Paket sayılarını Excel'e yazar, depoya WhatsApp'tan haber verir ve gönderimi T-Soft'tan başlatır.

Yurtdışı site siparişine standart barkod basılmaz. Trendyol yurtdışı siparişinde fatura panele yüklenir, ardından etiket alınır. Bu iki istisna ilk sürümün dışındadır.

</details>

[Gereksinimler](01-requirements.md) · [Simülasyon](06-simulation.md)
