// Check-in scan page. Typing a code, a USB scanner (types the code, then Enter) and a webcam decode all end in
// the same form submit, which sends one JSON POST to the same endpoint. The server does every check.
(function () {
  var form = document.getElementById("scan-form");
  if (!form) return;
  var box = document.getElementById("token");
  var panel = document.getElementById("scan-result");
  var count = document.getElementById("attendance-count");
  var csrf = document.querySelector('meta[name="csrf-token"]').content;
  var log = document.getElementById("scan-log");
  var waiting = document.getElementById("scan-queue");
  var queue = [];       // codes waiting, oldest first: every Enter is one code, none is merged or dropped
  var running = false;

  // Show one answer in the panel and add it to the recent-scans list, both with the code it answers.
  function show(id, code, fill) {
    var node = document.getElementById("result-" + id).content.cloneNode(true);
    if (fill) fill(node);
    var chip = node.querySelector("[data-code]");
    if (chip) chip.textContent = code.trim().toUpperCase() || "(empty)";
    var item = document.createElement("li");
    item.textContent = Array.prototype.map.call(node.querySelectorAll(".ef-result-title, [data-who], [data-message], [data-code]"),
      function (e) { return e.textContent; }).filter(Boolean).join(" · ");
    log.prepend(item);
    while (log.children.length > 8) log.lastElementChild.remove();
    log.parentNode.hidden = false;

    panel.replaceChildren(node);
  }
  function showError(code, message) {
    show("error", code, function (n) { n.querySelector("[data-message]").textContent = message; });
  }
  function showResult(code, data) {
    if (!document.getElementById("result-" + data.result)) return showError(code, "Unexpected result: " + data.result);
    show(data.result, code, function (n) {
      var who = n.querySelector("[data-who]");
      if (who) who.textContent = data.name + (data.team ? " · Team " + data.team : " · Individual");
      var when = n.querySelector("[data-when]");
      if (when) when.textContent = (data.result === "ok" ? "At " : "Since ") + data.checked_in_at;
    });
    if (data.result === "ok") {
      count.textContent = String(Number(count.textContent) + 1);
      // Mark the member's row (matched by name and team; the page holds no tokens).
      var rows = document.querySelectorAll("tr[data-name]");
      for (var i = 0; i < rows.length; i++) {
        var cell = rows[i].querySelector("[data-when]");
        if (rows[i].dataset.name === data.name && rows[i].dataset.team === (data.team || "") && cell.querySelector(".ef-meta")) {
          cell.textContent = data.checked_in_at;
          break;
        }
      }
    }
  }

  // One POST; resolves once its answer is on screen. Every outcome, including a network failure, is shown.
  function post(token) {
    return fetch(form.action, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify({ token: token }),
      credentials: "same-origin",
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (data.result) showResult(token, data);
        else if (r.status === 400 || r.status === 401) showError(token, "Your session expired. Reload the page and log in.");
        else if (data.error) showError(token, data.error);
        else showError(token, "Request failed (status " + r.status + ")");
      });
    }).catch(function () {
      showError(token, "Request failed: the server did not answer. Check that EventFlow is still running.");
    });
  }

  function run() {
    var job = queue.shift();
    showWaiting();
    if (!job) { running = false; return; }
    running = true;
    post(job.token).then(function () {
      job.done();
      run();
    });
  }
  // The answer panel always shows the latest answer; how many codes wait (not counting the one being checked) is here.
  function showWaiting() {
    waiting.textContent = queue.length
      ? queue.length + (queue.length === 1 ? " code waits" : " codes wait") + " to be checked, in order. Next: " + queue[0].token.trim().toUpperCase()
      : "";
  }

  // Queue one code and resolve when it is answered. The camera passes its code here without touching the box.
  function submit(token) {
    var answered = new Promise(function (resolve) { queue.push({ token: token, done: resolve }); });
    if (running) showWaiting();
    else run();
    return answered;
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var token = box.value;
    box.value = "";  // cleared at once: a USB scanner keeps typing the next code
    box.focus();
    submit(token);
  });

  // ---------- camera ----------
  var start = document.getElementById("camera-start");
  var stop = document.getElementById("camera-stop");
  var reader = document.getElementById("reader");
  var status = document.getElementById("camera-status");
  var camera = null;
  var holding = false;

  if (!navigator.mediaDevices || !window.isSecureContext) {
    cameraStatus("The camera works only at http://localhost:5000 on this laptop. Type the code or use a USB scanner.", true);
    return;  // no camera buttons: they could not work here
  }
  start.hidden = false;

  function cameraStatus(text, warn) {
    status.className = warn ? "ef-note-warning" : "ef-meta";
    status.replaceChildren();
    if (warn) status.appendChild(document.getElementById("icon-warning").content.cloneNode(true));
    var words = document.createElement("span");
    words.textContent = text;
    status.appendChild(words);
  }

  function onDecode(text) {
    if (holding || !camera) return;
    holding = true;
    camera.pause(true);
    cameraStatus("Code read. Checking it… the camera resumes after the result.");
    var shownAt = Date.now();
    submit(text).then(function () {
      if (camera) cameraStatus("Result shown. The camera resumes in a moment.");
      // Resume only after the result is visible and at least 2 seconds after the decode.
      setTimeout(function () {
        holding = false;
        if (camera) {
          try { camera.resume(); } catch (e) { /* stopped meanwhile */ }
          cameraStatus("Camera on. Hold a QR code up to it.");
        }
      }, Math.max(0, 2000 - (Date.now() - shownAt)));
    });
  }

  function stopCamera() {
    if (!camera) return Promise.resolve();
    var c = camera;
    camera = null;
    holding = false;
    try { c.resume(); } catch (e) { /* not paused */ }  // the library refuses to stop a paused scanner
    return c.stop().then(function () { c.clear(); }, function () {
      // stop() can refuse mid-transition; release the camera directly so the light always goes off.
      reader.querySelectorAll("video").forEach(function (v) {
        if (v.srcObject) v.srcObject.getTracks().forEach(function (t) { t.stop(); });
      });
    }).then(function () {
      reader.hidden = true;
      start.hidden = false;
      start.disabled = false;
      stop.hidden = true;
      cameraStatus("Camera stopped.");
    });
  }

  start.addEventListener("click", function () {
    start.disabled = true;
    reader.hidden = false;
    cameraStatus("Starting the camera…");
    var c = new Html5Qrcode("reader");
    var size = Math.min(250, Math.floor(reader.clientWidth * 0.7));
    c.start({ facingMode: "user" }, { fps: 10, qrbox: size }, onDecode).then(function () {
      camera = c;
      start.hidden = true;
      stop.hidden = false;
      cameraStatus("Camera on. Hold a QR code up to it.");
      box.focus();  // the Start button is now hidden: keep keystrokes (and a USB scanner) going to the code box
    }, function () {
      reader.hidden = true;
      start.disabled = false;
      cameraStatus("The camera could not start. Type the code or use a USB scanner.", true);
      box.focus();
    });
  });
  stop.addEventListener("click", function () { stopCamera().then(function () { box.focus(); }); });
  window.addEventListener("pagehide", stopCamera);  // release the camera when leaving the page
})();
