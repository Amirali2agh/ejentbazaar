(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  let token = sessionStorage.getItem("ejent_admin") || "";
  let mcpStatus = "pending";
  let orders = [];
  let products = [];

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      ...opts,
      headers: { "Content-Type": "application/json", "X-Admin-Token": token, ...(opts.headers || {}) },
    });
    let data = null;
    try { data = await res.json(); } catch (_) { /* ignore */ }
    if (res.status === 401) {
      logout();
      throw new Error("توکن نامعتبر است");
    }
    if (!res.ok) {
      const d = data && (data.detail || data.message);
      throw new Error(typeof d === "string" ? d : "خطا در سرور");
    }
    return data;
  }

  function login() {
    $("#login-card").hidden = true;
    $("#dash").hidden = false;
    refreshAll();
  }
  function logout() {
    sessionStorage.removeItem("ejent_admin");
    token = "";
    $("#login-card").hidden = false;
    $("#dash").hidden = true;
  }

  $("#login-form").addEventListener("submit", (e) => {
    e.preventDefault();
    token = $("#admin-token").value.trim();
    sessionStorage.setItem("ejent_admin", token);
    login();
  });

  async function loadOverview() {
    const o = await api("/api/admin/overview");
    const cards = [
      ["در انتظار بررسی", o.mcps_pending],
      ["MCP تأییدشده", o.mcps_approved],
      ["MCP ردشده", o.mcps_rejected],
      ["سفارش در انتظار", o.orders_pending],
      ["محصولات", o.products],
    ];
    $("#admin-stats").innerHTML = cards.map(([label, val]) => `<div class="stat"><b>${esc(val)}</b><span>${label}</span></div>`).join("");
  }

  async function loadMcps() {
    const data = await api(`/api/admin/mcps?status=${encodeURIComponent(mcpStatus)}`);
    const box = $("#mcps-list");
    if (!data.items.length) { box.innerHTML = `<p class="empty">موردی نیست.</p>`; return; }
    box.innerHTML = data.items.map((m) => `
      <div class="row-item">
        <div class="row-item-head">
          <strong>${esc(m.name)} <code>${esc(m.slug)}</code></strong>
          <span class="status-pill status-${esc(m.status)}">${esc(m.status)}</span>
        </div>
        <p style="margin:0;color:var(--muted);font-size:.86rem">${esc(m.description)}</p>
        <div class="meta">
          <span>نویسنده: ${esc(m.author || "—")}</span>
          <a href="${esc(m.repo_url)}" target="_blank" rel="noopener">${esc(m.repo_url)}</a>
          <span>تگ‌ها: ${(m.tags || []).map(esc).join("، ") || "—"}</span>
          <span>ابزارها: ${(m.tools || []).map(esc).join("، ") || "—"}</span>
          <span>نصب: <code>${esc(m.install_cmd || "—")}</code></span>
        </div>
        <div class="row-actions">
          ${m.status !== "approved" ? `<button class="btn-ok" data-mcp-action="approve" data-id="${m.id}">تأیید</button>` : ""}
          ${m.status !== "rejected" ? `<button class="btn-danger" data-mcp-action="reject" data-id="${m.id}">رد</button>` : ""}
        </div>
      </div>`).join("");
  }

  async function loadOrders() {
    const data = await api("/api/admin/orders");
    orders = data.items;
    const box = $("#orders-list");
    if (!orders.length) { box.innerHTML = `<p class="empty">سفارشی ثبت نشده.</p>`; return; }
    box.innerHTML = orders.map((o) => `
      <div class="row-item">
        <div class="row-item-head">
          <strong>#${o.id} — ${esc(o.product_title)}</strong>
          <span class="status-pill status-${esc(o.status)}">${esc(o.status)}</span>
        </div>
        <div class="meta">
          <span>ارتباط: ${esc(o.contact)}</span>
          <span>یادداشت: ${esc(o.note || "—")}</span>
          <span>${esc(o.created_at)}</span>
        </div>
        <div class="row-actions">
          <select data-order-status="${o.id}">
            ${["pending", "done", "canceled"].map((s) => `<option value="${s}" ${s === o.status ? "selected" : ""}>${s}</option>`).join("")}
          </select>
        </div>
      </div>`).join("");
  }

  async function loadProducts() {
    const data = await api("/api/admin/products");
    products = data.products;
    const box = $("#products-list");
    if (!products.length) { box.innerHTML = `<p class="empty">محصولی نیست.</p>`; return; }
    box.innerHTML = products.map((p) => `
      <div class="row-item">
        <div class="row-item-head">
          <strong>${esc(p.title)} <code>${esc(p.slug)}</code></strong>
          <span class="status-pill ${p.active ? "status-approved" : "status-rejected"}">${p.active ? "فعال" : "غیرفعال"}</span>
        </div>
        <div class="meta" style="align-items:center">
          <label style="flex-direction:row;align-items:center;gap:.4rem">قیمت (تومان)
            <input type="number" min="0" value="${p.price_toman}" data-prod-price="${p.id}" style="width:120px">
          </label>
          <label style="flex-direction:row;align-items:center;gap:.4rem">موجودی
            <input type="number" min="0" value="${p.stock}" data-prod-stock="${p.id}" style="width:80px">
          </label>
        </div>
        <div class="row-actions">
          <button data-prod-active="${p.id}" data-next="${p.active ? 0 : 1}">${p.active ? "غیرفعال کن" : "فعال کن"}</button>
        </div>
      </div>`).join("");
  }

  async function refreshAll() {
    try {
      await Promise.all([loadOverview(), loadMcps(), loadOrders(), loadProducts()]);
    } catch (err) {
      console.error(err);
    }
  }

  // events
  $("#refresh-btn").addEventListener("click", refreshAll);
  $("#mcp-tabs").addEventListener("click", (e) => {
    const tab = e.target.closest("[data-status]");
    if (!tab) return;
    mcpStatus = tab.dataset.status;
    document.querySelectorAll("#mcp-tabs .tab").forEach((t) => t.classList.toggle("is-active", t === tab));
    loadMcps().catch(console.error);
  });
  $("#mcps-list").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-mcp-action]");
    if (!btn) return;
    try {
      await api(`/api/admin/mcps/${btn.dataset.id}/${btn.dataset.mcpAction}`, { method: "POST" });
      await Promise.all([loadMcps(), loadOverview()]);
    } catch (err) { alert(err.message); }
  });
  $("#orders-list").addEventListener("change", async (e) => {
    const sel = e.target.closest("[data-order-status]");
    if (!sel) return;
    try {
      await api(`/api/admin/orders/${sel.dataset.orderStatus}/status`, { method: "POST", body: JSON.stringify({ status: sel.value }) });
      await Promise.all([loadOrders(), loadOverview()]);
    } catch (err) { alert(err.message); }
  });
  $("#products-list").addEventListener("change", async (e) => {
    const price = e.target.closest("[data-prod-price]");
    const stock = e.target.closest("[data-prod-stock]");
    if (!price && !stock) return;
    try {
      if (price) await api(`/api/admin/products/${price.dataset.prodPrice}`, { method: "PATCH", body: JSON.stringify({ price_toman: Number(price.value) }) });
      if (stock) await api(`/api/admin/products/${stock.dataset.prodStock}`, { method: "PATCH", body: JSON.stringify({ stock: Number(stock.value) }) });
      await loadProducts();
    } catch (err) { alert(err.message); }
  });
  $("#products-list").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-prod-active]");
    if (!btn) return;
    try {
      await api(`/api/admin/products/${btn.dataset.prodActive}`, { method: "PATCH", body: JSON.stringify({ active: btn.dataset.next === "1" }) });
      await loadProducts();
    } catch (err) { alert(err.message); }
  });
  $("#product-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("/api/admin/products", {
        method: "POST",
        body: JSON.stringify({
          slug: fd.get("slug"), title: fd.get("title"), model: fd.get("model") || fd.get("title"),
          description: fd.get("description") || "", price_toman: Number(fd.get("price_toman") || 0),
          stock: Number(fd.get("stock") || 0), badge: fd.get("badge") || "",
        }),
      });
      e.target.reset();
      await Promise.all([loadProducts(), loadOverview()]);
    } catch (err) { alert(err.message); }
  });

  if (token) login();
})();
