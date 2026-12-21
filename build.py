#!/usr/bin/env python3
"""AtomKafa sitesi üretici.

data/site.json ve data/kitaplar.json dosyalarını okur, `dist/` klasörüne
statik siteyi yazar. Her test için kalıcı linkler ve yazdırılabilir QR
kodları üretir:

    /c/<kitapkodu>-<no>/   cevap anahtarı  (QR: "Cevap Anahtarı")
    /v/<kitapkodu>-<no>/   çözüm videosu   (QR: "Çözüm Videosu")
    /k/<kitapkodu>/        kitabın tüm testleri
    /qr/                   yazdırma sayfası (menüde yok)

Kullanım:  python3 build.py
"""
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

import qrcode
from qrcode.image.svg import SvgPathImage

KOK = Path(__file__).resolve().parent
SRC = KOK / "src"
DIST = KOK / "dist"

site = json.loads((KOK / "data/site.json").read_text(encoding="utf-8"))
veri = json.loads((KOK / "data/kitaplar.json").read_text(encoding="utf-8"))
urunler = json.loads((KOK / "data/urunler.json").read_text(encoding="utf-8"))["urunler"]
pdf_veri = json.loads((KOK / "data/pdfler.json").read_text(encoding="utf-8"))
ALAN = site["alan_adi"].strip().rstrip("/")
BASE_URL = f"https://{ALAN}"

e = html.escape

VARSAYILAN_ACIKLAMA = ("AtomKafa Eğitim: ilkokul 1, 2, 3 ve 4. sınıflar için Maarif Modeli (TYMM) uyumlu "
                       "etkinlik, yaprak test, defter notu ve konu anlatımı. Ücretsiz PDF indir, yazdır; QR ile cevap anahtarına ulaş.")

ATOM_SVG = """<svg class="atom" viewBox="0 0 100 100" aria-hidden="true">
<circle cx="50" cy="50" r="46" fill="#FDEFD6"/>
<g fill="none" stroke="#14213D" stroke-width="5">
<ellipse cx="50" cy="50" rx="38" ry="14"/>
<ellipse cx="50" cy="50" rx="38" ry="14" transform="rotate(60 50 50)"/>
<ellipse cx="50" cy="50" rx="38" ry="14" transform="rotate(120 50 50)"/>
</g><circle cx="50" cy="50" r="10" fill="#F28C28"/>
<circle cx="88" cy="50" r="5" fill="#D64541"/></svg>"""

KAHRAMAN_SVG = """<svg viewBox="0 0 400 400" role="img" aria-label="Gülümseyen atom">
<circle cx="200" cy="200" r="190" fill="#F28C28" opacity=".18"/>
<g fill="none" stroke="#14213D" stroke-width="12" stroke-linecap="round">
<ellipse cx="200" cy="200" rx="165" ry="62"/>
<ellipse cx="200" cy="200" rx="165" ry="62" transform="rotate(60 200 200)"/>
<ellipse cx="200" cy="200" rx="165" ry="62" transform="rotate(120 200 200)"/>
</g>
<circle cx="200" cy="200" r="70" fill="#F28C28" stroke="#14213D" stroke-width="10"/>
<circle cx="176" cy="188" r="9" fill="#14213D"/><circle cx="224" cy="188" r="9" fill="#14213D"/>
<path d="M172 216 q28 26 56 0" fill="none" stroke="#14213D" stroke-width="9" stroke-linecap="round"/>
<circle cx="160" cy="210" r="9" fill="#D64541" opacity=".6"/><circle cx="240" cy="210" r="9" fill="#D64541" opacity=".6"/>
<circle cx="365" cy="200" r="16" fill="#D64541"/>
<circle cx="117" cy="57" r="16" fill="#14213D"/>
<circle cx="117" cy="343" r="16" fill="#F28C28" stroke="#14213D" stroke-width="6"/>
</svg>"""

FONT = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Andika:wght@400;700'
        '&family=Fredoka:wght@400;600&display=swap" rel="stylesheet">')


def test_kodu(kitap, test):
    return f"{kitap['kod']}-{int(test['no']):02d}"


def yaz(yol, icerik):
    hedef = DIST / yol
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(icerik, encoding="utf-8")


