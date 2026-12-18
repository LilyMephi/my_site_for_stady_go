/* Theory pages: highlight.js + copy-code buttons.
   Loaded after highlight.min.js and optional language packs. */
(function () {
  "use strict";

  var RU = document.documentElement.lang === "ru";
  function t(en, ru) { return RU ? ru : en; }

  function ready(fn) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fn);
    } else {
      fn();
    }
  }

  function fallbackCopy(text) {
    return new Promise(function (resolve, reject) {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.top = "-1000px";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try {
        var ok = document.execCommand("copy");
        document.body.removeChild(area);
        ok ? resolve() : reject(new Error("copy failed"));
      } catch (err) {
        document.body.removeChild(area);
        reject(err);
      }
    });
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return new Promise(function (resolve, reject) {
        var timer = window.setTimeout(function () {
          reject(new Error("clipboard timeout"));
        }, 700);
        navigator.clipboard.writeText(text).then(
          function () {
            window.clearTimeout(timer);
            resolve();
          },
          function (err) {
            window.clearTimeout(timer);
            reject(err);
          }
        );
      }).catch(function () {
        return fallbackCopy(text);
      });
    }
    return fallbackCopy(text);
  }

  function addCopyButton(pre, code) {
    if (pre.parentElement && pre.parentElement.classList.contains("code-block")) {
      return;
    }

    var wrapper = document.createElement("div");
    wrapper.className = "code-block";
    pre.parentNode.insertBefore(wrapper, pre);
    wrapper.appendChild(pre);

    var button = document.createElement("button");
    button.type = "button";
    button.className = "copy-code";
    button.textContent = t("Copy", "Копировать");
    button.setAttribute("aria-label", t("Copy code", "Копировать код"));
    button.title = t("Copy code", "Копировать код");

    button.addEventListener("click", function () {
      copyText(code.textContent)
        .then(function () {
          button.textContent = t("Copied", "Скопировано");
          button.classList.add("is-copied");
        })
        .catch(function () {
          button.textContent = t("Error", "Ошибка");
          button.classList.remove("is-copied");
        })
        .finally(function () {
          window.setTimeout(function () {
            button.textContent = t("Copy", "Копировать");
            button.classList.remove("is-copied");
          }, 1600);
        });
    });

    wrapper.appendChild(button);
  }

  ready(function () {
    if (window.hljs) {
      // HCL is close enough to INI for key/value snippets; highlight.js
      // does not ship a dedicated HCL grammar.
      try {
        window.hljs.registerAliases("hcl", { languageName: "ini" });
      } catch (err) {
        /* alias already registered or ini not loaded */
      }
      try {
        window.hljs.registerAliases("proto", { languageName: "protobuf" });
      } catch (err) {
        /* alias already registered */
      }
    }

    document.querySelectorAll("pre > code").forEach(function (code) {
      var pre = code.parentElement;
      if (!code.className || code.className.indexOf("language-") === -1) {
        code.className = "language-plaintext";
      }
      if (window.hljs) {
        window.hljs.highlightElement(code);
      }
      addCopyButton(pre, code);
    });
  });
})();
