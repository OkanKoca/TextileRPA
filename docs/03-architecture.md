# 03 · Sistem mimarisi

[Tüm şemalar](../README.md#teknik-şemalar) · [Veri modeli](04-database-design.md)

## 01 · Genel mimari

```mermaid
flowchart TB
    A[Operatör] --> B[React paneli]
    B -->|Başlat| C[FastAPI]
    C -->|Görevi kaydet| D[(PostgreSQL · rpa)]
    D -->|Görevi al| R[Python robotu]
    R -.->|Adımı kaydet| D
    R --> P[Playwright]
    P --> E[E-ticaret]
    P --> H[Banka]
    P --> M[ERP]
    P --> K[Kargo]
    classDef focus fill:#08776E,stroke:#075A54,color:#FFFFFF
    class R,P focus
```

Operatör görevi panelden başlatır. Robot kendi görev kaydını okur ve dört uygulamayı tarayıcıdan kullanır.

## 02 · Teknoloji haritası

```mermaid
flowchart TB
    A[React ve TypeScript] -->|Komut| B[FastAPI]
    B -->|WebSocket| A
    B --> C[(Görevler)]
    T[APScheduler] -->|Saat gelince| C
    C --> D[Python worker]
    D --> P[Playwright]
    P -->|Form ve düğmeler| J[FastAPI ve Jinja2]
    D -->|Excel| X[openpyxl]
    D -->|PDF| Y[ReportLab]
    classDef worker fill:#08776E,stroke:#075A54,color:#FFFFFF
    class D worker
```

Manuel ve zamanlanmış görevleri aynı Python süreci yürütür. Playwright ekranlarda işlem yaparken openpyxl raporu, ReportLab örnek etiketi üretir.

## 11 · Docker Compose

```mermaid
flowchart TB
    U[Operatörün tarayıcısı]
    subgraph Compose [Docker Compose · 5 servis]
        UI[web · React]
        API[api · FastAPI]
        W[worker · APScheduler ve Playwright]
        S[simulation · Dört panel]
        DB[(db · PostgreSQL)]
        API -->|rpa| DB
        W -->|Yalnızca rpa| DB
        W -->|Tarayıcı| S
        S -->|Hedef şemalar| DB
    end
    U -->|Paneli yükler| UI
    U -->|REST ve WebSocket| API
    DB --- V[(Kalıcı veri alanı)]
    classDef focus fill:#08776E,stroke:#075A54,color:#FFFFFF
    class W focus
```

İlk sürüm için beş servis öneriyoruz. Veritabanı ortaktır, ancak robotun erişimi kendi `rpa` şemasıyla sınırlıdır.

<details>
<summary>Teknoloji haritası</summary>

| Görev | Araçlar |
|---|---|
| Tarayıcıyı kullan | Python, Playwright |
| Hedef ekranları oluştur | FastAPI, Jinja2 |
| Yönetim panelini kur | React, TypeScript, Tailwind CSS, shadcn/ui |
| Komutları ve canlı durumu aktar | FastAPI, WebSocket |
| İşleri zamanla | APScheduler, tek worker |
| Verileri sakla | PostgreSQL, SQLAlchemy, Alembic |
| Excel ve PDF üret | openpyxl, ReportLab |
| Deney ortamını tekrarla | Docker Compose, Faker, pytest |

</details>

<details>
<summary>Veritabanı ve zamanlamada neden bu seçimler?</summary>

| Seçim | Gerekçe | Alternatif |
|---|---|---|
| PostgreSQL | Uygulamalara ayrı şema ve erişim yetkisi | SQLite |
| SQLAlchemy | Fatura ve stok değişikliğini birlikte yönetmek | Doğrudan SQL |
| Alembic | Şema değişikliklerinin sırasını izlemek | Sürümlenmiş SQL dosyaları |
| APScheduler | Panelden değiştirilebilen takvim | Cron |

Zamanlayıcı tek yerde çalışır ve görev kaydı açar. Robot bu kaydı alır. Ekrandaki sonuçları doğrulamak robota aittir.

</details>