def sayfa(yol, baslik, govde, aktif="", aciklama="", noindex=False):
    """yol: dist içindeki dosya yolu. Varlık linkleri göreli üretilir."""
    derinlik = yol.count("/")
    k = "../" * derinlik  # köke göreli önek

    def m(href, ad, anahtar):
        cur = ' aria-current="page"' if aktif == anahtar else ""
        return f'<a href="{k}{href}"{cur}>{ad}</a>'

    def acilir(ad, anahtar, klasor, ilk=""):
        cur = ' aria-current="page"' if aktif == anahtar else ""
        ogeler = ilk + "".join(f'<a href="{k}{klasor}/{n}/index.html">{n}. Sınıf</a>' for n in range(1, 5))
        return (f'<div class="acilir"><button class="acilir-dugme" type="button" aria-haspopup="true"{cur}>{ad} '
                f'<span aria-hidden="true">▾</span></button><div class="acilir-menu">{ogeler}</div></div>')

    menu = "".join([
        m("index.html", "Ana Sayfa", "ana"),
        acilir("Ürünlerimiz", "urun", "urunlerimiz", f'<a href="{k}urunlerimiz/index.html">Tüm kitaplar</a>'),
        acilir("Sınıflar", "sinif", "sinif"),
        m("planlar/index.html", "Planlar", "plan"),
        m("iletisim/index.html", "İletişim", "iletisim"),
        m("hakkimizda/index.html", "Hakkımızda", "hak"),
    ])
    sosyal = ""
    if site.get("instagram"):
        sosyal += f'<li><a href="{e(site["instagram"])}" rel="noopener">Instagram</a></li>'
    if site.get("youtube"):
        sosyal += f'<li><a href="{e(site["youtube"])}" rel="noopener">YouTube</a></li>'
    if site.get("eposta"):
        sosyal += f'<li><a href="mailto:{e(site["eposta"])}">{e(site["eposta"])}</a></li>'
    if not sosyal:
        sosyal = "<li>Yakında</li>"
    robots = '<meta name="robots" content="noindex">' if noindex else ""
    tam_baslik = (f"{baslik} | {site['site_adi']}" if baslik else
                  "AtomKafa Eğitim | İlkokul Etkinlik, Yaprak Test ve Defter Notları")
    aciklama = aciklama or VARSAYILAN_ACIKLAMA
    kanonik = BASE_URL + "/" + (yol[:-len("index.html")] if yol.endswith("index.html") else yol)
    sema = ""
    if yol == "index.html":
        sema = ('<script type="application/ld+json">' + json.dumps({
            "@context": "https://schema.org", "@type": "WebSite",
            "name": site["site_adi"], "alternateName": "AtomKafa", "url": BASE_URL + "/",
            "logo": BASE_URL + "/assets/favicon-512.png", "description": VARSAYILAN_ACIKLAMA,
            "sameAs": [u for u in (site.get("instagram"), site.get("youtube")) if u],
        }, ensure_ascii=False) + "</script>")
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(tam_baslik)}</title>
<meta name="description" content="{e(aciklama)}">
<link rel="canonical" href="{e(kanonik)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(site['site_adi'])}">
<meta property="og:locale" content="tr_TR">
<meta property="og:title" content="{e(tam_baslik)}">
<meta property="og:description" content="{e(aciklama)}">
<meta property="og:url" content="{e(kanonik)}">
<meta property="og:image" content="{BASE_URL}/assets/paylasim.png">
<meta name="twitter:card" content="summary">
{sema}
{robots}
<meta name="theme-color" content="#FDEFD6">
<link rel="icon" href="{k}favicon.ico" sizes="any">
<link rel="icon" href="{k}assets/favicon-48.png" type="image/png" sizes="48x48">
<link rel="icon" href="{k}assets/favicon-96.png" type="image/png" sizes="96x96">
<link rel="icon" href="{k}assets/favicon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="{k}assets/apple-touch-icon.png">
{FONT}
<link rel="stylesheet" href="{k}assets/style.css">
<script data-goatcounter="https://atomkafa.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>
<header class="ust"><div class="kapsayici">
<a class="logo" href="{k}index.html"><img class="logo-resim" src="{k}assets/logo.png" alt="" width="52" height="52"><span>Atom<b>Kafa</b></span></a>
<nav class="menu" aria-label="Ana menü">{menu}</nav>
</div></header>
<main>
{govde}
</main>
<footer class="altbilgi"><div class="kapsayici">
<div><h4>{e(site['site_adi'])}</h4><p>1-4. sınıflar için Maarif Modeli (TYMM) uyumlu etkinlik, yaprak test ve defter notları.</p></div>
<div><h4>Sayfalar</h4><ul>
<li><a href="{k}urunlerimiz/index.html">Ürünlerimiz</a></li>
<li><a href="{k}cevap-anahtarlari/index.html">Cevap Anahtarları</a></li>
<li><a href="{k}planlar/index.html">Planlar</a></li>
<li><a href="{k}iletisim/index.html">İletişim</a></li>
<li><a href="{k}hakkimizda/index.html">Hakkımızda</a></li></ul></div>
<div><h4>Bizi takip edin</h4><ul>{sosyal}</ul></div>
<p class="telif">© {e(site['site_adi'])} · Yazar: {e(site['yazar'])}</p>
</div></footer>
</body>
</html>
"""


def youtube_id(link):
    if not link:
        return ""
    for desen in (r"youtu\.be/([\w-]{11})", r"[?&]v=([\w-]{11})",
                  r"/shorts/([\w-]{11})", r"/embed/([\w-]{11})", r"/live/([\w-]{11})"):
        bul = re.search(desen, link)
        if bul:
            return bul.group(1)
    return ""


_gorsel_onbellek = {}


def pdf_gorselleri(pdf_adi):
    """PDF sayfalarını telefonda da açılsın diye JPEG'e çevirir (pdftoppm gerekir)."""
    if pdf_adi in _gorsel_onbellek:
        return _gorsel_onbellek[pdf_adi]
    kok = Path(pdf_adi).stem
    hedef = DIST / "pdf" / "sayfalar"
    hedef.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=85", "-scale-to", "1400",
                    str(SRC / "pdf" / pdf_adi), str(hedef / kok)], check=True)
    dosyalar = sorted(hedef.glob(f"{kok}-*.jpg"), key=lambda d: int(d.stem.rsplit("-", 1)[1]))
    _gorsel_onbellek[pdf_adi] = [d.relative_to(DIST).as_posix() for d in dosyalar]
    return _gorsel_onbellek[pdf_adi]


# ---------------------------------------------------------------- sayfalar

def kitap_kapagi(u, k=""):
    """CSS ile çizilmiş kitap kapağı (gerçek kapak görselleri gelince değişir)."""
    return f"""<div class="kapak kapak-{e(u['renk'])}">
<span class="kapak-sinif">{int(u['sinif'])}</span>
<span class="kapak-tur">{e(u['tur'])}</span>
<span class="kapak-ad">{e(u['ad'])}</span>
<img class="kapak-logo" src="{k}assets/logo.png" alt="">
<span class="kapak-marka">AtomKafa</span></div>"""


