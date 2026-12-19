(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => Number(n).toLocaleString("fa-IR");

  let activeTag = "";
  let allMcps = [];

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    let data = null;
    try { data = await res.json(); } catch (_) { /* ignore */ }
    if (!res.ok) {
      const detail = data && (data.detail || data.message);
      throw new Error(typeof detail === "string" ? detail : "خطا در ارتباط با سرور");
    }
    return data;
  }

  // ---- config
  async function loadConfig() {
    try {
      const cfg = await api("/api/config");
      document.querySelectorAll("#tg-link, #tg-link-top").forEach((a) => { a.href = cfg.telegram; });
    } catch (_) { /* keep defaults */ }
  }

  // ---- products
  async function loadProducts() {
    const grid = $("#products-grid");
    const data = await api("/api/products");
    $("#stat-products").textContent = fmt(data.products.length);
    grid.innerHTML = data.products.map((p) => `
      <article class="card product">
        <div class="product-top">
          <span class="product-model">${esc(p.model)}</span>
          ${p.badge ? `<span class="badge">${esc(p.badge)}</span>` : ""}
        </div>
        <h3>${esc(p.title)}</h3>
        <p>${esc(p.description)}</p>
        <div class="product-foot">
          <div>
            <div class="price">${fmt(p.price_toman)} <small>تومان</small></div>
            <div class="stock ${p.stock <= 3 ? "low" : ""}">موجودی: ${fmt(p.stock)}</div>
          </div>
          <button class="btn btn-primary btn-sm" data-order="${esc(p.slug)}" data-title="${esc(p.title)}" ${p.stock <= 0 ? "disabled" : ""}>سفارش</button>
        </div>
      </article>`).join("");
  }

  // ---- order modal
  const modal = $("#order-modal");
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-order]");
    if (!btn || btn.disabled) return;
    $("#order-slug").value = btn.dataset.order;
    $("#order-title").textContent = "سفارش: " + btn.dataset.title;
    $("#order-msg").textContent = "";
    $("#order-msg").classList.remove("err");
    modal.showModal();
  });
  $("#order-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const msg = $("#order-msg");
    msg.classList.remove("err");
    msg.textContent = "در حال ارسال…";
    try {
      const out = await api("/api/orders", {
        method: "POST",
        body: JSON.stringify({ product_slug: fd.get("product_slug"), contact: fd.get("contact"), note: fd.get("note") || "" }),
      });
      msg.textContent = out.message || "سفارش ثبت شد.";
      e.target.reset();
      setTimeout(() => modal.close(), 1400);
    } catch (err) {
      msg.classList.add("err");
      msg.textContent = err.message;
    }
  });

  // ---- mcp directory
  function renderTags(tags) {
    const box = $("#tag-chips");
    const items = [{ tag: "", label: "همه" }, ...tags.map((t) => ({ tag: t.tag, label: `${t.tag} (${t.count})` }))];
    box.innerHTML = items.map((t) => `<button class="chip ${t.tag === activeTag ? "is-active" : ""}" data-tag="${esc(t.tag)}">${esc(t.label)}</button>`).join("");
  }

  function renderMcps(items) {
    const grid = $("#mcps-grid");
    const empty = $("#mcps-empty");
    empty.hidden = items.length > 0;
    grid.innerHTML = items.map((m) => `
      <article class="card mcp">
        <div class="mcp-head">
          <h3>${esc(m.name)}</h3>
          ${m.author ? `<span class="mcp-author">@${esc(m.author)}</span>` : ""}
        </div>
        <p>${esc(m.description)}</p>
        <div class="tags">
          ${(m.tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join("")}
          ${(m.tools || []).slice(0, 4).map((t) => `<span class="tag tool">${esc(t)}</span>`).join("")}
        </div>
        ${m.install_cmd ? `<div class="mcp-install">${esc(m.install_cmd)}</div>` : ""}
        <div class="mcp-links">
          <a href="${esc(m.repo_url)}" target="_blank" rel="noopener">ریپو</a>
          ${m.homepage_url ? `<a href="${esc(m.homepage_url)}" target="_blank" rel="noopener">سایت</a>` : ""}
          <a href="/api/mcps/${esc(m.slug)}" target="_blank" rel="noopener">JSON</a>
        </div>
      </article>`).join("");
  }

  async function loadMcps() {
    const data = await api("/api/mcps?limit=200");
    allMcps = data.items;
    $("#stat-mcps").textContent = fmt(allMcps.length);
    const counts = {};
    allMcps.forEach((m) => (m.tags || []).forEach((t) => { counts[t] = (counts[t] || 0) + 1; }));
    const tags = Object.entries(counts).map(([tag, count]) => ({ tag, count })).sort((a, b) => b.count - a.count || a.tag.localeCompare(b.tag));
    renderTags(tags);
    renderMcps(allMcps);
  }

  function filterMcps() {
    const q = $("#mcp-search").value.trim().toLowerCase();
    const items = allMcps.filter((m) => {
      const hay = [m.name, m.slug, m.description, ...(m.tags || []), ...(m.tools || [])].join(" ").toLowerCase();
      const okQ = !q || hay.includes(q);
      const okTag = !activeTag || (m.tags || []).some((t) => t.toLowerCase() === activeTag);
      return okQ && okTag;
    });
    renderMcps(items);
  }

  let searchTimer = null;
  $("#mcp-search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(filterMcps, 120);
  });
  $("#tag-chips").addEventListener("click", (e) => {
    const chip = e.target.closest("[data-tag]");
    if (!chip) return;
    activeTag = chip.dataset.tag;
    document.querySelectorAll("#tag-chips .chip").forEach((c) => c.classList.toggle("is-active", c.dataset.tag === activeTag));
    filterMcps();
  });

  // ---- submit mcp
  const slugify = (s) => s.toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
  const submitForm = $("#submit-form");
  submitForm.querySelector("[name=name]").addEventListener("blur", (e) => {
    const slug = submitForm.querySelector("[name=slug]");
    if (!slug.value && /[a-zA-Z]/.test(e.target.value)) slug.value = slugify(e.target.value);
  });
  submitForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(submitForm);
    const msg = $("#submit-msg");
    msg.classList.remove("err");
    msg.textContent = "در حال ارسال…";
    const body = {
      name: fd.get("name"),
      slug: fd.get("slug"),
      description: fd.get("description"),
      repo_url: fd.get("repo_url"),
      author: fd.get("author") || "",
      auth: fd.get("auth") || "none",
      tags: String(fd.get("tags") || "").split(",").map((s) => s.trim()).filter(Boolean),
      tools: String(fd.get("tools") || "").split(",").map((s) => s.trim()).filter(Boolean),
      install_cmd: fd.get("install_cmd") || "",
    };
    try {
      const out = await api("/api/mcps/submit", { method: "POST", body: JSON.stringify(body) });
      msg.textContent = `ثبت شد و در صف بررسی است (نامک: ${out.slug}).`;
      submitForm.reset();
    } catch (err) {
      msg.classList.add("err");
      msg.textContent = err.message;
    }
  });

  loadConfig();
  loadProducts().catch((err) => { $("#products-grid").innerHTML = `<p class="empty">${esc(err.message)}</p>`; });
  loadMcps().catch((err) => { $("#mcps-empty").hidden = false; $("#mcps-empty").textContent = err.message; });
})();
