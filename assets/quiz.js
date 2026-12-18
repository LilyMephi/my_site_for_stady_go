/* Quiz widget: immediate feedback, keyboard-friendly, printable.
   Markup:
   <div class="quiz" data-explanation="...">
     <p class="quiz-q">Question</p>
     <div class="quiz-options">
       <button data-correct="true">Answer</button>
     </div>
     <p class="quiz-feedback" aria-live="polite"></p>
   </div>
*/
(function () {
  "use strict";

  var RU = document.documentElement.lang === "ru";
  function t(en, ru) { return RU ? ru : en; }

  function resetQuiz(quiz) {
    var buttons = quiz.querySelectorAll(".quiz-options button");
    buttons.forEach(function (button) {
      button.disabled = false;
      button.classList.remove("is-correct", "is-wrong");
      button.setAttribute("aria-pressed", "false");
    });
    var feedback = quiz.querySelector(".quiz-feedback");
    if (feedback) {
      feedback.textContent = "";
      feedback.className = "quiz-feedback";
    }
    delete quiz.dataset.answered;
  }

  function wireQuiz(quiz) {
    var buttons = Array.prototype.slice.call(
      quiz.querySelectorAll(".quiz-options button")
    );
    var feedback = quiz.querySelector(".quiz-feedback");
    var explanation = quiz.getAttribute("data-explanation") || "";

    buttons.forEach(function (button) {
      button.addEventListener("click", function () {
        if (quiz.dataset.answered === "true") return;
        quiz.dataset.answered = "true";

        var isCorrect = button.getAttribute("data-correct") === "true";
        buttons.forEach(function (item) {
          item.disabled = true;
          item.setAttribute("aria-pressed", "false");
          if (item.getAttribute("data-correct") === "true") {
            item.classList.add("is-correct");
          }
        });
        button.setAttribute("aria-pressed", "true");
        if (!isCorrect) button.classList.add("is-wrong");

        if (feedback) {
          feedback.textContent = (isCorrect ? t("Correct. ", "Верно. ") : t("Incorrect. ", "Неверно. ")) + explanation;
          feedback.className = "quiz-feedback " + (isCorrect ? "ok" : "bad");
        }
      });
    });

    var reset = document.createElement("button");
    reset.type = "button";
    reset.className = "quiz-reset";
    reset.textContent = t("Retake", "Повторить");
    reset.addEventListener("click", function () {
      resetQuiz(quiz);
      quiz.scrollIntoView({ block: "nearest", behavior: "smooth" });
    });
    quiz.appendChild(reset);
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-quiz]").forEach(wireQuiz);
  });
})();
