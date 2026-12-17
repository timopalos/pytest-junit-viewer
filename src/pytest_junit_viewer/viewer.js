(function () {
  var data = JSON.parse(document.getElementById("model").textContent);
  var state = { status: "all" };

  function byId(id) {
    return document.getElementById(id);
  }

  function on(node, eventName, fn) {
    if (node) {
      node.addEventListener(eventName, fn);
    }
  }

  on(byId("theme"), "click", function () {
    var theme = byId("theme");
    if (document.body.className === "light") {
      document.body.className = "";
      theme.textContent = "Light theme";
    } else {
      document.body.className = "light";
      theme.textContent = "Dark theme";
    }
  });

  var filterButtons = document.querySelectorAll("[data-filter]");
  for (var b = 0; b < filterButtons.length; b++) {
    on(filterButtons[b], "click", function () {
      state.status = this.getAttribute("data-filter");
      var all = document.querySelectorAll("[data-filter]");
      for (var j = 0; j < all.length; j++) {
        if (all[j].getAttribute("data-filter") === state.status) {
          all[j].classList.add("is-active");
        } else {
          all[j].classList.remove("is-active");
        }
      }
      applyFilter();
    });
  }

  function runIndex() {
    var value = byId("run").value;
    if (value === "") {
      return -1;
    }
    return parseInt(value, 10);
  }

  function typeSelection() {
    var value = byId("type").value;
    var splitAt = value.indexOf("\n");
    if (splitAt < 0) {
      return null;
    }
    return { kind: value.slice(0, splitAt), value: value.slice(splitAt + 1) };
  }

  function fillRuns() {
    var select = byId("run");
    select.innerHTML = "";
    var runs = data.runs || [];
    for (var i = 0; i < runs.length; i++) {
      var opt = document.createElement("option");
      opt.value = String(i);
      opt.textContent = runs[i].label;
      select.appendChild(opt);
    }
    if (runs.length) {
      select.value = String(runs.length - 1);
    }
  }

  function fillTypes() {
    var select = byId("type");
    var previous = select.value;
    select.innerHTML = "";
    var seen = {};
    var options = [];
    var runs = data.runs || [];
    for (var i = 0; i < runs.length; i++) {
      var tests = runs[i].tests || [];
      for (var j = 0; j < tests.length; j++) {
        var test = tests[j];
        if (test.measurement_name) {
          addOption(seen, options, "measurement", test.measurement_name, "Measurement: " + test.measurement_name);
        }
        if (test.classname) {
          addOption(seen, options, "classname", test.classname, "Class: " + test.classname);
        }
      }
    }
    for (var k = 0; k < options.length; k++) {
      var opt = document.createElement("option");
      opt.value = options[k].value;
      opt.textContent = options[k].label;
      select.appendChild(opt);
    }
    var kept = false;
    for (var n = 0; n < options.length; n++) {
      if (options[n].value === previous) {
        kept = true;
      }
    }
    if (kept) {
      select.value = previous;
    } else if (options.length) {
      select.selectedIndex = 0;
    }
  }

  function addOption(seen, options, kind, value, label) {
    var key = kind + "\n" + value;
    if (seen[key]) {
      return;
    }
    seen[key] = true;
    options.push({ value: key, label: label });
  }

  function matches(test, sel) {
    if (!sel) {
      return false;
    }
    if (sel.kind === "classname") {
      return test.classname === sel.value;
    }
    if (sel.kind === "measurement") {
      return test.measurement_name === sel.value;
    }
    return false;
  }

  function num(value) {
    return typeof value === "number" ? value : null;
  }

  function pointFrom(test, label) {
    return {
      label: label,
      measured: num(test.measured),
      target: num(test.target),
      minimum: num(test.minimum),
      maximum: num(test.maximum)
    };
  }

  function isOutside(point) {
    if (point.measured === null) {
      return false;
    }
    if (point.minimum !== null && point.measured < point.minimum) {
      return true;
    }
    if (point.maximum !== null && point.measured > point.maximum) {
      return true;
    }
    return false;
  }

  function drawChart(host, points, title) {
    var token = String(Math.random());
    host.setAttribute("data-token", token);
    host.textContent = "Drawing chart...";
    var xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/chart");
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.onload = function () {
      if (host.getAttribute("data-token") !== token) {
        return;
      }
      if (xhr.status === 200) {
        var payload = JSON.parse(xhr.responseText);
        host.innerHTML = payload.svg;
      } else {
        host.textContent = "Chart failed.";
      }
    };
    xhr.onerror = function () {
      if (host.getAttribute("data-token") !== token) {
        return;
      }
      host.textContent = "Chart failed.";
    };
    xhr.send(JSON.stringify({ title: title, points: points }));
  }

  function statChip(label, value) {
    var div = document.createElement("div");
    div.className = "stat";
    var span = document.createElement("span");
    span.textContent = label;
    var strong = document.createElement("strong");
    strong.textContent = value;
    div.appendChild(span);
    div.appendChild(strong);
    return div;
  }

  function formatNum(value) {
    return String(Math.round(value * 10000) / 10000);
  }

  function renderStats(points) {
    var box = byId("stats");
    box.innerHTML = "";
    var values = [];
    var outCount = 0;
    for (var i = 0; i < points.length; i++) {
      if (points[i].measured === null) {
        continue;
      }
      values.push(points[i].measured);
      if (isOutside(points[i])) {
        outCount += 1;
      }
    }
    if (!values.length) {
      box.textContent = "No measured values for this test type in the selected run or earlier runs.";
      return;
    }
    var sum = 0;
    var lo = values[0];
    var hi = values[0];
    for (var j = 0; j < values.length; j++) {
      sum += values[j];
      if (values[j] < lo) {
        lo = values[j];
      }
      if (values[j] > hi) {
        hi = values[j];
      }
    }
    var mean = sum / values.length;
    var variance = 0;
    if (values.length > 1) {
      for (var k = 0; k < values.length; k++) {
        var delta = values[k] - mean;
        variance += delta * delta;
      }
    }
    var stdev = values.length > 1 ? Math.sqrt(variance / (values.length - 1)) : null;
    box.appendChild(statChip("Points", String(values.length)));
    box.appendChild(statChip("Mean", formatNum(mean)));
    box.appendChild(statChip("Stdev", stdev === null ? "n/a" : formatNum(stdev)));
    box.appendChild(statChip("Min", formatNum(lo)));
    box.appendChild(statChip("Max", formatNum(hi)));
    box.appendChild(statChip("Outside limits", String(outCount)));
  }

  function renderSummary(run) {
    var host = byId("summary");
    host.innerHTML = "";
    var summary = run.summary || {};
    var items = [
      ["Passed", summary.passed],
      ["Failed", summary.failed],
      ["Errors", summary.errors],
      ["Skipped", summary.skipped],
      ["Total", summary.total],
      ["Duration", summary.duration]
    ];
    for (var i = 0; i < items.length; i++) {
      host.appendChild(statChip(items[i][0], String(items[i][1])));
    }
    if (run.errors && run.errors.length) {
      var note = document.createElement("p");
      note.className = "banner";
      note.textContent = run.errors.join(" ");
      host.appendChild(note);
    }
  }

  function addBlock(parent, title, text) {
    if (!text) {
      return;
    }
    var heading = document.createElement("p");
    var strong = document.createElement("b");
    strong.textContent = title;
    heading.appendChild(strong);
    var pre = document.createElement("pre");
    pre.textContent = text;
    parent.appendChild(heading);
    parent.appendChild(pre);
  }

  function testArticle(test) {
    var article = document.createElement("article");
    article.className = "test";
    article.setAttribute("data-status", test.status || "");
    var heading = document.createElement("h3");
    heading.textContent = test.name || "(unnamed)";
    article.appendChild(heading);
    var meta = document.createElement("p");
    meta.className = "meta";
    var status = test.status || "";
    var label = status.charAt(0).toUpperCase() + status.slice(1);
    var bits = [label, test.classname || "no classname", String(test.time) + " s"];
    if (test.file) {
      bits.push(test.line ? test.file + ":" + test.line : test.file);
    }
    meta.textContent = bits.join(" · ");
    article.appendChild(meta);
    if (test.measured !== null || test.target !== null || test.minimum !== null || test.maximum !== null) {
      var row = document.createElement("p");
      row.className = "measure";
      var parts = [];
      if (test.measurement_name) {
        parts.push("Measurement " + test.measurement_name);
      }
      if (typeof test.measured === "number") {
        parts.push("Measured " + test.measured);
      }
      if (typeof test.target === "number") {
        parts.push("Target " + test.target);
      }
      if (typeof test.minimum === "number") {
        parts.push("Min " + test.minimum);
      }
      if (typeof test.maximum === "number") {
        parts.push("Max " + test.maximum);
      }
      row.textContent = parts.join(" · ");
      if (isOutside(pointFrom(test, ""))) {
        var flag = document.createElement("span");
        flag.className = "outside-text";
        flag.textContent = " Outside limits";
        row.appendChild(flag);
      }
      article.appendChild(row);
    }
    addBlock(article, "Message", test.message);
    addBlock(article, "Details", test.detail);
    addBlock(article, "Captured output", test.system_out);
    addBlock(article, "Captured stderr", test.system_err);
    if (test.properties && test.properties.length) {
      var list = document.createElement("ul");
      for (var i = 0; i < test.properties.length; i++) {
        var item = document.createElement("li");
        item.textContent = test.properties[i].name + " = " + test.properties[i].value;
        list.appendChild(item);
      }
      var propTitle = document.createElement("p");
      var propStrong = document.createElement("b");
      propStrong.textContent = "Properties";
      propTitle.appendChild(propStrong);
      article.appendChild(propTitle);
      article.appendChild(list);
    }
    return article;
  }

  function applyFilter() {
    var articles = document.querySelectorAll("#tests article");
    for (var i = 0; i < articles.length; i++) {
      var status = articles[i].getAttribute("data-status");
      var show = state.status === "all" || status === state.status;
      if (show) {
        articles[i].classList.remove("is-hidden");
      } else {
        articles[i].classList.add("is-hidden");
      }
    }
  }

  function renderTests(run) {
    var host = byId("tests");
    host.innerHTML = "";
    var tests = run.tests || [];
    if (!tests.length) {
      host.textContent = "This run has no test cases.";
      return;
    }
    for (var i = 0; i < tests.length; i++) {
      host.appendChild(testArticle(tests[i]));
    }
    applyFilter();
  }

  function render() {
    var path = byId("evidence-path");
    path.textContent = data.evidence_path || "";
    var runs = data.runs || [];
    var index = runIndex();
    if (index < 0 || !runs.length) {
      byId("summary").textContent = "No run folders with junit.xml, pytest.xml, or results.xml were found.";
      byId("stats").textContent = "";
      byId("trend").textContent = "";
      byId("run-charts").textContent = "";
      byId("tests").textContent = "";
      return;
    }
    var run = runs[index];
    renderSummary(run);
    var sel = typeSelection();
    var trendPoints = [];
    for (var i = 0; i <= index; i++) {
      var tests = runs[i].tests || [];
      var matched = [];
      for (var j = 0; j < tests.length; j++) {
        if (matches(tests[j], sel) && num(tests[j].measured) !== null) {
          matched.push(tests[j]);
        }
      }
      for (var k = 0; k < matched.length; k++) {
        var label = runs[i].label;
        if (matched.length > 1) {
          label = label + " " + matched[k].name;
        }
        trendPoints.push(pointFrom(matched[k], label));
      }
    }
    var typeLabel = sel ? sel.value : "measurement";
    byId("trend-caption").textContent = "Measured " + typeLabel + " on the selected run and earlier runs, against target and limits.";
    renderStats(trendPoints);
    drawChart(byId("trend"), trendPoints, typeLabel);

    var groups = {};
    var order = [];
    var runTests = run.tests || [];
    for (var t = 0; t < runTests.length; t++) {
      if (num(runTests[t].measured) === null) {
        continue;
      }
      var key = runTests[t].measurement_name || ((runTests[t].classname || "") + " " + (runTests[t].name || ""));
      if (!groups[key]) {
        groups[key] = [];
        order.push(key);
      }
      groups[key].push(pointFrom(runTests[t], runTests[t].name || key));
    }
    var host = byId("run-charts");
    host.innerHTML = "";
    if (!order.length) {
      host.textContent = "This run has no measured values.";
    }
    for (var g = 0; g < order.length; g++) {
      var block = document.createElement("div");
      block.className = "panel";
      var title = document.createElement("h3");
      title.textContent = order[g];
      var chartHost = document.createElement("div");
      chartHost.className = "chart";
      block.appendChild(title);
      block.appendChild(chartHost);
      host.appendChild(block);
      drawChart(chartHost, groups[order[g]], order[g]);
    }
    renderTests(run);
  }

  function showError(message) {
    byId("error").textContent = message;
  }

  function loadModel(model) {
    data = model;
    showError("");
    fillRuns();
    fillTypes();
    render();
  }

  on(byId("run"), "change", render);
  on(byId("type"), "change", render);
  on(byId("reload"), "click", function () {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", "/api/evidence");
    xhr.onload = function () {
      if (xhr.status === 200) {
        loadModel(JSON.parse(xhr.responseText));
      } else {
        showError("Could not reload the served folder.");
      }
    };
    xhr.send();
  });

  on(byId("folder"), "change", function () {
    var input = byId("folder");
    var files = input.files;
    var wanted = { "junit.xml": true, "pytest.xml": true, "results.xml": true };
    var jobs = [];
    for (var i = 0; i < files.length; i++) {
      var file = files[i];
      var rel = String(file.webkitRelativePath || file.name).replace(/\\/g, "/");
      var pieces = rel.split("/");
      var base = pieces[pieces.length - 1].toLowerCase();
      if (!wanted[base]) {
        continue;
      }
      jobs.push({ file: file, path: rel });
    }
    if (!jobs.length) {
      showError("That folder has no junit.xml, pytest.xml, or results.xml files inside run subfolders.");
      return;
    }
    var pending = jobs.length;
    var payload = [];
    for (var j = 0; j < jobs.length; j++) {
      readJob(jobs[j], function (item) {
        payload.push(item);
        pending -= 1;
        if (pending === 0) {
          postFiles(payload);
        }
      });
    }
  });

  function readJob(job, done) {
    var reader = new FileReader();
    reader.onload = function () {
      done({ path: job.path, text: String(reader.result || "") });
    };
    reader.onerror = function () {
      done({ path: job.path, text: "" });
    };
    reader.readAsText(job.file);
  }

  function postFiles(files) {
    var xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/evidence");
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.onload = function () {
      if (xhr.status >= 200 && xhr.status < 300) {
        var model = JSON.parse(xhr.responseText);
        if (!model.evidence_path) {
          model.evidence_path = "Chosen folder";
        }
        loadModel(model);
      } else {
        showError(xhr.responseText || "Could not read that folder.");
      }
    };
    xhr.onerror = function () {
      showError("Could not send the folder to the local server.");
    };
    xhr.send(JSON.stringify({ files: files }));
  }

  fillRuns();
  fillTypes();
  render();
})();
