(() => {
  "use strict";

  const model = JSON.parse(document.getElementById("dashboard-data").textContent);
  const products = Array.isArray(model.products) ? model.products : [];
  const locale = /^en(?:-|$)/i.test(String(model.locale || "")) ? "en-US" : "zh-CN";
  const copy = {
    "zh-CN": {
      qualityPrefix: "数据说明：",
      fieldLabels: {
        price: "价格", sales: "销量", revenue: "销售额", sales_growth: "销量增长率",
        commission_rate: "佣金比例", category: "分类", shop_name: "店铺名称",
      },
      missingField: (label, count) => `${label}缺失 ${count} 条（无可用值）`,
      partialField: (label, count) => `${label}缺失 ${count} 条`,
      rankingNote: "排名按可用值计算。",
      legacyPartial: "部分字段存在缺失；排名按可用值计算。",
      priceRange: count => `${count} 条价格范围按区间中点参与汇总。`,
      actionsKicker: "TODAY'S ACTIONS",
      actionsTitle: "今日行动",
      actionsNote: "按机会指数排序，并以销量增长与销售额打破平局，从当前样本选出前 3 个可跟进商品。源表未提供转化率字段，因此排序仅使用已验证的代理指标。",
      actionsEmpty: "当前数据不足以计算今日行动。",
      actionTag: "今日跟进",
      metaSeparator: " · ",
      proxyLabels: {
        opportunity_score: "机会指数",
        sales_growth: "销量增长",
        commission_rate: "佣金比例",
        unit_revenue: "单位收入",
        sales: "销量",
      },
      actionRationale: {
        growth: value => `销量环比 ${value}，增长动量明显`,
        commission: value => `佣金比例 ${value}，回报空间较高`,
        unitRevenue: value => `单位收入 ${value}，单件贡献较高`,
        sales: value => `当前销量 ${value} 件`,
        fallback: "机会指数处于当前样本前列。",
      },
      actionRationaleSeparator: "；",
      conversionNote: "源表未提供转化率字段，本次排序仅使用可用代理指标。",
    },
    "en-US": {
      qualityPrefix: "Data notes: ",
      fieldLabels: {
        price: "Price", sales: "Sales", revenue: "Revenue", sales_growth: "Sales growth",
        commission_rate: "Commission rate", category: "Category", shop_name: "Shop name",
      },
      missingField: (label, count) => `${label} is unavailable (${count} missing ${count === 1 ? "row" : "rows"})`,
      partialField: (label, count) => `${label} is missing in ${count} ${count === 1 ? "row" : "rows"}`,
      rankingNote: "Rankings use available values only.",
      legacyPartial: "Some fields are partially missing; rankings use available values only.",
      priceRange: count => `${count} price ${count === 1 ? "range uses" : "ranges use"} the midpoint for aggregates.`,
      actionsKicker: "TODAY'S ACTIONS",
      actionsTitle: "Today's Actions",
      actionsNote: "Top 3 follow-up products are selected from the current sample by opportunity score, with sales growth and revenue as deterministic tie-breakers. The source table does not include conversion rate, so ranking uses verified proxy signals only.",
      actionsEmpty: "Not enough data to compute today's actions.",
      actionTag: "Follow up today",
      metaSeparator: " · ",
      proxyLabels: {
        opportunity_score: "Opportunity",
        sales_growth: "Growth",
        commission_rate: "Commission",
        unit_revenue: "Unit revenue",
        sales: "Sales",
      },
      actionRationale: {
        growth: value => `Sales growth ${value} shows clear momentum`,
        commission: value => `Commission rate ${value} offers a favorable return`,
        unitRevenue: value => `Unit revenue ${value} supports per-unit contribution`,
        sales: value => `Current sales volume is ${value} units`,
        fallback: "Opportunity score leads the current sample.",
      },
      actionRationaleSeparator: ". ",
      conversionNote: "Conversion rate is not present in the source table; this ranking uses available proxy signals only.",
    },
  }[locale];
  const market = model.market && typeof model.market === "object" ? model.market : {};
  const currencyCode = /^[A-Z]{3}$/.test(String(market.currency || "")) ? String(market.currency) : "USD";
  const number = new Intl.NumberFormat(locale, { maximumFractionDigits: 1 });
  const currency = new Intl.NumberFormat(locale, { style: "currency", currency: currencyCode, maximumFractionDigits: currencyCode === "JPY" ? 0 : 2 });
  const compactCurrency = new Intl.NumberFormat(locale, { style: "currency", currency: currencyCode, notation: "compact", maximumFractionDigits: 2 });
  const SVG_NS = "http://www.w3.org/2000/svg";
  const PIE_COLORS = ["#0d574e", "#166f63", "#6d9f96", "#9dc1b9", "#d1e2dd"];
  const NUMERIC_SORT_FIELDS = new Set(["price", "sales", "sales_growth", "revenue", "commission_rate", "opportunity_score"]);
  const state = { page: 1, pageSize: 50, quick: "all", selectedOpportunity: 0, columns: { shop: true, revenue: true, commission: true, links: true } };

  const elements = {
    body: document.getElementById("product-body"), search: document.getElementById("search-input"), category: document.getElementById("category-select"),
    sort: document.getElementById("sort-select"), pageSize: document.getElementById("page-size"), resultCount: document.getElementById("result-count"),
    tableSummary: document.getElementById("table-summary"), pageLabel: document.getElementById("page-label"), prev: document.getElementById("prev-page"),
    next: document.getElementById("next-page"), fieldMenu: document.getElementById("field-menu"), fieldsButton: document.getElementById("fields-button"),
    toast: document.getElementById("toast"), opportunityFocus: document.getElementById("opportunity-focus"), opportunityList: document.getElementById("opportunity-list"),
    actionsTitle: document.getElementById("actionsTitle"), actionsNote: document.getElementById("actionsNote"), actionsGrid: document.getElementById("actionsGrid")
  };

  const el = (tag, className, content) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined && content !== null) node.textContent = content;
    return node;
  };
  const svgEl = tag => document.createElementNS(SVG_NS, tag);
  const finite = value => value !== null && value !== "" && Number.isFinite(Number(value));
  const fmt = value => finite(value) ? number.format(Number(value)) : "—";
  const money = value => finite(value) ? currency.format(Number(value)) : "—";
  const pct = value => finite(value) ? `${Number(value) > 0 ? "+" : ""}${number.format(Number(value))}%` : "—";
  const text = value => value === null || value === undefined || value === "" ? "—" : String(value);
  const productPrice = product => product?.price_basis === "range_midpoint" && finite(product.price_min) && finite(product.price_max)
    ? `${money(product.price_min)}–${money(product.price_max)}`
    : money(product?.price);
  const safeUrl = value => /^https?:\/\//i.test(String(value || "")) ? String(value) : "";

  function formatQualityWarning(warning) {
    if (typeof warning === "string") {
      if (warning === "Some metrics are partially missing; rankings use available values only.") return copy.legacyPartial;
      const legacyMissing = warning.match(/^No usable values for ([a-z_]+)\.$/);
      if (legacyMissing) {
        const field = legacyMissing[1];
        return copy.missingField(copy.fieldLabels[field] || field, Number(model.data_quality?.row_count) || products.length);
      }
      return warning;
    }
    if (!warning || typeof warning !== "object") return "";
    if (warning.code === "price_range_midpoint") return copy.priceRange(Number(warning.count) || 0);
    const fields = Array.isArray(warning.fields) ? warning.fields : [];
    const formatter = warning.code === "missing_fields" ? copy.missingField : copy.partialField;
    const details = fields.map(item => {
      const field = String(item?.field || "");
      return formatter(copy.fieldLabels[field] || field, Number(item?.missing_count) || 0);
    }).filter(Boolean);
    const rankingFields = Array.isArray(warning.ranking_fields) ? warning.ranking_fields : [];
    return `${details.join(locale === "zh-CN" ? "，" : "; ")}${rankingFields.length ? `${locale === "zh-CN" ? "；" : ". "}${copy.rankingNote}` : locale === "zh-CN" ? "。" : "."}`;
  }

  function showToast(message) {
    elements.toast.textContent = message;
    elements.toast.classList.add("show");
    clearTimeout(showToast.timer);
    showToast.timer = setTimeout(() => elements.toast.classList.remove("show"), 2400);
  }

  function renderHeader() {
    const quality = model.data_quality || {};
    const kpis = model.kpis || {};
    document.getElementById("hero-revenue").textContent = money(kpis.total_revenue);
    document.getElementById("hero-products").textContent = fmt(kpis.product_count);
    const ready = quality.status === "ready";
    const badge = document.getElementById("quality-badge");
    badge.textContent = ready ? "可用" : "需注意";
    badge.classList.add(ready ? "quality-ready" : "quality-warning");
    const topStatus = document.getElementById("top-status");
    topStatus.lastElementChild.textContent = `${fmt(kpis.product_count)} 条数据${ready ? "可用" : "需注意"}`;
    if (!ready) topStatus.classList.add("warning");
    const stamp = model.rendered_at || model.generated_at || "";
    document.getElementById("generated-at").textContent = stamp ? `生成时间 · ${new Date(stamp).toLocaleString(locale)} · 本地离线看板` : "本地离线看板";
    const warnings = Array.isArray(quality.warnings) ? quality.warnings : [];
    if (warnings.length) {
      const panel = document.getElementById("quality-panel");
      panel.hidden = false;
      panel.textContent = `${copy.qualityPrefix}${warnings.map(formatQualityWarning).filter(Boolean).join(" ")}`;
    }
  }

  function renderKpis() {
    const k = model.kpis || {};
    const items = [
      { label: "当前销量", value: fmt(k.total_sales), context: "当前样本汇总", main: true },
      { label: "销售额", value: money(k.total_revenue), context: "不含市场外推", main: true },
      { label: "商品总数", value: fmt(k.product_count), context: "完整数据集" },
      { label: "中位价格", value: money(k.median_price), context: "当前样本价格中位数" },
      { label: "平均佣金", value: finite(k.average_commission) ? `${fmt(k.average_commission)}%` : "—", context: "按可用佣金字段计算" },
      { label: "覆盖店铺", value: fmt(k.shop_count), context: "去重店铺数量" }
    ];
    const root = document.getElementById("kpi-grid");
    root.replaceChildren();
    items.forEach(item => {
      const card = el("article", `metric${item.main ? " main" : ""}`);
      card.append(el("div", "metric-label", item.label), el("div", "metric-value", item.value), el("div", "metric-context", item.context));
      root.append(card);
    });
  }

  function selectTodayActions(products) {
    const numeric = value => (finite(value) ? Number(value) : null);
    const compare = (a, b) => {
      for (const key of ["opportunity_score", "sales_growth", "revenue"]) {
        const left = numeric(a[key]);
        const right = numeric(b[key]);
        if (left !== right) {
          if (left === null) return 1;
          if (right === null) return -1;
          return right - left;
        }
      }
      return String(a.product_id || "").localeCompare(String(b.product_id || ""), locale, { numeric: true, sensitivity: "base" })
        || String(a.product_name || "").localeCompare(String(b.product_name || ""), locale, { numeric: true, sensitivity: "base" });
    };
    return products.filter(product => finite(product.opportunity_score)).sort(compare).slice(0, 3);
  }

  function renderTodayActions() {
    const picks = selectTodayActions(products);
    elements.actionsTitle.textContent = copy.actionsTitle;
    elements.actionsNote.textContent = copy.actionsNote;
    elements.actionsGrid.replaceChildren();
    if (!picks.length) {
      elements.actionsGrid.append(el("div", "empty-state", copy.actionsEmpty));
      return;
    }
    picks.forEach((product, index) => {
      const unitRevenue = finite(product.sales) && Number(product.sales) > 0 && finite(product.revenue)
        ? Number(product.revenue) / Number(product.sales)
        : null;
      const card = el("article", "action-card");
      const head = el("div", "action-head");
      head.append(el("span", "rank-badge", `#${index + 1}`), el("span", "action-tag", copy.actionTag));
      const name = el("h3", "action-name", text(product.product_name));
      const meta = el("div", "action-meta", `${text(product.category)}${copy.metaSeparator}${text(product.shop_name)}`);
      const chips = el("div", "action-chips");
      const chip = (label, value) => {
        const node = el("span", "action-chip");
        node.append(el("span", "action-chip-label", label), el("strong", "", value));
        return node;
      };
      chips.append(chip(copy.proxyLabels.opportunity_score, fmt(product.opportunity_score)));
      if (finite(product.sales_growth)) chips.append(chip(copy.proxyLabels.sales_growth, pct(product.sales_growth)));
      if (finite(product.commission_rate)) chips.append(chip(copy.proxyLabels.commission_rate, `${fmt(product.commission_rate)}%`));
      if (unitRevenue !== null) chips.append(chip(copy.proxyLabels.unit_revenue, money(unitRevenue)));
      if (finite(product.sales)) chips.append(chip(copy.proxyLabels.sales, fmt(product.sales)));
      const rationale = el("p", "action-rationale");
      const parts = [];
      if (finite(product.sales_growth)) parts.push(copy.actionRationale.growth(pct(product.sales_growth)));
      if (finite(product.commission_rate)) parts.push(copy.actionRationale.commission(`${fmt(product.commission_rate)}%`));
      if (unitRevenue !== null) parts.push(copy.actionRationale.unitRevenue(money(unitRevenue)));
      if (finite(product.sales)) parts.push(copy.actionRationale.sales(fmt(product.sales)));
      if (!parts.length) parts.push(copy.actionRationale.fallback);
      rationale.textContent = parts.join(copy.actionRationaleSeparator);
      card.append(head, name, meta, chips, rationale, el("div", "action-data-note", copy.conversionNote));
      elements.actionsGrid.append(card);
    });
  }

  function insightItems(value, fallback) {
    return Array.isArray(value) && value.length ? value : [fallback];
  }

  function renderInsights() {
    const insights = model.insights || {};
    document.getElementById("executive-summary").textContent = insights.executive_summary || "当前没有可验证的经营结论。";
    const groups = [
      ["机会信号", insightItems(insights.opportunities, "当前没有明确的机会信号。")],
      ["风险提示", insightItems(insights.risks, "当前没有明确的风险提示。")],
      ["建议动作", insightItems(insights.recommended_actions, "建议先复核数据完整性，再决定下一步动作。")]
    ];
    const side = document.getElementById("brief-side");
    side.replaceChildren();
    groups.forEach(([title, items]) => {
      const item = el("article", "brief-item");
      const head = el("div", "brief-item-head");
      head.append(el("span", "brief-marker"), el("span", "", title));
      const list = el("ul", "brief-list");
      items.forEach(content => list.append(el("li", "", content)));
      item.append(head, list);
      side.append(item);
    });
    if (Array.isArray(insights.limitations) && insights.limitations.length) {
      const limitations = document.getElementById("limitations");
      limitations.hidden = false;
      limitations.textContent = `数据边界：${insights.limitations.join("；")}`;
    }
  }

  function renderBars(rootId, rows, labelKey, valueKey, formatter) {
    const root = document.getElementById(rootId);
    root.replaceChildren();
    const usable = (rows || []).filter(row => finite(row[valueKey])).sort((a, b) => Number(b[valueKey]) - Number(a[valueKey])).slice(0, 6);
    if (!usable.length) { root.append(el("div", "empty-state", "当前数据不足以生成此图。")); return; }
    const max = Math.max(...usable.map(row => Number(row[valueKey])), 1);
    usable.forEach(row => {
      const line = el("div", "bar-row");
      const label = el("span", "bar-label", text(row[labelKey]));
      label.title = text(row[labelKey]);
      const track = el("span", "bar-track");
      const fill = el("span", "bar-fill");
      fill.style.width = `${Math.max(1, Number(row[valueKey]) / max * 100)}%`;
      track.append(fill);
      line.append(label, track, el("span", "bar-value", formatter(row[valueKey])));
      root.append(line);
    });
  }

  function polar(cx, cy, radius, degrees) {
    const radians = (degrees - 90) * Math.PI / 180;
    return { x: cx + radius * Math.cos(radians), y: cy + radius * Math.sin(radians) };
  }

  function donutPath(cx, cy, outerRadius, innerRadius, startAngle, endAngle) {
    const outerStart = polar(cx, cy, outerRadius, startAngle);
    const outerEnd = polar(cx, cy, outerRadius, endAngle);
    const innerEnd = polar(cx, cy, innerRadius, endAngle);
    const innerStart = polar(cx, cy, innerRadius, startAngle);
    const largeArc = endAngle - startAngle > 180 ? 1 : 0;
    return [`M ${outerStart.x} ${outerStart.y}`, `A ${outerRadius} ${outerRadius} 0 ${largeArc} 1 ${outerEnd.x} ${outerEnd.y}`, `L ${innerEnd.x} ${innerEnd.y}`, `A ${innerRadius} ${innerRadius} 0 ${largeArc} 0 ${innerStart.x} ${innerStart.y}`, "Z"].join(" ");
  }

  function pieRows(rows) {
    const sorted = (rows || []).filter(row => finite(row.revenue) && Number(row.revenue) > 0).sort((a, b) => Number(b.revenue) - Number(a.revenue));
    if (sorted.length <= 5) return sorted.map(row => ({ name: text(row.name), value: Number(row.revenue) }));
    const top = sorted.slice(0, 4).map(row => ({ name: text(row.name), value: Number(row.revenue) }));
    top.push({ name: "其他", value: sorted.slice(4).reduce((sum, row) => sum + Number(row.revenue), 0) });
    return top;
  }

  function renderPie(rootId, rows) {
    const root = document.getElementById(rootId);
    root.replaceChildren();
    const data = pieRows(rows);
    const total = data.reduce((sum, row) => sum + row.value, 0);
    if (!data.length || total <= 0) { root.append(el("div", "empty-state", "当前数据不足以生成此图。")); return; }
    const svg = svgEl("svg");
    svg.setAttribute("viewBox", "0 0 220 220"); svg.setAttribute("class", "donut-svg"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", "各类目销售额占比环形图");
    let angle = 0;
    data.forEach((row, index) => {
      const sweep = row.value / total * 360;
      if (data.length === 1) {
        const circle = svgEl("circle");
        [["cx", "110"], ["cy", "110"], ["r", "78"], ["fill", "none"], ["stroke", PIE_COLORS[index]], ["stroke-width", "38"]].forEach(([name, value]) => circle.setAttribute(name, value));
        svg.append(circle);
      } else {
        const path = svgEl("path");
        path.setAttribute("d", donutPath(110, 110, 96, 58, angle, angle + sweep)); path.setAttribute("fill", PIE_COLORS[index]); path.setAttribute("stroke", "#fbfcf8"); path.setAttribute("stroke-width", "1"); svg.append(path);
      }
      angle += sweep;
    });
    const totalText = svgEl("text"); totalText.setAttribute("x", "110"); totalText.setAttribute("y", "108"); totalText.setAttribute("class", "donut-total"); totalText.textContent = compactCurrency.format(total);
    const totalLabel = svgEl("text"); totalLabel.setAttribute("x", "110"); totalLabel.setAttribute("y", "128"); totalLabel.setAttribute("class", "donut-label"); totalLabel.textContent = "销售额合计"; svg.append(totalText, totalLabel);
    const legend = el("div", "legend");
    data.forEach((row, index) => {
      const line = el("div", "legend-row");
      const dot = el("span", "legend-dot"); dot.style.backgroundColor = PIE_COLORS[index];
      line.append(dot, el("span", "legend-name", row.name), el("strong", "legend-value", `${number.format(row.value / total * 100)}%`)); legend.append(line);
    });
    root.append(svg, legend);
  }

  function renderColumns(rootId, rows) {
    const root = document.getElementById(rootId);
    root.replaceChildren();
    const usable = (rows || []).filter(row => finite(row.value));
    if (!usable.length) { root.append(el("div", "empty-state", "当前数据不足以生成此图。")); return; }
    const max = Math.max(...usable.map(row => Number(row.value)), 1);
    const plot = el("div", "column-plot"); plot.style.setProperty("--column-count", String(usable.length));
    usable.forEach(row => {
      const item = el("div", `column-item${row.kind === "negative" ? " is-negative" : ""}`);
      const barWrap = el("div", "column-bar-wrap"); const bar = el("div", "column-bar"); bar.style.height = `${Math.max(1, Number(row.value) / max * 100)}%`; barWrap.append(bar);
      item.append(el("div", "column-value", fmt(row.value)), barWrap, el("div", "column-label", row.label)); plot.append(item);
    });
    root.append(plot);
  }

  function growthDistribution() {
    const values = products.map(product => product.sales_growth).filter(finite).map(Number);
    return [
      { label: "≤ -20%", value: values.filter(value => value <= -20).length, kind: "negative" },
      { label: "-20%–0", value: values.filter(value => value > -20 && value < 0).length, kind: "negative" },
      { label: "0–20%", value: values.filter(value => value >= 0 && value < 20).length, kind: "positive" },
      { label: "≥ 20%", value: values.filter(value => value >= 20).length, kind: "positive" }
    ];
  }

  const opportunities = (Array.isArray(model.top_opportunities) ? model.top_opportunities : products)
    .filter(product => finite(product.opportunity_score))
    .sort((a, b) => Number(b.opportunity_score) - Number(a.opportunity_score))
    .slice(0, 6);

  function renderOpportunity(selectedIndex = 0) {
    if (!opportunities.length) {
      elements.opportunityFocus.replaceChildren(el("div", "empty-state", "没有足够数据计算机会指数。"));
      elements.opportunityList.replaceChildren(); return;
    }
    state.selectedOpportunity = Math.max(0, Math.min(selectedIndex, opportunities.length - 1));
    const selected = opportunities[state.selectedOpportunity];
    const top = el("div", "section-title-row"); top.append(el("span", "brief-index", "OPPORTUNITY FOCUS"), el("span", "rank-badge", `#${String(state.selectedOpportunity + 1).padStart(2, "0")}`));
    const bottom = el("div", "focus-bottom");
    const score = el("div", "focus-score"); score.append(el("strong", "", fmt(selected.opportunity_score)), el("span", "", "机会指数 / 数据集内排序"));
    const stats = el("div", "focus-stats");
    [["销量", fmt(selected.sales)], ["增长", pct(selected.sales_growth)], ["销售额", money(selected.revenue)]].forEach(([label, value]) => { const item = el("div", "focus-stat"); item.append(el("span", "", label), el("strong", "", value)); stats.append(item); });
    bottom.append(score, stats);
    elements.opportunityFocus.replaceChildren(top, el("div", "focus-category", `${text(selected.category)} · ${text(selected.shop_name)}`), el("div", "focus-name", text(selected.product_name)), bottom);
    elements.opportunityList.replaceChildren();
    opportunities.forEach((product, index) => {
      if (index === state.selectedOpportunity) return;
      const button = el("button", `opportunity-row${index === state.selectedOpportunity ? " active" : ""}`); button.type = "button"; button.dataset.opportunity = String(index);
      const detail = el("span"); detail.append(el("span", "opportunity-name", text(product.product_name)), el("span", "opportunity-shop", text(product.shop_name)));
      button.append(el("span", "rank", String(index + 1).padStart(2, "0")), detail, el("span", "opportunity-score", fmt(product.opportunity_score))); elements.opportunityList.append(button);
    });
  }

  const scoreValues = products.map(product => Number(product.opportunity_score)).filter(Number.isFinite).sort((a, b) => a - b);
  const opportunityCutoff = scoreValues.length ? scoreValues[Math.floor((scoreValues.length - 1) * .8)] : Infinity;
  const hasMissing = product => [product.price, product.sales, product.sales_growth, product.revenue, product.commission_rate].some(value => !finite(value));

  function compareProducts(a, b, key, direction) {
    const aValue = a[key];
    const bValue = b[key];
    const aPresent = NUMERIC_SORT_FIELDS.has(key) ? finite(aValue) : text(aValue) !== "—";
    const bPresent = NUMERIC_SORT_FIELDS.has(key) ? finite(bValue) : text(bValue) !== "—";
    if (aPresent !== bPresent) return aPresent ? -1 : 1;

    let comparison = 0;
    if (aPresent && bPresent) {
      comparison = NUMERIC_SORT_FIELDS.has(key)
        ? Number(aValue) - Number(bValue)
        : String(aValue).localeCompare(String(bValue), locale, { numeric: true, sensitivity: "base" });
      if (direction === "desc") comparison *= -1;
    }
    if (comparison) return comparison;

    const nameComparison = String(a.product_name || "").localeCompare(String(b.product_name || ""), locale, { numeric: true, sensitivity: "base" });
    if (nameComparison) return nameComparison;
    return String(a.product_id || "").localeCompare(String(b.product_id || ""), locale, { numeric: true, sensitivity: "base" });
  }

  function getFiltered() {
    const query = elements.search.value.trim().toLocaleLowerCase(locale);
    let rows = products.filter(product => {
      const haystack = [product.product_name, product.product_id, product.shop_name, product.category].join(" ").toLocaleLowerCase(locale);
      const matchesQuery = !query || haystack.includes(query);
      const matchesCategory = !elements.category.value || product.category === elements.category.value;
      const matchesQuick = state.quick === "all" || (state.quick === "opportunity" && finite(product.opportunity_score) && Number(product.opportunity_score) >= opportunityCutoff) || (state.quick === "growth" && finite(product.sales_growth) && Number(product.sales_growth) >= 20) || (state.quick === "decline" && finite(product.sales_growth) && Number(product.sales_growth) < 0) || (state.quick === "missing" && hasMissing(product));
      return matchesQuery && matchesCategory && matchesQuick;
    });
    const [key, direction] = elements.sort.value.split(":");
    rows.sort((a, b) => compareProducts(a, b, key, direction));
    return rows;
  }

  function linkCell(product) {
    const cell = el("td", "field-links"); cell.dataset.column = "links";
    [["FastMoss", product.fastmoss_url], ["TikTok", product.tiktok_url]].forEach(([label, url]) => {
      const valid = safeUrl(url); if (!valid) return;
      const anchor = el("a", "table-link", label); anchor.href = valid; anchor.target = "_blank"; anchor.rel = "noreferrer"; cell.append(anchor);
    });
    if (!cell.childNodes.length) cell.append(el("span", "missing", "—"));
    return cell;
  }

  function dataCell(content, className = "", column = "") {
    const cell = el("td", className, content); if (column) { cell.dataset.column = column; cell.classList.add(`field-${column}`); } return cell;
  }

  function renderTable() {
    const rows = getFiltered();
    const pages = Math.max(1, Math.ceil(rows.length / state.pageSize)); state.page = Math.min(state.page, pages);
    const start = (state.page - 1) * state.pageSize; const visible = rows.slice(start, start + state.pageSize);
    elements.body.replaceChildren();
    if (!visible.length) {
      const row = document.createElement("tr"); const cell = document.createElement("td"); cell.colSpan = 10; cell.append(el("div", "empty-state", "没有匹配的商品，请调整筛选条件。")); row.append(cell); elements.body.append(row);
    } else {
      visible.forEach((product, index) => {
        const row = document.createElement("tr");
        const productCell = document.createElement("td");
        const primary = el("div", "product-primary");
        const detail = el("span"); detail.append(el("div", "product-name", text(product.product_name)), el("div", "product-id", text(product.product_id)));
        primary.append(el("span", "product-index", String(start + index + 1).padStart(3, "0")), detail); productCell.append(primary);
        const growthClass = finite(product.sales_growth) && Number(product.sales_growth) < 0 ? "numeric negative" : "numeric positive";
        row.append(productCell, dataCell(text(product.shop_name), "field-shop", "shop"), dataCell(text(product.category)), dataCell(productPrice(product), "numeric"), dataCell(fmt(product.sales), "numeric"), dataCell(pct(product.sales_growth), growthClass), dataCell(money(product.revenue), "numeric field-revenue", "revenue"), dataCell(finite(product.commission_rate) ? `${fmt(product.commission_rate)}%` : "—", `numeric field-commission${finite(product.commission_rate) ? "" : " missing"}`, "commission"), dataCell(fmt(product.opportunity_score), "numeric score-cell"), linkCell(product));
        elements.body.append(row);
      });
    }
    const from = rows.length ? start + 1 : 0; const to = Math.min(start + state.pageSize, rows.length);
    elements.resultCount.textContent = `完整数据 ${products.length} 条 · 当前匹配 ${rows.length} 条`;
    elements.tableSummary.textContent = `显示 ${from}–${to}，共 ${rows.length} 条`;
    elements.pageLabel.textContent = `第 ${state.page} / ${pages} 页`;
    elements.prev.disabled = state.page <= 1; elements.next.disabled = state.page >= pages;
    applyColumns();
  }

  function applyColumns() {
    Object.entries(state.columns).forEach(([name, visible]) => document.querySelectorAll(`[data-column="${name}"], .field-${name}`).forEach(node => { node.style.display = visible ? "" : "none"; }));
  }

  function csvEscape(value) {
    const raw = value === null || value === undefined ? "" : String(value);
    const safe = typeof value === "string" && /^[\t\r ]*[=+\-@]/.test(raw) ? `'${raw}` : raw;
    return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
  }

  function downloadCsv() {
    const rows = getFiltered();
    const fields = ["product_name", "product_id", "shop_name", "category", "price", "price_min", "price_max", "price_basis", "sales", "sales_growth", "revenue", "commission_rate", "opportunity_score", "fastmoss_url", "tiktok_url"];
    const lines = [fields.join(","), ...rows.map(row => fields.map(field => csvEscape(row[field])).join(","))];
    const url = URL.createObjectURL(new Blob(["\ufeff", lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a"); anchor.href = url; anchor.download = "tk-kanban-filtered.csv"; anchor.click(); URL.revokeObjectURL(url); showToast(`已导出 ${rows.length} 条筛选结果`);
  }

  function setupInteractions() {
    [...new Set(products.map(product => product.category).filter(Boolean))].sort((a, b) => a.localeCompare(b, locale)).forEach(category => { const option = document.createElement("option"); option.value = category; option.textContent = category; elements.category.append(option); });
    [elements.search, elements.category, elements.sort].forEach(control => control.addEventListener(control === elements.search ? "input" : "change", () => { state.page = 1; renderTable(); }));
    elements.pageSize.addEventListener("change", () => { state.pageSize = Number(elements.pageSize.value); state.page = 1; renderTable(); });
    elements.prev.addEventListener("click", () => { if (state.page > 1) { state.page -= 1; renderTable(); } });
    elements.next.addEventListener("click", () => { const pages = Math.ceil(getFiltered().length / state.pageSize); if (state.page < pages) { state.page += 1; renderTable(); } });
    document.querySelectorAll("[data-quick]").forEach(button => button.addEventListener("click", () => { state.quick = button.dataset.quick; state.page = 1; document.querySelectorAll("[data-quick]").forEach(item => item.classList.toggle("active", item === button)); renderTable(); }));
    elements.fieldsButton.addEventListener("click", () => { const open = elements.fieldMenu.hidden; elements.fieldMenu.hidden = !open; elements.fieldsButton.setAttribute("aria-expanded", String(open)); });
    document.querySelectorAll("[data-field]").forEach(input => input.addEventListener("change", () => { state.columns[input.dataset.field] = input.checked; applyColumns(); }));
    document.addEventListener("click", event => { if (!event.target.closest(".popover")) { elements.fieldMenu.hidden = true; elements.fieldsButton.setAttribute("aria-expanded", "false"); } });
    elements.opportunityList.addEventListener("click", event => { const button = event.target.closest("[data-opportunity]"); if (button) renderOpportunity(Number(button.dataset.opportunity)); });
    [document.getElementById("download-top"), document.getElementById("download-table")].forEach(button => button.addEventListener("click", downloadCsv));
    const navLinks = [...document.querySelectorAll(".nav a")];
    const observer = new IntersectionObserver(entries => entries.forEach(entry => { if (entry.isIntersecting) navLinks.forEach(link => link.classList.toggle("active", link.getAttribute("href") === `#${entry.target.id}`)); }), { rootMargin: "-30% 0px -60%", threshold: 0 });
    ["overview", "actions", "brief", "structure", "opportunities", "products"].forEach(id => observer.observe(document.getElementById(id)));
  }

  const priceRows = (model.price_distribution || []).map(row => ({ label: text(row.label), value: Number(row.product_count) || 0, kind: "positive" }));
  renderHeader(); renderKpis(); renderTodayActions(); renderInsights(); renderBars("category-chart", model.category_summary, "name", "revenue", money); renderPie("category-pie", model.category_summary); renderColumns("price-chart", priceRows); renderColumns("growth-chart", growthDistribution()); renderOpportunity(); setupInteractions(); renderTable();
})();
