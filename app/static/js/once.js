// Convenience only: disable a form's submit button after the first submit so a double click sends one request.
// The server stays the guard (locked re-check, unique key, redirect after POST).
document.addEventListener("submit", function (e) {
  var form = e.target;
  if (!form.hasAttribute("data-once")) return;
  if (form.dataset.sent) { e.preventDefault(); return; }
  form.dataset.sent = "1";
  var btn = form.querySelector("button[type=submit]");
  if (btn) setTimeout(function () { btn.disabled = true; btn.setAttribute("aria-busy", "true"); }, 0);
});
// A page restored from the back/forward cache gets its buttons back.
window.addEventListener("pageshow", function (e) {
  if (!e.persisted) return;
  document.querySelectorAll("form[data-once]").forEach(function (form) {
    delete form.dataset.sent;
    var btn = form.querySelector("button[type=submit]");
    if (btn) { btn.disabled = false; btn.removeAttribute("aria-busy"); }
  });
});

// Optional team controls are folded away on phones, but laid out as before on wide screens.
document.addEventListener("DOMContentLoaded", function () {
  if (!window.matchMedia("(min-width: 48rem)").matches) return;
  document.querySelectorAll("details[data-team-options]").forEach(function (d) { d.open = true; });
});

// Chromium skips `autofocus` when the URL has a #fragment, which every "refused, scroll to it" redirect uses.
// Focus the marked field ourselves so the refused value is ready to correct.
// It runs on load, after the browser's own scroll to the fragment, which would otherwise take focus back.
window.addEventListener("load", function () {
  var field = document.querySelector("[autofocus]");
  if (field && document.activeElement !== field) field.focus();
});
