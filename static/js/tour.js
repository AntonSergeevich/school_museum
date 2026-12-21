/* Виртуальный тур на Pannellum (лежит локально в static/vendor/pannellum). */
(function () {
  "use strict";
  var scenes = JSON.parse(document.getElementById("scenes-data").textContent);
  var first = JSON.parse(document.getElementById("first-scene").textContent);
  var card = document.getElementById("exhibit-card");
  var titleEl = document.querySelector("[data-scene-title]");

  function showCard(ex) {
    var img = card.querySelector("[data-card-img]");
    img.hidden = !ex.image; if (ex.image) img.src = ex.image;
    card.querySelector("[data-card-title]").textContent = ex.title;
    card.querySelector("[data-card-text]").textContent = ex.short || "";
    card.querySelector("[data-card-link]").href = ex.url;
    card.hidden = false;
  }
  card.querySelector(".exhibit-card__close").addEventListener("click", function () { card.hidden = true; });

  var cfg = { default: { firstScene: first, autoLoad: true, sceneFadeDuration: 900, hfov: 100, autoRotate: -2,
    strings: { loadingLabel: "Загрузка панорамы…", loadButtonLabel: "Нажмите,<br>чтобы загрузить", bylineLabel: "",
      noPanoramaError: "Панорама не найдена", fileAccessError: "Файл %s недоступен", genericWebGLError: "Браузер не поддерживает WebGL" } },
    scenes: {} };
  // Кабина Ил-62 стоит отдельно от зала: туда ведут через коридор. Чтобы её не искали,
  // стрелки к кабине и в коридор — жёлтые, с подписью, которая видна всегда (и на телефоне).
  var isCab = function (id) { return !!scenes[id] && /^Кабина/i.test(scenes[id].title); };
  var isCorridor = function (id) { return !!scenes[id] && /коридор/i.test(scenes[id].title); };
  var ids = Object.keys(scenes);
  // кнопка ведёт сразу к креслам пилотов — самый узнаваемый вид кабины
  var cabId = ids.filter(isCab).sort(function (a, b) { return /пилот/i.test(scenes[b].title) - /пилот/i.test(scenes[a].title); })[0];
  var hallId = ids.filter(function (id) { return !isCab(id) && !isCorridor(id); })
    .sort(function (a, b) { return /основная/i.test(scenes[b].title) - /основная/i.test(scenes[a].title); })[0];
  function label(div, text) {
    var s = document.createElement("span");
    s.className = "hs-label"; s.textContent = text;
    div.appendChild(s);
  }
  Object.keys(scenes).forEach(function (id) {
    var s = scenes[id];
    var here = isCab(id) ? "cab" : isCorridor(id) ? "corridor" : "hall";
    cfg.scenes[id] = { title: s.title, type: "equirectangular", panorama: s.panorama, preview: s.preview, yaw: s.yaw, pitch: s.pitch, northOffset: s.north || 0,
      hotSpots: s.hotSpots.map(function (h) {
        var o = { pitch: h.pitch, yaw: h.yaw, type: h.type, text: h.text };
        if (h.sceneId) {
          o.sceneId = h.sceneId; if (h.keepAzimuth) o.targetYaw = "sameAzimuth";
          var toCab = isCab(h.sceneId) && here !== "cab";
          var toCorridor = isCorridor(h.sceneId) && here === "hall";
          if (toCab || toCorridor) {
            o.cssClass = "hs-cockpit";
            o.createTooltipFunc = label;
            o.createTooltipArgs = toCab ? "Кабина Ил-62" : "Кабина Ил-62 — через коридор";
          }
        }
        if (h.exhibit) {
          o.cssClass = "hs-exhibit";
          o.clickHandlerFunc = function () { showCard(h.exhibit); };
        }
        return o;
      }) };
  });

  var viewer = pannellum.viewer("pano", cfg);
  var buttons = document.querySelectorAll("[data-scene]");
  function mark(id) {
    buttons.forEach(function (b) { b.classList.toggle("is-active", b.dataset.scene === id); });
    if (titleEl && scenes[id]) titleEl.textContent = scenes[id].title;
    card.hidden = true;
  }
  // Кнопка «Кабина Ил-62» / «В зал музея» и ссылка на 3D-кабину
  var jump = document.querySelector("[data-jump]"), go3d = document.querySelector("[data-cockpit-3d]");
  function updateJump(id) {
    if (!jump) return;
    var inCab = isCab(id);
    var target = inCab ? hallId : cabId;
    jump.hidden = !target;
    jump.dataset.target = target || "";
    jump.textContent = inCab ? "← В зал музея" : "✈ Кабина Ил-62";
    jump.classList.toggle("is-cab", !inCab);
    if (go3d) go3d.hidden = !inCab;
  }
  if (jump) jump.addEventListener("click", function () { if (jump.dataset.target) viewer.loadScene(jump.dataset.target); });
  // точки кабины — в начало ленты снизу, с жёлтой рамкой
  var strip = document.querySelector(".tour__scenes");
  if (strip) Array.from(buttons).filter(function (b) { return isCab(b.dataset.scene); }).reverse()
    .forEach(function (b) { b.classList.add("is-cab"); strip.insertBefore(b, strip.firstChild); });
  viewer.on("scenechange", function (id) { mark(id); updateJump(id); });
  mark(first); updateJump(first);
  buttons.forEach(function (b) { b.addEventListener("click", function () { viewer.loadScene(b.dataset.scene); }); });
  viewer.on("mousedown", function () { viewer.stopAutoRotate(); });

  if (window.TOUR_MARKUP) {
    var out = document.querySelector("[data-markup-out]");
    viewer.on("mouseup", function (e) {
      var c = viewer.mouseEventToCoords(e);
      out.textContent = "pitch " + c[0].toFixed(1) + " · yaw " + c[1].toFixed(1);
    });
  }
})();
