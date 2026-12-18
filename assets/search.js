/* Site-wide search. Static index, no backend.
   Loaded with defer from the shared page shell. */
(function () {
  "use strict";

  var RU = document.documentElement.lang === "ru";
  function t(en, ru) { return RU ? ru : en; }

  var script = document.currentScript || document.querySelector("script[data-root]");
  var root = (script && script.dataset.root) || "";
  var button = document.querySelector("[data-search-open]");
  if (!button) return;

  button.hidden = false;

  var overlay = null;
  var dialog = null;
  var input = null;
  var results = null;
  var count = null;
  var items = null;
  var loading = false;
  var selected = -1;
  var lastFocus = null;

  function normalize(value) {
    return String(value || "")
      .toLowerCase()
      .replace(/\s+/g, " ")
      .trim();
  }

  function loadIndex() {
    if (items || loading) return Promise.resolve(items);
    loading = true;
    return fetch(root + "search-index.json", { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) throw new Error("search index: " + response.status);
        return response.json();
      })
      .then(function (data) {
        items = Array.isArray(data.items) ? data.items : [];
        items = items.filter(function (item) {
          var href = String(item.u || "");
          var isRu = href.indexOf(".ru.html") !== -1;
          return RU ? isRu : !isRu;
        });
        loading = false;
        return items;
      })
      .catch(function () {
        items = [];
        loading = false;
        return items;
      });
  }

  function build() {
    overlay = document.createElement("div");
    overlay.className = "search-overlay";
    overlay.hidden = true;
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", t("Search the site", "Поиск по сайту"));

    dialog = document.createElement("div");
    dialog.className = "search-dialog";

    var field = document.createElement("div");
    field.className = "search-field";

    var label = document.createElement("label");
    label.setAttribute("for", "site-search-input");
    label.textContent = t("Search", "Поиск");

    input = document.createElement("input");
    input.className = "search-input";
    input.id = "site-search-input";
    input.type = "search";
    input.autocomplete = "off";
    input.spellcheck = false;
    input.placeholder = t("Topic, project, term…", "Тема, проект, термин…");
    input.setAttribute("aria-controls", "site-search-results");

    var close = document.createElement("button");
    close.className = "search-close";
    close.type = "button";
    close.textContent = "Esc";

    field.appendChild(label);
    field.appendChild(input);
    field.appendChild(close);

    count = document.createElement("p");
    count.className = "search-count";
    count.setAttribute("aria-live", "polite");

    results = document.createElement("ul");
    results.className = "search-results";
    results.id = "site-search-results";

    var hint = document.createElement("p");
    hint.className = "search-hint";
    hint.textContent = t("↑ ↓ — select · Enter — open", "↑ ↓ — выбрать · Enter — открыть");

    dialog.appendChild(field);
    dialog.appendChild(count);
    dialog.appendChild(results);
    dialog.appendChild(hint);
    overlay.appendChild(dialog);
    document.body.appendChild(overlay);

    overlay.addEventListener("click", function (event) {
      if (event.target === overlay) closeSearch();
    });
    overlay.addEventListener("keydown", function (event) {
      if (event.key !== "Tab") return;
      var focusable = overlay.querySelectorAll("a[href], button, input");
      if (!focusable.length) return;
      var first = focusable[0];
      var last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });
    close.addEventListener("click", closeSearch);
    input.addEventListener("input", runSearch);
    input.addEventListener("keydown", onInputKey);
  }

  function openSearch() {
    if (!overlay) build();
    lastFocus = document.activeElement;
    overlay.hidden = false;
    document.body.classList.add("search-open");
    input.value = "";
    count.textContent = t("Loading…", "Загрузка…");
    results.replaceChildren();
    input.focus();
    loadIndex().then(function () {
      count.textContent = items.length ? t("Start typing a query", "Начните вводить запрос") : t("Search index is unavailable", "Поисковый индекс недоступен");
    });
  }

  function closeSearch() {
    if (!overlay || overlay.hidden) return;
    overlay.hidden = true;
    document.body.classList.remove("search-open");
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  function score(item, tokens, phrase) {
    var heading = normalize(item.h);
    var title = normalize(item.t);
    var body = normalize(item.x);
    var haystack = heading + " " + title + " " + body + " " + normalize(item.u);
    var total = 0;
    for (var i = 0; i < tokens.length; i += 1) {
      if (haystack.indexOf(tokens[i]) === -1) return -1;
    }
    if (phrase && heading.indexOf(phrase) !== -1) total += 12;
    if (phrase && title.indexOf(phrase) !== -1) total += 6;
    for (var j = 0; j < tokens.length; j += 1) {
      if (heading.indexOf(tokens[j]) !== -1) total += 5;
      if (title.indexOf(tokens[j]) !== -1) total += 3;
      if (body.indexOf(tokens[j]) !== -1) total += 1;
    }
    return total;
  }

  function runSearch() {
    if (!items) return;
    var query = normalize(input.value);
    selected = -1;
    results.replaceChildren();
    if (!query) {
      count.textContent = items.length ? t("Start typing a query", "Начните вводить запрос") : t("Search index is unavailable", "Поисковый индекс недоступен");
      return;
    }
    var tokens = query.split(" ").filter(Boolean);
    var matches = [];
    for (var i = 0; i < items.length; i += 1) {
      var value = score(items[i], tokens, query);
      if (value >= 0) matches.push({ item: items[i], score: value });
    }
    matches.sort(function (a, b) {
      return b.score - a.score || a.item.u.localeCompare(b.item.u);
    });
    matches = matches.slice(0, 25);
    count.textContent = matches.length ? t("Found: ", "Найдено: ") + matches.length : t("Nothing found", "Ничего не найдено");

    for (var j = 0; j < matches.length; j += 1) {
      results.appendChild(renderItem(matches[j].item));
    }
  }

  function renderItem(item) {
    var li = document.createElement("li");
    li.className = "search-result";
    var link = document.createElement("a");
    link.href = root + item.u;
    var title = document.createElement("span");
    title.className = "search-title";
    title.textContent = item.t;
    var heading = document.createElement("span");
    heading.className = "search-heading";
    heading.textContent = item.h || item.t;
    link.appendChild(title);
    link.appendChild(heading);
    if (item.x) {
      var excerpt = document.createElement("span");
      excerpt.className = "search-excerpt";
      excerpt.textContent = item.x;
      link.appendChild(excerpt);
    }
    li.appendChild(link);
    return li;
  }

  function links() {
    return Array.prototype.slice.call(results.querySelectorAll("a"));
  }

  function select(index) {
    var all = links();
    if (!all.length) return;
    if (selected >= 0 && all[selected]) all[selected].classList.remove("is-selected");
    selected = (index + all.length) % all.length;
    all[selected].classList.add("is-selected");
    all[selected].focus();
  }

  function onInputKey(event) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      select(selected + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      select(selected - 1);
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeSearch();
    }
  }

  document.addEventListener("keydown", function (event) {
    var key = event.key.toLowerCase();
    if ((event.metaKey || event.ctrlKey) && key === "k") {
      event.preventDefault();
      if (overlay && !overlay.hidden) closeSearch();
      else openSearch();
    } else if (event.key === "Escape" && overlay && !overlay.hidden) {
      closeSearch();
    }
  });

  button.addEventListener("click", openSearch);
})();
