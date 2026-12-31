#!/usr/bin/env python3
"""AtomKafa sitesi üretici.

data/site.json ve data/kitaplar.json dosyalarını okur, `dist/` klasörüne
statik siteyi yazar. Her test için kalıcı linkler ve yazdırılabilir QR
kodları üretir:

    /c/<kitapkodu>-<no>/   cevap anahtarı  (QR: "Cevap Anahtarı")
    /c/<konukodu>-<e|t|n><yaprak>/  dağıtılan kâğıdın cevaplı yaprağı (data/kagitlar.json)
    /v/<kitapkodu>-<no>/   çözüm videosu   (QR: "Çözüm Videosu")
    /k/<kitapkodu>/        kitabın tüm testleri
    /qr/                   yazdırma sayfası (menüde yok)

Kullanım:  python3 build.py
"""
import hashlib
import html
import json
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.parse import urlencode

import qrcode
from qrcode.image.svg import SvgPathImage
from PIL import Image
CSS_SURUM = hashlib.md5((Path(__file__).parent / "src/assets/style.css").read_bytes()).hexdigest()[:8]


def betik(ad, k):
    """Sürüm ekli betik etiketi: tarayıcı eski betiği kullanmasın."""
    surum = hashlib.md5((Path(__file__).parent / "src/assets" / ad).read_bytes()).hexdigest()[:8]
    return f'<script src="{k}assets/{ad}?v={surum}" defer></script>'


KOK = Path(__file__).resolve().parent
SRC = KOK / "src"
DIST = KOK / "dist"

site = json.loads((KOK / "data/site.json").read_text(encoding="utf-8"))
veri = json.loads((KOK / "data/kitaplar.json").read_text(encoding="utf-8"))
# "ornek": true olan kitabın sayfaları durur ama listelerde, aramada ve site haritasında görünmez.
gercek_kitaplar = [k for k in veri["kitaplar"] if not k.get("ornek")]
urunler = json.loads((KOK / "data/urunler.json").read_text(encoding="utf-8"))["urunler"]
kagit_veri = json.loads((KOK / "data/kagitlar.json").read_text(encoding="utf-8"))
pdf_veri = json.loads((KOK / "data/pdfler.json").read_text(encoding="utf-8"))
ozet_veri = json.loads((KOK / "data/ozetler.json").read_text(encoding="utf-8"))["ozetler"]
unite_veri = json.loads((KOK / "data/uniteler.json").read_text(encoding="utf-8"))["dersler"]
ALAN = site["alan_adi"].strip().rstrip("/")
BASE_URL = f"https://{ALAN}"

e = html.escape

# Google'da görünen başlık ve açıklama. Uzun olursa Google sonunu keser (başlık ~60, açıklama ~155 karakter).
ANA_BASLIK = "AtomKafa Eğitim | Eğlenceli İlkokul Etkinlikleri ve Testleri"
VARSAYILAN_ACIKLAMA = ("Atom Kafa ile öğrenmek bir maceraya dönüşüyor! 🚀 1-4. sınıflar için rengârenk etkinlikler, "
                       "yaprak testler, defter notları ve oyunlar. Maarif Modeli ile uyumlu!")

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
        '&display=swap" rel="stylesheet">')


def test_kodu(kitap, test):
    return f"{kitap['kod']}-{int(test['no']):02d}"


def yaz(yol, icerik):
    hedef = DIST / yol
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(icerik, encoding="utf-8")


EKMEK_OK = '<i aria-hidden="true">›</i>'


def ana_sayfa_yolu(govde, k):
    """İç sayfaların sol üstündeki yolun başına "Ana Sayfa" bağlantısını koyar; sayfanın kendi yolu (nav.ekmek) varsa ona ekler."""
    ana = f'<nav class="ekmek" aria-label="Neredeyim"><a class="ekmek-ana" href="{k}index.html"><span aria-hidden="true">🏠</span> Ana Sayfa</a>'
    if '<nav class="ekmek">' in govde:
        return govde.replace('<nav class="ekmek">', ana + EKMEK_OK, 1)
    ust = re.search(r'<section class="(?:p-sayfa-ust|yaprak-ust)[^>]*><div class="kapsayici">', govde)
    if ust:
        return govde[:ust.end()] + "\n" + ana + "</nav>" + govde[ust.end():]
    return f'<div class="kapsayici ekmek-tek">{ana}</nav></div>\n{govde}'


def sayfa(yol, baslik, govde, aktif="", aciklama="", noindex=False):
    """yol: dist içindeki dosya yolu. Varlık linkleri göreli üretilir."""
    derinlik = yol.count("/")
    k = "../" * derinlik  # köke göreli önek
    if derinlik:
        govde = ana_sayfa_yolu(govde, k)

    def m(href, ad, anahtar):
        cur = ' aria-current="page"' if aktif == anahtar else ""
        return f'<a href="{k}{href}"{cur}>{ad}</a>'

    def acilir(ad, anahtar, klasor, ilk="", ogeler=None, renk=""):
        cur = ' aria-current="page"' if aktif == anahtar else ""
        ilk = ilk or f'<a href="{k}{klasor}/index.html">Tüm sınıflar</a>'
        if ogeler is None:
            ogeler = ilk + "".join(f'<a href="{k}{klasor}/{n}/index.html">{n}. Sınıf</a>' for n in range(1, 5))
        if renk:
            ad = f'<i class="tur-nokta" style="background:{renk}"></i>{ad}'
        return (f'<div class="acilir"><button class="acilir-dugme" type="button" aria-haspopup="true"{cur}>{ad} '
                f'<span aria-hidden="true">▾</span></button><div class="acilir-menu">{ogeler}</div></div>')

    cur = lambda anahtar: ' aria-current="page"' if aktif == anahtar else ""

    taban_eposta = ""
    if site.get("eposta"):
        taban_eposta = (f'<a class="taban-eposta" href="mailto:{e(site["eposta"])}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
                        'stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M4 7l8 6 8-6"/></svg>'
                        f'{e(site["eposta"])}</a>')

    def liste_menu(klasor, ogeler):
        return "".join(f'<a class="dd-oge" href="{k}{klasor}/{yol}/index.html"><i style="background:{pr}">{sm}</i>'
                       f'<span><b>{ad}</b><small>{alt}</small></span></a>' for yol, ad, sm, pr, alt in ogeler)

    mega = "".join(
        f'<div class="mega-sinif"><a class="mega-baslik" href="{k}sinif/{n}/index.html">{n}. Sınıf</a>'
        + "".join(f'<div class="mega-ek" style="--p:{pastel};--r:{renk}"><span class="mega-oge mega-ek-bas" tabindex="0"><i style="background:{pastel}">{simge}</i>{ad}<em aria-hidden="true">▸</em></span><div class="mega-ek-alt">'
                  + "".join(f'<a href="{adres}"><i style="background:{pr}">{sm}</i>{oge}</a>' for adres, oge, sm, pr in ogeler)
                  + '</div></div>' for ad, simge, pastel, renk, ogeler in sinif_satirlari(n, k))
        + '</div>' for n in range(1, 5))
    icerik_aktif = aktif in [t[0] for t in TURLER] or aktif in ("sinif", CEVAP_TURU)
    menu = f"""<a href="{k}index.html"{cur("ana")}>Ana Sayfa</a>
<a href="{k}urunlerimiz/index.html"{cur("urun")}>Kitaplarımız</a>
<div class="dd"><button class="dd-dugme" type="button" aria-haspopup="true" aria-expanded="false"{' aria-current="page"' if icerik_aktif else ""}>İçeriklerimiz <span aria-hidden="true">▾</span></button>
<div class="dd-panel mega">{mega}</div></div>
<div class="dd"><button class="dd-dugme" type="button" aria-haspopup="true" aria-expanded="false"{cur("ogr")}>Öğretmenler İçin <span aria-hidden="true">▾</span></button>
<div class="dd-panel liste">{liste_menu("ogretmenler", OGRETMEN_SAYFALARI)}</div></div>
<div class="dd"><button class="dd-dugme" type="button" aria-haspopup="true" aria-expanded="false"{cur("ogrenci")}>Öğrenciler İçin <span aria-hidden="true">▾</span></button>
<div class="dd-panel liste">{liste_menu("ogrenciler", OGRENCI_SAYFALARI)}</div></div>"""
    robots = '<meta name="robots" content="noindex">' if noindex else ""
    tam_baslik = (f"{baslik} | {site['site_adi']}" if baslik else
                  ANA_BASLIK)
    aciklama = aciklama or VARSAYILAN_ACIKLAMA
    kanonik = BASE_URL + "/" + (yol[:-len("index.html")] if yol.endswith("index.html") else yol)
    sema = yandex = ""
    if yol == "index.html":
        yandex = '<meta name="yandex-verification" content="e8776f004e4d34c7">'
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
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline' https://gc.zgo.at; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https://atomkafa.goatcounter.com; connect-src 'self' https://atomkafa.goatcounter.com; frame-src 'none'; object-src 'none'; base-uri 'self'; form-action 'self'; upgrade-insecure-requests">
<meta name="referrer" content="strict-origin-when-cross-origin">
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
{yandex}
{robots}
<meta name="theme-color" content="#DCE7F7">
<link rel="icon" href="{k}assets/atomkafa-simge.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="{k}assets/atomkafa-simge-48.png" type="image/png" sizes="48x48">
<link rel="icon" href="{k}assets/atomkafa-simge-96.png" type="image/png" sizes="96x96">
<link rel="icon" href="{k}assets/atomkafa-simge-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="{k}assets/apple-touch-icon.png">
{FONT}
<link rel="stylesheet" href="{k}assets/style.css?v={CSS_SURUM}">
<script data-goatcounter="https://atomkafa.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>
<header class="tepe"><div class="tepe-ic">
<button class="menu-ac" type="button" aria-expanded="false" aria-controls="ana-menu" aria-label="Menü"><span class="cizgiler" aria-hidden="true"><i></i><i></i><i></i></span></button>
<a class="marka-logo" href="{k}index.html"><img src="{k}assets/logo.png" alt="" width="62" height="62"><b>AtomKafa Eğitim</b></a>
<div class="menuler" id="ana-menu">
<nav class="ana-nav" aria-label="Ana menü">{menu}</nav>
<button class="ara-ac ara-kutu" type="button"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.6"/><path d="M15.5 15.5 L21 21" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg><span>Sitede ara…</span></button>
<nav class="sag-nav" aria-label="Kurumsal"><a href="{k}hakkimizda/index.html"{cur("hak")}>Hakkımızda</a><a href="{k}iletisim/index.html"{cur("ilet")}>Bize Ulaşın</a></nav>
</div>
<button class="ara-ac ara-simge" type="button" aria-label="Sitede ara"><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="10" cy="10" r="6.3" fill="none" stroke="currentColor" stroke-width="2.6"/><path d="M14.8 14.8 L19.8 19.8" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg></button>
</div><svg class="tepe-dalga" viewBox="0 0 1440 60" preserveAspectRatio="none" aria-hidden="true"><path d="M0 0H1440V30C1200 60 960 4 720 30S240 56 0 26Z"/></svg></header>
<div class="arama-katman" id="arama" hidden><div class="arama-kutu" role="dialog" aria-label="Sitede ara">
<div class="arama-ust"><input id="arama-girdi" type="search" placeholder="Ne arıyorsunuz? ör. 3. sınıf yaprak test, m3-01" autocomplete="off">
<button class="arama-kapat" type="button" aria-label="Kapat">✕</button></div>
<ul class="arama-sonuc" id="arama-sonuc"></ul></div></div>
<script>
(function () {{
  var d = document.querySelector(".menu-ac"), m = document.getElementById("ana-menu");
  d.addEventListener("click", function () {{
    var acik = m.classList.toggle("acik");
    d.setAttribute("aria-expanded", String(acik));
  }});
  document.querySelectorAll(".dd-dugme").forEach(function (b) {{
    b.addEventListener("click", function () {{
      var dd = b.parentNode, acik = !dd.classList.contains("acik");
      document.querySelectorAll(".dd.acik").forEach(function (x) {{ x.classList.remove("acik"); x.firstElementChild.setAttribute("aria-expanded", "false"); }});
      if (acik) {{ dd.classList.add("acik"); b.setAttribute("aria-expanded", "true"); }}
    }});
  }});
  var fareli = window.matchMedia("(hover: hover) and (min-width: 1080px)");
  document.querySelectorAll(".mega-ek-bas").forEach(function (b) {{
    b.setAttribute("role", "button");
    b.addEventListener("click", function (ev) {{
      ev.stopPropagation();
      var ek = b.parentNode;
      if (fareli.matches) {{ ek.classList.add("acik"); return; }}
      ek.classList.toggle("acik");
      if (!ek.classList.contains("acik")) ek.blur();
    }});
    // Fareyle gelince açılır ve menüden çıkana kadar açık kalır; alttaki derse inerken liste kaymaz (Ali, 2026-12-26)
    b.addEventListener("mouseenter", function () {{
      if (!fareli.matches) return;
      var ek = b.parentNode, panel = ek.closest(".mega");
      if (ek.classList.contains("acik")) return;
      if (panel) panel.style.minHeight = panel.offsetHeight + "px";
      var sutun = ek.closest(".mega-sinif");
      panel.querySelectorAll(".mega-ek.acik").forEach(function (x) {{
        // Üstteki liste kapanınca alttaki ders yukarı kaymasın: yerini koru, fare sütundan çıkınca toparlanır
        if (x.closest(".mega-sinif") === sutun && (x.compareDocumentPosition(ek) & Node.DOCUMENT_POSITION_FOLLOWING)) {{
          x.style.minHeight = x.offsetHeight + "px";
          requestAnimationFrame(function () {{ requestAnimationFrame(function () {{ x.style.minHeight = "0px"; }}); }});
        }}
        x.classList.remove("acik");
      }});
      ek.style.minHeight = "";
      ek.classList.add("acik");
    }});
  }});
  document.querySelectorAll(".mega-sinif").forEach(function (su) {{
    su.addEventListener("mouseleave", function () {{ su.querySelectorAll(".mega-ek").forEach(function (x) {{ x.style.minHeight = ""; }}); }});
  }});
  document.querySelectorAll(".dd").forEach(function (dd) {{
    dd.addEventListener("mouseleave", function () {{
      if (!fareli.matches) return;
      dd.querySelectorAll(".mega-ek.acik").forEach(function (x) {{ x.classList.remove("acik"); }});
      var mg = dd.querySelector(".mega"); if (mg) mg.style.minHeight = "";
      dd.querySelectorAll(".mega-ek").forEach(function (x) {{ x.style.minHeight = ""; }});
    }});
  }});
  document.addEventListener("click", function (ev) {{
    if (!ev.target.closest(".dd")) document.querySelectorAll(".dd.acik").forEach(function (x) {{ x.classList.remove("acik"); }});
  }});
  var kok = "{k}", kutu = document.getElementById("arama"), girdi = document.getElementById("arama-girdi"),
      liste = document.getElementById("arama-sonuc"), dizin = null;
  function sade(t) {{
    return t.toLocaleLowerCase("tr").normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").replace(/ı/g, "i").replace(/[.]/g, " ").replace(/\\s+/g, " ").trim();
  }}
  function goster() {{
    var q = sade(girdi.value);
    liste.textContent = "";
    if (!q || !dizin) return;
    var kel = q.split(" "), n = 0;
    for (var i = 0; i < dizin.length && n < 12; i++) {{
      var o = dizin[i], t = sade(o.b + " " + o.a + " " + (o.e || ""));
      if (!kel.every(function (w) {{ return t.indexOf(w) > -1; }})) continue;
      var li = document.createElement("li"), a = document.createElement("a"), b = document.createElement("b"), sm = document.createElement("small");
      a.href = kok + o.u; b.textContent = o.b; sm.textContent = o.a; a.appendChild(b); a.appendChild(sm); li.appendChild(a); liste.appendChild(li); n++;
    }}
    if (!n) {{ var li = document.createElement("li"); li.className = "arama-yok"; li.textContent = "Sonuç bulunamadı."; liste.appendChild(li); }}
  }}
  function ac() {{
    kutu.hidden = false; girdi.focus();
    if (!dizin) fetch(kok + "arama.json").then(function (r) {{ return r.json(); }}).then(function (j) {{ dizin = j; goster(); }});
  }}
  document.addEventListener("click", function (ev) {{ if (ev.target.closest(".ara-ac")) ac(); }});
  document.querySelector(".arama-kapat").addEventListener("click", function () {{ kutu.hidden = true; }});
  kutu.addEventListener("click", function (ev) {{ if (ev.target === kutu) kutu.hidden = true; }});
  document.addEventListener("keydown", function (ev) {{ if (ev.key === "Escape") kutu.hidden = true; }});
  girdi.addEventListener("input", goster);
}})();
</script>
<main>
{govde}
</main>
<svg class="taban-dalga" viewBox="0 0 1440 60" preserveAspectRatio="none" aria-hidden="true"><path d="M0 60V30C240 0 480 56 720 30S1200 4 1440 34V60Z"/></svg>
<footer class="taban"><div class="taban-ust">
<div class="taban-marka"><img src="{k}assets/logo.png" alt="" width="84" height="84" loading="lazy"><div><b>AtomKafa Eğitim</b>
<p>Merak eden çocuklar, emek veren öğretmenler ve evde destek olan veliler için hazırlanan, Maarif Modeli uyumlu ücretsiz eğitim içerikleri. Eğlenceli etkinlikler ve keyifli oyunlar yolda!</p></div></div>
<div class="taban-sag"><h4>Bizi Takip Edin</h4><div class="sosyal">
<a href="{e(site.get('instagram') or '#')}" rel="noopener" aria-label="Instagram"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg></a>
<a href="{e(site.get('youtube') or k + 'youtube/index.html')}" rel="noopener" aria-label="YouTube"><svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="4" fill="currentColor"/><path d="M10 9l5 3-5 3z" fill="#DCE7F7"/></svg></a></div>
<h4 class="taban-ulas"><a href="{k}iletisim/index.html">Bize Ulaşın</a></h4>{taban_eposta}</div>
</div>
<div class="taban-alt"><span>© 2026 {e(site['site_adi'])} · {e(site['yazar'])} — Tüm hakları saklıdır.</span>
<nav class="yasal" aria-label="Alt bağlantılar"><a href="{k}hakkimizda/index.html">Hakkımızda</a><a href="{k}kullanim-kosullari/index.html">Kullanım Koşulları</a><a href="{k}gizlilik/index.html">Gizlilik</a><a href="{k}cerezler/index.html">Çerezler</a></nav></div>
</footer>
<a class="basa-don" href="#"><span aria-hidden="true">↑</span>Başa dön</a>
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


