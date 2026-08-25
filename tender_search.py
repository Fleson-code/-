#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tender_search.py - 招标信息检索与周报生成（招标监视技能核心脚本）

用法：python tender_search.py [--dry-run]
  --dry-run  仅生成报告，不发送邮件

依赖：Python 3 标准库（无需安装第三方包）
邮件配置：读取 mail_config.local.json（不进 Git）
"""
import sys, os, json, datetime, smtplib, ssl, time
from email.message import EmailMessage
from email.utils import formatdate

# ------------------------------------------------------------------
# 路径配置
# ------------------------------------------------------------------
BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
MD2WORD   = os.path.join(BASE_DIR, "md2word.py")
OUT_DIR   = os.path.join(BASE_DIR, "docs", "market_research", "tender_reports")
MAIL_CONF = os.path.join(BASE_DIR, "mail_config.local.json")
LOG_FILE  = os.path.join(BASE_DIR, "logs", "tender_watch.log")
SKILL_SOP = os.path.join(BASE_DIR, ".claude", "skills", "tender_watch_skill.md")

# ------------------------------------------------------------------
# 关键词库（与 SOP 保持一致，SOP 为准，脚本保持同步）
# ------------------------------------------------------------------
KEYWORDS = [
    "污水处理", "管网清疏", "污染场地调查", "风险评估",
    "土壤-地下水污染调查", "土壤污染修复", "效果评估",
    "疏浚底泥", "弃土", "工程泥浆", "污泥处理",
]
REGIONS = ["江苏", "浙江", "安徽"]
PROCUREMENT_TYPES = [
    "招标公告", "招标计划", "公开招标", "竞争性磋商",
    "竞争性谈判", "中标候选人公示",
]

# ------------------------------------------------------------------
# 来源清单（与 SOP 保持一致）
# ------------------------------------------------------------------
SOURCES = [
    {"name": "江苏省公共资源交易平台", "url": "https://jsggzy.jszwfw.gov.cn", "priority": 1},
    {"name": "浙江省公共资源交易平台", "url": "https://ggzy.zj.gov.cn/",        "priority": 1},
    {"name": "安徽省公共资源交易平台", "url": "https://ggzy.ah.gov.cn/",        "priority": 1},
    {"name": "中国政府采购网",          "url": "https://www.ccgp.gov.cn",        "priority": 2},
    {"name": "招投标网",                "url": "https://www.infobidding.com",    "priority": 2},
]

# ------------------------------------------------------------------
# 日志工具
# ------------------------------------------------------------------
def log(msg):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

# ------------------------------------------------------------------
# 邮件配置加载
# ------------------------------------------------------------------
def load_mail_config():
    if not os.path.exists(MAIL_CONF):
        raise FileNotFoundError(
            f"邮件配置文件不存在：{MAIL_CONF}\n"
            "请参照 mail_config.local.json.template 手动创建，填入 smtp_password 授权码。"
        )
    with open(MAIL_CONF, encoding="utf-8") as f:
        cfg = json.load(f)
    required = ["smtp_host", "smtp_port", "smtp_user", "smtp_password", "to_address"]
    for k in required:
        if not cfg.get(k):
            raise ValueError(f"mail_config.local.json 缺少必填项：{k}")
    return cfg

def build_report_md(date_str, results_by_source, restricted_sources):
    """results_by_source: dict[platform_name -> list[dict]] 每条有 title/unit/publish/deadline/budget/url/keywords
       restricted_sources: list[str] 本次无法访问的平台名
    """
    lines = []
    lines.append(f"# 安澜智科·招标信息检索周报（{date_str}）\n")

    # ---- 摘要 ----
    total = sum(len(v) for v in results_by_source.values())
    urgent = [r for items in results_by_source.values() for r in items if _is_urgent(r.get("deadline", ""))]
    restrict_note = f"以下平台本次未能检索：{'、'.join(restricted_sources)}。" if restricted_sources else "所有目标平台均已完成检索。"
    method_note = _load_method_note()
    lines.append("## 本周要点摘要\n")
    lines.append(f"本周共命中相关招标信息 **{total}** 条，其中 7 日内截止/开标的紧急项目 **{len(urgent)}** 条。{restrict_note}\n")
    if method_note:
        lines.append(f"> 检索方式说明：{method_note}\n")

    # ---- 紧急项 ----
    lines.append("## 一、紧急关注（7日内截止/开标）\n")
    if urgent:
        lines.append("| 标题 | 采购单位 | 平台 | 发布日期 | 截止/开标日期 | 预算 | 链接 |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in sorted(urgent, key=lambda x: x.get("deadline", "")):
            lines.append(_row(r))
    else:
        lines.append("本周无 7 日内截止项目。\n")

    # ---- 按省/平台分组 ----
    def map_section(src):
        if src.startswith("江苏"):
            return "## 二、江苏省"
        if src.startswith("浙江"):
            return "## 三、浙江省"
        if src.startswith("安徽"):
            return "## 四、安徽省"
        return "## 五、全国性平台"

    section_items = {}
    for src, items in results_by_source.items():
        sec = map_section(src)
        section_items.setdefault(sec, []).extend(items)

    section_order = ["## 二、江苏省", "## 三、浙江省", "## 四、安徽省", "## 五、全国性平台"]
    for sec in section_order:
        items = section_items.get(sec, [])
        lines.append(f"\n{sec}\n")
        if items:
            lines.append("| 标题 | 采购单位 | 平台 | 发布日期 | 截止/开标日期 | 预算 | 链接 |")
            lines.append("|---|---|---|---|---|---|---|")
            for r in sorted(items, key=lambda x: x.get("deadline", "") or ""):
                lines.append(_row(r))
        else:
            lines.append("本次检索未发现相关招标信息。\n")

    # ---- 受限说明 ----
    lines.append("\n## 六、检索受限说明\n")
    if restricted_sources:
        for src in restricted_sources:
            lines.append(f"- **{src}**：本次无法访问，已如实标注，相关数据缺失。")
    else:
        lines.append("本次无检索受限情况，所有目标平台均已完成检索。\n")

    # ---- 免责声明 ----
    lines.append("\n## 七、免责声明\n")
    lines.append("本报告为 AI 辅助检索汇总的内部草稿，信息来源已标注，"
                 "招标截止时间等关键信息需人工二次核实后方可用于决策，禁止直接作为投标依据。\n")
    return "\n".join(lines)


def _load_method_note():
    try:
        f = os.path.join(BASE_DIR, "tender_results_input.json")
        if os.path.exists(f):
            return json.load(open(f, encoding="utf-8")).get("search_method", "")
    except Exception:
        pass
    return ""


def _is_urgent(deadline_str):
    if not deadline_str:
        return False
    try:
        d = datetime.datetime.strptime(deadline_str[:10], "%Y-%m-%d").date()
        return (d - datetime.date.today()).days <= 7
    except Exception:
        return False


def _row(r):
    cols = [r.get("title",""), r.get("unit",""), r.get("source",""),
            r.get("publish",""), r.get("deadline",""),
            r.get("budget","") or "未公开",
            r.get("url","")]
    return "| " + " | ".join(c.replace("|","｜") for c in cols) + " |"
def send_email(cfg, subject, body_text, attachment_path):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg["smtp_user"]
    msg["To"] = cfg["to_address"]
    msg["Date"] = formatdate(localtime=True)
    msg.set_content(body_text)
    # 附件
    if attachment_path and os.path.exists(attachment_path):
        with open(attachment_path, "rb") as f:
            data = f.read()
        fname = os.path.basename(attachment_path)
        msg.add_attachment(data, maintype="application",
                           subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
                           filename=fname)
    port = int(cfg.get("smtp_port", 465))
    host = cfg["smtp_host"]
    user = cfg["smtp_user"]
    pwd  = cfg["smtp_password"]
    if port == 465:
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, context=ctx) as s:
            s.login(user, pwd)
            s.send_message(msg)
    else:  # 587 STARTTLS
        with smtplib.SMTP(host, port) as s:
            s.ehlo(); s.starttls(); s.ehlo()
            s.login(user, pwd)
            s.send_message(msg)


def main():
    dry_run = "--dry-run" in sys.argv
    today = datetime.date.today()
    date_str = today.strftime("%Y-%m-%d")
    weekday = today.strftime("%A")  # for log
    log(f"=== tender_watch 启动 | {date_str} ({weekday}) | dry_run={dry_run} ===")

    os.makedirs(OUT_DIR, exist_ok=True)

    # ---- 检索阶段：此脚本本身不联网抓取，
    #      联网检索由市场调研分析师（Claude Agent）执行并将 results 写入临时 JSON，
    #      脚本从 results_input.json 读入（Agent 负责生成该文件），
    #      若文件不存在则生成"未收到检索结果"告警报告。 ----
    results_file = os.path.join(BASE_DIR, "tender_results_input.json")
    restricted_sources = []
    results_by_source = {}

    if os.path.exists(results_file):
        try:
            with open(results_file, encoding="utf-8") as f:
                payload = json.load(f)
            results_by_source = payload.get("results", {})
            restricted_sources = payload.get("restricted_sources", [])
            log(f"读入检索结果：{sum(len(v) for v in results_by_source.values())} 条，受限平台：{restricted_sources}")
        except Exception as e:
            log(f"[ERROR] 读取检索结果文件失败：{e}")
            restricted_sources = [s["name"] for s in SOURCES]
    else:
        log("[WARN] 未找到 tender_results_input.json，生成空结果告警报告。")
        restricted_sources = [s["name"] for s in SOURCES]

    # ---- 生成 Markdown 报告 ----
    md_text = build_report_md(date_str, results_by_source, restricted_sources)
    md_path = os.path.join(OUT_DIR, f"招标周报_{today.strftime('%Y%m%d')}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_text)
    log(f"Markdown 报告已生成：{md_path}")

    # ---- 转 Word ----
    docx_path = md_path.replace(".md", ".docx")
    try:
        import subprocess
        r = subprocess.run(
            ["python", MD2WORD, md_path, docx_path],
            capture_output=True, text=True, timeout=60
        )
        if r.returncode == 0:
            log(f"Word 报告已生成：{docx_path}")
        else:
            log(f"[WARN] md2word 转换失败（returncode={r.returncode}）：{r.stderr.strip()}")
            docx_path = None
    except Exception as e:
        log(f"[WARN] md2word 转换异常：{e}；将以 Markdown 作为临时交付。")
        docx_path = None

    # ---- 发邮件 ----
    if dry_run:
        log("[dry-run] 跳过邮件发送。报告已生成，请手动查阅。")
        return

    try:
        cfg = load_mail_config()
    except Exception as e:
        log(f"[ERROR] 无法加载邮件配置：{e}")
        log("[ACTION REQUIRED] 请检查 mail_config.local.json 并手动发送报告。")
        return

    total = sum(len(v) for v in results_by_source.values())
    subject = f"安澜智科招标周报 {date_str}（共{total}条）"
    body = (f"您好，\n\n本周（{date_str}）招标信息检索周报已生成，共命中 {total} 条相关信息。\n"
            f"受限平台：{'、'.join(restricted_sources) if restricted_sources else '无'}\n\n"
            f"详情请见附件。\n\n本邮件由自动化脚本发送，报告为AI辅助草稿，关键信息请人工二次核实。")
    attach = docx_path if docx_path and os.path.exists(docx_path) else md_path

    for attempt in range(2):
        try:
            send_email(cfg, subject, body, attach)
            log(f"邮件发送成功 -> {cfg['to_address']}")
            break
        except Exception as e:
            log(f"[ERROR] 邮件发送失败（第{attempt+1}次）：{e}")
            if attempt == 0:
                log("等待 30 秒后重试…")
                time.sleep(30)
            else:
                log("[ACTION REQUIRED] 邮件发送两次均失败，请手动发送报告，并在 TASK_BOARD 标注异常。")

    log(f"=== tender_watch 结束 | {datetime.datetime.now().strftime('%H:%M:%S')} ===\n")


if __name__ == "__main__":
    main()