def urun_karti(u, k=""):
    bilgi = f"""<article class="urun">{kitap_kapagi(u, k)}
<div class="urun-bilgi"><div class="ust-bilgi"><span class="rozet rozet-turuncu">{int(u['sinif'])}. Sınıf</span><span class="rozet">{e(u['ders'])}</span></div>
<h3>{e(u['ad'])}</h3><p>{e(u['aciklama'])}</p>"""
    if not site.get("satis_acik"):
        # Satış kapalı: yalnızca tanıtım (fiyat, satın al, "çok yakında" yok).
        return bilgi + "</div></article>"
    fiyat = e(u["fiyat"]) if u.get("fiyat") else ""
    if u.get("link"):
        dugme = f'<a class="btn btn-ana" href="{e(u["link"])}" rel="noopener">Satın al</a>'
    else:
        dugme = '<span class="rozet rozet-yakinda">Çok yakında</span>'
    return bilgi + f"""
<div class="urun-alt"><span class="fiyat">{fiyat}</span>{dugme}</div></div></article>"""


def kitap_maket(u, sinif_ek=""):
    """Kapağı ve sırtı olan üç boyutlu kitap maketi (gerçek kapak görseli gelince değişir)."""
    return f"""<div class="kitap {sinif_ek}"><div class="kitap-ic kapak-{e(u['renk'])}">
<span class="km-ust">AtomKafa Eğitim</span>
<span class="km-sinif">{int(u['sinif'])}<small>. sınıf</small></span>
<span class="km-ad">{e(u['ad'])}</span>
<span class="km-tur">{e(u['tur'])} · {e(u['ders'])}</span>
<img class="km-logo" src="assets/logo.png" alt=""></div></div>"""


def ana_sayfa():
    vitrin = "".join(f"""<a class="yayin" href="urunlerimiz/index.html">{kitap_maket(u)}
<span class="yayin-sinif">{int(u['sinif'])}. Sınıf · {e(u['ders'])}</span>
<span class="yayin-ad">{e(u['ad'])}</span>
<span class="yayin-tur">{e(u['tur'])}</span></a>""" for u in urunler[:4])
    yigin = "".join(kitap_maket(u, f"yigin-{i}") for i, u in enumerate(urunler[:3]))
    siniflar = "".join(f"""<a class="sinif-satir" href="sinif/{n}/index.html">
<span class="ss-no">{n}</span><span class="ss-ad">{n}. Sınıf</span><span class="ss-ok">→</span></a>""" for n in range(1, 5))
    govde = f"""
<section class="p-kahraman"><div class="kapsayici p-kahraman-izgara">
<div>
<p class="p-ust">AtomKafa Eğitim</p>
<h1 class="p-baslik">Merakla öğrenen<br>çocuklar için.</h1>
<p class="p-giris">İlkokul 1-4. sınıflar için Türkiye Yüzyılı Maarif Modeli'ne uygun etkinlik, yaprak test ve defter notları. Basılı ve PDF olarak.</p>
<div class="dugmeler">
<a class="btn btn-lacivert" href="urunlerimiz/index.html">Kitaplarımızı inceleyin</a>
<a class="p-link" href="cevap-anahtarlari/index.html">Cevap anahtarları →</a>
</div>
</div>
<div class="p-yigin" aria-hidden="true">{yigin}</div>
</div></section>

<section class="p-serit"><div class="kapsayici p-serit-ic">
<span>Maarif Modeli uyumlu</span><span>1-4. sınıf</span><span>QR ile cevap anahtarı</span><span>Basılı ve PDF</span>
</div></section>

<section class="p-bolum"><div class="kapsayici">
<div class="p-bolum-ust"><div><p class="p-ust">Kitaplarımız</p><h2 class="p-h2">Sınıfta ve evde<br>güvenle kullanılan kaynaklar</h2></div>
<a class="p-link" href="urunlerimiz/index.html">Tümünü gör →</a></div>
<div class="yayin-izgara">{vitrin}</div>
</div></section>

<section class="p-bolum p-beyaz"><div class="kapsayici p-uclu">
<div class="p-uclu-baslik"><p class="p-ust">Ürün ailesi</p><h2 class="p-h2">Üç ürün,<br>tek bir yaklaşım.</h2></div>
<div class="p-madde"><span class="p-num">01</span><h3>Etkinlikler</h3><p>Kazanımları oyunla buluşturan, renkli ve uygulamalı etkinlik sayfaları.</p></div>
<div class="p-madde"><span class="p-num">02</span><h3>Yaprak Testler</h3><p>Her kazanım için ölçme sayfaları. Her testte kendi cevap anahtarına giden bir QR kod.</p></div>
<div class="p-madde"><span class="p-num">03</span><h3>Defter Notları</h3><p>Konuları sade, düzenli ve akılda kalıcı biçimde özetleyen notlar.</p></div>
</div></section>

<section class="p-bolum"><div class="kapsayici p-ikili">
<div class="p-telefon" aria-hidden="true"><div class="p-telefon-ekran">
<div class="pt-ust">atomkafatv.com</div>
<div class="pt-sayfa"><span class="pt-baslik"></span><span class="pt-satir"></span><span class="pt-satir kisa"></span>
<span class="pt-kutu"><i></i><i class="y"></i><i></i><i></i></span><span class="pt-satir"></span>
<span class="pt-kutu"><i></i><i></i><i class="y"></i><i></i></span><span class="pt-satir kisa"></span>
<span class="pt-kutu"><i class="y"></i><i></i><i></i><i></i></span></div>
</div></div>
<div>
<p class="p-ust">Cevap anahtarı</p>
<h2 class="p-h2">Okut, karşılaştır,<br>öğren.</h2>
<p class="p-metin">Her sayfanın üzerindeki QR kod, o sayfanın cevapları yeşille işlenmiş hâlini telefonda açar. Öğrenci kendi kâğıdını birebir karşılaştırır; veli ve öğretmen kontrolü saniyeler sürer.</p>
<form class="p-kod" action="#" autocomplete="off">
<label for="test-kodu">QR'ın altındaki kod</label>
<div><input id="test-kodu" name="kod" placeholder="ör. m3-01" required><button class="btn btn-lacivert" type="submit">Aç</button></div>
</form>
</div>
</div></section>

<section class="p-bolum p-alinti-bolum"><div class="kapsayici">
<p class="p-ust">Hakkımızda</p>
<blockquote class="p-alinti">“Çocuklara ezberlemeyi değil, merak etmeyi öğretmek istiyoruz. Her sayfayı bir öğrencinin gözünden, bir öğretmenin titizliğiyle hazırlıyoruz.”</blockquote>
<p class="p-imza"><b>{e(site['yazar'])}</b><br>AtomKafa Eğitim</p>
<p style="margin-top:1.5rem"><a class="p-link" href="hakkimizda/index.html">Hakkımızda →</a></p>
</div></section>

<section class="p-bolum p-beyaz"><div class="kapsayici p-ikili p-ikili-ters">
<div><p class="p-ust">Sınıflar</p><h2 class="p-h2">Sınıfınızı seçin.</h2>
<p class="p-metin">Her sınıfın ürünlerine ve cevap anahtarlarına tek sayfadan ulaşın.</p></div>
<div class="sinif-liste">{siniflar}</div>
</div></section>

<section class="p-son"><div class="kapsayici p-son-ic">
<h2 class="p-h2">Yeni içeriklerden<br>ilk siz haberdar olun.</h2>
<div class="dugmeler">
<a class="btn btn-ana" href="{e(site.get('instagram') or '#')}" rel="noopener">Instagram</a>
<a class="btn btn-ikincil" href="youtube/index.html">YouTube</a>
</div></div></section>

<script>
document.querySelector(".p-kod").addEventListener("submit", function (ev) {{
  ev.preventDefault();
  var kod = document.getElementById("test-kodu").value.trim().toLocaleLowerCase("tr")
    .replace(/ı/g, "i").replace(/\\s+/g, "").replace(/[^a-z0-9-]/g, "");
  if (kod) location.href = "c/" + kod + "/index.html";
}});
</script>
"""
    yaz("index.html", sayfa("index.html", "", govde, aktif="ana"))