def pdf_yolu(pdf_adi):
    """Elle eklenen PDF src/pdf/ altındadır; cevap anahtarları üretimde dist/pdf/ altına yazılır."""
    kaynak = SRC / "pdf" / pdf_adi
    return kaynak if kaynak.exists() else DIST / "pdf" / pdf_adi


def cevap_yapraklari(cevap):
    """Kâğıt kodunun yaprakları: "3-mat-paralar-t" o türün bütün yaprakları, "2-turkce-okuma-e1" yalnız o yaprak,
    "2-mat-carpma-bolme-e3+4" yalnız 3. ve 4. yaprak."""
    kod, harf = cevap.rsplit("-", 1)
    if harf[1:]:
        return [f"{kod}-{harf[0]}{no}" for no in harf[1:].split("+")]
    konu = next(k for k in kagit_veri["konular"] if k["kod"] == kod)
    return [f"{cevap}{no}" for no in range(1, konu["yapraklar"][harf] + 1)]


def cevap_pdf(d):
    """PDF'nin cevap anahtarı: (dosya adı, sayfa görselleri); yoksa None.
    "cevap" ya src/pdf/ altındaki bir PDF'dir ya da kâğıt kodu + tür harfi (ör. "3-mat-paralar-t");
    sonuna yaprak numarası yazılırsa (ör. "2-turkce-okuma-e1") yalnız o yaprağın cevabıdır.
    İkincisinde QR sayfalarındaki cevaplı yapraklar sırayla tek PDF'de toplanır."""
    cevap = d.get("cevap")
    if not cevap:
        return None
    if cevap.endswith(".pdf"):
        return cevap, pdf_gorselleri(cevap)
    ad = f"{Path(d['dosya']).stem}-cevap-anahtari.pdf"
    gorseller = [g for yaprak in cevap_yapraklari(cevap)
                 for g in sorted((SRC / "c" / yaprak).glob("[0-9]*.jpg"), key=lambda g: int(g.stem))]
    if not (DIST / "pdf" / ad).exists():
        sayfalar = [Image.open(g) for g in gorseller]
        # A4 genişliği 8,27 inç: çözünürlük buna göre verilince PDF sayfası tam A4 olur.
        sayfalar[0].save(DIST / "pdf" / ad, save_all=True, append_images=sayfalar[1:],
                         resolution=sayfalar[0].width / 8.27, quality=90, title=f"{d['ad']} – Cevap Anahtarı")
    return ad, [g.relative_to(SRC).as_posix() for g in gorseller]


def pdf_gorselleri(pdf_adi):
    """PDF sayfalarını telefonda da açılsın diye JPEG'e çevirir (pdftoppm gerekir).
    2339 piksel yükseklik A4'te 200 dpi eder: ön izleme de yazdırma da bu görselleri kullanır."""
    if pdf_adi in _gorsel_onbellek:
        return _gorsel_onbellek[pdf_adi]
    kok = Path(pdf_adi).stem
    hedef = DIST / "pdf" / "sayfalar"
    hedef.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=85", "-scale-to", "2339",
                    str(pdf_yolu(pdf_adi)), str(hedef / kok)], check=True)
    dosyalar = sorted((d for d in hedef.iterdir() if re.fullmatch(re.escape(kok) + r"-\d+\.jpg", d.name)),
                      key=lambda d: int(d.stem.rsplit("-", 1)[1]))
    _gorsel_onbellek[pdf_adi] = [d.relative_to(DIST).as_posix() for d in dosyalar]
    return _gorsel_onbellek[pdf_adi]


def pdf_kapagi(pdf_adi, ilk_sayfa):
    """İlk sayfanın küçük görseli (listedeki kapak)."""
    yol = f"pdf/sayfalar/{Path(pdf_adi).stem}-kapak.jpg"
    if (DIST / yol).exists():
        return yol
    (DIST / yol).parent.mkdir(parents=True, exist_ok=True)
    with Image.open(DIST / ilk_sayfa) as im:
        im.resize((400, round(im.height * 400 / im.width)), Image.LANCZOS).save(DIST / yol, quality=85)
    return yol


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
        # Satış kapalı: yalnızca tanıtım (fiyat, satın al yok) ve "Yakında" etiketi.
        return bilgi + '<span class="urun-yakinda">Yakında</span></div></article>'
    fiyat = e(u["fiyat"]) if u.get("fiyat") else ""
    if u.get("link"):
        dugme = f'<a class="btn btn-ana" href="{e(u["link"])}" rel="noopener">Satın al</a>'
    else:
        dugme = '<span class="rozet rozet-yakinda">Çok yakında</span>'
    return bilgi + f"""
<div class="urun-alt"><span class="fiyat">{fiyat}</span>{dugme}</div></div></article>"""


KITAP_KART = {1: ("#F28C28", "#14213D"), 2: ("#D64541", "#fff"), 3: ("#14213D", "#fff"), 4: ("#E8B425", "#14213D")}
BUYUTEC = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="#F28C28" stroke-width="2.6"/><path d="M15.5 15.5 L21 21" stroke="#F28C28" stroke-width="2.6" stroke-linecap="round"/></svg>'
_qr_kose = lambda x, y: f'<path d="M{x} {y}h28v28h-28z" fill="none" stroke="#14213D" stroke-width="8"/><path d="M{x+9} {y+9}h10v10h-10z"/>'
QR_SIMGE = f'<svg viewBox="0 0 120 120" fill="#14213D" aria-hidden="true">{_qr_kose(8,8)}{_qr_kose(84,8)}{_qr_kose(8,84)}<path d="M52 6h10v10H52zM62 20h10v12H62zM50 38h12v10H50zM6 52h12v10H6zM26 50h12v10H26zM44 56h12v12H44zM64 50h10v10H64zM84 52h10v12H84zM102 50h12v10h-12zM54 74h12v10H54zM74 68h12v12H74zM94 74h20v10H94zM50 94h10v20H50zM68 90h12v10H68zM86 94h12v10H86zM102 100h12v14h-12zM74 106h14v8H74z"/></svg>'


# Oyunlar simgesi. Emojisi (2021) eski telefonlarda boş kutu göründüğü için resim olarak durur (Noto Emoji, Apache 2.0).
KAYDIRAK = '<span class="simge-kaydirak" aria-hidden="true"></span>'


# "Son eklenenler"de yeterince PDF yokken boş yerleri dolduran satırlar
YAKINDA_SATIRLARI = [
    ("yaprak-testler", "📝", "#FAD4D4", "Yaprak Testler", "İlk testler hazırlanıyor"),
    ("etkinlik-kagitlari", "✂️", "#FFE0BF", "Etkinlik Kağıtları", "Kes, yapıştır, keşfet"),
    ("ogrenciler/boyama-sayfalari", "🖍️", "#CDEFDD", "Boyama Sayfaları", "Boyalarını hazırla"),
    ("ogrenciler/oyunlar", KAYDIRAK, "#DED1F7", "Oyunlar", "Oynarken öğreten oyunlar yolda"),
]


def son_eklenenler(adet=4):
    """pdfler.json'daki en yeni PDF'ler; yer kalırsa "Yakında" satırlarıyla tamamlanır.
    Sıra: "tarih" (YYYY-AA-GG) yeniden eskiye; tarihi olmayanlar sonda, dosyada en alttaki önce."""
    turler = {t: (kl, ad) for kl, ad, t, _ in TURLER}
    ogeler = [d for d in reversed(pdf_veri["pdfler"]) if d.get("tur") in turler]
    ogeler.sort(key=lambda d: d.get("tarih", ""), reverse=True)
    satirlar, gosterilen = [], set()
    for d in ogeler[:adet]:
        kl, ad = turler[d["tur"]]
        gosterilen.add(kl)
        alt = " · ".join(x for x in (f"{int(d['sinif'])}. Sınıf", d.get("ders", ""), ad) if x)
        satirlar.append(f'<a class="as-satir" href="{pdf_adresi(d, kl)}"><i style="background:{TUR_PASTEL[kl]}">{TUR_SIMGE[kl]}</i>'
                        f'<span><b>{e(pdf_adi(d["ad"]))}</b><small>{e(alt)}</small></span><em data-tarih="{e(d.get("tarih", ""))}" hidden>Yeni</em></a>')
    satirlar += [f'<a class="as-satir" href="{yol}/index.html"><i style="background:{pr}">{sm}</i><span><b>{ad}</b><small>{alt}</small></span>'
                 f'<em class="as-yakinda">Yakında</em></a>' for yol, sm, pr, ad, alt in YAKINDA_SATIRLARI if yol not in gosterilen]
    return "".join(satirlar[:adet])


# "AtomKafa'ya Fikir Fısılda" düğmeleri. Yazılar, Google Form'daki konu seçenekleriyle aynı olmalı.
FIKIR_KONULARI = [("💡", "Bir Etkinlik Hayal Ettim"), ("🔎", "Bir Hata Yakaladım"), ("💬", "Bir Fikrim Var")]


def fikir_kutusu():
    """Ana sayfada QR kartının üstündeki öneri kutusu. site.json'da fikir_formu yoksa görünmez.
    fikir_formu_konu ("entry.123" biçiminde) doluysa basılan düğmenin konusu formda seçili gelir."""
    form, alan = site.get("fikir_formu"), site.get("fikir_formu_konu")
    if not form:
        return ""
    adres = lambda konu: form + ("?" + urlencode({"usp": "pp_url", alan: konu}) if alan else "")
    dugmeler = "".join(f'<a href="{e(adres(konu))}" target="_blank" rel="noopener"><i>{simge}</i>{konu}<span aria-hidden="true">→</span></a>'
                       for simge, konu in FIKIR_KONULARI)
    return f"""<div class="as-k as-fikir"><div class="as-fikir-bas"><div><p class="as-ust">SİZDEN DE ÖNERİ BEKLERİZ</p><h2>AtomKafa'ya Fikir Fısılda</h2></div>
<img src="assets/logo.png" alt="" width="84" height="84"></div>
<p>Kulağımız sende! Ne fısıldamak istersin?</p><div class="as-fikir-l">{dugmeler}</div></div>
"""


