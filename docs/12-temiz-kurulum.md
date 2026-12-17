# 12 · Temiz kurulum kontrolü

[Ana sayfa](../README.md) · [Panel testi](../tests/clean_smoke.py) · [Ölçüm yöntemi](08-test-strategy.md)

**12 Aralık 2026 · 36 test geçti.** Ayrı bir Chromium oturumundan panelde başlatılan ek turda 20 siparişin tamamı beklenen sonucu verdi.

| Kontrol | Sonuç |
|---|---|
| Boş PostgreSQL 18.6 | Başlangıçta 0 uygulama tablosu |
| Alembic | `0004_recorded_at (head)` |
| Örnek veri | 20 sipariş, 1 hazır fatura, 0 gönderi |
| Sağlık kontrolü | `/health` ve `/api/health` HTTP 200 |
| Panel | Canlı bağlantı kuruldu, Excel raporunun dört sayfası açıldı |
| İlk tur | 12 gönderi, 5 inceleme, 2 bekleyen, 1 iptal |
| Kayıt kontrolü | 11 yeni fatura, 4 inceleme kaydı, 20 siparişin işlem geçmişi |
| Hata kontrolü | 0 teknik hata, 0 yanlış havale eşleşmesi |
| Pytest | 25 uygulama testi ve 11 tarayıcı testi geçti |

İki sipariş aynı havalenin adayı olduğu için 5 siparişe 4 inceleme kaydı düştü.

> **17 Aralık 2026 güncellemesi** · Bu kayıt 12 Aralık ölçümüdür. Doğrulama testleri, robot hızı, havale adı kontrolü, seçici değişikliği, istisna nedenleri ve hareket reddi eklendikten sonra `tests` servisinde 42, `robot-tests` servisinde 27 test geçti. Alembic head `0007_review_rejection`.

Docker Engine 29.9.3 ve Compose 5.7.1 kullanıldı. `--no-cache` ile npm 84 paket kurdu, pip bağımlılıkları kurdu ve Playwright Chromium 160.0.8195.19 indirdi. Docker temel imajları ve ortak katmanları yeniden kullandı. Derleme sırasında pip yönetici yetkisiyle çalıştığını bildirdi. Kurulum tamamlandı.

<details>
<summary>PowerShell 7 ile ayrı bir ortamda tekrarla</summary>

Docker Desktop açıkken repo kökünde başla. Komutları aynı oturumda çalıştır. Her denemede yeni bir proje adı ve boş bir PostgreSQL birimi kullan. Geçici kopyada iki port eşlemesini de kaldır. Böylece çalışan demoya bağlanmadan aynı makinede test yapabilirsin.

```powershell
$p = 'trpa-clean-' + [guid]::NewGuid().ToString('N').Substring(0,10)
$tmp = Join-Path ([IO.Path]::GetTempPath()) $p
New-Item -ItemType Directory -Path $tmp -ErrorAction Stop | Out-Null
robocopy . $tmp /E /XJ /XD .git docs .venv venv node_modules dist test-results __pycache__ .pytest_cache /XF .env* *.pyc *.log
if ($LASTEXITCODE -ge 8) { throw 'Kaynak kopyalanamadı.' }
Push-Location $tmp
@'
services:
  simulation:
    ports: !reset []
  web:
    ports: !reset []
'@ | Set-Content compose.override.yaml -Encoding utf8

$c = @('compose','-p',$p,'-f','compose.yaml','-f','compose.override.yaml')
$config = docker @c config --format json | ConvertFrom-Json
if ($config.name -ne $p -or $config.services.web.ports -or $config.services.simulation.ports) {
    throw 'İzolasyon doğrulanamadı.'
}
docker @c --profile test build --no-cache
if ($LASTEXITCODE) { throw 'Derleme başarısız.' }
docker @c up --no-build --wait db
if ($LASTEXITCODE) { throw 'Veritabanı açılmadı.' }
$sql = @('exec','-T','db','psql','-U','textile','-d','textile_demo','-Atc')
$n = docker @c @sql "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema')"
if ($n -ne '0') { throw 'Boş veritabanı gerekli.' }
docker @c up --no-build --wait
if ($LASTEXITCODE) { throw 'Servisler hazır değil.' }
docker @c exec -T simulation alembic current
docker @c @sql "SELECT count(*) FROM erp.invoices"
```

İlk fatura sayısı 1 olmalı. [Panel testi](../tests/clean_smoke.py) siparişleri değiştirir. Betiği yalnız yeni test ortamında, aşağıdaki geçici konteynerde çalıştır. Buradaki `127.0.0.1` test panelinin ağ alanına aittir. Betik önce çalışma geçmişinin boş olduğunu doğrular.

```powershell
$panel = docker @c ps -q web
if (-not $panel) { throw 'Test paneli bulunamadı.' }
Get-Content -Raw -Encoding utf8 tests/clean_smoke.py |
    docker run --rm --init -i --network "container:$panel" --shm-size=512m "${p}-worker" python -
if ($LASTEXITCODE) { throw 'Panel testi başarısız.' }
docker @c @sql "SELECT count(*) FROM erp.invoices"
docker @c @sql "SELECT count(DISTINCT tracking) FROM cargo.shipments"
docker @c @sql "SELECT count(DISTINCT order_no) FROM rpa.events"
docker @c @sql "SELECT count(*) FROM bank.movements WHERE matched IS NOT NULL AND matched <> replace(ref,'HV-', 'SIP-')"
docker @c run --rm --no-deps tests
docker @c run --rm --no-deps robot-tests
```

Sorgu sonuçları sırasıyla **12, 12, 20, 0** olmalı. Her iki Pytest grubu kendi geçici veritabanını açar.

</details>

<details>
<summary>Geçici ortamı kapat</summary>

`--volumes` test verisini siler. Önce adın bu oturumda oluşturduğun `trpa-clean-…` projesiyle aynı olduğunu kontrol et.

```powershell
if ($p -notmatch '^trpa-clean-[a-f0-9]{10}$' -or (Split-Path $PWD.Path -Leaf) -ne $p) {
    throw 'Geçici proje doğrulanamadı.'
}
docker @c ps
docker @c --profile test down --volumes --rmi local
foreach ($tag in "${p}-tests:latest", "${p}-robot-tests:latest") {
    if (docker image ls -q $tag) { docker image rm $tag }
}
docker volume ls --filter "label=com.docker.compose.project=$p"
docker network ls --filter "label=com.docker.compose.project=$p"
docker image ls --filter "reference=$p-*"
Pop-Location
```

Bu denemede son kontrolde geçici projeye ait konteyner, birim, ağ veya imaj kalmadı. Ortak Docker önbelleği korundu. Kaynak kopyasının yolu `$tmp` içinde kalır.

</details>
