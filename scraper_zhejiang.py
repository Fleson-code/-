#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scraper_zhejiang.py - 浙江省公共资源交易平台·招标公告爬虫（路线C 首个跑通版）

流程：Playwright 驱动系统 Edge → 打开公告列表 → 设"近一周" → 翻页抓取全部公告
      → 清洗标题 → 本地按主营关键词过滤 → 写入 tender_results_input.json 的浙江段。
仅读取公开公告，无需登录、无验证码。
"""
import re
from playwright.sync_api import sync_playwright
from tender_common import match_kw, merge_results

BASE = "https://ggzy.zj.gov.cn"
PROVINCE = "浙江省公共资源交易平台"
# (类目名, 列表URL)
CATEGORIES = [
    ("工程建设-交易公告", BASE + "/jyxxgk/002001/002001001/list.html"),
    ("政府采购-采购公告", BASE + "/jyxxgk/002002/002002001/list.html"),
]
DETAIL_RE = re.compile(r"/\d{8}/[0-9a-fA-F\-]{8,}\.html")
MAX_PAGES = 15


def clean_title(t):
    return re.sub(r"\s+", " ", t).strip()


def extract_page(pg):
    return pg.eval_on_selector_all("a",
        """els=>els.map(e=>({t:(e.textContent||'').trim(),
            h:e.getAttribute('href')||''}))
           .filter(x=>/\\/\\d{8}\\/[0-9a-fA-F-]{8,}\\.html/.test(x.h))""")


def scrape():
    results, seen = [], set()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, channel="msedge",
                              args=["--ignore-certificate-errors"])
        pg = b.new_context(ignore_https_errors=True, user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")).new_page()

        for cat_name, url in CATEGORIES:
            print(f"\n--- 类目：{cat_name} ---")
            try:
                pg.goto(url, wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(2200)
            except Exception as e:
                print(f"  打开失败，跳过：{e}")
                continue
            try:
                pg.click("text=近一周", timeout=5000)
                pg.wait_for_timeout(1500)
            except Exception as e:
                print(f"  [warn] 近一周筛选失败（用默认）：{e}")

            total_cat = 0
            for page_no in range(1, MAX_PAGES + 1):
                anchors = extract_page(pg)
                page_hit = 0
                for a in anchors:
                    href = a["h"]
                    full = href if href.startswith("http") else BASE + href
                    if full in seen:
                        continue
                    seen.add(full)
                    title = clean_title(a["t"])
                    kw = match_kw(title)
                    if not kw:
                        continue
                    m = re.search(r"/(\d{8})/", href)
                    d = m.group(1) if m else ""
                    pub = f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else "待核实"
                    results.append({
                        "title": title, "unit": "待核实",
                        "source": f"{PROVINCE}·{cat_name}",
                        "publish": pub, "deadline": "待核实（详情页核实）",
                        "budget": "待核实", "url": full, "keywords": kw,
                    })
                    page_hit += 1
                total_cat += page_hit
                # 翻下一页
                try:
                    nxt = pg.query_selector("a:has-text('下一页')")
                    if not nxt:
                        break
                    nxt.click()
                    pg.wait_for_timeout(1600)
                except Exception:
                    break
            print(f"  该类目命中 {total_cat} 条相关公告")
        b.close()
    return results


def main():
    print("=== 浙江平台爬取开始（近一周·工程建设+政府采购）===")
    rows = scrape()
    n = merge_results(PROVINCE, rows)
    print(f"\n=== 关键词过滤后共 {n} 条，已写入 tender_results_input.json 浙江段 ===")


if __name__ == "__main__":
    main()