def ana_sayfa():
    siniflar = "".join(
        f'<div class="as-sinif"><h2><a href="sinif/{n}/index.html">{n}. Sınıf</a></h2>'
        + sinif_kutulari(n, "", "as-ek-ac", "as-oge") + '</div>' for n in range(1, 5))

    def satirlar(klasor, ogeler):
        return "".join(f'<a class="as-satir" href="{klasor}/{y}/index.html"><i style="background:{pr}">{sm}</i><span><b>{ad}</b><small>{alt}</small></span></a>'
                       for y, ad, sm, pr, alt in ogeler)

    ek = "".join(
        f'<div class="as-k as-ek" style="background:{zemin}"><i>{sm}</i><span><b>{ad}</b><small>{alt}</small><span class="as-ek-s">'
        + "".join(f'<a href="ek-calismalar/{y}/{n}/index.html" aria-label="{n}. Sınıf {ad}">{n}</a>' for n in range(1, 5))
        + '</span></span></div>' for (y, ad, sm, _, alt), zemin in zip(EK_CALISMALAR, ("#F0EAFB", "#E6F6ED", "#F3F7FF")))
    kitaplar = "".join(f'<div class="as-kitap-kutu"><a class="as-kitap" style="background:{z};color:{y}" href="urunlerimiz/{n}/index.html"><small>AtomKafa Eğitim</small>'
                       f'<strong>{n}<span>. Sınıf</span></strong><b>Kitapları</b></a><span class="urun-yakinda">Yakında</span></div>' for n, (z, y) in KITAP_KART.items())
    govde = f"""<div class="as">
<section class="as-giris"><div class="kapsayici"><p class="as-uyum">Türkiye Yüzyılı Maarif Modeli ile Uyumlu İlkokul Çalışmaları</p>
<h1>Sınıfını seç,<br>hemen başla.</h1>
<p>Merak eden, keşfeden, oynarken öğrenen çocuklar için rengârenk etkinlikler, eğlenceli içerikler ve kolay anlaşılır konu anlatımları. Birbirinden keyifli oyunlar da yolda!</p>
<button class="as-ara ara-ac" type="button">{BUYUTEC}Ne arıyorsun? ör. 3. sınıf yaprak test</button></div></section>
<section class="kapsayici as-siniflar" aria-label="Sınıflar">{siniflar}</section>
<section class="as-bant"><div class="kapsayici as-moz">
<div class="as-k as-7 as-son"><p class="as-ust">YENİ İÇERİKLER</p><h2>Son Eklenenler</h2><div class="as-liste">{son_eklenenler()}</div></div>
<div class="as-sag">{fikir_kutusu()}<div class="as-k as-qr"><div><p class="as-ust">CEVAP ANAHTARI</p><h2>Okut, karşılaştır, öğren.</h2>
<div class="as-qr-ic">{QR_SIMGE}<p>Sayfadaki QR kodu telefonla okut, cevaplar yeşille işaretli açılsın.</p></div></div>
<form class="as-kod" action="#" autocomplete="off"><label for="test-kodu">QR'ın altındaki kodu da yazabilirsin</label>
<div><input id="test-kodu" name="kod" placeholder="ör. m3-01" required><button type="submit">Aç</button></div>
<p class="as-kod-yok" role="status" hidden>Bu kodu bulamadık. QR'ın altındaki kodu bir daha kontrol eder misin?</p></form></div></div>
<div class="as-k as-7 as-ogr"><p class="as-ust" style="color:#2459B8">ÖĞRETMENLER İÇİN</p><h2>Planlar ve Panolar</h2>
<div class="as-liste as-iki">{satirlar("ogretmenler", OGRETMEN_SAYFALARI)}</div></div>
<div class="as-k as-5 as-ogc"><p class="as-ust">ÖĞRENCİLER İÇİN</p><h2>Boya, Oyna, Öğren</h2>
<div class="as-liste">{satirlar("ogrenciler", OGRENCI_SAYFALARI)}</div></div>
{ek}
</div></section>
<section class="as-kitaplar"><div class="kapsayici"><div class="as-bas"><div><p class="as-ust">KİTAPLARIMIZ</p><h2>Sınıfta ve Evde Güvenle</h2></div>
<a href="urunlerimiz/index.html">Tümünü gör →</a></div><div class="as-kiz">{kitaplar}</div></div></section>
<section class="kapsayici as-takip"><div class="as-takip-yazi"><h2>Yeni içerikleri ilk sen gör.</h2><p>Instagram ve YouTube'da @atomkafatv</p></div>
<div><a href="{e(site.get('instagram') or '#')}" rel="noopener">Instagram</a><a href="{e(site.get('youtube') or 'youtube/index.html')}" rel="noopener">YouTube</a></div></section>
</div>
<script>
(function () {{
  // "Yeni" rozeti ekleme tarihinden sonra 14 gün görünür
  document.querySelectorAll(".as-satir em[data-tarih]").forEach(function (r) {{
    var gun = (Date.now() - Date.parse(r.dataset.tarih)) / 864e5;
    if (gun < 14) r.hidden = false;
  }});
  var form = document.querySelector(".as-kod"), yok = form.querySelector(".as-kod-yok");
  form.addEventListener("submit", function (ev) {{
    ev.preventDefault();
    var kod = document.getElementById("test-kodu").value.trim().toLocaleLowerCase("tr")
      .replace(/ı/g, "i").replace(/\\s+/g, "").replace(/[^a-z0-9-]/g, "");
    yok.hidden = true;
    if (!kod) {{ yok.hidden = false; return; }}
    var adres = "c/" + kod + "/index.html";
    fetch(adres, {{ method: "HEAD" }}).then(function (y) {{
      if (y.status === 404) yok.hidden = false; else location.href = adres;
    }}, function () {{ location.href = adres; }});
  }});
}})();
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
<p class="p-ust">Kitaplarımız</p><h1 class="p-baslik">Kitaplarımız</h1>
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
    yaz("urunlerimiz/index.html", sayfa("urunlerimiz/index.html", "Kitaplarımız", govde, aktif="urun"))

    for n in range(1, 5):
        urun = [u for u in urunler if int(u["sinif"]) == n]
        icerik = (f'<div class="urun-izgara">{"".join(urun_karti(u, "../../") for u in urun)}</div>' if urun else
                  '<p class="bos" style="text-align:left">Bu sınıfın kitapları çok yakında.</p>')
        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Kitaplarımız</p><h1 class="p-baslik">{n}. Sınıf Kitapları</h1>
<p class="p-giris">AtomKafa {n}. sınıf kitapları.</p></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{icerik}
<p style="margin-top:2.5rem"><a class="p-link" href="../index.html">Tüm kitaplar →</a></p></div></section>"""
        yaz(f"urunlerimiz/{n}/index.html", sayfa(f"urunlerimiz/{n}/index.html", f"{n}. Sınıf Kitapları", govde, aktif="urun"))


def pdf_karti(dosya, sayfalar, baslik, tam_ad, k, say_ad, sinif="", ek_dugme=""):
    """Ön izlenen, yazdırılan ve indirilen tek PDF. tam_ad ön izlemenin başlığında, say_ad sayaç panelinde görünür (sayac.js)."""
    pdf = e(f"{k}pdf/{dosya}")
    return f"""<article class="pdf-kart{sinif}" data-ad="{e(tam_ad)}" data-pdf="{pdf}" data-say="{e(Path(dosya).stem)}" data-say-ad="{e(say_ad)}" data-sayfalar="{e(json.dumps([k + g for g in sayfalar]))}">
<a class="pk-kapak" href="{pdf}" data-onizle aria-label="{e(tam_ad)}: ön izle"><img src="{k}{e(pdf_kapagi(dosya, sayfalar[0]))}" alt="" width="400" height="566" loading="lazy"><span aria-hidden="true">🔍</span></a>
<div class="pk-yazi"><h2 class="pk-ad">{e(baslik)}</h2>
<div class="pk-bilgi"><span>{len(sayfalar)} sayfa</span><span class="pdf-rozet pdf-ucretsiz">Ücretsiz</span></div></div>
<div class="pk-dugmeler"><a class="pk-dugme" href="{pdf}" data-onizle>👁️ Ön İzle</a><a class="pk-dugme" href="{pdf}" data-yazdir>🖨️ Yazdır</a><a class="pk-dugme pk-ana" href="{pdf}" download>⬇️ İndir</a>{ek_dugme}</div></article>"""


def konu_satiri(adres, ad, alt, kapak=""):
    """Listede bir konu; dokununca konunun kendi sayfası açılır."""
    gorsel = f'<img src="{e(kapak)}" alt="" width="400" height="566" loading="lazy">' if kapak else ""
    return (f'<a class="konu" href="{e(adres)}">{gorsel}<span class="konu-yazi"><b>{e(ad)}</b><small>{e(alt)}</small></span>'
            f'<span class="konu-ok" aria-hidden="true">→</span></a>')


def pdf_adi(ad):
    """Paralar -> Paralar (PDF); Paralar (kesme kâğıtlı) -> Paralar (kesme kâğıtlı, PDF)"""
    return f"{ad[:-1]}, PDF)" if ad.endswith(")") else f"{ad} (PDF)"


def konu_basligi(d):
    """Konu sayfasının başlığı; insanların aradığı ad (aranan) varsa önce o yazılır."""
    return pdf_adi(f"{d['aranan']} | {d['ad']}" if d.get("aranan") else d["ad"])


def sekme_basligi(d):
    """Google'da ve sekmede görünen başlık. Google uzun başlığı kestiği için aranan ad, sınıf ve tür başta durur."""
    tur = f"{int(d['sinif'])}. Sınıf {TUR_TEKIL[d['tur']]}"
    return f"{d['aranan']} – {tur} (PDF) | {d['ad']}" if d.get("aranan") else f"{pdf_adi(d['ad'])} – {tur}"


def konu_sayfasi_var(d):
    return bool(d.get("dosya") and d.get("ucretsiz", True))


def cevap_var(d):
    return bool(d.get("cevap") and konu_sayfasi_var(d))


def pdf_adresi(d, klasor):
    """PDF'nin adresi: ücretsizse konunun kendi sayfası, değilse sınıf listesi."""
    return f'{klasor}/{int(d["sinif"])}/' + (f'{Path(d["dosya"]).stem}/' if konu_sayfasi_var(d) else "") + "index.html"


def ozet_bolumu(b, k):
    """Özetin tek bölümü: yazi, kartlar, sorular ya da liste (data/ozetler.json)."""
    if "yazi" in b:
        ic = f'<div class="oz-kutu">{"".join(f"<p>{e(p)}</p>" for p in b["yazi"])}</div>'
    elif "kartlar" in b:
        kartlar = ""
        for x in b["kartlar"]:
            boy = Image.open(SRC / "assets/ozet" / x["gorsel"]).size
            maddeler = "".join(f"<li>{e(m)}</li>" for m in x.get("maddeler", []))
            kartlar += (f'<article class="oz-{e(x.get("renk", "turuncu"))}"><img src="{k}assets/ozet/{e(x["gorsel"])}" alt="{e(x["alt"])}" width="{boy[0]}" height="{boy[1]}" loading="lazy">'
                        f'<div><h3>{e(x["ad"])}</h3><p>{e(x["yazi"])}</p>' + (f"<ul>{maddeler}</ul>" if maddeler else "")
                        + (f'<p><b>Örnek:</b> {e(x["ornek"])}</p>' if x.get("ornek") else "") + "</div></article>")
        ic = f'<div class="oz-kartlar oz-{len(b["kartlar"])}li">{kartlar}</div>'
    elif "sorular" in b:
        ic = '<div class="oz-sorular">' + "".join(f'<div class="oz-kutu"><h3>{e(x["soru"])}</h3><p>{e(x["cevap"])}</p></div>' for x in b["sorular"]) + "</div>"
    else:
        ic = f'<div class="oz-kutu"><ul class="oz-liste">{"".join(f"<li>{e(x)}</li>" for x in b["liste"])}</ul></div>'
    return f'<h2>{e(b["baslik"])}</h2>{ic}'


def konu_ozeti(d, k):
    """Konu anlatımı sayfasında özetin tamamı; konunun diğer sayfalarında kısa tanıtım ve oraya bağlantı."""
    o = ozet_veri.get(d.get("ozet"))
    if not o:
        return ""
    if d["tur"] == "konu-anlatimi":
        ic = "".join(ozet_bolumu(b, k) for b in o["bolumler"])
    else:
        anlatim = next((x for x in pdf_veri["pdfler"] if x.get("ozet") == d["ozet"] and x["tur"] == "konu-anlatimi" and konu_sayfasi_var(x)), None)
        git = f'<a class="pk-dugme" href="{k}{pdf_adresi(anlatim, "konu-anlatimi")}#ozet">📘 Konuyu Oku</a>' if anlatim else ""
        ic = f'<h2>Konuyu Hatırlayalım</h2><div class="oz-kutu"><p>{e(o["kisa"])}</p>{git}</div>'
    return f'<section class="ozet" id="ozet"><div class="kapsayici">{ic}</div></section>'


def simge(yol, cizgi=False):
    bicim = 'fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"' if cizgi else 'fill="currentColor"'
    return f'<svg viewBox="0 0 24 24" aria-hidden="true" {bicim}>{yol}</svg>'


PAYLAS_SIMGE = {
    "paylas": simge('<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.7 10.6l6.6-4M8.7 13.4l6.6 4"/>', cizgi=True),
    "whatsapp": simge('<path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"/>'),
    "facebook": simge('<path d="M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z"/>'),
    "telegram": simge('<path d="M11.944 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0a12 12 0 0 0-.056 0zm4.962 7.224c.1-.002.321.023.465.14a.506.506 0 0 1 .171.325c.016.093.036.306.02.472-.18 1.898-.962 6.502-1.36 8.627-.168.9-.499 1.201-.82 1.23-.696.065-1.225-.46-1.9-.902-1.056-.693-1.653-1.124-2.678-1.8-1.185-.78-.417-1.21.258-1.91.177-.184 3.247-2.977 3.307-3.23.007-.032.014-.15-.056-.212s-.174-.041-.249-.024c-.106.024-1.793 1.14-5.061 3.345-.48.33-.913.49-1.302.48-.428-.008-1.252-.241-1.865-.44-.752-.245-1.349-.374-1.297-.789.027-.216.325-.437.893-.663 3.498-1.524 5.83-2.529 6.998-3.014 3.332-1.386 4.025-1.627 4.476-1.635z"/>'),
    "eposta": simge('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M4 7l8 6 8-6"/>', cizgi=True),
    "link": simge('<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>', cizgi=True),
    "instagram": simge('<path d="M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077"/>'),
}


def paylas(d, yol):
    """Paylaş düğmesi ve açılan pencere (paylas.js). Sayfanın bağlantısı gider, PDF'nin değil."""
    ad = f"{d.get('aranan') or d['ad']} – {int(d['sinif'])}. Sınıf {TUR_TEKIL[d['tur']]} (PDF)"
    adres = f"{BASE_URL}/{yol.removesuffix('index.html')}"
    q = lambda x: quote(x, safe="")
    mesaj = f"{ad}\nÜcretsiz ön izle, yazdır, indir:\n{adres}"
    yerler = "".join(
        f'<a href="{e(link)}"{"" if link.startswith("mailto:") else chr(32) + "target=_blank rel=noopener"}><i class="py-{tur}">{PAYLAS_SIMGE[tur]}</i>{yazi}</a>'
        for tur, yazi, link in (
            ("whatsapp", "WhatsApp", f"https://wa.me/?text={q(mesaj)}"),
            ("facebook", "Facebook", f"https://www.facebook.com/sharer/sharer.php?u={q(adres)}"),
            ("eposta", "E-posta", f"mailto:?subject={q(ad)}&body={q(mesaj)}"),
            ("telegram", "Telegram", f"https://t.me/share/url?url={q(adres)}&text={q(ad)}")))
    dugme = f'<button type="button" class="pk-dugme pk-paylas" data-paylas="{e(ad)}" data-adres="{e(adres)}" hidden>{PAYLAS_SIMGE["paylas"]}Paylaş</button>'
    pencere = f"""<dialog class="py" id="paylas" aria-labelledby="py-baslik"><div class="py-ic">
<div class="py-ust"><b id="py-baslik">Nerede Paylaşalım?</b><button type="button" class="oi-kapat py-kapat" aria-label="Kapat">✕</button></div>
<p>{e(ad)}</p>
<div class="py-yerler">{yerler}<button type="button" data-kopyala><i class="py-link">{PAYLAS_SIMGE["link"]}</i>Linki Kopyala</button><button type="button" data-menu hidden><i class="py-instagram">{PAYLAS_SIMGE["instagram"]}</i>Instagram ve Diğer</button></div>
<p class="py-durum" role="status"></p></div></dialog>"""
    return dugme, pencere


