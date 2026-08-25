# Skill-tender_watch 招标信息检索与周报技能标准化流程

## 适用对象
- **市场调研分析师（艾奇）**：主责关键词检索、来源核实、结果研判与汇总撰写。
- **AI编程工程师**：负责定时任务脚本、Word生成（复用 `md2word.py`）、邮件发送脚本的开发与维护。
- **CEO调度官**：任务登记、执行结果核验、异常上报、TASK_BOARD 闭环管理。

## 技能目标
每周二、周五定时检索安澜智科主营业务相关的招标公告，自动爬取江浙皖公共资源交易平台，产出结构化 Word 周报并发送至指定邮箱，实现"爬取—过滤—汇总—转档—送达"全流程自动化闭环。

## 触发条件
- **触发时间**：每周二、周五 07:00（Windows 任务计划程序自动触发，无需人工干预）
- **前提**：当日电脑需开机在线（人工保障）
- **时限目标**：当日 09:00 前完成检索、汇总、Word生成、邮件发送全部环节
- **触发命令**：任务计划拉起 `run_tender_watch.bat`，依次执行三省爬虫再生成报告

## 一、关键词库（主营业务相关）

```
污水处理、管网、清疏、污染场地、风险评估、
土壤、地下水、污染修复、效果评估、
疏浚、底泥、弃土、工程泥浆、污泥、河道、清淤
```

> 关键词库需随业务变化定期由老板/CEO确认调整，市场调研分析师不得自行增删。

## 二、来源清单（按优先级）

| 优先级 | 平台 | 网址 | 抓取方式 | 说明 |
|---|---|---|---|---|
| 1 | 江苏省公共资源交易服务平台 | https://jsggzy.jszwfw.gov.cn | 直连官方JSON接口（urllib） | 调用 `getFullTextDataNew` API，稳定高效，无需浏览器 |
| 1 | 浙江省公共资源交易服务平台 | https://ggzy.zj.gov.cn | Playwright + 系统Edge渲染 | 近一周+关键词过滤，页面标题含日期，支持翻页 |
| 1 | 安徽省公共资源交易监管网 | https://ggzy.ah.gov.cn | Playwright + 系统Edge渲染 | `timeParam=week` 参数直接获取近一周，结果详情链接含GUID |
| 2 | 中国政府采购网 | https://ccgp.gov.cn | 手动补充（WebSearch降级） | 需登录或JS渲染复杂，暂未自动化 |

## 三、架构总览

```
run_tender_watch.bat（定时任务入口）
    ├─ scraper_jiangsu.py    → urllib直连API → merge到江苏段
    ├─ scraper_zhejiang.py   → Playwright渲染 → merge到浙江段
    ├─ scraper_anhui.py      → Playwright渲染 → merge到安徽段
    │        ↓ 共用 tender_common.py（关键词库 + merge_results）
    └─ tender_search.py      → 读 tender_results_input.json
                              → 生成 招标周报_YYYYMMDD.md + .docx
                              → 发邮件到 <收件邮箱>（在 mail_config.local.json 配置）
```

### 文件说明

| 文件 | 作用 |
|---|---|
| `tender_common.py` | 共享关键词库、`match_kw()`、`merge_results()`，各爬虫共用 |
| `scraper_jiangsu.py` | 江苏爬虫：直连 `getFullTextDataNew` JSON接口，近一周，逐关键词查询 |
| `scraper_zhejiang.py` | 浙江爬虫：Playwright渲染列表页，点击"近一周"，提取详情链接，标题过滤 |
| `scraper_anhui.py` | 安徽爬虫：Playwright渲染 `souSuo?timeParam=week` 页，提取GUID链接，标题过滤 |
| `tender_search.py` | 报告生成+邮件发送：读JSON→MD→Word→SMTP发送 |
| `tender_results_input.json` | 各省爬虫共享的中间文件，每次爬取只更新自己省份段，不覆盖其他 |
| `run_tender_watch.bat` | 批处理入口：串行调用三省爬虫→tender_search，各自写不同日志文件 |
| `md2word.py` | Markdown转Word（复用已有组件）|
| `mail_config.local.json` | SMTP配置（不进git），参考 `.template` 文件填写 |

