@echo off
REM ── 招标监视自动流程（周二/周五 07:00 由任务计划触发）──
REM 1) 依次爬取江苏/浙江/安徽三省平台近一周相关公告 → 合并写入 tender_results_input.json
REM 2) 生成周报(MD+Word) → 发邮件
REM 将下面路径改为你本地的项目目录
cd /d "%~dp0"
set NODE_TLS_REJECT_UNAUTHORIZED=0

if not exist logs mkdir logs

echo [%date% %time%] ===== tender_watch 批次开始 ===== >> logs\tender_watch_bat.log

echo [%date% %time%] 爬取江苏平台（直连API） >> logs\tender_watch_bat.log
python scraper_jiangsu.py >> logs\tender_watch_bat.log 2>&1

echo [%date% %time%] 爬取浙江平台（Playwright渲染） >> logs\tender_watch_bat.log
python scraper_zhejiang.py >> logs\tender_watch_bat.log 2>&1

echo [%date% %time%] 爬取安徽平台（Playwright渲染） >> logs\tender_watch_bat.log
python scraper_anhui.py >> logs\tender_watch_bat.log 2>&1

echo [%date% %time%] 生成周报并发送邮件 >> logs\tender_watch_bat.log
python tender_search.py >> logs\tender_watch_bat.log 2>&1

echo [%date% %time%] ===== tender_watch 批次结束 ===== >> logs\tender_watch_bat.log
