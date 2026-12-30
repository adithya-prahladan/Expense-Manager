/* Smart Personal Expense Manager - Client-Side Helpers */
(function () {
  "use strict";

  const THEME_KEY = "spem_theme";

  function applyTheme(theme) {
    const val = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", val);
    const icon = document.getElementById("themeToggleIcon");
    if (icon) {
      icon.className = val === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    }
    window.dispatchEvent(new CustomEvent("spem:themechange", { detail: { theme: val } }));
  }

  // Apply stored theme immediately
  const serverTheme = document.documentElement.getAttribute("data-user-theme");
  const savedTheme = localStorage.getItem(THEME_KEY) || serverTheme || "light";
  applyTheme(savedTheme);

  document.addEventListener("DOMContentLoaded", function () {
    // Re-sync icon once DOM is ready
    applyTheme(localStorage.getItem(THEME_KEY) || serverTheme || "light");

    // Theme toggle button
    const themeBtn = document.getElementById("themeToggleBtn");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        const current = document.documentElement.getAttribute("data-theme") || "light";
        const next = current === "dark" ? "light" : "dark";
        localStorage.setItem(THEME_KEY, next);
        applyTheme(next);

        const csrfToken = document.querySelector('meta[name="csrf-token"]');
        if (document.body.dataset.authenticated === "1" && csrfToken) {
          fetch("/settings/theme", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": csrfToken.getAttribute("content"),
            },
            body: JSON.stringify({ theme: next }),
          }).catch(function () {});
        }
      });
    }

    // Sidebar toggle (desktop collapse / mobile drawer)
    const sidebarToggle = document.getElementById("sidebarToggle");
    const backdrop = document.getElementById("sidebarBackdrop");
    if (sidebarToggle) {
      sidebarToggle.addEventListener("click", function () {
        if (window.innerWidth < 992) {
          document.body.classList.toggle("sidebar-mobile-open");
        } else {
          document.body.classList.toggle("sidebar-collapsed");
          localStorage.setItem(
            "spem_sidebar_collapsed",
            document.body.classList.contains("sidebar-collapsed") ? "1" : "0"
          );
        }
      });
    }
    if (backdrop) {
      backdrop.addEventListener("click", function () {
        document.body.classList.remove("sidebar-mobile-open");
      });
    }
    if (window.innerWidth >= 992 && localStorage.getItem("spem_sidebar_collapsed") === "1") {
      document.body.classList.add("sidebar-collapsed");
    }

    // Generic delete confirmation modal
    const deleteModalEl = document.getElementById("confirmDeleteModal");
    if (deleteModalEl && window.bootstrap) {
      const deleteModal = new bootstrap.Modal(deleteModalEl);
      const deleteForm = document.getElementById("confirmDeleteForm");
      const deleteMsg = document.getElementById("confirmDeleteMessage");

      document.querySelectorAll("[data-confirm-delete]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const action = btn.getAttribute("data-action");
          const msg =
            btn.getAttribute("data-message") ||
            "Are you sure you want to delete this record? This action cannot be undone.";
          if (deleteForm && action) {
            deleteForm.setAttribute("action", action);
          }
          if (deleteMsg) {
            deleteMsg.textContent = msg;
          }
          deleteModal.show();
        });
      });
    }

    // Auto-dismiss Bootstrap toasts
    document.querySelectorAll(".toast").forEach(function (el) {
      if (window.bootstrap) {
        const toast = new bootstrap.Toast(el, { delay: 4500 });
        toast.show();
      }
    });

    // Auto-calculate Chitty actual paid amount when standard/dividend/discount change
    const stdInput = document.getElementById("chittyStdAmount");
    const divInput = document.getElementById("chittyDividend");
    const discInput = document.getElementById("chittyDiscount");
    const paidInput = document.getElementById("chittyPaidAmount");
    function recalcChittyPaid() {
      if (!stdInput || !paidInput) return;
      const std = parseFloat(stdInput.value) || 0;
      const div = parseFloat(divInput ? divInput.value : 0) || 0;
      const disc = parseFloat(discInput ? discInput.value : 0) || 0;
      const net = Math.max(0, std - div - disc);
      paidInput.value = net.toFixed(2);
    }
    [stdInput, divInput, discInput].forEach(function (el) {
      if (el) el.addEventListener("input", recalcChittyPaid);
    });

    // Prevent double form submission
    document.querySelectorAll("form.js-once").forEach(function (form) {
      form.addEventListener("submit", function () {
        const btn = form.querySelector('button[type="submit"]');
        if (btn && form.checkValidity()) {
          btn.disabled = true;
          setTimeout(function () { btn.disabled = false; }, 4000);
        }
      });
    });

    // Report period selector toggle
    const periodSelect = document.getElementById("reportPeriodSelect");
    function syncPeriodFields() {
      if (!periodSelect) return;
      const val = periodSelect.value;
      document.querySelectorAll("[data-period-group]").forEach(function (el) {
        const groups = el.getAttribute("data-period-group").split(",");
        el.style.display = groups.includes(val) ? "" : "none";
      });
    }
    if (periodSelect) {
      periodSelect.addEventListener("change", syncPeriodFields);
      syncPeriodFields();
    }
  });
})();
