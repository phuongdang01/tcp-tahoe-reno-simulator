const form = document.querySelector("#simulation-form");
const scenarioInput = document.querySelector("#scenario");
const runButton = document.querySelector("#run-button");
const errorBox = document.querySelector("#form-error");
const eventBody = document.querySelector("#events-body");
const moreButton = document.querySelector("#more-events");
const eventCount = document.querySelector("#event-count");
const chart = document.querySelector("#cwnd-chart");

const EVENT_LABELS = {
  send: "Gửi gói",
  retransmit: "Truyền lại",
  data_loss: "Mất DATA",
  data_received: "DATA đến",
  ack_loss: "Mất ACK",
  ack: "ACK mới",
  dup_ack: "ACK lặp",
  fast_retransmit: "Fast Retransmit",
  timeout: "Timeout",
  complete: "Hoàn tất",
};

let allEvents = [];
let visibleEvents = 30;

scenarioInput.addEventListener("change", () => {
  document.querySelector("#random-options").hidden = scenarioInput.value !== "random";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.hidden = true;
  runButton.disabled = true;
  runButton.firstElementChild.textContent = "Đang mô phỏng…";

  const data = Object.fromEntries(new FormData(form).entries());
  for (const key of ["packet_count", "seed", "one_way_delay_ms", "rto_ms", "initial_cwnd", "initial_ssthresh"]) {
    data[key] = Number(data[key]);
  }
  data.data_loss_probability = Number(data.data_loss_probability);
  data.ack_loss_probability = Number(data.ack_loss_probability);

  try {
    const response = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const payload = await response.json();
    if (!response.ok) {
      const detail = payload.detail;
      throw new Error(Array.isArray(detail) ? detail.map((item) => item.msg).join("; ") : detail || "Không chạy được mô phỏng.");
    }
    renderResults(payload.results);
  } catch (error) {
    errorBox.textContent = error.message || "Không kết nối được API mô phỏng.";
    errorBox.hidden = false;
  } finally {
    runButton.disabled = false;
    runButton.firstElementChild.textContent = "Chạy mô phỏng";
  }
});

moreButton.addEventListener("click", () => {
  visibleEvents += 50;
  renderEvents();
});

function renderResults(results) {
  const primary = results[0];
  const goodputs = results.map((item) => item.goodput_mbps);
  const completionTimes = results.map((item) => item.completion_time_ms);
  const retransmissions = results.map((item) => item.retransmissions);
  const timeouts = results.map((item) => item.timeouts);
  document.querySelector("#metric-goodput").textContent = formatRange(goodputs, (value) => value.toFixed(4));
  document.querySelector("#metric-time").textContent = formatRange(completionTimes, (value) => value.toLocaleString("vi-VN"));
  document.querySelector("#metric-retransmissions").textContent = formatPerAlgorithm(retransmissions);
  document.querySelector("#metric-timeouts").textContent = formatPerAlgorithm(timeouts);
  const comparisonNote = results.length > 1 ? "Tahoe / Reno" : "cho thuật toán đã chọn";
  document.querySelector("#retransmissions-note").textContent = comparisonNote;
  document.querySelector("#timeouts-note").textContent = comparisonNote;

  drawChart(results);
  allEvents = results.flatMap((result) => result.rows.map((row) => ({ ...row, algorithm: result.algorithm })))
    .sort((a, b) => a.time_ms - b.time_ms || a.algorithm.localeCompare(b.algorithm));
  visibleEvents = 30;
  renderEvents();
}

function formatRange(values, formatter) {
  const formatted = values.map(formatter);
  return formatted.every((value) => value === formatted[0])
    ? formatted[0]
    : `${formatted[0]}–${formatted[1]}`;
}

function formatPerAlgorithm(values) {
  return values.every((value) => value === values[0]) ? values[0] : values.join(" / ");
}

function drawChart(results) {
  const width = 900;
  const height = 300;
  const margin = { top: 18, right: 20, bottom: 28, left: 48 };
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;
  const maxTime = Math.max(1, ...results.flatMap((result) => result.rows.map((row) => Number(row.time_ms))));
  const maxWindow = Math.max(4, ...results.flatMap((result) => result.rows.flatMap((row) => [
    Number(row.cwnd),
    Number(row.ssthresh),
  ])));
  const yMax = Math.ceil(maxWindow / 4) * 4;
  const x = (time) => margin.left + (Number(time) / maxTime) * plotWidth;
  const y = (value) => margin.top + plotHeight - (Number(value) / yMax) * plotHeight;
  const svg = [];

  for (let tick = 0; tick <= 4; tick += 1) {
    const value = (yMax / 4) * tick;
    const py = y(value);
    svg.push(`<line class="chart-grid" x1="${margin.left}" y1="${py}" x2="${width - margin.right}" y2="${py}"></line>`);
    svg.push(`<text class="chart-axis" x="${margin.left - 10}" y="${py + 3}" text-anchor="end">${value.toFixed(0)}</text>`);
  }
  for (let tick = 0; tick <= 4; tick += 1) {
    const value = (maxTime / 4) * tick;
    const px = x(value);
    svg.push(`<line class="chart-grid" x1="${px}" y1="${margin.top}" x2="${px}" y2="${height - margin.bottom}" opacity=".45"></line>`);
    svg.push(`<text class="chart-axis" x="${px}" y="${height - 7}" text-anchor="middle">${Math.round(value)}</text>`);
  }

  for (const result of results) {
    const algorithmClass = result.algorithm === "tahoe" ? "tahoe" : "reno";
    const cwndPoints = result.rows.map((row) => `${x(row.time_ms).toFixed(1)},${y(row.cwnd).toFixed(1)}`).join(" ");
    const thresholdPoints = result.rows.map((row) => `${x(row.time_ms).toFixed(1)},${y(row.ssthresh).toFixed(1)}`).join(" ");
    svg.push(`<polyline class="chart-line-${algorithmClass}" points="${cwndPoints}"></polyline>`);
    svg.push(`<polyline class="chart-line-${algorithmClass}-threshold" points="${thresholdPoints}"></polyline>`);
  }

  chart.innerHTML = svg.join("");
}

function renderEvents() {
  const recent = allEvents.slice(-visibleEvents).reverse();
  eventCount.textContent = `${allEvents.length.toLocaleString("vi-VN")} sự kiện`;
  moreButton.hidden = visibleEvents >= allEvents.length;
  if (!recent.length) {
    eventBody.innerHTML = '<tr><td class="empty-row" colspan="6">Không có sự kiện.</td></tr>';
    return;
  }

  eventBody.innerHTML = recent.map((row) => {
    const eventName = EVENT_LABELS[row.event] || row.event;
    const tagClass = row.event.includes("loss") ? "loss" : row.event === "timeout" ? "timeout" : row.event === "fast_retransmit" ? "fast" : "";
    const seqAck = row.seq !== "" && row.ack !== "" ? `${row.seq} / ${row.ack}` : row.seq !== "" ? `${row.seq} / —` : `— / ${row.ack}`;
    return `<tr>
      <td class="mono">${row.time_ms} ms</td>
      <td>${row.algorithm.toUpperCase()}</td>
      <td><span class="event-tag ${tagClass}">${eventName}</span></td>
      <td class="mono">${seqAck}</td>
      <td class="mono">${Number(row.cwnd).toFixed(2)}</td>
      <td class="mono">${Number(row.ssthresh).toFixed(2)}</td>
    </tr>`;
  }).join("");
}