### 日志文件

| 文件 | 内容 |
|---|---|
| `logs/tender_watch.log` | `tender_search.py` 的结构化运行日志（报告生成+邮件发送） |
| `logs/tender_watch_bat.log` | `.bat` 批处理的全量输出（三省爬虫 stdout + bat 时间戳） |

## 四、输出格式

### 报告文件名
`docs/market_research/tender_reports/招标周报_YYYYMMDD.md`
`docs/market_research/tender_reports/招标周报_YYYYMMDD.docx`

### 报告结构
1. 标题与要点摘要（总命中数、紧急项目数）
2. 一、紧急关注（7日内截止/开标）
3. 二、江苏省（按平台·类目分节）
4. 三、浙江省（按平台·类目分节）
5. 四、安徽省（按平台·类目分节）
6. 五、全国性平台（如有）
7. 六、检索说明与降级备注
8. 七、建议跟进项目（待人工研判）
9. 八、下次检索计划

### 表格字段
`标题 | 采购单位 | 平台 | 发布日期 | 截止/开标日期 | 预算 | 链接`

> 截止日期和预算字段由爬虫填"待核实（详情页核实）"，需人工进详情页确认。

## 五、检索执行步骤

### 自动执行（正常情况）
1. 任务计划于周二/周五 07:00 触发 `run_tender_watch.bat`
2. 依次运行 `scraper_jiangsu.py` → `scraper_zhejiang.py` → `scraper_anhui.py`
3. 各爬虫将结果写入 `tender_results_input.json` 对应省份段
4. 运行 `tender_search.py`：生成 MD + Word 报告，发邮件到配置的收件邮箱
5. 全流程约 3-8 分钟完成

### 手动补充/降级（爬虫失败时）
- 若某省爬虫报错，其对应段为空，报告会注明"本次检索未发现相关信息"
- 可手动运行单个爬虫补跑：`python scraper_jiangsu.py`，再重跑 `python tender_search.py`
- 若 Playwright/Edge 不可用，可手动搜索并编辑 `tender_results_input.json` 后补发报告
- 网络完全不可用时：生成"平台不可访问"告警报告并发邮件提醒

## 六、异常与降级处理

| 异常场景 | 自动应对 | 人工补救 |
|---|---|---|
| 江苏API返回异常 | 该省段为空，报告注明 | 手动补跑 `scraper_jiangsu.py` |
| Playwright/Edge启动失败 | 浙江/安徽段为空 | 检查Edge是否存在：`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe` |
| 平台页面结构改版 | 返回0条或解析错误 | 重新运行对应 `inspect_*.py` 勘探脚本，更新选择器 |
| `tender_results_input.json` 缺失 | 生成空结果告警报告并发邮件 | 补跑爬虫 |
| SMTP发送失败 | 日志记录错误 | 检查 `mail_config.local.json` 中的授权码是否过期 |
| 电脑未开机 | 任务跳过 | 手动执行批处理文件 |

## 七、硬性约束

1. **仅访问公开公告**，不登录、不绕过验证码、不使用付费接口
2. 各爬虫已加轻限速（0.5秒间隔），不对目标平台发起高频请求
3. 邮件授权码存于 `mail_config.local.json`，不进 git（已加入 `.gitignore`）
4. `tender_results_input.json` 不进 git（已加入 `.gitignore`）
5. 关键词库和目标平台变更需老板/CEO确认后由AI编程工程师修改脚本

## 八、维护与扩展

- **关键词库调整**：修改 `tender_common.py` 中的 `KEYWORDS` 列表
- **浙江/安徽类目扩展**：在 `CATEGORIES`/`TYPES` 列表中增加类型代码，参考平台URL规律
- **新增平台**：新建 `scraper_<province>.py`，复用 `tender_common.py`，在 `.bat` 中追加调用
- **详情页自动抓取**（截止日期/预算）：为各省爬虫增加第二层详情页抓取，目前标注"待核实"
