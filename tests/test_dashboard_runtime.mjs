import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import vm from "node:vm";
import { fileURLToPath } from "node:url";


const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const canonicalSkill = path.join(repoRoot, "skills", "tk-kanban");
const legacySkill = path.join(repoRoot, ".agents", "skills", "tk-kanban");
const skillRoot = fs.existsSync(canonicalSkill) ? canonicalSkill : legacySkill;
const appSource = fs.readFileSync(
  path.join(skillRoot, "assets", "static-dashboard", "app.js"),
  "utf8",
);


class FakeClassList {
  constructor(owner) {
    this.owner = owner;
    this.names = new Set();
  }

  add(...names) {
    names.forEach(name => this.names.add(name));
    this.owner.className = [...this.names].join(" ");
  }

  remove(...names) {
    names.forEach(name => this.names.delete(name));
    this.owner.className = [...this.names].join(" ");
  }

  toggle(name, force) {
    const enabled = force === undefined ? !this.names.has(name) : Boolean(force);
    if (enabled) this.names.add(name);
    else this.names.delete(name);
    this.owner.className = [...this.names].join(" ");
    return enabled;
  }
}


class FakeElement {
  constructor(tagName = "div", id = "") {
    this.tagName = tagName.toUpperCase();
    this.id = id;
    this.children = [];
    this.childNodes = this.children;
    this.dataset = {};
    this.style = { setProperty(name, value) { this[name] = value; } };
    this.className = "";
    this.classList = new FakeClassList(this);
    this.listeners = {};
    this.attributes = {};
    this.textContent = "";
    this.hidden = false;
    this.value = "";
    this.checked = true;
    this.disabled = false;
  }

  append(...children) {
    for (const child of children) {
      if (child !== null && child !== undefined) this.children.push(child);
    }
  }

  replaceChildren(...children) {
    this.children.length = 0;
    this.append(...children);
  }

  addEventListener(type, listener) {
    this.listeners[type] = listener;
  }

  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }

  getAttribute(name) {
    return this.attributes[name] ?? null;
  }

  click() {
    this.listeners.click?.({ target: this });
  }

  dispatch(type) {
    this.listeners[type]?.({ target: this });
  }

  closest() {
    return null;
  }

  get lastElementChild() {
    return this.children.at(-1) ?? null;
  }
}


function visibleText(node) {
  if (!node) return "";
  return [node.textContent, ...node.children.map(visibleText)].filter(Boolean).join(" ");
}


