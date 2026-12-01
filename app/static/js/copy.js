// Copy a join code. Buttons stay hidden until this runs. Phones on the school LAN use plain http,
// where navigator.clipboard is missing, so fall back to selecting the code for a manual copy.
document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("button[data-copy]").forEach(function (btn) {
    var code = document.getElementById(btn.getAttribute("data-copy"));
    var status = btn.parentNode.querySelector("[data-copy-status]");
    if (!code) return;
    btn.hidden = false;
    btn.addEventListener("click", function () {
      // Clear first, then set on the next tick, so a repeated "Copied" is announced again.
      function done(msg) {
        if (!status) return;
        status.textContent = "";
        setTimeout(function () { status.textContent = msg; }, 50);
      }
      function select() {
        var range = document.createRange();
        range.selectNodeContents(code);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
        done(ok ? "Copied" : "Code selected. Copy it with your device’s copy command.");
      }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(code.textContent.trim()).then(function () { done("Copied"); }, select);
      } else {
        select();
      }
    });
  });
});
