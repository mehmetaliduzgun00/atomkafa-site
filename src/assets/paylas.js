/* Konu sayfasındaki "Paylaş" düğmesi: PDF'nin değil, sayfanın bağlantısını paylaşır.
   Instagram'ın web sitelerinden bağlantı alan bir adresi yok; ona telefonun kendi paylaşım menüsüyle gidilir.
   Tarayıcıda bu menü yoksa o seçenek görünmez. */
(function () {
  var dugme = document.querySelector("[data-paylas]");
  if (!dugme || !window.HTMLDialogElement) return;
  var ad = dugme.dataset.paylas, adres = dugme.dataset.adres, davet = ad + "\nÜcretsiz ön izle, yazdır, indir:";
  var p = document.getElementById("paylas"), durum = p.querySelector(".py-durum"), kopya = p.querySelector("[data-kopyala]"), menu = p.querySelector("[data-menu]");

  function kapat() { p.close(); }
  dugme.hidden = false;
  dugme.addEventListener("click", function () { durum.textContent = ""; p.showModal(); });
  p.querySelector(".py-kapat").addEventListener("click", kapat);
  p.addEventListener("click", function (ev) { if (ev.target === p || ev.target.closest("a")) kapat(); });

  function eskiKopyala() {
    var t = document.createElement("textarea"), oldu = false;
    t.value = adres; t.readOnly = true; t.className = "py-gizli";
    p.appendChild(t); t.select();
    try { oldu = document.execCommand("copy"); } catch (h) { /* aşağıda söylenir */ }
    t.remove(); kopya.focus();
    return oldu;
  }
  kopya.addEventListener("click", function () {
    var is = navigator.clipboard ? navigator.clipboard.writeText(adres).then(function () { return true; }, eskiKopyala) : Promise.resolve(eskiKopyala());
    is.then(function (oldu) { durum.textContent = oldu ? "✓ Link kopyalandı" : "Kopyalanamadı. Link: " + adres; });
  });

  if (typeof navigator.share === "function") {
    menu.hidden = false;
    menu.addEventListener("click", function () {
      navigator.share({ title: ad, text: davet, url: adres }).then(kapat, function (h) {
        if (h.name !== "AbortError") durum.textContent = "Paylaşım menüsü açılamadı. Linki kopyalayabilirsin.";
      });
    });
  }
})();
