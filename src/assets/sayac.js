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
    if (!indir) artir(kagit);
  }, true);

  /* Kartlardaki Yazdır düğmesinin altında yazdırma sayısı. Sayı GoatCounter'dan okunur; orada
     "Allow adding visitor counts on your website" ayarı açık olmalıdır. Hiç yazdırılmamışsa ya da sayı
     okunamazsa hiçbir şey yazmaz. GoatCounter sayıyı 4 saate kadar bekletebilir. */
  var ADRES = "https://atomkafa.goatcounter.com/counter/";
  function yaz(kart, sayi) {
    var y = kart.querySelector(".pk-dugmeler [data-yazdir]"), s = kart.querySelector(".pk-sayi");
    if (!s) {
      var kutu = document.createElement("span");
      kutu.className = "pk-sayili";
      y.replaceWith(kutu);
      s = document.createElement("small");
      s.className = "pk-sayi";
      kutu.append(y, s);
    }
    kart.sayi = sayi;
    s.textContent = sayi.toLocaleString("tr-TR") + " yazdırma";
  }
  // Basan kişi sayının arttiğını hemen görsün; aynı sayfada bir kez artar.
  function artir(kagit) {
    document.querySelectorAll(".pdf-kart").forEach(function (kart) {
      if (kart.dataset.say !== kagit.dataset.say || kart.artti || !kart.sayi) return;
      kart.artti = true;
      yaz(kart, kart.sayi + 1);
    });
  }
  document.querySelectorAll(".pdf-kart[data-say]").forEach(function (kart) {
    fetch(ADRES + encodeURIComponent("yazdir/" + kart.dataset.say) + ".json").then(function (c) {
      return c.ok ? c.json() : null;
    }).then(function (v) {
      var n = v ? +String(v.count).replace(/\D/g, "") : 0;
      if (n) yaz(kart, n);
    }).catch(function () {});
  });
})();
