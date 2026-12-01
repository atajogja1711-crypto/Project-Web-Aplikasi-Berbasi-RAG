/* UNY Smart Assistant (USA-RAG) — logika frontend chat */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);

  const ICON = {
    check: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7"/></svg>',
    file: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5"/></svg>',
    chev: '<svg class="chev" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>',
    book: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 5c3-1.5 6-1.5 9 .5 3-2 6-2 9-.5v14c-3-1.5-6-1.5-9 .5-3-2-6-2-9-.5z"/><path d="M12 5.5V19.5"/></svg>',
    globe: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></svg>',
    pin: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s7-6.2 7-11.5a7 7 0 10-14 0C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
    avatar: '<svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true"><path d="M8 17c4.5-2.4 9-2.2 16 1.5 7-3.7 11.5-3.9 16-1.5v16c-4.5-2.4-9-2.2-16 1.5-7-3.7-11.5-3.9-16-1.5z" fill="none" stroke="#F5A623" stroke-width="3" stroke-linejoin="round"/><path d="M24 18.5v16" stroke="#F5A623" stroke-width="3"/></svg>',
  };
  const LINK_ICONS = [ICON.book, ICON.pin, ICON.globe];

  const state = {
    category: "Semua Dokumen",
    busy: false,
    history: [],          // [{role, content}] dikirim sebagai konteks percakapan
    answers: new Map(),   // id -> {question, data}
    seq: 0,
    activeId: null,
  };

  const el = {
    scroll: $("#chat-scroll"),
    messages: $("#messages"),
    welcome: $("#welcome"),
    form: $("#composer"),
    input: $("#msg-input"),
    send: $("#send-btn"),
    cats: $("#category-list"),
    links: $("#quick-links"),
    pills: $("#pills"),
    panelBody: $("#panel-body"),
    panelSub: $("#panel-sub"),
    scope: $("#scope-label"),
    status: $("#index-status"),
    statusText: $("#index-status-text"),
    backdrop: $("#backdrop"),
  };

  /* ---------- util ---------- */
  const escapeHtml = (s) =>
    String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function renderMarkdown(text) {
    if (window.marked && window.DOMPurify) {
      return DOMPurify.sanitize(marked.parse(text, { gfm: true, breaks: true }));
    }
    return "<p>" + escapeHtml(text).replace(/\n/g, "<br>") + "</p>";
  }

  // Ubah [n] di teks jawaban menjadi tombol yang membuka potongan dokumen di panel kanan.
  function linkCitations(root, id, max) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach((node) => {
      if (node.parentElement.closest("code, pre, a") || !/\[\d+\]/.test(node.nodeValue)) return;
      const frag = document.createDocumentFragment();
      node.nodeValue.split(/(\[\d+\])/).forEach((part) => {
        const m = part.match(/^\[(\d+)\]$/);
        if (m && +m[1] >= 1 && +m[1] <= max) {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "cite";
          b.textContent = m[1];
          b.dataset.n = m[1];
          b.dataset.id = id;
          b.title = "Lihat sumber " + m[1];
          b.setAttribute("aria-label", "Lihat sumber " + m[1]);
          frag.appendChild(b);
        } else if (part) {
          frag.appendChild(document.createTextNode(part));
        }
      });
      node.parentNode.replaceChild(frag, node);
    });
    root.querySelectorAll("a[href]").forEach((a) => { a.target = "_blank"; a.rel = "noopener noreferrer"; });
  }

  const scrollToBottom = () => { el.scroll.scrollTop = el.scroll.scrollHeight; };
  const relClass = (v) => (v >= 65 ? "" : v >= 50 ? "mid" : "low");
  const pageText = (s) => (s.page ? `, hlm. ${s.page}` : "");

  /* ---------- sidebar & konfigurasi ---------- */
  function setCategory(cat) {
    state.category = cat;
    el.scope.textContent = cat;
    el.cats.querySelectorAll(".cat-btn").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === cat)));
    closeDrawers();
  }

  async function loadConfig() {
    let cfg = {
      categories: ["Semua Dokumen", "Peraturan Akademik", "Beasiswa & UKT", "Panduan Skripsi/Tugas Akhir", "Informasi Kemahasiswaan & Ormawa"],
      quick_links: [],
      quick_actions: ["Cara pengajuan dispensasi UKT", "Syarat pendaftaran Yudisium", "Batas maksimal SKS per semester", "Prosedur Cuti Akademik"],
    };
    try {
      const r = await fetch("/api/config");
      if (r.ok) cfg = await r.json();
    } catch (_) { /* pakai nilai bawaan */ }

    el.cats.innerHTML = "";
    cfg.categories.forEach((cat) => {
      const li = document.createElement("li");
      const b = document.createElement("button");
      b.type = "button";
      b.className = "cat-btn";
      b.dataset.cat = cat;
      b.textContent = cat;
      b.addEventListener("click", () => setCategory(cat));
      li.appendChild(b);
      el.cats.appendChild(li);
    });
    setCategory(state.category);

    el.links.innerHTML = "";
    cfg.quick_links.forEach((l, i) => {
      const li = document.createElement("li");
      li.innerHTML =
        `<a href="${escapeHtml(l.url)}" target="_blank" rel="noopener noreferrer">` +
        `<span class="link-ico">${LINK_ICONS[i % LINK_ICONS.length]}</span>` +
        `<span>${escapeHtml(l.label)}<small>${escapeHtml(l.desc || "")}</small></span></a>`;
      el.links.appendChild(li);
    });

    el.pills.innerHTML = "";
    cfg.quick_actions.forEach((q) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "pill";
      b.textContent = q;
      b.addEventListener("click", () => ask(q));
      el.pills.appendChild(b);
    });
  }

  async function loadHealth() {
    try {
      const r = await fetch("/api/health");
      const h = await r.json();
      if (h.index_ready) {
        el.statusText.textContent = `${h.documents} dokumen · ${h.chunks} potongan teks`;
        el.status.classList.remove("warn");
      } else {
        el.statusText.textContent = "Belum ada dokumen terindeks";
        el.status.classList.add("warn");
      }
    } catch (_) {
      el.statusText.textContent = "Server tidak terhubung";
      el.status.classList.add("warn");
    }
  }

  /* ---------- panel kanan ---------- */
  function renderPanel(id, focusN) {
    state.activeId = id;
    const a = state.answers.get(id);
    el.panelBody.innerHTML = "";

    if (!a || !a.data.sources.length) {
      el.panelSub.textContent = "Belum ada dokumen yang dijadikan dasar jawaban";
      el.panelBody.innerHTML =
        `<div class="panel-empty">${ICON.file.replace('width="16" height="16"', 'width="34" height="34"')}` +
        "Tidak ada potongan dokumen yang cukup relevan untuk pertanyaan ini.</div>";
      return;
    }

    el.panelSub.textContent = "Untuk: " + a.question;
    a.data.sources.forEach((s) => {
      const d = document.createElement("details");
      d.className = "ref";
      d.dataset.n = s.n;

      const sum = document.createElement("summary");
      sum.innerHTML =
        `<span class="ref-n">${s.n}</span>` +
        `<span class="ref-title">${escapeHtml(s.filename)}<small>${escapeHtml(s.unit)}${escapeHtml(pageText(s))} · relevansi ${s.relevance}%</small></span>` +
        ICON.chev;
      d.appendChild(sum);

      const body = document.createElement("div");
      body.className = "ref-body";
      const tags = document.createElement("div");
      tags.className = "ref-tags";
      tags.innerHTML =
        `<span class="tag">${escapeHtml(s.category)}</span>` +
        (s.cited ? '<span class="tag gold">Dirujuk di jawaban</span>' : '<span class="tag">Konteks tambahan</span>');
      body.appendChild(tags);

      const p = document.createElement("p");
      p.className = "ref-text";
      const idx = s.excerpt ? s.text.indexOf(s.excerpt) : -1;
      if (idx >= 0) {
        p.append(document.createTextNode(s.text.slice(0, idx)));
        const mark = document.createElement("mark");
        mark.textContent = s.excerpt;
        p.append(mark, document.createTextNode(s.text.slice(idx + s.excerpt.length)));
      } else {
        p.textContent = s.text;
      }
      body.appendChild(p);
      d.appendChild(body);
      if (s.cited && !focusN && s.n === Math.min(...a.data.sources.filter((x) => x.cited).map((x) => x.n))) d.open = true;
      el.panelBody.appendChild(d);
    });

    if (focusN) openRef(focusN);
  }

  function openRef(n) {
    const d = el.panelBody.querySelector(`.ref[data-n="${n}"]`);
    if (!d) return;
    d.open = true;
    document.body.classList.add("show-panel");
    d.scrollIntoView({ block: "nearest", behavior: "smooth" });
    d.classList.remove("flash");
    void d.offsetWidth;
    d.classList.add("flash");
  }

  function showSource(id, n) {
    if (state.activeId !== id) renderPanel(id, n);
    else openRef(n);
    document.body.classList.add("show-panel");
  }

  /* ---------- pesan ---------- */
  function addUser(text) {
    const div = document.createElement("div");
    div.className = "msg user";
    const b = document.createElement("div");
    b.className = "bubble";
    b.textContent = text;
    div.appendChild(b);
    el.messages.appendChild(div);
    scrollToBottom();
  }

  function addTyping() {
    const div = document.createElement("div");
    div.className = "msg bot";
    div.id = "typing";
    div.innerHTML =
      `<div class="avatar">${ICON.avatar}</div>` +
      '<div class="bot-col"><div class="bubble"><span class="typing"><i></i><i></i><i></i><span>Mencari di dokumen resmi UNY…</span></span></div></div>';
    el.messages.appendChild(div);
    scrollToBottom();
  }
  const removeTyping = () => { const t = $("#typing"); if (t) t.remove(); };

  function sourceCard(s, id) {
    const card = document.createElement("article");
    card.className = "src-card";
    card.innerHTML =
      '<div class="src-top">' +
      `<span class="badge-ok">${ICON.check}Terverifikasi Dokumen Resmi UNY</span>` +
      `<span class="rel ${relClass(s.relevance)}" title="Kemiripan semantik dengan pertanyaan">Relevansi ${s.relevance}%` +
      `<span class="rel-bar"><i style="width:${Math.max(4, Math.min(100, s.relevance))}%"></i></span></span></div>` +
      `<div class="src-file">${ICON.file}<span>${escapeHtml(s.filename)}<small>${escapeHtml(s.unit)} · ${escapeHtml(s.category)}${escapeHtml(pageText(s))}</small></span></div>` +
      `<blockquote class="src-quote">“${escapeHtml(s.excerpt)}${s.excerpt_more ? "…" : ""}”</blockquote>` +
      `<button class="src-open" type="button" data-id="${id}" data-n="${s.n}">Baca bagian asli di panel</button>`;
    return card;
  }

  function addBot(data, question) {
    const id = "a" + ++state.seq;
    state.answers.set(id, { question, data });

    const msg = document.createElement("div");
    msg.className = "msg bot";
    msg.innerHTML = `<div class="avatar">${ICON.avatar}</div><div class="bot-col"></div>`;
    const col = $(".bot-col", msg);

    const bubble = document.createElement("div");
    bubble.className = "bubble md";
    bubble.innerHTML = renderMarkdown(data.answer);
    linkCitations(bubble, id, data.sources.length);
    col.appendChild(bubble);

    const cited = data.sources.filter((s) => s.cited);
    if (data.verified && cited.length) {
      const list = document.createElement("div");
      list.className = "src-list";
      cited.forEach((s) => list.appendChild(sourceCard(s, id)));
      col.appendChild(list);
    } else if (data.grounded) {
      const note = document.createElement("div");
      note.className = "unverified";
      note.innerHTML =
        "Jawaban ini tidak merujuk dokumen secara pasti, jadi belum bisa diverifikasi. " +
        `<button type="button" class="src-open-all" data-id="${id}">Lihat dokumen terkait</button>`;
      col.appendChild(note);
    }

    const meta = document.createElement("div");
    meta.className = "meta-line";
    meta.textContent = `${(data.latency_ms / 1000).toFixed(1)} dtk` + (data.llm_ok ? "" : " · mode kutipan (model bahasa offline)");
    col.appendChild(meta);

    el.messages.appendChild(msg);
    renderPanel(id);
    scrollToBottom();
  }

  function addError(text) {
    const div = document.createElement("div");
    div.className = "msg bot";
    div.innerHTML = `<div class="avatar">${ICON.avatar}</div><div class="bot-col"><div class="bubble error"></div></div>`;
    $(".bubble", div).textContent = text;
    el.messages.appendChild(div);
    scrollToBottom();
  }

  /* ---------- kirim pertanyaan ---------- */
  async function ask(raw) {
    const text = (raw || "").trim();
    if (!text || state.busy) return;
    setBusy(true);
    el.welcome.hidden = true;
    addUser(text);
    el.input.value = "";
    autoGrow();
    addTyping();

    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 200000);
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, category: state.category, history: state.history.slice(-6) }),
        signal: ctrl.signal,
      });
      const data = await res.json().catch(() => ({}));
      removeTyping();
      if (!res.ok) {
        addError(data.error || `Server mengembalikan kesalahan (${res.status}).`);
      } else {
        addBot(data, text);
        state.history.push({ role: "user", content: text }, { role: "assistant", content: data.answer });
      }
    } catch (err) {
      removeTyping();
      addError(err.name === "AbortError"
        ? "Permintaan terlalu lama. Coba lagi, atau persingkat pertanyaan."
        : "Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi.");
    } finally {
      clearTimeout(timer);
      setBusy(false);
      el.input.focus();
    }
  }

  function setBusy(b) {
    state.busy = b;
    el.input.disabled = b;
    el.send.disabled = b || !el.input.value.trim();
  }

  function autoGrow() {
    el.input.style.height = "auto";
    el.input.style.height = Math.min(el.input.scrollHeight, 140) + "px";
    el.send.disabled = state.busy || !el.input.value.trim();
  }

  function closeDrawers() { document.body.classList.remove("show-sidebar", "show-panel"); }

  /* ---------- event ---------- */
  el.form.addEventListener("submit", (e) => { e.preventDefault(); ask(el.input.value); });
  el.input.addEventListener("input", autoGrow);
  el.input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask(el.input.value); }
  });

  el.messages.addEventListener("click", (e) => {
    const cite = e.target.closest(".cite");
    const open = e.target.closest(".src-open");
    const all = e.target.closest(".src-open-all");
    if (cite) showSource(cite.dataset.id, +cite.dataset.n);
    else if (open) showSource(open.dataset.id, +open.dataset.n);
    else if (all) { renderPanel(all.dataset.id); document.body.classList.add("show-panel"); }
  });

  $("#btn-menu").addEventListener("click", () => { document.body.classList.toggle("show-sidebar"); document.body.classList.remove("show-panel"); });
  $("#btn-panel").addEventListener("click", () => { document.body.classList.toggle("show-panel"); document.body.classList.remove("show-sidebar"); });
  el.backdrop.addEventListener("click", closeDrawers);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawers(); });

  renderPanel(null);
  loadConfig();
  loadHealth();
  setInterval(loadHealth, 60000);
})();
