/* Health Portfolio: small helpers that make the forms nicer.
   Everything still works with JavaScript turned off, because the server
   checks every value again. This file only adds hints and confirmations. */
(function () {
  "use strict";

  // ------------------------------------------------ installable app: the service worker shows an
  // offline page when there is no connection. It never stores health pages (see /sw.js).
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () { /* not https: just skip */ });
    });
  }

  // ------------------------------------------------ confirm before delete / destructive actions
  document.addEventListener("submit", function (e) {
    var form = e.target;
    var msg = form.getAttribute("data-confirm");
    if (msg && !window.confirm(msg)) {
      e.preventDefault();
      return;
    }
    // stop double submits (double click on Save)
    var btn = form.querySelector("button[type=submit]");
    if (btn && !e.defaultPrevented) {
      setTimeout(function () { btn.disabled = true; }, 0);
      setTimeout(function () { btn.disabled = false; }, 8000);
    }
  });

  // ------------------------------------------------ small buttons
  document.addEventListener("click", function (e) {
    var gated = e.target.closest(".is-disabled");
    if (gated) { e.preventDefault(); return; }
    var t = e.target.closest("[data-dismiss],[data-print],[data-back],[data-copy],[data-reveal],[data-download]");
    if (!t) return;
    if (t.hasAttribute("data-download")) {
      var blob = new Blob([t.getAttribute("data-text").replace(/\n/g, "\r\n")], { type: "text/plain" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = t.getAttribute("data-filename") || "download.txt";
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 0);
    }
    if (t.hasAttribute("data-dismiss")) t.closest(".flash").remove();
    if (t.hasAttribute("data-print")) window.print();
    if (t.hasAttribute("data-back")) history.length > 1 ? history.back() : (location.href = "/");
    if (t.hasAttribute("data-copy")) {
      var text = document.getElementById(t.getAttribute("data-copy")).textContent.trim();
      if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(function () {
          t.textContent = "Copied ✓";
          setTimeout(function () { t.textContent = "Copy"; }, 2000);
        });
      }
    }
    if (t.hasAttribute("data-reveal")) {
      var input = document.getElementById(t.getAttribute("data-reveal"));
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      t.textContent = show ? "Hide" : "Show";
      t.setAttribute("aria-label", show ? "Hide password" : "Show password");
    }
  });

  // ------------------------------------------------ a button that waits for a tick in a checkbox
  document.querySelectorAll("[data-gate]").forEach(function (box) {
    var target = document.getElementById(box.getAttribute("data-gate"));
    var sync = function () {
      target.classList.toggle("is-disabled", !box.checked);
      target.setAttribute("aria-disabled", String(!box.checked));
    };
    box.addEventListener("change", sync);
    sync();
  });

  // ------------------------------------------------ filters submit when changed
  document.querySelectorAll("[data-autosubmit]").forEach(function (sel) {
    sel.addEventListener("change", function () { sel.form.submit(); });
  });

  // ------------------------------------------------ success messages fade after a while
  document.querySelectorAll(".flash.success, .flash.info").forEach(function (f) {
    setTimeout(function () { if (f.isConnected) f.remove(); }, 9000);
  });

  // ------------------------------------------------ password strength and "repeat password"
  document.querySelectorAll("[data-strength]").forEach(function (input) {
    var bar = input.closest(".field").querySelector(".strength span");
    input.addEventListener("input", function () {
      var v = input.value, score = 0;
      if (v.length >= 8) score++;
      if (/[A-Za-z]/.test(v) && /\d/.test(v)) score++;
      if (v.length >= 12 || /[^A-Za-z0-9]/.test(v)) score++;
      bar.className = v ? "s" + Math.max(1, score) : "";
    });
  });
  document.querySelectorAll("[data-match]").forEach(function (input) {
    var other = document.getElementById(input.getAttribute("data-match"));
    function check() {
      input.setCustomValidity(input.value && input.value !== other.value ? "The passwords do not match." : "");
    }
    input.addEventListener("input", check);
    other.addEventListener("input", check);
  });

  // ------------------------------------------------ show browser messages next to the field
  document.querySelectorAll("form[data-validate]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (form.checkValidity()) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      form.querySelectorAll(".field-error").forEach(function (el) { el.remove(); });
      var first = null;
      form.querySelectorAll("input, select").forEach(function (el) {
        el.classList.toggle("invalid", !el.validity.valid);
        if (!el.validity.valid) {
          var msg = document.createElement("small");
          msg.className = "field-error";
          msg.textContent = el.validationMessage;
          (el.closest(".input-unit, .password-wrap") || el).insertAdjacentElement("afterend", msg);
          first = first || el;
        }
      });
      if (first) first.focus();
    }, true);
    form.addEventListener("input", function (e) {
      if (e.target.validity && e.target.validity.valid) {
        e.target.classList.remove("invalid");
        var next = (e.target.closest(".input-unit, .password-wrap") || e.target).nextElementSibling;
        if (next && next.classList.contains("field-error")) next.remove();
      }
    });
  });

  // ------------------------------------------------ what a typed value would be (same rules as the server)
  // Returns null for an empty box, else {kind, label, note}: kind is bad, LOW, NORMAL, HIGH or NORANGE.
  function judge(t, text) {
    var raw = String(text || "").replace(/\s/g, "");
    if (raw === "") return null;
    if (raw.indexOf(",") !== -1) {
      if (!/^\d{1,3}(,\d{3})+(\.\d*)?$/.test(raw)) return { kind: "bad", label: "Use a dot", note: "Write decimals with a dot: 5.4, not 5,4" };
      raw = raw.replace(/,/g, "");
    }
    if (/^-/.test(raw)) return { kind: "bad", label: "Below 0", note: "Values cannot be negative." };
    if (!/^(\d+(\.\d*)?|\.\d+)$/.test(raw)) return { kind: "bad", label: "Not a number", note: "Enter a number, e.g. 5.4" };
    var v = Number(raw);
    if (!isFinite(v) || v > 10000000) return { kind: "bad", label: "Too large", note: "Check the value on your report." };
    if (t.hard && (v < t.hard[0] || v > t.hard[1])) return { kind: "bad", label: "Not possible", note: t.hard[2] };
    var kind = "NORMAL", label = "In range";
    if (!t.range) { kind = "NORANGE"; label = "No range"; }
    else if (t.low !== null && v < t.low) { kind = "LOW"; label = "Low"; }
    else if (t.high !== null && v > t.high) { kind = "HIGH"; label = "High"; }
    var far = (t.low && v < t.low / 5) || (t.high !== null && v > t.high * 5) || (t.softMin !== null && v < t.softMin);
    return { kind: kind, label: label, note: far ? "Far outside the usual range. " + (t.tip || "Check the unit on your report.") : "" };
  }

  // ------------------------------------------------ live hints on the single result form
  var infoEl = document.getElementById("test-info");
  var info = infoEl ? JSON.parse(infoEl.textContent) : null;
  var form = document.querySelector("[data-result-form]");
  if (info && form) {
    var select = form.querySelector("[data-test-select]");
    var valueInput = form.querySelector("[data-value-input]");
    var unitEl = form.querySelector("[data-unit]");
    var hint = form.querySelector("[data-test-hint]");

    var update = function () {
      var t = info[select.value];
      if (!t) {
        unitEl.textContent = "";
        hint.textContent = "Choose a test to see its unit and reference range.";
        return;
      }
      unitEl.textContent = t.unit;
      var alt = form.querySelector("[data-unit-alt]");
      if (alt) {                       // only the units the app can convert for this test
        var keep = alt.value;
        Array.prototype.forEach.call(alt.options, function (o) { o.hidden = o.value && (t.alt || []).indexOf(o.value) < 0; });
        if (keep && (t.alt || []).indexOf(keep) < 0) alt.value = "";
        alt.hidden = !(t.alt || []).length;
      }
      var parts = [];
      parts.push(t.range
        ? "Reference range for you: <b>" + t.range + " " + t.unit + "</b>" + (t.combined ? " (combined male and female range)" : "")
        : "No reference range for this test at your age and gender, so the result will show “No range”.");
      var j = judge(t, valueInput.value);
      if (j && j.kind === "bad") parts.push('<span class="bad">' + j.label + ". " + j.note + "</span>");
      else if (j) {
        parts.push("This value would be: <b>" + j.label + "</b>");
        if (j.note) parts.push('<span class="warn">' + j.note + "</span>");
      }
      hint.innerHTML = parts.join("<br>");
    };

    select.addEventListener("change", update);
    valueInput.addEventListener("input", update);
    update();
  }

  // ------------------------------------------------ full lab report form
  var lab = document.querySelector("[data-lab-form]");
  if (info && lab) {
    var rows = Array.prototype.slice.call(lab.querySelectorAll("[data-lab-row]"));
    var cats = Array.prototype.slice.call(lab.querySelectorAll("[data-lab-cat]"));
    var search = lab.querySelector("[data-lab-search]");
    var mine = lab.querySelector("[data-lab-mine]");
    var countEl = lab.querySelector("[data-lab-count]");
    var noneEl = document.querySelector("[data-lab-none]");

    var refreshRow = function (row) {
      var input = row.querySelector("[data-lab-value]");
      var out = row.querySelector("[data-lab-status]");
      var j = judge(info[row.getAttribute("data-test")], input.value);
      row.classList.toggle("filled", !!j);
      row.classList.toggle("is-bad", !!j && j.kind === "bad");
      if (!j) { out.textContent = ""; out.className = "lab-status"; out.removeAttribute("title"); return; }
      out.className = "lab-status " + (j.kind === "bad" ? "bad" : "badge " + j.kind) + (j.note && j.kind !== "bad" ? " far" : "");
      out.textContent = j.kind === "bad" ? j.label : j.label + (j.note ? " ⚠" : "");
      if (j.note) out.setAttribute("title", j.note); else out.removeAttribute("title");
    };

    var refreshCounts = function () {
      var total = 0, bad = 0;
      cats.forEach(function (cat) {
        var n = cat.querySelectorAll(".lab-row.filled").length;
        total += n;
        cat.querySelector("[data-cat-count]").textContent = n ? n + " entered" : "";
      });
      bad = lab.querySelectorAll(".lab-row.is-bad").length;
      countEl.textContent = total + (total === 1 ? " value" : " values") + " entered" +
        (bad ? " · " + bad + " to fix" : "");
      countEl.classList.toggle("bad", bad > 0);
    };

    var applyFilter = function () {
      var q = (search.value || "").trim().toLowerCase();
      var onlyMine = mine && mine.checked;
      var anyShown = false;
      rows.forEach(function (row) {
        var keep = row.classList.contains("filled") || row.classList.contains("has-error") || row.classList.contains("has-warning");
        var match = (!q || row.getAttribute("data-name").indexOf(q) !== -1) && (!onlyMine || row.hasAttribute("data-mine"));
        row.hidden = !(match || keep);
      });
      cats.forEach(function (cat) {
        var visible = cat.querySelectorAll("[data-lab-row]:not([hidden])").length;
        cat.hidden = visible === 0;
        anyShown = anyShown || visible > 0;
      });
      if (noneEl) noneEl.hidden = anyShown;
    };

    rows.forEach(function (row) {
      var input = row.querySelector("[data-lab-value]");
      refreshRow(row);
      input.addEventListener("input", function () { refreshRow(row); refreshCounts(); });
    });
    refreshCounts();
    if (search) search.addEventListener("input", applyFilter);
    if (mine) mine.addEventListener("change", applyFilter);

    // Enter moves to the next value box instead of sending a half-typed report
    lab.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" || e.target.tagName !== "INPUT" || e.target.type === "submit") return;
      e.preventDefault();
      if (e.target === search) return;
      var boxes = Array.prototype.slice.call(lab.querySelectorAll("[data-lab-value]"))
        .filter(function (b) { return !b.closest("[hidden]"); });
      var i = boxes.indexOf(e.target);
      var next = i === -1 ? null : boxes[i + 1];
      if (next) next.focus(); else lab.querySelector("button[type=submit]").focus();
    });
  }

  // ------------------------------------------------ warn before leaving a form with unsaved typing
  document.querySelectorAll("form[data-unsaved]").forEach(function (f) {
    var dirty = false;
    f.addEventListener("input", function (e) { if (e.target.type !== "search") dirty = true; });
    f.addEventListener("submit", function () { dirty = false; });
    window.addEventListener("beforeunload", function (e) {
      if (!dirty) return;
      e.preventDefault();
      e.returnValue = "";
    });
  });
})();
