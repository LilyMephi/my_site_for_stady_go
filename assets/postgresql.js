/* PostgreSQL section: block progress, task tracker and section filters.
 *
 * Static site, no backend. Progress is stored in localStorage for the current
 * browser:
 *   middle-go-pg-progress-v1   — chapter completion on the hub and chapters;
 *   middle-go-pg-practice-v1   — checked exercises on practice.html.
 */
(function () {
  "use strict";

  var RU = document.documentElement.lang === "ru";
  function t(en, ru) { return RU ? ru : en; }
  function localized(page) { return RU ? page.replace(/\.html$/, ".ru.html") : page; }

  var BLOCK_KEY = "middle-go-pg-progress-v1";
  var TASK_KEY = "middle-go-pg-practice-v1";

  var BLOCKS = [
    { id: "01", slug: "01-sql-basics.html", label: "SQL" },
    { id: "02", slug: "02-schema-design.html", label: "Schema" },
    { id: "03", slug: "03-transactions-concurrency.html", label: "Transactions" },
    { id: "04", slug: "04-idempotency-outbox.html", label: "Idempotency" },
    { id: "05", slug: "05-performance-mvcc.html", label: "Performance" },
    { id: "06", slug: "06-go-ecosystem.html", label: "Go" }
  ];
  var BLOCK_LABELS_RU = { "01": "SQL", "02": "Схема", "03": "Транзакции", "04": "Идемпотентность", "05": "Производительность", "06": "Go" };
  function blockLabel(block) { return RU ? BLOCK_LABELS_RU[block.id] : block.label; }

  function ready(fn) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fn);
    } else {
      fn();
    }
  }

  function readState(key, shape) {
    try {
      var raw = window.localStorage.getItem(key);
      if (!raw) return shape();
      var data = JSON.parse(raw);
      if (!data || data.version !== 1) return shape();
      return data;
    } catch (err) {
      return shape();
    }
  }

  function writeState(key, state) {
    try {
      window.localStorage.setItem(key, JSON.stringify(state));
    } catch (err) {
      /* localStorage may be blocked on file:// or in private mode */
    }
  }

  function blockState() {
    return readState(BLOCK_KEY, function () {
      return { version: 1, blocks: {} };
    }).blocks || {};
  }

  function blockDone(state, id) {
    return !!(state[id]);
  }

  function firstOpenBlock(state) {
    for (var i = 0; i < BLOCKS.length; i++) {
      if (!blockDone(state, BLOCKS[i].id)) return BLOCKS[i];
    }
    return null;
  }

  function doneCount(state) {
    return BLOCKS.filter(function (block) {
      return blockDone(state, block.id);
    }).length;
  }

  function updateChapterCheckbox() {
    var checkbox = document.querySelector("[data-pg-block]");
    if (!checkbox) return;
    var id = checkbox.getAttribute("data-pg-block");
    var state = blockState();
    checkbox.checked = blockDone(state, id);
    checkbox.addEventListener("change", function () {
      var next = blockState();
      if (checkbox.checked) next[id] = true;
      else delete next[id];
      writeState(BLOCK_KEY, { version: 1, blocks: next });
      document.dispatchEvent(new CustomEvent("pgprogresschange"));
    });
  }

  function updateHubProgress() {
    var panel = document.querySelector("[data-pg-progress]");
    if (!panel) return;

    var title = panel.querySelector("[data-pg-title]");
    var percentEl = panel.querySelector("[data-pg-percent]");
    var fillEl = panel.querySelector("[data-pg-fill]");
    var nextEl = panel.querySelector("[data-pg-next]");
    var continueEl = panel.querySelector("[data-pg-continue]");
    var resetEl = panel.querySelector("[data-pg-reset]");

    function update() {
      var state = blockState();
      var done = doneCount(state);
      var percent = Math.round((done / BLOCKS.length) * 100);
      title.textContent = RU ? done + " из " + BLOCKS.length + " блоков" : done + " of " + BLOCKS.length + " blocks";
      percentEl.textContent = percent + "%";
      fillEl.style.width = percent + "%";

      document.querySelectorAll("[data-pg-card]").forEach(function (card) {
        var id = card.getAttribute("data-pg-card");
        var isDone = blockDone(state, id);
        var stateEl = card.querySelector("[data-pg-card-state]");
        var countEl = card.querySelector("[data-pg-card-count]");
        var barEl = card.querySelector("[data-pg-card-fill]");
        var parent = card.closest(".pg-card");
        if (parent) {
          parent.classList.toggle("is-done", isDone);
          parent.classList.toggle("is-next", !isDone && firstOpenBlock(state) && firstOpenBlock(state).id === id);
        }
        if (stateEl) {
          stateEl.textContent = isDone ? t("Done", "Готово") : t("Not started", "Не начат");
          stateEl.className = "progress-state " + (isDone ? "done" : "todo");
        }
        if (countEl) countEl.textContent = isDone ? "1 / 1" : "0 / 1";
        if (barEl) barEl.style.width = isDone ? "100%" : "0%";
      });

      var next = firstOpenBlock(state);
      if (next) {
        nextEl.innerHTML = t("Next step: <strong>Block ", "Следующий шаг: <strong>Блок ") + next.id + " · " + blockLabel(next) + "</strong>.";
        continueEl.hidden = false;
        continueEl.href = localized(next.slug);
        continueEl.textContent = done === 0 ? t("Start", "Начать") : t("Continue", "Продолжить");
      } else {
        nextEl.textContent = t("All 6 blocks complete. Test yourself or move on to practice.", "Все 6 блоков пройдены. Проверьте себя тестом или переходите к практике.");
        continueEl.hidden = true;
      }
    }

    resetEl.addEventListener("click", function () {
      if (!window.confirm(t("Reset PostgreSQL block progress?", "Сбросить прогресс по блокам PostgreSQL?"))) return;
      try {
        window.localStorage.removeItem(BLOCK_KEY);
      } catch (err) {
        /* ignored */
      }
      update();
      document.dispatchEvent(new CustomEvent("pgprogresschange"));
    });

    document.addEventListener("pgprogresschange", update);
    window.addEventListener("storage", update);
    update();
  }

  function setupFilters() {
    var cards = Array.prototype.slice.call(document.querySelectorAll("[data-pg-cards] .pg-card"));
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-pg-filter] button"));
    var search = document.querySelector("[data-pg-search]");
    var empty = document.querySelector("[data-pg-empty]");
    if (!cards.length) return;

    var activeProject = "all";

    function apply() {
      var query = search ? search.value.trim().toLowerCase() : "";
      var visible = 0;
      cards.forEach(function (card) {
        var projects = (card.getAttribute("data-projects") || "").split(/\s+/);
        var projectMatch = activeProject === "all" || projects.indexOf(activeProject) !== -1;
        var haystack = (card.textContent + " " + (card.getAttribute("data-search") || "")).toLowerCase();
        var textMatch = !query || haystack.indexOf(query) !== -1;
        var show = projectMatch && textMatch;
        card.hidden = !show;
        if (show) visible += 1;
      });
      if (empty) empty.classList.toggle("is-visible", visible === 0);
    }

    buttons.forEach(function (button) {
      button.addEventListener("click", function () {
        buttons.forEach(function (item) { item.classList.remove("is-active"); });
        button.classList.add("is-active");
        activeProject = button.getAttribute("data-filter") || "all";
        apply();
      });
    });

    if (search) search.addEventListener("input", apply);
    apply();
  }

  function setupPageFilter() {
    var input = document.querySelector("[data-pg-filter-page]");
    if (!input) return;

    var sections = Array.prototype.slice.call(
      document.querySelectorAll("main .theory-content > section.level2")
    );
    var count = document.querySelector("[data-pg-filter-count]");
    var empty = document.querySelector("[data-pg-empty]");
    if (!sections.length) return;

    function apply() {
      var query = input.value.trim().toLowerCase();
      var visible = 0;
      sections.forEach(function (section) {
        var match = !query || section.textContent.toLowerCase().indexOf(query) !== -1;
        section.hidden = !match;
        if (match) visible += 1;
      });
      if (count) {
        count.textContent = RU
          ? (query ? "Показано " + visible + " из " + sections.length + " разделов" : sections.length + " разделов")
          : (query ? "Showing " + visible + " of " + sections.length + " sections" : sections.length + " sections");
      }
      if (empty) empty.classList.toggle("is-visible", query !== "" && visible === 0);
    }

    input.addEventListener("input", apply);
    apply();
  }

  function setupPractice() {
    var panel = document.querySelector("[data-pg-task-progress]");
    if (!panel) return;

    var sections = Array.prototype.slice.call(
      document.querySelectorAll("main .theory-content section.level3")
    );
    var tasks = [];

    sections.forEach(function (section) {
      var heading = section.querySelector("h3");
      if (!heading) return;
      var match = heading.textContent.trim().match(/^(\d+\.\d+)\./);
      if (!match) return;
      var key = match[1];

      var label = document.createElement("label");
      label.className = "pg-task";
      var checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.setAttribute("data-pg-task", key);
      var text = document.createElement("span");
      while (heading.firstChild) text.appendChild(heading.firstChild);
      label.appendChild(checkbox);
      label.appendChild(text);
      heading.appendChild(label);
      tasks.push({ key: key, checkbox: checkbox });
    });

    if (!tasks.length) return;

    function loadTasks() {
      return readState(TASK_KEY, function () {
        return { version: 1, tasks: {} };
      }).tasks || {};
    }

    function saveTasks(state) {
      writeState(TASK_KEY, { version: 1, tasks: state });
    }

    var title = panel.querySelector("[data-pg-task-title]");
    var percentEl = panel.querySelector("[data-pg-task-percent]");
    var fillEl = panel.querySelector("[data-pg-task-fill]");
    var resetEl = panel.querySelector("[data-pg-task-reset]");

    function update() {
      var state = loadTasks();
      var done = tasks.filter(function (task) { return !!state[task.key]; }).length;
      var percent = Math.round((done / tasks.length) * 100);
      if (title) title.textContent = RU ? done + " из " + tasks.length + " задач" : done + " of " + tasks.length + " tasks";
      if (percentEl) percentEl.textContent = percent + "%";
      if (fillEl) fillEl.style.width = percent + "%";
      tasks.forEach(function (task) {
        task.checkbox.checked = !!state[task.key];
      });
    }

    tasks.forEach(function (task) {
      task.checkbox.addEventListener("change", function () {
        var state = loadTasks();
        if (task.checkbox.checked) state[task.key] = true;
        else delete state[task.key];
        saveTasks(state);
        update();
      });
    });

    if (resetEl) {
      resetEl.addEventListener("click", function () {
        if (!window.confirm(t("Reset practice checkmarks?", "Сбросить отметки практики?"))) return;
        try {
          window.localStorage.removeItem(TASK_KEY);
        } catch (err) {
          /* ignored */
        }
        update();
      });
    }

    window.addEventListener("storage", update);
    update();
  }

  ready(function () {
    updateChapterCheckbox();
    updateHubProgress();
    setupFilters();
    setupPageFilter();
    setupPractice();
  });
})();
