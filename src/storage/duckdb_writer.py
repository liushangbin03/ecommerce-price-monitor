"""
Phase 2 — 存储层

DuckDB 嵌入式列式数据库，单文件、零服务端、pip install 即用。
负责: 建表、写入原始价格、查询（供后续 API 调用）。

数据文件: data/prices.duckdb
"""

import os

import duckdb
from loguru import logger

from config.settings import DB_DIR


DB_PATH = os.path.join(DB_DIR, "prices.duckdb")


class DuckDBWriter:
    def __init__(self, db_path: str = DB_PATH):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._conn = None

    @property
    def conn(self):
        if self._conn is None:
            self._conn = duckdb.connect(self.db_path)
        return self._conn

    # ── 建表 ────────────────────────────────

    def ensure_tables(self):
        """创建原始价格表（如不存在则自动建）。"""
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS price_raw (
                product_id   VARCHAR,
                product_name VARCHAR,
                category     VARCHAR,
                price        DOUBLE,
                base_price   DOUBLE,
                change_pct   DOUBLE,
                fetch_time   TIMESTAMP
            )
        """)
        logger.info("DuckDB 表 price_raw 已就绪")

    # ── 写入 ────────────────────────────────

    def insert_prices(self, records: list[dict]):
        """批量插入一轮价格快照。"""
        for r in records:
            if r["base_price"] > 0:
                change = round((r["price"] - r["base_price"]) / r["base_price"] * 100, 2)
            else:
                change = 0.0
            self.conn.execute(
                "INSERT INTO price_raw VALUES (?, ?, ?, ?, ?, ?, ?)",
                [r["id"], r["name"], r["category"], r["price"],
                 r["base_price"], change, r["time"]],
            )
        logger.info(f"写入 {len(records)} 条 → DuckDB (累计 {self.count()} 条)")

    # ── 查询 ────────────────────────────────

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM price_raw").fetchone()[0]

    def query_recent(self, limit: int = 20) -> list[dict]:
        result = self.conn.execute(
            "SELECT * FROM price_raw ORDER BY fetch_time DESC LIMIT ?", [limit]
        )
        return [_row_to_dict(result.description, row) for row in result.fetchall()]

    def query_by_product(self, product_id: str, limit: int = 50) -> list[dict]:
        result = self.conn.execute(
            "SELECT * FROM price_raw WHERE product_id = ? ORDER BY fetch_time DESC LIMIT ?",
            [product_id, limit],
        )
        return [_row_to_dict(result.description, row) for row in result.fetchall()]


def _row_to_dict(description, row) -> dict:
    return {d[0]: v for d, v in zip(description, row)}
