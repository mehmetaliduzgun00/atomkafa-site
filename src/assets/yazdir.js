/* Sayfa görsellerini A4 olarak yazdırır; sitenin menüsü ve düğmeleri kâğıda çıkmaz.
   Kullanım: atomYazdir(görsel adresleri, düğme, yazdırılamazsa açılacak PDF)
   ya da düğmeye data-yazdir-sayfalar='["1.jpg", "2.jpg"]' yazmak yeter. */
(function () {
  var baski = null, temizle = 0;

  function baskiyiKaldir() {
    clearTimeout(temizle);
    if (baski) baski.forEach(function (d) { d.remove(); });
    baski = null;
    document.documentElement.classList.remove("oi-baski-var");
  }
  window.atomYazdir = function (adresler, dugme, pdf) {
    if (dugme.getAttribute("aria-busy") === "true") return;
    // Bazı uygulama içi tarayıcılarda yazdırma yok: PDF açılır, oradan yazdırılır.
    if (typeof window.print !== "function") { if (pdf) location.href = pdf; return; }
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
    Promise.all(adresler.map(function (adres) {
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
      if (pdf) location.href = pdf;
    }).then(function () {
      dugme.removeAttribute("aria-busy");
      dugme.textContent = yazi;
    });
  };
  // iPhone "afterprint"i baskı penceresi hâlâ açıkken verebiliyor; sayfaları hemen kaldırma.
  window.addEventListener("afterprint", function () { clearTimeout(temizle); temizle = setTimeout(baskiyiKaldir, 60000); });

  document.querySelectorAll("[data-yazdir-sayfalar]").forEach(function (d) {
    if (typeof window.print !== "function" && !d.href) { d.hidden = true; return; }
    d.addEventListener("click", function (ev) {
      ev.preventDefault();
      atomYazdir(JSON.parse(d.dataset.yazdirSayfalar), d, d.href);
    });
  });
})();
