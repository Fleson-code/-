# 招标信息检索与周报技能（tender_watch）

每周定时检索环保/水务相关招标公告，自动爬取江苏、浙江、安徽三省公共资源交易平台，产出结构化 Word 周报并邮件送达，实现"爬取—过滤—汇总—转档—送达"全流程自动化。

## 功能概览

- **多源爬取**：江苏（直连官方 JSON 接口）、浙江/安徽（Playwright 渲染）
- **关键词过滤**：污水处理、管网、清疏、污染场地、土壤、地下水、疏浚、底泥、清淤等
- **周报生成**：Markdown + Word（`.docx`），按省份/类目分节
- **邮件送达**：SMTP 自动发送
- **定时触发**：配合 Windows 任务计划程序，每周二/周五 07:00 运行

## 目录结构

| 文件 | 作用 |
|---|---|
| `skills/tender_watch_skill.md` | 技能标准化流程说明 |
| `tender_common.py` | 共享关键词库、`match_kw()`、`merge_results()` |
| `scraper_jiangsu.py` | 江苏爬虫：直连 API |
| `scraper_zhejiang.py` | 浙江爬虫：Playwright 渲染 |
| `scraper_anhui.py` | 安徽爬虫：Playwright 渲染 |
| `tender_search.py` | 报告生成 + 邮件发送 |
| `md2word.py` | Markdown 转 Word |
| `run_tender_watch.bat` | 批处理入口（串行调用四个脚本）|
| `mail_config.local.json.template` | SMTP 配置模板 |

## 快速开始

1. 安装依赖：

   ```bash
   pip install playwright python-docx
   playwright install
   ```

2. 配置邮箱：复制 `mail_config.local.json.template` 为 `mail_config.local.json`，填入你的 SMTP 服务器、账号和授权码。此文件已在 `.gitignore` 中，不会进入版本库。

3. 运行：

   ```bash
   python scraper_jiangsu.py
   python scraper_zhejiang.py
   python scraper_anhui.py
   python tender_search.py
   ```

   或直接执行 `run_tender_watch.bat`（Windows）。

## 硬性约束

- 仅访问公开公告，不登录、不绕过验证码、不使用付费接口
- 各爬虫已加轻限速（0.5 秒间隔），不对目标平台发起高频请求
- 邮件授权码存于本地 `mail_config.local.json`，绝不进 git

## 说明

本项目仅抓取各省公共资源交易平台的**公开**招标公告。请遵守目标网站的 robots 协议和使用条款，合理控制请求频率。
