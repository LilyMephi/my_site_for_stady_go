/* Scored knowledge-check page.
 *
 * Markup:
 * <div data-test data-test-key="optional-storage-key">
 *   <section data-test-section>
 *     <div class="quiz" data-test-question data-explanation="...">
 *       <p class="quiz-q">...</p>
 *       <div class="quiz-options">
 *         <button type="button" data-correct="true">...</button>
 *       </div>
 *       <p class="quiz-feedback" aria-live="polite"></p>
 *     </div>
 *   </section>
 * </div>
 */
(function () {
  "use strict";

  var RU = document.documentElement.lang === "ru";
  function t(en, ru) { return RU ? ru : en; }

  var DEFAULT_BEST_KEY = "middle-go-test-best-v1";

  function ready(fn) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fn);
    } else {
      fn();
    }
  }

  function loadBest(key) {
    try {
      var raw = window.localStorage.getItem(key);
      var value = raw ? parseInt(raw, 10) : 0;
      return Number.isFinite(value) ? value : 0;
    } catch (err) {
      return 0;
    }
  }

  function saveBest(key, value) {
    try {
      window.localStorage.setItem(key, String(value));
    } catch (err) {
      /* localStorage may be blocked on file:// */
    }
  }

  function init() {
    var root = document.querySelector("[data-test]");
    if (!root) return;

    var bestKey = root.getAttribute("data-test-key") || DEFAULT_BEST_KEY;
    var questions = Array.prototype.slice.call(root.querySelectorAll("[data-test-question]"));
    if (!questions.length) return;

    var total = questions.length;
    var best = loadBest(bestKey);
    var answeredEl = document.querySelector("[data-test-answered]");
    var correctEl = document.querySelector("[data-test-correct]");
    var percentEl = document.querySelector("[data-test-percent]");
    var fillEl = document.querySelector("[data-test-fill]");
    var resultEl = document.querySelector("[data-test-result]");
    var bestEl = document.querySelector("[data-test-best]");
    var resetEl = document.querySelector("[data-test-reset]");

    function renderBest() {
      if (bestEl) {
        bestEl.textContent = best > 0 ? t("Best result: ", "Лучший результат: ") + best + t(" of ", " из ") + total : t("Best result: —", "Лучший результат: —");
      }
    }

    function update() {
      var answered = 0;
      var correct = 0;

      questions.forEach(function (question) {
        if (question.getAttribute("data-answered") === "true") {
          answered += 1;
          if (question.getAttribute("data-result") === "correct") correct += 1;
        }
      });

      var answeredPercent = Math.round((answered / total) * 100);
      var correctPercent = Math.round((correct / total) * 100);

      if (answeredEl) answeredEl.textContent = answered + " / " + total;
      if (correctEl) correctEl.textContent = String(correct);
      if (percentEl) percentEl.textContent = correctPercent + "%";
      if (fillEl) fillEl.style.width = answeredPercent + "%";

      if (answered === total && resultEl) {
        resultEl.hidden = false;
        resultEl.classList.remove("is-good", "is-bad");
        var message;
        if (correctPercent >= 80) {
          resultEl.classList.add("is-good");
          message = t("Excellent: ", "Отлично: ") + correct + t(" of ", " из ") + total + t(". You can move on to mock interviews.", ". Можно переходить к мок-интервью.");
        } else if (correctPercent >= 60) {
          resultEl.classList.add("is-good");
          message = t("Good: ", "Хорошо: ") + correct + t(" of ", " из ") + total + t(". Review the topics where you made mistakes.", ". Повторите темы, в которых были ошибки.");
        } else {
          resultEl.classList.add("is-bad");
          message = t("So far ", "Пока ") + correct + t(" of ", " из ") + total + t(". Re-read the theory on weak topics and take the test again.", ". Перечитайте теорию по слабым темам и пройдите тест снова.");
        }
        resultEl.innerHTML = "<strong>" + message + "</strong>";

        if (correct > best) {
          best = correct;
          saveBest(bestKey, best);
          renderBest();
        }
      } else if (resultEl) {
        resultEl.hidden = true;
      }
    }

    questions.forEach(function (question) {
      var buttons = Array.prototype.slice.call(question.querySelectorAll(".quiz-options button"));
      var feedback = question.querySelector(".quiz-feedback");
      var explanation = question.getAttribute("data-explanation") || "";

      buttons.forEach(function (button) {
        button.addEventListener("click", function () {
          if (question.getAttribute("data-answered") === "true") return;
          question.setAttribute("data-answered", "true");

          var isCorrect = button.getAttribute("data-correct") === "true";
          question.setAttribute("data-result", isCorrect ? "correct" : "wrong");

          buttons.forEach(function (item) {
            item.disabled = true;
            if (item.getAttribute("data-correct") === "true") {
              item.classList.add("is-correct");
            }
          });
          if (!isCorrect) button.classList.add("is-wrong");

          if (feedback) {
            feedback.textContent = (isCorrect ? t("Correct. ", "Верно. ") : t("Incorrect. ", "Неверно. ")) + explanation;
            feedback.className = "quiz-feedback " + (isCorrect ? "ok" : "bad");
          }

          update();
        });
      });
    });

    if (resetEl) {
      resetEl.addEventListener("click", function () {
        questions.forEach(function (question) {
          question.removeAttribute("data-answered");
          question.removeAttribute("data-result");
          var feedback = question.querySelector(".quiz-feedback");
          if (feedback) {
            feedback.textContent = "";
            feedback.className = "quiz-feedback";
          }
          question.querySelectorAll(".quiz-options button").forEach(function (button) {
            button.disabled = false;
            button.classList.remove("is-correct", "is-wrong");
          });
        });
        update();
        root.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }

    renderBest();
    update();
  }

  ready(init);
})();