def konu_sayfasi(d, klasor, tur_adi):
    """Bir konunun sayfası: üstte kâğıdın kendisi, varsa altında cevap anahtarı."""
    k, yol, tur = "../../../", pdf_adresi(d, klasor), TUR_TEKIL[d["tur"]]
    ek = cevap = ""
    say_ad = f"{d['ad']} – {int(d['sinif'])}. Sınıf {tur}"
    paylas_dugme, paylas_pencere = paylas(d, yol)
    if cevap_var(d):
        dosya, sayfalar = cevap_pdf(d)
    if cevap_var(d) and not d["cevap"].endswith(".pdf"):
        kod, harf = d["cevap"].rsplit("-", 1)
        tek = len(cevap_yapraklari(d["cevap"])) == 1  # yalnız bir yaprağın cevabı: QR doğrudan onu açar, numara seçilmez
        secme = bool(harf[1:]) and not tek  # konunun birkaç yaprağı: QR bu sayfanın kendi cevap bölümünü açar
        yapraklar = "" if tek else "".join(f'<a href="{k}c/{y}/index.html" aria-label="{no}. yaprağın cevapları">{no}</a>' for no, y in enumerate(cevap_yapraklari(d["cevap"]), 1))
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2, box_size=10)
        qr.add_data(f"{BASE_URL}/c/{d['cevap']}/" if tek else f"{BASE_URL}/{yol.removesuffix('index.html')}#cevap" if secme else f"{BASE_URL}/c/{kod}/#{harf}")
        qr.make(fit=True)
        gorsel = f"pdf/sayfalar/{Path(dosya).stem}-qr.svg"
        qr.make_image(image_factory=SvgPathImage).save(str(DIST / gorsel))
        ek = (f'<div class="konu-qr"><img src="{k}{gorsel}" alt="Cevap anahtarı QR kodu" width="132" height="132">'
              f'<div><b>Cevapları Telefonda Aç</b><p>{"QR kodu okut, cevaplı kâğıdı gör." if tek else "QR kodu okut ya da yaprak numarasını seç."}</p></div>'
              + (f'<div class="konu-yapraklar">{yapraklar}</div>' if yapraklar else "") + '</div>')
    if cevap_var(d):
        cevap = f'<div id="cevap">{pdf_karti(dosya, sayfalar, "Cevap Anahtarı", f"{d["ad"]} – Cevap Anahtarı", k, f"{say_ad} Cevap Anahtarı", sinif=" pk-cevap")}{ek}</div>'
    alt = " · ".join(x for x in (f"{int(d['sinif'])}. Sınıf", d.get("ders"), tur) if x)
    govde = f"""<section class="p-sayfa-ust konu-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../index.html#{arama_kisa(d['ders'])}">{int(d['sinif'])}. Sınıf {e(d['ders'])}</a></nav>
<p class="p-ust">{e(alt)}</p><h1 class="p-baslik">{e(konu_basligi(d))}</h1>{tur_gecis(int(d['sinif']), k, klasor, d)}</div></section>
<section class="p-bolum" style="padding-top:1rem"><div class="kapsayici konu-ic">
{pdf_karti(d["dosya"], pdf_gorselleri(d["dosya"]), tur, d["ad"], k, say_ad, ek_dugme=paylas_dugme)}
{cevap}</div></section>
{konu_ozeti(d, k)}
{paylas_pencere}
{betik("yazdir.js", k)}{betik("onizleme.js", k)}{betik("paylas.js", k)}{betik("sayac.js", k)}"""
    yaz(yol, sayfa(yol, sekme_basligi(d), govde, aktif=klasor,
                   aciklama=f"{d['ad']}: {int(d['sinif'])}. sınıf {tur.lower()}{' ve cevap anahtarı' if cevap else ''} PDF. Ücretsiz ön izle, yazdır, indir."))


# Ünite kutularının renkleri (zemin, vurgu); sırayla döner
UNITE_RENK = [("#CFE0FB", "#2F6FDB"), ("#FFE0BF", "#F28C28"), ("#CDEFDD", "#2BA36B"),
              ("#E3D8F8", "#7A52C7"), ("#FAD4D4", "#D64541"), ("#FFF0B8", "#B98900")]


# MEB programındaki bölüm adı derse göre değişir: (ad, "Bu ... çalışmaları" cümlesindeki hâli)
BOLUM_ADI = {"Türkçe": ("Tema", "temanın"), "Matematik": ("Tema", "temanın"), "Fen Bilimleri": ("Ünite", "ünitenin"),
             "Hayat Bilgisi": ("Öğrenme Alanı", "öğrenme alanının"), "Sosyal Bilgiler": ("Öğrenme Alanı", "öğrenme alanının")}


# Ders kartları: (simge, zemin, kenar)
DERS_KART = {"Türkçe": ("📖", "#FAD4D4", "#D64541"), "Matematik": ("🔢", "#CFE0FB", "#2F6FDB"), "Hayat Bilgisi": ("🏡", "#FFE0BF", "#F28C28"),
             "Fen Bilimleri": ("🔬", "#E3D8F8", "#7A52C7"), "Sosyal Bilgiler": ("🌍", "#FFBC80", "#C2570C")}


def konu_karesi(ad, simge, d=None, klasor=""):
    """Ünitenin altındaki tek kare. d varsa konunun sayfasına gider, yoksa "Yakında" yazar."""
    if d and konu_sayfasi_var(d):
        ad = pdf_adi(ad)
    ic = f'<span class="kr-simge" aria-hidden="true">{simge}</span><span class="kr-ad">{e(ad)}</span>'
    if not d:
        return f'<div class="konu-kare">{ic}<small>Yakında</small></div>'
    if konu_sayfasi_var(d):
        return f'<a class="konu-kare hazir" href="../../{pdf_adresi(d, TUR_KLASORU[d['tur']])}">{ic}<small>Hazır</small></a>'
    return f'<a class="konu-kare hazir" href="{e(d.get("link") or "#")}" rel="noopener">{ic}<small>Kitapta</small></a>'


def unite_kutulari(ders, ogeler, klasor):
    """Bir dersin üniteleri ve konu kareleri. Bilgisayarda hep açık; telefonda başlığa dokununca açılır (DERS_BETIGI)."""
    kutular = []
    bolum, bolumun = BOLUM_ADI[ders["ders"]]
    # "ayri" bölüm (Türkçe, Okuduğunu Anlama; Matematik, 4 İşlem Becerisi) tema değildir: en üstte durur.
    # Kendi türünün sayfasında hep, öbür türlerde kaydı varsa görünür; Okuduğunu Anlama etkinlik sayfasında boşken de durur.
    for no, u in sorted(enumerate(ders["uniteler"], 1), key=lambda x: not x[1].get("ayri")):
        kayitlar = [d for d in ogeler if d["ders"] == ders["ders"] and d["unite"] == no]
        if klasor in TUR_DERSI and not u.get("ayri"):
            continue
        if u.get("ayri") and not kayitlar and klasor not in TUR_DERSI and not (klasor == "etkinlik-kagitlari" and ders["ders"] == "Türkçe"):
            continue
        kareler, sayi = [], 0
        ek_konular = dict.fromkeys(d["konu"] for d in kayitlar)
        for k in u["konular"]:
            ek_konular.pop(k["ad"], None)
        for k in u["konular"] + [{"ad": x, "simge": u["simge"]} for x in ek_konular]:
            bu = [d for d in kayitlar if d["konu"] == k["ad"]]
            sayi += 1
            # Aynı konuda birden çok kâğıt varsa her biri kendi adıyla kare olur.
            kareler += [konu_karesi(d["ad"] if len(bu) > 1 else k["ad"], k["simge"], d, klasor) for d in bu] or [konu_karesi(k["ad"], k["simge"])]
        zemin, vurgu = UNITE_RENK[(no - 1) % len(UNITE_RENK)]
        ic = f'<div class="konu-kareler">{"".join(kareler)}</div>' if kareler else '<p class="unite-bos">Bu ' + ("bölümün" if u.get("ayri") else bolumun) + ' çalışmaları yakında burada.</p>'
        kimlik = f"unite-{arama_kisa(ders['ders'])}-{no}"
        bilgi = " · ".join([u["etiket"] if u.get("ayri") else f"{no}. {bolum}"] + ([f"{sayi} konu"] if sayi and not u.get("ayri") else []) + ([f"{len(kayitlar)} hazır"] if kayitlar else []))
        kutular.append(f"""<section class="unite" style="--zemin:{zemin};--vurgu:{vurgu}">
<h2 class="unite-ust"><button type="button" class="unite-ac" aria-expanded="true" aria-controls="{kimlik}" disabled><span class="unite-simge" aria-hidden="true">{u["simge"]}</span><span class="unite-yazi"><small>{bilgi}</small>{e(u["ad"])}</span><span class="unite-ok" aria-hidden="true">▾</span></button></h2>
<div class="unite-ic" id="{kimlik}">{ic}</div></section>""")
    return "".join(kutular)


def unite_listesi(n, ogeler, klasor):
    """Sınıf sayfasının içi: (ders kartları, derslerin ünite kutuları). Önce yalnız ders kartları görünür;
    ders seçilince kartlar küçülür, o dersin kutuları açılır. Betik kapalıysa bütün dersler alt alta görünür."""
    dersler, yalniz = [], TUR_DERSI.get(klasor)
    if yalniz:  # tek ders açılır; öbür ders kartları o dersin konu anlatımına gider
        x = next(x for x in unite_veri if x["sinif"] == n and x["ders"] == yalniz)
        return ders_secimi([(yalniz, f"{len(ogeler)} Hazır" if ogeler else "Yakında", unite_kutulari(x, ogeler, klasor))],
                           diger_ders_kartlari(n, "../../", yalniz) + serbest_ders_kartlari(n, "../../"))
    for x in (x for x in unite_veri if x["sinif"] == n):
        hazir = sum(d["ders"] == x["ders"] for d in ogeler)
        bilgi = f"{sum(not u.get('ayri') for u in x['uniteler'])} {BOLUM_ADI[x['ders']][0]}" + (f" · {hazir} Hazır" if hazir else "")
        dersler.append((x["ders"], bilgi, unite_kutulari(x, ogeler, klasor)))
    return ders_secimi(dersler, serbest_ders_kartlari(n, "../../"))


def serbest_ders_kartlari(n, k, aktif=""):
    """Kendi sayfası olan derslerin (Serbest Etkinlikler) ders düğmeleri."""
    return "".join(
        f'<a class="ders-kart" href="{k}{g["klasor"]}/{g["ogeler"][0][0]}/{n}/index.html" style="--zemin:{g["pastel"]};--vurgu:{g["renk"]}"'
        f'{" aria-current=page" if aktif == g["klasor"] else ""}><i aria-hidden="true">{g["simge"]}</i><b>{g["ad"]}</b><small>{len(g["ogeler"])} Etkinlik Türü</small></a>'
        for g in DERSSIZ_GRUPLAR if g["ders"] and n in g["siniflar"])


def diger_ders_kartlari(n, k, haric=""):
    """İlk içerik türünde açılan ders kartları."""
    kartlar = ""
    for ders in (x["ders"] for x in unite_veri if x["sinif"] == n and x["ders"] != haric):
        simge, zemin, kenar = DERS_KART[ders]
        kartlar += (f'<a class="ders-kart" href="{k}{TURLER[0][0]}/{n}/index.html#{arama_kisa(ders)}" style="--zemin:{zemin};--vurgu:{kenar}">'
                    f'<i aria-hidden="true">{simge}</i><b>{e(ders)}</b></a>')
    return kartlar


def ders_gecis(n, k, aktif):
    """Serbest Etkinlikler sayfalarının üstündeki ders sırası; öbür dersler ilk içerik türünde açılır."""
    return f'<nav class="ders-secili ders-gecis" aria-label="Ders"><div class="ders-kartlar">{diger_ders_kartlari(n, k)}{serbest_ders_kartlari(n, k, aktif)}</div></nav>'


def ders_secimi(dersler, ek_kartlar=""):
    """dersler: (ders, kartın alt yazısı, ders seçilince açılan içerik) listesi. Döner: (ders kartları, bölümler)"""
    kartlar = bolumler = ""
    for ders, bilgi, icerik in dersler:
        kisa = arama_kisa(ders)
        simge, zemin, kenar = DERS_KART[ders]
        kartlar += (f'<a class="ders-kart" href="#{kisa}" data-ders="{kisa}" data-ad="{e(ders)}" style="--zemin:{zemin};--vurgu:{kenar}">'
                    f'<i aria-hidden="true">{simge}</i><b>{e(ders)}</b><small>{bilgi}</small></a>')
        bolumler += f'<div class="ders-bolum" data-ders="{kisa}"><h2 class="ders-ad">{e(ders)}</h2>{icerik}</div>'
    return f'<nav class="ders-sec" aria-label="Ders seç" hidden><p class="ders-soru">Hangi Ders?</p><div class="ders-kartlar">{kartlar}{ek_kartlar}</div></nav>', bolumler


def arama_kisa(ad):
    """Hayat Bilgisi -> hayat-bilgisi"""
    return ad.lower().translate(str.maketrans("çğıöşü ", "cgiosu-"))


DERS_BETIGI = """<script>
(function () {
  // Ders adrestedir (#matematik): geri tuşu ders kartlarına döner, bağlantı paylaşılabilir.
  var secim = document.querySelector(".ders-sec"), kartlar = secim.querySelectorAll(".ders-kart[data-ders]"), kok = document.documentElement;
  var bolumler = document.querySelectorAll(".ders-bolum"), gecisler = document.querySelectorAll(".sinif-gecis a, .tur-gecis a, .ek-gecis a");
  var basDers = document.querySelector(".bas-ders"), baslik = document.querySelector(".p-baslik"), sekme = document.title, ilkBaslik = baslik.textContent;
  function adresten() {
    var ders = location.hash.slice(1), kart = [].find.call(kartlar, function (k) { return k.dataset.ders === ders; });
    if (!kart && kartlar.length === 1) { kart = kartlar[0]; ders = kart.dataset.ders; }  // tek dersli tür
    kartlar.forEach(function (k) { if (k === kart) k.setAttribute("aria-current", "true"); else k.removeAttribute("aria-current"); });
    bolumler.forEach(function (b) { b.hidden = !kart || b.dataset.ders !== ders; });
    gecisler.forEach(function (a) { a.hash = a.dataset.yalniz || (kart ? ders : ""); a.hidden = !!(kart && a.dataset.yalniz && a.dataset.yalniz !== ders); });
    basDers.textContent = kart ? kart.dataset.ad + " " : "";
    document.title = kart ? sekme.replace(ilkBaslik, baslik.textContent) : sekme;
    kok.classList.toggle("ders-secili", !!kart);
  }
  kartlar.forEach(function (k) { k.addEventListener("click", function (ev) {
    if (ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    ev.preventDefault(); if (k.hash !== location.hash) history.pushState(null, "", k.hash);
    adresten(); window.scrollTo({ top: 0, behavior: "instant" });
  }); });
  window.addEventListener("popstate", adresten); window.addEventListener("hashchange", adresten);
  secim.hidden = false; kok.classList.add("ders-betik"); adresten();
  // Telefonda üniteler kapalı gelir, başlığa dokununca açılır; geniş ekranda hep açık durur.
  // İkinci koşul: "Masaüstü sitesi" açık telefon kendini geniş ekran gibi gösterir, ama dokunmatik ve diktir.
  var telefon = matchMedia("(max-width: 699px), (max-width: 1100px) and (pointer: coarse) and (orientation: portrait)"), basliklar = document.querySelectorAll(".unite-ac");
  function ac(b, acik) { b.setAttribute("aria-expanded", String(acik)); document.getElementById(b.getAttribute("aria-controls")).hidden = !acik; }
  function ekran() { basliklar.forEach(function (b) { b.disabled = !telefon.matches; ac(b, !telefon.matches || basliklar.length === 1); }); }
  basliklar.forEach(function (b) { b.addEventListener("click", function () { ac(b, b.getAttribute("aria-expanded") !== "true"); }); });
  telefon.addEventListener("change", ekran); ekran();
})();
</script>"""


