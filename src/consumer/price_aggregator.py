"""
Phase 3 — 聚合计算层

纯函数，无状态。输入原始价格列表，输出聚合统计。
模拟 Flink 窗口聚合的简化版。
"""

from collections import defaultdict


def aggregate_batch(records: list[dict]) -> list[dict]:
    """
    将一轮原始价格按商品分组，计算每个商品的统计值。

    输入: [{"id":"P001","price":8999,...}, ...]
    输出: [{"product_id":"P001","avg_price":...,"min_price":...,...}, ...]
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        groups[r["id"]].append(r)

    result = []
    for pid, rows in groups.items():
        prices = [r["price"] for r in rows]
        result.append({
            "product_id":   pid,
            "product_name": rows[0]["name"],
            "category":     rows[0]["category"],
            "base_price":   rows[0]["base_price"],
            "current_price": prices[-1],                   # 最新一次价格
            "avg_price":     round(sum(prices) / len(prices), 2),
            "min_price":     min(prices),
            "max_price":     max(prices),
            "change_pct":    round((prices[-1] - rows[0]["base_price"]) / rows[0]["base_price"] * 100, 2) if rows[0]["base_price"] > 0 else 0.0,
        })

    # 按价格从低到高排列
    result.sort(key=lambda x: x["current_price"])
    return result


def detect_drops(products: list[dict], history: dict, threshold: float = 5.0) -> list[dict]:
    """
    检测降价商品：当前价 < 历史均价 × (1 - threshold/100)。

    history 兼容两种格式:
      dict[str, list[dict]]  — build_history() 输出，每元素 {"price":..,"time":..}
      dict[str, list[float]] — 长期累积的纯价格列表
    """
    drops = []
    for p in products:
        pid = p["product_id"]
        past = history.get(pid, [])
        if len(past) < 5:
            continue
        if isinstance(past[0], dict):
            hist_prices = [e["price"] for e in past]
        else:
            hist_prices = past
        hist_avg = sum(hist_prices) / len(hist_prices)
        drop_pct = round((p["current_price"] - hist_avg) / hist_avg * 100, 2)
        if drop_pct < -threshold:
            drops.append({**p, "drop_pct": drop_pct, "hist_avg": round(hist_avg, 2)})

    drops.sort(key=lambda x: x["drop_pct"])
    return drops


def build_history(all_records: list[dict]) -> dict[str, list[dict]]:
    """从全部原始记录中提取每个商品的历史价格序列（最近 50 条）。"""
    hist: dict[str, list[dict]] = defaultdict(list)
    for r in all_records:
        hist[r["id"]].append({"price": r["price"], "time": r["time"]})
    return {pid: entries[-50:] for pid, entries in hist.items()}
