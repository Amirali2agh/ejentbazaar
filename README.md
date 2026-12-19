<div align="center">

# ایجنت‌بازار · EjentBazaar

**بازار ایجنت‌ها: رجیستری اوپن‌سورس سرورهای MCP + فروشگاه دموی اکانت‌های هوش مصنوعی**

لایسنس MIT · پایتون + FastAPI + SQLite · بدون مرحله‌ی build

**دموی آنلاین:** https://ejentbazaar.binux.tech · **پنل ادمین:** `/admin` (توکن دمو: `demo-admin`)

</div>

![نمای صفحه‌ی اصلی](docs/shots/ejent-hero-desktop.png)

---

## این پروژه چیه؟

ایجنت‌بازار دو بخش داره:

1. **دایرکتوری MCP (هسته‌ی اوپن‌سورس):** هر کسی می‌تونه سرور MCP خودش رو از طریق فرم سایت، API یا PR روی پوشه‌ی `registry/` ثبت کنه. درخواست‌ها بعد از تأیید ادمین توی دایرکتوری عمومی، API و خود سرور MCP میان.
2. **فروشگاه اکانت‌ها (دمو):** صفحه‌ی محصولات با داده‌ی نمایشی (قیمت و موجودی نمونه). ثبت سفارش فقط یه رکورد توی دیتابیسه؛ پرداخت و تحویل واقعی انجام نمی‌شه.

## قابلیت‌ها

- دایرکتوری MCP با جست‌وجو، برچسب و صفحه‌ی جزئیات (`/api/mcps`, `/api/mcps/{slug}`)
- ثبت MCP از فرم سایت یا API → صف بررسی → تأیید/رد در پنل ادمین
- ثبت MCP از طریق PR: افزودن `registry/<slug>.json` (اعتبارسنجی خودکار در CI)
- **خود رجیستری یه سرور MCP هم هست**: `POST /mcp` با ابزارهای `search_mcps`، `get_mcp` و `list_tags`
- فروشگاه اکانت‌ها با سفارش‌گیری و مدیریت محصولات/سفارش‌ها
- پنل ادمین در `/admin` (ورود با توکن)
- رابط فارسی RTL، فونت وزیرمتن به‌صورت self-host، موبایل‌پسند

## اجرا

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8300
```

- سایت: http://127.0.0.1:8300
- پنل ادمین: http://127.0.0.1:8300/admin (توکن پیش‌فرض: `demo-admin`)
- مستندات API: http://127.0.0.1:8300/docs

با Docker:

```bash
docker compose up --build
```

## تنظیمات

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `EJENT_DB` | `data/ejentbazaar.db` | مسیر فایل SQLite |
| `EJENT_DATA_DIR` | `./data` | پوشه‌ی داده |
| `EJENT_ADMIN_TOKEN` | `demo-admin` | توکن پنل ادمین — در محیط واقعی عوض کن |
| `EJENT_TELEGRAM` | `https://t.me/ejentbazaar` | لینک کانال تلگرام روی سایت |

## API

| متد | مسیر | توضیح |
|---|---|---|
| GET | `/api/config` | تنظیمات عمومی (برند، تلگرام) |
| GET | `/api/products` | محصولات فعال |
| POST | `/api/orders` | ثبت سفارش `{product_slug, contact, note?}` |
| GET | `/api/mcps?q=&tag=&limit=` | جست‌وجو بین MCPهای تأییدشده |
| GET | `/api/mcps/{slug}` | جزئیات یک MCP |
| POST | `/api/mcps/submit` | ثبت درخواست MCP (وضعیت `pending`) |
| POST | `/mcp` | سرور MCP (JSON-RPC 2.0) |
| GET | `/api/admin/overview` | آمار (نیاز به هدر `X-Admin-Token`) |
| GET | `/api/admin/mcps?status=` | لیست MCPها برای بررسی |
| POST | `/api/admin/mcps/{id}/approve` · `/reject` | تأیید/رد |
| GET | `/api/admin/orders` · POST `/api/admin/orders/{id}/status` | مدیریت سفارش‌ها |
| GET/POST/PATCH | `/api/admin/products` · `/api/admin/products/{id}` | مدیریت محصولات |

## ثبت MCP با PR

1. فایل `registry/<slug>.json` رو با الگوی مانیفست (`registry/*.json`) اضافه کن.
2. `python scripts/validate_registry.py` رو اجرا کن (CI هم اجراش می‌کنه).
3. PR بفرست؛ بعد از merge ادمین `python scripts/import_registry.py` رو اجرا می‌کنه تا به‌صورت تأییدشده وارد دیتابیس بشه.

## اتصال کلاینت MCP

سرور رجیستری روی `POST /mcp` بالا میاد. نمونه‌ی `initialize` و `tools/list`:

```bash
curl -s http://127.0.0.1:8300/mcp -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## تست‌ها

```bash
pip install -r requirements-dev.txt
pytest -q
```

## محدودیت‌های دمو

- پرداخت واقعی نیست؛ سفارش‌ها فقط توی دیتابیس ثبت می‌شن و موجودی خودکار کم نمی‌شه.
- داده‌ی محصولات نمایشیه (قیمت‌ها و موجودی نمونه).
- تأیید MCPها دستیه؛ ضداسپم/رعایت‌حقوقی خودکار وجود نداره.
- مدیریت نشست/کاربر برای ادمین وجود نداره؛ فقط یه توکن مشترکه.
- فروش اکانت‌های شخصی سرویس‌دهنده‌ها معمولاً خلاف قوانینشونه؛ برای راه‌اندازی واقعی مدل کلید/ریسلر رسمی استفاده کن.

## ساختار پروژه

```
app/        main.py (FastAPI) · db.py · seed.py · mcp.py
web/        index.html · admin.html · static/{app.css, app.js, admin.js, fonts/}
registry/   مانیفست MCPهای تأییدشده برای PR
scripts/    validate_registry.py · import_registry.py
tests/      تست‌های API و MCP
```

## لایسنس

[MIT](LICENSE)
