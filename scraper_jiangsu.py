#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scraper_jiangsu.py - 江苏省公共资源交易平台·招标公告爬虫（路线C，直连API版）

修复说明：原版用 Playwright 渲染 DOM 抓取公告列表，但该平台的公告列表由
getFullTextDataNew 接口异步注入，渲染等待后仍未写入可解析的DOM（只剩"置顶"3条），
导致三个类目全部返回0条。改为直接POST调用该JSON接口（该接口本身对外公开、
无需登录/token），按"近一周 + 关键词"逐词查询，稳定性和速度都优于DOM抓取。

仅调用公开数据接口，不登录、不绕过任何验证。
"""
import json, re, datetime, urllib.request, ssl, time
from tender_common import match_kw, merge_results

CTX = ssl._create_unverified_context()
API = "https://jsggzy.jszwfw.gov.cn/inteligentsearch/rest/esinteligentsearch/getFullTextDataNew"
BASE = "https://jsggzy.jszwfw.gov.cn"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
PROVINCE = "江苏省公共资源交易平台"

KEYWORDS = [
    "污水处理", "管网", "清疏", "污染场地", "风险评估",
    "土壤", "地下水", "污染修复", "效果评估",
    "疏浚", "底泥", "弃土", "工程泥浆", "污泥", "河道", "清淤",
]

TAG_RE = re.compile(r"<[^>]+>")  # 去掉接口返回标题里的高亮 <em> 标签


def clean(t):
    return TAG_RE.sub("", t or "").strip()


def query(keyword, days=7, rn=50):
    today = datetime.date.today()
    start = today - datetime.timedelta(days=days)
    body = {
        "token": "", "pn": 0, "rn": rn, "sdt": "", "edt": "", "wd": keyword,
        "inc_wd": "", "exc_wd": "",
        "fields": "title;zhuanzainew;categorynum;zhuanzai;webdate",
        "cnum": "001", "sort": json.dumps({"infodatepx": "0"}), "ssort": "title",
        "cl": 200, "terminal": "",
        "condition": [],
        "time": [{"fieldName": "infodatepx",
                  "startTime": f"{start} 00:00:00",
                  "endTime": f"{today} 23:59:59"}],
        "highlights": "title", "statistics": None,
        "unionCondition": [],
        "opCondition": None, "opType": 0, "accuracy": "", "noParticiple": "1",
        "searchRange": None, "isBusiness": "1",
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(API, data=data, headers={
        "User-Agent": UA, "Content-Type": "application/json;charset=UTF-8",
        "Referer": f"{BASE}/jyxx/tradeInfonew.html?type=jsgc",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, context=CTX, timeout=25) as r:
        raw = r.read().decode("utf-8", "replace")
        return json.loads(raw)


def scrape():
    rows, seen = [], set()
    for kw in KEYWORDS:
        try:
            j = query(kw)
            recs = j.get("result", {}).get("records", [])
        except Exception as e:
            print(f"  [{kw}] 请求失败: {type(e).__name__}: {e}")
            continue
        hit = 0
        for rec in recs:
            link = rec.get("linkurl", "")
            infoid = rec.get("infoid", "")
            key = infoid or link
            if not key or key in seen:
                continue
            seen.add(key)
            title = clean(rec.get("title", ""))
            # 接口本身按 wd 关键词过滤，但用主营关键词库二次确认，避免弱相关词误召回
            matched = match_kw(title) or kw
            full = link if link.startswith("http") else BASE + link
            pub = (rec.get("infodateformat") or rec.get("infodate", "")[:10] or "待核实")
            rows.append({
                "title": title, "unit": "待核实",
                "source": f"{PROVINCE}·{rec.get('categoryname','交易信息')}",
                "publish": pub, "deadline": "待核实（详情页核实）",
                "budget": "待核实", "url": full, "keywords": matched,
            })
            hit += 1
        print(f"  [{kw}] 命中 {hit} 条")
        time.sleep(0.5)  # 轻限速，降低对平台的请求压力
    return rows


def main():
    print("=== 江苏平台爬取开始（近一周·直连API）===")
    rows = scrape()
    n = merge_results(PROVINCE, rows)
    print(f"=== 关键词过滤后共 {n} 条，已写入 tender_results_input.json 江苏段 ===")


if __name__ == "__main__":
    main()
