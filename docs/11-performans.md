# 11 · Uzun çalışmalarda robot neden yavaşlıyor?

[Önceki süre ölçümleri](08-test-strategy.md) · [Ham deney sonuçları](deney-sonuclari.json) · [Profil testi](../tests/profile_batch.py)

İlk 1.000 siparişlik [deneyde](../tests/benchmark.py) robot ilk 100 siparişi 54,9 saniyede, son 100 siparişi yaklaşık 117,1 saniyede işledi. Son grubun süresi, 900. ve 1.000. siparişteki birikimli sürelerin farkıdır. Bu kayıt tek başına yavaşlamanın nedenini göstermiyor.

## Karşılaştırma

12 Aralık 2026'da Docker Compose, PostgreSQL 18 ve Chromium 160.0.8195.19 ile iki kısa tur çalıştırdık. Her tur için ayrı geçici veritabanında 1.000 sipariş ürettik. Robot her seferinde ilk 200 siparişi işledi. Art arda gelen 20 sipariş aynı senaryo dağılımını içeriyor.

```mermaid
flowchart LR
  A["İlk 80 sipariş<br/>Isınma"] --> B["81–120<br/>A sonra B"]
  B --> C["121–160<br/>B sonra A"]
  C --> D["161–200<br/>A sonra B"]
```

- **A** ilk 80 siparişte de kullanılan sayfa ve tarayıcı oturumudur.
- **B** her 20 siparişte aynı Chromium sürecinde açılan yeni tarayıcı oturumu ve sayfadır. Robot A'yı açık tutar. Sipariş ve banka listelerini iki yöntem de başlangıçta bir kere okur.

İlk turda aynı makinede Docker imajları hazırlanıyor ve kısa bir hata testi çalışıyordu. Karşılaştırma bölümünde A ortalama 13,966 sn, B ise 11,175 sn sürdü. Bunlara oturum açma ve kapatma dahil değil. İkinci turu diğer proje testlerinden ayrı çalıştırdık.

## Diğer testler bittikten sonraki ölçüm

Her hücredeki ilk değer işlem süresi, ikinci değer ise oturum maliyetini de içeren süredir. Birim 20 sipariş başına saniyedir.

| Grup sırası | A, aynı oturum | B, yeni oturum |
|---|---:|---:|
| 81–120, AB | 12,722 / 12,727 | 11,071 / 11,109 |
| 121–160, BA | 12,853 / 12,858 | 10,803 / 10,847 |
| 161–200, AB | 13,708 / 13,713 | 10,400 / 10,427 |
| **Ortalama** | **13,094 / 13,100** | **10,758 / 10,794** |

A'nın tek seferlik 26 ms açılış ve 12 ms kapanış süresini ısınma dahil yedi gruba paylaştırdık. B'nin üç ayrı açılış ve kapanışı toplam 38, 44 ve 27 ms tuttu. Ortalamaları yuvarlamadan önce hesapladık. B'nin süresi bu üç eşte maliyet dahil ortalama **%17,6 daha kısa** çıktı.

### Fark hangi çağrılarda ortaya çıktı?

| 20 siparişte çağrı ve ortalama süre | A (sn) | B (sn) |
|---|---:|---:|
| 1.400 alan okuma, kontrol ve doldurma | 5,869 | 3,836 |
| 64 tıklama ve sayfanın yüklenmesi | 5,192 | 5,038 |
| 32 doğrudan sayfa açılışı | 0,684 | 0,571 |
| 5 ekran görüntüsü | 0,329 | 0,345 |
| 244 robot SQL çağrısı | 0,788 | 0,750 |
| 518 simülasyon SQL çağrısı | 0,171 | 0,165 |

**En büyük fark Playwright alan çağrılarında.** `inner_text`, `is_visible`, `count` ve `fill` toplamı 2,033 saniye daha kısa sürdü. İşlem süresindeki toplam fark 2,336 saniyeydi. SQL çağrılarındaki fark küçüktü.

- Ölçüm `worker.process` içinde başlar ve sonuç kaydıyla biter. Başlangıç listeleri, grup dışındaki durum güncellemeleri ve ölçüm araçlarının grup sonu işlemleri süreye dahil değildir. `benchmark.py` ise tüm çalışmayı ölçer.
- SQL ölçümü istemcinin `execute` çağrısında geçirdiği süreyi kapsar. Simülasyon SQL'i sayfa yüklemeleriyle örtüşür. Tablodaki süreler bu yüzden toplanamaz.
- Her iki turda da 200 siparişten 120 gönderi, 50 inceleme, 20 bekleme, 10 iptal ve sıfır teknik hata çıktı. Her grubun çağrı sayıları eşitti.

### Bellek ve sınırlar

A'nın ilk ve beşinci grubunun sonunda Chromium süreçlerinin RSS toplamı 868,4 ve 1.173,4 MiB, Playwright'ın Node.js süreci 163,3 ve 210,6 MiB, Python süreci 139,5 ve 165,9 MiB idi. Bu sırada alan çağrılarının süresi 3,842 saniyeden 5,614 saniyeye çıktı. Tarayıcının `history.length` değeri bütün grup sonlarında 50 idi.

RSS, paylaşılan sayfaları birden fazla sayabilir. B sırasında A da açık kaldı. Bu değerler tek sekmenin bellek tüketimini veya bellek sızıntısını kanıtlamaz. Sayfa ile oturum aynı anda değişti. Hangi bileşenin yavaşladığını kesin olarak ayıramıyoruz. Üç eşte senaryolar aynı, sipariş kimlikleri farklıydı. 1.000 siparişlik turun tamamını bu yöntemle tekrarlamadık.

**Sonraki deney** yalnızca sayfayı yenileyen ve tüm oturumu değiştiren iki yöntemi tam turda karşılaştırmalı. Yeni oturum çerezleri ve oturum durumunu sıfırlayabilir. Sipariş ve veri seti kimlikleri her geçişte tekrar doğrulanmalı. Uygulamada değişiklik yapmadık.

## Yeniden çalıştırma

Repo kökünde aşağıdaki komutları kullanın. Bu testin imajı yerelde hazırsa ilk komutu atlayabilirsiniz.

```sh
docker compose build robot-tests
docker compose up -d --wait db
docker compose run --rm --no-deps -v ./tests/profile_batch.py:/app/tests/profile_batch.py:ro robot-tests python -m pytest -p no:cacheprovider -q -s tests/profile_batch.py
```

[Test hazırlığı](../tests/conftest.py) `textile_test_` ile başlayan geçici veritabanını açar ve sonunda siler. `PROFILE` satırları her grubun sürelerini, çağrı sayılarını ve belleği gösterir. `A_CONTEXT` satırı A için tek seferlik açılış ve kapanış sürelerini verir.
