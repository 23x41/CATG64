// CATG64 manual: menu, search, copy buttons, lightbox, the section list that
// follows the page, and the effects switch. No libraries, no network calls
// except search.json from the same folder.
(() => {
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const root = document.documentElement;

  // ---- effects (scanlines, glitch): off by request or when the OS asks for less motion
  const fx = localStorage.getItem("catg-man-fx");
  if (fx === "off" || (fx === null && matchMedia("(prefers-reduced-motion: reduce)").matches)) root.classList.add("nofx");
  const fxBtn = $("#fxBtn");
  const fxLabel = () => { if (fxBtn) fxBtn.textContent = root.classList.contains("nofx") ? "FX: off" : "FX: on"; };
  fxLabel();
  fxBtn?.addEventListener("click", () => {
    root.classList.toggle("nofx");
    localStorage.setItem("catg-man-fx", root.classList.contains("nofx") ? "off" : "on");
    fxLabel();
  });

  // ---- menu on small screens
  $("#menuBtn")?.addEventListener("click", e => { e.stopPropagation(); document.body.classList.toggle("menu"); });
  document.addEventListener("click", e => { if (document.body.classList.contains("menu") && !e.target.closest("nav.side")) document.body.classList.remove("menu"); });
  $$("nav.side a").forEach(a => a.addEventListener("click", () => document.body.classList.remove("menu")));

  // ---- copy buttons on terminal blocks
  $$(".term").forEach(t => {
    const b = t.querySelector(".copy"), pre = t.querySelector("pre");
    if (!b || !pre) return;
    b.addEventListener("click", async () => {
      // copy what a person would type: drop prompts and output lines marked .o
      const clone = pre.cloneNode(true);
      clone.querySelectorAll(".o").forEach(n => n.remove());
      clone.querySelectorAll(".p").forEach(n => n.remove());
      const text = clone.textContent.replace(/\n{2,}/g, "\n").replace(/^\n|\n$/g, "");
      try { await navigator.clipboard.writeText(text); }
      catch (e) { const r = document.createRange(); r.selectNodeContents(pre); getSelection().removeAllRanges(); getSelection().addRange(r); document.execCommand("copy"); }
      b.textContent = "COPIED"; b.classList.add("ok");
      setTimeout(() => { b.textContent = "COPY"; b.classList.remove("ok"); }, 1400);
    });
  });

  // ---- lightbox
  const lb = $("#lb"), lbImg = $("#lb img"), lbCap = $("#lb p");
  const close = () => { lb.classList.remove("on"); lbImg.removeAttribute("src"); };
  $$("figure.shot img").forEach(img => img.addEventListener("click", () => {
    lbImg.src = img.currentSrc || img.src; lbImg.alt = img.alt;
    lbCap.textContent = img.closest("figure").querySelector("figcaption")?.textContent || img.alt;
    lb.classList.add("on"); $("#lb button").focus();
  }));
  lb?.addEventListener("click", close);
  document.addEventListener("keydown", e => { if (e.key === "Escape" && lb?.classList.contains("on")) close(); });

  // ---- the section list follows the reader
  const links = $$("nav.side ul.toc a");
  if (links.length && "IntersectionObserver" in window) {
    const map = new Map(links.map(a => [decodeURIComponent(a.hash.slice(1)), a]));
    const heads = [...map.keys()].map(id => document.getElementById(id)).filter(Boolean);
    let on = null;
    const pick = () => {
      let cur = heads[0];
      for (const h of heads) if (h.getBoundingClientRect().top < 120) cur = h;
      const a = map.get(cur?.id);
      if (a !== on) { on?.classList.remove("on"); a?.classList.add("on"); on = a; }
    };
    addEventListener("scroll", pick, { passive: true }); pick();
  }

  // ---- search: search.json lists every section of every chapter
  const q = $("#q"), out = $("#results");
  if (!q || !out) return;
  let index = null, sel = -1;
  const load = async () => { if (index) return index; try { index = await (await fetch(q.dataset.index)).json(); } catch (e) { index = []; } return index; };
  const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const mark = (s, words) => { let h = esc(s); for (const w of words) if (w) h = h.replace(new RegExp(`(${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi"), "<mark>$1</mark>"); return h; };
  const snippet = (text, words) => {
    const low = text.toLowerCase(); let at = -1;
    for (const w of words) { const i = low.indexOf(w); if (i >= 0 && (at < 0 || i < at)) at = i; }
    const s = Math.max(0, at - 60);
    return (s > 0 ? "… " : "") + text.slice(s, s + 170) + (s + 170 < text.length ? " …" : "");
  };
  const search = async () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(w => w.length > 0);
    if (!words.length) { out.classList.remove("on"); return; }
    const idx = await load();
    const hits = [];
    for (const e of idx) {
      const t = e.t.toLowerCase(), h = e.h.toLowerCase(), c = e.c.toLowerCase();
      let score = 0, ok = true;
      for (const w of words) {
        const inH = h.includes(w), inT = t.includes(w);
        if (!inH && !inT) { ok = false; break; }
        score += (inH ? 10 : 0) + (h === w ? 20 : 0) + (inT ? Math.min(5, t.split(w).length - 1) : 0) + (c.includes(w) ? 2 : 0);
      }
      const phrase = words.join(" ");
      if (ok && words.length > 1) score += (h.includes(phrase) ? 25 : 0) + (t.includes(phrase) ? 12 : 0);
      if (ok) hits.push([score, e]);
    }
    hits.sort((a, b) => b[0] - a[0]);
    sel = -1;
    out.innerHTML = hits.length
      ? hits.slice(0, 30).map(([, e]) => `<a href="${esc(e.u)}"><b>${mark(e.h, words)}</b><small>${esc(e.c)} · ${mark(snippet(e.t, words), words)}</small></a>`).join("")
      : `<div class="none">no match for “${esc(q.value)}”</div>`;
    out.classList.add("on");
  };
  q.addEventListener("input", search);
  q.addEventListener("focus", () => { load(); if (q.value) search(); });
  q.addEventListener("keydown", e => {
    const as = [...out.querySelectorAll("a")];
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); if (!as.length) return;
      sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + as.length) % as.length;
      as.forEach((a, i) => a.classList.toggle("sel", i === sel)); as[sel].scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") { const a = as[sel >= 0 ? sel : 0]; if (a) location.href = a.href; }
    else if (e.key === "Escape") { out.classList.remove("on"); q.blur(); }
  });
  document.addEventListener("click", e => { if (!e.target.closest(".search")) out.classList.remove("on"); });
  document.addEventListener("keydown", e => {
    if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); q.select(); }
  });
})();
