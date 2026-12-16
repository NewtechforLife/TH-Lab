/* ==========================================================================
   VLA reproducibility research — site behaviour
   - Korean/English toggle (single class on <body>; no text lives in JS)
     English is the default; `<html lang="en">` and <body class="lang-en"> already
     hold it before this script runs, so there is no Korean flash on first paint.
     Precedence: ?lang=ko|en in the URL, then localStorage, then English.
   - copy-to-clipboard for citation blocks
   - footer year
   No network requests, no cookies, no analytics.
   ========================================================================== */
(function () {
  "use strict";

  var STORAGE_KEY = "vla-site-lang";
  var toggle = document.querySelector("[data-lang-toggle]");
  var body = document.body;

  function storeLang(lang) {
    try {
      window.localStorage.setItem(STORAGE_KEY, lang);
    } catch (e) {
      /* storage may be blocked; the toggle still works for this page view */
    }
  }

  function readLang() {
    try {
      return window.localStorage.getItem(STORAGE_KEY);
    } catch (e) {
      return null;
    }
  }

  function applyLang(lang) {
    var english = lang === "en";
    body.classList.toggle("lang-en", english);
    document.documentElement.lang = english ? "en" : "ko";

    if (toggle) {
      toggle.setAttribute("aria-pressed", english ? "true" : "false");
      toggle.setAttribute(
        "aria-label",
        english ? "한국어로 전환 (Switch to Korean)" : "Switch to English (영문으로 전환)"
      );
      var koLabel = toggle.querySelector(".toggle-ko");
      var enLabel = toggle.querySelector(".toggle-en");
      if (koLabel && enLabel) {
        koLabel.hidden = english;
        enLabel.hidden = !english;
      }
    }
  }

  function queryLang() {
    try {
      var value = new URLSearchParams(window.location.search).get("lang");
      return value === "en" || value === "ko" ? value : null;
    } catch (e) {
      return null;
    }
  }

  /* keep ?lang= in step with the toggle so a copied or shared URL opens in the
     language the reader is actually looking at */
  function syncQuery(lang) {
    if (!window.history || !window.history.replaceState) {
      return;
    }
    try {
      var url = new URL(window.location.href);
      if (!url.searchParams.has("lang")) {
        return;
      }
      url.searchParams.set("lang", lang);
      window.history.replaceState(null, "", url.toString());
    } catch (e) {
      /* older browsers: the toggle still works, the URL just keeps the old value */
    }
  }

  var fromQuery = queryLang();
  var saved = readLang();

  if (fromQuery) {
    applyLang(fromQuery);
    storeLang(fromQuery);
  } else if (saved === "en" || saved === "ko") {
    applyLang(saved);
  } else {
    applyLang("en"); /* English is the default for first and returning visitors */
  }

  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = body.classList.contains("lang-en") ? "ko" : "en";
      applyLang(next);
      storeLang(next);
      syncQuery(next);
    });
  }

  /* copy citation text */
  var copyButtons = document.querySelectorAll("[data-copy-target]");
  Array.prototype.forEach.call(copyButtons, function (button) {
    button.addEventListener("click", function () {
      var target = document.getElementById(button.getAttribute("data-copy-target"));
      if (!target) {
        return;
      }
      var text = target.innerText;
      var done = function () {
        var original = button.textContent;
        button.textContent = button.getAttribute("data-copied-label") || "Copied";
        window.setTimeout(function () {
          button.textContent = original;
        }, 1800);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () {
          /* fall through to selection for older browsers */
          window.prompt("Copy", text);
        });
      } else {
        window.prompt("Copy", text);
      }
    });
  });

  /* footer year */
  var yearNodes = document.querySelectorAll("[data-year]");
  Array.prototype.forEach.call(yearNodes, function (node) {
    node.textContent = String(new Date().getFullYear());
  });
})();
