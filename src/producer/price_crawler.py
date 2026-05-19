"""
Phase 1+2 — 数据采集 + 写入存储

功能: 模拟 10 款电商商品，每 5 秒随机波动价格。
      终端打印 + 同步写入 DuckDB。

运行: python -m src.producer.price_crawler
"""

import random
import time
from datetime import datetime

from config.settings import PRODUCT_NAMES, FETCH_INTERVAL_SECONDS
from src.storage.duckdb_writer import DuckDBWriter


def build_product_catalog() -> list[dict]:
    """构建初始商品清单，每款商品有一个基础价格。"""
    return [
        {"id": "P001", "name": "iPhone 15 Pro Max 256GB",  "base_price": 8999,  "category": "手机"},
        {"id": "P002", "name": "MacBook Air M3 15寸",      "base_price": 10499, "category": "笔记本"},
        {"id": "P003", "name": "AirPods Pro 第二代",        "base_price": 1799,  "category": "耳机"},
        {"id": "P004", "name": "iPad Air 11寸 M2",          "base_price": 4799,  "category": "平板"},
        {"id": "P005", "name": "Apple Watch Series 9",      "base_price": 3199,  "category": "手表"},
        {"id": "P006", "name": "Sony WH-1000XM5 耳机",     "base_price": 2499,  "category": "耳机"},
        {"id": "P007", "name": "Nintendo Switch OLED",      "base_price": 2199,  "category": "游戏机"},
        {"id": "P008", "name": "Dyson V15 吸尘器",          "base_price": 4990,  "category": "家电"},
        {"id": "P009", "name": "戴森吹风机 Supersonic",     "base_price": 3199,  "category": "家电"},
        {"id": "P010", "name": "Kindle Paperwhite 16GB",    "base_price": 1068,  "category": "电子书"},
    ]


def fluctuate_price(base: float) -> float:
    """
    模拟价格波动。
    90% 概率 ±3% 内波动，8% 概率涨 3%-8%，2% 概率跌 5%-15%（模拟促销）。
    """
    rand = random.random()
    if rand < 0.90:
        change = random.gauss(0, 1.5)
    elif rand < 0.98:
        change = random.uniform(3, 8)
    else:
        change = random.uniform(-15, -5)
    return round(base * (1 + change / 100), 2)


def fetch_prices(catalog: list[dict]) -> list[dict]:
    """执行一次价格采集，返回带时间戳的价格快照列表。"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return [
        {
            "id":         p["id"],
            "name":       p["name"],
            "category":   p["category"],
            "price":      fluctuate_price(p["base_price"]),
            "base_price": p["base_price"],
            "time":       timestamp,
        }
        for p in catalog
    ]


def main():
    print("=" * 55)
    print("Phase 1+2 — 电商价格采集 + DuckDB 存储")
    print(f"商品: {len(PRODUCT_NAMES)} | 间隔: {FETCH_INTERVAL_SECONDS}s | 存储: DuckDB")
    print("=" * 55)

    catalog = build_product_catalog()
    writer = DuckDBWriter()
    writer.ensure_tables()

    tick = 0
    try:
        while True:
            tick += 1
            data = fetch_prices(catalog)

            # ── 终端输出 ──
            print(f"\n─── 第 {tick} 轮 {datetime.now().strftime('%H:%M:%S')} ───")
            for item in data:
                change = round((item["price"] - item["base_price"]) / item["base_price"] * 100, 2)
                arrow = "↑" if change > 0 else "↓" if change < 0 else "→"
                print(f"  {item['id']} {item['name']:20s}  ¥{item['price']:>8.2f}  ({arrow}{abs(change):.1f}%)")

            # ── 写入 DuckDB ──
            writer.insert_prices(data)

            time.sleep(FETCH_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print(f"\n采集已停止 | 累计写入 {writer.count()} 条记录")


if __name__ == "__main__":
    main()
