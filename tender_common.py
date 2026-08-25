#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tender_common.py - 各省爬虫共享助手：合并写入 tender_results_input.json。

每个爬虫只更新自己省份那一段，互不覆盖，运行先后无所谓。
"""
import os, json, datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INFILE = os.path.join(BASE_DIR, "tender_results_input.json")

PROVINCE_KEYS = [
    "江苏省公共资源交易平台",
    "浙江省公共资源交易平台",
    "安徽省公共资源交易平台",
    "中国政府采购网",
    "招投标网",
]

KEYWORDS = [
    "污水处理", "管网", "清疏", "污染场地", "风险评估",
    "土壤", "地下水", "污染修复", "效果评估",
    "疏浚", "底泥", "弃土", "工程泥浆", "污泥", "河道", "清淤",
]


def match_kw(title):
    for kw in KEYWORDS:
        if kw in title:
            return kw
    return None


def _empty_payload():
    return {
        "search_date": datetime.date.today().strftime("%Y-%m-%d"),
        "search_method": "路线C·Playwright+Edge 渲染抓取（近一周，标题关键词过滤，截止日期/预算需详情页核实）",
        "results": {k: [] for k in PROVINCE_KEYS},
        "restricted_sources": [],
    }


def load_payload():
    if os.path.exists(INFILE):
        try:
            data = json.load(open(INFILE, encoding="utf-8"))
            # 保证结构完整
            data.setdefault("results", {})
            for k in PROVINCE_KEYS:
                data["results"].setdefault(k, [])
            data["search_date"] = datetime.date.today().strftime("%Y-%m-%d")
            return data
        except Exception:
            pass
    return _empty_payload()


def merge_results(province_key, rows):
    """把某省结果写回 JSON 的对应段，其余段保持不变。"""
    data = load_payload()
    data["results"][province_key] = rows
    with open(INFILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return len(rows)
