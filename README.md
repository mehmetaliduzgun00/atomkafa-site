# AtomKafa Eğitim web sitesi

Statik site. `main` dalına her gönderimde GitHub Actions siteyi üretir ve GitHub Pages'e yayınlar.

## Nasıl güncellenir

| Ne | Nerede |
|---|---|
| Kitaplar (Ürünlerimiz) | `data/urunler.json` |
| Testler ve cevap anahtarları | `data/kitaplar.json` + PDF'ler `src/pdf/` |
| Sınıf PDF'leri (ana sayfadaki "Son eklenenler" de buradan gelir; `tarih`: `2026-12-22`) | `data/pdfler.json` |
| Bir PDF'nin cevap anahtarı | `data/pdfler.json` içinde `cevap`: `src/pdf/` altındaki PDF ya da `data/kagitlar.json` kodu + tür harfi (`3-mat-paralar-t`) |
| Alan adı, sosyal medya | `data/site.json` |

Kitap basıldıktan sonra kitap kodu ve test numarası **değiştirilmez**; QR kodlar bu linklere gider:

- Cevap anahtarı: `/c/<kitapkodu>-<NN>/`
- YouTube kanalı: `/youtube/`
- Baskı için QR kodlar: `/qr/`

## Yerelde çalıştırma

```
pip install qrcode pillow     # ayrıca poppler-utils (pdftoppm)
python3 build.py              # çıktı: dist/
```
