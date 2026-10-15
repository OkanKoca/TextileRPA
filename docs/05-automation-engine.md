# 05 · Robot nasıl çalışır?

[Tüm şemalar](../README.md#teknik-şemalar) · [Deneyler](08-test-strategy.md)

## 06 · RPA motoru

```mermaid
flowchart TB
    Q[(PostgreSQL · rpa)] -->|Bekleyen görev| W[Tek worker]
    W --> A[Siparişleri sıraya al]
    A --> B[Tarayıcıda işle]
    B --> C[Ekrandaki sonucu doğrula]
    C -->|Adımı kaydet| Q
    C -->|Sıradaki sipariş| B
    classDef focus fill:#08776E,stroke:#075A54,color:#FFFFFF
    class W focus
```

Robot yalnızca `rpa` şemasına erişir. Sorunlu siparişi ayırır ve sıradakine geçer.

## 07 · Playwright

```mermaid
flowchart LR
    R[Python robotu] --> P[Playwright]
    P --> T[Tarayıcı]
    T -->|Siparişi oku| M[E-ticaret]
    T -->|Havaleyi bul| B[Banka]
    T -->|Fatura oluştur| E[ERP]
    T -->|Etiket al| K[Kargo]
    classDef focus fill:#08776E,stroke:#075A54,color:#FFFFFF
    class T focus
```

Robot hedef uygulamalara yalnızca tarayıcıdan ulaşır. Personelin kullandığı alanları doldurur ve sonucu ekrandan okur.

## 08 · Zamanlama

```mermaid
flowchart TB
    P[React paneli] -->|Şimdi başlat| F[FastAPI]
    F -->|Görev aç| Q[(PostgreSQL · rpa)]
    subgraph W[Tek worker]
        A[APScheduler]
        R[Robot]
    end
    A -->|Saati gelince görev aç| Q
    Q -->|Sıradaki görev| R
    R --> T[Tarayıcı]
    classDef focus fill:#08776E,stroke:#075A54,color:#FFFFFF
    class Q focus
```

Elle başlatılan ve zamanlanan işler aynı sıraya girer. Tek zamanlayıcı, robotla aynı worker içinde çalışır.

## 10 · Hata yönetimi

```mermaid
flowchart LR
    A{Ne oldu?} -->|Sayfa açılmadı| B[En fazla 3 yeniden deneme]
    A -->|Kayıt belirsiz| C[Önce ekranda ara]
    A -->|İki ödeme adayı| D[Personele bırak]
    C -->|Kayıt bulundu| E[Kaldığın yerden sürdür]
    C -->|Kayıt kesinlikle yok| F[Kontrolleri baştan yap]
    C -->|Belirsiz| D
    classDef incele fill:#FFF0CE,stroke:#B98016,color:#56380B
    class D incele
```

Robot, sonucu belirsiz bir işlemi tekrarlamadan önce ekranda doğrular. Belirsizlik sürerse kararı personele bırakır.

<details>
<summary>Robot hangi bilgileri saklar?</summary>

- Çalışma kimliği, sipariş, işlem, son doğrulanan adım, deneme, zaman, gerekçe ve belge numarası.
- İşlem öncesinde deneme kaydı, işlem sonrasında ekrandan okunan sonuç. Hata varsa mümkün olduğunda simülasyon ekranının görüntüsü.
- Operatör kararı ve yeniden başlatma geçmişi.

Bir sayfadaki kayıtlar işlemle listeden düşebileceği için robot önce tüm sayfalardaki sipariş numaralarını toplar. Her siparişin güncel durumunu işlemden önce yeniden okur. Sorunlu sipariş ayrılır, diğerleri devam eder.

</details>

<details>
<summary>Kesintide ikinci işlem nasıl engellenir?</summary>

Sipariş numarası, ürün, adet ve tutar eşleşirse mevcut fatura kullanılır. Ödeme veya iptal durumu değişmişse gönderim durur. Robot kaydın oluşmadığını kesinleştirirse kontrolleri baştan yapabilir. Sonuç belirsizse inceleme açar. Aynı kural gönderi ve transfer için de geçerlidir.

</details>

## 12 · Uçtan uca sipariş

```mermaid
sequenceDiagram
    participant M as Mağaza ekranı
    participant R as Robot
    participant E as ERP ekranı
    participant G as İşlem günlüğü
    R->>M: SIP-1001 siparişini aç
    M-->>R: Kartla ödendi, adres tam
    R->>E: Siyah M tişörtü sorgula
    E-->>R: Stok 15, fatura yok
    R->>E: 1 adet için fatura oluştur
    E-->>R: Fatura 850 TL, stok 14
    R->>M: Kargo Hazır yap
    M-->>R: Kargo Hazır
    R->>G: Sonucu kaydet
```

İlk demo **Kargo Hazır** durumunda biter. Bir tişört için tek fatura oluşur ve stok 15'ten 14'e düşer.

<details>
<summary>Robot faturadan sonra durursa</summary>

```mermaid
sequenceDiagram
    participant R as Robot
    participant E as ERP ekranı
    participant M as Mağaza ekranı
    R->>E: SIP-1001 için fatura oluştur
    Note over E: 1 fatura, stok 14
    Note over R: Robot durdu
    R->>E: Yeniden başla ve faturayı ara
    E-->>R: Fatura var, 850 TL
    R->>M: Siparişi kontrol et
    M-->>R: Aktif ve ödenmiş
    R->>M: Kargo Hazır yap
```

**Sonuç** · 1 fatura · 1 stok düşümü · 14 tişört kaldı

</details>
