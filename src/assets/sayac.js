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
  }, true);
})();