def magaza_sayfasi():
    sekmeler = '<button class="filtre" type="button" aria-pressed="true" data-sinif="hepsi">Tümü</button>' + "".join(
        f'<button class="filtre" type="button" aria-pressed="false" data-sinif="{n}">{n}. Sınıf</button>' for n in range(1, 5))
    gruplar = []
    for n in range(1, 5):
        urun = [u for u in urunler if int(u["sinif"]) == n]
        icerik = (f'<div class="urun-izgara">{"".join(urun_karti(u, "../") for u in urun)}</div>' if urun else
                  '<p class="bos" style="text-align:left">Bu sınıfın ürünleri çok yakında.</p>')
        gruplar.append(f"""<section class="urun-grup" id="sinif-{n}" data-sinif="{n}">
<div class="urun-grup-ust"><h2 class="p-h2"><span class="ug-no">{n}</span>. Sınıf</h2>
<a class="p-link" href="{n}/index.html">Yalnızca {n}. sınıf →</a></div>{icerik}</section>""")
    govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Ürünlerimiz</p><h1 class="p-baslik">Ürünlerimiz</h1>
<p class="p-giris">AtomKafa kitapları, sınıflara göre.</p>
<div class="filtreler urun-sekmeler">{sekmeler}</div></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{"".join(gruplar)}</div></section>
<script>
(function () {{
  var butonlar = document.querySelectorAll(".urun-sekmeler .filtre"), gruplar = document.querySelectorAll(".urun-grup");
  function sec(s) {{
    butonlar.forEach(function (b) {{ b.setAttribute("aria-pressed", String(b.dataset.sinif === s)); }});
    gruplar.forEach(function (g) {{ g.hidden = s !== "hepsi" && g.dataset.sinif !== s; }});
  }}
  butonlar.forEach(function (b) {{ b.addEventListener("click", function () {{ sec(b.dataset.sinif); }}); }});
  var m = location.hash.match(/sinif-(\\d)/); if (m) sec(m[1]);
}})();
</script>"""
    yaz("urunlerimiz/index.html", sayfa("urunlerimiz/index.html", "Ürünlerimiz", govde, aktif="urun"))

    for n in range(1, 5):
        urun = [u for u in urunler if int(u["sinif"]) == n]
        icerik = (f'<div class="urun-izgara">{"".join(urun_karti(u, "../../") for u in urun)}</div>' if urun else
                  '<p class="bos" style="text-align:left">Bu sınıfın kitapları çok yakında.</p>')
        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Ürünlerimiz</p><h1 class="p-baslik">{n}. Sınıf Kitapları</h1>
<p class="p-giris">AtomKafa {n}. sınıf kitapları.</p></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{icerik}
<p style="margin-top:2.5rem"><a class="p-link" href="../index.html">Tüm kitaplar →</a></p></div></section>"""
        yaz(f"urunlerimiz/{n}/index.html", sayfa(f"urunlerimiz/{n}/index.html", f"{n}. Sınıf Kitapları", govde, aktif="urun"))


