"""EjentBazaar — open-source MCP registry + AI account storefront (demo)."""
from __future__ import annotations

import json
import os
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db as dbm
from . import mcp as mcpm
from . import seed as seedm

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")

STATUSES = ("pending", "approved", "rejected")
ORDER_STATUSES = ("pending", "done", "canceled")


@asynccontextmanager
async def lifespan(app_: FastAPI):
    con = dbm.connect()
    dbm.init_db(con)
    seedm.ensure_seed(con)
    con.close()
    yield


app = FastAPI(
    title="EjentBazaar",
    description="بازار ایجنت‌ها: رجیستری اوپن‌سورس سرورهای MCP + فروشگاه دموی اکانت‌های هوش مصنوعی",
    version="0.1.0",
    lifespan=lifespan,
)


def admin_token() -> str:
    return os.environ.get("EJENT_ADMIN_TOKEN", "demo-admin")


def config() -> dict:
    return {
        "brand": "ایجنت‌بازار",
        "brand_en": "EjentBazaar",
        "tagline": "بازار ایجنت‌ها و ابزارهای هوش مصنوعی",
        "telegram": os.environ.get("EJENT_TELEGRAM", "https://t.me/ejentbazaar"),
        "docs": "/docs",
    }


def require_admin(x_admin_token: str = Header(default="")) -> None:
    if not secrets.compare_digest(x_admin_token or "", admin_token()):
        raise HTTPException(status_code=401, detail="توکن ادمین نامعتبر است")


# --------------------------------------------------------------------------- pages


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/admin", include_in_schema=False)
def admin_page():
    return FileResponse(WEB_DIR / "admin.html")


if (WEB_DIR / "static").is_dir():
    app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")


# --------------------------------------------------------------------------- public API


class OrderIn(BaseModel):
    product_slug: str
    contact: str
    note: str = ""


class McpSubmitIn(BaseModel):
    name: str
    slug: str = ""
    description: str
    repo_url: str
    homepage_url: str = ""
    author: str = ""
    tags: list[str] = []
    tools: list[str] = []
    install_cmd: str = ""
    auth: str = "none"


class ProductIn(BaseModel):
    slug: str
    title: str
    model: str
    description: str = ""
    price_toman: int = 0
    stock: int = 0
    badge: str = ""


class ProductPatch(BaseModel):
    price_toman: int | None = None
    stock: int | None = None
    active: bool | None = None


class StatusIn(BaseModel):
    status: str


def product_dict(row) -> dict:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "model": row["model"],
        "description": row["description"],
        "price_toman": row["price_toman"],
        "price_label": f"{row['price_toman']:,} تومان",
        "stock": row["stock"],
        "badge": row["badge"],
        "active": bool(row["active"]),
    }


def mcp_dict(row) -> dict:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "description": row["description"],
        "repo_url": row["repo_url"],
        "homepage_url": row["homepage_url"],
        "author": row["author"],
        "tags": json.loads(row["tags"] or "[]"),
        "tools": json.loads(row["tools"] or "[]"),
        "install_cmd": row["install_cmd"],
        "auth": row["auth"],
        "status": row["status"],
        "created_at": row["created_at"],
        "reviewed_at": row["reviewed_at"],
    }


@app.get("/api/config")
def api_config():
    return config()


@app.get("/api/products")
def api_products():
    con = dbm.connect()
    try:
        rows = con.execute("SELECT * FROM products WHERE active = 1 ORDER BY id").fetchall()
        return {"products": [product_dict(r) for r in rows]}
    finally:
        con.close()


@app.post("/api/orders", status_code=201)
def api_create_order(payload: OrderIn):
    if len(payload.contact.strip()) < 5:
        raise HTTPException(status_code=422, detail="راه ارتباطی معتبر وارد کن (حداقل ۵ کاراکتر)")
    con = dbm.connect()
    try:
        prod = con.execute(
            "SELECT * FROM products WHERE slug = ? AND active = 1", (payload.product_slug,)
        ).fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="محصول پیدا نشد")
        if prod["stock"] <= 0:
            raise HTTPException(status_code=409, detail="موجودی این محصول تمام شده است")
        cur = con.execute(
            "INSERT INTO orders (product_id, contact, note) VALUES (?, ?, ?)",
            (prod["id"], payload.contact.strip()[:200], payload.note.strip()[:500]),
        )
        con.commit()
        return {
            "id": cur.lastrowid,
            "status": "pending",
            "message": "سفارش ثبت شد؛ پشتیبانی برای پرداخت و تحویل در تلگرام با تو هماهنگ می‌کند.",
        }
    finally:
        con.close()


