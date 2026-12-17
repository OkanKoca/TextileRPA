# TextileRPA

Playwright robotu kurgusal bir tekstil mağazasının siparişlerini hazırlar. Ödemeyi, stoğu ve faturayı ekrandan doğrular. Belirsiz ödemeleri operatöre bırakır.

![Ödeme doğrulanır, stok kontrol edilir, fatura oluşturulur ve kargo hazırlanır.](docs/assets/akis.png)

## Demo kurulumu

Docker Desktop açıkken repo klasöründe çalıştırın.

```sh
docker compose up --build --wait
```

## Robotu çalıştır

[Yönetim paneli](http://127.0.0.1:8011) → **Çalışma başlat** → **Tüm siparişler** → **Başlat**.

```mermaid
flowchart LR
    A[20 sipariş] --> B[12 gönderi]
    A --> C[5 inceleme]
    A --> D[2 bekleyen]
    A --> E[1 ERP iptali]
    B --> F[11 yeni fatura]
    B --> G[1 mevcut fatura]
    C --> H[4 operatör kararı]
    D --> I[Havale ve stok transferi]
    classDef ok fill:#DCF6EF,stroke:#08776E,color:#085249
    classDef inspect fill:#FFF0CE,stroke:#B98016,color:#56380B
    class B,F,G ok
    class C,H inspect
```

İlk turdaki iki sipariş aynı havaleyi bekler. [İnceleme](http://127.0.0.1:8011/#inceleme) ekranında tek karar ikisini de ilgilendirir. [Banka](http://127.0.0.1:8010/banka) ve [kargo](http://127.0.0.1:8010/kargo?no=SIP-1001) ekranları tamamen kurgusaldır.

- **Kesinti deneyi** için tek sipariş seçin. `SIP-1011` yazıp **Faturadan sonra duraklat** seçeneğini açın. **Devam ettir** ile aynı fatura kullanılır.
- [Raporlar](http://127.0.0.1:8011/#raporlar) her çalışma için Excel özeti ve işlem geçmişi sunar. **Günlük özet** aynı veri setindeki her paketi ve 72 saati dolan her havaleyi ilk kaydedildiği gün bir kez listeler. Bildirimler müşteri hizmetleri sayfasında kalır, dışarıya mesaj gönderilmez.
- [Zamanlama](http://127.0.0.1:8011/#zamanlama) başlangıçta kapalıdır. Açık bir çalışma varsa o zaman dilimi atlanır.
- [Siparişler](http://127.0.0.1:8010/siparisler) ekranında 20, 200 veya 1.000 sipariş seçilebilir. **Verileri sıfırla** tüm örnek işlemleri siler. Robotun geçmişi saklanır. Eski bir çalışma yeni veri setine devam edemez.

### Terminalden tek sipariş demosu

```sh
docker compose run --build --rm robot --record
```

Robot ayrı bir Chromium oturumunda çalışır. [Mağaza ekranını](http://127.0.0.1:8010/magaza) yenileyin. **FAT-1001**, **14 adet** ve **Kargo Hazır** görünmeli.

- **İzlemek için** `test-results/` klasöründeki WebM kaydını açın. `--record` adımları izlemeyi kolaylaştırmak için yavaşlatır.
- **Tekrar kontrolü için** sıfırlamadan `docker compose run --rm robot` çalıştırın. İkinci seferde robot yalnızca doğrulama yapar.
- **Elle hazırlamak için** başlangıç durumunda **ERP’ye geç** → **Fatura Oluştur** → **Mağazaya dön** → **Kargo Hazır Yap** sırasını izleyin.

Bu kısa demo **Kargo Hazır** adımında biter. Gönderi ve PDF etiketi için yönetim panelini kullanın.

<details>
<summary>Kurulum, test ve durdurma</summary>

İlk kurulumda Docker imajları ve paketleri indirilir. Alembic tabloları oluşturur. Tekrar başlatma mevcut siparişi korur. Veriler Docker biriminde saklanır.

| İşlem | Komut |
|---|---|
| Durumu gör | `docker compose ps` |
| Simülasyon testleri | `docker compose run --build --rm tests` |
| Gerçek Chromium ile robot testleri | `docker compose run --build --rm robot-tests` |
| Veriyi koruyarak durdur | `docker compose down` |

Yerel demo 127.0.0.1 üzerinde 8010 ve 8011 portlarını kullanır. Örnek parolalar ve kimlik doğrulamasız ekranlar yalnızca bu yerel deney içindir.

</details>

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

## Süre deneyi

[Karşılaştırmayı aç](docs/deney.html) · [Ölçüm yöntemi](docs/08-test-strategy.md) · [Beş turun kayıtları](docs/deney-sonuclari.json)

20 siparişte üç turun ortanca süresi **9,848 saniye**. Karşılaştırma sayfasındaki 30 saniye/sipariş örnek bir varsayımdır. Üç manuel tur girildiğinde hesap bu sürelerin ortancasını kullanır. HTML dosyasını yerel tarayıcıda açabilirsiniz.

## Teslim kontrolleri

- [Hata tespit deneyi](docs/10-hata-deneyi.md) · Robot 15 planlı hatanın tamamını yakaladı. Dört hatasız kontrolde yanlış alarm vermedi.
- [Performans incelemesi](docs/11-performans.md) · Uzun bir çalışmada tarayıcı ve veritabanı sürelerinin karşılaştırması.
- [Temiz kurulum](docs/12-temiz-kurulum.md) · Boş veritabanıyla kurulumda 36 test geçti. Panelden başlatılan ilk turda 20 siparişin tamamı beklenen sonuçla eşleşti.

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

Terimler için [00 · Sözlük](docs/00-sozluk.md).

*Tasarım dersi · Tüm siparişler, ödemeler ve gönderiler kurgusaldır. Gerçek firma bağlantısı yoktur.*

[Geliştirme önerileri](docs/13-gelistirme-onerileri.md) · [Çalışma kuralları](AGENTS.md) · [Görseller](docs/assets/gorsel-notu.md)
