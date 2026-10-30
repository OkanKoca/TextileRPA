# TextileRPA çalışma kuralları

Bu repo tasarım aşamasındadır. Önce [yol haritasını](docs/09-roadmap.md) ve değişecek sürece ait gereksinimleri oku. Önerilen tasarımı mevcut kod veya ölçülmüş sonuç gibi sunma.

## Çalışma biçimi

- Türkçe, kısa ve açık yaz. Birden çok adım varsa önce planı sun. Her adım bittiğinde kalanları listele ve sonraki adım için onay bekle.
- Planlama isteğinde dosya değiştirme. Uygulama istendiğinde yalnızca onaylanan aşama üzerinde çalış.
- İlgili mevcut kodu ve benzer akışları oku. Doğrulanmayan varsayımları belirt. Değişiklikleri kısa açıklama ve düz kod bloklarıyla göster.
- İlgili kontrolleri değişiklik grubu tamamlandığında bir kez çalıştır. Çalıştıramadığın kontrolleri bildir.
- Yalnızca açık istekle commit oluştur. Atıf satırı ekleme. Push yapma. Diğer durumlarda önerilen commit mesajını ve dosya yollarını belirt.

## Tasarım sınırları

- Hedef ekranları Playwright ile kullan. Robotun ERP, banka ve e-ticaret veritabanlarına veya arka uçlarına doğrudan erişmesine izin verme.
- Senaryo verisiyle beklenen sonuçları ayır. Test verisi hazırlama yetkisini robot sürecine verme.
- Yalnızca kurgusal veri kullan. Gerçek müşteri belgeleri, hesap bilgileri, oturum dosyaları ve banka hareketlerini repoya koyma.
- Belirsiz fatura veya gönderim sonucunda önce hedef ekrandan doğrulama yap. Sonuç kesin değilse inceleme kaydı aç.
- İş kuralı değişince ilgili RPA ve SC numaralarını, diyagramı ve beklenen sonucu birlikte güncelle. Mermaid bloklarını ve göreli bağlantıları kontrol et.
