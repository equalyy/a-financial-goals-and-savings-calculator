"use strict";

const menu = document.querySelector(".mobile-nav");
menu?.querySelector("nav").addEventListener("click", (event) => {
  if (event.target.closest("a")) menu.open = false;
});

const canvas = document.getElementById("savings-chart");
const source = document.getElementById("chart-data");

if (canvas && source && window.Chart) {
  const { months, series } = JSON.parse(source.textContent);
  const styles = getComputedStyle(document.documentElement);
  const color = (name) => styles.getPropertyValue(name).trim();
  const colors = [color("--blue-dark"), color("--white"), "#9d9da2"];
  const dashes = [[], [7, 4], [2, 4]];
  const compact = new Intl.NumberFormat("ru-RU", { notation: "compact", maximumFractionDigits: 1 });

  Chart.defaults.font.family = color("--body");
  new Chart(canvas, {
    type: "line",
    data: {
      labels: months,
      datasets: series.map((item, index) => ({
        label: item.name,
        data: item.points,
        borderColor: colors[index],
        backgroundColor: colors[index],
        borderDash: dashes[index],
        borderWidth: 2,
        tension: 0,
        pointRadius: item.points.length < 3 ? 3 : 0,
        pointHoverRadius: 4,
      })),
    },
    options: {
      animation: false,
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: "index" },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: color("--on-dark-muted"), maxTicksLimit: 9 },
        },
        y: {
          beginAtZero: true,
          grid: { color: color("--dark-line") },
          ticks: { color: color("--on-dark-muted"), callback: (value) => compact.format(value) },
        },
      },
      plugins: {
        legend: {
          position: "bottom",
          labels: { color: color("--on-dark-muted"), boxWidth: 22, boxHeight: 4, padding: 18 },
        },
        tooltip: {
          callbacks: {
            title: ([point]) => point.label === "0" ? "Начальная сумма" : `Месяц ${point.label}`,
            label: (point) => `${point.dataset.label}: ${series[point.datasetIndex].amounts[point.dataIndex]} ₽`,
          },
        },
      },
    },
  });
}