def pdf_satiri(d):
    """Sınıf sayfasındaki tek PDF satırı. Ücretsizse tıklayınca açılır/iner, değilse satış linkine gider."""
    ucretsiz = d.get("ucretsiz", True) and d.get("dosya")
    if ucretsiz:
        href = "../../pdf/" + d["dosya"]
        rozet, eylem, ek = "Ücretsiz", "İndir ↓", ' download'
    else:
        href = d.get("link") or "#"
        rozet, eylem, ek = "Kitapta", "İncele →", ' rel="noopener"'
    return (f'<a class="pdf-satir" href="{e(href)}"{ek}>'
            f'<span class="cs-ad">{e(d["ad"])}<small>{e(d.get("ders", ""))}</small></span>'
            f'<span class="pdf-rozet{" pdf-ucretsiz" if ucretsiz else ""}">{rozet}</span>'
            f'<span class="pdf-eylem">{eylem}</span></a>')


def sinif_sayfalari():
    for n in range(1, 5):
        pdfler = [d for d in pdf_veri["pdfler"] if int(d["sinif"]) == n]
        kategoriler = []
        for kat in pdf_veri["kategoriler"]:
            ogeler = [d for d in pdfler if d.get("kategori") == kat]
            if ogeler:
                satirlar = "".join(pdf_satiri(d) for d in ogeler)
                icerik = f'<div class="cevap-liste">{satirlar}</div>'
            else:
                icerik = '<p class="pdf-yakinda">Çok yakında</p>'
            kategoriler.append(f'<div class="pdf-kategori"><h3>{e(kat)}</h3>{icerik}</div>')
        urun_html = f'<div class="pdf-izgara">{"".join(kategoriler)}</div>'
        satir = []
        for kitap in veri["kitaplar"]:
            if int(kitap["sinif"]) != n:
                continue
            for t in kitap["testler"]:
                kod = test_kodu(kitap, t)
                satir.append(f'''<a class="cevap-satir" href="../../c/{kod}/index.html">
<span class="cs-kod">{kod}</span><span class="cs-ad">{e(t['baslik'])}<small>{e(kitap['ad'])}</small></span><span class="ss-ok">→</span></a>''')
        cevap_html = (f'<div class="cevap-liste">{"".join(satir)}</div>' if satir else
                      '<p class="bos">Bu sınıfın cevap anahtarları kitaplar çıktıkça burada olacak.</p>')
        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Sınıflar</p><h1 class="p-baslik">{n}. Sınıf</h1>
<p class="p-giris">{n}. sınıf konu anlatımı, etkinlik, yaprak test ve defter notu PDF'leri. Çoğu ücretsiz: tıkla, indir, yazdır.</p></div></section>
<section class="p-bolum" style="padding-top:2rem"><div class="kapsayici">
<h2 class="p-h2" style="margin-bottom:2rem">PDF'ler</h2>{urun_html}</div></section>
<section class="p-bolum p-beyaz"><div class="kapsayici">
<h2 class="p-h2" style="margin-bottom:2rem">Cevap anahtarları</h2>{cevap_html}</div></section>"""
        yaz(f"sinif/{n}/index.html", sayfa(f"sinif/{n}/index.html", f"{n}. Sınıf Etkinlik, Yaprak Test ve Defter Notları", govde, aktif="sinif",
                  aciklama=f"{n}. sınıf ücretsiz etkinlik, yaprak test, defter notu ve konu anlatımı PDF'leri. Maarif Modeli (TYMM) uyumlu, indir ve yazdır. Cevap anahtarları AtomKafa'da."))


def bilgi_sayfalari():
    planlar = """<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Planlar</p><h1 class="p-baslik">Planlar</h1>
<p class="p-giris">Öğretmenlerimiz için Maarif Modeli'ne uygun yıllık ve haftalık planlar.</p></div></section>
<section class="p-bolum" style="padding-top:2rem"><div class="kapsayici">
<div class="yakinda"><h3>Planlar çok yakında burada.</h3><p>Yeni planlar eklendiğinde Instagram hesabımızdan duyuracağız.</p></div>
</div></section>"""
    yaz("planlar/index.html", sayfa("planlar/index.html", "Planlar", planlar, aktif="plan"))

    kanallar = []
    if site.get("eposta"):
        kanallar.append(f'<a class="iletisim-kart" href="mailto:{e(site["eposta"])}"><span class="p-ust">E-posta</span><b>{e(site["eposta"])}</b></a>')
    if site.get("instagram"):
        kanallar.append(f'<a class="iletisim-kart" href="{e(site["instagram"])}" rel="noopener"><span class="p-ust">Instagram</span><b>@atomkafatv</b></a>')
    kanallar.append('<a class="iletisim-kart" href="../youtube/index.html"><span class="p-ust">YouTube</span><b>AtomKafa kanalı</b></a>')
    iletisim = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">İletişim</p><h1 class="p-baslik">Bize ulaşın.</h1>
<p class="p-giris">Soru, öneri ve toplu sipariş talepleriniz için bize yazabilirsiniz.</p></div></section>
<section class="p-bolum" style="padding-top:2rem"><div class="kapsayici"><div class="iletisim-izgara">{"".join(kanallar)}</div></div></section>"""
    yaz("iletisim/index.html", sayfa("iletisim/index.html", "İletişim", iletisim, aktif="iletisim"))

    hak = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Hakkımızda</p><h1 class="p-baslik">Merakla öğrenen<br>çocuklar için.</h1></div></section>
