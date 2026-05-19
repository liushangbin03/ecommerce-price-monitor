"""
集中配置 — 所有环境变量从 .env 读取
Phase 1 只需: PRODUCT_NAMES, FETCH_INTERVAL_SECONDS
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ═══════════════════════════════════════════
# Phase 1: 数据采集
# ═══════════════════════════════════════════
DATA_SOURCE = os.getenv("DATA_SOURCE", "simulate")
FETCH_INTERVAL_SECONDS = int(os.getenv("FETCH_INTERVAL_SECONDS", "5"))
PRODUCT_COUNT = int(os.getenv("PRODUCT_COUNT", "10"))

# 淘宝商品链接
_taobao_raw = os.getenv("TAOBAO_URLS", "")
TAOBAO_URLS = [u.strip() for u in _taobao_raw.split(",") if u.strip()]

# 模拟商品清单（DATA_SOURCE=simulate 时使用）
PRODUCT_NAMES = [
    "iPhone 15 Pro Max 256GB",
    "MacBook Air M3 15寸",
    "AirPods Pro 第二代",
    "iPad Air 11寸 M2",
    "Apple Watch Series 9",
    "Sony WH-1000XM5 耳机",
    "Nintendo Switch OLED",
    "Dyson V15 吸尘器",
    "戴森吹风机 Supersonic",
    "Kindle Paperwhite 16GB",
]

# ═══════════════════════════════════════════
# Phase 2: 存储（DuckDB）
# ═══════════════════════════════════════════
DB_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

# ═══════════════════════════════════════════
# Phase 3: API & 聚合
# ═══════════════════════════════════════════
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
PRICE_DROP_THRESHOLD = float(os.getenv("PRICE_DROP_THRESHOLD", "5.0"))  # 降价检测阈值 %
