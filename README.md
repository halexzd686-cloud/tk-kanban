# TK Kanban

<p align="center">
  <strong>把跨境电商表格，变成可验证、可分享、可离线运行的数据看板。</strong>
</p>

<p align="center">
  面向 Agent Skills 生态的开源工作流，支持从 CSV/XLSX 检查、规范化和指标计算，
  一路生成带经营洞察的静态 HTML 仪表盘。
</p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="#产品预览">产品预览</a> ·
  <a href="#工作原理">工作原理</a> ·
  <a href="#开发与测试">开发与测试</a>
</p>

![TK Kanban 仪表盘总览](docs/media/dashboard-overview.png)

## 为什么选择 TK Kanban

TK Kanban 不是通用 BI 平台，也不是依赖在线服务的报表生成器。它是一套可安装的
Agent Skill：让 Agent 按照明确、可审计的单次读取管线处理跨境商品导出，并交付一个可以直接
双击打开的自包含 HTML 看板。

| 能力 | 说明 |
| --- | --- |
| 自动适配导出表 | 检查列名、编码、市场、币种和数字格式，兼容 TikTok Shop、FastMoss、Amazon、Shopee 及相似 CSV/XLSX |
| 确定性指标 | 销售额、销量、增长率与机会指数由本地脚本计算，计算口径透明 |
| 证据驱动洞察 | Agent 基于已生成的数据模型撰写摘要、机会、风险与行动建议 |
| 完全离线交付 | 输出原生 HTML、CSS 和 JavaScript，不依赖服务端、CDN 或远程 API |
| 安全处理 | 源文件只读，商品 ID 按字符串保留，不把凭证或无关本地数据写入产物 |

## 产品预览

### 一眼掌握经营盘面

总览将销售额、销量、平均折扣、商品数量等核心指标放在首屏，并明确数据范围与更新时间，
适合快速判断样本规模和整体表现。

### 看清结构，而不只看总数

商品数据图覆盖品类营收、营收占比、价格带和销售增长分布。所有图表都来自同一份规范化
模型，避免页面各区域使用不同口径。

![TK Kanban 商品数据图](docs/media/dashboard-structure.png)

### 从洞察下钻到商品

商品工作台支持搜索、筛选、排序和 CSV 导出，并将机会指数与原始经营指标放在同一张表中，
便于核对 Agent 建议背后的数据证据。

![TK Kanban 商品工作台](docs/media/dashboard-workbench.png)

## 快速开始

### 1. 安装 Skill

```bash
npx skills add halexzd686-cloud/tk-kanban
```

安装工具会把 Skill 放入对应 Agent 的目标目录；本仓库始终以
`skills/tk-kanban` 作为唯一源码来源。

### 2. 交给 Agent

在 Claude Code、Codex 或其他兼容 Agent 中直接描述目标并提供导出文件：

> 帮我把这份 TikTok Shop 商品导出做成离线看板，并指出最值得关注的机会和风险。

### 3. 打开交付物

```text
dashboard/
└── index.html
```

`index.html` 已内嵌数据、样式和脚本，直接打开即可浏览和分享，无需启动服务器。检查报告、
规范化 CSV 和模型 JSON 只在调试模式下生成。

## 工作原理

```mermaid
flowchart LR
    A["CSV / XLSX"] --> B["读取一次并识别市场格式"]
    B --> C["内存规范化与指标计算"]
    C --> D["渲染单文件看板"]
    D --> E["完整性校验"]
    C -. 可选增强 .-> F["紧凑分析摘要与 Agent 洞察"]
```

| 阶段 | 脚本 / 产物 | 责任 |
| --- | --- | --- |
| 默认构建 | `build_dashboard.py` | 单次读取、市场适配、内存规范化、指标、渲染和校验 |
| 市场适配 | `market_adapter.py` | 识别国家、币种、小数/千分位、单位、日期和价格范围 |
| 可选洞察 | Agent + 紧凑 analysis brief | 形成可追溯的摘要、机会、风险和行动 |
| 调试工具 | 原 inspect/normalize/metrics/render 脚本 | 按需生成中间产物或排查单个阶段 |

## 设计原则

- **唯一来源**：仓库只维护 `skills/tk-kanban`，不并行维护 `.agents` 或 `.claude` 副本。
- **先建模，后表达**：脚本负责确定性计算，Agent 负责基于证据的解释。
- **快路径优先**：默认读取一次源表并只交付一个 HTML；中间文件和 Agent 洞察按需启用。
- **尊重来源市场**：保留源币种，不隐式换汇；歧义格式允许显式覆盖。
- **修复模板，不修补产物**：发现页面缺陷时修改 Skill 内的模板或脚本，再重新渲染。
- **不编造缺失信息**：不推断未提供的历史趋势、市场规模、因果关系或经营口径。
- **离线优先**：看板不发起远程请求，也不要求用户安装前端依赖。

## 项目结构

```text
tk-kanban/
├── skills/
│   └── tk-kanban/
│       ├── SKILL.md
│       ├── agents/
│       ├── assets/
│       ├── references/
│       └── scripts/
└── tests/
```

## 开发与测试

运行完整回归测试：

```bash
python -m unittest discover -s tests -p "test_*.py" -v
node --test tests/test_dashboard_runtime.mjs
```

CSV 快路径仅依赖 Python 标准库；XLSX 支持需要 `openpyxl`。前端运行时测试仅依赖 Node.js 内置测试能力。

## 运行要求

- Python 3.10+
- Node.js（仅开发和前端回归测试需要）
- 支持 Agent Skills 的 Agent 运行环境

## 参与贡献

欢迎提交问题报告与改进建议。若修改数据管线或仪表盘模板，请同时补充对应回归测试，并确保
生成的看板仍可通过 `file://` 直接运行。

## License

MIT
