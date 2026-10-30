# TextileRPA

Bir tekstil siparişini **ödeme kontrolünden kargoya** kadar hazırlayan yazılım robotu.

![Ödeme doğrulanır, stok kontrol edilir, fatura oluşturulur ve kargo hazırlanır.](docs/assets/akis.png)

## Bir tişört siparişi

**SIP-1001** · Siyah tişört · M beden · 1 adet · 850 TL

```mermaid
flowchart LR
    A[Ödeme geldi mi?] -->|Evet| B{Stok var mı?}
    A -->|Hayır| C[Ödemeyi bekle]
    B -->|Hayır| D[Mağazadan iste]
    B -->|15 adet| E[1 fatura kes]
    E --> F[14 adet kaldı]
    F --> G[Kargo hazır]
    classDef bekle fill:#FFF0CE,stroke:#B98016,color:#56380B
    classDef tamam fill:#DCF6EF,stroke:#08776E,color:#085249
    class C,D bekle
    class E,F,G tamam
```

**Robot faturadan sonra durursa?** Tekrar açıldığında mevcut faturayı bulur. Stok 14'te kalır. [Siparişi ve kesintiyi adım adım gör](docs/05-automation-engine.md#12--uçtan-uca-sipariş)

## Teknik şemalar

| Sistem ve veri | Robotun çalışması | Takip ve işletim |
|---|---|---|
| [01 · Genel mimari](docs/03-architecture.md#01--genel-mimari) | [05 · SQLAlchemy ve Alembic](docs/04-database-design.md#05--sqlalchemy-ve-alembic) | [09 · Canlı takip](docs/07-ui-design.md#09--websocket-ile-canlı-takip) |
| [02 · Teknoloji haritası](docs/03-architecture.md#02--teknoloji-haritası) | [06 · RPA motoru](docs/05-automation-engine.md#06--rpa-motoru) | [10 · Hata yönetimi](docs/05-automation-engine.md#10--hata-yönetimi) |
| [03 · React ve FastAPI](docs/07-ui-design.md#03--react-ve-fastapi) | [07 · Playwright](docs/05-automation-engine.md#07--playwright) | [11 · Docker Compose](docs/03-architecture.md#11--docker-compose) |
| [04 · Veri ilişkileri](docs/04-database-design.md#04--veri-ilişkileri) | [08 · Zamanlama](docs/05-automation-engine.md#08--zamanlama) | [12 · Uçtan uca sipariş](docs/05-automation-engine.md#12--uçtan-uca-sipariş) |

## Proje haritası

| İşleyiş | Tasarım | Deney |
|---|---|---|
| [01 · Kim ne yapar?](docs/01-requirements.md) | [03 · Sistemler](docs/03-architecture.md) | [06 · 20 sipariş](docs/06-simulation.md) |
| [02 · Önce ve sonra](docs/02-business-processes.md) | [04 · Veri modeli](docs/04-database-design.md) | [08 · Başarı ölçümü](docs/08-test-strategy.md) |
| [07 · Örnek ekran](docs/07-ui-design.md) | [05 · Robotun akışı](docs/05-automation-engine.md) | [09 · Yol haritası](docs/09-roadmap.md) |

*Tasarım dersi · Kurgusal verilerle simülasyon · Henüz geliştirme aşamasına geçilmedi.*

[Çalışma kuralları](AGENTS.md) · [Görseller](docs/assets/gorsel-notu.md)