TURLER = [
    # klasör, menü adı, pdfler.json "tur" değeri, açıklamadaki ifade
    ("konu-anlatimi", "Konu Anlatımı", "konu-anlatimi", "konu anlatımı"),
    ("defter-notlari", "Defter Notları", "defter-notu", "defter notu"),
    ("etkinlik-kagitlari", "Etkinlik Kağıtları", "etkinlik", "etkinlik kağıdı"),
    ("yeni-nesil-sorular", "Yeni Nesil Sorular", "yeni-nesil", "yeni nesil soru"),
    ("yaprak-testler", "Yaprak Testler", "yaprak-test", "yaprak test"),
    ("okudugunu-anlama-metinleri", "Okuduğunu Anlama Metinleri", "okuma-metni", "okuduğunu anlama metni"),
    ("dort-islem-becerisi", "4 İşlem Becerisi", "islem-becerisi", "toplama, çıkarma, çarpma ve bölme alıştırması"),
]
# Yalnız bir dersi olan tür: öbür derslerde görünmez. Metinler Etkinlik Kağıtları'ndaki "ayri" bölümde de listelenir.
TUR_DERSI = {"okudugunu-anlama-metinleri": "Türkçe", "dort-islem-becerisi": "Matematik"}
TUR_KLASORU = {tur: klasor for klasor, _, tur, _ in TURLER}
# Tek bir PDF'nin adı
TUR_TEKIL = {"konu-anlatimi": "Konu Anlatımı", "defter-notu": "Defter Notu", "etkinlik": "Etkinlik Kağıdı", "yeni-nesil": "Yeni Nesil Sorular", "yaprak-test": "Yaprak Test", "okuma-metni": "Okuduğunu Anlama Metni", "islem-becerisi": "4 İşlem Becerisi"}
# Her içerik türünün kendi rengi (menü noktası, kart şeridi, sınıf düğmeleri)
TUR_RENK = {
    "konu-anlatimi": "#2F6FDB", "defter-notlari": "#2BA36B", "etkinlik-kagitlari": "#F28C28",
    "yeni-nesil-sorular": "#7A52C7", "yaprak-testler": "#D64541", "okudugunu-anlama-metinleri": "#0E8C9B", "dort-islem-becerisi": "#C2570C",
}
TUR_SIMGE = {"konu-anlatimi": "📘", "defter-notlari": "📒", "etkinlik-kagitlari": "✂️",
             "yeni-nesil-sorular": "🧩", "yaprak-testler": "📝", "okudugunu-anlama-metinleri": "🔖", "dort-islem-becerisi": "🧮"}
TUR_PASTEL = {"konu-anlatimi": "#CFE0FB", "defter-notlari": "#CDEFDD", "etkinlik-kagitlari": "#FFE0BF",
              "yeni-nesil-sorular": "#E3D8F8", "yaprak-testler": "#FAD4D4", "okudugunu-anlama-metinleri": "#C9EEF0", "dort-islem-becerisi": "#FFD9BF"}
OGRETMEN_SAYFALARI = [
    ("haftalik-ders-defteri", "Haftalık Ders Defteri", "📓", "#C9DCFB", "Haftanın ders defteri yazıları"),
    ("gunluk-planlar", "Günlük Planlar", "🗓️", "#C7EDD9", "Her ders için hazır plan"),
    ("yillik-planlar", "Yıllık Planlar", "📅", "#FFD8B0", "Tüm yılın ünite ve kazanımları"),
    ("belirli-gun-ve-haftalar", "Belirli Gün ve Haftalar", "🎉", "#DED1F7", "Pano ve sınıf süsleme malzemeleri"),
]
EK_CALISMALAR = [
    ("hafta-sonu-calismalari", "Hafta Sonu Çalışmaları", "🚀", "#DED1F7", "Hafta sonu için kısa, keyifli tekrar çalışmaları."),
    ("ara-tatil-calismalari", "Ara Tatil Çalışmaları", "🏕️", "#CDEFDD", "Bir haftalık ara tatiller için hazırlanan çalışma paketleri."),
    ("donem-sonu-calismalari", "Dönem Sonu Çalışmaları", "🎓", "#CFE0FB", "Sömestr ve yaz tatili için dönemin genel tekrarı."),
]
# Serbest Etkinlikler dersi (4. sınıfta yok): MEB'in konu listesi yok, çalışmalar türüne göre ayrılır.
# Boyama ve ekranda oynanan oyunlar "Öğrenciler İçin"de durur, burada tekrarlanmaz.
SERBEST_ETKINLIKLER = [
    ("bulmacalar", "Bulmacalar", "🔎", "#CFE0FB", "Labirent, kelime avı, sudoku ve dikkat soruları."),
    ("sanat-ve-el-isi", "Sanat ve El İşi", "🎨", "#FAD4D4", "Kes, katla, yapıştır: sınıfta kolayca yapılan el işleri."),
    ("masal-saati", "Masal Saati", "🏰", "#E3D8F8", "Okunacak masallar ve masal üzerine küçük çalışmalar."),
    ("geleneksel-oyunlar", "Geleneksel Oyunlar", "🤸", "#CDEFDD", "Sınıfta ve bahçede hep birlikte oynanan oyunların anlatımı."),
]
# İçerik türleri yerine kendi türleri açılan satırlar. "ders": True olan (Serbest Etkinlikler) başlı başına bir derstir:
# içerik türü kısayollarında durmaz, ders düğmelerinin yanında durur.
DERSSIZ_GRUPLAR = [
    {"klasor": "ek-calismalar", "ad": "Ek Çalışmalar", "simge": "🎁", "pastel": "#DDF0BF", "renk": "#4F8A10",
     "etiket": "Ek çalışma türü", "ders": False, "siniflar": (1, 2, 3, 4), "ogeler": EK_CALISMALAR},
    {"klasor": "serbest-etkinlikler", "ad": "Serbest Etkinlikler", "simge": "🎈", "pastel": "#FFF59D", "renk": "#FFDD00",
     "etiket": "Serbest etkinlik türü", "ders": True, "siniflar": (1, 2, 3), "ogeler": SERBEST_ETKINLIKLER},
]
OGRENCI_SAYFALARI = [
    ("boyama-sayfalari", "Boyama Sayfaları", "🖍️", "#FFD8B0", "Yazdır, boya, eğlen"),
    ("oyunlar", "Oyunlar", KAYDIRAK, "#C7EDD9", "Oynayarak öğren"),
]
PANOLAR = [
    ("belirli-gun-ve-haftalar", "Belirli Gün ve Haftalar", "Cumhuriyet Bayramı, Atatürk Haftası, Öğretmenler Günü, 23 Nisan ve daha fazlası için pano malzemeleri."),
    ("sinif-kurallari", "Sınıf Kuralları", "Sınıf kurallarını çocukların diliyle anlatan renkli afişler."),
    ("degerler-egitimi", "Değerler Eğitimi", "Saygı, sevgi, sorumluluk ve diğer değerler için aylık pano setleri."),
    ("aylar-ve-mevsimler", "Aylar ve Mevsimler", "Aylar, mevsimler, hava durumu ve takvim panoları."),
    ("okuma-kosesi", "Okuma Köşesi", "Okuma takip çizelgeleri ve kitap köşesi süslemeleri."),
    ("dogum-gunu-panosu", "Doğum Günü Panosu", "Sınıfın doğum günlerini gösteren pano şablonları."),
]
CEVAP_TURU = "yaprak-testler"  # kitap testlerinin cevap anahtarı listesi bu sayfalarda durur


