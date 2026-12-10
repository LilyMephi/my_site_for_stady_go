/* Header dropdowns. The menus are native <details>, so they work without JS;
   this only adds one-open-at-a-time, Escape and arrow-key behaviour. */
(function () {
  "use strict";

  var menus = Array.prototype.slice.call(document.querySelectorAll(".nav-menu"));
  if (!menus.length) return;

  function closeAll(except) {
    menus.forEach(function (menu) {
      if (menu !== except) menu.open = false;
    });
  }

  menus.forEach(function (menu) {
    var summary = menu.querySelector("summary");
    var links = Array.prototype.slice.call(menu.querySelectorAll(".nav-dropdown a"));

    menu.addEventListener("toggle", function () {
      if (menu.open) closeAll(menu);
    });

    links.forEach(function (link) {
      link.addEventListener("click", function () {
        menu.open = false;
      });
    });

    if (summary) {
      summary.addEventListener("keydown", function (event) {
        if (event.key === "ArrowDown") {
          event.preventDefault();
          menu.open = true;
          if (links[0]) links[0].focus();
        }
      });
    }

    links.forEach(function (link, index) {
      link.addEventListener("keydown", function (event) {
        var next = null;
        if (event.key === "ArrowDown") next = links[index + 1] || links[0];
        else if (event.key === "ArrowUp") next = links[index - 1] || links[links.length - 1];
        else if (event.key === "Home") next = links[0];
        else if (event.key === "End") next = links[links.length - 1];
        else if (event.key === "Escape") {
          event.preventDefault();
          menu.open = false;
          if (summary) summary.focus();
          return;
        }
        if (next) {
          event.preventDefault();
          next.focus();
        }
      });
    });
  });

  document.addEventListener("click", function (event) {
    if (!event.target.closest(".nav-menu")) closeAll();
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    var open = menus.filter(function (menu) {
      return menu.open;
    })[0];
    if (!open) return;
    open.open = false;
    var summary = open.querySelector("summary");
    if (summary) summary.focus();
  });
})();
