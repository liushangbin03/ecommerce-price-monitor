/**
 * 电商价格监控看板 — 前端逻辑
 *
 * 每 5 秒轮询 API，自动刷新图表和汇总数据。
 * 依赖: ECharts (CDN)
 */

const API_BASE = "http://localhost:8001";
const REFRESH_MS = 5000;

let priceChart = null;
let dropChart = null;

document.addEventListener("DOMContentLoaded", () => {
  priceChart = echarts.init(document.getElementById("priceChart"));
  dropChart = echarts.init(document.getElementById("dropChart"));

  window.addEventListener("resize", () => {
    priceChart.resize();
    dropChart.resize();
  });

  refreshAll();
  setInterval(refreshAll, REFRESH_MS);
});

// ═══════════════════════════════════════════
// 数据加载
// ═══════════════════════════════════════════

async function refreshAll() {
  try {
    const [productsRes, dropsRes] = await Promise.all([
      fetch(API_BASE + "/api/products"),
      fetch(API_BASE + "/api/drops"),
    ]);
    const productsData = await productsRes.json();
    const dropsData = await dropsRes.json();

    const products = productsData.products || [];
    const drops = dropsData.drops || [];

    updateSummary(products, drops);
    updateProductSelect(products);
    renderDropChart(drops);
    await renderPriceChart();

    document.getElementById("lastUpdate").textContent =
      productsData.last_update ? productsData.last_update.split(" ")[1] : "--:--:--";
    document.getElementById("statusDot").className = "dot online";
  } catch (err) {
    console.error("刷新失败:", err);
    document.getElementById("statusDot").className = "dot offline";
  }
}

// ═══════════════════════════════════════════
// 汇总卡片
// ═══════════════════════════════════════════

function updateSummary(products, drops) {
  document.getElementById("sumProducts").textContent = products.length;
  document.getElementById("sumDrops").textContent = drops.length + " 件";

  if (drops.length > 0) {
    document.getElementById("sumMaxDrop").textContent = drops[0].drop_pct.toFixed(1) + "%";
  } else {
    document.getElementById("sumMaxDrop").textContent = "--";
  }

  // 累计记录数从第一个商品推断
  if (products.length > 0 && products[0].history) {
    document.getElementById("sumRecords").textContent = products[0].history.length * products.length + "+";
  }
}

// ═══════════════════════════════════════════
// 商品下拉
// ═══════════════════════════════════════════

function updateProductSelect(products) {
  const select = document.getElementById("productSelect");
  const current = select.value;
  select.innerHTML = products
    .map(p => `<option value="${p.product_id}">${p.product_name}</option>`)
    .join("");
  if (products.some(p => p.product_id === current)) {
    select.value = current;
  } else if (products.length > 0) {
    select.value = products[0].product_id;
  }
}

function switchProduct() {
  renderPriceChart();
}

// ═══════════════════════════════════════════
// 价格趋势折线图（左）
// ═══════════════════════════════════════════

async function renderPriceChart() {
  const productId = document.getElementById("productSelect").value;
  if (!productId) return;

  try {
    const resp = await fetch(API_BASE + "/api/price/" + productId + "?limit=60");
    const data = await resp.json();

    const times = data.history.map(h => h.time ? h.time.split(" ")[1] : "");
    const prices = data.history.map(h => h.price);

    priceChart.setOption({
      title: {
        text: data.product_name + " — 价格趋势",
        left: "center",
        textStyle: { color: "#c9d1d9", fontSize: 14 },
      },
      tooltip: { trigger: "axis" },
      xAxis: {
        type: "category", data: times,
        axisLabel: { color: "#8b949e", fontSize: 10, rotate: 45 },
      },
      yAxis: {
        type: "value", name: "价格 (¥)",
        nameTextStyle: { color: "#8b949e" },
        axisLabel: { color: "#8b949e" },
      },
      series: [{
        name: "售价",
        type: "line",
        data: prices,
        smooth: true,
        areaStyle: { color: "rgba(88,166,255,0.12)" },
        lineStyle: { color: "#58a6ff", width: 2 },
        itemStyle: { color: "#58a6ff" },
        markLine: {
          silent: true,
          data: [{ yAxis: data.base_price, label: { formatter: "定价 ¥{c}" } }],
          lineStyle: { color: "#f85149", type: "dashed" },
          label: { color: "#f85149" },
        },
      }],
      grid: { left: 60, right: 30, top: 50, bottom: 40 },
    }, true);
  } catch (err) {
    console.error("价格图表渲染失败:", err);
  }
}

// ═══════════════════════════════════════════
// 降价排行榜柱状图（右）
// ═══════════════════════════════════════════

function renderDropChart(drops) {
  if (!drops.length) {
    dropChart.setOption({
      title: { text: "降价排行榜", left: "center", textStyle: { color: "#c9d1d9", fontSize: 14 } },
      graphic: { type: "text", left: "center", top: "center",
        style: { text: "暂无降价商品", fill: "#484f58", fontSize: 16 } },
    });
    return;
  }

  dropChart.setOption({
    title: { text: "降价排行榜", left: "center", textStyle: { color: "#c9d1d9", fontSize: 14 } },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: function(params) {
        var d = params[0];
        return d.name + "<br/>降幅: " + d.value.toFixed(1) + "%";
      },
    },
    grid: { left: 160, right: 50, top: 40, bottom: 20 },
    xAxis: {
      type: "value", name: "降幅 (%)",
      axisLabel: { color: "#8b949e", formatter: "{value}%" },
    },
    yAxis: {
      type: "category",
      data: drops.map(d => d.product_name).reverse(),
      inverse: true,
      axisLabel: { color: "#c9d1d9", fontSize: 11, width: 145, overflow: "truncate" },
    },
    series: [{
      type: "bar",
      data: drops.map(d => ({ value: d.drop_pct, itemStyle: { color: "#f85149" } })).reverse(),
      label: { show: true, position: "right", formatter: "{c}%", color: "#f85149", fontSize: 11 },
    }],
  }, true);
}
