(() => {
  "use strict";

  let model;
  try {
    model = JSON.parse(document.getElementById("dashboard-data").textContent);
  } catch (error) {
    const panel = document.getElementById("app-error");
    panel.hidden = false;
    document.querySelectorAll("main > section:not(#app-error)").forEach(section => { section.hidden = true; });
    console.error("TK Kanban data could not be parsed.", error);
    return;
  }
  const products = Array.isArray(model.products) ? model.products : [];
  const number = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 1 });
  const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  const compactCurrency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 1 });
  const PIE_COLORS = ["#0d5a50", "#3a8277", "#70a69d", "#a7c9c1", "#d4e5e0"];
  const SVG_NS = "http://www.w3.org/2000/svg";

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
  const safeUrl = value => /^https?:\/\//i.test(String(value || "")) ? String(value) : "";

  function renderHeader() {
    const quality = model.data_quality || {};
    const kpis = model.kpis || {};
    document.getElementById("hero-revenue").textContent = money(kpis.total_revenue);
    document.getElementById("hero-products").textContent = fmt(kpis.product_count);
    const badge = document.getElementById("quality-badge");
    const ready = quality.status === "ready";
    badge.textContent = ready ? "数据可用" : "数据需注意";
    if (!ready) badge.classList.add("warning");
    const stamp = model.rendered_at || model.generated_at || "";
    document.getElementById("generated-at").textContent = stamp ? `生成时间 · ${new Date(stamp).toLocaleString("zh-CN")}` : "";
    const warnings = Array.isArray(quality.warnings) ? quality.warnings : [];
    if (warnings.length) {
      const panel = document.getElementById("quality-panel");
      panel.hidden = false;
      panel.textContent = `数据说明：${warnings.join(" ")}`;
    }
  }

  function renderKpis() {
    const k = model.kpis || {};
    const items = [
      ["商品总数", fmt(k.product_count)],
      ["当前销量", fmt(k.total_sales)],
      ["当前销售额", money(k.total_revenue)],
      ["中位价格", finite(k.median_price) ? money(k.median_price) : "—"],
      ["平均佣金", finite(k.average_commission) ? `${fmt(k.average_commission)}%` : "—"],
      ["覆盖店铺", fmt(k.shop_count)],
    ];
    const root = document.getElementById("kpi-grid");
    root.replaceChildren();
    items.forEach(([label, value], index) => {
      const card = el("article", "kpi");
      card.style.setProperty("--i", String(index));
      card.append(el("span", "", label), el("strong", "", value));
      root.append(card);
    });
  }

  function insightCard(title, items, kind = "") {
    const card = el("article", `insight-card ${kind}`.trim());
    card.append(el("h3", "", title));
    if (typeof items === "string") {
      card.append(el("p", "", items || "暂无 Agent 洞察。"));
    } else if (Array.isArray(items) && items.length) {
      const list = el("ul");
      items.forEach(item => list.append(el("li", "", item)));
      card.append(list);
    } else {
      card.append(el("p", "", "当前没有可验证的结论。"));
    }
    return card;
  }

  function renderInsights() {
    const insights = model.insights || {};
    const root = document.getElementById("insight-grid");
    const cards = [
      insightCard("执行摘要", insights.executive_summary || "暂无 Agent 洞察。", "summary"),
      insightCard("机会信号", insights.opportunities),
      insightCard("风险提示", insights.risks, "risk"),
      insightCard("建议动作", insights.recommended_actions),
      insightCard("数据边界", insights.limitations)
    ];
    cards.forEach((card, index) => card.style.setProperty("--i", String(index)));
    root.append(...cards);
  }

  function renderBars(rootId, rows, labelKey, valueKey, formatter) {
    const root = document.getElementById(rootId);
    const usable = (rows || []).filter(row => finite(row[valueKey])).slice(0, 8);
    if (!usable.length) {
      root.append(el("div", "empty-state", "当前数据不足以生成此图。"));
      return;
    }
    const max = Math.max(...usable.map(row => Number(row[valueKey])), 1);
    usable.forEach((row, index) => {
      const line = el("div", "bar-row");
      const label = el("div", "bar-label", text(row[labelKey]));
      label.title = text(row[labelKey]);
      const track = el("div", "bar-track");
      const fill = el("div", "bar-fill");
      fill.style.setProperty("--i", String(index));
      fill.style.width = `${Math.max(1, Number(row[valueKey]) / max * 100)}%`;
      track.append(fill);
      line.append(label, track, el("div", "bar-value", formatter(row[valueKey])));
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
    return [
      `M ${outerStart.x} ${outerStart.y}`,
      `A ${outerRadius} ${outerRadius} 0 ${largeArc} 1 ${outerEnd.x} ${outerEnd.y}`,
      `L ${innerEnd.x} ${innerEnd.y}`,
      `A ${innerRadius} ${innerRadius} 0 ${largeArc} 0 ${innerStart.x} ${innerStart.y}`,
      "Z",
    ].join(" ");
  }

  function pieRows(rows) {
    const sorted = (rows || [])
      .filter(row => finite(row.revenue) && Number(row.revenue) > 0)
      .sort((a, b) => Number(b.revenue) - Number(a.revenue));
    if (sorted.length <= 5) return sorted.map(row => ({ name: text(row.name), value: Number(row.revenue) }));
    const top = sorted.slice(0, 4).map(row => ({ name: text(row.name), value: Number(row.revenue) }));
    top.push({ name: "其他", value: sorted.slice(4).reduce((sum, row) => sum + Number(row.revenue), 0) });
    return top;
  }

  function renderPie(rootId, rows) {
    const root = document.getElementById(rootId);
    const data = pieRows(rows);
    const total = data.reduce((sum, row) => sum + row.value, 0);
    if (!data.length || total <= 0) {
      root.append(el("div", "empty-state", "当前数据不足以生成此图。"));
      return;
    }

    const svg = svgEl("svg");
    svg.setAttribute("viewBox", "0 0 220 220");
    svg.setAttribute("class", "pie-svg");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "各类目销售额占比扇形图");
    let angle = 0;
    data.forEach((row, index) => {
      const sweep = row.value / total * 360;
      if (data.length === 1) {
        const circle = svgEl("circle");
        circle.setAttribute("cx", "110");
        circle.setAttribute("cy", "110");
        circle.setAttribute("r", "72");
        circle.setAttribute("fill", "none");
        circle.setAttribute("stroke", PIE_COLORS[index]);
        circle.setAttribute("stroke-width", "34");
        svg.append(circle);
      } else {
        const path = svgEl("path");
        path.setAttribute("d", donutPath(110, 110, 88, 54, angle, angle + sweep));
        path.setAttribute("fill", PIE_COLORS[index]);
        path.setAttribute("stroke", "#fbfcf9");
        path.setAttribute("stroke-width", "2");
        svg.append(path);
      }
      angle += sweep;
    });
    const totalText = svgEl("text");
    totalText.setAttribute("x", "110");
    totalText.setAttribute("y", "108");
    totalText.setAttribute("class", "pie-center-total");
    totalText.textContent = compactCurrency.format(total);
    const totalLabel = svgEl("text");
    totalLabel.setAttribute("x", "110");
    totalLabel.setAttribute("y", "126");
    totalLabel.setAttribute("class", "pie-center-label");
    totalLabel.textContent = "销售额合计";
    svg.append(totalText, totalLabel);

    const legend = el("div", "pie-legend");
    data.forEach((row, index) => {
      const line = el("div", "pie-legend-row");
      const swatch = el("span", "pie-swatch");
      swatch.style.backgroundColor = PIE_COLORS[index];
      const share = `${number.format(row.value / total * 100)}%`;
      line.append(swatch, el("span", "pie-name", row.name), el("span", "pie-value", share));
      legend.append(line);
    });
    root.append(svg, legend);
  }

  function categoryRevenueRows() {
    const grouped = new Map();
    products.forEach(product => {
      const name = text(product.category || "未分类");
      grouped.set(name, (grouped.get(name) || 0) + (Number(product.revenue) || 0));
    });
    return [...grouped.entries()].map(([name, revenue]) => ({ name, revenue }));
  }

  function renderColumns(rootId, rows, options = {}) {
    const root = document.getElementById(rootId);
    const usable = (rows || []).filter(row => finite(row.value));
    if (!usable.length) {
      root.append(el("div", "empty-state", "当前数据不足以生成此图。"));
      return;
    }
    const max = Math.max(...usable.map(row => Number(row.value)), 1);
    const plot = el("div", "column-plot");
    plot.style.setProperty("--column-count", String(usable.length));
    usable.forEach((row, index) => {
      const item = el("div", `column-item ${row.kind === "negative" ? "is-negative" : ""}`.trim());
      const barWrap = el("div", "column-bar-wrap");
      const bar = el("div", "column-bar");
      bar.style.setProperty("--i", String(index));
      bar.style.height = `${Math.max(1, Number(row.value) / max * 100)}%`;
      barWrap.append(bar);
      item.append(el("div", "column-value", options.formatter ? options.formatter(row.value) : fmt(row.value)), barWrap, el("div", "column-label", row.label));
      plot.append(item);
    });
    root.append(plot);
  }

  function growthDistribution() {
    const values = products.map(product => Number(product.sales_growth)).filter(Number.isFinite);
    return [
      { label: "≤ -20%", value: values.filter(value => value <= -20).length, kind: "negative" },
      { label: "-20%–0", value: values.filter(value => value > -20 && value < 0).length, kind: "negative" },
      { label: "0–20%", value: values.filter(value => value >= 0 && value < 20).length, kind: "positive" },
      { label: "≥ 20%", value: values.filter(value => value >= 20).length, kind: "positive" },
    ];
  }

  function renderOpportunities() {
    const root = document.getElementById("opportunity-list");
    const items = (model.top_opportunities || []).slice(0, 5);
    if (!items.length) {
      root.append(el("div", "empty-state", "没有足够数据计算机会指数。"));
      return;
    }
    items.forEach((product, index) => {
      const card = el("article", "opportunity-card");
      card.style.setProperty("--i", String(index));
      const rank = el("div", "rank");
      rank.append(el("span", "", `#${String(index + 1).padStart(2, "0")}`), el("strong", "score", fmt(product.opportunity_score)));
      card.append(rank, el("h3", "", text(product.product_name)), el("p", "", `${text(product.category)} · ${text(product.shop_name)}`));
      const stats = el("div", "card-stats");
      stats.append(el("span", "", `销量 ${fmt(product.sales)}`), el("span", "", `销售额 ${money(product.revenue)}`));
      card.append(stats);
      root.append(card);
    });
  }

  let filtered = [...products];

  function linkCell(product) {
    const cell = document.createElement("td");
    [["FastMoss", product.fastmoss_url], ["TikTok", product.tiktok_url]].forEach(([label, url]) => {
      const valid = safeUrl(url);
      if (!valid) return;
      const anchor = el("a", "table-link", label);
      anchor.href = valid;
      anchor.target = "_blank";
      anchor.rel = "noreferrer";
      cell.append(anchor);
    });
    if (!cell.childNodes.length) cell.textContent = "—";
    return cell;
  }

  function renderTable() {
    const query = document.getElementById("search-input").value.trim().toLocaleLowerCase("zh-CN");
    const category = document.getElementById("category-select").value;
    const [sortKey, direction] = document.getElementById("sort-select").value.split(":");
    filtered = products.filter(product => {
      const haystack = [product.product_name, product.shop_name, product.category].join(" ").toLocaleLowerCase("zh-CN");
      return (!query || haystack.includes(query)) && (!category || product.category === category);
    });
    filtered.sort((a, b) => {
      const av = finite(a[sortKey]) ? Number(a[sortKey]) : (direction === "asc" ? Infinity : -Infinity);
      const bv = finite(b[sortKey]) ? Number(b[sortKey]) : (direction === "asc" ? Infinity : -Infinity);
      return direction === "asc" ? av - bv : bv - av;
    });

    const body = document.getElementById("product-body");
    body.replaceChildren();
    filtered.slice(0, 200).forEach(product => {
      const row = document.createElement("tr");
      const name = el("td", "product-name", text(product.product_name));
      name.append(el("span", "shop-name", text(product.shop_name)));
      const growth = el("td", finite(product.sales_growth) && Number(product.sales_growth) < 0 ? "negative" : "positive", pct(product.sales_growth));
      row.append(
        name,
        el("td", "", text(product.category)),
        el("td", "", finite(product.price) ? money(product.price) : "—"),
        el("td", "", fmt(product.sales)),
        growth,
        el("td", "", money(product.revenue)),
        el("td", "", finite(product.commission_rate) ? `${fmt(product.commission_rate)}%` : "—"),
        el("td", "positive", fmt(product.opportunity_score)),
        linkCell(product)
      );
      body.append(row);
    });
    document.getElementById("table-count").textContent = `匹配 ${filtered.length} 条，页面显示前 ${Math.min(filtered.length, 200)} 条。`;
  }

  function setupFilters() {
    const select = document.getElementById("category-select");
    [...new Set(products.map(product => product.category).filter(Boolean))].sort((a, b) => a.localeCompare(b, "zh-CN")).forEach(category => {
      const option = document.createElement("option");
      option.value = category;
      option.textContent = category;
      select.append(option);
    });
    ["search-input", "category-select", "sort-select"].forEach(id => {
      document.getElementById(id).addEventListener(id === "search-input" ? "input" : "change", renderTable);
    });
  }

  function csvEscape(value) {
    const raw = value === null || value === undefined ? "" : String(value);
    return /[",\r\n]/.test(raw) ? `"${raw.replaceAll('"', '""')}"` : raw;
  }

  function setupDownload() {
    document.getElementById("download-button").addEventListener("click", () => {
      const fields = ["product_name", "product_id", "shop_name", "category", "price", "sales", "sales_growth", "revenue", "commission_rate", "opportunity_score", "fastmoss_url", "tiktok_url"];
      const lines = [fields.join(","), ...filtered.map(product => fields.map(field => csvEscape(product[field])).join(","))];
      const blob = new Blob(["\ufeff", lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "tk-kanban-filtered.csv";
      anchor.click();
      URL.revokeObjectURL(url);
    });
  }

  const priceRows = (model.price_distribution || []).map(row => ({ label: text(row.label), value: Number(row.product_count) || 0, kind: "positive" }));
  renderHeader();
  renderKpis();
  renderInsights();
  renderBars("category-chart", model.category_summary, "name", "revenue", money);
  renderPie("category-pie", categoryRevenueRows());
  renderColumns("price-chart", priceRows);
  renderColumns("growth-chart", growthDistribution());
  renderOpportunities();
  setupFilters();
  setupDownload();
  renderTable();
})();