<section class="p-bolum" style="padding-top:2rem"><div class="kapsayici p-ikili">
<div><p class="p-metin" style="margin-top:0">AtomKafa, ilkokul öğrencilerinin merakını canlı tutmak ve öğrenmeyi keyifli hâle getirmek için {e(site['yazar'])} tarafından hazırlanan bir eğitim içerikleri projesidir.</p>
<p class="p-metin">Tüm etkinlik, yaprak test ve defter notlarımız Türkiye Yüzyılı Maarif Modeli öğretim programlarına göre hazırlanır. Her sayfada bir QR kod bulunur; öğrenci cevaplarını kendi kâğıdıyla birebir karşılaştırabilir.</p></div>
<div><blockquote class="p-alinti" style="text-align:left;margin:0 0 1.2rem">“Çocuklara ezberlemeyi değil, merak etmeyi öğretmek istiyoruz.”</blockquote>
<p class="p-imza"><b>{e(site['yazar'])}</b><br>AtomKafa Eğitim</p></div>
</div></section>"""
    yaz("hakkimizda/index.html", sayfa("hakkimizda/index.html", "Hakkımızda", hak, aktif="hak"))


def liste_sayfasi():
    kartlar = []
    for kitap in veri["kitaplar"]:
        for t in kitap["testler"]:
            kod = test_kodu(kitap, t)
            pdf_var = bool(t.get("pdf"))
            vid_var = bool(youtube_id(t.get("video", "")))
            ara = f"{kitap['ad']} {kitap['ders']} {t['baslik']} {kod}".lower()
            kartlar.append(f"""<article class="kart test-kart" data-sinif="{kitap['sinif']}" data-ara="{e(ara)}">
<div class="ust-bilgi"><span class="rozet rozet-turuncu">{kitap['sinif']}. Sınıf</span><span class="rozet">{e(kitap['ders'])}</span><span class="rozet">Test {int(t['no'])}</span></div>
<h3>{e(t['baslik'])}</h3>
<p>{e(kitap['ad'])}</p>
<div class="dugmeler">
<a class="btn btn-ana" href="../c/{kod}/index.html"{'' if pdf_var else ' aria-disabled="true"'}>Cevap Anahtarı</a>
<a class="btn btn-ikincil" href="../v/{kod}/index.html"{'' if vid_var else ' aria-disabled="true"'}>Çözüm Videosu</a>
</div></article>""")
    filtre = '<button class="filtre" aria-pressed="true" data-sinif="hepsi">Tümü</button>' + "".join(
        f'<button class="filtre" aria-pressed="false" data-sinif="{n}">{n}. Sınıf</button>' for n in range(1, 5))
    govde = f"""
<section class="sayfa-baslik"><div class="kapsayici">
<h1>Cevap Anahtarları</h1><p>Kitabını ve testini bul, cevap anahtarına ve çözüm videosuna ulaş.</p>
</div></section>
<section class="bolum" style="padding-top:1rem"><div class="kapsayici">
<input class="arama" type="search" placeholder="Test ara (ör. toplama)" aria-label="Test ara">
<div class="filtreler">{filtre}</div>
<div class="test-listesi">{''.join(kartlar)}</div>
<p class="bos" hidden>Bu aramaya uygun test bulunamadı.</p>
</div></section>
<script>
(function () {{
  var sinif = "hepsi", arama = document.querySelector(".arama");
  var kartlar = document.querySelectorAll(".test-kart"), bos = document.querySelector(".bos");
  var butonlar = document.querySelectorAll(".filtre");
  function uygula() {{
    var q = arama.value.toLocaleLowerCase("tr"), gorunen = 0;
    kartlar.forEach(function (k) {{
      var ok = (sinif === "hepsi" || k.dataset.sinif === sinif) && k.dataset.ara.indexOf(q) !== -1;
      k.hidden = !ok; if (ok) gorunen++;
    }});
    bos.hidden = gorunen > 0;
  }}
  function sec(s) {{
    sinif = s;
    butonlar.forEach(function (b) {{ b.setAttribute("aria-pressed", String(b.dataset.sinif === s)); }});
    uygula();
  }}
  butonlar.forEach(function (b) {{ b.addEventListener("click", function () {{ sec(b.dataset.sinif); }}); }});
  arama.addEventListener("input", uygula);
  var m = location.hash.match(/sinif-(\\d)/); if (m) sec(m[1]);
}})();
</script>
"""
    yaz("cevap-anahtarlari/index.html",
        sayfa("cevap-anahtarlari/index.html", "Cevap Anahtarları", govde, aktif="sinif"))


def test_sayfalari():
    for kitap in veri["kitaplar"]:
        satirlar = []
        testler = kitap["testler"]
        for i, t in enumerate(testler):
            kod = test_kodu(kitap, t)
            no = int(t["no"])
            bilgi = f"{kitap['sinif']}. Sınıf · {kitap['ders']} · Test {no}"
            vid = youtube_id(t.get("video", ""))
            kitap_link = f'../../k/{kitap["kod"]}/index.html'

            onceki = testler[i - 1] if i > 0 else None
            sonraki = testler[i + 1] if i + 1 < len(testler) else None
            gezinme = '<nav class="ca-gezinme" aria-label="Testler arasında gezin">'
            gezinme += (f'<a class="ca-onceki" href="../../c/{test_kodu(kitap, onceki)}/index.html"><small>← Önceki</small>'
                        f'<b>Test {int(onceki["no"])} · {e(onceki["baslik"])}</b></a>' if onceki else '<span></span>')
            gezinme += (f'<a class="ca-sonraki" href="../../c/{test_kodu(kitap, sonraki)}/index.html"><small>Sonraki →</small>'
                        f'<b>Test {int(sonraki["no"])} · {e(sonraki["baslik"])}</b></a>' if sonraki else '<span></span>')
            gezinme += '</nav>'

            if t.get("pdf"):
                pdf = f"../../pdf/{e(t['pdf'])}"
                sayfalar = pdf_gorselleri(t["pdf"])
                gorseller = "".join(
                    f'<figure class="ca-kagit"><img src="../../{g}" alt="Cevap anahtarı, sayfa {j}" loading="{"eager" if j == 1 else "lazy"}">'
                    + (f'<figcaption>Sayfa {j} / {len(sayfalar)}</figcaption>' if len(sayfalar) > 1 else '') + '</figure>'
                    for j, g in enumerate(sayfalar, 1))
                eylemler = (f'<a class="btn btn-lacivert" href="{pdf}" download>PDF\'i indir</a>'
                            f'<a class="btn btn-ikincil" href="{pdf}" target="_blank" rel="noopener">Yazdır / aç</a>'
                            + (f'<a class="btn btn-kirmizi" href="../../v/{kod}/index.html">▶ Çözüm videosu</a>' if vid
                               else '<a class="btn btn-ikincil" href="../../youtube/index.html">▶ YouTube kanalımız</a>'))
                icerik = f'<div class="ca-sayfalar">{gorseller}</div>'
            else:
                eylemler = '<a class="btn btn-ikincil" href="../../youtube/index.html">▶ YouTube kanalımız</a>'
                icerik = ('<div class="ca-bos"><h2 class="p-h2">Cevap anahtarı çok yakında.</h2>'
                          '<p class="p-metin">Bu testin cevap anahtarını hazırlıyoruz. Lütfen daha sonra tekrar bak.</p></div>')
            govde = f"""<section class="ca-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../../sinif/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf</a> › <a href="{kitap_link}">{e(kitap['ad'])}</a></nav>
