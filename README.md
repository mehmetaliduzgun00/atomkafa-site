# AtomKafa Eğitim web sitesi

Statik site. `main` dalına her gönderimde GitHub Actions siteyi üretir ve GitHub Pages'e yayınlar.

## Nasıl güncellenir

| Ne | Nerede |
|---|---|
| Kitaplar (Ürünlerimiz) | `data/urunler.json` |
| Testler ve cevap anahtarları | `data/kitaplar.json` + PDF'ler `src/pdf/` |
| Sınıf PDF'leri (ana sayfadaki "Son eklenenler" de buradan gelir; `tarih`: `2026-12-22`) | `data/pdfler.json` |
| Bir PDF'nin cevap anahtarı | `data/pdfler.json` içinde `cevap`: `src/pdf/` altındaki PDF ya da `data/kagitlar.json` kodu + tür harfi (`3-mat-paralar-t`) |
| İnsanların Google'da aradığı konu adı | `data/pdfler.json` içinde `aranan` (her yeni PDF'de yazılır, aşağıya bak) |
| Konu sayfasındaki görselli özet | `data/ozetler.json` + `src/assets/ozet/` (her yeni konuda yazılır, aşağıya bak) |
| Alan adı, sosyal medya | `data/site.json` |

### Google'da bulunma: `aranan`

Her PDF kaydına, insanların Google'a yazdığı kısa konu adı `aranan` alanıyla eklenir. `ad` MEB'deki konu adı olarak kalır.

```json
"ad": "Maddenin Katı, Sıvı ve Gaz Hâli",
"aranan": "Maddenin Hâlleri",
```

- Sayfa başlığı: `Maddenin Hâlleri | Maddenin Katı, Sıvı ve Gaz Hâli (PDF)`
- Google başlığı: `Maddenin Hâlleri – 3. Sınıf Yaprak Test (PDF) | Maddenin Katı, Sıvı ve Gaz Hâli | AtomKafa Eğitim`
- Arada dik çizgi `|` durur; onu, sınıfı, türü ve `(PDF)` yazısını `build.py` ekler, `aranan` alanına yazılmaz.
- Sözü seçerken konuyu Google'da ara, benzer sitelerin en çok kullandığı adı al. Aynı konunun bütün PDF'lerinde aynı söz yazılır. Her kelime büyük harfle başlar, şapkalar korunur (Hâl, Kâğıt).
- Yazılmazsa site yine yayınlanır, ama üretim sırasında uyarı çıkar.

### Konu özeti: `ozet`

Her yeni konu görselli bir özetle paylaşılır. Google PDF'in içindeki konuyu sayfada göremez; özet, konuyu sayfada anlatır.

1. `data/ozetler.json` içine konu için bir kayıt ekle (örnek: `3-fen-maddenin-halleri`). Kullanılan görseller `src/assets/ozet/` altına, en çok 720 piksel genişlikte JPG.
2. Konunun beş türdeki bütün PDF kayıtlarına aynı adı yaz: `"ozet": "3-fen-maddenin-halleri"`.

- Sıra: konu nedir (yazi), görselli kartlar, soru-cevap, en sonda "Bu PDF'te Neler Var?" (liste). Başlıklarda her kelime büyük harfle başlar ("ve", "ile" küçük).
- `kisa`: iki üç cümlelik tanıtım. Test, etkinlik ve defter notu sayfalarında bu ve "Konuyu Oku" düğmesi görünür; özetin tamamı konu anlatımı sayfasındadır.
- Yazı ve görseller konunun kendi PDF'inden alınır, PDF kısaltılmaz. Yüzü görünen çocuk fotoğrafı kullanılmaz.
- Yazılmazsa site yine yayınlanır, ama üretim sırasında uyarı çıkar.

### Google'a son güncelleme tarihi: `lastmod`

Site haritasındaki tarihler kendiliğinden yazılır, elle bir şey yapılmaz. Her üretimde sayfanın içeriği (yazılar, PDF'ler, görseller) bir önceki yayınla karşılaştırılır: değişen ve yeni sayfa o günün tarihini alır, değişmeyen eski tarihini korur. Menü, alt kısım ve renk değişiklikleri sayılmaz.

- Önceki yayının kaydı sitenin kendisindedir: `/tarihler.json`. `data/tarihler.json` yalnız başlangıç ve yedektir, güncellenmesi gerekmez.
- `build.py` içindeki `sayfa_izi` değişirse `IZ_SURUMU` bir artırılır; yoksa bütün sayfalar o gün güncellenmiş görünür.

### Okuduğunu Anlama bölümü

"Okuduğunu Anlama Metinleri" yalnız Türkçede görünen bir içerik türüdür (1-4. sınıf). Aynı metinler Türkçe Etkinlik Kağıtları sayfasının en üstündeki ayrı bölümde de listelenir; sayfaları tektir. `data/pdfler.json` kaydına `"tur": "okuma-metni"`, `"unite": 9` yazılır, `aranan` gerekmez. Her metin ayrı PDF ve ayrı kayıttır; `ad` ile `konu` metnin adıdır (Kayıp Eldiven), `cevap` o yaprağın kodudur (`2-turkce-okuma-e1`), yaprağın adı `data/kagitlar.json` içinde `adlar`a da eklenir. Yeni metin sıradaki yaprak numarasını alır (e4, e5 ...). Bölüm `data/uniteler.json` içinde `"ayri": true` ile işaretlidir ve hep listenin sonunda durur.

### 4 İşlem Becerisi bölümü

"4 İşlem Becerisi" yalnız Matematikte görünen bir içerik türüdür (1-4. sınıf): konu paketlerindeki yalnız işlemden oluşan yapraklar, konu öncesi alıştırma olarak ayrı PDF'lerle burada da durur. Konu paketinin kendi PDF'i değişmez. Kayıt: `"tur": "islem-becerisi"`, `unite` o sınıfın Matematik listesindeki son bölüm (1 ve 4. sınıfta 8, 2 ve 3. sınıfta 7), `konu` = `ad`; `aranan` gerekmez. `cevap` paketteki yaprakların kodudur, birden çoksa `+` ile: `2-mat-toplama-cikarma-problemleri-e1+2`. Yeni cevap görseli eklenmez, basılı QR'lar aynı kalır. Karenin simgesi için ad `data/uniteler.json` içindeki bölüme de yazılır.

Kitap basıldıktan sonra kitap kodu ve test numarası **değiştirilmez**; QR kodlar bu linklere gider:

- Cevap anahtarı: `/c/<kitapkodu>-<NN>/`
- YouTube kanalı: `/youtube/`
- Baskı için QR kodlar: `/qr/`

## Yerelde çalıştırma

```
pip install qrcode pillow     # ayrıca poppler-utils (pdftoppm)
python3 build.py              # çıktı: dist/
```