def yonlendirme(yol, hedef):
    """Eski adresleri yenisine taşır (basılı bağlantılar ve Google için)."""
    k = "../" * yol.count("/")
    yaz(yol, f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={k}{hedef}"><link rel="canonical" href="{BASE_URL}/{hedef.replace('index.html', '')}">
<title>Yönlendiriliyor…</title></head><body><a href="{k}{hedef}">Devam et</a></body></html>""")


def tur_gecis(n, k, aktif, d=None):
    """İçerik türleri arasında kısayol: sınıf ve ders korunur. d (konunun kaydı) verilirse aynı konunun
    öbür türdeki sayfasına, o türde kâğıdı yoksa dersin listesine gider."""
    ders = f"#{arama_kisa(d['ders'])}" if d else ""
    ogeler = ""
    for kl, ad, tur, _ in TURLER:
        yalniz = TUR_DERSI.get(kl)
        if yalniz and d and d["ders"] != yalniz:
            continue
        # Tek dersli tür: liste sayfasında öbür ders seçilince betik gizler (data-yalniz).
        ek = (' class="tg-genis"' if yalniz else "") + (f' data-yalniz="{arama_kisa(yalniz)}"' if yalniz and not d else "")
        es = d and next((x for x in pdf_veri["pdfler"] if x["tur"] == tur and konu_sayfasi_var(x)
                         and all(x[a] == d[a] for a in ("sinif", "ders", "unite", "konu"))), None)
        hedef = pdf_adresi(es, kl) if es else f"{kl}/{n}/index.html{ders}"
        ogeler += (f'<a href="{k}{hedef}" style="--zemin:{TUR_PASTEL[kl]};--vurgu:{TUR_RENK[kl]}"{" aria-current=page" if kl == aktif else ""}{ek}>'
                   f'<i aria-hidden="true">{TUR_SIMGE[kl]}</i>{ad}</a>')
    for g in DERSSIZ_GRUPLAR:
        if g["ders"] or n not in g["siniflar"]:
            continue
        ogeler += (f'<a href="{k}{g["klasor"]}/{g["ogeler"][0][0]}/{n}/index.html{ders}" style="--zemin:{g["pastel"]};--vurgu:{g["renk"]}"'
                   f'{" aria-current=page" if aktif == g["klasor"] else ""}><i aria-hidden="true">{g["simge"]}</i>{g["ad"]}</a>')
    return f'<nav class="tur-gecis" aria-label="İçerik türü">{ogeler}</nav>'


def tur_sayfalari():
    for klasor, ad, tur, ifade in TURLER:
        kartlar = "".join(f"""<a class="sinif-satir" href="{n}/index.html">
<span class="ss-no">{n}</span><span class="ss-ad">{n}. Sınıf {e(ad)}</span><span class="ss-ok">→</span></a>""" for n in range(1, 5))
        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">{e(ad)}</p><h1 class="p-baslik">{e(ad)}</h1>
<p class="p-giris">İlkokul 1-4. sınıflar için Maarif Modeli uyumlu {ifade} PDF'leri. Sınıfını seç.</p></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici"><div class="sinif-liste">{kartlar}</div></div></section>"""
        yaz(f"{klasor}/index.html", sayfa(f"{klasor}/index.html", f"İlkokul {ad}", govde, aktif=klasor,
            aciklama=f"İlkokul 1, 2, 3 ve 4. sınıf ücretsiz {ifade} PDF'leri. Maarif Modeli (TYMM) uyumlu, indir ve yazdır."))

        for n in range(1, 5):
            # Okuma metinleri Etkinlik Kağıtları'nda da görünür; kendi sayfaları tektir (TUR_KLASORU).
            turler = (tur, "okuma-metni") if tur == "etkinlik" else (tur,)
            ogeler = [d for d in pdf_veri["pdfler"] if int(d["sinif"]) == n and d.get("tur") in turler]

            dersler, icerik = unite_listesi(n, ogeler, klasor)
            for d in ogeler:
                if d["tur"] == tur and konu_sayfasi_var(d):
                    konu_sayfasi(d, klasor, ad)
            ek = ""
            if klasor == CEVAP_TURU:
                satir = []
                for kitap in gercek_kitaplar:
                    if int(kitap["sinif"]) != n:
                        continue
                    for t in kitap["testler"]:
                        kod = test_kodu(kitap, t)
                        satir.append(f'''<a class="cevap-satir" href="../../c/{kod}/index.html">
<span class="cs-kod">{kod}</span><span class="cs-ad">{e(t['baslik'])}<small>{e(kitap['ad'])}</small></span><span class="ss-ok">→</span></a>''')
                if satir:
                    ek = f"""<section class="p-bolum p-beyaz"><div class="kapsayici">
<h2 class="p-h2" style="margin-bottom:2rem">Kitap testlerinin cevap anahtarları</h2><div class="cevap-liste">{"".join(satir)}</div></div></section>"""

            diger_siniflar = "".join(
                f'<a class="filtre" href="../{m}/index.html" aria-pressed="{str(m == n).lower()}">{m}. Sınıf</a>'
                for m in range(1, 5))
            govde = f"""<section class="p-sayfa-ust unite-sayfa"><div class="kapsayici">
<nav class="ekmek"><a href="../index.html">{e(ad)}</a></nav>
<h1 class="p-baslik">{n}. Sınıf <span class="bas-ders"></span>{e(ad)}</h1>
<p class="p-giris">{("Metne" if klasor == "okudugunu-anlama-metinleri" else "Konuya") + " dokun" if klasor in TUR_DERSI else "Dersini seç, konuya dokun"}: ön izle, yazdır, indir.</p>
<div class="filtreler sinif-gecis">{diger_siniflar}</div>{tur_gecis(n, "../../", klasor)}{dersler}</div></section>
<section class="p-bolum" style="padding-top:.6rem"><div class="kapsayici">{icerik}</div></section>{ek}
{DERS_BETIGI}"""
            yaz(f"{klasor}/{n}/index.html", sayfa(f"{klasor}/{n}/index.html", f"{n}. Sınıf {ad}", govde, aktif=klasor,
                aciklama=f"{n}. sınıf ücretsiz {ifade} PDF'leri. Maarif Modeli (TYMM) uyumlu, indir ve yazdır. AtomKafa Eğitim."))

    # Eski "Sınıflar" ve "İletişim" adresleri yeni sayfalara gider.
    yonlendirme("planlar/index.html", "ogretmenler/index.html")
    # Üç metin tek PDF'teyken paylaşılan adresler (31.12.2026) okuma metinleri listesine gider.
    for n in (2, 3):
        yonlendirme(f"etkinlik-kagitlari/{n}/{n}-turkce-okuma-etkinlik-kagitlari/index.html", f"okudugunu-anlama-metinleri/{n}/index.html#turkce")


def yakinda_kutu(metin):
    return f'<div class="yakinda"><h3>{metin}</h3><p>Yeni içerikler eklendiğinde Instagram hesabımızdan duyuracağız.</p></div>'


def ust_bolum(ust, baslik, giris="", renk=""):
    stil = f' style="--vurgu:{renk}"' if renk else ""
    giris = f'<p class="p-giris">{giris}</p>' if giris else ""
    return f"""<section class="p-sayfa-ust"{stil}><div class="kapsayici">
<p class="p-ust">{ust}</p><h1 class="p-baslik">{baslik}</h1>{giris}</div></section>"""


HAKKIMIZDA_GOVDE = """<section class="hk"><div class="kapsayici hk-g">
<div class="hk-t hk-hero"><div><small>HAKKIMIZDA</small><h1>Biz kimiz?</h1><p>AtomKafa Eğitim, ilkokul çağındaki çocukların merakını canlı tutmak için Mehmet Ali Düzgün tarafından hazırlanan bir eğitim içerikleri projesidir. Konu anlatımından yaprak teste kadar her sayfayı Türkiye Yüzyılı Maarif Modeli'ne uygun, sade ve özenle hazırlıyoruz.</p></div></div>
<div class="hk-t hk-logo"><img src="../assets/logo.png" alt="AtomKafa logosu" width="200" height="200"></div>
<div class="hk-t hk-vm" style="background:#FFF1DF"><div class="hk-ic" style="background:#F28C28">👁️</div><h2>Vizyonumuz</h2><p>Türkiye'nin her köşesindeki ilkokul öğrencisinin merakla, keyifle ve eşit imkânlarla öğrenebildiği bir gelecek.</p><ul><li>Her çocuğun merakını keşfe dönüştürebildiği sınıflar</li><li>Kaliteli eğitim içeriğine ulaşmanın herkes için kolay olduğu bir ortam</li><li>Öğretmen, öğrenci ve velinin aynı hedef için birlikte yol aldığı bir öğrenme yolculuğu</li></ul></div>
<div class="hk-t hk-vm" style="background:#EFE8FB"><div class="hk-ic" style="background:#7A52C7">🎯</div><h2>Misyonumuz</h2><p>Maarif Modeli'ne uygun, anlaşılır ve özenle hazırlanmış içerikleri herkese ücretsiz ulaştırmak.</p><ul><li>Öğrencinin oyunlar ve eğlenceli etkinliklerle keyif alarak öğrenmesini sağlamak</li><li>Öğretmenin derse hazırlık yükünü hafifletmek</li><li>Velinin evde çocuğuna rehberlik etmesini kolaylaştırmak</li></ul></div>
<div class="hk-bas"><h2>Kimlere dokunuyoruz?</h2></div><div class="hk-kimler">
<div class="hk-t hk-k" style="background:#E8F0FD"><div class="hk-e">👩‍🏫</div><h3 style="color:#2F6FDB">Öğretmenlere</h3><ul><li>Derse hazır etkinlik ve testler</li><li>Yıllık ve günlük planlar</li><li>Pano malzemeleri</li></ul></div><div class="hk-t hk-k" style="background:#E6F6EE"><div class="hk-e">🧒</div><h3 style="color:#2BA36B">Öğrencilere</h3><ul><li>Eğlenceli etkinlikler ve oyunlar</li><li>Sade konu anlatımları</li><li>QR ile cevap kontrolü</li></ul></div><div class="hk-t hk-k" style="background:#FCE9F0"><div class="hk-e">👪</div><h3 style="color:#D6457A">Velilere</h3><ul><li>Evde tekrar için kaynaklar</li><li>Ücretsiz indirilebilir PDF'ler</li><li>Çocuğa rehberlik kolaylığı</li></ul></div>
</div><div class="hk-bas"><h2>Değerlerimiz</h2></div>
<div class="hk-t hk-d" style="border-top:6px solid #F28C28"><div class="hk-e">🔍</div><h3>Merak</h3><p>Ezber değil, soru sormayı öğretiriz.</p></div><div class="hk-t hk-d" style="border-top:6px solid #2F6FDB"><div class="hk-e">✏️</div><h3>Sadelik</h3><p>Çocuğun anlayacağı dil, temiz sayfalar.</p></div><div class="hk-t hk-d" style="border-top:6px solid #2BA36B"><div class="hk-e">🔓</div><h3>Erişilebilirlik</h3><p>İçeriklerin çoğu herkese ücretsiz.</p></div><div class="hk-t hk-d" style="border-top:6px solid #7A52C7"><div class="hk-e">💛</div><h3>Özen</h3><p>Her sayfa bir öğretmenin titizliğiyle hazırlandı.</p></div>
</div></section>"""


def kart_sayfasi(yol, ust, baslik, giris, ogeler, aktif, aciklama):
    """Öğretmenler / Öğrenciler giriş sayfaları: alt sayfalara giden renkli kartlar."""
    kartlar = "".join(f'<a class="ogr-kart" href="{y}/index.html"><span class="ogr-simge" style="background:{pr}">{sm}</span>'
                      f'<h3>{ad}</h3><p>{alt}</p><span class="p-link">İncele →</span></a>' for y, ad, sm, pr, alt in ogeler)
    govde = ust_bolum(ust, baslik, giris) + \
        f'<section class="p-bolum" style="padding-top:2rem"><div class="kapsayici"><div class="ogr-izgara">{kartlar}</div></div></section>'
    yaz(f"{yol}/index.html", sayfa(f"{yol}/index.html", ust, govde, aktif=aktif, aciklama=aciklama))


def acilir_kutu(n, ad, simge, pastel, renk, ogeler, sinif, bas_sinif):
    """Dokununca altında ogeler açılan satır. Aynı sınıfta biri açılınca öbürü kapanır (name)."""
    return (f'<details class="ek-ac {sinif}" name="sinif-{n}" style="--p:{pastel};--r:{renk}"><summary class="{bas_sinif}">'
            f'<i aria-hidden="true" style="background:{pastel}">{simge}</i><b>{ad}</b>'
            f'<em aria-hidden="true">▾</em></summary><div class="ek-ac-ic">{ogeler}</div></details>')


def sinif_satirlari(n, k):
    """Sınıf kartındaki ve menüdeki satırlar: (ad, simge, pastel, renk, [(adres, ad, simge, pastel)]).
    Önce dersler (altında içerik türleri), sonra Serbest Etkinlikler, en altta Ek Çalışmalar."""
    for d in (x["ders"] for x in unite_veri if x["sinif"] == n):
        simge, pastel, renk = DERS_KART[d]
        yield d, simge, pastel, renk, [(f"{k}{kl}/{n}/index.html#{arama_kisa(d)}", ad, TUR_SIMGE[kl], TUR_PASTEL[kl]) for kl, ad, _, _ in TURLER if TUR_DERSI.get(kl, d) == d]
    for g in reversed(DERSSIZ_GRUPLAR):
        if n in g["siniflar"]:
            yield g["ad"], g["simge"], g["pastel"], g["renk"], [(f"{k}{g['klasor']}/{y}/{n}/index.html", ad, sm, pr) for y, ad, sm, pr, _ in g["ogeler"]]


def sinif_kutulari(n, k, sinif, bas_sinif):
    """Bir sınıfın dersleri. Derse dokununca içerik türleri altında açılır."""
    return "".join(
        acilir_kutu(n, ad, simge, pastel, renk, "".join(
            f'<a href="{adres}"><i aria-hidden="true" style="background:{pr}">{sm}</i>{oge}</a>' for adres, oge, sm, pr in ogeler), sinif, bas_sinif)
        for ad, simge, pastel, renk, ogeler in sinif_satirlari(n, k))


# Bu sayfalarda ders ayrımı yok; adresle gelen ders (#matematik) öbür türlere geçerken korunur.
EK_BETIGI = """<script>
document.querySelectorAll(".sinif-gecis a, .tur-gecis a, .ek-gecis a").forEach(function (a) {
  var y = a.dataset.yalniz; a.hash = y || location.hash; a.hidden = !!(y && location.hash && location.hash !== "#" + y);
});
</script>"""


def derssiz_grup_sayfalari():
    for g in DERSSIZ_GRUPLAR:
        for y, ad, _, _, acik in g["ogeler"]:
            for n in g["siniflar"]:
                yol = f"{g['klasor']}/{y}/{n}/index.html"
                siniflar = "".join(f'<a class="filtre" href="../{m}/index.html" aria-pressed="{str(m == n).lower()}">{m}. Sınıf</a>' for m in g["siniflar"])
                kardesler = "".join(f'<a href="../../{y2}/{n}/index.html"{" aria-current=page" if y2 == y else ""}><i aria-hidden="true">{sm2}</i>{ad2.removesuffix(" Çalışmaları")}</a>'
                                    for y2, ad2, sm2, _, _ in g["ogeler"])
                govde = f"""<section class="p-sayfa-ust unite-sayfa"><div class="kapsayici">
<nav class="ekmek"><a href="../../../sinif/{n}/index.html">{n}. Sınıf</a>{EKMEK_OK}<span>{g["ad"]}</span></nav>
<h1 class="p-baslik">{n}. Sınıf {ad}</h1>
<p class="p-giris">{acik}</p>
<div class="filtreler sinif-gecis">{siniflar}</div>{(ders_gecis if g["ders"] else tur_gecis)(n, "../../../", g["klasor"])}
<nav class="ek-gecis" style="--p:{g["pastel"]};--r:{g["renk"]}" aria-label="{g["etiket"]}">{kardesler}</nav></div></section>
<section class="p-bolum" style="padding-top:.6rem"><div class="kapsayici">{yakinda_kutu(f'{n}. sınıf {ad.lower()} çok yakında burada.')}</div></section>
{"" if g["ders"] else EK_BETIGI}"""
                yaz(yol, sayfa(yol, f"{n}. Sınıf {ad}", govde, aktif="sinif"))


def bilgi_sayfalari():
    # Öğretmenler İçin
    kart_sayfasi("ogretmenler", "Öğretmenler İçin", "Sınıfınız için<br>hazır kaynaklar.",
                 "Haftalık ders defteri, günlük ve yıllık planlar, belirli gün ve hafta panoları tek yerde.", OGRETMEN_SAYFALARI, "ogr",
                 "İlkokul öğretmenleri için Maarif Modeli uyumlu haftalık ders defteri, günlük planlar ve yıllık planlar.")
    for yol, ad, sm, pr, alt in OGRETMEN_SAYFALARI:
        siniflar = "".join(f'<span class="sinif-cip">{n}. Sınıf</span>' for n in range(1, 5))
        govde = ust_bolum("Öğretmenler İçin", f"{sm} {ad}", alt + ".") + \
            f'<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici"><div class="cip-satir">{siniflar}</div>{yakinda_kutu(ad + " çok yakında burada.")}</div></section>'
        yaz(f"ogretmenler/{yol}/index.html", sayfa(f"ogretmenler/{yol}/index.html", ad, govde, aktif="ogr",
            aciklama=f"İlkokul 1-4. sınıf {ad.lower()}: Maarif Modeli (TYMM) uyumlu, ücretsiz PDF."))

    # Panolar menüde yok; eski bağlantılar bozulmasın diye sayfalar duruyor.
    renkler = ["#F28C28", "#D64541", "#7A52C7", "#2F6FDB", "#2BA36B", "#E0A21B"]
    pano_kart = "".join(f'<a class="ogr-kart" href="{pk}/index.html"><h3>{pa}</h3><p>{pd}</p><span class="p-link">İncele →</span></a>'
                        for i, (pk, pa, pd) in enumerate(PANOLAR))
    govde = ust_bolum("Öğretmenler İçin", "Panolar", "Sınıf ve okul panoları için yazdırmaya hazır malzemeler.") + \
        f'<section class="p-bolum" style="padding-top:2rem"><div class="kapsayici"><div class="ogr-izgara">{pano_kart}</div></div></section>'
    yaz("ogretmenler/panolar/index.html", sayfa("ogretmenler/panolar/index.html", "Panolar", govde, aktif="ogr"))
    for i, (pk, pa, pd) in enumerate(PANOLAR):
        govde = ust_bolum("Panolar", pa, pd, renkler[i % 6]) + \
            f'<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{yakinda_kutu(pa + " panoları çok yakında burada.")}</div></section>'
        yaz(f"ogretmenler/panolar/{pk}/index.html", sayfa(f"ogretmenler/panolar/{pk}/index.html", pa, govde, aktif="ogr"))

    # Öğrenciler İçin
    kart_sayfasi("ogrenciler", "Öğrenciler İçin", "Öğrenmek<br>oyun kadar keyifli.",
                 "Boyama sayfaları ve eğitici oyunlar.", OGRENCI_SAYFALARI, "ogrenci",
                 "İlkokul öğrencileri için ücretsiz boyama sayfaları ve eğitici oyunlar.")
    for yol, ad, sm, pr, alt in OGRENCI_SAYFALARI:
        govde = ust_bolum("Öğrenciler İçin", f"{sm} {ad}", alt + ".") + \
            f'<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{yakinda_kutu(ad + " çok yakında burada.")}</div></section>'
        yaz(f"ogrenciler/{yol}/index.html", sayfa(f"ogrenciler/{yol}/index.html", ad, govde, aktif="ogrenci",
            aciklama=f"İlkokul öğrencileri için ücretsiz {ad.lower()}. AtomKafa Eğitim."))

    # Sınıf sayfaları: o sınıfın beş içerik türü
    for n in range(1, 5):
        kartlar = sinif_kutulari(n, "../../", "", "sinif-tur")
        diger = "".join(f'<a class="filtre" href="../{m}/index.html" aria-pressed="{str(m == n).lower()}">{m}. Sınıf</a>' for m in range(1, 5))
        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">İçeriklerimiz</p><h1 class="p-baslik">{n}. Sınıf</h1>
<p class="p-giris">{n}. sınıf için Maarif Modeli uyumlu içerikler. Dersine dokun, içeriğini seç.</p>
<div class="filtreler sinif-gecis">{diger}</div></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici"><div class="sinif-turler">{kartlar}</div></div></section>"""
        yaz(f"sinif/{n}/index.html", sayfa(f"sinif/{n}/index.html", f"{n}. Sınıf", govde, aktif="sinif",
            aciklama=f"{n}. sınıf konu anlatımı, defter notları, etkinlik kağıtları, yeni nesil sorular ve yaprak testler. Ücretsiz PDF."))

    # Hakkımızda
    yaz("hakkimizda/index.html", sayfa("hakkimizda/index.html", "Hakkımızda", HAKKIMIZDA_GOVDE, aktif="hak",
        aciklama="AtomKafa Eğitim kimdir? Vizyonumuz, misyonumuz, değerlerimiz ve kimlere dokunduğumuz."))

    # Bize Ulaşın
    kanallar = []
    if site.get("eposta"):
        kanallar.append(f'<a class="iletisim-kart" href="mailto:{e(site["eposta"])}"><span class="p-ust">E-posta</span><b>{e(site["eposta"])}</b></a>')
    if site.get("instagram"):
        kanallar.append(f'<a class="iletisim-kart" href="{e(site["instagram"])}" rel="noopener"><span class="p-ust">Instagram</span><b>@atomkafatv</b></a>')
    kanallar.append('<a class="iletisim-kart" href="../youtube/index.html"><span class="p-ust">YouTube</span><b>AtomKafa kanalı</b></a>')
    ilet = ust_bolum("Bize Ulaşın", "Bizimle İletişime Geçin", "Soru, öneri ve iş birliği için bize yazabilirsiniz. Instagram'dan mesaj atmanız en hızlı yol.") + \
        f'<section class="p-bolum" style="padding-top:2rem"><div class="kapsayici"><div class="iletisim-izgara">{"".join(kanallar)}</div></div></section>'
    yaz("iletisim/index.html", sayfa("iletisim/index.html", "Bizimle İletişime Geçin", ilet, aktif="ilet",
        aciklama="AtomKafa Eğitim ile iletişime geçin: Instagram, YouTube ve e-posta."))


YASAL_TARIH = "22 Aralık 2026"
YASAL_GUNCELLEME = {"gizlilik": "28 Aralık 2026"}  # sonradan değişen sayfalar
YASAL = [
    ("kullanim-kosullari", "Kullanım Koşulları", "atomkafatv.com'daki içeriklerin kullanım koşulları.", [
        ("1. Kullanım amacı", ["Sitedeki konu anlatımı, defter notu, etkinlik kağıdı, test ve diğer içerikler kişisel kullanım ve sınıf içi eğitim için ücretsiz olarak sunulur.",
                               "Öğretmenler içerikleri kendi sınıflarında çoğaltıp dağıtabilir; veliler kendi çocukları için yazdırabilir.",
                               "İçeriklerin satılması, ücretli olarak dağıtılması, başka sitelerde, uygulamalarda veya sosyal medya hesaplarında dosya olarak yeniden yayımlanması yasaktır."]),
        ("2. Fikri mülkiyet", ["Sitedeki tüm metin, görsel, çizim ve dokümanların telif hakları, aşağıda belirtilen üçüncü taraf görseller dışında, 5846 sayılı Fikir ve Sanat Eserleri Kanunu kapsamında {yazar}'e aittir.",
                               "İçerikler hakkında paylaşım yaparken atomkafatv.com adresini kaynak olarak göstermeniz rica edilir. Dosyanın kendisi yerine sayfanın bağlantısını paylaşabilirsiniz.",
                               "İçeriklerde kullanılan bazı görseller, kullanım izni veren üçüncü taraf kaynaklardan (ör. ücretsiz görsel kütüphaneleri) alınmıştır ve bu görsellerin hakları kendi sahiplerine aittir. Bir görselin size ait olduğunu ve izinsiz kullanıldığını düşünüyorsanız Bize Ulaşın sayfasından bildirin. İnceleyip en kısa sürede kaldırırız."]),
        ("3. Sorumluluk", ["İçerikler özenle hazırlanır ve kontrol edilir. Yine de bir hata fark ederseniz Bize Ulaşın sayfasından bildirmeniz bizi çok mutlu eder.",
                           "Siteden verilen dış bağlantıların (YouTube, Instagram vb.) içeriğinden ilgili platformlar sorumludur."]),
        ("4. Değişiklikler", ["Bu koşullar gerektiğinde güncellenebilir. Güncel hâli her zaman bu sayfadadır."]),
    ]),
    ("gizlilik", "Gizlilik Politikası", "atomkafatv.com'un kişisel verilere yaklaşımı ve KVKK aydınlatma metni.", [
        ("Kısaca", ["atomkafatv.com'da üyelik veya ödeme yoktur. Sizden ad, e-posta, telefon gibi bir bilgi istemeyiz."]),
        ("Fikir formu", ["Ana sayfadaki \"AtomKafa'ya Fikir Fısılda\" düğmeleri bir Google Formlar sayfası açar. Formu doldurmak isteğe bağlıdır. Formda yalnızca öğretmen, veli veya öğrenci olduğunuzu ve mesajınızı sorarız; ad, e-posta, telefon veya okul bilgisi istemeyiz.",
                         "Yanıtlar AtomKafa Eğitim'in Google hesabında saklanır ve yalnızca içerikleri geliştirmek, hataları düzeltmek için okunur. Google, formu size ulaştırırken IP adresiniz gibi teknik bilgileri kendi gizlilik politikasına göre işleyebilir ve verileri yurt dışındaki sunucularında tutabilir.",
                         "Lütfen mesajınıza kendinizin veya başkasının kişisel bilgilerini yazmayın. Böyle bir bilgi fark edersek sileriz. Çocukların formu bir büyüğüyle birlikte doldurmasını öneririz."]),
        ("Bize e-posta yazarsanız", ["Bize Ulaşın sayfasındaki adrese yazarsanız e-posta adresinizi, adınızı ve mesajınızda paylaştıklarınızı görürüz. Bunları yalnızca size cevap vermek için kullanırız; reklam için kullanmaz, başkalarına vermeyiz. Silinmesini isterseniz aynı adresten yazmanız yeterlidir.",
                                     "E-postalarımız Google'ın hizmetinde tutulur; Google verileri yurt dışındaki sunucularında saklayabilir. Çocukların bize bir büyüğüyle birlikte yazmasını öneririz."]),
        ("Ziyaret istatistikleri", ["Kaç kişinin hangi sayfaları ziyaret ettiğini görmek için GoatCounter adlı istatistik aracını kullanıyoruz. GoatCounter çerez kullanmaz ve sizi kişi olarak tanımaz; yalnızca sayfa adı, ziyaretin nereden geldiği, ülke/şehir ve cihaz türü gibi toplu bilgileri gösterir.",
                                    "Yazdır ve İndir düğmelerine kaç kez basıldığını da aynı araçla, hangi kâğıt olduğuyla birlikte sayarız. Düğmelerin altında yalnızca toplam sayı görünür; kimin bastığını bilmeyiz.",
                                    "Reklam veya kişiye özel takip aracı kullanmıyoruz."]),
        ("Barındırma ve yazı tipleri", ["Site GitHub Pages üzerinde barındırılır; yazı tipleri Google Fonts'tan yüklenir. Bu hizmetler, her web sitesinde olduğu gibi, sayfayı size ulaştırabilmek için IP adresiniz gibi teknik bilgileri kendi gizlilik politikalarına göre işleyebilir."]),
        ("Haklarınız", ["6698 sayılı Kişisel Verilerin Korunması Kanunu'nun 11. maddesindeki haklarınızla ilgili her türlü soru için Bize Ulaşın sayfasındaki kanallardan bize yazabilirsiniz."]),
    ]),
    ("cerezler", "Çerez Politikası", "atomkafatv.com çerez kullanır mı?", [
        ("Çerez nedir?", ["Çerez, bir sitenin tarayıcınıza bıraktığı küçük bir metin dosyasıdır. Genellikle oturum açık tutmak, tercihleri hatırlamak veya reklam ve takip amacıyla kullanılır."]),
        ("Sitemiz çerez kullanmaz", ["atomkafatv.com hiçbir çerez yerleştirmez. Ziyaret istatistikleri için kullandığımız GoatCounter da çerezsiz çalışır. Bu yüzden sitemizde çerez onay penceresi göstermiyoruz."]),
        ("Değişiklikler", ["İleride çerez kullanan bir araç eklersek bu sayfayı güncelleyecek ve sizden onay isteyeceğiz."]),
    ]),
]


def yasal_sayfalar():
    for yol, baslik, aciklama, bolumler in YASAL:
        icerik = "".join(f"<h2>{b}</h2>" + "".join(f"<p>{e(x.format(yazar=site['yazar']))}</p>" for x in paragraflar)
                         for b, paragraflar in bolumler)
        govde = ust_bolum("AtomKafa Eğitim", baslik, f"Son güncelleme: {YASAL_GUNCELLEME.get(yol, YASAL_TARIH)}") + \
            f'<section class="p-bolum" style="padding-top:1rem"><div class="kapsayici"><article class="yasal-metin">{icerik}</article></div></section>'
        yaz(f"{yol}/index.html", sayfa(f"{yol}/index.html", baslik, govde, aciklama=aciklama))


def cevap_anahtarlari_sayfasi():
    """Bütün cevap anahtarları, sınıf sınıf. Konuya dokununca konunun sayfası cevap anahtarından açılır."""
    k = "../"
    bolumler = []
    for n in range(1, 5):
        kutular = []
        for klasor, _, tur, _ in TURLER:
            for d in pdf_veri["pdfler"]:
                if int(d["sinif"]) == n and d.get("tur") == tur and cevap_var(d):
                    dosya, sayfalar = cevap_pdf(d)
                    alt = " · ".join(x for x in (d.get("ders"), TUR_TEKIL[tur]) if x)
                    kutular.append(konu_satiri(f"{k}{pdf_adresi(d, klasor)}#cevap", pdf_adi(d["ad"]), alt, k + pdf_kapagi(dosya, sayfalar[0])))
        kutular += [konu_satiri(f"{k}k/{kitap['kod']}/index.html", kitap["ad"], f"{kitap['ders']} · Kitap")
                    for kitap in gercek_kitaplar if int(kitap["sinif"]) == n]
        icerik = f'<div class="cevap-liste">{"".join(kutular)}</div>' if kutular else '<p class="pdf-yakinda">Bu sınıfın cevap anahtarları yakında eklenecek.</p>'
        bolumler.append(f'<section class="ca-sinif" data-sinif="{n}"{"" if kutular else " data-bos hidden"}><h2 class="ca-sinif-ad">{n}. Sınıf</h2>{icerik}</section>')
    filtre = '<button class="filtre" type="button" aria-pressed="true" data-sinif="">Tümü</button>' + "".join(
        f'<button class="filtre" type="button" aria-pressed="false" data-sinif="{n}">{n}. Sınıf</button>' for n in range(1, 5))
    govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Cevap Anahtarları</p><h1 class="p-baslik">Cevap Anahtarları</h1>
<p class="p-giris">Konuya dokun, cevapları yeşille işaretlenmiş kâğıtları gör.</p>
<div class="filtreler sinif-gecis">{filtre}</div></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{"".join(bolumler)}</div></section>
<script>
(function () {{
  var dugmeler = document.querySelectorAll(".filtre"), bolumler = document.querySelectorAll(".ca-sinif");
  dugmeler.forEach(function (d) {{
    d.addEventListener("click", function () {{
      var s = d.dataset.sinif;
      dugmeler.forEach(function (x) {{ x.setAttribute("aria-pressed", String(x === d)); }});
      // "Tümü" boş sınıfları göstermez; boş bir sınıf seçilirse "yakında" yazısı çıkar.
      bolumler.forEach(function (b) {{ b.hidden = s ? b.dataset.sinif !== s : "bos" in b.dataset; }});
    }});
  }});
}})();
</script>"""
    yaz("cevap-anahtarlari/index.html",
        sayfa("cevap-anahtarlari/index.html", "Cevap Anahtarları", govde, aktif="cevap",
              aciklama="İlkokul etkinlik kağıtları, yaprak testler ve yeni nesil soruların ücretsiz cevap anahtarları. Ön izle, yazdır, indir."))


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
                baski = e(json.dumps(["../../" + g for g in sayfalar]))
                eylemler = (f'<a class="btn btn-lacivert" href="{pdf}" download>PDF\'i indir</a>'
                            f'<a class="btn btn-ikincil" href="{pdf}" data-yazdir-sayfalar="{baski}">🖨️ Yazdır</a>'
                            + (f'<a class="btn btn-kirmizi" href="../../v/{kod}/index.html">▶ Çözüm videosu</a>' if vid
                               else '<a class="btn btn-ikincil" href="../../youtube/index.html">▶ YouTube kanalımız</a>'))
                icerik = f'<div class="ca-sayfalar">{gorseller}</div>'
            else:
                eylemler = '<a class="btn btn-ikincil" href="../../youtube/index.html">▶ YouTube kanalımız</a>'
                icerik = ('<div class="ca-bos"><h2 class="p-h2">Cevap anahtarı çok yakında.</h2>'
                          '<p class="p-metin">Bu testin cevap anahtarını hazırlıyoruz. Lütfen daha sonra tekrar bak.</p></div>')
            govde = f"""<section class="ca-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../../yaprak-testler/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf Yaprak Testler</a>{EKMEK_OK}<a href="{kitap_link}">{e(kitap['ad'])}</a></nav>
<p class="p-ust">Cevap anahtarı · Test {no}</p>
<h1 class="ca-baslik">{e(t['baslik'])}</h1>
<p class="ca-bilgi">{e(bilgi)}</p>
<div class="ca-ipucu"><span>💡</span><p>Cevaplar <b class="yesil">yeşil</b> ile işaretlendi. Kendi kâğıdınla karşılaştır, yanlışlarını tekrar çöz.</p></div>
<div class="dugmeler ca-eylemler" data-say="{kod}" data-say-ad="{e(kitap['ad'])} – Test {no} Cevap Anahtarı">{eylemler}</div>
</div></section>
<section class="ca-govde"><div class="kapsayici">{icerik}{gezinme}
<p class="ca-kitap"><a class="p-link" href="{kitap_link}">{e(kitap['ad'])}: tüm testler →</a></p></div></section>
{betik("yazdir.js", "../../")}{betik("sayac.js", "../../")}"""
            yaz(f"c/{kod}/index.html", sayfa(f"c/{kod}/index.html", f"{t['baslik']} – Cevap Anahtarı",
                                             govde, aktif=CEVAP_TURU, aciklama=f"{bilgi} cevap anahtarı"))

            # Çözüm videosu
            if vid:
                icerik = (f'<div class="video-kutu"><iframe src="https://www.youtube-nocookie.com/embed/{vid}" '
                          'title="Çözüm videosu" allow="accelerometer; autoplay; clipboard-write; encrypted-media; '
                          'gyroscope; picture-in-picture" allowfullscreen></iframe></div>')
            else:
                icerik = ('<div class="ca-bos"><h2 class="p-h2">Çözüm videosu çok yakında.</h2>'
                          '<p class="p-metin">Bu testin çözüm videosunu hazırlıyoruz.</p></div>')
            govde = f"""<section class="ca-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../../yaprak-testler/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf Yaprak Testler</a>{EKMEK_OK}<a href="{kitap_link}">{e(kitap['ad'])}</a></nav>
<p class="p-ust">Çözüm videosu · Test {no}</p><h1 class="ca-baslik">{e(t['baslik'])}</h1><p class="ca-bilgi">{e(bilgi)}</p>
<div class="dugmeler ca-eylemler"><a class="btn btn-lacivert" href="../../c/{kod}/index.html">Cevap anahtarı</a></div>
</div></section>
<section class="ca-govde"><div class="kapsayici">{icerik}</div></section>"""
            yaz(f"v/{kod}/index.html", sayfa(f"v/{kod}/index.html", f"{t['baslik']} – Çözüm Videosu",
                                             govde, aktif=CEVAP_TURU, aciklama=f"{bilgi} çözüm videosu"))

            satirlar.append(f"""<a class="cevap-satir" href="../../c/{kod}/index.html">
<span class="cs-kod">Test {no}</span><span class="cs-ad">{e(t['baslik'])}<small>{'Cevap anahtarı hazır' if t.get('pdf') else 'Çok yakında'}</small></span><span class="ss-ok">→</span></a>""")

        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../../yaprak-testler/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf Yaprak Testler</a></nav>
<p class="p-ust">{kitap['sinif']}. Sınıf · {e(kitap['ders'])}</p><h1 class="p-baslik">{e(kitap['ad'])}</h1>
<p class="p-giris">Testi seç, cevap anahtarını aç.</p></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici"><div class="cevap-liste">{''.join(satirlar)}</div></div></section>"""
        yaz(f"k/{kitap['kod']}/index.html",
            sayfa(f"k/{kitap['kod']}/index.html", kitap["ad"], govde, aktif=CEVAP_TURU))


# Kâğıt kodundaki harf: (tür adı, sınıf listesinin klasörü)
KAGIT_TURLERI = {
    "e": ("Etkinlik Kâğıdı", "etkinlik-kagitlari"),
    "t": ("Yaprak Test", "yaprak-testler"),
    "n": ("Yeni Nesil Sorular", "yeni-nesil-sorular"),
}


def kagit_yapraklari(konu):
    """Konunun yaprakları: (kod, tür adı, liste klasörü, yaprak no)."""
    for harf, (tur, klasor) in KAGIT_TURLERI.items():
        for no in range(1, konu["yapraklar"].get(harf, 0) + 1):
            yield f"{konu['kod']}-{harf}{no}", tur, klasor, no


def kagit_cevap_sayfalari():
    """Dağıtılan her yaprağın cevaplı hâli. QR yalnız o yaprağı açar."""
    for konu in kagit_veri["konular"]:
        satirlar = []
        for kod, tur, klasor, no in kagit_yapraklari(konu):
            bilgi = f"{konu['sinif']}. Sınıf · {konu['ders']} · {tur} · {no}. yaprak"
            # adlar: yaprakların kendi adı varsa (okuma metinleri) başlıkta o yazar.
            harf, adlar_ = kod.rsplit("-", 1)[1][0], konu.get("adlar", {})
            baslik = adlar_[harf][no - 1] if harf in adlar_ else konu["konu"]
            # Sayfa sayısı klasördeki görsellerden gelir: 1.jpg, 2.jpg, 3.jpg ...
            adet = len(list((KOK / "src/c" / kod).glob("[0-9]*.jpg")))
            adlar = ["Ön yüz", "Arka yüz"] if adet == 2 else [f"{j}. sayfa" for j in range(1, adet + 1)]
            yuzler = "".join(
                f'<div class="yaprak-sayfa"><img src="{j}.jpg" width="1571" height="2222" alt="Cevaplı kâğıt, {ad.lower()}" draggable="false">'
                f'{"<i class=yaprak-kivrim></i>" if j < adet else ""}</div>' for j, ad in enumerate(adlar, 1))
            dugmeler = "".join(f'<button type="button" data-yuz="{j}" aria-pressed="{"false" if j else "true"}">{ad}</button>'
                               for j, ad in enumerate(adlar)) if adet > 1 else ""
            cevir = '<button type="button" class="yaprak-cevir">Çevir ➜</button>' if adet > 1 else ""
            baski = e(json.dumps([f"{j}.jpg" for j in range(1, adet + 1)]))
            ipucu = "Sayfayı çevirmek için <b>Çevir</b>’e dokun ya da parmağınla sola kaydır.<br>" if adet > 1 else ""
            govde = f"""<section class="yaprak-ust"><div class="kapsayici">
<p class="p-ust">Cevap anahtarı</p>
<h1>{e(baslik)}</h1>
<p class="ca-bilgi">{e(bilgi)}</p>
</div></section>
<section class="yaprak" aria-label="Cevaplı yaprak">
<div class="yaprak-dugmeler" data-say="{kod}" data-say-ad="{e(baslik)} – {konu['sinif']}. Sınıf {tur} {no}. Yaprak Cevapları">{dugmeler}<button type="button" class="yaprak-buyut" aria-pressed="false">🔍 Büyüt</button><button type="button" data-yazdir-sayfalar="{baski}">🖨️ Yazdır</button></div>
<div class="yaprak-govde"><div class="yaprak-sahne"><div class="yaprak-kagit">{yuzler}</div></div>{cevir}</div>
<p class="yaprak-ipucu">{ipucu}Doğru cevaplar <b class="yesil">yeşil</b> ile gösterildi.</p>
</section>
{betik("yazdir.js", "../../")}{betik("yaprak.js", "../../")}{betik("sayac.js", "../../")}"""
            yaz(f"c/{kod}/index.html", sayfa(f"c/{kod}/index.html", f"{baslik} – {tur} {no}. Yaprak Cevapları",
                                             govde, aktif=klasor, aciklama=f"{baslik}: {bilgi} cevap anahtarı"))
            kimlik = f' id="{kod.rsplit("-", 1)[1][0]}"' if no == 1 else ""  # konu sayfasındaki QR ilgili türe iner
            satirlar.append(f"""<a class="cevap-satir"{kimlik} href="../{kod}/index.html">
<span class="cs-kod">{no}. yaprak</span><span class="cs-ad">{e(baslik if harf in adlar_ else tur)}</span><span class="ss-ok">→</span></a>""")

        # Konu adresi: yaprak QR'ından önce basılmış kâğıtlar buraya gelir, kendi yaprağını seçer.
        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">Cevap anahtarı</p><h1 class="p-baslik">{e(konu['konu'])}</h1>
<p class="p-giris">Hangi yaprağı çözdün? Yaprağını seç, cevaplarını gör.</p></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici"><div class="cevap-liste">{''.join(satirlar)}</div></div></section>"""
        yaz(f"c/{konu['kod']}/index.html", sayfa(f"c/{konu['kod']}/index.html", f"{konu['konu']} – Cevap Anahtarı",
                                                 govde, aktif=CEVAP_TURU, noindex=True))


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


# Site haritasındaki son güncelleme tarihleri (lastmod). İz alma yöntemi (sayfa_izi) değişirse bu sayı bir artırılır;
# yoksa içeriği değişmeyen sayfalar da o gün güncellenmiş görünür.
IZ_SURUMU = 1


def sayfa_izi(yol):
    """Sayfanın içeriğinin izi: <main> içindeki yazılar, dış bağlantılar, gösterilen PDF ve görsellerin kendisi.
    Menü, alt kısım, stil ve betikler dışarıda kalır; onlar değişince sayfa güncellenmiş sayılmaz."""
    ana = re.search(r"<main>(.*)</main>", (DIST / yol).read_text(encoding="utf-8"), re.S).group(1)
    ana = re.sub(r'<nav class="ekmek".*?</nav>|<script.*?</script>|<style.*?</style>', " ", ana, flags=re.S)
    yazi = html.unescape(re.sub(r"<[^>]+>", " ", ana))
    ana = html.unescape(ana)
    iz = hashlib.md5(" ".join(yazi.split()).encode())
    for adres in sorted(set(re.findall(r'(?:href|src)="(https?://[^"]+)"', ana))):
        iz.update(adres.encode())
    for dosya in sorted(set(re.findall(r'"(?:\.\./)*((?:pdf|c|assets/ozet)/[^"?#]+\.(?:pdf|jpg|png))', ana))):
        if (SRC / dosya).is_file():  # üretimde oluşan kapak ve sayfa görselleri kaynaktaki PDF'ten gelir, ayrıca sayılmaz
            iz.update(dosya.encode() + hashlib.md5((SRC / dosya).read_bytes()).digest())
    return iz.hexdigest()


def onceki_tarihler():
    """Bir önceki yayının izleri ve tarihleri. Yayındaki tarihler.json esastır; ona ulaşılamazsa data/tarihler.json kullanılır."""
    baslangic = json.loads((KOK / "data/tarihler.json").read_text(encoding="utf-8"))
    for deneme in range(4):
        try:
            istek = urllib.request.Request(f"{BASE_URL}/tarihler.json", headers={"Cache-Control": "no-cache"})
            with urllib.request.urlopen(istek, timeout=15) as y:
                yayindaki = json.load(y)
            return yayindaki if yayindaki.get("sayfalar") else baslangic
        except urllib.error.HTTPError as h:
            if h.code == 404:  # henüz hiç yayınlanmamış
                return baslangic
        except (OSError, ValueError):
            pass
        if deneme < 3:
            time.sleep(3 * (deneme + 1))
    print("::warning::Yayındaki tarihler.json okunamadı; son güncelleme tarihleri data/tarihler.json'dan alındı.")
    return baslangic


def son_guncellemeler(urller):
    """Her sayfanın içeriğinin son değiştiği gün. İzi aynı kalan sayfa eski tarihini korur, değişen ve yeni sayfa bugünü alır."""
    onceki = onceki_tarihler()
    bugun = datetime.now(timezone(timedelta(hours=3))).date().isoformat()  # Türkiye saati
    ayni_yontem = onceki.get("surum") == IZ_SURUMU
    sayfalar = {}
    for u in urller:
        iz, eski = sayfa_izi(u.lstrip("/") + "index.html"), onceki["sayfalar"].get(u)
        ayni = eski and (eski["iz"] == iz or not ayni_yontem)
        sayfalar[u] = {"iz": iz, "tarih": eski["tarih"] if ayni else bugun}
    yaz("tarihler.json", json.dumps({"surum": IZ_SURUMU, "sayfalar": sayfalar}, indent=1) + "\n")
    return {u: s["tarih"] for u, s in sayfalar.items()}


def diger():
    govde = """<section class="sayfa-baslik"><div class="kapsayici">
<div class="yakinda"><div class="buyuk">🔍</div><h1>Bu sayfa bulunamadı</h1>
<p>Aradığın sayfa taşınmış ya da hiç olmamış olabilir.</p>
<div class="dugmeler alt-dugmeler"><a class="btn btn-ana" href="/">Ana Sayfa</a>
<a class="btn btn-ikincil" href="/cevap-anahtarlari/">Cevap Anahtarları</a></div></div></div></section>"""
    # 404 her derinlikte açılabildiği için kök-mutlak linkler kullanılır.
    s = sayfa("404.html", "Sayfa bulunamadı", govde, noindex=True)
    s = s.replace('href="assets/', 'href="/assets/').replace('href="index.html', 'href="/index.html') \
         .replace('href="cevap-anahtarlari/', 'href="/cevap-anahtarlari/')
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
    dizin = [{"b": ad, "a": "Tüm sınıflar", "u": f"{kl}/index.html"} for kl, ad, _, _ in TURLER]
    dizin += [{"b": f"{n}. Sınıf {ad}", "a": ad, "u": f"{kl}/{n}/index.html", "e": ifade} for kl, ad, _, ifade in TURLER for n in range(1, 5)]
    tur_kl = {t: kl for kl, _, t, _ in TURLER}
    for d in pdf_veri.get("pdfler", []):
        kl = tur_kl.get(d.get("tur"))
        if kl:
            dizin.append({"b": konu_basligi(d), "a": f"{d['sinif']}. Sınıf · {TUR_TEKIL[d['tur']]} · {d.get('ders', '')}", "u": pdf_adresi(d, kl)})
            if cevap_var(d):
                dizin.append({"b": f"{d['ad']} – Cevap Anahtarı", "a": f"{d['sinif']}. Sınıf · {TUR_TEKIL[d['tur']]}", "u": pdf_adresi(d, kl) + "#cevap", "e": f"cevap anahtari {d.get('ders', '')} {d.get('aranan', '')}"})
    for kitap in gercek_kitaplar:
        for t in kitap["testler"]:
            kod = test_kodu(kitap, t)
            dizin.append({"b": f"{t['baslik']} – Cevap Anahtarı", "a": f"{kitap['ad']} · {kitap['sinif']}. Sınıf · {kod}",
                          "u": f"c/{kod}/index.html", "e": f"{kod} cevap anahtari test {kitap['ders']}"})
    for u in urunler:
        dizin.append({"b": u["ad"], "a": f"Kitap · {u['sinif']}. Sınıf · {u.get('ders', '')}", "u": f"urunlerimiz/{u['sinif']}/index.html", "e": u.get("tur", "")})
    dizin += [{"b": f"{n}. Sınıf", "a": "İçeriklerimiz", "u": f"sinif/{n}/index.html"} for n in range(1, 5)]
    dizin += [{"b": "Öğretmenler İçin", "a": "Ders defteri ve planlar", "u": "ogretmenler/index.html"}]
    dizin += [{"b": ad, "a": "Öğretmenler İçin", "u": f"ogretmenler/{y}/index.html"} for y, ad, _, _, _ in OGRETMEN_SAYFALARI]
    dizin += [{"b": "Öğrenciler İçin", "a": "Boyama ve oyunlar", "u": "ogrenciler/index.html"}]
    dizin += [{"b": ad, "a": "Öğrenciler İçin", "u": f"ogrenciler/{y}/index.html"} for y, ad, _, _, _ in OGRENCI_SAYFALARI]
    dizin += [{"b": f"{n}. Sınıf {ad}", "a": g["ad"], "u": f"{g['klasor']}/{y}/{n}/index.html"} for g in DERSSIZ_GRUPLAR for y, ad, _, _, _ in g["ogeler"] for n in g["siniflar"]]
    dizin += [{"b": "Cevap Anahtarları", "a": "Tüm testler", "u": "cevap-anahtarlari/index.html"},
              {"b": "Hakkımızda", "a": "AtomKafa Eğitim", "u": "hakkimizda/index.html"},
              {"b": "Bizimle İletişime Geçin", "a": "Bize Ulaşın · E-posta, Instagram, YouTube", "u": "iletisim/index.html", "e": "iletisim bize ulasin eposta mail"}]
    yaz("arama.json", json.dumps(dizin, ensure_ascii=False))
    yaz("robots.txt", f"User-agent: *\nDisallow: /qr/\nSitemap: {BASE_URL}/sitemap.xml\n")
    urller = (["/", "/urunlerimiz/"] + [f"/urunlerimiz/{n}/" for n in range(1, 5)]
              + [u for klasor, _, _, _ in TURLER for u in [f"/{klasor}/"] + [f"/{klasor}/{n}/" for n in range(1, 5)]]
              + ["/cevap-anahtarlari/", "/ogretmenler/", "/ogrenciler/"] + [f"/sinif/{n}/" for n in range(1, 5)]
              + [f"/ogretmenler/{y}/" for y, *_ in OGRETMEN_SAYFALARI] + [f"/ogrenciler/{y}/" for y, *_ in OGRENCI_SAYFALARI]
              + ["/hakkimizda/", "/iletisim/"] + [f"/{y}/" for y, *_ in YASAL])
    urller += ["/" + pdf_adresi(d, tur_kl[d["tur"]]).removesuffix("index.html")
               for d in pdf_veri["pdfler"] if d.get("tur") in tur_kl and konu_sayfasi_var(d)]
    for kitap in gercek_kitaplar:
        urller.append(f"/k/{kitap['kod']}/")
        for t in kitap["testler"]:
            urller += [f"/c/{test_kodu(kitap, t)}/", f"/v/{test_kodu(kitap, t)}/"]
    tarihler = son_guncellemeler(urller)
    yaz("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{BASE_URL}{u}</loc><lastmod>{tarihler[u]}</lastmod></url>\n" for u in urller) + "</urlset>\n")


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


    kagitlar = {f"{k['kod']}-{h}" for k in kagit_veri["konular"] for h, adet in k["yapraklar"].items() if adet}
    kagitlar |= {y for k in kagitlar for y in cevap_yapraklari(k)}
    for d in pdf_veri["pdfler"]:
        cevap = d.get("cevap")
        if d.get("tur") not in TUR_TEKIL:
            raise SystemExit(f"Bilinmeyen tür: {d.get('tur')} ({d['ad']})")
        if cevap and not ((SRC / "pdf" / cevap).exists() if cevap.endswith(".pdf") else cevap in kagitlar or "+" in cevap and set(cevap_yapraklari(cevap)) <= kagitlar):
            raise SystemExit(f"Cevap anahtarı bulunamadı: {cevap} ({d['ad']})")
        ders = next((x for x in unite_veri if x["sinif"] == int(d["sinif"]) and x["ders"] == d.get("ders")), None)
        if not ders:
            raise SystemExit(f"data/uniteler.json içinde bu ders yok: {d['sinif']}. sınıf {d.get('ders')} ({d['ad']})")
        if konu_sayfasi_var(d) and d.get("ozet") not in ozet_veri:
            print(f"::warning file=data/pdfler.json::özet yazılmamış: {d['ad']} ({d['tur']}). data/ozetler.json'a konunun özetini ekle (README: Konu özeti).")
        if not d.get("aranan") and d["tur"] not in ("okuma-metni", "islem-becerisi"):  # kendi adı zaten aranan ad
            # "::warning::" satırını GitHub Actions sarı uyarı olarak gösterir; yayın durmaz.
            print(f"::warning file=data/pdfler.json::aranan yazılmamış: {d['ad']} ({d['tur']}). İnsanların Google'da aradığı konu adını ekle (README: Google'da bulunma).")
        if not d.get("konu") or d.get("unite") not in range(1, len(ders["uniteler"]) + 1):
            raise SystemExit(f"unite (1-{len(ders['uniteler'])}) ve konu yazılmalı: {d['ad']} ({d['tur']})")


def main():
    dogrula()
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SRC, DIST)
    ana_sayfa()
    magaza_sayfasi()
    tur_sayfalari()
    bilgi_sayfalari()
    yasal_sayfalar()
    derssiz_grup_sayfalari()
    cevap_anahtarlari_sayfasi()
    test_sayfalari()
    kagit_cevap_sayfalari()
    qr_kodlari()
    diger()
    sayi = sum(len(k["testler"]) for k in veri["kitaplar"])
    print(f"Tamam: {len(veri['kitaplar'])} kitap, {sayi} test -> {DIST}")


if __name__ == "__main__":
    main()