<p class="p-ust">Cevap anahtarı · Test {no}</p>
<h1 class="ca-baslik">{e(t['baslik'])}</h1>
<p class="ca-bilgi">{e(bilgi)}</p>
<div class="ca-ipucu"><span>💡</span><p>Cevaplar <b class="yesil">yeşil</b> ile işaretlendi. Kendi kâğıdınla karşılaştır, yanlışlarını tekrar çöz.</p></div>
<div class="dugmeler ca-eylemler">{eylemler}</div>
</div></section>
<section class="ca-govde"><div class="kapsayici">{icerik}{gezinme}
<p class="ca-kitap"><a class="p-link" href="{kitap_link}">{e(kitap['ad'])}: tüm testler →</a></p></div></section>"""
            yaz(f"c/{kod}/index.html", sayfa(f"c/{kod}/index.html", f"{t['baslik']} – Cevap Anahtarı",
                                             govde, aktif="sinif", aciklama=f"{bilgi} cevap anahtarı"))

            # Çözüm videosu
            if vid:
                icerik = (f'<div class="video-kutu"><iframe src="https://www.youtube-nocookie.com/embed/{vid}" '
                          'title="Çözüm videosu" allow="accelerometer; autoplay; clipboard-write; encrypted-media; '
                          'gyroscope; picture-in-picture" allowfullscreen></iframe></div>')
            else:
                icerik = ('<div class="ca-bos"><h2 class="p-h2">Çözüm videosu çok yakında.</h2>'
                          '<p class="p-metin">Bu testin çözüm videosunu hazırlıyoruz.</p></div>')
            govde = f"""<section class="ca-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../../sinif/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf</a> › <a href="{kitap_link}">{e(kitap['ad'])}</a></nav>
<p class="p-ust">Çözüm videosu · Test {no}</p><h1 class="ca-baslik">{e(t['baslik'])}</h1><p class="ca-bilgi">{e(bilgi)}</p>
<div class="dugmeler ca-eylemler"><a class="btn btn-lacivert" href="../../c/{kod}/index.html">Cevap anahtarı</a></div>
</div></section>
<section class="ca-govde"><div class="kapsayici">{icerik}</div></section>"""
            yaz(f"v/{kod}/index.html", sayfa(f"v/{kod}/index.html", f"{t['baslik']} – Çözüm Videosu",
                                             govde, aktif="sinif", aciklama=f"{bilgi} çözüm videosu"))

            satirlar.append(f"""<a class="cevap-satir" href="../../c/{kod}/index.html">
<span class="cs-kod">Test {no}</span><span class="cs-ad">{e(t['baslik'])}<small>{'Cevap anahtarı hazır' if t.get('pdf') else 'Çok yakında'}</small></span><span class="ss-ok">→</span></a>""")

        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../../sinif/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf</a></nav>
<p class="p-ust">{kitap['sinif']}. Sınıf · {e(kitap['ders'])}</p><h1 class="p-baslik">{e(kitap['ad'])}</h1>
<p class="p-giris">Testi seç, cevap anahtarını aç.</p></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici"><div class="cevap-liste">{''.join(satirlar)}</div></div></section>"""
        yaz(f"k/{kitap['kod']}/index.html",
            sayfa(f"k/{kitap['kod']}/index.html", kitap["ad"], govde, aktif="sinif"))


