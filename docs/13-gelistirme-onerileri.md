# Sonraki sürüm için beş öneri

[Ana sayfa](../README.md) · [Yol haritası](09-roadmap.md)

Bu beş özellik öneri aşamasında. Mevcut panel çalışma durumunu ve işlem günlüğünü gösteriyor. Kırmızı çerçeveli sunum önceden kaydedilmiş ekranları, [süre karşılaştırması](deney.html) ise bağımsız bir sayfayı kullanıyor.

## 1. Robotun baktığı alanı canlı gösterme

Operatör, etkin siparişin ekranında robotun okuduğu alanı veya tıklayacağı düğmeyi kırmızı çerçeve içinde görür. Yanında robotun ne yaptığı yazar.

- **Örnek** · SIP-1004 işlenirken önce havale satırı, sonra hareket numarası alanı, ardından ödeme onay düğmesi vurgulanır.
- **Kontrol** · Çerçeve, sayfa kaydığında veya yeniden boyutlandığında seçilen öğeyi takip eder. İzleme kapatılırsa işlem devam eder.

## 2. Robot hızını ayarlama

Operatör sunum sırasında adımlar arasında bekleme süresi seçebilir. Normal çalışmada ek bekleme uygulanmaz.

- **Kontrol** · Aynı sipariş farklı hızlarda aynı sonucu verir. Sunum için eklenen bekleme süreleri performans ölçümüne karışmaz.

## 3. Panelden hata senaryosu başlatma

Operatör test ortamında bağlantı kopması, fatura sonrası kesinti veya eksik adres senaryosu seçebilir.

- **Kontrol** · Beklenen ve gözlenen davranış yan yana görünür. Kesintiden sonra aynı sipariş için ikinci fatura oluşmaz. Deney, normal demo verisini değiştirmez.

## 4. Süre karşılaştırmasını panele taşıma

Operatör üç manuel tur kaydeder. Panel, aynı sipariş grubu için manuel ve otomatik sürelerin ortancalarını karşılaştırır.

- **Kontrol** · Örnek süreler açıkça işaretlenir. Gerçek manuel ölçüm girilene kadar panel gerçekleşmiş tasarruf oranı göstermez.

## 5. Tek tıkla demo başlatma

Operatör **Demoyu başlat** ile ayrı bir örnek sipariş seti açar. Robot hazırlığı başlatır ve panel ilgili çalışmaya geçer.

- **Kontrol** · İkinci tıklama aynı işi tekrar başlatmaz. Mevcut siparişler, çalışma geçmişi ve zamanlama ayarları korunur.
