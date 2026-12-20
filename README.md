# AtomKafa Eğitim Yayınları web sitesi

Statik site. `main` dalına her gönderimde GitHub Actions siteyi üretir ve GitHub Pages'e yayınlar.

## Nasıl güncellenir

| Ne | Nerede |
|---|---|
| Kitaplar (Ürünlerimiz) | `data/urunler.json` |
| Testler ve cevap anahtarları | `data/kitaplar.json` + PDF'ler `src/pdf/` |
| Sınıf PDF'leri | `data/pdfler.json` |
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
