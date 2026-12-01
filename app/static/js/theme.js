// Theme switch: dark by default, follows the system until the user picks one.
(function () {
  var root = document.documentElement;
  function current() {
    var set = root.getAttribute("data-theme");
    if (set) return set;
    return window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  function label(btn) {
    var light = current() === "light";
    btn.setAttribute("aria-pressed", light ? "true" : "false");
    btn.setAttribute("aria-label", light ? "Switch to dark theme" : "Switch to light theme");
    btn.querySelector("[data-icon='sun']").hidden = light;
    btn.querySelector("[data-icon='moon']").hidden = !light;
  }
  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.getElementById("theme-toggle");
    if (!btn) return;
    btn.hidden = false;
    label(btn);
    btn.addEventListener("click", function () {
      var next = current() === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("ef-theme", next); } catch (e) { /* storage blocked: keep for this page only */ }
      label(btn);
    });
  });
})();