@app.get("/api/mcps")
def api_mcps(q: str = "", tag: str = "", limit: int = Query(50, ge=1, le=200)):
    con = dbm.connect()
    try:
        items = mcpm.search(con, q, tag, limit)
        return {"items": items, "total": len(items)}
    finally:
        con.close()


@app.get("/api/mcps/{slug}")
def api_mcp(slug: str):
    con = dbm.connect()
    try:
        row = con.execute(
            "SELECT * FROM mcps WHERE status = 'approved' AND slug = ?", (slug,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="سرور MCP پیدا نشد")
        return mcpm._row_to_mcp(row)
    finally:
        con.close()


def _clean_list(values: list[str], limit: int) -> list[str]:
    out: list[str] = []
    for v in values or []:
        s = str(v).strip().lower()[:40]
        if s and s not in out:
            out.append(s)
        if len(out) >= limit:
            break
    return out


@app.post("/api/mcps/submit", status_code=201)
def api_submit_mcp(payload: McpSubmitIn):
    name = payload.name.strip()
    description = payload.description.strip()
    repo_url = payload.repo_url.strip()
    slug = payload.slug.strip().lower()
    if len(name) < 2 or len(name) > 80:
        raise HTTPException(status_code=422, detail="نام باید بین ۲ تا ۸۰ کاراکتر باشد")
    if len(description) < 10 or len(description) > 1000:
        raise HTTPException(status_code=422, detail="توضیح باید بین ۱۰ تا ۱۰۰۰ کاراکتر باشد")
    if not repo_url.startswith(("http://", "https://")) or len(repo_url) > 300:
        raise HTTPException(status_code=422, detail="آدرس ریپو باید با http یا https شروع شود")
    if not slug:
        raise HTTPException(status_code=422, detail="نامک (slug) به حروف کوچک انگلیسی لازم است")
    if not SLUG_RE.match(slug):
        raise HTTPException(
            status_code=422,
            detail="نامک فقط حروف کوچک انگلیسی، عدد و خط تیره؛ بین ۲ تا ۴۹ کاراکتر",
        )
    con = dbm.connect()
    try:
        exists = con.execute("SELECT 1 FROM mcps WHERE slug = ?", (slug,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="این نامک قبلاً ثبت شده است")
        tags = _clean_list(payload.tags, 8)
        tools = _clean_list(payload.tools, 20)
        cur = con.execute(
            """INSERT INTO mcps (slug, name, description, repo_url, homepage_url, author,
                                  tags, tools, install_cmd, auth, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
            (
                slug,
                name,
                description,
                repo_url,
                payload.homepage_url.strip()[:300],
                payload.author.strip()[:80],
                json.dumps(tags, ensure_ascii=False),
                json.dumps(tools, ensure_ascii=False),
                payload.install_cmd.strip()[:300],
                payload.auth.strip()[:20] or "none",
            ),
        )
        con.commit()
        return {"id": cur.lastrowid, "slug": slug, "status": "pending"}
    finally:
        con.close()


# --------------------------------------------------------------------------- admin API


@app.get("/api/admin/overview")
def admin_overview(_: None = Depends(require_admin)):
    con = dbm.connect()
    try:
        counts = {
            "products": con.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "orders_pending": con.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending'").fetchone()[0],
            "mcps_pending": con.execute("SELECT COUNT(*) FROM mcps WHERE status = 'pending'").fetchone()[0],
            "mcps_approved": con.execute("SELECT COUNT(*) FROM mcps WHERE status = 'approved'").fetchone()[0],
            "mcps_rejected": con.execute("SELECT COUNT(*) FROM mcps WHERE status = 'rejected'").fetchone()[0],
        }
        return counts
    finally:
        con.close()


@app.get("/api/admin/mcps")
def admin_mcps(status: str = "", _: None = Depends(require_admin)):
    con = dbm.connect()
    try:
        if status:
            if status not in STATUSES:
                raise HTTPException(status_code=422, detail="وضعیت نامعتبر است")
            rows = con.execute(
                "SELECT * FROM mcps WHERE status = ? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = con.execute("SELECT * FROM mcps ORDER BY id DESC").fetchall()
        return {"items": [mcp_dict(r) for r in rows]}
    finally:
        con.close()


@app.post("/api/admin/mcps/{mcp_id}/approve")
def admin_approve(mcp_id: int, _: None = Depends(require_admin)):
    return _set_mcp_status(mcp_id, "approved")


@app.post("/api/admin/mcps/{mcp_id}/reject")
def admin_reject(mcp_id: int, _: None = Depends(require_admin)):
    return _set_mcp_status(mcp_id, "rejected")


def _set_mcp_status(mcp_id: int, status: str) -> dict:
    con = dbm.connect()
    try:
        row = con.execute("SELECT * FROM mcps WHERE id = ?", (mcp_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="MCP پیدا نشد")
        con.execute(
            "UPDATE mcps SET status = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, mcp_id),
        )
        con.commit()
        return {"id": mcp_id, "slug": row["slug"], "status": status}
    finally:
        con.close()


@app.get("/api/admin/orders")
def admin_orders(_: None = Depends(require_admin)):
    con = dbm.connect()
    try:
        rows = con.execute(
            """SELECT o.*, p.title AS product_title, p.slug AS product_slug
               FROM orders o JOIN products p ON p.id = o.product_id ORDER BY o.id DESC"""
        ).fetchall()
        return {"items": [dict(r) for r in rows]}
    finally:
        con.close()


@app.post("/api/admin/orders/{order_id}/status")
def admin_order_status(
    order_id: int, payload: StatusIn, _: None = Depends(require_admin)
):
    if payload.status not in ORDER_STATUSES:
        raise HTTPException(status_code=422, detail="وضعیت نامعتبر است")
    con = dbm.connect()
    try:
        cur = con.execute("UPDATE orders SET status = ? WHERE id = ?", (payload.status, order_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="سفارش پیدا نشد")
        con.commit()
        return {"id": order_id, "status": payload.status}
    finally:
        con.close()


@app.get("/api/admin/products")
def admin_products(_: None = Depends(require_admin)):
    con = dbm.connect()
    try:
        rows = con.execute("SELECT * FROM products ORDER BY id").fetchall()
        return {"products": [product_dict(r) for r in rows]}
    finally:
        con.close()


@app.post("/api/admin/products", status_code=201)
def admin_add_product(payload: ProductIn, _: None = Depends(require_admin)):
    slug = payload.slug.strip().lower()
    if not SLUG_RE.match(slug):
        raise HTTPException(status_code=422, detail="نامک نامعتبر است")
    if len(payload.title.strip()) < 2:
        raise HTTPException(status_code=422, detail="عنوان لازم است")
    con = dbm.connect()
    try:
        if con.execute("SELECT 1 FROM products WHERE slug = ?", (slug,)).fetchone():
            raise HTTPException(status_code=409, detail="این نامک قبلاً ثبت شده است")
        cur = con.execute(
            """INSERT INTO products (slug, title, model, description, price_toman, stock, badge)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                slug,
                payload.title.strip(),
                payload.model.strip() or payload.title.strip(),
                payload.description.strip(),
                max(0, payload.price_toman),
                max(0, payload.stock),
                payload.badge.strip()[:40],
            ),
        )
        con.commit()
        row = con.execute("SELECT * FROM products WHERE id = ?", (cur.lastrowid,)).fetchone()
        return product_dict(row)
    finally:
        con.close()


@app.patch("/api/admin/products/{product_id}")
def admin_patch_product(
    product_id: int, payload: ProductPatch, _: None = Depends(require_admin)
):
    con = dbm.connect()
    try:
        row = con.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="محصول پیدا نشد")
        price = row["price_toman"] if payload.price_toman is None else max(0, payload.price_toman)
        stock = row["stock"] if payload.stock is None else max(0, payload.stock)
        active = row["active"] if payload.active is None else int(payload.active)
        con.execute(
            "UPDATE products SET price_toman = ?, stock = ?, active = ? WHERE id = ?",
            (price, stock, active, product_id),
        )
        con.commit()
        row = con.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return product_dict(row)
    finally:
        con.close()


# --------------------------------------------------------------------------- MCP server


@app.get("/mcp")
def mcp_info():
    return {
        "name": "ejentbazaar-registry",
        "transport": "http-jsonrpc",
        "endpoint": "/mcp",
        "tools": [t["name"] for t in mcpm.TOOLS],
    }


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(mcpm._error(None, -32700, "Parse error"), status_code=400)
    con = dbm.connect()
    try:
        if isinstance(payload, list):
            replies = [r for r in (mcpm.handle_rpc(con, item) for item in payload) if r is not None]
            if not replies:
                return JSONResponse({"ok": True}, status_code=202)
            return JSONResponse(replies)
        reply = mcpm.handle_rpc(con, payload)
        if reply is None:
            return JSONResponse({"ok": True}, status_code=202)
        return JSONResponse(reply)
    finally:
        con.close()
