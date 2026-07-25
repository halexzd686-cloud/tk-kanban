# TK Kanban

> 跨境电商产品数据看板 — 一个开放的 Agent Skill，将 CSV/XLSX 导出转化为可离线分享的静态 HTML 仪表盘。

## 快速安装

```bash
npx skills add halexzd686-cloud/tk-kanban
```

安装后，在 Claude Code、Codex 或其他兼容 Agent 的对话中直接说：

> "帮我把这个 TikTok Shop 导出做成看板"

Skill 会自动接管数据处理、指标计算、图表渲染和洞察生成的全流程。

## 功能亮点

- **零配置数据接入** — 支持 TikTok Shop、FastMoss、Amazon、Shopee 等主流跨境平台的 CSV/XLSX 导出，自动识别列映射并适配格式变化。
- **透明指标计算** — 销售额、销量、增长率、机会指数等 KPI 全部基于确定性算法，不依赖外部 API 或 AI 臆测。
- **证据驱动的 Agent 洞察** — 执行摘要、机会点、风险提示、推荐行动均由 Agent 基于数据模型产出，每条结论可追溯。
- **离线便携看板** — 最终产出 `index.html` + `app.js` + `styles.css` 三个文件，通过 `file://` 直接打开，无需服务器、无需 CDN、无需安装依赖。
- **数据安全** — 源文件只读、产品 ID 保持字符串精度、凭证不入版，适合生产环境使用。

## 工作流程

```text
CSV/XLSX 导出
    │
    ▼
inspect_source.py     → 列识别、格式诊断
    │
    ▼
normalize_products.py → 规范化 CSV + 处理报告
    │
    ▼
build_dashboard_metrics.py → dashboard-model.json
    │
    ▼
Agent 分析            → insights.json（执行摘要、机会、风险、行动建议）
    │
    ▼
render_dashboard.py   → 静态仪表盘（index.html + app.js + styles.css）
    │
    ▼
validate_dashboard.py → 完整性校验
```

## 输出示例

生成的看板包含：

- **概览卡片** — 总销售额、总销量、平均折扣、产品数量等关键 KPI
- **品类营收排行** — 横向柱状图，零基线起算
- **品类营收占比** — 环形图，Top 4 品类 + "其他"
- **价格带分布** — 产品数量按价格区间的柱状图
- **销售增长分布** — 正/负增长区间的分布图
- **产品明细表** — 可排序、带机会指数标识
- **Agent 洞察面板** — 执行摘要、机会、风险、推荐行动、数据局限性

## 适用平台

| 平台 | 支持状态 | 备注 |
|------|---------|------|
| TikTok Shop | ✅ | 包含 FastMoss 导出格式 |
| Amazon | ✅ | |
| Shopee | ✅ | |
| 其他 CSV/XLSX | ✅ | 自动列映射适配 |

## 依赖

- Python 3.10+
- 支持 Agent Skills 的运行时环境

无需额外安装 Python 包 — 脚本仅使用标准库。

## 项目结构

```text
tk-kanban/
├── skills/
│   └── tk-kanban/                   # 唯一 Skill 来源
│       ├── SKILL.md                 # Skill 定义与完整工作流
│       ├── agents/openai.yaml       # 可选界面元数据
│       ├── scripts/
│       │   ├── _shared.py           # 共享工具函数
│       │   ├── inspect_source.py    # 源文件检测与列映射
│       │   ├── normalize_products.py
│       │   ├── build_dashboard_metrics.py
│       │   ├── render_dashboard.py
│       │   └── validate_dashboard.py
│       ├── references/
│       └── assets/
│           └── static-dashboard/
│               ├── index.html
│               ├── app.js
│               └── styles.css
└── tests/                            # 仓库结构、管线与前端行为回归测试
```

`.agents/` 与 `.claude/` 是安装工具面向不同 Agent 创建的目标目录，不作为本仓库的源代码目录。

## 测试

测试只使用 Python 和 Node.js 标准库：

```bash
python -m unittest discover -s tests -p "test_*.py" -v
node --test tests/test_dashboard_runtime.mjs
```

## 安全规则

- 源文件不会被覆盖
- 产品 ID 保持字符串精度，不经过浮点转换
- 不编造缺失指标、因果推论或市场级判断
- 机会排名标记为"机会指数"而非"AI 评分"
- 不暴露 API 密钥、令牌或凭证
- 看板完全离线运行，无远程请求

## License

MIT
