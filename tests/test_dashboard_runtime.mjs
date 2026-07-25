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


function createRuntime() {
  const ids = [
    "dashboard-data", "product-body", "search-input", "category-select", "sort-select",
    "page-size", "result-count", "table-summary", "page-label", "prev-page", "next-page",
    "field-menu", "fields-button", "toast", "opportunity-focus", "opportunity-list",
    "hero-revenue", "hero-products", "quality-badge", "top-status", "generated-at",
    "quality-panel", "kpi-grid", "executive-summary", "brief-side", "limitations",
    "category-chart", "category-pie", "price-chart", "growth-chart", "download-top",
    "download-table", "overview", "brief", "structure", "opportunities", "products",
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
  const navLinks = ["overview", "brief", "structure", "opportunities", "products"].map(id => {
    const link = new FakeElement("a");
    link.setAttribute("href", `#${id}`);
    return link;
  });

  const model = {
    kpis: {
      product_count: 1,
      total_sales: 10,
      total_revenue: 100,
      median_price: 10,
      average_commission: 12,
      shop_count: 1,
    },
    data_quality: { status: "ready", warnings: [] },
    products: [{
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
    }],
    category_summary: [{ name: "Test", revenue: 100 }],
    price_distribution: [{ label: "$0-$20", product_count: 1 }],
    top_opportunities: [{
      product_name: "=1+1",
      shop_name: "@SUM(1)",
      category: "Test",
      sales: 10,
      sales_growth: 25,
      revenue: 100,
      opportunity_score: 90,
    }],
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
