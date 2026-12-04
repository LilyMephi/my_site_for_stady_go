/* Progress tracker for the Middle Go course.
 *
 * Static site, no backend: progress is stored in localStorage for the current
 * browser. Export/import on the course map moves it between devices.
 *
 * UI is injected automatically:
 *   - lessons/0000-course-map.html  -> global bar + per-project cards
 *   - lessons/0001..0008-*.html     -> full milestone panel
 *   - projects/<project-id>/theory.html -> compact "theory read" panel
 */
(function () {
  "use strict";

  var STORAGE_KEY = "middle-go-progress-v1";
  var THEORY = "theory";

  var PROJECTS = [
    {
      id: "01-taskflow",
      num: "01",
      name: "TaskFlow",
      lesson: "0001-project-taskflow.html",
      milestones: [
        ["M0", "Каркас и окружение"],
        ["M1", "HTTP-скелет"],
        ["M2", "Схема и доступ к данным"],
        ["M3", "Аутентификация и CRUD"],
        ["M4", "Production hardening"],
        ["M5", "Тесты и CI"],
        ["M6", "Документация и защита"]
      ]
    },
    {
      id: "02-pulse",
      num: "02",
      name: "Pulse",
      lesson: "0002-project-pulse.html",
      milestones: [
        ["M0", "Инфраструктура"],
        ["M1", "Ingest API + outbox"],
        ["M2", "Relay в Kafka"],
        ["M3", "Консьюмеры"],
        ["M4", "Redis: кэш и лимиты"],
        ["M5", "Наблюдаемость и тесты"],
        ["M6", "Документация и защита"]
      ]
    },
    {
      id: "03-mesh",
      num: "03",
      name: "Mesh",
      lesson: "0003-project-mesh.html",
      milestones: [
        ["M0", "Контракты"],
        ["M1", "Auth-сервис"],
        ["M2", "Catalog и Orders"],
        ["M3", "REST gateway"],
        ["M4", "Kubernetes + Helm"],
        ["M5", "Observability и resilience"],
        ["M6", "Тесты и документация"]
      ]
    },
    {
      id: "04-ledger",
      num: "04",
      name: "Ledger",
      lesson: "0004-project-ledger.html",
      milestones: [
        ["M0", "Схема и инфраструктура"],
        ["M1", "Счета и двойная запись"],
        ["M2", "Переводы и идемпотентность"],
        ["M3", "Изоляция и конкурентность"],
        ["M4", "Антифрод и события"],
        ["M5", "Сверка и аналитика"],
        ["M6", "Тесты и документация"]
      ]
    },
    {
      id: "05-beacon",
      num: "05",
      name: "Beacon",
      lesson: "0005-project-beacon.html",
      milestones: [
        ["M0", "Baseline"],
        ["M1", "Метрики и SLO"],
        ["M2", "Профилирование"],
        ["M3", "Оптимизация"],
        ["M4", "Трейсы и логи"],
        ["M5", "Нагрузка и soak"],
        ["M6", "Отчёт и защита"]
      ]
    },
    {
      id: "06-operator",
      num: "06",
      name: "Operator",
      lesson: "0006-project-operator.html",
      milestones: [
        ["M0", "Окружение"],
        ["M1", "CRD и API"],
        ["M2", "Reconciler"],
        ["M3", "Webhooks и RBAC"],
        ["M4", "Helm + Terraform"],
        ["M5", "GitOps и CI/CD"],
        ["M6", "Тесты и документация"]
      ]
    },
    {
      id: "07-gate",
      num: "07",
      name: "Gate",
      lesson: "0007-project-gate.html",
      milestones: [
        ["M0", "HTTP-proxy"],
        ["M1", "TLS и PKI"],
        ["M2", "Rate limit и resilience"],
        ["M3", "Graceful reload и Linux"],
        ["M4", "Observability"],
        ["M5", "Security и нагрузка"],
        ["M6", "Документация"]
      ]
    },
    {
      id: "08-sage",
      num: "08",
      name: "Sage",
      lesson: "0008-project-sage.html",
      milestones: [
        ["M0", "Каркас"],
        ["M1", "Ingestion и chunking"],
        ["M2", "Эмбеддинги и индекс"],
        ["M3", "Retrieval"],
        ["M4", "Генерация"],
        ["M5", "Eval и observability"],
        ["M6", "Capstone-интеграция"]
      ]
    }
  ];

  function emptyState() {
    return { version: 1, projects: {} };
  }

  function loadState() {
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return emptyState();
      var data = JSON.parse(raw);
      if (!data || data.version !== 1 || !data.projects || typeof data.projects !== "object") {
        return emptyState();
      }
      return data;
    } catch (err) {
      return emptyState();
    }
  }

  function saveState(state) {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (err) {
      /* localStorage can be blocked on file:// or in private mode */
    }
  }

  function getProjectState(state, project) {
    if (!state.projects[project.id]) {
      state.projects[project.id] = { steps: {}, note: "" };
    }
    var ps = state.projects[project.id];
    if (!ps.steps || typeof ps.steps !== "object") ps.steps = {};
    if (typeof ps.note !== "string") ps.note = "";
    return ps;
  }

  function allSteps(project) {
    return [THEORY].concat(project.milestones.map(function (m) { return m[0]; }));
  }

  function projectStats(project, ps) {
    var steps = allSteps(project);
    var done = steps.filter(function (s) { return !!ps.steps[s]; }).length;
    return {
      done: done,
      total: steps.length,
      percent: Math.round((done / steps.length) * 100)
    };
  }

  function overallStats(state) {
    var done = 0;
    var total = 0;
    PROJECTS.forEach(function (project) {
      var stats = projectStats(project, getProjectState(state, project));
      done += stats.done;
      total += stats.total;
    });
    return { done: done, total: total, percent: total ? Math.round((done / total) * 100) : 0 };
  }

  function statusOf(stats) {
    if (stats.done === 0) return { label: "Не начат", cls: "todo" };
    if (stats.done === stats.total) return { label: "Готово", cls: "done" };
    return { label: "В процессе", cls: "active" };
  }

  function stepLabel(project, step) {
    if (step === THEORY) return "Прочитать теорию проекта";
    for (var i = 0; i < project.milestones.length; i++) {
      if (project.milestones[i][0] === step) {
        return project.milestones[i][0] + " · " + project.milestones[i][1];
      }
    }
    return step;
  }

  function nextStep(project, ps) {
    var steps = allSteps(project);
    for (var i = 0; i < steps.length; i++) {
      if (!ps.steps[steps[i]]) return steps[i];
    }
    return null;
  }

  function nextOverall(state) {
    for (var i = 0; i < PROJECTS.length; i++) {
      var project = PROJECTS[i];
      var step = nextStep(project, getProjectState(state, project));
      if (step) return { project: project, step: step };
    }
    return null;
  }

  function setStep(project, step, done) {
    var state = loadState();
    var ps = getProjectState(state, project);
    if (done) ps.steps[step] = true;
    else delete ps.steps[step];
    saveState(state);
    document.dispatchEvent(new CustomEvent("progresschange", { detail: { project: project.id } }));
  }

  function clearProject(project) {
    var state = loadState();
    delete state.projects[project.id];
    saveState(state);
    document.dispatchEvent(new CustomEvent("progresschange", { detail: { project: project.id } }));
  }

  function clearAll() {
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch (err) {
      /* ignored */
    }
    document.dispatchEvent(new CustomEvent("progresschange", { detail: { project: null } }));
  }

  function element(html) {
    var template = document.createElement("template");
    template.innerHTML = html.trim();
    return template.content.firstElementChild;
  }

  function insertAfterMetaGrid(panel) {
    var main = document.querySelector("main");
    if (!main) return false;
    var meta = main.querySelector(".meta-grid");
    if (meta) {
      meta.insertAdjacentElement("afterend", panel);
    } else {
      var heading = main.querySelector("h1");
      if (heading) heading.insertAdjacentElement("afterend", panel);
      else main.insertBefore(panel, main.firstChild);
    }
    return true;
  }

  function projectFromPage() {
    var path = window.location.pathname;
    for (var i = 0; i < PROJECTS.length; i++) {
      var project = PROJECTS[i];
      if (path.endsWith("/lessons/" + project.lesson)) return project;
      if (path.endsWith("/projects/" + project.id + "/theory.html")) return project;
    }
    return null;
  }

  function isCourseMap() {
    return window.location.pathname.endsWith("/lessons/0000-course-map.html") ||
      window.location.pathname.endsWith("/0000-course-map.html");
  }

  function isTheoryPage() {
    return window.location.pathname.endsWith("/theory.html");
  }

  function renderCourseMap() {
    var main = document.querySelector("main");
    if (!main || main.querySelector("#progress")) return;

    var panel = element(
      '<section class="progress-panel progress-global" id="progress">' +
        '<div class="progress-panel-head">' +
          '<div><span class="kicker">Прогресс курса</span><h2 data-title>0 из 64 шагов</h2></div>' +
          '<span class="progress-percent" data-percent>0%</span>' +
        '</div>' +
        '<div class="progress-track"><div class="progress-fill" data-fill></div></div>' +
        '<p class="progress-next" data-next></p>' +
        '<div class="progress-actions">' +
          '<a class="button primary" data-continue href="#">Продолжить</a>' +
          '<button class="button ghost" type="button" data-export>Экспорт</button>' +
          '<button class="button ghost" type="button" data-import>Импорт</button>' +
          '<button class="button ghost" type="button" data-reset>Сбросить</button>' +
          '<input type="file" accept="application/json" data-file hidden>' +
        '</div>' +
        '<p class="progress-hint">Прогресс хранится в этом браузере. Для другого устройства — экспорт/импорт.</p>' +
      '</section>'
    );

    insertAfterMetaGrid(panel);

    var titleEl = panel.querySelector("[data-title]");
    var percentEl = panel.querySelector("[data-percent]");
    var fillEl = panel.querySelector("[data-fill]");
    var nextEl = panel.querySelector("[data-next]");
    var continueEl = panel.querySelector("[data-continue]");
    var fileEl = panel.querySelector("[data-file]");

    function updateCards(state) {
      var current = nextOverall(state);
      document.querySelectorAll(".project-card").forEach(function (card) {
        var href = card.getAttribute("href") || "";
        var project = null;
        for (var i = 0; i < PROJECTS.length; i++) {
          if (href.endsWith(PROJECTS[i].lesson)) {
            project = PROJECTS[i];
            break;
          }
        }
        if (!project) return;

        var stats = projectStats(project, getProjectState(state, project));
        var status = statusOf(stats);
        card.classList.toggle("is-current", !!(current && current.project.id === project.id));
        var box = card.querySelector(".card-progress");
        if (!box) {
          box = element('<div class="card-progress"></div>');
          card.appendChild(box);
        }
        box.innerHTML =
          '<div class="card-progress-meta">' +
            '<span class="progress-state ' + status.cls + '">' + status.label + '</span>' +
            '<span class="card-count">' + stats.done + "/" + stats.total + '</span>' +
          '</div>' +
          '<div class="mini-track"><div class="mini-fill" style="width:' + stats.percent + '%"></div></div>';
      });
    }

    function update() {
      var state = loadState();
      var stats = overallStats(state);
      titleEl.textContent = stats.done + " из " + stats.total + " шагов";
      percentEl.textContent = stats.percent + "%";
      fillEl.style.width = stats.percent + "%";

      var next = nextOverall(state);
      if (next) {
        var lead = stats.done === 0 ? "Начните с" : "Вы остановились на";
        nextEl.innerHTML = lead + ": <strong>Проект " + next.project.num + " · " +
          next.project.name + "</strong> — " + stepLabel(next.project, next.step) + ".";
        continueEl.hidden = false;
        continueEl.href = next.step === THEORY
          ? "../projects/" + next.project.id + "/theory.html"
          : next.project.lesson;
        continueEl.textContent = "Продолжить";
      } else {
        nextEl.textContent = "Все 8 проектов пройдены. Можно переходить к mock-интервью и резюме.";
        continueEl.hidden = true;
      }

      updateCards(state);
    }

    panel.querySelector("[data-export]").addEventListener("click", function () {
      var state = loadState();
      var blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
      var link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "middle-go-progress.json";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
    });

    panel.querySelector("[data-import]").addEventListener("click", function () {
      fileEl.click();
    });

    fileEl.addEventListener("change", function () {
      var file = fileEl.files && fileEl.files[0];
      if (!file) return;
      var reader = new FileReader();
      reader.onload = function () {
        try {
          var data = JSON.parse(String(reader.result));
          if (!data || data.version !== 1 || !data.projects || typeof data.projects !== "object") {
            throw new Error("bad format");
          }
          window.localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
          window.location.reload();
        } catch (err) {
          window.alert("Не удалось импортировать прогресс: файл повреждён или имеет неверный формат.");
        }
      };
      reader.readAsText(file);
    });

    panel.querySelector("[data-reset]").addEventListener("click", function () {
      if (window.confirm("Сбросить весь прогресс курса? Это действие нельзя отменить.")) {
        clearAll();
        update();
      }
    });

    document.addEventListener("progresschange", update);
    window.addEventListener("storage", update);
    update();
  }

  function milestoneHTML(project, compact) {
    var parts = [
      '<label class="milestone" data-step="' + THEORY + '">' +
        '<input type="checkbox" data-step="' + THEORY + '">' +
        '<span>Теория прочитана</span>' +
      '</label>'
    ];
    if (!compact) {
      project.milestones.forEach(function (m) {
        parts.push(
          '<label class="milestone" data-step="' + m[0] + '">' +
            '<input type="checkbox" data-step="' + m[0] + '">' +
            '<span>' + m[0] + ' · ' + m[1] + '</span>' +
          '</label>'
        );
      });
    }
    return parts.join("");
  }

  function renderProject(project, compact) {
    var main = document.querySelector("main");
    if (!main || main.querySelector("#progress")) return;

    var panel = element(
      '<section class="progress-panel' + (compact ? ' progress-compact' : '') + '" id="progress">' +
        '<div class="progress-panel-head">' +
          '<div><span class="kicker">Прогресс проекта</span><h2>Проект ' + project.num + ' · ' + project.name + '</h2></div>' +
          '<span class="progress-percent" data-percent>0%</span>' +
        '</div>' +
        '<div class="progress-track"><div class="progress-fill" data-fill></div></div>' +
        '<div class="progress-meta">' +
          '<span class="progress-state todo" data-state>Не начат</span>' +
          '<span class="progress-count" data-count></span>' +
        '</div>' +
        '<div class="milestone-list">' + milestoneHTML(project, compact) + '</div>' +
        '<p class="progress-next" data-next></p>' +
        (!compact
          ? '<label class="progress-note-label">Заметка' +
              '<textarea class="progress-note" rows="3" placeholder="Где остановилась, что осталось, что застряло…"></textarea>' +
            '</label>' +
            '<div class="progress-actions"><button class="button ghost" type="button" data-reset>Сбросить проект</button></div>'
          : '<div class="progress-actions">' +
              '<a class="button primary" href="../../lessons/' + project.lesson + '">Открыть чек-лист проекта →</a>' +
            '</div>') +
      '</section>'
    );

    insertAfterMetaGrid(panel);

    var fillEl = panel.querySelector("[data-fill]");
    var percentEl = panel.querySelector("[data-percent]");
    var stateEl = panel.querySelector("[data-state]");
    var countEl = panel.querySelector("[data-count]");
    var nextEl = panel.querySelector("[data-next]");
    var noteEl = panel.querySelector(".progress-note");
    var noteTimer = null;

    function update() {
      var state = loadState();
      var ps = getProjectState(state, project);
      var stats = projectStats(project, ps);
      var status = statusOf(stats);
      var next = nextStep(project, ps);

      fillEl.style.width = stats.percent + "%";
      percentEl.textContent = stats.percent + "%";
      stateEl.textContent = status.label;
      stateEl.className = "progress-state " + status.cls;
      countEl.textContent = stats.done + " из " + stats.total + " шагов";

      if (next) {
        nextEl.innerHTML = "Следующий шаг: <strong>" + stepLabel(project, next) + "</strong>.";
      } else {
        nextEl.textContent = "Все шаги проекта пройдены. Можно переходить к mock-интервью.";
      }

      panel.querySelectorAll(".milestone").forEach(function (label) {
        var step = label.getAttribute("data-step");
        var done = !!ps.steps[step];
        label.classList.toggle("is-done", done);
        label.classList.toggle("is-next", step === next);
        var checkbox = label.querySelector("input");
        if (checkbox) checkbox.checked = done;
      });

      if (noteEl && document.activeElement !== noteEl) {
        noteEl.value = ps.note || "";
      }
    }

    panel.addEventListener("change", function (event) {
      var checkbox = event.target.closest('input[type="checkbox"][data-step]');
      if (!checkbox) return;
      setStep(project, checkbox.getAttribute("data-step"), checkbox.checked);
    });

    if (noteEl) {
      noteEl.addEventListener("input", function () {
        window.clearTimeout(noteTimer);
        noteTimer = window.setTimeout(function () {
          var state = loadState();
          getProjectState(state, project).note = noteEl.value;
          saveState(state);
        }, 350);
      });
    }

    var reset = panel.querySelector("[data-reset]");
    if (reset) {
      reset.addEventListener("click", function () {
        if (window.confirm("Сбросить прогресс проекта " + project.num + " · " + project.name + "?")) {
          clearProject(project);
        }
      });
    }

    document.addEventListener("progresschange", function (event) {
      if (!event.detail || event.detail.project === project.id) update();
    });
    window.addEventListener("storage", update);
    update();
  }

  function init() {
    if (isCourseMap()) {
      renderCourseMap();
      return;
    }
    var project = projectFromPage();
    if (project) {
      renderProject(project, isTheoryPage());
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
