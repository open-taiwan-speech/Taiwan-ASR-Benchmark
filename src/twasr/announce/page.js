(function () {
  "use strict";
  var root = document.documentElement;
  var store = function (key, value) { try { localStorage.setItem(key, value); } catch (e) {} };

  function setLang(lang) {
    root.setAttribute("data-lang", lang);
    root.lang = lang === "en" ? "en" : "zh-Hant-TW";
    document.title = root.getAttribute(lang === "en" ? "data-title-en" : "data-title-zh");
    // A control drawn rather than written (a bar) is named in the page's language; both names are built.
    document.querySelectorAll("[data-label-en]").forEach(function (el) {
      el.setAttribute("aria-label", el.getAttribute(lang === "en" ? "data-label-en" : "data-label-zh"));
    });
    document.querySelectorAll("[data-set-lang]").forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-set-lang") === lang));
    });
  }
  var THEMES = ["system", "light", "dark"];
  var THEME_NAMES = { system: "跟隨系統 / System", light: "淺色 / Light", dark: "深色 / Dark" };
  var currentTheme = "system";
  function setTheme(theme) {
    currentTheme = theme;
    if (theme === "system") root.removeAttribute("data-theme"); else root.setAttribute("data-theme", theme);
    document.querySelectorAll("[data-set-theme]").forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-set-theme") === theme));
    });
    document.querySelectorAll("[data-next-theme]").forEach(function (button) {
      button.setAttribute("aria-label", "配色 / Theme: " + THEME_NAMES[theme]);
      button.title = THEME_NAMES[theme];
    });
  }
  setLang(root.getAttribute("data-lang"));
  setTheme(root.getAttribute("data-theme") || "system");
  document.querySelectorAll("[data-set-lang]").forEach(function (button) {
    button.addEventListener("click", function () {
      var lang = button.getAttribute("data-set-lang");
      setLang(lang);
      store("twasr-lang", lang);
    });
  });
  document.querySelectorAll("[data-set-theme]").forEach(function (button) {
    button.addEventListener("click", function () {
      var theme = button.getAttribute("data-set-theme");
      setTheme(theme);
      store("twasr-theme", theme);
    });
  });
  // On a phone one button steps through the three themes.
  document.querySelectorAll("[data-next-theme]").forEach(function (button) {
    button.addEventListener("click", function () {
      var theme = THEMES[(THEMES.indexOf(currentTheme) + 1) % THEMES.length];
      setTheme(theme);
      store("twasr-theme", theme);
    });
  });

  // Sort the table by a score column; each tbody sorts on its own and no rank is added.
  document.querySelectorAll("table.scores").forEach(function (table) {
    table.querySelectorAll("button.sort").forEach(function (button) {
      button.addEventListener("click", function () {
        var col = Number(button.getAttribute("data-col"));
        var th = button.closest("th");
        var ascending = th.getAttribute("aria-sort") !== "ascending";
        table.querySelectorAll("thead th").forEach(function (cell) {
          if (cell.hasAttribute("aria-sort")) cell.setAttribute("aria-sort", "none");
        });
        th.setAttribute("aria-sort", ascending ? "ascending" : "descending");
        table.querySelectorAll("tbody").forEach(function (body) {
          var rows = Array.prototype.filter.call(body.rows, function (row) { return !row.classList.contains("group-row"); });
          rows.sort(function (a, b) {
            var x = a.cells[col].getAttribute("data-v"), y = b.cells[col].getAttribute("data-v");
            if (x === "" || x === null) return 1;
            if (y === "" || y === null) return -1;
            return ascending ? x - y : y - x;
          });
          rows.forEach(function (row) { body.appendChild(row); });
        });
      });
    });
  });

  // The overview's choice of models, kept in the address: ?models=<run>~<run>&view=bars. A query string in,
  // a choice out, and back; other parameters and the fragment are left alone. Run names not in `runs` are
  // ignored; choosing none, or every one, shows them all and leaves no parameter. Table is the default view.
  // choice:begin
  function readChoice(search, runs) {
    var params = new URLSearchParams(search);
    var asked = (params.get("models") || "").split("~");
    return {
      chosen: runs.filter(function (run) { return asked.indexOf(run) >= 0; }),
      view: params.get("view") === "bars" ? "bars" : "table"
    };
  }
  function writeChoice(search, choice, runs) {
    var params = new URLSearchParams(search);
    if (choice.chosen.length && choice.chosen.length < runs.length) params.set("models", choice.chosen.join("~"));
    else params.delete("models");
    if (choice.view === "bars") params.set("view", "bars"); else params.delete("view");
    if (choice.values) params.set("values", "1"); else params.delete("values");
    var query = params.toString().replace(/%7E/gi, "~");
    return query ? "?" + query : "";
  }
  // How many model ids the address names that this page does not have: they are left out, and said.
  function unknownIds(search, runs) {
    return (new URLSearchParams(search).get("models") || "").split("~").filter(function (run) {
      return run !== "" && runs.indexOf(run) < 0;
    }).length;
  }
  // values=1: the rates and intervals in words under every bar panel, whatever the number shown.
  function readValues(search) { return new URLSearchParams(search).get("values") === "1"; }
  // The address a shared link carries: this one, with the page's language in it.
  function withLang(search, lang) {
    var params = new URLSearchParams(search);
    params.set("lang", lang);
    return "?" + params.toString().replace(/%7E/gi, "~");
  }
  // choice:end

  // The overview's picker and its two modes, table and bars. One choice serves both. The leading group, the
  // lowest rate and every ruler were fixed at build time over all the models; this only hides rows and counts
  // the ones shown. A highlighted model joins the choice, so the row a link points to is always there.
  function overview(figure) {
    var runs = Array.prototype.map.call(figure.querySelectorAll("details.mx-row"), function (row) {
      return row.getAttribute("data-run");
    });
    var choice = readChoice(location.search, runs);
    choice.values = readValues(location.search);
    var unknown = figure.querySelector(".mx-unknown"), values = figure.querySelectorAll(".vb-vals");
    // Bar mode shows one language's panel at a time, or all of them: ?panel=<language code> or ?panel=all.
    // The first language is the default and leaves no parameter.
    var panelButtons = figure.querySelectorAll(".mxb-langs button");
    var panelNames = Array.prototype.map.call(panelButtons, function (button) { return button.getAttribute("data-panel"); });
    function readPanel(search) {
      var asked = new URLSearchParams(search).get("panel");
      return panelNames.indexOf(asked) >= 0 ? asked : panelNames[0];
    }
    function writePanel(search) {
      var params = new URLSearchParams(search);
      if (choice.view === "bars" && choice.panel !== panelNames[0]) params.set("panel", choice.panel);
      else params.delete("panel");
      var query = params.toString().replace(/%7E/gi, "~");
      return query ? "?" + query : "";
    }
    choice.panel = readPanel(location.search);
    // A link naming models this page lacks: the status line says how many, until the choice changes.
    function tellUnknown(search) {
      var count = unknownIds(search, runs);
      unknown.hidden = !count;
      unknown.querySelectorAll(".mx-unk-n").forEach(function (el) { el.textContent = String(count); });
    }
    tellUnknown(location.search);
    var pick = figure.querySelector(".mx-pick");
    var boxes = figure.querySelectorAll(".mx-pick input[type=checkbox]");
    var groups = figure.querySelectorAll(".pk-g");
    function some() { return choice.chosen.length > 0 && choice.chosen.length < runs.length; }
    function shows(run) { return !some() || choice.chosen.indexOf(run) >= 0; }
    function choose(list) {
      choice.chosen = runs.filter(function (run) { return list.indexOf(run) >= 0; });
      unknown.hidden = true;
      apply();
    }
    function apply() {
      var subset = some();
      figure.classList.toggle("is-subset", subset);
      figure.querySelectorAll(".mx-k").forEach(function (el) {
        el.textContent = String(subset ? choice.chosen.length : runs.length);
      });
      figure.querySelectorAll("[data-run]").forEach(function (el) { el.hidden = !shows(el.getAttribute("data-run")); });
      figure.querySelectorAll(".mx-group").forEach(function (head) {
        head.hidden = !figure.querySelector('details.mx-row[data-group="' + head.getAttribute("data-group") + '"]:not([hidden])');
      });
      // Each panel says, from what the build marked, whether the lowest claimed rate is among the bars shown,
      // whether any shown bar is in the leading group, whether a shown unclaimed bar is below that line, and,
      // for a choice, whether a shown bar outside the leading group stands left of one in it.
      figure.querySelectorAll(".mxb-panel").forEach(function (panel) {
        var best = panel.getAttribute("data-best");
        var absent = panel.querySelector(".mxb-absent"), none = panel.querySelector(".mxb-nolead");
        var below = panel.querySelector(".mxb-below"), gaps = panel.querySelector(".vb-gaps");
        if (absent) absent.hidden = !best || shows(best);
        if (none) none.hidden = !subset || !!panel.querySelector(".vb-col.is-lead:not([hidden])");
        if (below) below.hidden = !panel.querySelector(".vb-col[data-below]:not([hidden])");
        if (gaps) {
          var grey = false, skipped = false;
          shown(panel).forEach(function (col) {
            if (col.classList.contains("is-lead")) skipped = skipped || grey;
            else if (!col.classList.contains("is-unclaimed") && !col.classList.contains("is-missing")) grey = true;
          });
          gaps.hidden = !skipped;
        }
      });
      // The makers' key: for the runs shown, the first item of each maker, in the build's order.
      var seen = Object.create(null);
      figure.querySelectorAll(".mxb-makers li").forEach(function (item) {
        var maker = item.getAttribute("data-maker");
        item.hidden = !shows(item.getAttribute("data-for")) || !!seen[maker];
        if (!item.hidden) seen[maker] = true;
      });
      boxes.forEach(function (box) { box.checked = choice.chosen.indexOf(box.value) >= 0; });
      groups.forEach(function (button) {
        var members = button.getAttribute("data-runs").split(" ");
        var have = members.filter(function (run) { return choice.chosen.indexOf(run) >= 0; }).length;
        button.setAttribute("aria-pressed", have === members.length ? "true" : have ? "mixed" : "false");
      });
      figure.querySelector(".mx-tab").hidden = choice.view === "bars";
      figure.querySelector(".mxb").hidden = choice.view !== "bars";
      figure.classList.toggle("is-bars", choice.view === "bars");
      figure.querySelectorAll(".mxb-panel").forEach(function (panel) {
        panel.hidden = choice.panel !== "all" && panel.getAttribute("data-panel") !== choice.panel;
      });
      panelButtons.forEach(function (button) {
        button.setAttribute("aria-pressed", String(button.getAttribute("data-panel") === choice.panel));
      });
      figure.classList.toggle("show-values", !!choice.values);
      values.forEach(function (button) { button.setAttribute("aria-pressed", String(!!choice.values)); });
      figure.querySelectorAll(".mx-view button").forEach(function (button) {
        button.setAttribute("aria-pressed", String(button.getAttribute("data-view") === choice.view));
      });
      history.replaceState(null, "", location.pathname + writePanel(writeChoice(location.search, choice, runs)) + location.hash);
      measure();
      fitBars(figure);
      say();
    }
    boxes.forEach(function (box) {
      box.addEventListener("change", function () {
        choose(box.checked ? choice.chosen.concat([box.value])
          : choice.chosen.filter(function (run) { return run !== box.value; }));
      });
    });
    // A group adds its models; when all of them are chosen, it removes them.
    groups.forEach(function (button) {
      button.addEventListener("click", function () {
        var members = button.getAttribute("data-runs").split(" ");
        var all = members.every(function (run) { return choice.chosen.indexOf(run) >= 0; });
        choose(all ? choice.chosen.filter(function (run) { return members.indexOf(run) < 0; })
          : choice.chosen.concat(members));
      });
    });
    var summary = pick.querySelector("summary");
    figure.querySelector(".mx-all").addEventListener("click", function () {
      choose([]);
      summary.focus();
    });
    // Done: close the picker and bring the status line back into view, under the top bar.
    figure.querySelector(".pk-done").addEventListener("click", function () {
      pick.open = false;
      summary.focus({ preventScroll: true });
      var bar = document.querySelector(".topbar");
      var top = figure.querySelector(".mx-status").getBoundingClientRect().top - (bar ? bar.getBoundingClientRect().bottom : 0);
      if (top < 0) window.scrollTo(0, window.pageYOffset + top - 8);
    });
    figure.querySelectorAll(".mx-view button").forEach(function (button) {
      button.addEventListener("click", function () {
        choice.view = button.getAttribute("data-view");
        apply();
      });
    });
    panelButtons.forEach(function (button) {
      button.addEventListener("click", function () {
        choice.panel = button.getAttribute("data-panel");
        apply();
      });
    });
    values.forEach(function (button) {  // any panel's button turns the list on or off under all four
      button.addEventListener("click", function () {
        choice.values = !choice.values;
        apply();
      });
    });
    // Copy the address; where the clipboard is out of reach, show it in a field, selected.
    var copied = figure.querySelector(".mx-copied"), field = figure.querySelector(".mx-link");
    figure.querySelector(".mx-copy").addEventListener("click", function () {
      var address = location.href.split(/[?#]/)[0] + withLang(location.search, root.getAttribute("data-lang")) +
        location.hash;
      function reveal() {
        var input = field.querySelector("input");
        input.value = address;
        field.hidden = false;
        input.focus();
        input.select();
      }
      function done() {
        copied.hidden = false;
        setTimeout(function () { copied.hidden = true; }, 2500);
      }
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(address).then(done, reveal);
        else reveal();
      } catch (e) { reveal(); }
    });
    window.addEventListener("popstate", function () {
      choice = readChoice(location.search, runs);
      choice.values = readValues(location.search);
      choice.panel = readPanel(location.search);
      tellUnknown(location.search);
      apply();
    });
    figure.querySelectorAll(".vb-frame").forEach(function (frame) {
      frame.addEventListener("scroll", function () { inView(frame.closest(".mxb-panel")); }, { passive: true });
    });
    window.addEventListener("resize", function () { fitBars(figure); });
    figure.querySelector(".mx-ctl").hidden = false;
    apply();
    return {
      include: function (run) {
        if (some() && choice.chosen.indexOf(run) < 0) choose(choice.chosen.concat([run]));
      },
      bars: function () { return choice.view === "bars"; },
      table: function () {
        if (choice.view === "table") return;
        choice.view = "table";
        apply();
      }
    };
  }

  // Bar mode's layout, measured: where every interval fits under its value, print them; leave room on the left
  // for the axis labels and the first name, and under the axis for the longest name shown; lift a value that
  // would run into its left neighbour's (two bars cut at the top of the ruler print theirs at one height); and
  // say which bars a frame that scrolls sideways shows. Nothing here computes a number the page reports.
  function shown(panel) {
    return Array.prototype.filter.call(panel.querySelectorAll(".vb-col"), function (col) { return !col.hidden; });
  }
  function fitBars(figure) {
    var box = figure.querySelector(".mxb");
    if (!box || box.hidden) return;
    box.querySelectorAll(".mxb-panel:not([hidden])").forEach(function (panel) {
      var frame = panel.querySelector(".vb-frame"), cols = shown(panel), row = 0;
      // A tag wider than its column, at its narrowest (wrapped between words), widens that column.
      cols.forEach(function (col) { col.style.minWidth = ""; });
      cols.forEach(function (col) {
        var tag = col.querySelector(".vb-tags");
        if (!tag) return;
        tag.style.width = "min-content";
        tag.style.maxWidth = "none";
        var least = tag.offsetWidth + 4;
        tag.style.width = tag.style.maxWidth = "";
        if (least > col.getBoundingClientRect().width) col.style.minWidth = least + "px";
      });
      cols.forEach(function (col) {
        var tag = col.querySelector(".vb-tags");
        if (tag) row = Math.max(row, tag.offsetHeight + 4);
      });
      frame.style.setProperty("--tg", row + "px");
      panel.classList.add("ci-in");
      var fits = cols.every(function (col) {
        var small = col.querySelector(".vb-val small");
        return !small || small.getBoundingClientRect().width <= col.getBoundingClientRect().width - 2;
      });
      panel.classList.toggle("ci-in", fits);
      // With 7 bars or fewer and no room for the intervals above them, the list under the panel gives them and
      // Show values is not needed there; elsewhere Show values prints it at any number.
      var auto = !fits && cols.length <= 7;
      panel.querySelector(".vb-list").hidden = !auto && !figure.classList.contains("show-values");
      panel.querySelector(".vb-vals-p").hidden = auto;
      frame.style.removeProperty("--pad");
      frame.style.removeProperty("--lh");
      var axis = panel.querySelector(".vb-y"), left = frame.querySelector(".vb-plot").getBoundingClientRect().left;
      var pad = axis.offsetWidth, need = 0, deep = 0, base = panel.querySelector(".vb-area").getBoundingClientRect().bottom;
      axis.querySelectorAll("span").forEach(function (label) { need = Math.max(need, label.offsetWidth + 6); });
      cols.forEach(function (col, index) {
        var name = col.querySelector(".vb-name").getBoundingClientRect();
        deep = Math.max(deep, name.bottom - base);
        if (index === 0) need = Math.max(need, pad + left + 2 - name.left);
      });
      pad = Math.ceil(Math.max(need, pad));
      frame.style.setProperty("--pad", pad + "px");
      frame.style.setProperty("--lh", Math.ceil(deep + 6) + "px");
      // Columns that grow to fill the row narrow as the margin widens, so the first name moves less than the
      // margin did: measure again until it is inside.
      for (var pass = 0; pass < 3 && cols.length; pass++) {
        var short = left + 2 - cols[0].querySelector(".vb-name").getBoundingClientRect().left;
        if (short <= 0) break;
        pad += Math.ceil(short);
        frame.style.setProperty("--pad", pad + "px");
      }
      // Two values whose figures are closer than 4 px side by side read as one string. Each value stands on
      // 2 px of ground at either side, so boxes that touch are too close: lift the right one by its own height,
      // or by twice that when its left neighbour's lifted value is in the way. The neighbour blocks at most two
      // of the three heights, so one is always free.
      cols.forEach(function (col) { col.classList.remove("is-up", "is-up2"); });
      function near(a, b) {
        return Array.prototype.some.call(a.querySelector(".vb-val").children, function (x) {
          var p = x.getBoundingClientRect();
          return Array.prototype.some.call(b.querySelector(".vb-val").children, function (y) {
            var q = y.getBoundingClientRect();
            return p.width && q.width && p.right + 0.5 > q.left && p.left < q.right + 0.5 && p.bottom > q.top && p.top < q.bottom;
          });
        });
      }
      cols.forEach(function (col, index) {
        for (var level = 0; index && level < 2 && near(cols[index - 1], col); level++) {
          col.classList.toggle("is-up", level === 0);
          col.classList.toggle("is-up2", level === 1);
        }
      });
      // Room above the ruler for whatever reaches highest: a value, lifted or not, or the top axis label.
      var area = panel.querySelector(".vb-area").getBoundingClientRect().top, highest = area;
      var tall = Array.prototype.slice.call(axis.querySelectorAll("span"));
      cols.forEach(function (col) { tall = tall.concat(Array.prototype.slice.call(col.querySelector(".vb-val").children)); });
      tall.forEach(function (x) {
        var box = x.getBoundingClientRect();
        if (box.height) highest = Math.min(highest, box.top);
      });
      frame.style.setProperty("--head", Math.ceil(area - highest + 4) + "px");
      inView(panel);
    });
  }
  function inView(panel) {
    var frame = panel.querySelector(".vb-frame"), line = panel.querySelector(".vb-view"), cols = shown(panel);
    line.hidden = frame.scrollWidth <= frame.clientWidth + 1;
    if (line.hidden) return;
    var from = panel.querySelector(".vb-y").getBoundingClientRect().right - 1, to = frame.getBoundingClientRect().right + 1;
    var first = 0, last = 0;
    cols.forEach(function (col, index) {  // a bar counts when the whole bar is in view, as a reader counts them
      var box = (col.querySelector(".vb-bar") || col.querySelector(".vb-val b")).getBoundingClientRect();
      if (box.left >= from && box.right <= to) {
        if (!first) first = index + 1;
        last = index + 1;
      }
    });
    line.querySelectorAll(".vb-a").forEach(function (el) { el.textContent = String(first); });
    line.querySelectorAll(".vb-b").forEach(function (el) { el.textContent = String(last); });
    line.querySelectorAll(".vb-n").forEach(function (el) { el.textContent = String(cols.length); });
  }
  // Under each panel's head, the highlighted model's rate and interval in that language, copied from its bar;
  // a frame that scrolls sideways brings that bar into view.
  function say() {
    document.querySelectorAll(".mxb-panel").forEach(function (panel) {
      var col = picked ? panel.querySelector('.vb-col[data-run="' + picked + '"]') : null;
      var on = !!col && !col.hidden, line = panel.querySelector(".vb-say");
      panel.querySelector(".vb-hint").hidden = on;
      line.hidden = !on;
      if (!on) return;
      var value = col.querySelector(".vb-val b"), ci = col.querySelector(".vb-val small");
      line.querySelectorAll(".vb-say-n").forEach(function (el) {
        el.textContent = col.getAttribute(el.closest(".l-en") ? "data-en" : "data-zh");
      });
      var tick = document.querySelector('.mx-pick input[value="' + picked + '"]');
      var maker = tick ? tick.closest(".pk-row").querySelector(".pk-mk-n") : null;
      line.querySelectorAll(".vb-say-m").forEach(function (el) { el.innerHTML = maker ? maker.innerHTML : ""; });
      line.querySelectorAll(".vb-say-mk").forEach(function (el) { el.hidden = !maker; });
      line.querySelectorAll(".vb-say-v").forEach(function (el) { el.textContent = value.textContent; });
      line.querySelectorAll(".vb-say-i").forEach(function (el) { el.textContent = ci ? ci.textContent : ""; });
      line.querySelectorAll(".vb-say-ci").forEach(function (el) { el.hidden = !ci; });
      line.querySelectorAll(".vb-say-none").forEach(function (el) { el.hidden = !col.classList.contains("is-missing"); });
      var frame = panel.querySelector(".vb-frame"), box = col.getBoundingClientRect(), edge = frame.getBoundingClientRect();
      if (box.width && (box.left < edge.left + panel.querySelector(".vb-y").offsetWidth || box.right > edge.right)) {
        frame.scrollLeft += box.left - edge.left - (edge.width - box.width) / 2;
      }
    });
  }

  // The matrix. A row is a <details> and opens without script; here, opening one (or arriving with
  // #m-<run>) highlights that model: every element with its data-run is marked, and a chip at the bottom
  // names it until its ✕ is pressed. Closing the row keeps the highlight.
  var matrixRows = document.querySelectorAll("details.mx-row");
  var chip = null, compare = null, picked = null;
  function byRun(run) {
    return document.querySelectorAll('[data-run="' + (window.CSS && CSS.escape ? CSS.escape(run) : run) + '"]');
  }
  function select(row) {
    document.querySelectorAll(".is-picked").forEach(function (el) { el.classList.remove("is-picked"); });
    picked = row ? row.getAttribute("data-run") : null;
    say();
    if (!row) {
      if (chip) chip.hidden = true;
      document.body.classList.remove("has-chip");
      document.documentElement.classList.remove("has-chip");
      return;
    }
    byRun(row.getAttribute("data-run")).forEach(function (el) { el.classList.add("is-picked"); });
    if (!chip) {
      chip = document.createElement("div");
      chip.className = "pick-chip";
      chip.setAttribute("role", "status");
      chip.title = "收合後仍保持標示，按 ✕ 清除 / Stays marked after the row closes; ✕ clears it";
      chip.innerHTML = '<span class="pick-what"><span class="l-zh">已選：</span>' +
        '<span class="l-en" lang="en">Selected: </span><a class="pick-name" href="#"></a>' +
        '<span class="pick-maker"></span></span><button type="button" class="pick-clear" aria-label="清除選取 / Clear selection">✕</button>';
      document.body.appendChild(chip);
      chip.querySelector(".pick-clear").addEventListener("click", function () {
        select(null);
        history.replaceState(null, "", location.pathname + location.search);
      });
    }
    var name = chip.querySelector(".pick-name");
    name.innerHTML = row.querySelector(".mx-name").innerHTML;
    var maker = row.querySelector(".mx-maker");
    chip.querySelector(".pick-maker").innerHTML = maker ? " · " + maker.innerHTML : "";
    name.setAttribute("href", "#" + row.id);
    chip.hidden = false;
    document.body.classList.add("has-chip");
    document.documentElement.classList.add("has-chip");
    reserve();
  }
  // The room the chip takes at the bottom of the screen, from its top edge down, kept free while it shows.
  function reserve() {
    if (!chip || chip.hidden) return;
    var room = Math.ceil(window.innerHeight - chip.getBoundingClientRect().top);
    document.documentElement.style.setProperty("--chip-h", room + "px");
  }
  window.addEventListener("resize", reserve);
  function barBottom() {
    var bar = document.querySelector(".topbar");
    return bar ? bar.getBoundingClientRect().bottom : 0;
  }
  // The line a row's summary must sit below: the top bar plus the matrix's sticky column head.
  function line(row) {
    var head = row.closest(".matrix").querySelector(".mx-head");
    return barBottom() + (head ? head.offsetHeight : 0) + 2;
  }
  // always: put the summary on the line (a link was followed); otherwise only lift it out from under the head.
  // In bar mode the row is not drawn and there is nothing to place.
  function place(row, always) {
    if (!row.getClientRects().length) return;
    var top = row.querySelector("summary").getBoundingClientRect().top, below = line(row);
    if (always || top < below) window.scrollTo(0, window.pageYOffset + top - below);
  }
  // Where a followed link lands: the row, below the column head; in bar mode, the model in the first panel.
  function land(row) {
    if (row.getClientRects().length) return place(row, true);
    var bar = row.closest(".matrix").querySelector('.vb-col[data-run="' + row.getAttribute("data-run") + '"]');
    if (bar && bar.getClientRects().length) {
      window.scrollTo(0, window.pageYOffset + bar.closest(".mxb-panel").getBoundingClientRect().top - barBottom() - 8);
    }
  }
  function measure() {
    document.querySelectorAll(".matrix").forEach(function (figure) {
      var head = figure.querySelector(".mx-head");
      if (head) figure.style.setProperty("--mx-head-h", head.offsetHeight + "px");
    });
  }
  function rowFor(id) {
    var row = id.indexOf("m-") === 0 ? document.getElementById(id) : null;
    return row && row.classList.contains("mx-row") ? row : null;
  }
  function show(row) {
    if (compare) compare.include(row.getAttribute("data-run"));
    row.open = true;
    select(row);
    land(row);
    if (window.requestAnimationFrame) requestAnimationFrame(function () { land(row); });
  }
  function fromHash() {
    var row = rowFor(decodeURIComponent(location.hash.slice(1)));
    if (row) show(row);
  }
  if (matrixRows.length) {
    var controls = document.querySelector(".matrix > .mx-ctl");
    if (controls) compare = overview(controls.parentNode);
    // In bar mode a tap on a bar, its mark or its name highlights that model in every panel and in the table;
    // the chip then leads to its row.
    document.querySelectorAll(".mxb").forEach(function (box) {
      box.addEventListener("click", function (event) {
        var col = event.target.closest ? event.target.closest(".vb-col") : null;
        var row = col && rowFor("m-" + col.getAttribute("data-run"));
        if (!row) return;
        select(row);
        history.replaceState(null, "", "#" + row.id);
      });
    });
    measure();
    window.addEventListener("resize", measure);
    matrixRows.forEach(function (row) {
      row.addEventListener("toggle", function () {
        if (!row.open) return;
        select(row);
        history.replaceState(null, "", "#" + row.id);
        place(row, false);
      });
    });
    // A link to a row (the chip, a model's name in a chart) opens it in the table, kept below the column head,
    // even when the address already ends in that fragment and the browser would not scroll. The new history
    // entry is written first, so going back returns to the view the link was followed from: also when a tap
    // on a bar has already written the row's fragment and only the view changes.
    document.addEventListener("click", function (event) {
      var link = event.target.closest ? event.target.closest('a[href^="#m-"]') : null;
      var row = link && rowFor(link.getAttribute("href").slice(1));
      if (!row) return;
      event.preventDefault();
      if (location.hash !== "#" + row.id || (compare && compare.bars())) history.pushState(null, "", "#" + row.id);
      if (compare) compare.table();
      show(row);
    });
    fromHash();
    window.addEventListener("hashchange", fromHash);
    window.addEventListener("load", fromHash);
  }

  // Folded sections (details.sect: the method, questions, notes, about; details.how: how to read the table) are
  // open in the HTML, so a page read with script off shows everything; the script closes them, except one an
  // address points into. The table folds on a phone behind a checkbox. A link or an address that points inside either opens it first, so the
  // browser has somewhere to scroll to.
  function unfold(id) {
    var target = id && document.getElementById(id);
    if (!target || !target.closest) return null;
    var opened = false;
    var body = target.closest(".fold-body");
    var input = body && body.parentNode.querySelector(".fold-input");
    if (input && !input.checked) { input.checked = true; opened = true; }
    var sect = target.closest(FOLDS);
    if (sect && !sect.open) { sect.open = true; opened = true; }
    return opened ? target : null;
  }
  var FOLDS = "details.sect, details.how";
  var sections = document.querySelectorAll(FOLDS);
  var landing = location.hash.length > 1 ? document.getElementById(decodeURIComponent(location.hash.slice(1))) : null;
  sections.forEach(function (sect) { if (!(landing && sect.contains(landing))) sect.open = false; });
  if (landing && landing.closest && landing.closest(FOLDS)) landing.scrollIntoView();
  if (sections.length || document.querySelector(".fold-input")) {
    document.addEventListener("click", function (event) {
      var link = event.target.closest ? event.target.closest('a[href^="#"]') : null;
      if (link) unfold(decodeURIComponent(link.getAttribute("href").slice(1)));
    }, true);
    var toTarget = function () {
      var target = unfold(decodeURIComponent(location.hash.slice(1)));
      if (target) target.scrollIntoView();
    };
    toTarget();
    window.addEventListener("hashchange", toTarget);
    window.addEventListener("beforeprint", function () { sections.forEach(function (sect) { sect.open = true; }); });
  }

  // Sort the matrix by a language: claimed cells by value, then those that do not claim it, no position numbers.
  // Bar mode has its own order, by rate, fixed at build time; this control is hidden there.
  document.querySelectorAll(".matrix").forEach(function (figure) {
    var bar = figure.querySelector(".mx-sort"), list = figure.querySelector(".mx-rows");
    if (!bar || !list) return;
    var original = Array.prototype.slice.call(list.children);
    bar.hidden = false;
    bar.querySelectorAll("button").forEach(function (button) {
      button.addEventListener("click", function () {
        var code = button.getAttribute("data-sort");
        bar.querySelectorAll("button").forEach(function (other) { other.setAttribute("aria-pressed", String(other === button)); });
        var order = figure.querySelector(".mx-order");
        if (order) {
          var sorted = order.querySelector(".mx-order-sorted");
          order.querySelector(".mx-order-default").hidden = !!code;
          sorted.hidden = !code;
          if (code) {
            sorted.innerHTML = '<span class="l-zh"></span><span class="l-en" lang="en"></span>';
            sorted.firstChild.textContent = order.getAttribute("data-zh").replace("{lang}", button.getAttribute("data-zh"));
            sorted.lastChild.textContent = order.getAttribute("data-en").replace("{lang}", button.getAttribute("data-en"));
          }
        }
        if (!code) {
          list.classList.remove("is-sorted");
          original.forEach(function (child) { list.appendChild(child); });
          return;
        }
        var index = Array.prototype.indexOf.call(figure.querySelectorAll(".mx-sort button[data-sort]"), button) - 1;
        var rows = Array.prototype.slice.call(list.querySelectorAll("details.mx-row"));
        function key(row) {
          var cell = row.querySelectorAll(".mx-cell")[index];
          var value = cell ? cell.getAttribute("data-v") : null;
          var rank = !cell || value === null ? 2 : cell.classList.contains("is-unclaimed") ? 1 : 0;
          return [rank, value === null ? 0 : Number(value), Number(row.getAttribute("data-i"))];
        }
        rows.sort(function (a, b) {
          var x = key(a), y = key(b);
          return x[0] - y[0] || x[1] - y[1] || x[2] - y[2];
        });
        list.classList.add("is-sorted");
        rows.forEach(function (row) { list.appendChild(row); });
      });
    });
    // The copy may name a language the rows start sorted by; the buttons change it.
    var first = bar.querySelector('button[data-sort="' + figure.getAttribute("data-sort-first") + '"]');
    if (first && figure.getAttribute("data-sort-first")) first.click();
  });

  // Mark the section being read in the top bar.
  var links = document.querySelectorAll(".topbar nav a[href^='#']");
  if ("IntersectionObserver" in window && links.length) {
    var byId = {};
    links.forEach(function (link) { byId[link.getAttribute("href").slice(1)] = link; });
    var targets = Object.keys(byId).map(function (id) { return document.getElementById(id); }).filter(Boolean);
    var current = null;
    var observer = new IntersectionObserver(function () {
      var passed = targets.filter(function (target) { return target.getBoundingClientRect().top < window.innerHeight * 0.35; });
      var now = passed.length ? passed[passed.length - 1].id : null;
      if (now === current) return;
      current = now;
      links.forEach(function (link) { link.removeAttribute("aria-current"); });
      if (now) byId[now].setAttribute("aria-current", "true");
    }, { rootMargin: "0px 0px -60% 0px", threshold: [0, 1] });
    targets.forEach(function (target) { observer.observe(target); });
  }
})();
