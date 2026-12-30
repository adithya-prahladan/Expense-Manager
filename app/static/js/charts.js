/* Smart Personal Expense Manager - Chart.js Builders */
(function () {
  "use strict";

  const PALETTE = [
    "#4f46e5",
    "#0ea5e9",
    "#10b981",
    "#f59e0b",
    "#ef4444",
    "#8b5cf6",
    "#14b8a6",
    "#f97316",
    "#ec4899",
    "#64748b",
  ];

  const chartInstances = [];

  function themeColors() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      text: isDark ? "#cbd5e1" : "#334155",
      grid: isDark ? "rgba(148,163,184,0.16)" : "rgba(15,23,42,0.08)",
    };
  }

  function applyThemeToCharts() {
    const c = themeColors();
    chartInstances.forEach(function (chart) {
      if (chart.options.plugins && chart.options.plugins.legend && chart.options.plugins.legend.labels) {
        chart.options.plugins.legend.labels.color = c.text;
      }
      if (chart.options.scales) {
        Object.values(chart.options.scales).forEach(function (scale) {
          if (scale.ticks) scale.ticks.color = c.text;
          if (scale.grid) scale.grid.color = c.grid;
        });
      }
      chart.update();
    });
  }

  window.addEventListener("spem:themechange", applyThemeToCharts);

  window.SPEMCharts = {
    incomeVsExpenseBar: function (canvasId, labels, incomeData, expenseData, symbol) {
      const el = document.getElementById(canvasId);
      if (!el || !window.Chart) return null;
      const c = themeColors();
      const chart = new Chart(el, {
        type: "bar",
        data: {
          labels: labels,
          datasets: [
            {
              label: "Income",
              data: incomeData,
              backgroundColor: "rgba(16, 185, 129, 0.82)",
              borderRadius: 6,
            },
            {
              label: "Expenses",
              data: expenseData,
              backgroundColor: "rgba(239, 68, 68, 0.82)",
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "top", labels: { color: c.text } },
            tooltip: {
              callbacks: {
                label: function (ctx) {
                  return ctx.dataset.label + ": " + (symbol || "₹") + Number(ctx.parsed.y).toLocaleString("en-IN", { minimumFractionDigits: 2 });
                },
              },
            },
          },
          scales: {
            x: { ticks: { color: c.text }, grid: { display: false } },
            y: { beginAtZero: true, ticks: { color: c.text }, grid: { color: c.grid } },
          },
        },
      });
      chartInstances.push(chart);
      return chart;
    },

    monthlyTrendLine: function (canvasId, labels, incomeData, expenseData, savingsData, symbol) {
      const el = document.getElementById(canvasId);
      if (!el || !window.Chart) return null;
      const c = themeColors();
      const chart = new Chart(el, {
        type: "line",
        data: {
          labels: labels,
          datasets: [
            {
              label: "Income",
              data: incomeData,
              borderColor: "#10b981",
              backgroundColor: "rgba(16, 185, 129, 0.1)",
              tension: 0.35,
              fill: true,
            },
            {
              label: "Expenses",
              data: expenseData,
              borderColor: "#ef4444",
              backgroundColor: "rgba(239, 68, 68, 0.08)",
              tension: 0.35,
              fill: true,
            },
            {
              label: "Savings",
              data: savingsData,
              borderColor: "#4f46e5",
              backgroundColor: "rgba(79, 70, 229, 0.08)",
              tension: 0.35,
              fill: false,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "top", labels: { color: c.text } },
            tooltip: {
              callbacks: {
                label: function (ctx) {
                  return ctx.dataset.label + ": " + (symbol || "₹") + Number(ctx.parsed.y).toLocaleString("en-IN", { minimumFractionDigits: 2 });
                },
              },
            },
          },
          scales: {
            x: { ticks: { color: c.text }, grid: { display: false } },
            y: { beginAtZero: true, ticks: { color: c.text }, grid: { color: c.grid } },
          },
        },
      });
      chartInstances.push(chart);
      return chart;
    },

    expenseDoughnut: function (canvasId, labels, values, symbol) {
      const el = document.getElementById(canvasId);
      if (!el || !window.Chart) return null;
      const c = themeColors();
      const chart = new Chart(el, {
        type: "doughnut",
        data: {
          labels: labels,
          datasets: [
            {
              data: values,
              backgroundColor: labels.map(function (_, i) {
                return PALETTE[i % PALETTE.length];
              }),
              borderWidth: 2,
              borderColor: "transparent",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "62%",
          plugins: {
            legend: { position: "bottom", labels: { color: c.text, boxWidth: 12 } },
            tooltip: {
              callbacks: {
                label: function (ctx) {
                  return ctx.label + ": " + (symbol || "₹") + Number(ctx.parsed).toLocaleString("en-IN", { minimumFractionDigits: 2 });
                },
              },
            },
          },
        },
      });
      chartInstances.push(chart);
      return chart;
    },

    budgetComparisonBar: function (canvasId, labels, limits, spent, symbol) {
      const el = document.getElementById(canvasId);
      if (!el || !window.Chart) return null;
      const c = themeColors();
      const chart = new Chart(el, {
        type: "bar",
        data: {
          labels: labels,
          datasets: [
            {
              label: "Budget Limit",
              data: limits,
              backgroundColor: "rgba(79, 70, 229, 0.78)",
              borderRadius: 6,
            },
            {
              label: "Actual Spent",
              data: spent,
              backgroundColor: "rgba(245, 158, 11, 0.85)",
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "top", labels: { color: c.text } },
            tooltip: {
              callbacks: {
                label: function (ctx) {
                  return ctx.dataset.label + ": " + (symbol || "₹") + Number(ctx.parsed.y).toLocaleString("en-IN", { minimumFractionDigits: 2 });
                },
              },
            },
          },
          scales: {
            x: { ticks: { color: c.text }, grid: { display: false } },
            y: { beginAtZero: true, ticks: { color: c.text }, grid: { color: c.grid } },
          },
        },
      });
      chartInstances.push(chart);
      return chart;
    },

    savingsProgressBar: function (canvasId, labels, saved, remaining, symbol) {
      const el = document.getElementById(canvasId);
      if (!el || !window.Chart) return null;
      const c = themeColors();
      const chart = new Chart(el, {
        type: "bar",
        data: {
          labels: labels,
          datasets: [
            {
              label: "Saved",
              data: saved,
              backgroundColor: "#10b981",
              borderRadius: 4,
            },
            {
              label: "Remaining",
              data: remaining,
              backgroundColor: "rgba(148, 163, 184, 0.45)",
              borderRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "top", labels: { color: c.text } },
            tooltip: {
              callbacks: {
                label: function (ctx) {
                  return ctx.dataset.label + ": " + (symbol || "₹") + Number(ctx.parsed.y).toLocaleString("en-IN", { minimumFractionDigits: 2 });
                },
              },
            },
          },
          scales: {
            x: { stacked: true, ticks: { color: c.text }, grid: { display: false } },
            y: { stacked: true, beginAtZero: true, ticks: { color: c.text }, grid: { color: c.grid } },
          },
        },
      });
      chartInstances.push(chart);
      return chart;
    },
  };
})();
