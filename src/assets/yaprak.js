/* Cevaplı yaprak: sayfalar soldan ciltli gibi üst üste durur; çevrilen kâğıt tutulduğu yerden kıvrılır, altından sonraki çıkar.
   Sayfa sayısı serbesttir. "Çevir" düğmesi, parmakla sürükleme, sayfa düğmeleri ve ok tuşları çalışır;
   iki parmakla büyütme tarayıcıya bırakılır. */
(function () {
  var y = document.querySelector(".yaprak");
  if (!y) return;
  var sahne = y.querySelector(".yaprak-sahne"), buyut = y.querySelector(".yaprak-buyut"), cevir = y.querySelector(".yaprak-cevir");
  var kagit = y.querySelector(".yaprak-kagit"), yuzler = [].slice.call(y.querySelectorAll(".yaprak-sayfa")), dugmeler = y.querySelectorAll("[data-yuz]");
  var son = yuzler.length - 1, acik = 0, surukle = null, suruklendi = false, tur = null, kare = 0;
  var tuval = document.createElement("canvas"), c = tuval.getContext("2d");
  var azHareket = window.matchMedia("(prefers-reduced-motion: reduce)");
  tuval.className = "yaprak-tuval";
  tuval.setAttribute("aria-hidden", "true");
  kagit.appendChild(tuval);
  y.classList.add("hazir");

  /* Kıvrılma: kâğıdın sağ kenarındaki K noktası P'ye çekilir. İkisinin arasındaki çizgide kâğıt, r yarıçaplı
     bir silindire sarılıp geri döner. tur = { on: çevrilen sayfa, alt: altından çıkan sayfa, K, P, ... } */
  function goster(ustte, altta) {
    yuzler.forEach(function (d, i) { d.style.visibility = i === ustte || i === altta ? "visible" : "hidden"; });
  }
  function basla(on, alt, ky) {
    var im = yuzler[on].querySelector("img"), G = kagit.clientWidth, Y = kagit.clientHeight;
    if (azHareket.matches || buyukMu() || !im.complete || !im.naturalWidth || !yuzler[alt].querySelector("img").complete) return null;
    var o = Math.min(window.devicePixelRatio || 1, 2), sol = Math.round(G * .55), pay = Math.round(Y * .12);
    var t = { on: on, alt: alt, G: G, Y: Y, sol: sol, pay: pay, K: { x: G, y: ky }, P: { x: G, y: ky }, resim: document.createElement("canvas") };
    tuval.width = (G + sol + pay) * o; tuval.height = (Y + 2 * pay) * o;
    tuval.style.cssText = "display:block;left:" + -sol + "px;top:" + -pay + "px;width:" + (G + sol + pay) + "px;height:" + (Y + 2 * pay) + "px";
    t.o = o;
    t.resim.width = G * o; t.resim.height = Y * o;
    var rc = t.resim.getContext("2d");
    rc.fillStyle = "#fff"; rc.fillRect(0, 0, G * o, Y * o);
    rc.imageSmoothingQuality = "high"; rc.drawImage(im, 0, 0, G * o, Y * o);
    return t;
  }
  // Kâğıt soldan ciltli: tutulan nokta, cilde olan uzaklığından öteye çekilemez.
  function sinirla(P, t) {
    for (var n = 0; n < 3; n++) [0, t.Y].forEach(function (cy) {
      var en = Math.hypot(t.K.x, t.K.y - cy), u = Math.hypot(P.x, P.y - cy);
      if (u > en) P = { x: P.x * en / u, y: cy + (P.y - cy) * en / u };
    });
    return P;
  }
  function ciz(t, P) {
    P = t.P = sinirla(P, t);
    var G = t.G, Y = t.Y, dx = t.K.x - P.x, dy = t.K.y - P.y, D = Math.hypot(dx, dy), o = t.o;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, tuval.width, tuval.height);
    c.setTransform(o, 0, 0, o, t.sol * o, t.pay * o);
    var oran = dx / (2 * G);
    tuval.style.opacity = oran > .72 ? Math.max(0, 1 - (oran - .72) / .26) : 1;
    if (D < 1) { c.drawImage(t.resim, 0, 0, G, Y); return; }
    var r = Math.min(G * .1, D / Math.PI * .95), s = (D + Math.PI * r) / 2, ux = dx / D, uy = dy / D, aci = Math.atan2(uy, ux);
    var Ox = t.K.x - ux * s, Oy = t.K.y - uy * s, B = 2 * (G + Y), yari = Math.PI * r;

    function dondur() { c.translate(Ox, Oy); c.rotate(aci); }
    function geri() { c.rotate(-aci); c.translate(-Ox, -Oy); }
    // Kâğıdın düz duran kısmı
    c.save(); dondur(); c.beginPath(); c.rect(-B, -B, B + .5, 2 * B); c.clip(); geri();
    c.shadowColor = "rgba(20,33,61,.25)"; c.shadowBlur = 10 * o; c.drawImage(t.resim, 0, 0, G, Y); c.restore();
    // Kıvrımın alttaki sayfaya düşen gölgesi
    c.save(); c.beginPath(); c.rect(0, 0, G, Y); c.clip(); dondur();
    var en = r + G * .1, g = c.createLinearGradient(0, 0, en, 0);
    g.addColorStop(0, "rgba(20,33,61,.38)"); g.addColorStop(r / en, "rgba(20,33,61,.26)"); g.addColorStop(1, "rgba(20,33,61,0)");
    c.fillStyle = g; c.fillRect(0, -B, en, 2 * B); c.restore();
    // Silindire sarılan kısım, ince şeritler hâlinde
    var N = Math.max(10, Math.min(40, Math.round(yari / 2.5)));
    for (var i = 0; i < N; i++) {
      var s0 = yari * i / N, s1 = yari * (i + 1) / N, x0 = r * Math.sin(s0 / r), x1 = r * Math.sin(s1 / r), k = (x1 - x0) / (s1 - s0), orta = (s0 + s1) / 2 / r;
      if (Math.abs(k) < .004) continue;
      var arka = orta > Math.PI / 2;
      c.save(); dondur(); c.beginPath(); c.rect(Math.min(x0, x1) - .5, -B, Math.abs(x1 - x0) + 1, 2 * B); c.clip();
      c.translate(x0, 0); c.scale(k, 1); c.translate(-s0, 0); geri();
      yuzey(arka, arka ? .3 * Math.pow(Math.abs(Math.cos(orta) + 1), 1.4) : .3 * Math.pow(Math.sin(orta), 1.6));
      c.restore();
    }
    // Üste devrilip düz yatan arka yüz
    c.save(); dondur(); c.beginPath(); c.rect(-B, -B, B + .5, 2 * B); c.clip();
    c.translate(yari, 0); c.scale(-1, 1);
    c.beginPath(); c.rect(yari - .5, -B, B, 2 * B);
    var kose = [[0, 0], [G, 0], [G, Y], [0, Y]].map(function (q) { return [(q[0] - Ox) * ux + (q[1] - Oy) * uy, -(q[0] - Ox) * uy + (q[1] - Oy) * ux]; });
    var kalan = [], kat = yari - 1.5; // kıvrımla birleştiği yerde çizgi kalmasın diye azıcık taşar
    kose.forEach(function (q, n) {
      var w = kose[(n + 1) % 4], ic = q[0] >= kat;
      if (ic) kalan.push(q);
      if (ic !== w[0] >= kat) { var f = (kat - q[0]) / (w[0] - q[0]); kalan.push([kat, q[1] + f * (w[1] - q[1])]); }
    });
    if (kalan.length > 2) {
      c.beginPath(); kalan.forEach(function (q) { c.lineTo(q[0], q[1]); }); c.closePath();
      c.save(); c.shadowColor = "rgba(20,33,61,.4)"; c.shadowBlur = 22 * o; c.fillStyle = "#fff"; c.fill(); c.restore();
    }
    c.restore();

    function yuzey(arkasi, koyu) {
      // Arka yüz bembeyazdır, ön yüzdeki sorular arkadan görünmez.
      if (arkasi) { c.fillStyle = "#fff"; c.fillRect(0, 0, G, Y); } else c.drawImage(t.resim, 0, 0, G, Y);
      c.fillStyle = "rgba(20,33,61," + koyu.toFixed(3) + ")"; c.fillRect(0, 0, G, Y);
    }
  }
  function dur() { cancelAnimationFrame(kare); tur = null; tuval.style.display = "none"; goster(acik, acik); }
  // P'yi hedefe götürür; kavis, kâğıdın köşesinden kaldırılmış gibi durması içindir.
  function akit(t, hedefX, kavis) {
    var P0 = t.P, bas = 0, sure = 280 + 440 * Math.abs(hedefX - P0.x) / (2 * t.G);
    cancelAnimationFrame(kare);
    kare = requestAnimationFrame(function adim(z) {
      bas = bas || z;
      var a = Math.min(1, (z - bas) / sure), e = a < .5 ? 2 * a * a : 1 - Math.pow(2 - 2 * a, 2) / 2;
      if (a >= 1) return dur();
      ciz(t, { x: P0.x + (hedefX - P0.x) * e, y: P0.y + (t.K.y - P0.y) * e - kavis * Math.sin(Math.PI * e) });
      kare = requestAnimationFrame(adim);
    });
  }
  function isaretle() {
    yuzler.forEach(function (d, i) { d.setAttribute("aria-hidden", i !== acik); });
    dugmeler.forEach(function (d) { d.setAttribute("aria-pressed", +d.dataset.yuz === acik); });
    if (!cevir) return;
    cevir.classList.toggle("geri", acik === son);
    cevir.textContent = acik < son ? "Çevir ➜" : son === 1 ? "↩ Ön yüze dön" : "↩ Başa dön";
  }
  function git(hedef) {
    var once = acik;
    hedef = Math.min(son, Math.max(0, hedef));
    dur();
    acik = hedef;
    isaretle();
    var ileri = hedef > once, t = hedef !== once && basla(ileri ? once : hedef, ileri ? hedef : once, kagit.clientHeight);
    if (!t) { dur(); return; }
    tur = t;
    goster(t.alt, t.alt);
    ciz(t, { x: ileri ? t.G : -t.G, y: t.Y });
    akit(t, ileri ? -t.G : t.G, t.Y * .16);
  }
  function basaKaydir() {
    sahne.scrollTop = 0;
    if (sahne.getBoundingClientRect().top < 0) y.scrollIntoView({ block: "start", behavior: "smooth" });
  }
  function buyukMu() { return y.classList.contains("yakin") || (window.visualViewport && visualViewport.scale > 1.05); }

  dugmeler.forEach(function (d) { d.addEventListener("click", function () { git(+d.dataset.yuz); basaKaydir(); }); });
  if (cevir) cevir.addEventListener("click", function () { if (suruklendi) { suruklendi = false; return; } git(acik < son ? acik + 1 : 0); basaKaydir(); });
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

  // "Çevir" düğmesi kâğıdın sağ alt köşesinde durur; oradan tutup sürüklemek de kâğıdı kaldırır.
  function tut(e) {
    if (!e.isPrimary) { birak(true); return; }
    if (e.button || buyukMu() || surukle) return;
    surukle = { x: e.clientX, y: e.clientY, id: e.pointerId, oynadi: false };
    suruklendi = false;
  }
  sahne.addEventListener("pointerdown", tut);
  if (cevir) cevir.addEventListener("pointerdown", tut);
  window.addEventListener("pointermove", function (e) {
    if (!surukle || e.pointerId !== surukle.id) return;
    var dx = e.clientX - surukle.x, dy = e.clientY - surukle.y;
    if (!surukle.oynadi) {
      if (Math.abs(dx) < 8 || Math.abs(dx) < Math.abs(dy)) return;
      var ileri = dx < 0, komsu = acik + (ileri ? 1 : -1);
      if (komsu < 0 || komsu > son) { surukle = null; return; }
      dur();
      // Alttan tutulan kâğıt alt köşesinden, üstten tutulan üst köşesinden kalkar.
      var kutu = kagit.getBoundingClientRect(), ty = surukle.y - kutu.top, oran = ty / kutu.height;
      tur = basla(ileri ? acik : komsu, ileri ? komsu : acik, oran > .6 ? kutu.height : oran < .3 ? 0 : ty);
      if (!tur) { surukle = null; git(komsu); return; }
      goster(tur.alt, tur.alt);
      surukle.oynadi = suruklendi = true; surukle.ileri = ileri; surukle.komsu = komsu; surukle.sol = kutu.left; surukle.ust = ty - surukle.y;
      try { sahne.setPointerCapture(e.pointerId); } catch (hata) { /* parmak kalkmış olabilir */ }
    }
    // Kâğıdın kenarı kısa bir yolda parmağın altına gelir, sonra parmağı izler.
    var t = tur, kal = Math.pow(1 - Math.min(1, Math.abs(dx) / (t.G * .35)), 2), basX = surukle.ileri ? t.G : -t.G;
    ciz(t, { x: e.clientX - surukle.sol + (basX - (surukle.x - surukle.sol)) * kal, y: e.clientY + surukle.ust + (t.K.y - (surukle.y + surukle.ust)) * kal });
  });
  function birak(iptal) {
    if (!surukle) return;
    var b = surukle, t = tur;
    surukle = null;
    if (!b.oynadi || !t) return;
    var yol = (b.ileri ? t.G - t.P.x : t.P.x + t.G) / (2 * t.G), cevrildi = iptal !== true && yol > .2;
    if (cevrildi) { acik = b.komsu; isaretle(); }
    akit(t, b.ileri === cevrildi ? -t.G : t.G, 0);
  }
  window.addEventListener("pointerup", birak);
  window.addEventListener("pointercancel", function () { birak(true); });
  sahne.addEventListener("dragstart", function (e) { e.preventDefault(); });
  window.addEventListener("resize", function () { if (tur) { surukle = null; dur(); } });
  isaretle();
  dur();
})();
