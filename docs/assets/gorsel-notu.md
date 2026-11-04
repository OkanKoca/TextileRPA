# Sipariş akışı, panel taslağı ve ürün görseli

[Demo tişörtünü](../../simulation/static/tisort.png) yerleşik `image_gen` aracıyla oluşturduk.

<details>
<summary>Ürün görselinin üretim komutu</summary>

```text
Use case: product-mockup
Create one photorealistic square retail catalogue photograph of a single neatly folded plain black cotton crew-neck T-shirt, lying centered and upright on a seamless warm light stone cream background. The collar is clearly visible near the top of the folded shirt. Show the complete folded garment, surrounded by a small even margin of empty background on every side. Slightly angled overhead studio view, soft natural daylight from upper left, a delicate short shadow, detailed true black knitted cotton texture, subtle creases and realistic ribbed collar stitching. Minimalist premium textile product photography for an e-commerce simulation. No print, no text, no visible labels, no tags, no logos, no branding, no people, no hands, no other objects, no props or interface elements.
```

</details>

[Sipariş akışını](akis.png) ve [örnek paneli](panel.png) yerleşik OpenAI görsel üretim aracıyla (`image_gen`) oluşturduk. Paneldeki saatler kurgusaldır.

<details>
<summary>Sipariş akışının üretim komutu</summary>

```text
Use case: infographic-diagram
Create one very wide, ultra-landscape horizontal diagram, approximately 2.7:1 aspect ratio, for a Turkish textile order automation project. On an unbroken warm off-white background, place four equally spaced, generously sized, beautifully drawn pictograms in a single flat row. Use three clearly visible straight solid teal horizontal right-pointing arrows between adjacent pictograms. Each arrow should sit at icon mid-height. Even optical weight, consistent thickness and size. Clean editorial vector art, confident deep navy outlines, petrol teal fills, restrained golden amber, small cream highlights, simple dimensional form. No outer frames, tiles, shadows or ornaments.
1. A navy bank card with amber chip and a single teal checkmark badge. Beneath, centered, spell “Ödeme” with dotted capital Ö.
2. A neatly folded black T-shirt on a short warehouse shelf, a small amber hangtag marked “M”. Beneath, centered, spell “Stok”.
3. A single white invoice paper with a folded corner, a few unlettered horizontal lines and a teal checkmark badge. Beneath, centered, spell “Fatura”.
4. A closed kraft cardboard shipping parcel sealed with tape. Beneath, centered, spell “Kargo”.
Use only the four large bold legible Turkish labels Ödeme, Stok, Fatura, Kargo, one under each icon, aligned on a shared baseline, and the tiny M size tag. No other text or numbers, no slogan, no title, no humans, no UI, no decorative linework, no watermark. Keep all four groups completely visible within the canvas.
```

</details>

<details>
<summary>Panel taslağının üretim komutu</summary>

```text
Use case: ui-mockup
Asset type: Turkish desktop web app concept screenshot for TextileRPA documentation.
Create a polished, front-facing flat landscape 16:9 full-bleed desktop screenshot. The entire image is the actual UI, no surrounding computer, browser chrome, perspective, shadow frame or decoration. Design a modern Turkish textile-order automation tracking page. Focused information hierarchy, professional enterprise typography with clear Turkish glyphs, warm off-white background, dark navy type, petrol teal success states and amber pending state.
A lean deep navy top navigation bar with a small original woven ribbon icon, white wordmark “TextileRPA” on the left, and an amber outlined badge “Simülasyon” on the right. Below it, generous margins and a large bold page title “Sipariş takibi” with monospaced “SIP-1001” beside it. Two well aligned main sections of equal height, flat white surfaces with fine borders, restrained corner radius.
Left section, 40% width: a beautiful tactile studio product photo of a single unbranded neatly folded black cotton crewneck T-shirt, lit from the upper left on a pale warm grey studio background. Beneath photo, product title “Basic Tişört” and one detail line “Siyah  ·  M  ·  1 adet”.
Right section, 60% width: title “İşlem geçmişi” and a clean vertical timeline with four evenly spaced steps. First three teal check icons, last one amber clock icon, connected by a fine line. Set each step in large readable navy text and right align smaller tabular time. Use exactly these four rows in order:
“Ödeme doğrulandı”      “09:01”
“Stok kontrol edildi”   “09:02”
“Fatura oluşturuldu”    “09:03”
“Kargo hazırlığı”       “Bekliyor”
Include only quoted Turkish copy with no quotation marks, keep spelling and all diacritics exact. No extra text, placeholder words, statistics, sidebar, watermarks, brand logos, human names or people.
```

</details>
