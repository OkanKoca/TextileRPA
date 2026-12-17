# 07 · Operatör ne görür?

[Tüm şemalar](../README.md#teknik-şemalar) · [Görselin üretim notu](assets/gorsel-notu.md)

![SIP-1001 için ödeme, stok ve fatura tamamlandı. Kargo hazırlığı bekliyor.](assets/panel.png)

*Ekran taslağı. Operatör, faturanın oluştuğunu ve sırada kargo hazırlığı olduğunu görür.*

## 03 · React ve FastAPI

```mermaid
sequenceDiagram
    actor O as Operatör
    participant U as React paneli
    participant A as FastAPI
    participant D as Görev kaydı
    O->>U: SIP-1001 için başlat
    U->>A: POST /api/runs
    A->>D: Bekleyen görev oluştur
    D-->>A: Çalışma numarası 42
    A-->>U: 202 · Görev alındı
    U-->>O: 42 · Sırada
```

Panel komutu gönderir ve takip numarasını gösterir. Örnekteki 202 yanıtı yalnızca görevin kabul edildiğini bildirir.

## 09 · WebSocket ile canlı takip

```mermaid
sequenceDiagram
    participant U as React paneli
    participant A as FastAPI
    participant D as RPA günlüğü
    participant W as Robot
    U->>A: /ws bağlantısını aç
    W->>D: Stok kontrol edildi
    A->>D: Yeni adımları oku
    D-->>A: Stok kontrol edildi
    A-->>U: WebSocket · Güncel çalışma özeti
    Note over U,A: Bağlantı kesilip geri gelir
    U->>A: GET /api/runs/42
    A->>D: Son durumu oku
    D-->>A: Fatura oluşturuldu
    A-->>U: Geçmişi yenile
    U->>A: Canlı takibi sürdür
```

Panel saniyede bir WebSocket üzerinden özet alır. Açık çalışmanın ayrıntılarını iki saniyede bir yeniler. Ekranda son 300 olay, Excel raporunda tüm olaylar yer alır.

## Bir ödeme, iki aday

```mermaid
flowchart TB
   A[970 TL · Açıklamasız havale] --> B[SIP-1005 · Deniz Örnek]
   A --> C[SIP-1013 · Deniz Örnek]
   B --> D{Ek kanıt var mı?}
   C --> D
   D -->|Hayır| E[İkisini de beklet]
   D -->|Evet| F[Doğrulanan siparişi seç]
   classDef bekle fill:#FFF0CE,stroke:#B98016,color:#56380B
   class E bekle
```

İki müşterinin adı ve sipariş tutarı aynı. Robot seçim yapmaz. Operatör gerekçesini kaydeder. Diğer sipariş bekler.

Bankanın adı farklı yazdığı havale de aynı ekrana adaylarıyla gelir. Örneğin dekontta `ECE ORNEK`, siparişte Ece Örnek yazar. Operatör dekontu onaylarsa robot ödemeyi o hareketle eşleştirir. Hareket başka birine aitse operatör **Hiçbiri** seçeneğiyle reddeder. Robot o hareketi bu siparişler için bir daha önermez. Başka bir bekleyen siparişle birebir eşleşen hareket öneri olarak gösterilmez. Unvan ve kısaltma farklarını robot aday saymaz.

<details>
<summary>Paneldeki diğer ekranlar</summary>

| Ekran | İşlem |
|---|---|
| Simülasyon | Veri setini seç, kesinti ekle, deneyler arasında sıfırla |
| Çalışmalar | Başlat, duraklat, devam ettir |
| Sipariş takibi | Belge numarası ve hatalı adımı bul |
| İnceleme | Adayları karşılaştır ve kararı kaydet |
| Zamanlama | Türkiye saatiyle sıradaki görevi gör |
| Raporlar | Paket sayılarını ve sonuçları Excel'e aktar |

Durumlar hem metin hem simgeyle gösterilir. Bağlantı kesildiğinde son güncelleme zamanı görünür. Aktif çalışmada veri sıfırlama kapalıdır.

</details>
