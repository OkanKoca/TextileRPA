# 04 · Bir sipariş, ayrı kayıtlar

[Tüm şemalar](../README.md#teknik-şemalar) · [Robotun çalışma akışı](05-automation-engine.md)

```mermaid
flowchart TB
    A[SIP-1001] --> M[E-ticaret]
    A --> E[ERP]
    A --> R[Robot günlüğü]
    M --> M1[1 siyah M tişört]
    E --> E1[1 fatura · 850 TL]
    E --> E2[Stok 15 → 14]
    R --> R1[Fatura doğrulandı]
    classDef bas fill:#08776E,stroke:#075A54,color:#FFFFFF
    class A bas
```

Robot aynı sipariş numarasını üç yerde izler. Ayrı uygulamalardaki kayıtları ekranlardan karşılaştırır.

| Tekrar gelen işlem | Korunacak kural |
|---|---|
| Aynı sipariş | Tek fatura ve tek stok düşümü |
| Aynı havale | En fazla bir siparişle eşleşme |
| Etiketi yeniden yazdırma | Tek gönderi |

## 04 · Veri ilişkileri

```mermaid
erDiagram
    SIPARIS ||..o| FATURA : "en çok bir"
    SIPARIS ||..o| GONDERI : "tek paket"
    SIPARIS |o..o| HAVALE : "eşleşir"
    STOK ||..o{ SIPARIS : "ürün kodu"
    SIPARIS {
        string siparis_no PK
        string urun_kodu
        int adet
        decimal tutar
    }
    FATURA {
        string fatura_no PK
        string siparis_no UK
    }
    GONDERI {
        string siparis_no PK
        string takip_no UK
    }
    HAVALE {
        string hareket_no PK
        string eslesen_siparis UK
    }
    STOK {
        string urun_kodu PK
        int depo
        int magaza
    }
```

Demoda her sipariş tek ürün çeşidi içerir. Faturadaki sipariş numarası benzersiz olduğu için ikinci fatura kaydedilemez.

## 05 · SQLAlchemy ve Alembic

```mermaid
flowchart TB
    subgraph Calisma [Sipariş işlenirken]
        A[ERP ekranı] --> B[ERP servisi]
        B --> C[SQLAlchemy]
    end
    subgraph Sema [Yeni sürüm kurulurken]
        D[Model değişikliği] --> E[Gözden geçirilen geçiş]
        E --> F[Alembic]
    end
    C -->|Faturayı yaz ve stoğu düş| DB[(PostgreSQL · erp)]
    F -->|Tekillik kuralını kur| DB
    classDef db fill:#08776E,stroke:#075A54,color:#FFFFFF
    class DB db
```

SQLAlchemy ile ERP, faturayı ve stok değişikliğini tek işlemde kaydeder. Alembic, örneğin bir siparişe ikinci fatura kesilmesini engelleyen kuralı kurulumda uygular.

<details>
<summary>Şemalar ve robotun işlem geçmişi</summary>

| Şema | Kayıtlar |
|---|---|
| `commerce` | Sipariş, müşteri, adres, ürün, ödeme durumu |
| `erp` | Depo ve mağaza stokları, transfer, fatura, iptal |
| `bank` | Hareket kimliği, gönderen, tutar, açıklama, eşleşen sipariş |
| `cargo` | Sipariş numarası, taşıyıcı, takip numarası |
| `rpa` | Zamanlama, çalışma, adım, sonuç, inceleme |

```mermaid
erDiagram
    SCHEDULE o|..o{ RUNS : baslatir
    RUNS ||--o{ ITEMS : kapsar
    RUNS ||--o{ EVENTS : kaydeder
    RUNS ||--o{ REVIEWS : acar
    REVIEWS o|..o| RUNS : yeniden_isler
```

Tek bir belirsiz havale iki siparişi ilgilendirebilir. İkisi de aynı inceleme kaydına bağlanır.

İnceleme ve hata sonuçları sabit bir neden kodu taşır. İş nedenleri ödeme, stok, adres, iptal ve iade, kayıt uyuşmazlığıdır. Robot tarafındaki nedenler ekran doğrulanamadı ve teknik hatadır. Veritabanı listede olmayan kodu reddeder.

</details>

<details>
<summary>Veri tutarlılığı nasıl korunur?</summary>

- ERP, fatura kaydını ve tüm stok düşümlerini aynı işlemde yapar. Bir satır başarısızsa değişiklikleri geri alır.
- İlk sürümde sipariş başına tek ödeme ve tek paket vardır. Aynı veri setinde fatura ve gönderi için sipariş numarası tekildir. Ödeme eşleşmesinde hem hareket kimliği hem sipariş numarası ayrı ayrı tekildir.
- Yeni veri seti eski çalışmanın geçmişini silmez. Tutarlar iki ondalık haneli TRY, zamanlar UTC olarak saklanır.
- Robot yalnızca `rpa` şemasına erişir. Senaryo üreticisi hedef kayıtları hazırlar. Deney sonunda ayrı bir okuyucu sonuçları kontrol eder.

</details>
