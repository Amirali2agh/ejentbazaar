"""Seed data: demo storefront products + registry manifests."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_DIR = ROOT / "registry"

DEMO_PRODUCTS = [
    {
        "slug": "chatgpt-plus",
        "title": "اکانت چت‌جی‌پی‌تی پلاس",
        "model": "ChatGPT Plus",
        "description": "اکانت شخصی با دسترسی به جدیدترین مدل‌ها، ساخت تصویر و تحلیل فایل. تحویل از طریق تلگرام.",
        "price_toman": 1290000,
        "stock": 6,
        "badge": "پرفروش",
    },
    {
        "slug": "claude-pro",
        "title": "اکانت کلود پرو",
        "model": "Claude Pro",
        "description": "مناسب کدنویسی و کارهای طولانی؛ سهمیه‌ی بالا برای مدل‌های کلود.",
        "price_toman": 1190000,
        "stock": 4,
        "badge": "ویژه‌ی برنامه‌نویس‌ها",
    },
    {
        "slug": "gemini-advanced",
        "title": "اکانت جمنای ادونس",
        "model": "Gemini Advanced",
        "description": "دسترسی به مدل‌های جمنای و فضای ذخیره‌سازی گوگل‌وان.",
        "price_toman": 890000,
        "stock": 8,
        "badge": "",
    },
    {
        "slug": "cursor-pro",
        "title": "اکانت کِرسر پرو",
        "model": "Cursor Pro",
        "description": "ادیتور هوش مصنوعی برای کدنویسی سریع‌تر، با درخواست‌های نامحدود.",
        "price_toman": 950000,
        "stock": 5,
        "badge": "پیشنهاد ویژه",
    },
    {
        "slug": "perplexity-pro",
        "title": "اکانت پرپلکسیتی پرو",
        "model": "Perplexity Pro",
        "description": "جست‌وجوی هوشمند با منابع و مدل‌های پیشرفته.",
        "price_toman": 450000,
        "stock": 10,
        "badge": "",
    },
    {
        "slug": "github-copilot",
        "title": "اکانت گیت‌هاب کوپایلوت",
        "model": "GitHub Copilot",
        "description": "تکمیل کد و چت داخل ادیتور برای توسعه‌دهندگان.",
        "price_toman": 390000,
        "stock": 12,
        "badge": "",
    },
    {
        "slug": "midjourney",
        "title": "اکانت میدجورنی",
        "model": "Midjourney",
        "description": "تولید تصویر با کیفیت بالا؛ پلن استاندارد.",
        "price_toman": 1490000,
        "stock": 3,
        "badge": "محدود",
    },
]


def ensure_seed(con: sqlite3.Connection) -> None:
    """Fill products and mcps from bundled data when the tables are empty."""
    if con.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        con.executemany(
            """INSERT INTO products (slug, title, model, description, price_toman, stock, badge)
               VALUES (:slug, :title, :model, :description, :price_toman, :stock, :badge)""",
            DEMO_PRODUCTS,
        )
    if con.execute("SELECT COUNT(*) FROM mcps").fetchone()[0] == 0 and REGISTRY_DIR.is_dir():
        for path in sorted(REGISTRY_DIR.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            con.execute(
                """INSERT OR IGNORE INTO mcps
                   (slug, name, description, repo_url, homepage_url, author, tags, tools,
                    install_cmd, auth, status, reviewed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', CURRENT_TIMESTAMP)""",
                (
                    data["slug"],
                    data["name"],
                    data.get("description", ""),
                    data["repo_url"],
                    data.get("homepage_url", ""),
                    data.get("author", ""),
                    json.dumps(data.get("tags", []), ensure_ascii=False),
                    json.dumps(data.get("tools", []), ensure_ascii=False),
                    data.get("install_cmd", ""),
                    data.get("auth", "none"),
                ),
            )
    con.commit()
