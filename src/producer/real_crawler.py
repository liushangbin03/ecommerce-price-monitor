"""
淘宝/天猫真实爬虫 — 基于 Playwright 驱动浏览器

流程:
  首次: 打开浏览器 → 手动扫码登录 → 自动保存 cookie
  后续: 加载 cookie → 静默访问商品页 → 提取名称/价格

输出格式 (与模拟数据完全一致):
  [{"id":"T001","name":"...","category":"手机","price":8999,"base_price":9999,"time":"..."}, ...]
"""

import json
import os
import re
from datetime import datetime

from playwright.sync_api import sync_playwright, Page
from loguru import logger

from config.settings import TAOBAO_URLS

COOKIE_FILE = os.path.join(os.path.dirname(__file__), "..", "..", "data", "taobao_cookies.json")


# ═══════════════════════════════════════════
# Cookie 管理
# ═══════════════════════════════════════════

def save_cookies(context) -> None:
    os.makedirs(os.path.dirname(COOKIE_FILE), exist_ok=True)
    with open(COOKIE_FILE, "w") as f:
        json.dump(context.cookies(), f)
    logger.info("Cookie 已保存")


def load_cookies(context) -> bool:
    if not os.path.exists(COOKIE_FILE):
        return False
    with open(COOKIE_FILE, "r") as f:
        context.add_cookies(json.load(f))
    logger.info("Cookie 已加载")
    return True


# ═══════════════════════════════════════════
# 登录
# ═══════════════════════════════════════════

def ensure_login(page: Page) -> None:
    page.goto("https://www.taobao.com", wait_until="domcontentloaded", timeout=30000)
    if page.locator(".site-nav-user .site-nav-login-info-nick").count() > 0:
        logger.info("已登录")
        return
    logger.info("=" * 50)
    logger.info("未登录 — 请在浏览器中手动扫码登录（60秒）")
    logger.info("=" * 50)
    try:
        page.wait_for_selector(".site-nav-user .site-nav-login-info-nick", timeout=60000)
        logger.info("登录成功")
    except Exception:
        logger.warning("登录超时，继续尝试...")


# ═══════════════════════════════════════════
# 价格提取
# ═══════════════════════════════════════════

def _try_click_sku(page: Page) -> None:
    """点击第一个可选的 SKU 按钮，触发价格区域渲染。"""
    selectors = [
        ".sku-attr-value .attr-value:not(.disabled)",
        ".J_TSaleProp li:not(.tb-out-of-stock) a",
        ".J_Prop div:not(.tb-out-of-stock)",
        "[data-property] li:not(.tb-out-of-stock) a",
    ]
    for sel in selectors:
        el = page.locator(sel).first
        if el.count() > 0:
            el.click()
            page.wait_for_timeout(800)
            logger.debug(f"点击 SKU: {sel}")
            return


def extract_price(page: Page) -> tuple[float, float]:
    """从天猫商品页提取 (当前价, 原价)。"""
    current = 0.0
    original = 0.0
    try:
        # 触发渲染
        page.evaluate("window.scrollBy(0, 400)")
        page.wait_for_timeout(300)
        _try_click_sku(page)
        page.wait_for_timeout(1000)

        result = page.evaluate("""() => {
            const priceMeta = document.querySelector('meta[itemprop="price"]');
            const lowPriceMeta = document.querySelector('meta[itemprop="lowPrice"]');

            // 扫描所有叶节点中带 ¥ 的文本及其字号
            const all = document.querySelectorAll('*');
            let cands = [];
            for (const el of all) {
                if (el.children.length === 0 && el.innerText && el.innerText.includes('¥')) {
                    const t = el.innerText.trim();
                    const m = t.match(/[\\d,]+\\\\.?\\\\d*/);
                    if (m && t.length < 40) {
                        const v = parseFloat(m[0].replace(/,/g, ''));
                        if (v > 1 && v < 999999) {
                            cands.push({v, fs: parseFloat(getComputedStyle(el).fontSize), t});
                        }
                    }
                }
            }
            // 划线原价
            let orig = null;
            const dels = document.querySelectorAll('del, s, strike');
            for (const d of dels) {
                const m = d.innerText.match(/[\\d,]+\\\\.?\\\\d*/);
                if (m) { orig = parseFloat(m[0].replace(/,/g, '')); break; }
            }
            return {
                price: priceMeta ? priceMeta.content : null,
                lowPrice: lowPriceMeta ? lowPriceMeta.content : null,
                cands: cands.slice(0, 5),
                orig: orig
            };
        }""")
        logger.debug(f"提取: {result}")

        if result.get("price"):
            current = float(result["price"])
        if result.get("lowPrice"):
            original = float(result["lowPrice"])

        if current == 0.0 and result.get("cands"):
            cands = sorted(result["cands"], key=lambda c: -c["fs"])
            current = cands[0]["v"]
            if len(cands) >= 2:
                original = cands[1]["v"]

        if original == 0.0 and result.get("orig"):
            original = float(result["orig"])

    except Exception as e:
        logger.warning(f"价格提取异常: {e}")

    return current, original


# ═══════════════════════════════════════════
# 名称 & 分类
# ═══════════════════════════════════════════

def extract_name(page: Page) -> str:
    title = page.title()
    for sep in ["-tmall", "-天猫", "-淘宝", " - Taobao"]:
        if sep.lower() in title.lower():
            title = title.lower().split(sep.lower())[0].strip()
            break
    return title[:60] if title else "未知商品"


def extract_category(page: Page) -> str:
    try:
        bc = page.locator(".breadcrumb a, .tb-breadcrumb a, .J_MakePoint a")
        if bc.count() >= 2:
            return bc.nth(1).inner_text().strip()
    except Exception:
        pass
    return "其他"


# ═══════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════

def fetch_prices() -> list[dict]:
    if not TAOBAO_URLS:
        logger.warning("TAOBAO_URLS 为空")
        return []

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    results = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        )

        loaded = load_cookies(context)
        page = context.new_page()

        if not loaded:
            ensure_login(page)
            save_cookies(context)

        for i, url in enumerate(TAOBAO_URLS):
            pid = f"T{i+1:03d}"
            try:
                logger.info(f"[{pid}] {url[:50]}...")
                page.goto(url, wait_until="load", timeout=45000)
                page.wait_for_timeout(2000)

                name = extract_name(page)
                cat = extract_category(page)
                cur_price, orig_price = extract_price(page)
                base = orig_price if orig_price > 0 else cur_price

                results.append({
                    "id": pid, "name": name, "category": cat,
                    "price": cur_price, "base_price": base, "time": timestamp,
                })
                logger.info(f"  [{pid}] {name[:30]} ¥{cur_price} (原价 ¥{base})")

            except Exception as e:
                logger.error(f"  [{pid}] 失败: {e}")
                try:
                    page.close()
                except Exception:
                    pass
                page = context.new_page()
                results.append({
                    "id": pid, "name": f"商品{pid}", "category": "未知",
                    "price": 0.0, "base_price": 0.0, "time": timestamp,
                })

        browser.close()
    return results


# ═══════════════════════════════════════════
# 测试入口
# ═══════════════════════════════════════════

def main():
    print(f"淘宝爬虫测试 | {len(TAOBAO_URLS)} 个商品")
    for item in fetch_prices():
        print(f"  {item['id']} {item['name'][:40]:40s} ¥{item['price']:>8.2f}")


if __name__ == "__main__":
    main()
