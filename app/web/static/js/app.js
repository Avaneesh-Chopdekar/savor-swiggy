document.addEventListener("alpine:init", () => {
  Alpine.data("themeToggle", () => ({
    theme: localStorage.getItem("savor-theme") || "light",
    init() {
      document.documentElement.dataset.theme = this.theme;
    },
    toggle() {
      this.theme = this.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = this.theme;
      localStorage.setItem("savor-theme", this.theme);
    },
  }));
});

function refreshIcons() {
  if (window.lucide) {
    window.lucide.createIcons();
  }
}

document.addEventListener("DOMContentLoaded", refreshIcons);
document.addEventListener("htmx:afterSwap", refreshIcons);

document.addEventListener("htmx:responseError", (event) => {
  const target = event.detail && event.detail.target;
  if (target) {
    target.innerHTML =
      '<div class="alert alert-error">This panel could not be loaded. Is the server running?</div>';
  }
});
