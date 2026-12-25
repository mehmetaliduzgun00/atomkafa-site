/* PDF kartları: "Ön İzle" sayfaları indirmeden ekranda açar (büyütülür, yazdırılır), "Yazdır" doğrudan yazdırır.
   Sayfalar build.py'nin ürettiği görsellerdir; telefon tarayıcıları sayfa içinde PDF açamadığı için PDF gömülmez.
   Betik çalışmazsa düğmeler PDF'ye giden sıradan bağlantılardır. */
(function () {
  var kartlar = document.querySelectorAll(".pdf-kart");
  if (!kartlar.length || !window.HTMLDialogElement) return;
  var OLCEKLER = [1, 1.5, 2, 3], olcek = 0, acikKart = null, baski = null, temizle = 0;

  var p = document.createElement("dialog");
  p.className = "oi";
  p.setAttribute("aria-labelledby", "oi-ad");
  p.innerHTML =
    '<div class="oi-ust"><div class="oi-ad"><b id="oi-ad"></b><small class="oi-no" aria-live="polite"></small></div>' +
    '<button type="button" class="oi-kapat" aria-label="Kapat">✕</button></div>' +
    '<div class="oi-sahne" tabindex="0"><div class="oi-sayfalar"></div></div>' +
    '<div class="oi-alt"><div class="oi-olcek"><button type="button" class="oi-kucult" aria-label="Küçült">−</button>' +
    '<span>🔍 <b class="oi-yuzde"></b></span><button type="button" class="oi-buyut" aria-label="Büyüt">+</button></div>' +
    '<button type="button" class="pk-dugme oi-yazdir">🖨️ Yazdır</button><a class="pk-dugme pk-ana oi-indir" download>⬇️ İndir</a></div>';
  document.body.appendChild(p);
  function bul(s) { return p.querySelector(s); }
  var sahne = bul(".oi-sahne"), sayfalar = bul(".oi-sayfalar"), no = bul(".oi-no");

  function adresler(kart) { return JSON.parse(kart.dataset.sayfalar); }

  function olcekle(yeni) {
    yeni = Math.min(OLCEKLER.length - 1, Math.max(0, yeni));
    // Ekranın ortasındaki yer, büyüyünce de ortada kalsın.
    var x = (sahne.scrollLeft + sahne.clientWidth / 2) / sahne.scrollWidth;
    var y = (sahne.scrollTop + sahne.clientHeight / 2) / sahne.scrollHeight;
    olcek = yeni;
    sayfalar.style.setProperty("--olcek", OLCEKLER[olcek]);
    sahne.scrollLeft = x * sahne.scrollWidth - sahne.clientWidth / 2;
    sahne.scrollTop = y * sahne.scrollHeight - sahne.clientHeight / 2;
    bul(".oi-yuzde").textContent = "%" + OLCEKLER[olcek] * 100;
    bul(".oi-kucult").disabled = olcek === 0;
    bul(".oi-buyut").disabled = olcek === OLCEKLER.length - 1;
  }

  function sayfaNo() {
    var orta = sahne.getBoundingClientRect().top + sahne.clientHeight / 2, hepsi = sayfalar.children, k = 1;
    for (var i = 0; i < hepsi.length; i++) if (hepsi[i].getBoundingClientRect().top < orta) k = i + 1;
    var yazi = "Sayfa " + k + " / " + hepsi.length;
    if (no.textContent !== yazi) no.textContent = yazi;
  }

  function ac(kart) {
    acikKart = kart;
    bul("#oi-ad").textContent = kart.dataset.ad;
    bul(".oi-indir").href = kart.dataset.pdf;
    sayfalar.textContent = "";
    adresler(kart).forEach(function (adres, i) {
      var g = document.createElement("img");
      g.loading = i ? "lazy" : "eager";
      g.width = 1654; g.height = 2339;
      g.alt = kart.dataset.ad + ", sayfa " + (i + 1);
      g.src = adres;
      sayfalar.appendChild(g);
    });
    p.showModal();
    document.documentElement.classList.add("oi-acik");
    olcekle(0);
    sahne.scrollTo(0, 0);
    sayfaNo();
    history.pushState({ onizleme: true }, "");  // telefonun geri tuşu yalnız ön izlemeyi kapatsın
  }
  function kapat() { if (p.open) p.close(); }
  p.addEventListener("close", function () {
    document.documentElement.classList.remove("oi-acik");
    sayfalar.textContent = "";
    if (history.state && history.state.onizleme) history.back();
  });
  window.addEventListener("popstate", kapat);

  function baskiyiKaldir() {
    clearTimeout(temizle);
    if (baski) baski.forEach(function (d) { d.remove(); });
    baski = null;
    document.documentElement.classList.remove("oi-baski-var");
  }
  function yazdir(kart, dugme) {
    if (dugme.getAttribute("aria-busy") === "true") return;
    // Bazı uygulama içi tarayıcılarda yazdırma yok: PDF açılır, oradan yazdırılır.
    if (typeof window.print !== "function") { location.href = kart.dataset.pdf; return; }
    var yazi = dugme.textContent;
    dugme.setAttribute("aria-busy", "true");
    dugme.textContent = "Hazırlanıyor…";
    baskiyiKaldir();
    var kutu = document.createElement("div"), stil = document.createElement("style");
    kutu.className = "oi-baski";
    stil.textContent = "@page { size: A4 portrait; margin: 0; }";
    baski = [kutu, stil];
    document.head.appendChild(stil);
    document.body.appendChild(kutu);
    Promise.all(adresler(kart).map(function (adres) {
      return new Promise(function (tamam, hata) {
        var g = new Image();
        g.onload = tamam; g.onerror = hata; g.alt = "";
        g.src = adres;
        kutu.appendChild(g);
      });
    })).then(function () {
      document.documentElement.classList.add("oi-baski-var");
      window.print();
    }).catch(function () {
      baskiyiKaldir();
      location.href = kart.dataset.pdf;
    }).then(function () {
      dugme.removeAttribute("aria-busy");
      dugme.textContent = yazi;
    });
  }
  // iPhone "afterprint"i baskı penceresi hâlâ açıkken verebiliyor; sayfaları hemen kaldırma.
  window.addEventListener("afterprint", function () { clearTimeout(temizle); temizle = setTimeout(baskiyiKaldir, 60000); });

  kartlar.forEach(function (kart) {
    kart.querySelectorAll("[data-onizle]").forEach(function (d) {
      d.addEventListener("click", function (ev) {
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
        ev.preventDefault();
        ac(kart);
      });
    });
    var y = kart.querySelector("[data-yazdir]");
    y.addEventListener("click", function (ev) { ev.preventDefault(); yazdir(kart, y); });
  });
  bul(".oi-kapat").addEventListener("click", kapat);
  bul(".oi-buyut").addEventListener("click", function () { olcekle(olcek + 1); });
  bul(".oi-kucult").addEventListener("click", function () { olcekle(olcek - 1); });
  bul(".oi-yazdir").addEventListener("click", function () { yazdir(acikKart, this); });
  sahne.addEventListener("scroll", sayfaNo, { passive: true });
  sahne.addEventListener("click", function (ev) { if (ev.target === sahne || ev.target === sayfalar) kapat(); });
})();
