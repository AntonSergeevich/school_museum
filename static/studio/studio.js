/* Кабинет музея: перетаскивание порядка, загрузка фото перетаскиванием,
   переключатели «На сайте», правка летописи прямо в списке, поиск.
   Без библиотек: всё на Pointer Events и fetch. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const csrf = () => $('meta[name="csrf-token"]')?.content || "";

  // ------------------------------------------------------------ сеть и тосты
  async function post(url, data = {}) {
    const r = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf(), "X-Requested-With": "fetch" },
      body: JSON.stringify(data),
    });
    let json = {};
    try { json = await r.json(); } catch (_) { /* не JSON — например, истекла сессия */ }
    if (!r.ok || json.ok === false) {
      if (r.status === 403 || r.redirected) throw new Error("Сессия истекла — обновите страницу и войдите снова.");
      throw new Error(json.error || "Не получилось сохранить. Проверьте интернет и попробуйте ещё раз.");
    }
    return json;
  }

  function toast(text, kind = "success", ms = 2600) {
    const box = $(".toasts");
    if (!box) return;
    const t = document.createElement("div");
    t.className = `toast toast--${kind}`;
    t.setAttribute("role", kind === "error" ? "alert" : "status");
    t.textContent = text;
    box.append(t);
    setTimeout(() => { t.classList.add("is-out"); setTimeout(() => t.remove(), 300); }, kind === "error" ? 6000 : ms);
  }
  const fail = (e) => toast(e.message || String(e), "error");

  // сообщения Django после сохранения формы тихо исчезают
  $$(".main > .toast").forEach((t) => setTimeout(() => { t.classList.add("is-out"); setTimeout(() => t.remove(), 300); }, 5000));

  // ------------------------------------------------------------ перетаскивание порядка
  const INTERACTIVE = "input, textarea, select, button, label, [contenteditable], .switch, .star";
  let drag = null;
  let justDragged = false;

  function itemOf(el) {
    const it = el.closest("[data-sortable] > [data-id]");
    return it && it.dataset.id !== "" ? it : null;
  }
  const kindOf = (list) => list.dataset.sortable;
  const idsOf = (list) => $$(":scope > [data-id]", list).map((e) => e.dataset.id).filter(Boolean);

  document.addEventListener("dragstart", (e) => {
    // родное перетаскивание ссылок и картинок мешает нашему
    if (e.target.closest?.("[data-sortable]")) e.preventDefault();
  });

  document.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || drag) return;
    const item = itemOf(e.target);
    if (!item) return;
    const onHandle = !!e.target.closest(".handle");
    if (!onHandle && e.target.closest(INTERACTIVE)) return;
    // на телефоне тянем только за ⠿, иначе страницу нельзя будет листать
    if (e.pointerType !== "mouse" && !onHandle) return;
    drag = { item, list: item.parentElement, from: item.parentElement, x0: e.clientX, y0: e.clientY,
             started: false, id: e.pointerId, before: idsOf(item.parentElement) };
    if (onHandle) { e.preventDefault(); start(e); }
  });

  function start(e) {
    const { item } = drag;
    const r = item.getBoundingClientRect();
    const ghost = item.cloneNode(true);
    ghost.classList.add("drag-ghost");
    ghost.removeAttribute("data-id");
    Object.assign(ghost.style, { width: `${r.width}px`, height: `${r.height}px`, left: `${r.left}px`, top: `${r.top}px` });
    document.body.append(ghost);
    drag.ghost = ghost;
    drag.dx = e.clientX - r.left;
    drag.dy = e.clientY - r.top;
    drag.started = true;
    item.classList.add("drag-slot");
    document.body.classList.add("is-sorting");
    try { item.setPointerCapture?.(drag.id); } catch (_) { /* не критично */ }
    autoScroll();
  }

  document.addEventListener("pointermove", (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    if (!drag.started) {
      if (Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) < 6) return;
      start(e);
    }
    e.preventDefault();
    drag.cx = e.clientX; drag.cy = e.clientY;
    drag.ghost.style.left = `${e.clientX - drag.dx}px`;
    drag.ghost.style.top = `${e.clientY - drag.dy}px`;
    place(e.clientX, e.clientY);
  }, { passive: false });

  function place(x, y) {
    const { item } = drag;
    const kind = kindOf(drag.list);
    const under = document.elementFromPoint(x, y);
    if (!under) return;
    const list = under.closest(`[data-sortable="${kind}"]`);
    if (!list) return;
    // в другой список можно только экспонат (перенос между разделами)
    if (list !== drag.list && !("group" in list.dataset && "group" in drag.from.dataset)) return;
    $$(".is-target").forEach((l) => l.classList.remove("is-target"));
    if (list !== drag.from) list.classList.add("is-target");
    const over = under.closest("[data-sortable] > [data-id]");
    if (over && over !== item && over.parentElement === list) {
      const r = over.getBoundingClientRect();
      const sameList = item.parentElement === list;
      let after;
      if (sameList) {
        const kids = [...list.children];
        after = kids.indexOf(over) > kids.indexOf(item);
      } else {
        // в сетке решаем по горизонтали, в столбике — по вертикали
        const grid = getComputedStyle(list).display === "grid";
        after = grid ? x > r.left + r.width / 2 : y > r.top + r.height / 2;
      }
      list.insertBefore(item, after ? over.nextSibling : over);
    } else if (!over && list !== item.parentElement) {
      const items = $$(":scope > [data-id]", list);
      const last = items[items.length - 1];
      list.insertBefore(item, last ? last.nextSibling : list.firstChild);
    }
    drag.list = item.parentElement;
  }

  function autoScroll() {
    if (!drag || !drag.started) return;
    const edge = 70, y = drag.cy ?? -1;
    if (y >= 0) {
      if (y < edge) window.scrollBy(0, -Math.ceil((edge - y) / 4));
      else if (y > innerHeight - edge) window.scrollBy(0, Math.ceil((y - innerHeight + edge) / 4));
      if (y < edge || y > innerHeight - edge) place(drag.cx, drag.cy);
    }
    requestAnimationFrame(autoScroll);
  }

  async function finish(e) {
    if (!drag || (e && e.pointerId !== drag.id)) return;
    const d = drag;
    drag = null;
    if (!d.started) return;
    d.ghost.remove();
    d.item.classList.remove("drag-slot");
    document.body.classList.remove("is-sorting");
    $$(".is-target").forEach((l) => l.classList.remove("is-target"));
    justDragged = true;
    setTimeout(() => { justDragged = false; }, 50);
    const to = d.item.parentElement;
    const moved = to !== d.from;
    if (!moved && idsOf(to).join() === d.before.join()) return;
    try {
      const body = { ids: idsOf(to) };
      if ("group" in to.dataset) body.group = to.dataset.group;
      await post(to.dataset.url, body);
      if (moved) await post(d.from.dataset.url, { ids: idsOf(d.from) });
      [to, d.from].forEach((l) => {
        const c = l.closest(".group")?.querySelector("[data-count]");
        if (c) c.textContent = idsOf(l).length;
      });
      toast(moved ? "Перенесено в другой раздел" : "Порядок сохранён");
    } catch (err) {
      fail(err);
    }
  }
  document.addEventListener("pointerup", finish);
  document.addEventListener("pointercancel", finish);
  // клик после перетаскивания не должен открывать карточку
  document.addEventListener("click", (e) => {
    if (justDragged && e.target.closest("[data-sortable]")) { e.preventDefault(); e.stopPropagation(); }
  }, true);

  // ------------------------------------------------------------ загрузка файлов перетаскиванием
  const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  // файл, брошенный мимо зоны, не должен открываться вместо кабинета
  ["dragover", "drop"].forEach((t) => window.addEventListener(t, (e) => { if (hasFiles(e)) e.preventDefault(); }));

  function upload(url, file, onProgress) {
    return new Promise((resolve, reject) => {
      const fd = new FormData();
      fd.append("file", file);
      const xhr = new XMLHttpRequest();
      xhr.open("POST", url);
      xhr.setRequestHeader("X-CSRFToken", csrf());
      xhr.upload.onprogress = (ev) => ev.lengthComputable && onProgress?.(ev.loaded / ev.total);
      xhr.onload = () => {
        let json = {};
        try { json = JSON.parse(xhr.responseText); } catch (_) { /* пусто */ }
        if (xhr.status === 413) return reject(new Error("Файл слишком большой."));
        if (xhr.status >= 400 || !json.ok) return reject(new Error(json.error || `Не удалось загрузить «${file.name}».`));
        resolve(json);
      };
      xhr.onerror = () => reject(new Error("Нет связи с сервером."));
      xhr.send(fd);
    });
  }

  function progressBar(el) {
    const p = document.createElement("div");
    p.className = "progress";
    p.innerHTML = "<i></i>";
    el.append(p);
    el.classList.add("is-uploading");
    return {
      set: (k) => { p.firstChild.style.width = `${Math.round(k * 100)}%`; },
      done: () => { p.remove(); el.classList.remove("is-uploading"); },
    };
  }

  async function handleFiles(zone, files) {
    files = [...files];
    if (!files.length) return;
    if (!("multiple" in zone.dataset)) files = files.slice(0, 1);
    let ok = 0;
    for (const f of files) {
      const bar = progressBar(zone);
      try {
        const res = await upload(zone.dataset.drop, f, bar.set);
        ok += 1;
        if ("dropImg" in zone.dataset) setImage(zone, res.url);
        if ("dropGallery" in zone.dataset) addPhoto(res);
        if ("dropDoc" in zone.dataset) addDoc(res);
      } catch (err) {
        fail(err);
      } finally {
        bar.done();
      }
    }
    if (ok) toast(ok > 1 ? `Загружено файлов: ${ok}` : "Загружено");
  }

  function setImage(zone, url) {
    const img = $("img", zone);
    if (!img) return;
    img.src = url;
    img.hidden = false;
    $$("span", img.parentElement).forEach((s) => { if (!s.classList.contains("handle")) s.remove(); });
    zone.classList.remove("no-portrait");
  }

  function addPhoto(res) {
    const tpl = $("#photo-tpl"), gallery = $(".gallery");
    if (!tpl || !gallery) return;
    const node = tpl.content.firstElementChild.cloneNode(true);
    node.dataset.id = res.id;
    $("img", node).src = res.url;
    $("[data-caption]", node).dataset.caption = `/studio/api/photo/${res.id}/caption/`;
    $("[data-main]", node).dataset.main = `/studio/api/photo/${res.id}/main/`;
    $("[data-delete]", node).dataset.delete = `/studio/api/delete/photo/${res.id}/`;
    gallery.append(node);
  }

  function addDoc(res) {
    const box = $("[data-new-docs]");
    if (!box) return;
    const row = document.createElement("div");
    row.className = "doc card is-hidden";
    row.innerHTML = `<span class="doc__ext">новый</span><a class="doc__title"></a>
      <a class="muted" target="_blank" rel="noopener">открыть</a>
      <label class="switch"><input type="checkbox" data-field="is_published"><span></span>На сайте</label>
      <button type="button" class="icon-btn" data-confirm="Удалить документ?" title="Удалить">🗑</button>`;
    const [title, open] = $$("a", row);
    title.textContent = res.title;
    title.href = `/studio/documents/${res.id}/`;
    open.href = res.url;
    $("input", row).dataset.toggle = `/studio/api/toggle/document/${res.id}/`;
    $("button", row).dataset.delete = `/studio/api/delete/document/${res.id}/`;
    box.prepend(row);
  }

  function bindDrop(zone) {
    let depth = 0;
    zone.addEventListener("dragenter", (e) => { if (hasFiles(e)) { depth += 1; zone.classList.add("is-over"); } });
    zone.addEventListener("dragleave", () => { depth = Math.max(0, depth - 1); if (!depth) zone.classList.remove("is-over"); });
    zone.addEventListener("dragover", (e) => { if (hasFiles(e)) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; } });
    zone.addEventListener("drop", (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      depth = 0;
      zone.classList.remove("is-over");
      handleFiles(zone, e.dataTransfer.files);
    });
    // большие зоны («Перетащите сюда…») открывают выбор файла по щелчку
    if (zone.classList.contains("dropzone")) {
      const input = document.createElement("input");
      input.type = "file";
      input.hidden = true;
      input.multiple = "multiple" in zone.dataset;
      input.accept = "dropDoc" in zone.dataset ? ".pdf,.doc,.docx,.odt,.rtf,.xls,.xlsx,.ppt,.pptx,.jpg,.jpeg,.png" : "image/*";
      zone.append(input);
      zone.tabIndex = 0;
      zone.setAttribute("role", "button");
      zone.addEventListener("click", (e) => { if (e.target !== input) input.click(); });
      zone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
      input.addEventListener("change", () => { handleFiles(zone, input.files); input.value = ""; });
    }
  }
  $$("[data-drop]").forEach(bindDrop);

  // поле «Фото» в форме: перетаскивание + предпросмотр
  $$("[data-file-drop]").forEach((zone) => {
    const input = $("input[type=file]", zone), img = $(".dropzone__preview", zone), text = $(".dropzone__text", zone);
    if (!input) return;
    const show = () => {
      const f = input.files[0];
      if (!f) return;
      if (f.type.startsWith("image/") && img) { img.src = URL.createObjectURL(f); img.hidden = false; }
      if (text) text.textContent = `Выбран файл: ${f.name}. Нажмите «Сохранить».`;
    };
    input.addEventListener("change", show);
    zone.addEventListener("dragover", (e) => { if (hasFiles(e)) { e.preventDefault(); zone.classList.add("is-over"); } });
    zone.addEventListener("dragleave", () => zone.classList.remove("is-over"));
    zone.addEventListener("drop", (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      zone.classList.remove("is-over");
      const dt = new DataTransfer();
      dt.items.add(e.dataTransfer.files[0]);
      input.files = dt.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    });
  });

  // ------------------------------------------------------------ щелчки: переключатели, удаление, главное фото
  document.addEventListener("change", async (e) => {
    const t = e.target;
    if (t.matches("input[data-toggle]")) {
      const want = t.checked;
      t.disabled = true;
      try {
        const res = await post(t.dataset.toggle, { field: t.dataset.field });
        t.checked = res.value;
        if (t.dataset.field === "is_published") {
          t.closest(".tile, .person, .hall, .doc")?.classList.toggle("is-hidden", !res.value);
          toast(res.value ? "Показано на сайте" : "Скрыто с сайта");
        } else {
          toast(res.value ? "Будет на главной странице" : "Убрано с главной");
        }
      } catch (err) {
        t.checked = !want;
        fail(err);
      } finally {
        t.disabled = false;
      }
    }
    if (t.matches("select[data-status]")) {
      try {
        await post(t.dataset.status, { status: t.value });
        toast(`Статус: ${t.selectedOptions[0].textContent}`);
      } catch (err) { fail(err); }
    }
  });

  document.addEventListener("click", async (e) => {
    const del = e.target.closest("[data-delete]");
    if (del) {
      e.preventDefault();
      if (del.dataset.confirm && !confirm(del.dataset.confirm)) return;
      const box = del.closest("[data-id], .doc, .photo, article") || null;
      if (!del.dataset.delete) { box?.remove(); return; }
      try {
        await post(del.dataset.delete);
        if (del.dataset.then) {
          dirty = false;
          location.href = del.dataset.then;
          return;
        }
        if (box) {
          box.style.transition = "opacity .2s, transform .2s";
          box.style.opacity = "0";
          box.style.transform = "scale(.97)";
          setTimeout(() => box.remove(), 200);
        }
        toast("Удалено");
      } catch (err) { fail(err); }
      return;
    }
    const main = e.target.closest("[data-main]");
    if (main && main.dataset.main) {
      try {
        const res = await post(main.dataset.main);
        const prev = $("[data-file-drop] .dropzone__preview");
        if (prev) { prev.src = res.url; prev.hidden = false; }
        toast("Это фото теперь главное");
      } catch (err) { fail(err); }
    }
  });

  // подписи к фото: щёлкнули, написали, ушли — сохранилось
  document.addEventListener("focusin", (e) => {
    const c = e.target.closest?.("[data-caption]");
    if (c) c.dataset.was = c.textContent;
  });
  document.addEventListener("focusout", async (e) => {
    const c = e.target.closest?.("[data-caption]");
    if (!c || !c.dataset.caption || c.textContent === c.dataset.was) return;
    try {
      await post(c.dataset.caption, { caption: c.textContent.trim() });
      toast("Подпись сохранена");
    } catch (err) { fail(err); }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.matches?.("[data-caption]")) { e.preventDefault(); e.target.blur(); }
  });

  // ------------------------------------------------------------ летопись: правка в списке
  const tl = $(".tl[data-save]");
  if (tl) {
    const timers = new WeakMap();
    const deleteUrl = (id) => tl.dataset.url.replace("reorder/timeline/", `delete/timeline/${id}/`);
    const state = (row, text, cls = "") => {
      const s = $(".tl__state", row);
      s.textContent = text;
      s.className = `tl__state ${cls}`;
    };
    async function save(row) {
      clearTimeout(timers.get(row));
      const data = {
        id: row.dataset.id || null,
        year: $(".tl__year", row).value.trim(),
        title: $(".tl__title", row).value.trim(),
        text: $(".tl__desc", row).value.trim(),
      };
      const sig = JSON.stringify(data);
      if (row.dataset.saved === sig) return;
      if (!data.year || !data.title) { state(row, "нужны год и событие", "is-err"); return; }
      if (row.dataset.busy) { row.dataset.again = "1"; return; }
      row.dataset.busy = "1";
      state(row, "сохраняю…");
      try {
        const res = await post(tl.dataset.save, data);
        row.dataset.id = res.id;
        row.dataset.saved = sig;
        const del = $("[data-delete]", row);
        if (del) del.dataset.delete = deleteUrl(res.id);
        state(row, "✓ сохранено", "is-ok");
      } catch (err) {
        state(row, "не сохранилось", "is-err");
        fail(err);
      } finally {
        delete row.dataset.busy;
        if (row.dataset.again) { delete row.dataset.again; save(row); }
      }
    }
    $$(".tl__row", tl).forEach((row) => {
      row.dataset.saved = JSON.stringify({ id: row.dataset.id, year: $(".tl__year", row).value.trim(),
        title: $(".tl__title", row).value.trim(), text: $(".tl__desc", row).value.trim() });
    });
    tl.addEventListener("input", (e) => {
      const row = e.target.closest(".tl__row");
      if (!row) return;
      state(row, "");
      clearTimeout(timers.get(row));
      timers.set(row, setTimeout(() => save(row), 900));
    });
    tl.addEventListener("focusout", (e) => {
      const row = e.target.closest(".tl__row");
      if (row && !row.contains(e.relatedTarget)) save(row);
    });
    $("[data-tl-add]")?.addEventListener("click", () => {
      const row = $("#tl-tpl").content.firstElementChild.cloneNode(true);
      tl.append(row);
      row.scrollIntoView({ behavior: "smooth", block: "center" });
      $(".tl__year", row).focus();
    });
  }

  // ------------------------------------------------------------ фильтры списков
  const chips = $("[data-chips]");
  let chipMode = new URLSearchParams(location.search).get("filter") || "all";
  function applyFilter() {
    const input = $("input[data-filter]");
    if (!input) return;
    const q = input.value.trim().toLowerCase();
    $$(input.dataset.filter).forEach((el) => {
      const text = (el.dataset.name || el.textContent).toLowerCase();
      let show = !q || text.includes(q);
      if (chipMode === "hidden") show = show && el.classList.contains("is-hidden");
      if (chipMode === "noportrait") show = show && el.classList.contains("no-portrait");
      el.hidden = !show;
    });
  }
  $("input[data-filter]")?.addEventListener("input", applyFilter);
  if (chips) {
    const set = (mode) => {
      chipMode = mode;
      $$("[data-show]", chips).forEach((c) => c.classList.toggle("is-on", c.dataset.show === mode));
      applyFilter();
    };
    chips.addEventListener("click", (e) => { const c = e.target.closest("[data-show]"); if (c) set(c.dataset.show); });
    if (chipMode !== "all") set(chipMode);
  }

  // ------------------------------------------------------------ поиск в шапке
  const search = $("[data-search]");
  if (search) {
    const input = $("input", search), out = $(".search__results", search);
    let timer, active = -1, seq = 0;
    const links = () => $$("a", out);
    const mark = (i) => { active = i; links().forEach((a, k) => a.classList.toggle("is-active", k === i)); };
    input.addEventListener("input", () => {
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 2) { out.hidden = true; return; }
      timer = setTimeout(async () => {
        const my = ++seq;
        try {
          const r = await fetch(`/studio/search/?q=${encodeURIComponent(q)}`, { credentials: "same-origin" });
          const { results } = await r.json();
          if (my !== seq) return;
          out.replaceChildren();
          if (!results.length) {
            const p = document.createElement("p");
            p.className = "muted";
            p.style.margin = "8px";
            p.textContent = "Ничего не нашлось";
            out.append(p);
          }
          results.forEach((x) => {
            const a = document.createElement("a");
            a.href = x.url;
            const pic = document.createElement(x.img ? "img" : "span");
            pic.className = x.img ? "" : "ph";
            if (x.img) { pic.src = x.img; pic.alt = ""; }
            const title = document.createElement("span");
            title.textContent = x.title;
            const type = document.createElement("small");
            type.textContent = x.type;
            a.append(pic, title, type);
            out.append(a);
          });
          active = -1;
          out.hidden = false;
        } catch (_) { /* поиск не критичен */ }
      }, 200);
    });
    input.addEventListener("keydown", (e) => {
      const n = links().length;
      if (e.key === "ArrowDown" && n) { e.preventDefault(); mark((active + 1) % n); }
      else if (e.key === "ArrowUp" && n) { e.preventDefault(); mark((active - 1 + n) % n); }
      else if (e.key === "Enter" && n) { e.preventDefault(); location.href = links()[Math.max(active, 0)].href; }
      else if (e.key === "Escape") { out.hidden = true; input.blur(); }
    });
    document.addEventListener("click", (e) => { if (!search.contains(e.target)) out.hidden = true; });
    input.addEventListener("focus", () => { if (out.childElementCount && input.value.trim().length >= 2) out.hidden = false; });
    // «/» — быстро перейти к поиску
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && !e.target.closest("input, textarea, [contenteditable]")) { e.preventDefault(); input.focus(); }
    });
  }

  // ------------------------------------------------------------ не потерять несохранённое
  let dirty = false;
  $$("form[data-dirty-guard]").forEach((form) => {
    const bar = $(".savebar", form);
    const mark = () => { dirty = true; bar?.classList.add("is-dirty"); };
    form.addEventListener("input", mark);
    form.addEventListener("change", mark);
    form.addEventListener("submit", () => { dirty = false; });
  });
  window.addEventListener("beforeunload", (e) => {
    if (dirty) { e.preventDefault(); e.returnValue = ""; }
  });
  // Ctrl+S / Cmd+S сохраняет форму
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      const form = $("form[data-dirty-guard]");
      if (!form) return;
      e.preventDefault();
      const stay = $('button[name="stay"]', form);
      if (stay) form.requestSubmit(stay); else form.requestSubmit();
    }
  });
})();
