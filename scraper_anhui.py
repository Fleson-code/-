#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scraper_anhui.py - 安徽省公共资源交易平台·招标公告爬虫（路线C）

用 souSuo?timeParam=week&type=<T> 搜索近一周公告，翻页抓取，本地关键词过滤。
仅读取公开公告，无需登录、无验证码。
"""
import re
from playwright.sync_api import sync_playwright
from tender_common import match_kw, merge_results

BASE = "https://ggzy.ah.gov.cn"
# type -> 中文类目名（工程建设/政府采购 的公告与结果）
TYPES = [
    ("gcjszbgg", "工程建设-招标公告"),
    ("zfcgcggg", "政府采购-采购公告"),
]
DETAIL_RE = re.compile(r"/(?:jsgc|zfcg|newDetail)")
MAX_PAGES = 12
PROVINCE = "安徽省公共资源交易平台"


def extract_page(pg):
    return pg.eval_on_selector_all("a",
        """els=>els.map(e=>({t:(e.textContent||'').replace(/\\s+/g,' ').trim(),
            h:e.getAttribute('href')||''}))
           .filter(x=>x.h.includes('newDetail') && x.t.length>=8)""")


def scrape():
    rows, seen = [], set()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, channel="msedge",
                              args=["--ignore-certificate-errors"])
        pg = b.new_context(ignore_https_errors=True, user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")).new_page()
        for typ, cat_name in TYPES:
            url = f"{BASE}/souSuo?timeParam=week&type={typ}"
            print(f"\n--- {cat_name} ({typ}) ---")
            try:
                pg.goto(url, wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(2500)
            except Exception as e:
                print(f"  打开失败，跳过：{e}")
                continue
            total = 0
            for _ in range(MAX_PAGES):
                anchors = extract_page(pg)
                hit = 0
                for a in anchors:
                    href = a["h"]
                    full = href if href.startswith("http") else BASE + href
                    key = re.search(r"guid=([0-9a-fA-F\-]+)", href)
                    dedup = key.group(1) if key else full
                    if dedup in seen:
                        continue
                    seen.add(dedup)
                    title = a["t"]
                    kw = match_kw(title)
                    if not kw:
                        continue
                    rows.append({
                        "title": title, "unit": "待核实",
                        "source": f"{PROVINCE}·{cat_name}",
                        "publish": "近一周（详情页核实具体日期）",
                        "deadline": "待核实（详情页核实）", "budget": "待核实",
                        "url": full, "keywords": kw,
                    })
                    hit += 1
                total += hit
                try:
                    nxt = pg.query_selector("a:has-text('下一页')")
                    if not nxt:
                        break
                    nxt.click()
                    pg.wait_for_timeout(1600)
                except Exception:
                    break
            print(f"  命中 {total} 条相关公告")
        b.close()
    return rows


def main():
    print("=== 安徽平台爬取开始（近一周）===")
    rows = scrape()
    n = merge_results(PROVINCE, rows)
    print(f"=== 关键词过滤后共 {n} 条，已写入 tender_results_input.json 安徽段 ===")


if __name__ == "__main__":
    main()
