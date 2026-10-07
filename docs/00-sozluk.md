# 00 · Sözlük

[Ana sayfa](../README.md) · [Gereksinimler](01-requirements.md) · [İş süreçleri](02-business-processes.md)

Bu sözlük gereksinim ve iş süreci belgelerindeki kavramları tek yerde tanımlar. Robotun kararları bu tanımlara göre okunur.

## Sipariş

| Terim | Anlamı |
| --- | --- |
| Aktif sipariş | İptal edilmemiş, hazırlanmayı bekleyen sipariş. |
| İptal onay bekliyor | Müşteri iptal istedi, mağaza henüz karar vermedi. Robot siparişi durdurur, işlem yapmaz. |
| İptal kesinleşmiş | Mağazanın onayladığı iptal. Ödeme ve fatura yoksa ERP'ye işlenir. Aksi halde kararı personel verir. |
| Kargo Hazır | Faturası doğrulanmış, paketlenmeye hazır sipariş. |

## Ödeme

| Terim | Anlamı |
| --- | --- |
| Havale | Müşterinin mağazanın banka hesabına gönderdiği ödeme. Banka ekranında hareket olarak görünür. |
| Açıklamalı havale | Açıklamasında sipariş numarası bulunan hareket. |
| Açıklamasız havale | Yalnızca gönderen adı ve tutarla eşleştirilebilen hareket. |
| Kesin eşleşme | Tek bir siparişle uyuşan, daha önce kullanılmamış hareket. |
| Gecikmiş havale | 72 saattir gelmeyen ödeme. Müşteri hizmetlerine bildirilir, sipariş iptal edilmez. |

## Stok ve belge

| Terim | Anlamı |
| --- | --- |
| Depo stoğu | Siparişin karşılandığı ana stok. Renk, beden ve adet birlikte kontrol edilir. |
| Transfer | Depoda eksik ürünün mağazadan istenmesi. |
| Fatura | ERP'de siparişe bağlı tek belge. Bir siparişe ikinci fatura kesilmez. |
| Etiket | Taşıyıcının gönderi için verdiği takip numaralı belge. |

## Robot

| Terim | Anlamı |
| --- | --- |
| RPA kuralı | `RPA-01` gibi numaralı iş kuralı. [Gereksinimlerde](01-requirements.md) listelenir. |
| İnceleme | Robotun kesin karar veremediği sipariş. Kararı operasyon personeli verir. |
| Kesinti | Robotun bir adımın ortasında durması. Yeniden açıldığında önce ekrandaki sonucu doğrular. |
| Simülasyon | Kurgusal mağaza, banka, ERP ve kargo ekranları. Gerçek müşteri verisi içermez. |
