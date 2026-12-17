# 05 · Robot nasıl çalışır?

[Tüm şemalar](../README.md#teknik-şemalar) · [Deneyler](08-test-strategy.md)

[Panelden başlat](../README.md#robotu-çalıştır) · Robot siparişleri tek tek kontrol eder. İşlemler, ekran görüntüleri ve operatör kararları PostgreSQL'de saklanır.

**Terminalden tek sipariş demosu**

| Terminal çıkışı | Anlamı |
|---|---|
| 0 | Sipariş hazır veya önceden tamamlanmış |
| 1 | Tarayıcı hatası. Sonucu panelden kontrol edin. |
| 2 | İş kuralı doğrulanamadı. Terminaldeki gerekçeyi inceleyin. |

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

Alanları `data-testid` adlarıyla, düğme ve bağlantıları ekrandaki adlarıyla bulur. Görünüm sınıfları değişse de okuma bozulmaz. `test_robot_does_not_depend_on_styling_classes` mağaza ve ERP ekranlarındaki sipariş akışını bütün sınıfları kaldırılmış sayfalarda doğrular.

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

Tek çalışma açık olabilir. Robot çalışıyor veya duraklatılmışsa yeni zamanlama atlanır. Zamanlayıcı robotla aynı süreçte çalışır.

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

Personele giden her sipariş bir neden koduyla kaydedilir. Panel, çalışmada insan gereken sipariş oranını ve nedenlere göre dağılımı gösterir. Excel raporunda her siparişin nedeni, günlük özette o gün ilk kez görülen nedenlerin sayısı yer alır.

<details>
<summary>Robot hangi bilgileri saklar?</summary>

- Çalışma kimliği, sipariş, işlem, son doğrulanan adım, deneme, zaman, gerekçe ve belge numarası.
- İşlem öncesinde deneme kaydı, işlem sonrasında ekrandan okunan sonuç. Hata varsa mümkün olduğunda simülasyon ekranının görüntüsü.
- Operatör kararı ve yeniden başlatma geçmişi.

Robot başlangıçta sipariş listesini ve banka ekranını okur. Çalışma kesilirse kaydedilen sonuçları atlar, yarım kalan siparişi ekrandan yeniden doğrular. Veri setinin kodu değişirse çalışma durur.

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
    participant K as Kargo
    participant G as İşlem günlüğü
    R->>M: SIP-1001 siparişini aç
    M-->>R: Kartla ödendi, adres tam
    R->>E: Siyah M tişörtü sorgula
    E-->>R: Stok 15, fatura yok
    R->>E: 1 adet için fatura oluştur
    E-->>R: Fatura 850 TL, stok 14
    R->>M: Kargo Hazır yap
    M-->>R: Kargo Hazır
    R->>K: Faturayı doğrula ve gönderiyi aç
    K-->>R: KRG-1001 ve PDF etiketi
    R->>G: Sonucu kaydet
```

Terminal demosu **Kargo Hazır** adımında biter. Panelden çalıştırıldığında robot gönderiyi de doğrular.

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