def qr_kodlari():
    """Her test için baskıya hazır SVG ve PNG QR kodları + yazdırma sayfası."""
    hucreler = []
    for kitap in veri["kitaplar"]:
        for t in kitap["testler"]:
            kod = test_kodu(kitap, t)
            for tur, harf, etiket in (("cevap", "c", "Cevap Anahtarı"),):
                url = f"{BASE_URL}/{harf}/{kod}/"
                qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2, box_size=20)
                qr.add_data(url)
                qr.make(fit=True)
                ad = f"qr/{kod}-{tur}"
                (DIST / "qr").mkdir(parents=True, exist_ok=True)
                qr.make_image(image_factory=SvgPathImage).save(str(DIST / f"{ad}.svg"))
                qr.make_image(fill_color="#14213D", back_color="white").save(str(DIST / f"{ad}.png"))
                hucreler.append(f"""<figure class="kart" style="text-align:center;margin:0">
<img src="{kod}-{tur}.png" alt="{etiket} QR" style="width:160px;margin:0 auto">
<figcaption><b style="font-family:Fredoka">{etiket}</b><br><small>{e(kitap['ad'])} · Test {int(t['no'])}</small><br>
<small><code>{e(url)}</code></small><br><small><a href="{kod}-{tur}.svg" download>SVG</a> · <a href="{kod}-{tur}.png" download>PNG</a></small></figcaption></figure>""")
    # Tek, sabit YouTube kanal QR'ı. Sitedeki /youtube/ sayfasına gider; kanal
    # adresi değişse bile basılı QR çalışmaya devam eder.
    url = f"{BASE_URL}/youtube/"
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2, box_size=20)
    qr.add_data(url)
    qr.make(fit=True)
    qr.make_image(image_factory=SvgPathImage).save(str(DIST / "qr/youtube.svg"))
    qr.make_image(fill_color="#14213D", back_color="white").save(str(DIST / "qr/youtube.png"))
    hucreler.insert(0, f"""<figure class="kart" style="text-align:center;margin:0">
<img src="youtube.png" alt="YouTube QR" style="width:160px;margin:0 auto">
<figcaption><b style="font-family:Fredoka">YouTube Kanalımız</b><br><small>Tüm kitaplarda aynı</small><br>
<small><code>{e(url)}</code></small><br><small><a href="youtube.svg" download>SVG</a> · <a href="youtube.png" download>PNG</a></small></figcaption></figure>""")
    govde = f"""<section class="sayfa-baslik"><div class="kapsayici"><h1>QR Kodları</h1>
<p>Baskı için: SVG dosyası her boyutta net çıkar. Bu sayfa arama motorlarında görünmez.</p></div></section>
<section class="bolum" style="padding-top:1rem"><div class="kapsayici">
<div class="test-listesi">{''.join(hucreler)}</div></div></section>"""
    yaz("qr/index.html", sayfa("qr/index.html", "QR Kodları", govde, noindex=True))


def diger():
    govde = """<section class="sayfa-baslik"><div class="kapsayici">
<div class="yakinda"><div class="buyuk">🔍</div><h1>Bu sayfa bulunamadı</h1>
<p>Aradığın sayfa taşınmış ya da hiç olmamış olabilir.</p>
<div class="dugmeler alt-dugmeler"><a class="btn btn-ana" href="/">Ana Sayfa</a>
<a class="btn btn-ikincil" href="/cevap-anahtarlari/">Cevap Anahtarları</a></div></div></div></section>"""
    # 404 her derinlikte açılabildiği için kök-mutlak linkler kullanılır.
    s = sayfa("404.html", "Sayfa bulunamadı", govde, noindex=True)
    s = s.replace('href="assets/', 'href="/assets/').replace('href="index.html', 'href="/index.html') \
         .replace('href="cevap-anahtarlari/', 'href="/cevap-anahtarlari/') \
         .replace('href="favicon.ico', 'href="/favicon.ico')
    yaz("404.html", s)
    yt = site.get("youtube", "").strip()
    if yt:
        govde = (f'<section class="sayfa-baslik"><div class="kapsayici"><h1>YouTube kanalımıza gidiliyor…</h1>'
                 f'<p><a href="{e(yt)}">Açılmazsa buraya dokun.</a></p></div></section>')
        yt_sayfa = sayfa("youtube/index.html", "YouTube", govde, noindex=True).replace(
            "<head>", f'<head>\n<meta http-equiv="refresh" content="0; url={e(yt)}">', 1)
    else:
        govde = ('<section class="sayfa-baslik"><div class="kapsayici"><div class="yakinda"><div class="buyuk">🎬</div>'
                 '<h1>YouTube kanalımız çok yakında!</h1><p>Çözüm videolarımız için takipte kal.</p></div></div></section>')
        yt_sayfa = sayfa("youtube/index.html", "YouTube", govde, noindex=True)
    yaz("youtube/index.html", yt_sayfa)
    if site.get("ozel_alan_adi_aktif"):
        yaz("CNAME", ALAN + "\n")
    yaz(".nojekyll", "")
    yaz("robots.txt", f"User-agent: *\nDisallow: /qr/\nSitemap: {BASE_URL}/sitemap.xml\n")
    urller = ["/", "/urunlerimiz/"] + [f"/urunlerimiz/{n}/" for n in range(1, 5)] + [ "/cevap-anahtarlari/", "/planlar/", "/iletisim/", "/hakkimizda/"] + [f"/sinif/{n}/" for n in range(1, 5)]
    for kitap in veri["kitaplar"]:
        urller.append(f"/k/{kitap['kod']}/")
        for t in kitap["testler"]:
            urller += [f"/c/{test_kodu(kitap, t)}/", f"/v/{test_kodu(kitap, t)}/"]
    yaz("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{BASE_URL}{u}</loc></url>\n" for u in urller) + "</urlset>\n")


def dogrula():
    gorulen = set()
    for kitap in veri["kitaplar"]:
        if not re.fullmatch(r"[a-z0-9]+", kitap["kod"]):
            raise SystemExit(f"Kitap kodu yalnızca küçük harf ve rakam olmalı: {kitap['kod']!r}")
        for t in kitap["testler"]:
            kod = test_kodu(kitap, t)
            if kod in gorulen:
                raise SystemExit(f"Aynı test kodu iki kez var: {kod}")
            gorulen.add(kod)
            if t.get("pdf") and not (SRC / "pdf" / t["pdf"]).exists():
                raise SystemExit(f"PDF bulunamadı: src/pdf/{t['pdf']} ({kod})")


def main():
    dogrula()
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SRC, DIST)
    ana_sayfa()
    magaza_sayfasi()
    sinif_sayfalari()
    bilgi_sayfalari()
    liste_sayfasi()
    test_sayfalari()
    qr_kodlari()
    diger()
    sayi = sum(len(k["testler"]) for k in veri["kitaplar"])
    print(f"Tamam: {len(veri['kitaplar'])} kitap, {sayi} test -> {DIST}")


if __name__ == "__main__":
    main()
