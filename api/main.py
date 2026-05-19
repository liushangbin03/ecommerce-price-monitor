"""
Phase 3 — FastAPI 数据查询接口

3 个端点供前端看板调用，数据来自共享内存（管道线程持续更新）。

启动方式: 由 local_runner 内嵌启动，不单独运行。
"""

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

# ── 共享内存引用（由 local_runner 注入） ──
_shared: dict = {}


def init_shared(ref: dict):
    global _shared
    _shared = ref


# ── FastAPI 应用 ──

app = FastAPI(title="电商价格监控 Pipeline", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/")
def root():
    return {
        "service": "电商价格实时监控",
        "records": _shared.get("total_records", 0),
        "update": _shared.get("last_update", ""),
    }


@app.get("/api/products")
def list_products():
    """返回所有商品的最新价格和统计信息。"""
    return {
        "products": list(_shared.get("products", {}).values()),
        "last_update": _shared.get("last_update", ""),
    }


@app.get("/api/price/{product_id}")
def price_history(product_id: str, limit: int = Query(default=60, ge=1, le=500)):
    """某商品的历史价格数据点。"""
    p = _shared.get("products", {}).get(product_id, {})
    history = p.get("history", [])
    return {
        "product_id":   p.get("product_id", product_id),
        "product_name": p.get("product_name", ""),
        "base_price":   p.get("base_price", 0),
        "current_price": p.get("current_price", 0),
        "history": history[-limit:],
    }


@app.get("/api/drops")
def price_drops(limit: int = Query(default=10, ge=1, le=50)):
    """最近的降价商品榜。"""
    return {
        "drops": _shared.get("drops", [])[:limit],
        "threshold": _shared.get("threshold", 5.0),
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "records": _shared.get("total_records", 0)}
