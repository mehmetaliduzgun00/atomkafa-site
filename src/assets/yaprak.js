/* Cevaplı yaprak: sayfalar soldan ciltli gibi üst üste durur, çevrilince altından sonraki çıkar.
   Sayfa sayısı serbesttir. "Çevir" düğmesi, parmakla sürükleme, sayfa düğmeleri ve ok tuşları çalışır;
   iki parmakla büyütme tarayıcıya bırakılır. */
(function () {
  var y = document.querySelector(".yaprak");
  if (!y) return;
  var sahne = y.querySelector(".yaprak-sahne"), buyut = y.querySelector(".yaprak-buyut"), cevir = y.querySelector(".yaprak-cevir");
  var yuzler = [].slice.call(y.querySelectorAll(".yaprak-sayfa")), dugmeler = y.querySelectorAll("[data-yuz]");
  var son = yuzler.length - 1, acik = 0, konum = 0, surukle = null;
  yuzler.forEach(function (d, i) { d.style.zIndex = son - i + 1; });
  y.classList.add("hazir");

  // p: çevrilmiş sayfa miktarı. 0 ilk sayfa, 1 ikinci sayfa, 0,5 ilk sayfa yarı çevrilmiş.
  function ciz(p) {
    konum = p;
    yuzler.forEach(function (d, i) {
      var t = Math.min(1, Math.max(0, p - i));
      d.style.transform = "rotateY(" + -178 * t + "deg)";
      d.style.opacity = t > .5 ? Math.max(0, 1 - (t - .5) * 2.4) : 1;
      d.style.visibility = t >= 1 ? "hidden" : "visible";
      d.querySelector(".yaprak-golge").style.opacity = .55 * Math.min(1, Math.max(0, i - p));
    });
  }
  function git(hedef) {
    acik = Math.min(son, Math.max(0, hedef));
    y.classList.add("akiyor");
    ciz(acik);
    yuzler.forEach(function (d, i) { d.setAttribute("aria-hidden", i !== acik); });
    dugmeler.forEach(function (d) { d.setAttribute("aria-pressed", +d.dataset.yuz === acik); });
    if (!cevir) return;
    cevir.classList.toggle("geri", acik === son);
    cevir.textContent = acik < son ? "Çevir ➜" : son === 1 ? "↩ Ön yüze dön" : "↩ Başa dön";
  }
  function basaKaydir() {
    sahne.scrollTop = 0;
    if (sahne.getBoundingClientRect().top < 0) y.scrollIntoView({ block: "start", behavior: "smooth" });
  }
  function buyukMu() { return y.classList.contains("yakin") || (window.visualViewport && visualViewport.scale > 1.05); }

  dugmeler.forEach(function (d) { d.addEventListener("click", function () { git(+d.dataset.yuz); basaKaydir(); }); });
  if (cevir) cevir.addEventListener("click", function () { git(acik < son ? acik + 1 : 0); basaKaydir(); });
  buyut.addEventListener("click", function () {
    var a = y.classList.toggle("yakin");
    buyut.setAttribute("aria-pressed", a);
    buyut.textContent = a ? "🔍 Küçült" : "🔍 Büyüt";
    sahne.scrollTo(0, 0);
  });
  document.addEventListener("keydown", function (e) {
    if (/^(INPUT|TEXTAREA)$/.test(e.target.tagName)) return;
    if (e.key === "ArrowRight") git(acik + 1);
    if (e.key === "ArrowLeft") git(acik - 1);
  });

  sahne.addEventListener("pointerdown", function (e) {
    if (!e.isPrimary) { birak(true); return; }
    if (e.button || buyukMu()) return;
    surukle = { x: e.clientX, y: e.clientY, id: e.pointerId, oynadi: false };
  });
  window.addEventListener("pointermove", function (e) {
    if (!surukle || e.pointerId !== surukle.id) return;
    var dx = e.clientX - surukle.x;
    if (!surukle.oynadi) {
      if (Math.abs(dx) < 8 || Math.abs(dx) < Math.abs(e.clientY - surukle.y)) return;
      surukle.oynadi = true;
      y.classList.remove("akiyor");
    }
    var pay = Math.min(1, Math.max(-1, -dx / (sahne.clientWidth * .9)));
    ciz(Math.min(son, Math.max(0, acik + pay)));
  });
  function birak(iptal) {
    if (!surukle) return;
    var oynadi = surukle.oynadi, fark = konum - acik;
    surukle = null;
    if (oynadi) git(iptal === true || Math.abs(fark) < .18 ? acik : acik + (fark > 0 ? 1 : -1));
  }
  window.addEventListener("pointerup", birak);
  window.addEventListener("pointercancel", function () { birak(true); });
  sahne.addEventListener("dragstart", function (e) { e.preventDefault(); });
  git(0);
})();
