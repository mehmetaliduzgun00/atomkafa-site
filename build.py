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
import hashlib
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

import qrcode
from qrcode.image.svg import SvgPathImage
CSS_SURUM = hashlib.md5((Path(__file__).parent / "src/assets/style.css").read_bytes()).hexdigest()[:8]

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
        '&display=swap" rel="stylesheet">')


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

    def liste_menu(klasor, ogeler):
        return "".join(f'<a class="dd-oge" href="{k}{klasor}/{yol}/index.html"><i style="background:{pr}">{sm}</i>'
                       f'<span><b>{ad}</b><small>{alt}</small></span></a>' for yol, ad, sm, pr, alt in ogeler)

    mega = "".join(
        f'<div class="mega-sinif" style="--p:{SINIF_PASTEL[n]}"><a class="mega-baslik" href="{k}sinif/{n}/index.html">{n}. Sınıf</a>'
        + "".join(f'<a class="mega-oge" href="{k}{kl}/{n}/index.html"><i style="background:{TUR_PASTEL[kl]}">{TUR_SIMGE[kl]}</i>{ad}</a>'
                  for kl, ad, _, _ in TURLER)
        + f'<div class="mega-ek"><span class="mega-oge mega-ek-bas" tabindex="0"><i style="background:#FFE3C4">🎁</i>Ek Çalışmalar<em aria-hidden="true">▸</em></span><div class="mega-ek-alt">'
        + "".join(f'<a href="{k}ek-calismalar/{y}/{n}/index.html"><i style="background:{pr}">{sm}</i>{ad}</a>' for y, ad, sm, pr, _ in EK_CALISMALAR)
        + '</div></div></div>' for n in range(1, 5))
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
{robots}
<meta name="theme-color" content="#DCE7F7">
<link rel="icon" href="{k}favicon.ico" sizes="any">
<link rel="icon" href="{k}assets/favicon-48.png" type="image/png" sizes="48x48">
<link rel="icon" href="{k}assets/favicon-96.png" type="image/png" sizes="96x96">
<link rel="icon" href="{k}assets/favicon-192.png" type="image/png" sizes="192x192">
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
<nav class="sag-nav" aria-label="Kurumsal"><a href="{k}hakkimizda/index.html"{cur("hak")}>Hakkımızda</a><a class="ulas-dugme" href="{k}iletisim/index.html"{cur("ilet")}>Bize Ulaşın</a></nav>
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
  document.querySelectorAll(".mega-ek-bas").forEach(function (b) {{
    b.setAttribute("role", "button");
    b.addEventListener("click", function (ev) {{
      ev.stopPropagation();
      var ek = b.parentNode;
      ek.classList.toggle("acik");
      if (!ek.classList.contains("acik")) ek.blur();
    }});
  }});
  document.addEventListener("click", function (ev) {{
    if (!ev.target.closest(".dd")) document.querySelectorAll(".dd.acik").forEach(function (x) {{ x.classList.remove("acik"); }});
  }});
  var kok = "{k}", kutu = document.getElementById("arama"), girdi = document.getElementById("arama-girdi"),
      liste = document.getElementById("arama-sonuc"), dizin = null;
  function sade(t) {{
    return t.toLocaleLowerCase("tr").replace(/ı/g, "i").replace(/ğ/g, "g").replace(/ü/g, "u").replace(/ş/g, "s")
      .replace(/ö/g, "o").replace(/ç/g, "c").replace(/[.]/g, " ").replace(/\\s+/g, " ").trim();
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
  document.querySelectorAll(".ara-ac").forEach(function (b) {{ b.addEventListener("click", ac); }});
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
<p>Merak eden çocuklar, emek veren öğretmenler ve evde destek olan veliler için hazırlanan, Maarif Modeli uyumlu ücretsiz eğitim içerikleri.</p></div></div>
<div class="taban-sag"><h4>Bizi takip edin</h4><div class="sosyal">
<a href="{e(site.get('instagram') or '#')}" rel="noopener" aria-label="Instagram"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg></a>
<a href="{e(site.get('youtube') or k + 'youtube/index.html')}" rel="noopener" aria-label="YouTube"><svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="4" fill="currentColor"/><path d="M10 9l5 3-5 3z" fill="#DCE7F7"/></svg></a></div>
<a class="ulas-dugme" href="{k}iletisim/index.html">Bize Ulaşın</a></div>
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



def cocuk(x, y, ten, sac, gomlek, poz="kitap", sac_tip="kisa", olcek=1.0):
    """Basit, düz çizim bir çocuk karakteri (SVG grubu). x,y = ayakların ortası."""
    kol_sol = '<path d="M-30 -92 Q-52 -60 -40 -40" stroke="{t}" stroke-width="13" stroke-linecap="round" fill="none"/>'
    if poz == "el":      # el kaldırıyor
        kol_sag = '<path d="M30 -92 Q52 -130 44 -170" stroke="{t}" stroke-width="13" stroke-linecap="round" fill="none"/><circle cx="44" cy="-174" r="9" fill="{t}"/>'
        esya = ""
    elif poz == "kalem":
        kol_sag = '<path d="M30 -92 Q58 -78 62 -56" stroke="{t}" stroke-width="13" stroke-linecap="round" fill="none"/>'
        esya = '<g transform="translate(64 -60) rotate(-30)"><rect x="-5" y="-38" width="10" height="44" rx="2" fill="#F2C230"/><path d="M-5 6 L0 18 L5 6 Z" fill="#F5D9B0"/><rect x="-5" y="-44" width="10" height="7" rx="2" fill="#D64541"/></g>'
    else:                # kitap tutuyor
        kol_sol = '<path d="M-30 -92 Q-40 -64 -16 -58" stroke="{t}" stroke-width="13" stroke-linecap="round" fill="none"/>'
        kol_sag = '<path d="M30 -92 Q40 -64 16 -58" stroke="{t}" stroke-width="13" stroke-linecap="round" fill="none"/>'
        esya = '<g transform="translate(0 -62)"><path d="M-34 -22 L0 -16 L34 -22 L34 14 L0 20 L-34 14 Z" fill="#fff" stroke="#14213D" stroke-width="3" stroke-linejoin="round"/><path d="M0 -16 V20" stroke="#14213D" stroke-width="3"/><path d="M-26 -10 H-8 M-26 -2 H-8 M8 -10 H26 M8 -2 H26" stroke="#F28C28" stroke-width="3" stroke-linecap="round"/></g>'
    if sac_tip == "uzun":
        sac_ust = f'<path d="M-36 -150 Q-40 -196 0 -200 Q40 -196 36 -150 L40 -112 Q30 -118 28 -140 Q0 -160 -28 -140 Q-30 -118 -40 -112 Z" fill="{sac}"/>'
    elif sac_tip == "topuz":
        sac_ust = f'<circle cx="0" cy="-206" r="14" fill="{sac}"/><path d="M-36 -150 Q-38 -196 0 -198 Q38 -196 36 -150 Q20 -176 -8 -172 Q-28 -168 -36 -150 Z" fill="{sac}"/>'
    else:
        sac_ust = f'<path d="M-36 -150 Q-40 -198 0 -200 Q40 -198 36 -150 Q26 -172 4 -170 Q-6 -180 -20 -170 Q-30 -166 -36 -150 Z" fill="{sac}"/>'
    g = f"""<g transform="translate({x} {y}) scale({olcek})">
<ellipse cx="0" cy="4" rx="46" ry="8" fill="#14213D" opacity=".08"/>
<rect x="-24" y="-52" width="18" height="54" rx="9" fill="#14213D"/><rect x="6" y="-52" width="18" height="54" rx="9" fill="#14213D"/>
<rect x="-34" y="-108" width="68" height="66" rx="24" fill="{gomlek}"/>
{kol_sol}{kol_sag}{esya}
<rect x="-8" y="-122" width="16" height="16" fill="{ten}"/>
<circle cx="0" cy="-150" r="36" fill="{ten}"/>
{sac_ust}
<circle cx="-12" cy="-148" r="4" fill="#14213D"/><circle cx="12" cy="-148" r="4" fill="#14213D"/>
<circle cx="-21" cy="-136" r="6" fill="#F29C9C" opacity=".6"/><circle cx="21" cy="-136" r="6" fill="#F29C9C" opacity=".6"/>
<path d="M-10 -132 Q0 -122 10 -132" stroke="#14213D" stroke-width="3.5" stroke-linecap="round" fill="none"/>
</g>"""
    return g.replace("{t}", ten)


def kahraman_cizim():
    return f"""<svg class="cizim" viewBox="0 0 560 470" role="img" aria-label="Atom Kafa ve kitap okuyan çocuklar">
<circle cx="290" cy="235" r="205" fill="#FFE2BC"/>
<circle cx="290" cy="235" r="150" fill="#FFD29A" opacity=".6"/>
<g class="yuz yuz-1"><circle cx="70" cy="90" r="28" fill="#2F7FD1"/><text x="70" y="101" text-anchor="middle" font-family="Fredoka" font-weight="600" font-size="32" fill="#fff">A</text></g>
<g class="yuz yuz-2"><circle cx="500" cy="80" r="26" fill="#2E9E5B"/><text x="500" y="91" text-anchor="middle" font-family="Fredoka" font-weight="600" font-size="30" fill="#fff">3</text></g>
<g class="yuz yuz-3"><circle cx="520" cy="300" r="22" fill="#8A63D2"/><text x="520" y="310" text-anchor="middle" font-family="Fredoka" font-weight="600" font-size="28" fill="#fff">+</text></g>
<g class="yuz yuz-2"><path d="M40 270 l9 18 20 3 -14 14 3 20 -18 -9 -18 9 3 -20 -14 -14 20 -3 Z" fill="#F2C230"/></g>
<g class="yuz yuz-1"><path d="M430 30 l6 12 13 2 -9 9 2 13 -12 -6 -12 6 2 -13 -9 -9 13 -2 Z" fill="#D64541"/></g>
<defs><clipPath id="logo-daire"><circle cx="290" cy="130" r="84"/></clipPath></defs><circle cx="290" cy="134" r="86" fill="#14213D" opacity=".08"/><image href="assets/logo.png" x="200" y="40" width="180" height="180" clip-path="url(#logo-daire)"/>
{cocuk(150, 440, "#F1C29A", "#3B2A20", "#F28C28", "kitap", "uzun", 1.0)}
{cocuk(300, 452, "#C98B5E", "#1F1A17", "#2F7FD1", "el", "kisa", 1.05)}
{cocuk(440, 440, "#F6D0AE", "#8A4B22", "#2E9E5B", "kalem", "topuz", .95)}
</svg>"""


def daire_logo(k):
    """Atom Kafa logosu; çevresinde el yazısıyla dairesel 'AtomKafa Eğitim' yazısı."""
    return f"""<svg class="daire-logo" viewBox="0 0 200 200" role="img" aria-label="AtomKafa Eğitim ana sayfa">
<defs><path id="logo-yol" d="M100,100 m-76,0 a76,76 0 1,1 152,0 a76,76 0 1,1 -152,0"/>
<clipPath id="logo-kirp"><circle cx="100" cy="100" r="55"/></clipPath></defs>
<circle cx="100" cy="100" r="97" fill="#fff"/><circle cx="100" cy="100" r="97" fill="none" stroke="#F28C28" stroke-width="4"/>
<text font-family="Caveat, cursive" font-weight="700" font-size="31" fill="#14213D" letter-spacing="1">
<textPath href="#logo-yol" textLength="470" lengthAdjust="spacing">AtomKafa Eğitim ✦ AtomKafa Eğitim ✦</textPath></text>
<circle cx="100" cy="100" r="56" fill="#FDEFD6"/><image href="{k}assets/logo.png" x="28" y="28" width="144" height="144" clip-path="url(#logo-kirp)"/>
</svg>"""


def ana_sayfa():
    vitrin = "".join(f"""<a class="yayin" href="urunlerimiz/index.html">{kitap_maket(u)}
<span class="yayin-sinif">{int(u['sinif'])}. Sınıf · {e(u['ders'])}</span>
<span class="yayin-ad">{e(u['ad'])}</span>
<span class="yayin-tur">{e(u['tur'])}</span></a>""" for u in urunler[:4])
    yigin = "".join(kitap_maket(u, f"yigin-{i}") for i, u in enumerate(urunler[:3]))
    siniflar = "".join(f"""<div class="tur-kart" style="--vurgu:{TUR_RENK[klasor]}"><h3>{e(ad)}</h3><p>{ifade.capitalize()}</p>
<div class="tur-siniflar">{"".join(f'<a href="{klasor}/{n}/index.html">{n}<small>. sınıf</small></a>' for n in range(1, 5))}</div></div>""" for klasor, ad, _, ifade in TURLER)
    tanim = {
        "konu-anlatimi": "Konuyu görsellerle, adım adım ve ayrıntılı anlatan sayfalar.",
        "defter-notlari": "Çocuğun deftere kolayca yazabileceği kısa ve sade özetler.",
        "etkinlik-kagitlari": "Kazanımları oyunla buluşturan, renkli ve uygulamalı sayfalar.",
        "yeni-nesil-sorular": "Okuduğunu anlama ve akıl yürütmeyi geliştiren beceri soruları.",
        "yaprak-testler": "Her kazanım için ölçme sayfaları; her testte QR ile cevap anahtarı.",
    }
    besli = "".join(f'<a class="p-madde" style="--vurgu:{TUR_RENK[kl]}" href="{kl}/index.html"><span class="p-num">0{i}</span><h3>{e(ad)}</h3><p>{tanim[kl]}</p></a>'
                    for i, (kl, ad, _, _) in enumerate(TURLER, 1))
    govde = f"""
<section class="p-kahraman bant-desen"><div class="kapsayici p-kahraman-izgara">
<div>
<p class="p-ust">AtomKafa Eğitim</p>
<h1 class="p-baslik">Merakla öğrenen<br>çocuklar için.</h1>
<p class="p-giris">İlkokul 1-4. sınıflar için Türkiye Yüzyılı Maarif Modeli'ne uygun konu anlatımı, defter notu, etkinlik kağıdı ve testler. Basılı ve PDF olarak.</p>
<div class="dugmeler">
<a class="btn btn-lacivert" href="urunlerimiz/index.html">Kitaplarımızı inceleyin</a>
<a class="p-link" href="cevap-anahtarlari/index.html">Cevap anahtarları →</a>
</div>
</div>
<div class="p-cizim">{kahraman_cizim()}</div>
</div></section>

<section class="p-serit"><div class="kapsayici p-serit-ic">
<span>Maarif Modeli uyumlu</span><span>1-4. sınıf</span><span>QR ile cevap anahtarı</span><span>Basılı ve PDF</span>
</div></section>

<section class="p-bolum"><div class="kapsayici">
<div class="p-bolum-ust"><div><p class="p-ust">Kitaplarımız</p><h2 class="p-h2">Sınıfta ve evde<br>güvenle kullanılan kaynaklar</h2></div>
<a class="p-link" href="urunlerimiz/index.html">Tümünü gör →</a></div>
<div class="yayin-izgara">{vitrin}</div>
</div></section>

<section class="p-bolum p-beyaz"><div class="kapsayici">
<div class="p-bolum-ust"><div><p class="p-ust">İçeriklerimiz</p><h2 class="p-h2">Beş içerik türü,<br>tek bir yaklaşım.</h2></div></div>
<div class="p-besli">{besli}</div></div></section>

<section class="p-bolum bant-mavi"><div class="kapsayici p-ikili">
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

<section class="p-bolum p-alinti-bolum bant-yesil"><div class="kapsayici">
<p class="p-ust">Hakkımızda</p>
<blockquote class="p-alinti">“Çocuklara ezberlemeyi değil, merak etmeyi öğretmek istiyoruz. Her sayfayı bir öğrencinin gözünden, bir öğretmenin titizliğiyle hazırlıyoruz.”</blockquote>
<p class="p-imza"><b>{e(site['yazar'])}</b><br>AtomKafa Eğitim</p>
<p style="margin-top:1.5rem"><a class="p-link" href="hakkimizda/index.html">Hakkımızda →</a></p>
</div></section>

<section class="p-bolum bant-mor"><div class="kapsayici p-ikili p-ikili-ters">
<div><p class="p-ust">Ücretsiz PDF'ler</p><h2 class="p-h2">Ne arıyorsunuz?</h2>
<p class="p-metin">Türü ve sınıfı seçin; indirip hemen yazdırın.</p></div>
<div class="tur-liste">{siniflar}</div>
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


TURLER = [
    # klasör, menü adı, pdfler.json "tur" değeri, açıklamadaki ifade
    ("konu-anlatimi", "Konu Anlatımı", "konu-anlatimi", "konu anlatımı"),
    ("defter-notlari", "Defter Notları", "defter-notu", "defter notu"),
    ("etkinlik-kagitlari", "Etkinlik Kağıtları", "etkinlik", "etkinlik kağıdı"),
    ("yeni-nesil-sorular", "Yeni Nesil Sorular", "yeni-nesil", "yeni nesil soru"),
    ("yaprak-testler", "Yaprak Testler", "yaprak-test", "yaprak test"),
]
# Her içerik türünün kendi rengi (menü noktası, kart şeridi, sınıf düğmeleri)
TUR_RENK = {
    "konu-anlatimi": "#2F6FDB", "defter-notlari": "#2BA36B", "etkinlik-kagitlari": "#F28C28",
    "yeni-nesil-sorular": "#7A52C7", "yaprak-testler": "#D64541",
}
TUR_SIMGE = {"konu-anlatimi": "📘", "defter-notlari": "📒", "etkinlik-kagitlari": "✂️",
             "yeni-nesil-sorular": "🧩", "yaprak-testler": "📝"}
# İçeriklerimiz panelindeki sınıf sütunlarının pastel tonları
SINIF_PASTEL = {1: "#FFD8B0", 2: "#C9DCFB", 3: "#C7EDD9", 4: "#DED1F7"}
TUR_PASTEL = {"konu-anlatimi": "#CFE0FB", "defter-notlari": "#CDEFDD", "etkinlik-kagitlari": "#FFE0BF",
              "yeni-nesil-sorular": "#E3D8F8", "yaprak-testler": "#FAD4D4"}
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
OGRENCI_SAYFALARI = [
    ("boyama-sayfalari", "Boyama Sayfaları", "🖍️", "#FFD8B0", "Yazdır, boya, eğlen"),
    ("oyunlar", "Oyunlar", "🎲", "#C7EDD9", "Oynayarak öğren"),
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
            ogeler = [d for d in pdf_veri["pdfler"] if int(d["sinif"]) == n and d.get("tur") == tur]

            def liste(ogeler):
                if not ogeler:
                    return '<p class="pdf-yakinda">Bu bölüme yakında yeni PDF\'ler eklenecek.</p>'
                return f'<div class="cevap-liste">{"".join(pdf_satiri(d) for d in ogeler)}</div>'

            icerik = liste(ogeler)
            ek = ""
            if klasor == CEVAP_TURU:
                satir = []
                for kitap in veri["kitaplar"]:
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
            govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<nav class="ekmek"><a href="../index.html">{e(ad)}</a></nav>
<p class="p-ust">{e(ad)}</p><h1 class="p-baslik">{n}. Sınıf {e(ad)}</h1>
<p class="p-giris">{n}. sınıf {ifade} PDF'leri. Çoğu ücretsiz: tıkla, indir, yazdır.</p>
<div class="filtreler sinif-gecis">{diger_siniflar}</div></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{icerik}</div></section>{ek}"""
            yaz(f"{klasor}/{n}/index.html", sayfa(f"{klasor}/{n}/index.html", f"{n}. Sınıf {ad}", govde, aktif=klasor,
                aciklama=f"{n}. sınıf ücretsiz {ifade} PDF'leri. Maarif Modeli (TYMM) uyumlu, indir ve yazdır. AtomKafa Eğitim."))

    # Eski "Sınıflar" ve "İletişim" adresleri yeni sayfalara gider.
    yonlendirme("planlar/index.html", "ogretmenler/index.html")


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


def ek_calisma_sayfalari():
    for y, ad, sm, pr, acik in EK_CALISMALAR:
        for n in range(1, 5):
            yol = f"ek-calismalar/{y}/{n}/index.html"
            govde = ust_bolum(f"{n}. Sınıf · Ek Çalışmalar", ad, acik) + \
                f'<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici">{yakinda_kutu(f"{n}. sınıf {ad.lower()} çok yakında burada.")}</div></section>'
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
        kartlar = "".join(
            f'<a class="sinif-tur" href="../../{kl}/{n}/index.html" style="--r:{TUR_RENK[kl]};--p:{TUR_PASTEL[kl]}">'
            f'<i>{TUR_SIMGE[kl]}</i><b>{ad}</b><span>→</span></a>' for kl, ad, _, _ in TURLER)
        diger = "".join(f'<a class="filtre" href="../{m}/index.html" aria-pressed="{str(m == n).lower()}">{m}. Sınıf</a>' for m in range(1, 5))
        govde = f"""<section class="p-sayfa-ust"><div class="kapsayici">
<p class="p-ust">İçeriklerimiz</p><h1 class="p-baslik">{n}. Sınıf</h1>
<p class="p-giris">{n}. sınıf için Maarif Modeli uyumlu içerikler. Türünü seç.</p>
<div class="filtreler sinif-gecis">{diger}</div></div></section>
<section class="p-bolum" style="padding-top:1.5rem"><div class="kapsayici"><div class="sinif-turler" style="--s:{SINIF_PASTEL[n]}">{kartlar}</div></div></section>"""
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
        ("Kısaca", ["atomkafatv.com'da üyelik, form veya ödeme yoktur. Sizden ad, e-posta, telefon gibi bir bilgi istemeyiz ve toplamayız."]),
        ("Ziyaret istatistikleri", ["Kaç kişinin hangi sayfaları ziyaret ettiğini görmek için GoatCounter adlı istatistik aracını kullanıyoruz. GoatCounter çerez kullanmaz ve sizi kişi olarak tanımaz; yalnızca sayfa adı, ziyaretin nereden geldiği, ülke/şehir ve cihaz türü gibi toplu bilgileri gösterir.",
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
        govde = ust_bolum("AtomKafa Eğitim", baslik, f"Son güncelleme: {YASAL_TARIH}") + \
            f'<section class="p-bolum" style="padding-top:1rem"><div class="kapsayici"><article class="yasal-metin">{icerik}</article></div></section>'
        yaz(f"{yol}/index.html", sayfa(f"{yol}/index.html", baslik, govde, aciklama=aciklama))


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
        sayfa("cevap-anahtarlari/index.html", "Cevap Anahtarları", govde, aktif=CEVAP_TURU))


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
<nav class="ekmek"><a href="../../yaprak-testler/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf Yaprak Testler</a> › <a href="{kitap_link}">{e(kitap['ad'])}</a></nav>
<p class="p-ust">Cevap anahtarı · Test {no}</p>
<h1 class="ca-baslik">{e(t['baslik'])}</h1>
<p class="ca-bilgi">{e(bilgi)}</p>
<div class="ca-ipucu"><span>💡</span><p>Cevaplar <b class="yesil">yeşil</b> ile işaretlendi. Kendi kâğıdınla karşılaştır, yanlışlarını tekrar çöz.</p></div>
<div class="dugmeler ca-eylemler">{eylemler}</div>
</div></section>
<section class="ca-govde"><div class="kapsayici">{icerik}{gezinme}
<p class="ca-kitap"><a class="p-link" href="{kitap_link}">{e(kitap['ad'])}: tüm testler →</a></p></div></section>"""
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
<nav class="ekmek"><a href="../../yaprak-testler/{kitap['sinif']}/index.html">{kitap['sinif']}. Sınıf Yaprak Testler</a> › <a href="{kitap_link}">{e(kitap['ad'])}</a></nav>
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
    dizin = [{"b": ad, "a": "Tüm sınıflar", "u": f"{kl}/index.html"} for kl, ad, _, _ in TURLER]
    dizin += [{"b": f"{n}. Sınıf {ad}", "a": ad, "u": f"{kl}/{n}/index.html", "e": ifade} for kl, ad, _, ifade in TURLER for n in range(1, 5)]
    tur_kl = {t: kl for kl, _, t, _ in TURLER}
    for d in pdf_veri.get("pdfler", []):
        kl = tur_kl.get(d.get("tur"))
        if kl:
            dizin.append({"b": d["ad"], "a": f"{d.get('sinif')}. Sınıf · {d.get('ders', '')}", "u": f"{kl}/{d.get('sinif')}/index.html"})
    for kitap in veri["kitaplar"]:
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
    dizin += [{"b": f"{n}. Sınıf {ad}", "a": "Ek Çalışmalar", "u": f"ek-calismalar/{y}/{n}/index.html"} for y, ad, _, _, _ in EK_CALISMALAR for n in range(1, 5)]
    dizin += [{"b": "Cevap Anahtarları", "a": "Tüm testler", "u": "cevap-anahtarlari/index.html"},
              {"b": "Hakkımızda", "a": "AtomKafa Eğitim", "u": "hakkimizda/index.html"},
              {"b": "Bizimle İletişime Geçin", "a": "Bize Ulaşın · Instagram, YouTube", "u": "iletisim/index.html", "e": "iletisim bize ulasin"}]
    yaz("arama.json", json.dumps(dizin, ensure_ascii=False))
    yaz("robots.txt", f"User-agent: *\nDisallow: /qr/\nSitemap: {BASE_URL}/sitemap.xml\n")
    urller = (["/", "/urunlerimiz/"] + [f"/urunlerimiz/{n}/" for n in range(1, 5)]
              + [u for klasor, _, _, _ in TURLER for u in [f"/{klasor}/"] + [f"/{klasor}/{n}/" for n in range(1, 5)]]
              + ["/cevap-anahtarlari/", "/ogretmenler/", "/ogrenciler/"] + [f"/sinif/{n}/" for n in range(1, 5)]
              + [f"/ogretmenler/{y}/" for y, *_ in OGRETMEN_SAYFALARI] + [f"/ogrenciler/{y}/" for y, *_ in OGRENCI_SAYFALARI]
              + ["/hakkimizda/", "/iletisim/"] + [f"/{y}/" for y, *_ in YASAL])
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
    tur_sayfalari()
    bilgi_sayfalari()
    yasal_sayfalar()
    ek_calisma_sayfalari()
    liste_sayfasi()
    test_sayfalari()
    qr_kodlari()
    diger()
    sayi = sum(len(k["testler"]) for k in veri["kitaplar"])
    print(f"Tamam: {len(veri['kitaplar'])} kitap, {sayi} test -> {DIST}")


if __name__ == "__main__":
    main()
