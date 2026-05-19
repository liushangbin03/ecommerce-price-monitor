"""
Phase 3 — 一体化启动器

一个命令启动全部:
  数据采集 → 聚合计算 → DuckDB 写入 → FastAPI 服务

数据流:
  price_crawler.fetch_prices()
      │
      ├──→ DuckDB (price_raw 表, 持久化)
      │
      └──→ price_aggregator.aggregate_batch()
              │
              ├──→ 共享内存 (API 读取)
              │
              └──→ price_aggregator.detect_drops()
                      └──→ 共享内存 (降价榜)

运行: python -m src.local_runner
然后浏览器打开: dashboard/index.html
"""

import threading
import time
from collections import defaultdict
from datetime import datetime

import uvicorn
from loguru import logger

from config.settings import FETCH_INTERVAL_SECONDS, PRODUCT_NAMES, TAOBAO_URLS, API_HOST, API_PORT, PRICE_DROP_THRESHOLD, DATA_SOURCE
from src.consumer.price_aggregator import aggregate_batch, detect_drops, build_history

if DATA_SOURCE == "taobao":
    from src.producer.real_crawler import fetch_prices
else:
    from src.producer.price_crawler import build_product_catalog, fetch_prices
from src.storage.duckdb_writer import DuckDBWriter
from api.main import app, init_shared

# ── 共享内存（管道线程写，API 读） ──
SHARED: dict = {
    "products": {},         # product_id → {聚合信息 + history}
    "drops": [],            # 降价榜
    "last_update": "",
    "total_records": 0,
    "threshold": PRICE_DROP_THRESHOLD,
}

# ── 全局变量 ──
_raw_buffer: list[dict] = []       # 攒 3 轮后聚合一次
_price_history: dict[str, list[float]] = defaultdict(list)  # 长期价格历史（不随 buffer 清空）
_detected_drops: dict[str, dict] = {}  # 已检测到的降价商品（持久化 2 分钟）


def run_pipeline():
    global _raw_buffer, _price_history, _detected_drops

    if DATA_SOURCE == "taobao":
        catalog = None  # 淘宝模式不需要预设 catalog
    else:
        catalog = build_product_catalog()

    writer = DuckDBWriter()
    writer.ensure_tables()

    tick = 0
    while True:
        tick += 1
        data = fetch_prices() if DATA_SOURCE == "taobao" else fetch_prices(catalog)

        # ── 累积长期价格历史（用于降价检测） ──
        for item in data:
            _price_history[item["id"]].append(item["price"])
            # 每个商品保留最近 30 条
            if len(_price_history[item["id"]]) > 30:
                _price_history[item["id"]] = _price_history[item["id"]][-30:]

        # ── 写入 DuckDB ──
        writer.insert_prices(data)
        _raw_buffer.extend(data)

        logger.info(f"[tick {tick}] {len(data)} 条 | 累计 {writer.count()}")

        # ── 每 3 轮聚合一次 ──
        if tick % 3 == 0 and _raw_buffer:
            products = aggregate_batch(_raw_buffer)
            buffer_history = build_history(_raw_buffer)
            drops = detect_drops(products, _price_history, PRICE_DROP_THRESHOLD)

            # ── 更新共享内存 ──
            products_map = {}
            for p in products:
                pid = p["product_id"]
                past = buffer_history.get(pid, [])
                p["history"] = past[-60:]
                products_map[pid] = p

            # ── 降价榜持久化：新发现的降价商品加入，保留 2 分钟内检测到的 ──
            now_ts = time.time()
            for d in drops:
                pid = d["product_id"]
                _detected_drops[pid] = {**d, "found_at": now_ts}

            # 清除超过 120 秒的降价记录
            expired = [pid for pid, v in _detected_drops.items() if now_ts - v["found_at"] > 120]
            for pid in expired:
                del _detected_drops[pid]

            SHARED["products"] = products_map
            SHARED["drops"] = sorted(_detected_drops.values(), key=lambda x: x["drop_pct"])
            SHARED["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            SHARED["total_records"] = writer.count()

            if drops:
                top = drops[0]
                logger.info(f"聚合完成 | 降价 {len(drops)} 件 | 最大降幅: {top['product_name']} {top['drop_pct']}%")

            _raw_buffer.clear()

        time.sleep(FETCH_INTERVAL_SECONDS)


def main():
    count = len(TAOBAO_URLS) if DATA_SOURCE == "taobao" else len(PRODUCT_NAMES)
    logger.info("=" * 50)
    logger.info(f"电商价格监控 Pipeline 启动 (数据源: {DATA_SOURCE})")
    logger.info(f"商品: {count} | 间隔: {FETCH_INTERVAL_SECONDS}s | 存储: DuckDB")
    logger.info("=" * 50)

    # 将共享内存注入 API 模块
    init_shared(SHARED)

    # API 后台线程
    api_thread = threading.Thread(
        target=lambda: uvicorn.run(app, host=API_HOST, port=API_PORT, log_level="warning"),
        daemon=True,
    )
    api_thread.start()
    time.sleep(2)
    logger.info(f"API → http://localhost:{API_PORT}")
    logger.info("看板 → dashboard/index.html")
    logger.info("等待第一批聚合 (~15秒)...")

    try:
        run_pipeline()
    except KeyboardInterrupt:
        logger.info("管道已停止 | API 已关闭")


if __name__ == "__main__":
    main()