function createRuntime(options = {}) {
  const ids = [
    "dashboard-data", "product-body", "search-input", "category-select", "sort-select",
    "page-size", "result-count", "table-summary", "page-label", "prev-page", "next-page",
    "field-menu", "fields-button", "toast", "opportunity-focus", "opportunity-list",
    "hero-revenue", "hero-products", "quality-badge", "top-status", "generated-at",
    "quality-panel", "actionsTitle", "actionsNote", "actionsGrid", "kpi-grid",
    "executive-summary", "brief-side", "limitations", "category-chart", "category-pie",
    "price-chart", "growth-chart", "download-top", "download-table", "overview",
    "actions", "brief", "structure", "opportunities", "products",
  ];
  const elements = new Map(ids.map(id => [id, new FakeElement("div", id)]));
  elements.get("sort-select").value = "opportunity_score:desc";
  elements.get("page-size").value = "50";
  elements.get("field-menu").hidden = true;
  elements.get("top-status").append(new FakeElement("span"), new FakeElement("span"));

  const quickButtons = ["all", "opportunity", "growth", "decline", "missing"].map(value => {
    const button = new FakeElement("button");
    button.dataset.quick = value;
    return button;
  });
  const fieldInputs = ["shop", "revenue", "commission", "links"].map(value => {
    const input = new FakeElement("input");
    input.dataset.field = value;
    return input;
  });
  const navLinks = ["overview", "actions", "brief", "structure", "opportunities", "products"].map(id => {
    const link = new FakeElement("a");
    link.setAttribute("href", `#${id}`);
    return link;
  });

  const defaultProducts = [{
    product_name: "=1+1",
    product_id: "0001",
    shop_name: "@SUM(1)",
    category: "Test",
    price: 10,
    sales: 10,
    sales_growth: 25,
    revenue: 100,
    commission_rate: 12,
    opportunity_score: 90,
    fastmoss_url: "",
    tiktok_url: "",
  }];
  const products = options.products || defaultProducts;
  const model = {
    schema_version: options.schemaVersion || 1,
    locale: options.locale,
    market: options.market,
    kpis: {
      product_count: products.length,
      total_sales: products.reduce((sum, product) => sum + Number(product.sales || 0), 0),
      total_revenue: products.reduce((sum, product) => sum + Number(product.revenue || 0), 0),
      median_price: 10,
      average_commission: 12,
      shop_count: 1,
    },
    data_quality: {
      status: options.warnings?.length ? "warning" : "ready",
      row_count: products.length,
      warnings: options.warnings || [],
    },
    products,
    category_summary: [{ name: "Test", revenue: 100 }],
    price_distribution: [{ label: "$0-$20", product_count: 1 }],
    ...(options.omitTopRankings ? {} : { top_opportunities: products }),
    insights: {
      executive_summary: "Summary.",
      opportunities: ["Opportunity A.", "Opportunity B."],
      risks: ["Risk A.", "Risk B."],
      recommended_actions: ["Action A.", "Action B."],
      limitations: ["Limitation A.", "Limitation B."],
    },
  };
  elements.get("dashboard-data").textContent = JSON.stringify(model);

  let exportedCsv = "";
  class FakeBlob {
    constructor(parts) {
      exportedCsv = parts.join("");
    }
  }

  const document = {
    getElementById(id) {
      return elements.get(id) ?? null;
    },
    createElement(tag) {
      return new FakeElement(tag);
    },
    createElementNS(_namespace, tag) {
      return new FakeElement(tag);
    },
    querySelectorAll(selector) {
      if (selector === "[data-quick]") return quickButtons;
      if (selector === "[data-field]") return fieldInputs;
      if (selector === ".nav a") return navLinks;
      return [];
    },
    addEventListener() {},
  };

  const context = {
    document,
    Blob: FakeBlob,
    URL: {
      createObjectURL() { return "blob:test"; },
      revokeObjectURL() {},
    },
    IntersectionObserver: class {
      observe() {}
    },
    setTimeout() { return 1; },
    clearTimeout() {},
    console,
  };
  vm.runInNewContext(appSource, context, { filename: "app.js" });
  return { elements, getExportedCsv: () => exportedCsv };
}


test("renders every supplied insight item", () => {
  const runtime = createRuntime();
  const text = visibleText(runtime.elements.get("brief-side"));
  for (const expected of [
    "Opportunity A.", "Opportunity B.",
    "Risk A.", "Risk B.",
    "Action A.", "Action B.",
  ]) {
    assert.match(text, new RegExp(expected.replace(".", "\\.")));
  }
});


