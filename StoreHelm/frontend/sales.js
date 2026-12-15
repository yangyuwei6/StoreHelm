const labels = {
  revenue: "销售额", orders: "订单量", units_sold: "销售件数", average_order_value: "平均订单金额",
};
const titles = { overview: "经营概览", trend: "每日趋势", products: "畅销商品", skus: "SKU 销售明细" };

function node(tag, text = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function format(key, value) {
  if (value == null) return "—";
  if (key === "orders" || key === "units_sold") return value.toLocaleString("zh-CN");
  return "¥" + value.replace(/\B(?=(\d{3})+\.)/g, ",");
}

function overview(data) {
  const grid = node("dl");
  for (const [key, label] of Object.entries(labels)) {
    const cell = node("div");
    cell.append(node("dt", label), node("dd", format(key, data[key])));
    grid.append(cell);
  }
  return grid;
}

function trend(items, metric) {
  const plot = node("div");
  const peak = Math.max(...items.map(row => Number(row[metric])));
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 600 156");
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("aria-hidden", "true");
  const line = document.createElementNS(svg.namespaceURI, "polyline");
  const points = items.map((row, i) => {
    const x = items.length === 1 ? 300 : 6 + 588 * i / (items.length - 1);
    const y = 150 - 144 * Number(row[metric]) / (peak || 1);
    return [x, y];
  });
  line.setAttribute("points", points.join(" "));
  line.setAttribute("vector-effect", "non-scaling-stroke");
  svg.append(line);
  const marker = document.createElementNS(svg.namespaceURI, "circle");
  marker.setAttribute("r", "5");
  svg.append(marker);
  const value = node("strong");
  const slider = node("input");
  slider.type = "range";
  slider.min = 0;
  slider.max = items.length - 1;
  slider.value = slider.max;
  slider.setAttribute("aria-label", "选择日期查看" + labels[metric]);
  function select(i) {
    marker.setAttribute("cx", points[i][0]);
    marker.setAttribute("cy", points[i][1]);
    value.textContent = items[i].date + " · " + format(metric, items[i][metric]);
    slider.setAttribute("aria-valuetext", value.textContent);
  }
  slider.oninput = () => select(slider.valueAsNumber);
  select(items.length - 1);
  plot.append(value, svg);
  if (items.length > 1) plot.append(slider);
  return plot;
}

function products(data, metric) {
  const list = node("ol");
  const peak = Number(data.items[0][metric]);
  for (const row of data.items) {
    const item = node("li");
    const bar = node("span");
    bar.style.width = (peak ? 100 * Number(row[metric]) / peak : 0) + "%";
    item.append(node("b", row.name || "商品 #" + row.family_id), node("strong", format(metric, row[metric])), bar);
    list.append(item);
  }
  return list;
}

function skus(items) {
  const table = node("table");
  const head = table.createTHead().insertRow();
  for (const title of ["SKU ID", "销售件数", "销售额"]) head.append(node("th", title));
  const body = table.createTBody();
  for (const item of items) {
    const row = body.insertRow();
    row.append(node("td", item.product_id), node("td", item.units_sold), node("td", format("revenue", item.revenue)));
  }
  return table;
}

export function renderSalesCard({ component, data, metric, family_id, product_id }) {
  const card = node("article");
  card.className = "sales-card";
  const scope = family_id ? "商品 #" + family_id : product_id ? "SKU #" + product_id : "全店";
  const title = titles[component] + (["trend", "products"].includes(component) ? " · " + labels[metric] : "");
  const period = data.period.start_date + " 至 " + data.period.end_date;
  card.append(node("h3", title), node("small", component === "trend" ? scope + " · " + period : period));
  if (component === "overview") card.append(overview(data));
  else if (!data.items.length) card.append(node("p", "该时段暂无出库记录"));
  else if (component === "trend") card.append(trend(data.items, metric));
  else if (component === "products") {
    card.append(products(data, metric));
    if (data.has_more) card.append(node("small", "仅展示前 " + data.items.length + " 名"));
  } else if (component === "skus") card.append(skus(data.items));
  return card;
}
