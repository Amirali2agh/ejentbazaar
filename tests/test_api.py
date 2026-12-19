import os
import tempfile

TMP = tempfile.mkdtemp(prefix="ejent-test-")
os.environ["EJENT_DB"] = os.path.join(TMP, "test.db")
os.environ["EJENT_ADMIN_TOKEN"] = "test-admin"

import pytest
from fastapi.testclient import TestClient

from app.main import app

ADMIN = {"X-Admin-Token": "test-admin"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_products_seeded(client):
    r = client.get("/api/products")
    assert r.status_code == 200
    products = r.json()["products"]
    assert len(products) >= 5
    assert any(p["slug"] == "chatgpt-plus" for p in products)
    assert products[0]["price_label"].endswith("تومان")


def test_order_create_and_validation(client):
    bad = client.post("/api/orders", json={"product_slug": "chatgpt-plus", "contact": "x"})
    assert bad.status_code == 422
    missing = client.post("/api/orders", json={"product_slug": "nope", "contact": "@someone"})
    assert missing.status_code == 404
    ok = client.post("/api/orders", json={"product_slug": "chatgpt-plus", "contact": "@buyer", "note": "monthly"})
    assert ok.status_code == 201
    assert ok.json()["status"] == "pending"


def test_mcp_submit_moderation_flow(client):
    payload = {
        "name": "Weather MCP",
        "slug": "weather-mcp",
        "description": "پیش‌بینی هوا برای شهرهای ایران.",
        "repo_url": "https://github.com/example/weather-mcp",
        "author": "example",
        "tags": ["Weather", "api", "weather"],
        "tools": ["get_weather"],
        "install_cmd": "npx -y weather-mcp",
        "auth": "token",
    }
    r = client.post("/api/mcps/submit", json=payload)
    assert r.status_code == 201
    assert r.json()["status"] == "pending"

    dup = client.post("/api/mcps/submit", json=payload)
    assert dup.status_code == 409

    # pending is not public
    assert client.get("/api/mcps?q=weather").json()["items"] == []
    assert client.get("/api/mcps/weather-mcp").status_code == 404

    # admin auth required
    assert client.get("/api/admin/mcps?status=pending").status_code == 401
    pending = client.get("/api/admin/mcps?status=pending", headers=ADMIN).json()["items"]
    item = next(m for m in pending if m["slug"] == "weather-mcp")
    assert item["tags"] == ["weather", "api"]  # lowercased + deduped

    assert client.post(f"/api/admin/mcps/{item['id']}/approve", headers=ADMIN).status_code == 200
    public = client.get("/api/mcps?q=weather").json()["items"]
    assert [m["slug"] for m in public] == ["weather-mcp"]
    assert client.get("/api/mcps/weather-mcp").json()["name"] == "Weather MCP"

    # reject another one
    second = dict(payload, slug="weather-mcp-2", name="Weather Two")
    assert client.post("/api/mcps/submit", json=second).status_code == 201
    all_pending = client.get("/api/admin/mcps?status=pending", headers=ADMIN).json()["items"]
    target = next(m for m in all_pending if m["slug"] == "weather-mcp-2")
    assert client.post(f"/api/admin/mcps/{target['id']}/reject", headers=ADMIN).status_code == 200
    assert client.get("/api/mcps/weather-mcp-2").status_code == 404


def test_submit_validation(client):
    base = {
        "name": "X MCP",
        "slug": "x-mcp",
        "description": "توضیح کافی برای این سرور",
        "repo_url": "https://github.com/example/x",
    }
    # short name
    r = client.post("/api/mcps/submit", json={**base, "name": "X"})
    assert r.status_code == 422
    # bad repo url
    r = client.post("/api/mcps/submit", json={**base, "repo_url": "ftp://example.com"})
    assert r.status_code == 422
    # bad slug
    r = client.post("/api/mcps/submit", json={**base, "slug": "Bad Slug!"})
    assert r.status_code == 422
    # missing slug
    r = client.post("/api/mcps/submit", json={**base, "slug": ""})
    assert r.status_code == 422
    # short description
    r = client.post("/api/mcps/submit", json={**base, "description": "کوتاه"})
    assert r.status_code == 422


def test_mcp_rpc_server(client):
    init = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
    )
    assert init.status_code == 200
    assert init.json()["result"]["serverInfo"]["name"] == "ejentbazaar-registry"

    tools = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = [t["name"] for t in tools.json()["result"]["tools"]]
    assert names == ["search_mcps", "get_mcp", "list_tags"]

    call = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search_mcps", "arguments": {"query": "weather-mcp"}}},
    )
    text = call.json()["result"]["content"][0]["text"]
    assert "weather-mcp" in text

    missing = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "nope", "arguments": {}}},
    )
    assert missing.json()["error"]["code"] == -32602

    notif = client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert notif.status_code == 202

    unknown = client.post("/mcp", json={"jsonrpc": "2.0", "id": 5, "method": "bogus"})
    assert unknown.json()["error"]["code"] == -32601


def test_admin_orders_and_products(client):
    order = client.post("/api/orders", json={"product_slug": "claude-pro", "contact": "@claude_buyer"}).json()
    orders = client.get("/api/admin/orders", headers=ADMIN).json()["items"]
    assert any(o["id"] == order["id"] for o in orders)
    upd = client.post(f"/api/admin/orders/{order['id']}/status", json={"status": "done"}, headers=ADMIN)
    assert upd.status_code == 200
    assert client.post(f"/api/admin/orders/{order['id']}/status", json={"status": "weird"}, headers=ADMIN).status_code == 422

    newp = {
        "slug": "test-model",
        "title": "مدل تستی",
        "model": "Test Model",
        "description": "برای تست",
        "price_toman": 100000,
        "stock": 2,
    }
    created = client.post("/api/admin/products", json=newp, headers=ADMIN)
    assert created.status_code == 201
    pid = created.json()["id"]
    patched = client.patch(f"/api/admin/products/{pid}", json={"stock": 0}, headers=ADMIN)
    assert patched.json()["stock"] == 0
    assert patched.json()["active"] is True
    off = client.patch(f"/api/admin/products/{pid}", json={"active": False}, headers=ADMIN)
    assert off.json()["active"] is False
    assert all(p["slug"] != "test-model" for p in client.get("/api/products").json()["products"])


def test_pages_and_mcp_info(client):
    assert client.get("/").status_code == 200
    assert client.get("/admin").status_code == 200
    assert "text/html" in client.get("/").headers["content-type"]
    info = client.get("/mcp").json()
    assert info["endpoint"] == "/mcp"
    assert client.get("/static/app.css").status_code == 200