test("neutralizes spreadsheet formulas in CSV exports", () => {
  const runtime = createRuntime();
  runtime.elements.get("download-top").click();
  const csv = runtime.getExportedCsv();
  assert.match(csv, /^'=1\+1,/m);
  assert.match(csv, /,'@SUM\(1\),/);
});


const structuredWarning = {
  code: "partial_fields",
  fields: [
    { field: "category", available_count: 1, missing_count: 2 },
    { field: "commission_rate", available_count: 2, missing_count: 1 },
  ],
  ranking_fields: ["commission_rate"],
};


test("renders structured quality warnings in Chinese by default", () => {
  const runtime = createRuntime({ warnings: [structuredWarning] });
  const warning = runtime.elements.get("quality-panel").textContent;
  assert.equal(
    warning,
    "数据说明：分类缺失 2 条，佣金比例缺失 1 条；排名按可用值计算。",
  );
  assert.doesNotMatch(warning, /Some metrics|partially missing/i);
});


test("renders structured quality warnings in English only for an English locale", () => {
  const runtime = createRuntime({ locale: "en-US", warnings: [structuredWarning] });
  assert.equal(
    runtime.elements.get("quality-panel").textContent,
    "Data notes: Category is missing in 2 rows; Commission rate is missing in 1 row. Rankings use available values only.",
  );
});


test("localizes the known legacy English warning in a Chinese dashboard", () => {
  const runtime = createRuntime({
    warnings: ["Some metrics are partially missing; rankings use available values only."],
  });
  assert.equal(
    runtime.elements.get("quality-panel").textContent,
    "数据说明：部分字段存在缺失；排名按可用值计算。",
  );
});


test("exports the complete filtered dataset in the selected stable sort order", () => {
  const products = [
    { product_name: "Beta", product_id: "2", shop_name: "Shop B", category: "Test", price: 20, sales: 2, sales_growth: 5, revenue: 200, commission_rate: 10, opportunity_score: 70 },
    { product_name: "Alpha", product_id: "1", shop_name: "Shop A", category: "Test", price: 30, sales: 3, sales_growth: 10, revenue: 300, commission_rate: 20, opportunity_score: 80 },
    { product_name: "Missing", product_id: "3", shop_name: "Shop C", category: "Test", price: null, sales: 1, sales_growth: null, revenue: null, commission_rate: null, opportunity_score: 60 },
  ];
  const runtime = createRuntime({ products });
  const sort = runtime.elements.get("sort-select");

  sort.value = "revenue:asc";
  sort.dispatch("change");
  runtime.elements.get("download-top").click();
  assert.deepEqual(
    runtime.getExportedCsv().split("\r\n").slice(1).map(line => line.split(",")[0]),
    ["Beta", "Alpha", "Missing"],
  );

  sort.value = "revenue:desc";
  sort.dispatch("change");
  runtime.elements.get("download-top").click();
  assert.deepEqual(
    runtime.getExportedCsv().split("\r\n").slice(1).map(line => line.split(",")[0]),
    ["Alpha", "Beta", "Missing"],
  );

  sort.value = "product_name:desc";
  sort.dispatch("change");
  runtime.elements.get("download-top").click();
  assert.deepEqual(
    runtime.getExportedCsv().split("\r\n").slice(1).map(line => line.split(",")[0]),
    ["Missing", "Beta", "Alpha"],
  );
});


test("derives opportunity rankings from schema v2 products and formats source currency", () => {
  const products = [
    { product_name: "Second", product_id: "2", shop_name: "Shop", category: "Test", price: 20, sales: 2, sales_growth: 5, revenue: 200, commission_rate: 10, opportunity_score: 70 },
    { product_name: "First", product_id: "1", shop_name: "Shop", category: "Test", price_min: 17.2, price_max: 22.5, price: 19.85, price_basis: "range_midpoint", sales: 3, sales_growth: 10, revenue: 300, commission_rate: 20, opportunity_score: 90 },
  ];
  const runtime = createRuntime({
    schemaVersion: 2,
    omitTopRankings: true,
    market: { currency: "EUR" },
    products,
  });
  assert.match(runtime.elements.get("hero-revenue").textContent, /€|EUR/);
  assert.match(visibleText(runtime.elements.get("opportunity-focus")), /First/);
  assert.equal(runtime.elements.get("opportunity-list").children.length, 1);
  assert.match(visibleText(runtime.elements.get("product-body")), /€17\.20–€22\.50|17,20\s*€–22,50\s*€/);
});


test("renders Top 3 Today's Actions cards in Chinese and English", () => {
  const products = [
    { product_name: "Third", product_id: "3", shop_name: "Shop", category: "Test", price: 30, sales: 3, sales_growth: 5, revenue: 300, commission_rate: 10, opportunity_score: 70 },
    { product_name: "First", product_id: "1", shop_name: "Shop", category: "Test", price: 10, sales: 10, sales_growth: 25, revenue: 100, commission_rate: 12, opportunity_score: 90 },
    { product_name: "Second", product_id: "2", shop_name: "Shop", category: "Test", price: 20, sales: 2, sales_growth: 5, revenue: 200, commission_rate: 20, opportunity_score: 80 },
    { product_name: "Fourth", product_id: "4", shop_name: "Shop", category: "Test", price: 40, sales: 1, sales_growth: -5, revenue: 50, commission_rate: 5, opportunity_score: 60 },
  ];

  for (const locale of ["zh-CN", "en-US"]) {
    const runtime = createRuntime({ locale, products });
    const grid = runtime.elements.get("actionsGrid");
    assert.equal(grid.children.length, 3, `${locale}: actionsGrid should render exactly 3 cards`);
    const text = visibleText(grid);
    assert.match(text, /First/);
    assert.match(text, /Second/);
    assert.match(text, /Third/);
    assert.doesNotMatch(text, /Fourth/);

    if (locale === "zh-CN") {
      assert.match(runtime.elements.get("actionsTitle").textContent, /今日行动/);
      assert.match(runtime.elements.get("actionsNote").textContent, /转化率/);
      assert.match(text, /单位收入/);
    } else {
      assert.match(runtime.elements.get("actionsTitle").textContent, /Today's Actions/);
      assert.match(runtime.elements.get("actionsNote").textContent, /conversion rate/i);
      assert.match(text, /Unit revenue/);
    }
  }
});
