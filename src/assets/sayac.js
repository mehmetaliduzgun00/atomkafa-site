/* Yazdır ve İndir tıklamalarını hangi kâğıt olduğuyla birlikte GoatCounter'a yazar (çerezsiz).
   Panelde "yazdir/<kâğıt>" ve "indir/<kâğıt>" adıyla görünür. Kâğıdın kodu ve adı, düğmenin içinde durduğu
   data-say ve data-say-ad alanlarından okunur; bu alan yoksa tıklama sayılmaz. */
(function () {
  // Yakalama aşamasında dinlenir: yazdir.js düğmeyi "Hazırlanıyor…" yapmadan önce çalışsın, ikinci dokunuş sayılmasın.
  document.addEventListener("click", function (ev) {
    var d = ev.target.closest("[data-yazdir], [data-yazdir-sayfalar], a[download]"), kagit = d && d.closest("[data-say]");
    if (!kagit || d.getAttribute("aria-busy") === "true" || !window.goatcounter || !goatcounter.count) return;
    var indir = d.hasAttribute("download");
    goatcounter.count({
      event: true,
      path: (indir ? "indir/" : "yazdir/") + kagit.dataset.say,
      title: (indir ? "İndir: " : "Yazdır: ") + kagit.dataset.sayAd
    });
    artir(kagit.dataset.say, indir ? "indir" : "yazdir");
  }, true);

  /* Kartlardaki Yazdır ve İndir düğmelerinin altında kaç kez kullanıldıkları. Sayı GoatCounter'dan okunur; orada
     "Allow adding visitor counts on your website" ayarı açık olmalıdır. Hiç kullanılmamışsa ya da sayı
     okunamazsa hiçbir şey yazmaz. GoatCounter sayıyı 4 saate kadar bekletebilir. */
  var ADRES = "https://atomkafa.goatcounter.com/counter/";
  var TURLER = { yazdir: ["[data-yazdir]", " yazdırma"], indir: ["a[download]", " indirme"] };
  var sayilar = {};  // "yazdir/<kâğıt>" -> { sayi, artti, yazi }

  function goster(s, tur) { s.yazi.textContent = s.sayi.toLocaleString("tr-TR") + TURLER[tur][1]; }
  function ekle(kart, tur, sayi) {
    var dugme = kart.querySelector(".pk-dugmeler " + TURLER[tur][0]);
    var kutu = document.createElement("span"), yazi = document.createElement("small");
    kutu.className = "pk-sayili";
    yazi.className = "pk-sayi";
    dugme.replaceWith(kutu);
    kutu.append(dugme, yazi);
    goster(sayilar[tur + "/" + kart.dataset.say] = { sayi: sayi, yazi: yazi }, tur);
  }
  // Basan kişi sayının arttığını hemen görsün; aynı sayfada bir kez artar.
  function artir(kagit, tur) {
    var s = sayilar[tur + "/" + kagit];
    if (!s || s.artti) return;
    s.artti = true;
    s.sayi++;
    goster(s, tur);
  }
  document.querySelectorAll(".pdf-kart[data-say]").forEach(function (kart) {
    Object.keys(TURLER).forEach(function (tur) {
      fetch(ADRES + encodeURIComponent(tur + "/" + kart.dataset.say) + ".json").then(function (c) {
        return c.ok ? c.json() : null;
      }).then(function (v) {
        var n = v ? +String(v.count).replace(/\D/g, "") : 0;
        if (n) ekle(kart, tur, n);
      }).catch(function () {});
    });
  });
})();
