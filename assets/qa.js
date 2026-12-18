/* Q&A page: text filter + expand/collapse. */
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

  function init() {
    var search = document.querySelector("[data-qa-search]");
    var items = Array.prototype.slice.call(document.querySelectorAll(".qa-item"));
    var count = document.querySelector("[data-qa-count]");
    var empty = document.querySelector("[data-qa-empty]");
    var expand = document.querySelector("[data-qa-expand]");
    var collapse = document.querySelector("[data-qa-collapse]");

    if (!items.length) return;
    var total = items.length;

    function visibleItems() {
      return items.filter(function (item) { return !item.hidden; });
    }

    function updateCount() {
      var shown = visibleItems().length;
      if (count) count.textContent = t("Showing " + shown + " of " + total + " questions", "Показано " + shown + " из " + total + " вопросов");
      if (empty) empty.classList.toggle("is-visible", shown === 0);
    }

    function filter() {
      var query = search ? search.value.trim().toLowerCase() : "";
      items.forEach(function (item) {
        var text = item.textContent.toLowerCase();
        item.hidden = query !== "" && text.indexOf(query) === -1;
      });
      updateCount();
    }

    if (search) {
      search.addEventListener("input", filter);
    }

    if (expand) {
      expand.addEventListener("click", function () {
        visibleItems().forEach(function (item) { item.open = true; });
      });
    }

    if (collapse) {
      collapse.addEventListener("click", function () {
        visibleItems().forEach(function (item) { item.open = false; });
      });
    }

    window.addEventListener("beforeprint", function () {
      items.forEach(function (item) { item.open = true; });
    });

    updateCount();
  }

  ready(init);
})();
