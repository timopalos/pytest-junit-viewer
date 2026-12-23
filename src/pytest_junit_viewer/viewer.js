(function (root) {
  var REPORT_NAMES = { "junit.xml": true, "pytest.xml": true, "results.xml": true };
  var NAME_KEYS = ["measurement", "measurement_name", "metric", "test_type", "test_name"];
  var MEASURED_KEYS = ["measured", "measured_value", "actual", "value", "result"];
  var TARGET_KEYS = ["target", "nominal", "expected", "setpoint"];
  var MINIMUM_KEYS = ["min", "minimum", "lower", "lower_limit", "lsl", "low"];
  var MAXIMUM_KEYS = ["max", "maximum", "upper", "upper_limit", "usl", "high"];
  var FIELD_FOR = {};
  indexKeys(FIELD_FOR, NAME_KEYS, "name");
  indexKeys(FIELD_FOR, MEASURED_KEYS, "measured");
  indexKeys(FIELD_FOR, TARGET_KEYS, "target");
  indexKeys(FIELD_FOR, MINIMUM_KEYS, "minimum");
  indexKeys(FIELD_FOR, MAXIMUM_KEYS, "maximum");

  function indexKeys(table, keys, field) {
    for (var i = 0; i < keys.length; i++) table[keys[i]] = field;
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function decodeXml(text) {
    return String(text)
      .replace(/&#x([0-9a-fA-F]+);/g, function (_, hex) { return fromCode(parseInt(hex, 16)); })
      .replace(/&#([0-9]+);/g, function (_, dec) { return fromCode(parseInt(dec, 10)); })
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"')
      .replace(/&apos;/g, "'")
      .replace(/&amp;/g, "&");
  }

  function fromCode(code) {
    if (!(code >= 0)) return "";
    try {
      return String.fromCodePoint(code);
    } catch (err) {
      return "";
    }
  }

  function localName(tag) {
    var name = String(tag);
    var brace = name.lastIndexOf("}");
    if (brace >= 0) name = name.slice(brace + 1);
    var colon = name.lastIndexOf(":");
    if (colon >= 0) name = name.slice(colon + 1);
    return name;
  }

  function parseAttribs(raw) {
    var attrib = {};
    var re = /([A-Za-z_:][\w:.-]*)\s*=\s*("([^"]*)"|'([^']*)')/g;
    var match;
    while ((match = re.exec(raw))) {
      attrib[match[1]] = decodeXml(match[3] !== undefined ? match[3] : match[4]);
    }
    return attrib;
  }

  function parseTree(xml) {
    var root = { name: "#root", attrib: {}, children: [], text: "" };
    var stack = [root];
    var re = /<!--[\s\S]*?-->|<!\[CDATA\[([\s\S]*?)\]\]>|<\/([^>\s]+)\s*>|<([^>\s/!?]+)([^>]*)>|([^<]+)/g;
    var match;
    while ((match = re.exec(xml))) {
      if (match[0].indexOf("<!--") === 0) continue;
      if (match[0].indexOf("<![CDATA[") === 0) {
        stack[stack.length - 1].text += match[1];
        continue;
      }
      if (match[2]) {
        var closing = localName(match[2]);
        while (stack.length > 1 && stack[stack.length - 1].name !== closing) stack.pop();
        if (stack.length > 1) stack.pop();
        continue;
      }
      if (match[3]) {
        var rawAttrs = match[4] || "";
        var selfClosing = /\/\s*$/.test(rawAttrs);
        var el = {
          name: localName(match[3]),
          attrib: parseAttribs(rawAttrs.replace(/\/\s*$/, "")),
          children: [],
          text: ""
        };
        stack[stack.length - 1].children.push(el);
        if (!selfClosing) stack.push(el);
        continue;
      }
      if (match[5]) stack[stack.length - 1].text += decodeXml(match[5]);
    }
    return root;
  }

  function allText(el) {
    var parts = [el.text || ""];
    for (var i = 0; i < el.children.length; i++) parts.push(allText(el.children[i]));
    return parts.join("");
  }

  function childrenNamed(el, name) {
    var found = [];
    for (var i = 0; i < el.children.length; i++) {
      if (el.children[i].name === name) found.push(el.children[i]);
    }
    return found;
  }

  function floatAttr(value) {
    if (value === undefined || value === null || value === "") return 0;
    var number = parseFloat(value);
    return number === number ? number : 0;
  }

  function parseXml(text) {
    var tree = parseTree(text);
    var doc = tree.children.length ? tree.children[0] : null;
    while (doc && (doc.name === "xml" || doc.name.charAt(0) === "?")) doc = null;
    if (!doc) return { error: "XML has no root element", tests: [], timestamp: "", suiteSeconds: null, suiteProperties: [], hostname: "" };
    var suites = [];
    if (doc.name === "testsuite") suites = [doc];
    else if (doc.name === "testsuites") {
      suites = childrenNamed(doc, "testsuite");
      if (!suites.length) suites = [doc];
    } else {
      return { error: "Unsupported JUnit root <" + doc.name + ">", tests: [], timestamp: "", suiteSeconds: null, suiteProperties: [], hostname: "" };
    }
    var tests = [];
    var timestamps = [];
    var suiteProperties = [];
    var suiteSeconds = 0;
    var sawTime = false;
    var hostname = "";
    for (var i = 0; i < suites.length; i++) {
      var suite = suites[i];
      var stamp = (suite.attrib.timestamp || "").replace(/^\s+|\s+$/g, "");
      if (stamp) timestamps.push(stamp);
      if (!hostname) hostname = (suite.attrib.hostname || "").replace(/^\s+|\s+$/g, "");
      if (Object.prototype.hasOwnProperty.call(suite.attrib, "time")) {
        suiteSeconds += floatAttr(suite.attrib.time);
        sawTime = true;
      }
      suiteProperties = suiteProperties.concat(readPropertyElements(suite));
      var cases = childrenNamed(suite, "testcase");
      for (var c = 0; c < cases.length; c++) tests.push(annotate(readCase(cases[c])));
    }
    timestamps.sort();
    return {
      error: "",
      tests: tests,
      timestamp: timestamps.length ? timestamps[0] : "",
      suiteSeconds: sawTime ? suiteSeconds : null,
      suiteProperties: suiteProperties,
      hostname: hostname
    };
  }

  function readPropertyElements(node) {
    var properties = [];
    var propParents = childrenNamed(node, "properties");
    for (var p = 0; p < propParents.length; p++) {
      var props = childrenNamed(propParents[p], "property");
      for (var q = 0; q < props.length; q++) {
        var prop = props[q];
        var value = Object.prototype.hasOwnProperty.call(prop.attrib, "value") ? prop.attrib.value : allText(prop);
        properties.push({ name: prop.attrib.name || "", value: value || "" });
      }
    }
    return properties;
  }

  function readCase(node) {
    var failures = childrenNamed(node, "failure");
    var errors = childrenNamed(node, "error");
    var skipped = childrenNamed(node, "skipped");
    var chosen = [];
    var status = "passed";
    if (errors.length) {
      status = "error";
      chosen = errors;
    } else if (failures.length) {
      status = "failed";
      chosen = failures;
    } else if (skipped.length) {
      status = "skipped";
      chosen = skipped;
    }
    var messages = [];
    var details = [];
    for (var i = 0; i < chosen.length; i++) {
      var message = (chosen[i].attrib.message || "").replace(/^\s+|\s+$/g, "");
      if (message) messages.push(message);
      var detail = allText(chosen[i]).replace(/^\s+|\s+$/g, "");
      if (detail) details.push(detail);
    }
    var outs = childrenNamed(node, "system-out");
    var errs = childrenNamed(node, "system-err");
    var properties = readPropertyElements(node);
    var skipAttr = { name: 1, classname: 1, time: 1, file: 1, line: 1, assertions: 1, status: 1, result: 1 };
    for (var attr in node.attrib) {
      if (!Object.prototype.hasOwnProperty.call(node.attrib, attr) || skipAttr[attr]) continue;
      var already = false;
      for (var existing = 0; existing < properties.length; existing++) {
        if (properties[existing].name === attr) already = true;
      }
      if (!already) properties.push({ name: attr, value: node.attrib[attr] || "" });
    }
    return {
      name: node.attrib.name || "",
      classname: node.attrib.classname || "",
      time: floatAttr(node.attrib.time),
      status: status,
      message: messages.join("\n"),
      detail: details.join("\n"),
      system_out: joinText(outs),
      system_err: joinText(errs),
      properties: properties,
      file: node.attrib.file || "",
      line: node.attrib.line || "",
      measurement_name: null,
      measured: null,
      target: null,
      minimum: null,
      maximum: null
    };
  }

  function joinText(nodes) {
    var parts = [];
    for (var i = 0; i < nodes.length; i++) {
      var text = allText(nodes[i]).replace(/^\s+|\s+$/g, "");
      if (text) parts.push(text);
    }
    return parts.join("\n");
  }

  function normalizeKey(key) {
    var text = String(key).replace(/^\s+|\s+$/g, "").toLowerCase().replace(/[- .]/g, "_");
    while (text.indexOf("__") >= 0) text = text.replace(/__/g, "_");
    return text;
  }

  function parseNumber(value) {
    var match = /^\s*([+-]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][+-]?\d+)?)/.exec(String(value));
    if (!match) return null;
    var number = parseFloat(match[1]);
    return number === number ? number : null;
  }

  function setField(found, key, raw) {
    var field = FIELD_FOR[key];
    if (!field || Object.prototype.hasOwnProperty.call(found, field)) return;
    if (field === "name") {
      var text = String(raw).replace(/^\s+|\s+$/g, "");
      if (text) found[field] = text;
      return;
    }
    var number = parseNumber(raw);
    if (number === null) return;
    found[field] = number;
  }

  function takeText(found, blob) {
    if (!blob) return;
    var nameRe = /(measurement|measurement_name|metric|test_type|test_name)\s*=\s*([A-Za-z0-9_.+/-]+)/gi;
    var valueRe = /([A-Za-z][A-Za-z0-9_.-]*)\s*=\s*([+-]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][+-]?\d+)?)/g;
    var match;
    if (!Object.prototype.hasOwnProperty.call(found, "name")) {
      while ((match = nameRe.exec(blob))) {
        if (match.index > 0 && /[A-Za-z0-9_]/.test(blob.charAt(match.index - 1))) continue;
        setField(found, normalizeKey(match[1]), match[2]);
      }
    }
    while ((match = valueRe.exec(blob))) {
      if (match.index > 0 && /[A-Za-z0-9_]/.test(blob.charAt(match.index - 1))) continue;
      setField(found, normalizeKey(match[1]), match[2]);
    }
  }

  function annotate(test) {
    var found = {};
    for (var i = 0; i < test.properties.length; i++) {
      setField(found, normalizeKey(test.properties[i].name), test.properties[i].value);
    }
    takeText(found, test.system_out);
    takeText(found, test.system_err);
    takeText(found, test.message);
    takeText(found, test.detail);
    test.measurement_name = found.name || null;
    test.measured = objectHas(found, "measured") ? found.measured : null;
    test.target = objectHas(found, "target") ? found.target : null;
    test.minimum = objectHas(found, "minimum") ? found.minimum : null;
    test.maximum = objectHas(found, "maximum") ? found.maximum : null;
    return test;
  }

  function objectHas(obj, key) {
    return Object.prototype.hasOwnProperty.call(obj, key);
  }

  function splitPath(path) {
    var bits = String(path || "").replace(/\\/g, "/").split("/");
    var clean = [];
    for (var i = 0; i < bits.length; i++) {
      if (bits[i] && bits[i] !== ".") clean.push(bits[i]);
    }
    return clean;
  }

  function isReport(path) {
    var parts = splitPath(path);
    if (!parts.length) return false;
    return REPORT_NAMES[parts[parts.length - 1].toLowerCase()] === true;
  }

  function formatNumber(value) {
    var text = Number(value).toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
    if (text === "" || text === "-0") return "0";
    return text;
  }

  function formatDuration(seconds) {
    return formatNumber(seconds) + " s";
  }

  function scheduleFractionDigits(tests) {
    var digits = 0;
    var list = tests || [];
    for (var i = 0; i < list.length; i++) {
      var time = Number(list[i] && list[i].time) || 0;
      if (time === Math.floor(time)) continue;
      var text = String(time);
      var dot = text.indexOf(".");
      var needed = dot < 0 ? 0 : text.length - dot - 1;
      if (needed > digits) digits = needed;
      if (digits < 3) digits = 3;
    }
    if (digits > 6) digits = 6;
    return digits;
  }

  function parseSuiteTimestamp(timestamp) {
    var match = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?/.exec(String(timestamp || ""));
    if (!match) return null;
    var fraction = match[7] ? Number("0." + match[7]) : 0;
    return Date.UTC(
      Number(match[1]),
      Number(match[2]) - 1,
      Number(match[3]),
      Number(match[4]),
      Number(match[5]),
      Number(match[6])
    ) + Math.round(fraction * 1000);
  }

  function formatClock(baseMs, offsetSeconds, digits) {
    var scaled = Math.round(offsetSeconds * Math.pow(10, digits));
    var whole = Math.floor(scaled / Math.pow(10, digits));
    var fraction = scaled - whole * Math.pow(10, digits);
    var date = new Date(baseMs + whole * 1000);
    function pad(value, width) {
      var text = String(Math.abs(value));
      while (text.length < width) text = "0" + text;
      return text;
    }
    var stamp = date.getUTCFullYear() + "-" + pad(date.getUTCMonth() + 1, 2) + "-" + pad(date.getUTCDate(), 2) +
      " " + pad(date.getUTCHours(), 2) + ":" + pad(date.getUTCMinutes(), 2) + ":" + pad(date.getUTCSeconds(), 2);
    if (!digits) return stamp;
    return stamp + "." + pad(fraction, digits);
  }

  function syslogStamp(stamp) {
    var match = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})/.exec(String(stamp || ""));
    if (!match) return "";
    var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    var month = months[Number(match[2]) - 1] || "";
    var day = match[3];
    return month + " " + day + " " + match[4] + ":" + match[5] + ":" + match[6];
  }

  function syslogCommand(start, end) {
    return 'awk -v start_time="' + start + '" -v end_time="' + end +
      '" \'{t=sprintf("%s %02d %s",$1,$2,$3); if(t>start_time && t<=end_time) print}\' /var/log/syslog';
  }

  function orderSyslogRange(first, second) {
    if (String(second) < String(first)) return { start: second, end: first };
    return { start: first, end: second };
  }

  function testSchedule(timestamp, tests) {
    var base = parseSuiteTimestamp(timestamp);
    if (base === null) return [];
    var list = tests || [];
    var digits = scheduleFractionDigits(list);
    var rows = [];
    var offset = 0;
    for (var i = 0; i < list.length; i++) {
      var duration = Number(list[i] && list[i].time) || 0;
      rows.push({
        start: formatClock(base, offset, digits),
        end: formatClock(base, offset + duration, digits)
      });
      offset += duration;
    }
    return rows;
  }

  function iterationValue(test) {
    var properties = (test && test.properties) || [];
    for (var i = 0; i < properties.length; i++) {
      if (wildcardMatch(properties[i].name || "", "*iteration")) return String(properties[i].value);
    }
    return null;
  }

  function worseStatus(current, next) {
    var rank = { passed: 0, skipped: 1, error: 2, failed: 3 };
    if (!current) return next;
    return (rank[next] || 0) > (rank[current] || 0) ? next : current;
  }

  function iterationCounts(tests) {
    var groups = {};
    var order = [];
    var singles = [];
    var list = tests || [];
    var current = null;
    for (var i = 0; i < list.length; i++) {
      var test = list[i] || {};
      var key = iterationValue(test);
      if (key !== null) current = key;
      if (current === null) {
        singles.push(test.status || "passed");
        continue;
      }
      if (!groups[current]) {
        groups[current] = test.status || "passed";
        order.push(current);
      } else {
        groups[current] = worseStatus(groups[current], test.status || "passed");
      }
    }
    var counts = { passed: 0, failed: 0, error: 0, skipped: 0, all: 0 };
    function add(status) {
      counts.all += 1;
      if (status === "failed") counts.failed += 1;
      else if (status === "error") counts.error += 1;
      else if (status === "skipped") counts.skipped += 1;
      else counts.passed += 1;
    }
    for (var g = 0; g < order.length; g++) add(groups[order[g]]);
    for (var s = 0; s < singles.length; s++) add(singles[s]);
    return counts;
  }

  function summaryOf(tests, duration) {
    var counts = iterationCounts(tests);
    return {
      passed: counts.passed,
      failed: counts.failed,
      errors: counts.error,
      skipped: counts.skipped,
      total: counts.all,
      duration: formatDuration(duration),
      duration_seconds: duration
    };
  }

  function groupFiles(files) {
    var reports = [];
    for (var i = 0; i < files.length; i++) {
      if (files[i] && isReport(files[i].path)) reports.push(files[i]);
    }
    var partsList = [];
    for (var r = 0; r < reports.length; r++) partsList.push(splitPath(reports[r].path));
    var prepared = [];
    var share = partsList.length > 0;
    var head = share ? partsList[0][0] : "";
    var deeper = false;
    for (var p = 0; p < partsList.length; p++) {
      if (!partsList[p].length || partsList[p][0] !== head) share = false;
      if (partsList[p].length >= 3) deeper = true;
    }
    if (share && deeper) {
      for (var s = 0; s < reports.length; s++) {
        if (partsList[s].length >= 3) prepared.push({ file: reports[s], parts: partsList[s].slice(1) });
      }
    } else {
      for (var n = 0; n < reports.length; n++) {
        if (partsList[n].length >= 2) prepared.push({ file: reports[n], parts: partsList[n] });
      }
    }
    var buckets = {};
    var order = [];
    for (var b = 0; b < prepared.length; b++) {
      var label = prepared[b].parts[0];
      if (!buckets[label]) {
        buckets[label] = [];
        order.push(label);
      }
      buckets[label].push(prepared[b].file);
    }
    var runs = [];
    for (var u = 0; u < order.length; u++) runs.push(loadBucket(order[u], buckets[order[u]]));
    return runs;
  }

  function loadBucket(label, items) {
    var tests = [];
    var errors = [];
    var paths = [];
    var timestamps = [];
    var suiteSeconds = 0;
    var sawTime = false;
    var suiteProperties = [];
    var hostname = "";
    for (var i = 0; i < items.length; i++) {
      paths.push(items[i].path);
      var report = parseXml(items[i].text || "");
      if (report.error) {
        errors.push(items[i].path + ": " + report.error);
        continue;
      }
      if (!hostname && report.hostname) hostname = report.hostname;
      for (var t = 0; t < report.tests.length; t++) {
        report.tests[t].source = items[i].path;
        tests.push(report.tests[t]);
      }
      if (report.timestamp) timestamps.push(report.timestamp);
      if (report.suiteSeconds !== null) {
        sawTime = true;
        suiteSeconds += report.suiteSeconds;
      }
      suiteProperties = suiteProperties.concat(report.suiteProperties || []);
    }
    if (!sawTime) {
      suiteSeconds = 0;
      for (var k = 0; k < tests.length; k++) suiteSeconds += tests[k].time;
    }
    timestamps.sort();
    var reports = [];
    for (var ri = 0; ri < items.length; ri++) {
      reports.push({ path: items[ri].path, text: items[ri].text || "" });
    }
    return {
      label: label,
      files: paths,
      reports: reports,
      timestamp: timestamps.length ? timestamps[0] : "",
      errors: errors,
      summary: summaryOf(tests, suiteSeconds),
      suiteProperties: suiteProperties,
      hostname: hostname,
      tests: tests
    };
  }

  function buildModel(files) {
    var runs = groupFiles(files || []);
    runs.sort(function (a, b) {
      var at = a.timestamp || "9999-99-99";
      var bt = b.timestamp || "9999-99-99";
      if (at < bt) return -1;
      if (at > bt) return 1;
      if (a.label < b.label) return -1;
      if (a.label > b.label) return 1;
      return 0;
    });
    return { runs: runs };
  }

  function svgChart(points, title) {
    var width = 800;
    var height = 280;
    var padL = 56;
    var padR = 16;
    var padT = 32;
    var padB = 48;
    var label = escapeHtml(title || "Measured value");
    var usable = [];
    for (var i = 0; i < (points || []).length; i++) {
      if (points[i] && typeof points[i].measured === "number") usable.push(points[i]);
    }
    if (!points || !points.length || !usable.length) {
      return '<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="' + label + '">' +
        '<text class="chart-label" x="24" y="40">No measured values for this selection.</text></svg>';
    }
    var domain = chartDomain(points);
    var xs = xPositions(points.length, width, padL, padR);
    var parts = ['<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="' + label + '">', "<title>" + label + "</title>"];
    var ticks = niceTicks(domain.lo, domain.hi);
    for (var tick = 0; tick < ticks.length; tick++) {
      var y = yOf(ticks[tick], domain, height, padT, padB);
      parts.push('<line class="grid" x1="' + padL + '" y1="' + num(y) + '" x2="' + (width - padR) + '" y2="' + num(y) + '"/>');
      parts.push('<text class="chart-label" x="' + (padL - 8) + '" y="' + num(y + 4) + '" text-anchor="end">' + escapeHtml(formatNumber(ticks[tick])) + "</text>");
    }
    parts.push(bandMarkup(points, xs, domain, height, padT, padB));
    parts.push(referenceLine(points, xs, domain, height, padT, padB, "target", "target", padL, width - padR));
    var measured = [];
    for (var m = 0; m < points.length; m++) if (typeof points[m].measured === "number") measured.push(points[m].measured);
    if (measured.length) {
      var sum = 0;
      for (var s = 0; s < measured.length; s++) sum += measured[s];
      var mean = sum / measured.length;
      var my = yOf(mean, domain, height, padT, padB);
      parts.push('<line class="mean" x1="' + padL + '" y1="' + num(my) + '" x2="' + (width - padR) + '" y2="' + num(my) + '"/>');
      parts.push('<text class="chart-label" x="' + (width - padR) + '" y="' + num(my - 6) + '" text-anchor="end">mean ' + escapeHtml(formatNumber(mean)) + "</text>");
    }
    parts.push(seriesLine(points, xs, domain, height, padT, padB));
    for (var c = 0; c < points.length; c++) {
      if (typeof points[c].measured !== "number") continue;
      var outside = isOutside(points[c]);
      var cy = yOf(points[c].measured, domain, height, padT, padB);
      parts.push('<circle class="' + (outside ? "point outside" : "point") + '" cx="' + num(xs[c]) + '" cy="' + num(cy) + '" r="5"><title>' + escapeHtml(pointTip(points[c])) + "</title></circle>");
    }
    for (var lab = 0; lab < points.length; lab++) {
      parts.push('<text class="chart-label" text-anchor="middle" x="' + num(xs[lab]) + '" y="' + (height - 18) + '">' + escapeHtml(shortLabel(points[lab].label || "")) + "</text>");
    }
    parts.push(legendMarkup(padL));
    parts.push("</svg>");
    return parts.join("");
  }

  function chartDomain(points) {
    var lo = null;
    var hi = null;
    function consider(value) {
      if (typeof value !== "number") return;
      if (lo === null || value < lo) lo = value;
      if (hi === null || value > hi) hi = value;
    }
    for (var i = 0; i < points.length; i++) {
      consider(points[i].measured);
      consider(points[i].target);
      consider(points[i].minimum);
      consider(points[i].maximum);
    }
    if (lo === null) return { lo: 0, hi: 1 };
    if (lo === hi) {
      lo -= 1;
      hi += 1;
    }
    var pad = (hi - lo) * 0.12;
    return { lo: lo - pad, hi: hi + pad };
  }

  function yOf(value, domain, height, padT, padB) {
    return padT + (domain.hi - value) / (domain.hi - domain.lo) * (height - padT - padB);
  }

  function xPositions(count, width, padL, padR) {
    var xs = [];
    var inner = width - padL - padR;
    for (var i = 0; i < count; i++) {
      if (count === 1) xs.push(padL + inner / 2);
      else xs.push(padL + inner * i / (count - 1));
    }
    return xs;
  }

  function niceTicks(lo, hi) {
    var span = hi - lo;
    if (!(span > 0)) return [lo, hi];
    var raw = span / 3;
    var magnitude = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
    var residual = raw / magnitude;
    var nice = residual <= 1 ? 1 : residual <= 2 ? 2 : residual <= 5 ? 5 : 10;
    var step = nice * magnitude;
    var start = Math.ceil((lo + step * 1e-9) / step) * step;
    var places = Math.max(0, Math.ceil(-Math.log(step) / Math.LN10 - 1e-9));
    var ticks = [];
    var value = start;
    while (value < hi - step * 1e-9 && ticks.length < 8) {
      ticks.push(Number(value.toFixed(places)));
      value += step;
    }
    return ticks.length ? ticks : [lo, hi];
  }

  function bandMarkup(points, xs, domain, height, padT, padB) {
    var segment = [];
    var chunks = [];
    function y(value) { return yOf(value, domain, height, padT, padB); }
    function flush() {
      if (segment.length === 1) {
        var only = segment[0];
        var top = Math.min(y(only.point.maximum), y(only.point.minimum));
        var box = Math.abs(y(only.point.minimum) - y(only.point.maximum));
        chunks.push('<rect class="band" x="' + num(only.x - 16) + '" y="' + num(top) + '" width="32" height="' + num(box) + '"/>');
      } else if (segment.length >= 2) {
        var forward = [];
        var backward = [];
        for (var i = 0; i < segment.length; i++) forward.push(num(segment[i].x) + "," + num(y(segment[i].point.maximum)));
        for (var j = segment.length - 1; j >= 0; j--) backward.push(num(segment[j].x) + "," + num(y(segment[j].point.minimum)));
        chunks.push('<polygon class="band" points="' + forward.join(" ") + " " + backward.join(" ") + '"/>');
      }
      segment = [];
    }
    for (var p = 0; p < points.length; p++) {
      if (typeof points[p].minimum !== "number" || typeof points[p].maximum !== "number") {
        flush();
        continue;
      }
      segment.push({ x: xs[p], point: points[p] });
    }
    flush();
    return chunks.join("");
  }

  function referenceLine(points, xs, domain, height, padT, padB, field, css, x0, x1) {
    var values = [];
    for (var i = 0; i < points.length; i++) if (typeof points[i][field] === "number") values.push(points[i][field]);
    if (!values.length) return "";
    var same = true;
    for (var v = 1; v < values.length; v++) if (Math.abs(values[v] - values[0]) > 1e-9) same = false;
    if (values.length === 1 || same) {
      var y = yOf(values[0], domain, height, padT, padB);
      return '<line class="' + css + '" x1="' + x0 + '" y1="' + num(y) + '" x2="' + x1 + '" y2="' + num(y) + '"/>';
    }
    return seriesField(points, xs, domain, height, padT, padB, field, css);
  }

  function seriesLine(points, xs, domain, height, padT, padB) {
    return seriesField(points, xs, domain, height, padT, padB, "measured", "series");
  }

  function seriesField(points, xs, domain, height, padT, padB, field, css) {
    var current = [];
    var chunks = [];
    function flush() {
      if (current.length >= 2) chunks.push('<polyline class="' + css + '" points="' + current.join(" ") + '"/>');
      current = [];
    }
    for (var i = 0; i < points.length; i++) {
      if (typeof points[i][field] !== "number") {
        flush();
        continue;
      }
      current.push(num(xs[i]) + "," + num(yOf(points[i][field], domain, height, padT, padB)));
    }
    flush();
    return chunks.join("");
  }

  function isOutside(point) {
    if (typeof point.measured !== "number") return false;
    if (typeof point.minimum === "number" && point.measured < point.minimum) return true;
    if (typeof point.maximum === "number" && point.measured > point.maximum) return true;
    return false;
  }

  function pointTip(point) {
    var bits = [point.label || "", "measured " + formatNumber(point.measured)];
    if (typeof point.target === "number") bits.push("target " + formatNumber(point.target));
    if (typeof point.minimum === "number") bits.push("min " + formatNumber(point.minimum));
    if (typeof point.maximum === "number") bits.push("max " + formatNumber(point.maximum));
    if (isOutside(point)) bits.push("outside limits");
    return bits.join(", ");
  }

  function shortLabel(label) {
    var text = String(label).replace(/\s+/g, " ").replace(/^\s+|\s+$/g, "");
    if (text.length <= 18) return text;
    return text.slice(0, 17) + "...";
  }

  function legendMarkup(x) {
    var y = 16;
    var items = [["series", "Measured"], ["target", "Target"], ["band", "Limits"], ["mean", "Mean"]];
    var parts = [];
    var cursor = x;
    for (var i = 0; i < items.length; i++) {
      if (items[i][0] === "band") parts.push('<rect class="band" x="' + num(cursor) + '" y="' + (y - 6) + '" width="18" height="12"/>');
      else parts.push('<line class="' + items[i][0] + '" x1="' + num(cursor) + '" y1="' + y + '" x2="' + num(cursor + 18) + '" y2="' + y + '"/>');
      parts.push('<text class="chart-label" x="' + num(cursor + 22) + '" y="' + (y + 4) + '">' + items[i][1] + "</text>");
      cursor += 22 + 8 * items[i][1].length;
    }
    return parts.join("");
  }

  function num(value) {
    return Number(value).toFixed(2);
  }

  function isIpmiSel(name) {
    var text = String(name || "");
    return text === "ipmi_sel" || text.slice(-9) === ".ipmi_sel";
  }

  function bootStateSeries(value) {
    var lines = propertyDisplayText(value).split("\n");
    var states = [];
    for (var i = 0; i < lines.length; i++) {
      if (lines[i].indexOf("Boot State") < 0) continue;
      var time = /(\d{2}):(\d{2}):(\d{2})/.exec(lines[i]);
      var hex = /Boot State\s+(0x[0-9A-Fa-f]+)/.exec(lines[i]);
      if (!time || !hex) continue;
      states.push({
        name: hex[1],
        stamp: Number(time[1]) * 3600 + Number(time[2]) * 60 + Number(time[3])
      });
    }
    var series = [];
    for (var s = 1; s < states.length; s++) {
      var delta = states[s].stamp - states[s - 1].stamp;
      if (delta < 0) delta += 86400;
      var fromState = parseInt(states[s - 1].name, 16);
      var toState = parseInt(states[s].name, 16);
      series.push({
        name: fromState + " -> " + toState + " (" + states[s - 1].name + " -> " + states[s].name + ")",
        seconds: delta
      });
    }
    return series;
  }

  function numericSeries(runs, kind, value) {
    var sel = { kind: kind, value: value };
    var series = {};
    var order = [];
    function add(name, number, source) {
      var key = source && source !== name ? source + "\n" + name : name;
      if (!series[key]) {
        series[key] = { name: name, values: [], source: source || name };
        order.push(key);
      }
      series[key].values.push(number);
    }
    var list = runs || [];
    for (var i = 0; i < list.length; i++) {
      var tests = list[i].tests || [];
      for (var j = 0; j < tests.length; j++) {
        var test = tests[j];
        if (!matches(test, sel)) continue;
        var usedMeasured = false;
        if (typeof test.measured === "number") {
          add("measured", test.measured);
          usedMeasured = true;
        }
        var props = test.properties || [];
        for (var p = 0; p < props.length; p++) {
          if (usedMeasured && sameToken(props[p].name, "measured")) continue;
          if (isIpmiSel(props[p].name)) {
            var boots = bootStateSeries(props[p].value);
            for (var step = 0; step < boots.length; step++) add(boots[step].name, boots[step].seconds, props[p].name);
            continue;
          }
          var number = parseNumber(props[p].value);
          if (number === null) continue;
          add(props[p].name, number);
        }
      }
    }
    var result = [];
    for (var s = 0; s < order.length; s++) {
      result.push({ name: series[order[s]].name, values: series[order[s]].values, source: series[order[s]].source });
    }
    return result;
  }

  function histogramStats(values) {
    var nums = [];
    for (var i = 0; i < (values || []).length; i++) {
      if (typeof values[i] === "number" && values[i] === values[i]) nums.push(values[i]);
    }
    if (!nums.length) return { count: 0, min: null, max: null, average: null, stdev: null };
    var lo = nums[0];
    var hi = nums[0];
    var sum = 0;
    for (var n = 0; n < nums.length; n++) {
      if (nums[n] < lo) lo = nums[n];
      if (nums[n] > hi) hi = nums[n];
      sum += nums[n];
    }
    var average = sum / nums.length;
    var variance = 0;
    for (var k = 0; k < nums.length; k++) {
      var delta = nums[k] - average;
      variance += delta * delta;
    }
    var stdev = nums.length > 1 ? Math.sqrt(variance / (nums.length - 1)) : 0;
    return { count: nums.length, min: lo, max: hi, average: average, stdev: stdev };
  }

  function barFraction(count, peak, logScale) {
    if (!(count > 0) || !(peak > 0)) return 0;
    if (!logScale) return count / peak;
    return Math.log(1 + count) / Math.log(1 + peak);
  }

  function histogramPointerValue(pointerX, padLeft, plotWidth, lo, hi) {
    if (!(plotWidth > 0) || lo === hi) return lo;
    var t = (pointerX - padLeft) / plotWidth;
    if (t < 0) t = 0;
    if (t > 1) t = 1;
    return lo + t * (hi - lo);
  }

  function histogramBarValue(pointerX, padLeft, plotWidth, lo, bin, binCount, whole) {
    if (!(plotWidth > 0) || !(binCount > 0)) return lo;
    var t = (pointerX - padLeft) / plotWidth;
    if (t < 0) t = 0;
    if (t > 1) t = 1;
    var index = Math.floor(t * binCount);
    if (index >= binCount) index = binCount - 1;
    if (index < 0) index = 0;
    var value = lo + bin * index;
    if (whole) return Math.round(value);
    return Math.round(value * 10) / 10;
  }

  function dataExtent(values) {
    var lo = null;
    var hi = null;
    for (var i = 0; i < (values || []).length; i++) {
      if (typeof values[i] !== "number" || values[i] !== values[i]) continue;
      if (lo === null || values[i] < lo) lo = values[i];
      if (hi === null || values[i] > hi) hi = values[i];
    }
    if (lo === null) return null;
    return { lo: lo, hi: hi };
  }

  function histogramZoomRange(marks, dataLo, dataHi) {
    if (!marks) return null;
    var lo = marks.lowOpen ? dataLo : marks.low;
    var hi = marks.highOpen ? dataHi : marks.high;
    if (typeof lo !== "number" || typeof hi !== "number" || hi < lo) return null;
    return { lo: lo, hi: hi };
  }

  function nextHistogramZoom(zoomed, hasRange) {
    if (zoomed) return false;
    return !!hasRange;
  }

  function valuesInRange(values, lo, hi) {
    var kept = [];
    for (var i = 0; i < values.length; i++) {
      if (values[i] >= lo && values[i] <= hi) kept.push(values[i]);
    }
    return kept;
  }

  function histogramHeight(compareOn) {
    return compareOn ? 150 : 300;
  }

  function suitePropertyValue(run, name) {
    var props = (run && run.suiteProperties) || [];
    for (var i = 0; i < props.length; i++) {
      if (props[i].name === name) return String(props[i].value);
    }
    return "";
  }

  function suiteCompareNames(runs) {
    var names = [];
    var seen = {};
    var list = runs || [];
    for (var i = 0; i < list.length; i++) {
      var props = list[i].suiteProperties || [];
      for (var p = 0; p < props.length; p++) {
        var name = props[p].name || "";
        if (!name || seen[name]) continue;
        seen[name] = true;
        names.push(name);
      }
    }
    return names;
  }

  function suiteCompareValues(runs, name) {
    var values = [];
    var seen = {};
    var list = runs || [];
    for (var i = 0; i < list.length; i++) {
      var value = suitePropertyValue(list[i], name);
      if (!value || seen[value]) continue;
      seen[value] = true;
      values.push(value);
    }
    return values;
  }

  function runsForCompare(runs, name, values) {
    var wanted = {};
    var chosen = values || [];
    for (var v = 0; v < chosen.length; v++) wanted[chosen[v]] = true;
    var kept = [];
    var list = runs || [];
    for (var i = 0; i < list.length; i++) {
      if (wanted[suitePropertyValue(list[i], name)]) kept.push(list[i]);
    }
    return kept;
  }

  function runDateKey(run) {
    var match = /^(\d{4}-\d{2}-\d{2})/.exec(String((run && run.timestamp) || ""));
    return match ? match[1] : "";
  }

  function runsForDateCompare(runs, cutoff, side) {
    var kept = [];
    var list = runs || [];
    var cut = String(cutoff || "");
    if (!cut) return kept;
    for (var i = 0; i < list.length; i++) {
      var day = runDateKey(list[i]);
      if (!day) continue;
      if (side === "A" && day < cut) kept.push(list[i]);
      if (side === "B" && day >= cut) kept.push(list[i]);
    }
    return kept;
  }

  function histogram(values, title, scale, range, height) {
    var width = 800;
    height = height || 300;
    var padL = 48;
    var padR = 16;
    var padT = 36;
    var padB = 56;
    var logScale = scale === "log";
    var label = escapeHtml(title || "Values");
    var nums = [];
    for (var i = 0; i < (values || []).length; i++) {
      if (typeof values[i] === "number" && values[i] === values[i]) nums.push(values[i]);
    }
    if (!nums.length) {
      return '<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="' + label + '">' +
        '<text class="chart-label" x="24" y="40">No numeric values for this histogram.</text></svg>';
    }
    var lo = nums[0];
    var hi = nums[0];
    for (var n = 1; n < nums.length; n++) {
      if (nums[n] < lo) lo = nums[n];
      if (nums[n] > hi) hi = nums[n];
    }
    if (range && typeof range.lo === "number" && typeof range.hi === "number") {
      lo = range.lo;
      hi = range.hi;
      nums = valuesInRange(nums, lo, hi);
      if (!nums.length) {
        return '<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="' + label + '">' +
          '<text class="chart-label" x="24" y="40">No numeric values for this histogram.</text></svg>';
      }
    }
    var bins = histogramCounts(nums, lo, hi);
    var peak = 1;
    for (var b = 0; b < bins.length; b++) if (bins[b].count > peak) peak = bins[b].count;
    var stats = histogramStats(nums);
    var innerH = height - padT - padB;
    var yAxis = logScale ? logCountTicks(peak, innerH) : countTicks(peak, innerH);
    padL = Math.max(padL, 16 + 8 * String(peak).length);
    var innerW = width - padL - padR;
    var parts = [
      '<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="' + label + '" data-min="' +
        escapeHtml(formatNumber(lo)) + '" data-max="' + escapeHtml(formatNumber(hi)) + '" data-lo="' + lo +
        '" data-hi="' + hi + '" data-bin="' + escapeHtml(String(bins.bin)) + '" data-bin-count="' + bins.length +
        '" data-whole="' + (valuesAreWhole(nums) ? "1" : "0") + '" data-y-step="' + yAxis.step +
        '" data-scale="' + (logScale ? "log" : "linear") + '" data-count="' + stats.count +
        '" data-pad-left="' + padL + '" data-plot-width="' + innerW + '" data-plot-top="' + padT +
        '" data-plot-bottom="' + (padT + innerH) + '">',
      "<title>" + label + "</title>",
      '<text class="chart-label hist-stats" x="' + padL + '" y="16">count ' + stats.count +
        "   min " + escapeHtml(formatNumber(stats.min)) +
        "   max " + escapeHtml(formatNumber(stats.max)) +
        "   stdev " + escapeHtml(formatNumber(stats.stdev)) +
        "   average " + escapeHtml(formatNumber(stats.average)) + "</text>"
    ];
    for (var tick = 0; tick < yAxis.ticks.length; tick++) {
      var gy = tickY(yAxis.ticks[tick], peak, innerH, padT, logScale);
      parts.push('<line class="grid" x1="' + padL + '" y1="' + num(gy) + '" x2="' + (width - padR) + '" y2="' + num(gy) + '"/>');
      parts.push('<text class="chart-label y-tick" x="' + (padL - 8) + '" y="' + num(gy + 4) + '" text-anchor="end">' + yAxis.ticks[tick] + "</text>");
    }
    var slot = innerW / bins.length;
    for (var bar = 0; bar < bins.length; bar++) {
      var barH = innerH * barFraction(bins[bar].count, peak, logScale);
      var x = padL + slot * bar + 2;
      var y = padT + innerH - barH;
      parts.push('<rect class="bar" x="' + num(x) + '" y="' + num(y) + '" width="' + num(Math.max(1, slot - 4)) + '" height="' + num(barH) + '"><title>' +
        escapeHtml(formatNumber(bins[bar].lo) + "–" + formatNumber(bins[bar].hi) + ": " + bins[bar].count) + "</title></rect>");
    }
    parts.push('<text class="chart-label" x="' + padL + '" y="' + (height - 28) + '">' + escapeHtml(formatNumber(lo)) + "</text>");
    parts.push('<text class="chart-label" text-anchor="end" x="' + (width - padR) + '" y="' + (height - 28) + '">' + escapeHtml(formatNumber(hi)) + "</text>");
    parts.push('<text class="chart-label hist-pointer" visibility="hidden" y="' + (height - 8) + '" text-anchor="middle"></text>');
    parts.push("</svg>");
    return parts.join("");
  }

  var OVERLAY_COLORS = ["#79b8ff", "#3ddc97", "#ffb020", "#d2b4ff", "#ff7b7b", "#7ee0d6", "#f5d76e", "#ff9ec8"];

  function overlayChoices(names, settings, selected) {
    var taken = {};
    var chosen = selected || [];
    for (var i = 0; i < chosen.length; i++) taken[chosen[i]] = true;
    var choices = [];
    var list = names || [];
    for (var n = 0; n < list.length; n++) {
      if (taken[list[n]]) continue;
      if (!propertyShown(settings, list[n])) continue;
      choices.push(list[n]);
    }
    return choices;
  }

  function overlayHistogram(series, scale, range, height) {
    var width = 800;
    height = height || 300;
    var padL = 48;
    var padR = 16;
    var padT = 36;
    var padB = 56;
    var logScale = scale === "log";
    var lists = [];
    var all = [];
    var source = series || [];
    for (var i = 0; i < source.length; i++) {
      var nums = [];
      var values = source[i].values || [];
      for (var v = 0; v < values.length; v++) {
        if (typeof values[v] === "number" && values[v] === values[v]) nums.push(values[v]);
      }
      if (!nums.length) continue;
      lists.push({
        name: source[i].name || "",
        values: nums,
        color: source[i].color || OVERLAY_COLORS[lists.length % OVERLAY_COLORS.length]
      });
      for (var n = 0; n < nums.length; n++) all.push(nums[n]);
    }
    if (!lists.length) {
      return '<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="Combined histogram">' +
        '<text class="chart-label" x="24" y="40">No numeric values for this histogram.</text></svg>';
    }
    var lo = all[0];
    var hi = all[0];
    for (var a = 1; a < all.length; a++) {
      if (all[a] < lo) lo = all[a];
      if (all[a] > hi) hi = all[a];
    }
    if (range && typeof range.lo === "number" && typeof range.hi === "number") {
      lo = range.lo;
      hi = range.hi;
      all = valuesInRange(all, lo, hi);
      for (var s = 0; s < lists.length; s++) lists[s].values = valuesInRange(lists[s].values, lo, hi);
      if (!all.length) {
        return '<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="Combined histogram">' +
          '<text class="chart-label" x="24" y="40">No numeric values for this histogram.</text></svg>';
      }
    }
    var template = histogramCounts(all, lo, hi);
    var counts = [];
    var peak = 1;
    for (var s = 0; s < lists.length; s++) {
      var row = [];
      for (var b = 0; b < template.length; b++) row.push(0);
      for (var k = 0; k < lists[s].values.length; k++) {
        var index = 0;
        if (hi > lo) {
          index = Math.floor((lists[s].values[k] - lo) / template.bin + 1e-9);
          if (index >= template.length) index = template.length - 1;
          if (index < 0) index = 0;
        }
        row[index] += 1;
        if (row[index] > peak) peak = row[index];
      }
      counts.push(row);
    }
    var innerH = height - padT - padB;
    var yAxis = logScale ? logCountTicks(peak, innerH) : countTicks(peak, innerH);
    padL = Math.max(padL, 16 + 8 * String(peak).length);
    var innerW = width - padL - padR;
    var parts = [
      '<svg viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="Combined histogram" data-lo="' + lo +
        '" data-hi="' + hi + '" data-bin="' + template.bin + '" data-bin-count="' + template.length +
        '" data-whole="' + (valuesAreWhole(all) ? "1" : "0") + '" data-pad-left="' + padL + '" data-plot-width="' + innerW +
        '" data-plot-top="' + padT + '" data-plot-bottom="' + (padT + innerH) + '" data-scale="' +
        (logScale ? "log" : "linear") + '">',
      "<title>Combined histogram</title>"
    ];
    for (var tick = 0; tick < yAxis.ticks.length; tick++) {
      var gy = tickY(yAxis.ticks[tick], peak, innerH, padT, logScale);
      parts.push('<line class="grid" x1="' + padL + '" y1="' + num(gy) + '" x2="' + (width - padR) + '" y2="' + num(gy) + '"/>');
      parts.push('<text class="chart-label y-tick" x="' + (padL - 8) + '" y="' + num(gy + 4) + '" text-anchor="end">' + yAxis.ticks[tick] + "</text>");
    }
    var slot = innerW / template.length;
    var group = slot / lists.length;
    for (var bar = 0; bar < template.length; bar++) {
      for (var seriesIndex = 0; seriesIndex < lists.length; seriesIndex++) {
        var count = counts[seriesIndex][bar];
        var barH = innerH * barFraction(count, peak, logScale);
        var x = padL + slot * bar + group * seriesIndex + 1;
        var y = padT + innerH - barH;
        parts.push('<rect class="overlay-bar" data-series="' + escapeHtml(lists[seriesIndex].name) + '" style="fill:' + lists[seriesIndex].color + '" x="' + num(x) + '" y="' + num(y) +
          '" width="' + num(Math.max(1, group - 2)) + '" height="' + num(barH) + '"><title>' +
          escapeHtml(lists[seriesIndex].name + " " + formatNumber(template[bar].lo) + "–" + formatNumber(template[bar].hi) + ": " + count) +
          "</title></rect>");
      }
    }
    parts.push('<text class="chart-label" x="' + padL + '" y="' + (height - 28) + '">' + escapeHtml(formatNumber(lo)) + "</text>");
    parts.push('<text class="chart-label" text-anchor="end" x="' + (width - padR) + '" y="' + (height - 28) + '">' + escapeHtml(formatNumber(hi)) + "</text>");
    parts.push('<text class="chart-label hist-pointer" visibility="hidden" y="' + (height - 8) + '" text-anchor="middle"></text>');
    parts.push("</svg>");
    return parts.join("");
  }

  function valuesAreWhole(values) {
    for (var i = 0; i < values.length; i++) {
      if (Math.abs(values[i] - Math.round(values[i])) > 1e-9) return false;
    }
    return true;
  }

  function histogramCounts(values, lo, hi) {
    var bin = 1;
    var binCount = 1;
    if (hi > lo && !valuesAreWhole(values)) {
      bin = 0.1;
      binCount = Math.max(1, Math.ceil((hi - lo) / bin - 1e-9));
    } else if (hi > lo) {
      binCount = Math.max(1, Math.min(12, Math.ceil(Math.sqrt(values.length))));
      bin = (hi - lo) / binCount;
    }
    var bins = [];
    for (var i = 0; i < binCount; i++) {
      var start = lo + bin * i;
      var end = i === binCount - 1 ? hi : lo + bin * (i + 1);
      bins.push({ lo: start, hi: end, count: 0 });
    }
    for (var v = 0; v < values.length; v++) {
      var index = 0;
      if (hi > lo) {
        index = Math.floor((values[v] - lo) / bin + 1e-9);
        if (index >= binCount) index = binCount - 1;
        if (index < 0) index = 0;
      }
      bins[index].count += 1;
    }
    bins.bin = bin;
    return bins;
  }

  function countTicks(peak, innerH) {
    var gap = 18;
    var maxLabels = Math.max(2, Math.floor(innerH / gap));
    var step = 1;
    if (peak > maxLabels - 1) {
      var raw = peak / (maxLabels - 1);
      var magnitude = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
      var residual = raw / magnitude;
      var nice = residual <= 1 ? 1 : residual <= 2 ? 2 : residual <= 5 ? 5 : 10;
      step = Math.max(1, nice * magnitude);
    }
    var ticks = [];
    for (var value = 0; value <= peak; value += step) ticks.push(value);
    var last = ticks[ticks.length - 1];
    if (last !== peak) {
      var pixelGap = innerH * (peak - last) / peak;
      if (pixelGap >= gap) ticks.push(peak);
    }
    return { step: step, ticks: ticks };
  }

  function tickY(tick, peak, innerH, padT, logScale) {
    if (!logScale) return padT + innerH - (innerH * tick / peak);
    if (!(tick > 0)) return padT + innerH;
    return padT + innerH - innerH * barFraction(tick, peak, true);
  }

  function logCountTicks(peak, innerH) {
    var gap = 18;
    var candidates = [];
    function push(value) {
      if (value >= 1 && value <= peak && candidates[candidates.length - 1] !== value) candidates.push(value);
    }
    var magnitude = 1;
    while (magnitude <= peak) {
      push(magnitude);
      push(2 * magnitude);
      push(5 * magnitude);
      magnitude *= 10;
    }
    push(peak);
    var kept = [];
    var lastY = null;
    for (var i = 0; i < candidates.length; i++) {
      var y = tickY(candidates[i], peak, innerH, 0, true);
      if (lastY !== null && Math.abs(lastY - y) < gap) continue;
      kept.push(candidates[i]);
      lastY = y;
    }
    var step = kept.length > 1 ? kept[1] - kept[0] : 1;
    return { step: step, ticks: kept };
  }

  function parseRunId(label) {
    var match = /^(.*)-(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})-([0-9a-fA-F]+)$/.exec(String(label || ""));
    if (!match || !match[1]) return null;
    return {
      name: match[1],
      date: match[4] + "." + match[3] + "." + match[2],
      time: match[5] + ":" + match[6] + ":" + match[7],
      sortKey: match[2] + match[3] + match[4] + match[5] + match[6] + match[7]
    };
  }

  function runOutcomeCounts(run) {
    var summary = (run && run.summary) || {};
    var passed = Number(summary.passed) || 0;
    var other = (Number(summary.failed) || 0) + (Number(summary.errors) || 0) + (Number(summary.skipped) || 0);
    return { passed: passed, other: other };
  }

  function groupRuns(runs) {
    var items = [];
    var list = runs || [];
    for (var i = 0; i < list.length; i++) {
      var label = list[i].label || "";
      var parsed = parseRunId(label);
      var sortKey = parsed ? parsed.sortKey : suiteSortKey(list[i].timestamp);
      var text = parsed ? parsed.time + " " + parsed.name : label;
      var bench = benchValue(list[i]);
      if (bench) text += " " + bench;
      var counts = runOutcomeCounts(list[i]);
      items.push({
        index: i,
        text: text,
        passed: counts.passed,
        other: counts.other,
        date: parsed ? parsed.date : suiteDate(list[i].timestamp),
        sortKey: sortKey || ""
      });
    }
    items.sort(function (a, b) {
      if (a.sortKey === b.sortKey) return a.index - b.index;
      if (!a.sortKey) return 1;
      if (!b.sortKey) return -1;
      return a.sortKey < b.sortKey ? 1 : -1;
    });
    var groups = [];
    for (var j = 0; j < items.length; j++) {
      if (!groups.length || groups[groups.length - 1].date !== items[j].date) {
        groups.push({ date: items[j].date, rows: [] });
      }
      groups[groups.length - 1].rows.push({
        index: items[j].index,
        text: items[j].text,
        passed: items[j].passed,
        other: items[j].other,
        id: list[items[j].index].label || ""
      });
    }
    return groups;
  }

  function propertyNamed(properties, wanted) {
    var list = properties || [];
    var key = String(wanted || "").toLowerCase();
    for (var i = 0; i < list.length; i++) {
      if (String(list[i].name || "").toLowerCase() !== key) continue;
      var value = String(list[i].value || "").replace(/^\s+|\s+$/g, "");
      if (value) return value;
    }
    return "";
  }

  function benchValue(run) {
    if (!run) return "";
    var named = propertyNamed(run.suiteProperties, "bench");
    if (named) return named;
    var tests = run.tests || [];
    for (var i = 0; i < tests.length; i++) {
      named = propertyNamed(tests[i].properties, "bench");
      if (named) return named;
    }
    return String(run.hostname || "").replace(/^\s+|\s+$/g, "");
  }

  function suiteDate(timestamp) {
    var match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(timestamp || ""));
    if (!match) return "";
    return match[3] + "." + match[2] + "." + match[1];
  }

  function suiteSortKey(timestamp) {
    var match = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})/.exec(String(timestamp || ""));
    if (!match) return "";
    return match[1] + match[2] + match[3] + match[4] + match[5] + match[6];
  }

  function testNumber(name) {
    var text = String(name || "");
    var re = /run-0*(\d+)/ig;
    var match;
    var found = null;
    while ((match = re.exec(text))) found = parseInt(match[1], 10);
    return found;
  }

  function parseTestSelection(text) {
    var raw = String(text || "").replace(/^\s+|\s+$/g, "");
    if (!raw) return null;
    var parts = raw.split(",");
    var seen = {};
    var found = [];
    function add(number) {
      if (seen[number]) return;
      seen[number] = true;
      found.push(number);
    }
    for (var i = 0; i < parts.length; i++) {
      var part = parts[i].replace(/^\s+|\s+$/g, "");
      if (!part) continue;
      var range = /^0*(\d+)\s*-\s*0*(\d+)$/.exec(part);
      if (range) {
        var start = parseInt(range[1], 10);
        var end = parseInt(range[2], 10);
        if (start > end) {
          var swap = start;
          start = end;
          end = swap;
        }
        if (end - start > 10000) end = start + 10000;
        for (var n = start; n <= end; n++) add(n);
        continue;
      }
      var single = /^0*(\d+)$/.exec(part);
      if (single) add(parseInt(single[1], 10));
    }
    found.sort(function (a, b) { return a - b; });
    return found;
  }

  function testVisible(name, status, statusFilter, selectionText, properties, queryText) {
    var statusOk = !statusFilter || statusFilter === "all" || status === statusFilter;
    var wanted = parseTestSelection(selectionText);
    var numberOk = true;
    if (wanted !== null) {
      var number = testNumber(name);
      numberOk = number !== null && wanted.indexOf(number) >= 0;
    }
    if (!statusOk || !numberOk) return false;
    var parsed = parsePropertyQuery(queryText);
    if (!parsed.ok || parsed.empty) return true;
    return propertyQueryMatches(parsed, properties);
  }

  function summaryCardFilter(label) {
    if (label === "Failed") return "failed";
    if (label === "Errors") return "error";
    if (label === "Skipped") return "skipped";
    return "";
  }

  function statusFilterCounts(tests, selectionText, queryText) {
    var visible = [];
    var list = tests || [];
    for (var i = 0; i < list.length; i++) {
      var test = list[i] || {};
      if (!testVisible(test.name, test.status, "all", selectionText, test.properties, queryText)) continue;
      visible.push(test);
    }
    return iterationCounts(visible);
  }

  function isNumericText(value) {
    return /^-?\d+(?:\.\d+)?$/.test(String(value).replace(/^\s+|\s+$/g, ""));
  }

  function wildcardMatch(text, pattern) {
    var source = "^";
    var raw = String(pattern);
    for (var i = 0; i < raw.length; i++) {
      var ch = raw.charAt(i);
      if (ch === "*") source += "[\\s\\S]*";
      else if (ch === "?") source += "[\\s\\S]";
      else if ("\\^$+.()|{}[]".indexOf(ch) >= 0) source += "\\" + ch;
      else source += ch;
    }
    return new RegExp(source + "$").test(String(text));
  }

  function compareProperty(left, op, right) {
    var rawLeft = String(left);
    var rawRight = String(right);
    if (/[*?]/.test(rawRight) && (op === "=" || op === "!=")) {
      var matched = wildcardMatch(rawLeft, rawRight);
      return op === "=" ? matched : !matched;
    }
    var numeric = isNumericText(rawLeft) && isNumericText(rawRight);
    var a = numeric ? parseFloat(rawLeft) : rawLeft;
    var b = numeric ? parseFloat(rawRight) : rawRight;
    if (op === "=") return a === b;
    if (op === "!=") return a !== b;
    if (op === "<") return a < b;
    if (op === "<=") return a <= b;
    if (op === ">") return a > b;
    if (op === ">=") return a >= b;
    return false;
  }

  function tokenizePropertyQuery(text) {
    var source = String(text || "");
    var index = 0;
    var tokens = [];
    while (index < source.length) {
      if (/\s/.test(source.charAt(index))) {
        index += 1;
        continue;
      }
      var quote = source.charAt(index);
      if (quote === '"' || quote === "'") {
        index += 1;
        var quoted = "";
        while (index < source.length && source.charAt(index) !== quote) {
          quoted += source.charAt(index);
          index += 1;
        }
        if (index >= source.length) return { error: "Unclosed quote" };
        index += 1;
        tokens.push({ type: "word", value: quoted });
        continue;
      }
      var op = /^(!=|<=|>=|=|<|>)/.exec(source.slice(index));
      if (op) {
        tokens.push({ type: "op", value: op[1] });
        index += op[1].length;
        continue;
      }
      var word = /^[^\s!=<>"']+/.exec(source.slice(index));
      if (!word) return { error: "Invalid query" };
      if (/^(and|or)$/i.test(word[0])) tokens.push({ type: word[0].toLowerCase() });
      else tokens.push({ type: "word", value: word[0] });
      index += word[0].length;
    }
    return { tokens: tokens };
  }

  function parsePropertyQuery(text) {
    var raw = String(text || "").replace(/^\s+|\s+$/g, "");
    if (!raw) return { ok: true, empty: true };
    var lexed = tokenizePropertyQuery(raw);
    if (lexed.error) return { ok: false, empty: false, error: lexed.error };
    var tokens = lexed.tokens;
    var pos = 0;
    function peek() { return tokens[pos]; }
    function eat() { return tokens[pos++]; }
    function parseComparison() {
      var name = eat();
      var op = eat();
      var value = eat();
      if (!name || name.type !== "word" || !op || op.type !== "op" || !value || value.type !== "word") return null;
      return { type: "cmp", name: name.value, op: op.value, value: value.value };
    }
    function parseAnd() {
      var first = parseComparison();
      if (!first) return null;
      var terms = [first];
      while (peek() && peek().type === "and") {
        eat();
        var next = parseComparison();
        if (!next) return null;
        terms.push(next);
      }
      return terms.length === 1 ? first : { type: "and", terms: terms };
    }
    function parseOr() {
      var first = parseAnd();
      if (!first) return null;
      var terms = [first];
      while (peek() && peek().type === "or") {
        eat();
        var next = parseAnd();
        if (!next) return null;
        terms.push(next);
      }
      return terms.length === 1 ? first : { type: "or", terms: terms };
    }
    var ast = parseOr();
    if (!ast || pos !== tokens.length) return { ok: false, empty: false, error: "Invalid query" };
    return { ok: true, empty: false, ast: ast };
  }

  function propertyQueryMatches(parsed, properties) {
    var list = properties || [];
    function valuesFor(name) {
      var found = [];
      for (var i = 0; i < list.length; i++) {
        if (list[i].name === name) found.push(list[i].value);
      }
      return found;
    }
    function evalNode(node) {
      if (!node) return false;
      if (node.type === "or") {
        for (var i = 0; i < node.terms.length; i++) if (evalNode(node.terms[i])) return true;
        return false;
      }
      if (node.type === "and") {
        for (var j = 0; j < node.terms.length; j++) if (!evalNode(node.terms[j])) return false;
        return true;
      }
      var values = valuesFor(node.name);
      for (var k = 0; k < values.length; k++) {
        if (compareProperty(values[k], node.op, node.value)) return true;
      }
      return false;
    }
    return evalNode(parsed.ast);
  }

  function propertyNameToken(query, caret) {
    var text = String(query || "");
    var pos = caret == null ? text.length : caret;
    if (pos < 0) pos = 0;
    if (pos > text.length) pos = text.length;
    var upto = text.slice(0, pos);
    var boundary = 0;
    var marker = /\b(?:AND|OR)\b/gi;
    var match;
    while ((match = marker.exec(upto))) boundary = match.index + match[0].length;
    var segment = upto.slice(boundary);
    if (/!=|<=|>=|=|<|>/.test(segment)) return null;
    var leading = /^\s*/.exec(segment);
    var skipped = leading ? leading[0].length : 0;
    return { start: boundary + skipped, prefix: segment.slice(skipped) };
  }

  var COMPARATORS = ["=", "!=", "<", "<=", ">", ">="];

  function caretInQuery(query, caret) {
    var text = String(query || "");
    var pos = caret == null ? text.length : caret;
    if (pos < 0) pos = 0;
    if (pos > text.length) pos = text.length;
    return { text: text, pos: pos };
  }

  function clauseSegment(text, pos) {
    var upto = text.slice(0, pos);
    var boundary = 0;
    var marker = /\b(?:AND|OR)\b/gi;
    var match;
    while ((match = marker.exec(upto))) boundary = match.index + match[0].length;
    return { boundary: boundary, segment: upto.slice(boundary) };
  }

  function comparatorToken(query, caret) {
    var placed = caretInQuery(query, caret);
    var clause = clauseSegment(placed.text, placed.pos);
    var match = /^(\s*)([^\s!=<>]+)(\s+)([^\s]*)$/.exec(clause.segment);
    if (!match) return null;
    var prefix = match[4];
    for (var i = 0; i < COMPARATORS.length; i++) {
      if (COMPARATORS[i].indexOf(prefix) === 0) {
        return {
          start: clause.boundary + match[1].length + match[2].length + match[3].length,
          prefix: prefix
        };
      }
    }
    return null;
  }

  function propertySuggestions(names, query, caret) {
    var comparator = comparatorToken(query, caret);
    if (comparator) {
      var operators = [];
      for (var c = 0; c < COMPARATORS.length; c++) {
        if (COMPARATORS[c].indexOf(comparator.prefix) === 0) operators.push(COMPARATORS[c]);
      }
      return operators;
    }
    var token = propertyNameToken(query, caret);
    if (!token || !token.prefix) return [];
    var prefix = token.prefix.toLowerCase();
    var seen = {};
    var matches = [];
    var list = names || [];
    for (var i = 0; i < list.length; i++) {
      var name = String(list[i] || "");
      if (!name || seen[name]) continue;
      if (name.toLowerCase().indexOf(prefix) !== 0) continue;
      seen[name] = true;
      matches.push(name);
    }
    matches.sort();
    return matches;
  }

  function acceptPropertySuggestion(query, caret, name) {
    var placed = caretInQuery(query, caret);
    var comparator = comparatorToken(placed.text, placed.pos);
    if (comparator) {
      var op = String(name);
      var withOperator = placed.text.slice(0, comparator.start) + op + " " + placed.text.slice(placed.pos);
      return { text: withOperator, caret: comparator.start + op.length + 1 };
    }
    var token = propertyNameToken(placed.text, placed.pos);
    if (!token) return { text: placed.text, caret: placed.pos };
    var inserted = String(name) + " ";
    var next = placed.text.slice(0, token.start) + inserted + placed.text.slice(placed.pos);
    return { text: next, caret: token.start + inserted.length };
  }

  function classnamesOnRun(run) {
    var seen = {};
    var names = [];
    var tests = (run && run.tests) || [];
    for (var i = 0; i < tests.length; i++) {
      var name = tests[i].classname || "";
      if (!name) continue;
      var key = name.replace(/^\s+|\s+$/g, "").toLowerCase();
      if (seen[key]) continue;
      seen[key] = true;
      names.push(name);
    }
    return names;
  }

  function visibleCardProperties(properties, settings, reveal) {
    var shown = [];
    var list = properties || [];
    for (var i = 0; i < list.length; i++) {
      if (reveal || propertyShown(settings, list[i].name)) shown.push(list[i]);
    }
    return shown;
  }

  function propertyShown(settings, name) {
    var props = settings && settings.properties;
    return !!(props && props[name] === "shown");
  }

  function propertyNameBold(settings, name) {
    return propertyShown(settings, name);
  }

  function propertyToggleLabel(settings, name) {
    return propertyShown(settings, name) ? "Hide" : "Show";
  }

  function propertyToggleNext(settings, name) {
    return propertyShown(settings, name) ? "hidden" : "shown";
  }

  function propertyNames(runs, kind, value) {
    var report = collectPropertyChanges(runs, kind, value);
    var names = [];
    var seen = {};
    var rows = report.rows || [];
    for (var i = 0; i < rows.length; i++) {
      var name = rows[i].name;
      if (!name || seen[name]) continue;
      seen[name] = true;
      names.push(name);
    }
    return names;
  }

  function propertyDisplayText(value) {
    return String(value == null ? "" : value)
      .replace(/&#10;/g, "\n")
      .replace(/&#10(?![0-9])/g, "\n");
  }

  function propertyDisplayCrop(value) {
    var full = propertyDisplayText(value);
    if (full.length <= 64) return { full: full, shown: full, cropped: false };
    return { full: full, shown: full.slice(0, 61) + "...", cropped: true };
  }

  function histogramMetricsText(values) {
    var stats = histogramStats(values);
    if (!stats.count) return "";
    return "count " + stats.count +
      "   min " + formatNumber(stats.min) +
      "   max " + formatNumber(stats.max) +
      "   stdev " + formatNumber(stats.stdev) +
      "   average " + formatNumber(stats.average);
  }

  function quickQueryStep(session, click) {
    var next = {
      property: (session && session.property) || "",
      pending: session && session.pending !== undefined ? session.pending : null,
      side: (session && session.side) || "",
      query: ""
    };
    if (!click) return next;
    if (click.kind === "left") {
      if (next.pending !== null) {
        next.query = next.property + " <= " + formatNumber(next.pending);
        next.pending = null;
        next.side = "";
      } else next.side = "left";
      return next;
    }
    if (click.kind === "right") {
      if (next.pending !== null) {
        next.query = next.property + " >= " + formatNumber(next.pending);
        next.pending = null;
        next.side = "";
      } else next.side = "right";
      return next;
    }
    if (click.kind !== "bar") return next;
    if (click.property) next.property = click.property;
    if (next.side === "left") {
      next.query = next.property + " <= " + formatNumber(click.value);
      next.pending = null;
      next.side = "";
      return next;
    }
    if (next.side === "right") {
      next.query = next.property + " >= " + formatNumber(click.value);
      next.pending = null;
      next.side = "";
      return next;
    }
    if (next.pending === null) {
      next.pending = click.value;
      return next;
    }
    var low = Math.min(next.pending, click.value);
    var high = Math.max(next.pending, click.value);
    next.query = next.property + " >= " + formatNumber(low) + " AND " + next.property + " <= " + formatNumber(high);
    next.pending = null;
    next.side = "";
    return next;
  }

  function runRowSelected(rowIndex, openedIndex) {
    return String(rowIndex) === String(openedIndex);
  }

  function histogramCardToggle(expanded, insideGraph, quickQueryOn) {
    if (insideGraph || quickQueryOn) return !!expanded;
    return !expanded;
  }

  function quickQueryHoverValue(pointerX, padLeft, plotWidth, lo, hi, barValue) {
    if (pointerX < padLeft) return lo;
    if (pointerX > padLeft + plotWidth) return hi;
    return barValue;
  }

  function quickRangeMarks(session, hoverValue) {
    var marks = { lines: [], low: null, high: null, lowOpen: false, highOpen: false };
    if (!session) return marks;
    var hover = hoverValue === undefined ? null : hoverValue;
    if (session.side === "left") {
      marks.lowOpen = true;
      marks.lines.push("left");
      if (hover !== null) {
        marks.high = hover;
        marks.lines.push(hover);
      }
      return marks;
    }
    if (session.side === "right") {
      marks.highOpen = true;
      if (hover !== null) {
        marks.low = hover;
        marks.lines.push(hover);
      }
      marks.lines.push("right");
      return marks;
    }
    if (session.pending !== null && session.pending !== undefined) {
      marks.lines.push(session.pending);
      if (hover !== null) {
        marks.lines.push(hover);
        marks.low = Math.min(session.pending, hover);
        marks.high = Math.max(session.pending, hover);
      } else {
        marks.low = session.pending;
        marks.high = session.pending;
      }
      return marks;
    }
    if (hover !== null) marks.lines.push(hover);
    return marks;
  }

  function histogramTabView(selected) {
    var tab = selected === "run" ? "run" : "across";
    return {
      selected: tab,
      acrossSelected: tab === "across",
      runSelected: tab === "run"
    };
  }

  function propertyValueClick(expanded, crop) {
    if (!crop || !crop.cropped) return { text: crop ? crop.full : "", expanded: false };
    if (expanded) return { text: crop.shown, expanded: false };
    return { text: crop.full, expanded: true };
  }

  function normalizeNames(payload) {
    var names = [];
    var seen = {};
    if (!payload || typeof payload.length !== "number") return names;
    for (var i = 0; i < payload.length; i++) {
      if (typeof payload[i] !== "string") continue;
      var name = payload[i].replace(/^\s+|\s+$/g, "");
      if (!name || seen[name]) continue;
      seen[name] = true;
      names.push(name);
    }
    return names;
  }

  function normalizeView(payload) {
    var properties = {};
    var source = payload && payload.properties;
    if (source && typeof source === "object") {
      for (var key in source) {
        if (!Object.prototype.hasOwnProperty.call(source, key)) continue;
        if (source[key] === "shown" || source[key] === "hidden") properties[key] = source[key];
      }
    }
    var histograms = [];
    var raw = payload && payload.customHistograms;
    if (raw && raw.length) {
      for (var h = 0; h < raw.length; h++) histograms.push(normalizeNames(raw[h]));
    }
    if (!histograms.length) histograms = [normalizeNames(payload && payload.histogramProperties)];
    return {
      properties: properties,
      favourites: normalizeNames(payload && payload.favourites),
      histogramProperties: histograms[0].slice(),
      customHistograms: histograms
    };
  }

  function runIsFavourite(runId) {
    var favourites = (view && view.favourites) || [];
    var wanted = String(runId || "");
    if (!wanted) return false;
    for (var i = 0; i < favourites.length; i++) if (favourites[i] === wanted) return true;
    return false;
  }

  function toggleFavourite(runId) {
    var wanted = String(runId || "");
    if (!wanted) return;
    var next = [];
    var favourites = (view && view.favourites) || [];
    var found = false;
    for (var i = 0; i < favourites.length; i++) {
      if (favourites[i] === wanted) found = true;
      else next.push(favourites[i]);
    }
    if (!found) next.push(wanted);
    view.favourites = next;
    saveView();
    paintFavouriteStars();
  }

  root.JUnitViewer = {
    buildModel: buildModel,
    groupFiles: groupFiles,
    parseXml: parseXml,
    svgChart: svgChart,
    histogram: histogram,
    histogramZoomRange: histogramZoomRange,
    nextHistogramZoom: nextHistogramZoom,
    histogramStats: histogramStats,
    barFraction: barFraction,
    histogramPointerValue: histogramPointerValue,
    histogramBarValue: histogramBarValue,
    numericSeries: numericSeries,
    collectTrend: collectTrend,
    collectPropertyChanges: collectPropertyChanges,
    classnamesOnRun: classnamesOnRun,
    propertyShown: propertyShown,
    propertyNameBold: propertyNameBold,
    propertyToggleLabel: propertyToggleLabel,
    propertyToggleNext: propertyToggleNext,
    visibleCardProperties: visibleCardProperties,
    propertyNames: propertyNames,
    testNumber: testNumber,
    parseRunId: parseRunId,
    groupRuns: groupRuns,
    runOutcomeCounts: runOutcomeCounts,
    benchValue: benchValue,
    parseTestSelection: parseTestSelection,
    testVisible: testVisible,
    statusFilterCounts: statusFilterCounts,
    summaryCardFilter: summaryCardFilter,
    testSchedule: testSchedule,
    syslogStamp: syslogStamp,
    syslogCommand: syslogCommand,
    orderSyslogRange: orderSyslogRange,
    parsePropertyQuery: parsePropertyQuery,
    propertySuggestions: propertySuggestions,
    acceptPropertySuggestion: acceptPropertySuggestion,
    propertyDisplayText: propertyDisplayText,
    propertyDisplayCrop: propertyDisplayCrop,
    propertyValueClick: propertyValueClick,
    histogramTabView: histogramTabView,
    histogramMetricsText: histogramMetricsText,
    histogramCardToggle: histogramCardToggle,
    runRowSelected: runRowSelected,
    quickQueryStep: quickQueryStep,
    quickRangeMarks: quickRangeMarks,
    quickQueryHoverValue: quickQueryHoverValue,
    overlayHistogram: overlayHistogram,
    bootOverlay: bootOverlay,
    customIpmiPlot: customIpmiPlot,
    suiteCompareValues: suiteCompareValues,
    runsForCompare: runsForCompare,
    runsForDateCompare: runsForDateCompare,
    histogramHeight: histogramHeight,
    overlayChoices: overlayChoices,
    normalizeView: normalizeView,
    rebuildRunXml: rebuildRunXml
  };

  if (typeof document === "undefined" || !document.getElementById || !document.getElementById("folder")) return;

  var data = { runs: [] };
  var state = { status: "all", testNumbers: "", propertyQuery: "", revealed: {}, logScale: false, compareOn: false, compareMode: "property", compareProperty: "", compareCutoff: "", compareA: [], compareB: [], dynamicProperties: [], customHistograms: [[]], dynamicHistogramIndex: 0, histogramTab: "across", expandedHistograms: {}, quickQueryKey: "", quickQuery: { property: "", pending: null, side: "" }, quickMarks: {}, zoomedHistograms: {}, syslogStart: null, syslogEnd: null, syslogPending: null, folderLookup: "", pendingRunFolder: "" };
  var view = { properties: {}, favourites: [], histogramProperties: [], customHistograms: [[]] };
  var VIEW_URL = "http://127.0.0.1:8766/view";
  var BUILD_URL = "http://127.0.0.1:8766/build";

  function byId(id) { return document.getElementById(id); }
  function on(node, eventName, fn) { if (node) node.addEventListener(eventName, fn); }

  function toolSvg(body) {
    return '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + body + "</svg>";
  }

  var TOOL_ICONS = {
    moon: toolSvg('<path d="M15 4.5A7.5 7.5 0 1 0 19.5 15 6 6 0 0 1 15 4.5z"/>'),
    sun: toolSvg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
    folder: toolSvg('<path d="M3 7.5h6l2 2H21v9.5H3z"/>'),
    xml: toolSvg('<path d="M7 3.5h7l4 4V20.5H7z"/><path d="M14 3.5V8h4"/><path d="M9.5 12.5l-2 2 2 2M15.5 12.5l2 2-2 2"/>'),
    eyeLines: toolSvg('<path d="M2.5 11s3.5-5 9.5-5 9.5 5 9.5 5-3.5 5-9.5 5-9.5-5-9.5-5z"/><circle cx="12" cy="11" r="2.2"/><path d="M4 19h16M6 21.5h12"/>'),
    query: toolSvg('<path d="M7 4v16M17 4v16" stroke-dasharray="2 2"/><path d="M9 12h6"/>'),
    queryOn: toolSvg('<path d="M7 4v16M17 4v16" stroke-dasharray="2 2"/><path d="M9 12h6" stroke="#f5d76e" stroke-width="3"/>'),
    plus: toolSvg('<path d="M12 5v14M5 12h14"/>'),
    times: toolSvg('<path d="M7 7l10 10M17 7L7 17"/>'),
    eye: toolSvg('<path d="M2.5 12s3.5-5 9.5-5 9.5 5 9.5 5-3.5 5-9.5 5-9.5-5-9.5-5z"/><circle cx="12" cy="12" r="2.2"/>'),
    eyeOff: toolSvg('<path d="M3 3l18 18"/><path d="M9.5 6.2A10 10 0 0 1 12 6c6 0 9.5 6 9.5 6a16 16 0 0 1-3.2 3.6"/><path d="M6.2 8.2A16 16 0 0 0 2.5 12S6 18 12 18a10 10 0 0 0 3.2-.5"/>'),
    lines: toolSvg('<path d="M5 7h14M5 12h14M5 17h14"/>'),
    syslog: toolSvg('<path d="M8 7h11v12H8z"/><path d="M5 4h11v3"/><path d="M11 11h5M11 14h5"/>')
  };

  function setToolIcon(node, label, icon) {
    if (!node) return;
    node.classList.add("tool-icon");
    node.setAttribute("title", label);
    node.setAttribute("aria-label", label);
    node.innerHTML = icon;
  }

  function paintStaticToolIcons() {
    var light = document.body.className === "light";
    setToolIcon(byId("theme"), light ? "Dark theme" : "Light theme", light ? TOOL_ICONS.sun : TOOL_ICONS.moon);
    setToolIcon(document.querySelector('label[for="folder"]'), "Choose evidence folder", TOOL_ICONS.folder);
    setToolIcon(byId("property-visibility"), "Properties visibility", TOOL_ICONS.eyeLines);
    setToolIcon(byId("show-all-tests"), "All tests", TOOL_ICONS.lines);
  }

  on(byId("theme"), "click", function () {
    var theme = byId("theme");
    if (document.body.className === "light") {
      document.body.className = "";
    } else {
      document.body.className = "light";
    }
    paintStaticToolIcons();
  });

  function selectStatusFilter(status) {
    state.status = status || "all";
    var all = document.querySelectorAll("[data-filter]");
    for (var j = 0; j < all.length; j++) {
      if (all[j].getAttribute("data-filter") === state.status) all[j].classList.add("is-active");
      else all[j].classList.remove("is-active");
    }
    applyFilter();
  }

  function jumpToTestsFilter(status) {
    selectStatusFilter(status);
    var heading = byId("tests-heading");
    if (heading && heading.scrollIntoView) heading.scrollIntoView();
  }

  var filterButtons = document.querySelectorAll("[data-filter]");
  for (var b = 0; b < filterButtons.length; b++) {
    on(filterButtons[b], "click", function () {
      selectStatusFilter(this.getAttribute("data-filter"));
    });
  }

  on(byId("test-numbers"), "input", function () {
    state.testNumbers = byId("test-numbers").value;
    applyFilter();
  });
  on(byId("show-all-tests"), "click", function () {
    var input = byId("test-numbers");
    if (input) input.value = "";
    state.testNumbers = "";
    applyFilter();
  });
  on(byId("property-query"), "input", function () {
    state.propertyQuery = byId("property-query").value;
    refreshPropertySuggestions();
    applyFilter();
  });
  on(byId("property-query"), "keyup", refreshPropertySuggestions);
  on(byId("property-query"), "click", refreshPropertySuggestions);
  on(byId("property-query"), "keydown", function (event) {
    var box = byId("property-suggest");
    var open = box && !box.hidden && box.querySelector("button");
    if (!open || (event.key !== "Tab" && event.key !== "Enter")) return;
    var buttons = box.querySelectorAll("button");
    var chosen = buttons[0];
    if (!chosen) return;
    event.preventDefault();
    takePropertySuggestion(chosen.textContent);
  });
  on(byId("property-query"), "blur", function () {
    setTimeout(function () {
      var box = byId("property-suggest");
      if (box) box.hidden = true;
    }, 200);
  });

  function runIndex() {
    var value = byId("run").value;
    if (value === "") return -1;
    return parseInt(value, 10);
  }

  function typeSelection() {
    var select = byId("type");
    if (!select || select.selectedIndex < 0) return null;
    var opt = select.options[select.selectedIndex];
    if (!opt) return null;
    var kind = opt.getAttribute("data-kind");
    var name = opt.getAttribute("data-name");
    if (kind && name) return { kind: kind, value: name };
    var value = opt.value || "";
    var splitAt = value.indexOf("\u001f");
    if (splitAt < 0) return null;
    return { kind: value.slice(0, splitAt), value: value.slice(splitAt + 1) };
  }

  function fillRuns() {
    var input = byId("run");
    var previous = input ? input.value : "";
    var runs = data.runs || [];
    var groups = groupRuns(runs);
    var chosen = "";
    var chosenText = "Select a run";
    var found = false;
    for (var g = 0; g < groups.length && !found; g++) {
      for (var r = 0; r < groups[g].rows.length; r++) {
        if (String(groups[g].rows[r].index) === previous) {
          chosen = previous;
          chosenText = groups[g].rows[r].text;
          found = true;
          break;
        }
      }
    }
    if (!found && groups.length && groups[0].rows.length) {
      chosen = String(groups[0].rows[0].index);
      chosenText = groups[0].rows[0].text;
    }
    if (input) input.value = chosen;
    paintRunTrigger(chosenText, chosen);
    var list = byId("run-list");
    if (!list) return;
    list.innerHTML = "";
    for (var i = 0; i < groups.length; i++) {
      if (groups[i].date) {
        var divider = document.createElement("div");
        divider.className = "run-divider";
        divider.textContent = groups[i].date;
        list.appendChild(divider);
      }
      for (var rowIndex = 0; rowIndex < groups[i].rows.length; rowIndex++) {
        var row = groups[i].rows[rowIndex];
        var line = document.createElement("div");
        line.className = "run-choice";
        var button = document.createElement("button");
        button.type = "button";
        button.className = "run-row";
        button.setAttribute("data-run-index", String(row.index));
        button.setAttribute("data-run-id", row.id || "");
        button.setAttribute("data-run-label", row.text);
        button.textContent = row.text;
        var passed = document.createElement("span");
        passed.className = "run-passed";
        passed.textContent = " " + row.passed;
        button.appendChild(passed);
        if (row.other > 0) {
          var other = document.createElement("span");
          other.className = "run-other";
          other.textContent = " " + row.other;
          button.appendChild(other);
        }
        if (runRowSelected(row.index, chosen)) button.className = "run-row is-selected";
        button.addEventListener("click", function () {
          var index = this.getAttribute("data-run-index");
          if (input) input.value = index;
          paintRunTrigger(this.getAttribute("data-run-label"), index);
          markSelectedRun();
          closeRunPopup();
          fillTypes();
          render();
        });
        var star = document.createElement("button");
        star.type = "button";
        star.className = "run-star";
        star.setAttribute("data-run-id", row.id || "");
        star.addEventListener("click", function (event) {
          event.stopPropagation();
          toggleFavourite(this.getAttribute("data-run-id"));
        });
        line.appendChild(button);
        var xml = document.createElement("button");
        xml.type = "button";
        xml.className = "run-xml";
        xml.setAttribute("data-run-id", row.id || "");
        setToolIcon(xml, "Open run XML", TOOL_ICONS.xml);
        xml.addEventListener("click", function (event) {
          event.stopPropagation();
          openRunXml(this.getAttribute("data-run-id"));
        });
        var folder = document.createElement("button");
        folder.type = "button";
        folder.className = "run-folder";
        folder.setAttribute("data-run-id", row.id || "");
        setToolIcon(folder, "Open run folder", TOOL_ICONS.folder);
        folder.addEventListener("click", function (event) {
          event.stopPropagation();
          openRunFolder(this.getAttribute("data-run-id"));
        });
        line.appendChild(xml);
        line.appendChild(folder);
        line.appendChild(star);
        list.appendChild(line);
      }
    }
    paintFavouriteStars();
  }

  function paintRunTrigger(text, index) {
    var trigger = byId("run-trigger");
    if (!trigger) return;
    trigger.textContent = "";
    var label = document.createElement("span");
    label.className = "run-trigger-label";
    label.textContent = text || "Select a run";
    trigger.appendChild(label);
    var run = index === "" || index == null ? null : data.runs && data.runs[Number(index)];
    if (run && runIsFavourite(run.label)) {
      var star = document.createElement("span");
      star.className = "run-favourite";
      star.textContent = "★";
      star.setAttribute("aria-hidden", "true");
      trigger.appendChild(star);
    }
  }

  function paintFavouriteStars() {
    var stars = document.querySelectorAll("#run-list .run-star");
    for (var i = 0; i < stars.length; i++) {
      var on = runIsFavourite(stars[i].getAttribute("data-run-id"));
      stars[i].className = on ? "run-star is-favourite" : "run-star";
      stars[i].textContent = on ? "★" : "☆";
      stars[i].setAttribute("aria-pressed", on ? "true" : "false");
      stars[i].setAttribute("aria-label", on ? "Remove favourite" : "Add favourite");
      stars[i].setAttribute("title", on ? "Remove favourite" : "Add favourite");
    }
    var input = byId("run");
    var index = input ? input.value : "";
    var label = byId("run-trigger") && byId("run-trigger").querySelector(".run-trigger-label");
    paintRunTrigger(label ? label.textContent : "Select a run", index);
  }

  function markSelectedRun() {
    var opened = byId("run") ? byId("run").value : "";
    var rows = document.querySelectorAll("#run-list .run-row");
    for (var i = 0; i < rows.length; i++) {
      if (runRowSelected(rows[i].getAttribute("data-run-index"), opened)) rows[i].className = "run-row is-selected";
      else rows[i].className = "run-row";
    }
  }

  function openRunPopup() {
    var popup = byId("run-popup");
    var trigger = byId("run-trigger");
    if (!popup) return;
    markSelectedRun();
    popup.hidden = false;
    if (trigger) trigger.setAttribute("aria-expanded", "true");
  }

  function closeRunPopup() {
    var popup = byId("run-popup");
    var trigger = byId("run-trigger");
    if (!popup) return;
    popup.hidden = true;
    if (trigger) trigger.setAttribute("aria-expanded", "false");
  }

  function openPropertyPopup() {
    var popup = byId("property-popup");
    var trigger = byId("property-visibility");
    if (!popup) return;
    popup.hidden = false;
    if (trigger) trigger.setAttribute("aria-expanded", "true");
  }

  function closePropertyPopup() {
    var popup = byId("property-popup");
    var trigger = byId("property-visibility");
    if (!popup) return;
    popup.hidden = true;
    if (trigger) trigger.setAttribute("aria-expanded", "false");
  }

  function addOption(seen, options, kind, value, label) {
    var key = kind + "\u001f" + value;
    if (seen[key]) return;
    seen[key] = true;
    options.push({ kind: kind, value: value, key: key, label: label });
  }

  function isHidden(name) {
    return !propertyShown(view, name);
  }

  function setVisibility(name, visibility) {
    view.properties[name] = visibility;
    saveView();
    render();
  }

  function saveView() {
    var payload = normalizeView(view);
    var xhr = new XMLHttpRequest();
    xhr.open("POST", VIEW_URL);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.onload = function () {
      var note = byId("view-note");
      if (!note) return;
      note.textContent = "";
    };
    xhr.onerror = function () {
      var note = byId("view-note");
      if (note) note.textContent = "";
    };
    xhr.send(JSON.stringify(payload));
  }

  function loadView(done) {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", VIEW_URL);
    xhr.onload = function () {
      if (xhr.status === 200) {
        try {
          view = normalizeView(JSON.parse(xhr.responseText));
          state.customHistograms = view.customHistograms.map(function (item) { return item.slice(); });
          state.dynamicProperties = view.histogramProperties.slice();
        } catch (err) {
          view = { properties: {}, favourites: [], histogramProperties: [], customHistograms: [[]] };
        }
      }
      done();
    };
    xhr.onerror = function () { done(); };
    xhr.send();
  }

  function refreshInstallBuild() {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", BUILD_URL);
    xhr.onload = function () {
      if (xhr.status !== 200) return;
      try {
        var payload = JSON.parse(xhr.responseText);
      } catch (err) {
        return;
      }
      if (!payload || !payload.label) return;
      var el = byId("build-number");
      if (el) el.textContent = "Build " + payload.label;
    };
    xhr.send();
  }

  function fillTypes() {
    var select = byId("type");
    var previous = select.value;
    select.innerHTML = "";
    var seen = {};
    var options = [];
    var runs = data.runs || [];
    var index = runIndex();
    var tests = index >= 0 && runs[index] ? runs[index].tests || [] : [];
    for (var j = 0; j < tests.length; j++) {
      if (tests[j].classname) addOption(seen, options, "classname", tests[j].classname, tests[j].classname);
    }
    for (var k = 0; k < options.length; k++) {
      var opt = document.createElement("option");
      opt.value = options[k].key;
      opt.setAttribute("data-kind", options[k].kind);
      opt.setAttribute("data-name", options[k].value);
      opt.textContent = options[k].label;
      select.appendChild(opt);
    }
    var kept = false;
    for (var n = 0; n < options.length; n++) if (options[n].key === previous) kept = true;
    if (kept) select.value = previous;
    else if (options.length) select.selectedIndex = 0;
  }

  function sameToken(left, right) {
    return String(left || "").replace(/^\s+|\s+$/g, "").toLowerCase() === String(right || "").replace(/^\s+|\s+$/g, "").toLowerCase();
  }

  function matches(test, sel) {
    if (!sel || !sel.kind) return false;
    if (sel.kind === "classname") return sameToken(test.classname, sel.value);
    if (sel.kind === "measurement") return sameToken(test.measurement_name, sel.value);
    if (sel.kind === "test") return sameToken(test.name, sel.value);
    return false;
  }

  function collectTrend(runs, kind, value) {
    var sel = { kind: kind, value: value };
    var points = [];
    var list = runs || [];
    for (var i = 0; i < list.length; i++) {
      var tests = list[i].tests || [];
      var matched = [];
      for (var j = 0; j < tests.length; j++) {
        if (matches(tests[j], sel) && typeof tests[j].measured === "number") matched.push(tests[j]);
      }
      for (var k = 0; k < matched.length; k++) {
        var label = list[i].label || "";
        if (matched.length > 1) label = label + " " + (matched[k].name || "");
        var point = pointFrom(matched[k], label);
        point.run = list[i].label || "";
        points.push(point);
      }
    }
    return points;
  }

  function pushUnique(list, value) {
    if (list.indexOf(value) < 0) list.push(value);
  }

  function propertyCell(entry, spec) {
    var values = [];
    if (spec.scope === "suite") {
      var suiteProps = entry.run.suiteProperties || [];
      for (var i = 0; i < suiteProps.length; i++) {
        if (suiteProps[i].name === spec.name) pushUnique(values, suiteProps[i].value);
      }
      return values.join(" | ");
    }
    for (var t = 0; t < entry.tests.length; t++) {
      var found = [];
      var props = entry.tests[t].properties || [];
      for (var p = 0; p < props.length; p++) {
        if (props[p].name === spec.name) pushUnique(found, props[p].value);
      }
      if (!found.length) continue;
      var text = found.join(" | ");
      if (entry.tests.length > 1) text = (entry.tests[t].name || "test") + ": " + text;
      pushUnique(values, text);
    }
    return values.join(" | ");
  }

  function collectPropertyChanges(runs, kind, value) {
    var sel = { kind: kind, value: value };
    var included = [];
    var list = runs || [];
    for (var i = 0; i < list.length; i++) {
      var matched = [];
      var tests = list[i].tests || [];
      for (var j = 0; j < tests.length; j++) {
        if (matches(tests[j], sel)) matched.push(tests[j]);
      }
      if (matched.length) included.push({ run: list[i], tests: matched });
    }
    var names = [];
    var seen = {};
    function addName(name, scope) {
      if (!name) return;
      var key = scope + "\u0000" + name;
      if (seen[key]) return;
      seen[key] = true;
      names.push({ name: name, scope: scope });
    }
    for (var a = 0; a < included.length; a++) {
      var suiteProps = included[a].run.suiteProperties || [];
      for (var s = 0; s < suiteProps.length; s++) addName(suiteProps[s].name, "suite");
      for (var t = 0; t < included[a].tests.length; t++) {
        var props = included[a].tests[t].properties || [];
        for (var p = 0; p < props.length; p++) addName(props[p].name, "testcase");
      }
    }
    var rows = [];
    for (var n = 0; n < names.length; n++) {
      var cells = [];
      var distinct = {};
      var distinctCount = 0;
      var missing = false;
      for (var r = 0; r < included.length; r++) {
        var cell = propertyCell(included[r], names[n]);
        cells.push(cell);
        if (!cell) missing = true;
        else if (!distinct[cell]) {
          distinct[cell] = true;
          distinctCount += 1;
        }
      }
      rows.push({
        name: names[n].name,
        scope: names[n].scope,
        values: cells,
        changed: distinctCount > 1 || (distinctCount === 1 && missing)
      });
    }
    var labels = [];
    for (var lab = 0; lab < included.length; lab++) labels.push(included[lab].run.label || "");
    return { runs: labels, rows: rows };
  }

  function numOrNull(value) { return typeof value === "number" ? value : null; }

  function pointFrom(test, label) {
    return {
      label: label,
      measured: numOrNull(test.measured),
      target: numOrNull(test.target),
      minimum: numOrNull(test.minimum),
      maximum: numOrNull(test.maximum)
    };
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

  function renderStats(points) {
    var box = byId("stats");
    box.innerHTML = "";
    var values = [];
    var outCount = 0;
    for (var i = 0; i < points.length; i++) {
      if (points[i].measured === null) continue;
      values.push(points[i].measured);
      if (isOutside(points[i])) outCount += 1;
    }
    if (!values.length) {
      box.textContent = "No measured values for this test type in any run.";
      return;
    }
    var sum = 0;
    var lo = values[0];
    var hi = values[0];
    for (var j = 0; j < values.length; j++) {
      sum += values[j];
      if (values[j] < lo) lo = values[j];
      if (values[j] > hi) hi = values[j];
    }
    var mean = sum / values.length;
    var variance = 0;
    for (var k = 0; k < values.length; k++) {
      var delta = values[k] - mean;
      variance += delta * delta;
    }
    var stdev = values.length > 1 ? Math.sqrt(variance / (values.length - 1)) : null;
    box.appendChild(statChip("Points", String(values.length)));
    box.appendChild(statChip("Mean", formatNumber(mean)));
    box.appendChild(statChip("Stdev", stdev === null ? "n/a" : formatNumber(stdev)));
    box.appendChild(statChip("Min", formatNumber(lo)));
    box.appendChild(statChip("Max", formatNumber(hi)));
    box.appendChild(statChip("Outside limits", String(outCount)));
  }

  function renderSummary(run) {
    var host = byId("summary");
    host.innerHTML = "";
    var summary = run.summary || {};
    var items = [["Passed", summary.passed], ["Failed", summary.failed], ["Errors", summary.errors], ["Skipped", summary.skipped], ["Total", summary.total], ["Duration", summary.duration]];
    for (var i = 0; i < items.length; i++) {
      var filter = summaryCardFilter(items[i][0]);
      if (!filter) {
        host.appendChild(statChip(items[i][0], String(items[i][1])));
        continue;
      }
      var card = document.createElement("button");
      card.type = "button";
      card.className = "stat";
      card.setAttribute("data-summary-filter", filter);
      var span = document.createElement("span");
      span.textContent = items[i][0];
      var strong = document.createElement("strong");
      strong.textContent = String(items[i][1]);
      card.appendChild(span);
      card.appendChild(strong);
      card.addEventListener("click", function () {
        jumpToTestsFilter(this.getAttribute("data-summary-filter"));
      });
      host.appendChild(card);
    }
    if (run.errors && run.errors.length) {
      var note = document.createElement("p");
      note.className = "banner";
      note.textContent = run.errors.join(" ");
      host.appendChild(note);
    }
  }

  function renderSuiteProperties(run) {
    var host = byId("suite-properties");
    if (!host) return;
    host.innerHTML = "";
    var props = (run && run.suiteProperties) || [];
    if (!props.length) return;
    var title = document.createElement("h2");
    title.textContent = "Suite properties";
    host.appendChild(title);
    var table = document.createElement("table");
    table.className = "props";
    var head = document.createElement("tr");
    appendCell(head, "th", "Property");
    appendCell(head, "th", "Value");
    table.appendChild(head);
    for (var i = 0; i < props.length; i++) {
      var row = document.createElement("tr");
      appendCell(row, "td", props[i].name);
      appendPropertyValue(row, props[i].value);
      table.appendChild(row);
    }
    host.appendChild(table);
  }

  function addBlock(parent, title, text) {
    if (!text) return;
    var heading = document.createElement("p");
    var strong = document.createElement("b");
    strong.textContent = title;
    heading.appendChild(strong);
    var pre = document.createElement("pre");
    pre.textContent = text;
    parent.appendChild(heading);
    parent.appendChild(pre);
  }

  function cardKey(test, index) {
    return String(index) + "\u0000" + (test.classname || "") + "\u0000" + (test.name || "");
  }

  function testArticle(test, index) {
    var article = document.createElement("article");
    article.className = "test";
    article.setAttribute("data-status", test.status || "");
    article.setAttribute("data-name", test.name || "");
    article.setAttribute("data-index", String(index));
    var reveal = !!state.revealed[cardKey(test, index)];
    var head = document.createElement("div");
    head.className = "card-head";
    var heading = document.createElement("h3");
    heading.textContent = test.name || "(unnamed)";
    var copy = document.createElement("button");
    copy.type = "button";
    copy.className = "copy-syslog";
    setToolIcon(copy, "Copy syslog command", TOOL_ICONS.syslog);
    copy.addEventListener("click", function (event) {
      event.stopPropagation();
      pickSyslogTime(index);
    });
    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "show-card-properties";
    setToolIcon(toggle, reveal ? "Hide properties" : "Show properties", reveal ? TOOL_ICONS.eyeOff : TOOL_ICONS.eye);
    toggle.addEventListener("click", function () {
      var key = cardKey(test, index);
      state.revealed[key] = !state.revealed[key];
      if (!state.revealed[key]) delete state.revealed[key];
      renderTests(state.currentRun);
    });
    head.appendChild(heading);
    head.appendChild(copy);
    head.appendChild(toggle);
    article.appendChild(head);
    var schedule = state.testSchedule || [];
    if (schedule[index]) {
      var times = document.createElement("p");
      times.className = "test-times";
      times.appendChild(document.createTextNode("Start "));
      var startStamp = document.createElement("span");
      startStamp.className = "test-start";
      startStamp.textContent = schedule[index].start;
      times.appendChild(startStamp);
      times.appendChild(document.createTextNode(" · End "));
      var endStamp = document.createElement("span");
      endStamp.className = "test-end";
      endStamp.textContent = schedule[index].end;
      times.appendChild(endStamp);
      article.appendChild(times);
    }
    var meta = document.createElement("p");
    meta.className = "meta";
    var status = test.status || "";
    var bits = [status.charAt(0).toUpperCase() + status.slice(1), test.classname || "no classname", formatDuration(test.time || 0)];
    if (test.file) bits.push(test.line ? test.file + ":" + test.line : test.file);
    meta.textContent = bits.join(" · ");
    article.appendChild(meta);
    article.appendChild(propertyTable(test.properties || [], "JUnit properties", reveal));
    if (test.measured !== null || test.target !== null || test.minimum !== null || test.maximum !== null) {
      var row = document.createElement("p");
      row.className = "measure";
      var parts = [];
      if (test.measurement_name) parts.push("Measurement " + test.measurement_name);
      if (typeof test.measured === "number") parts.push("Measured " + formatNumber(test.measured));
      if (typeof test.target === "number") parts.push("Target " + formatNumber(test.target));
      if (typeof test.minimum === "number") parts.push("Min " + formatNumber(test.minimum));
      if (typeof test.maximum === "number") parts.push("Max " + formatNumber(test.maximum));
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
    return article;
  }

  function propertyTable(properties, caption, reveal) {
    var wrap = document.createElement("div");
    wrap.className = "card-properties";
    var title = document.createElement("p");
    var strong = document.createElement("b");
    strong.textContent = caption;
    title.appendChild(strong);
    wrap.appendChild(title);
    var visible = visibleCardProperties(properties, view, !!reveal);
    if (!visible.length) {
      var empty = document.createElement("p");
      empty.className = "sub";
      empty.textContent = properties.length ? "Properties are hidden for this card." : "No JUnit properties.";
      wrap.appendChild(empty);
      return wrap;
    }
    var table = document.createElement("table");
    table.className = "props";
    var head = document.createElement("tr");
    appendCell(head, "th", "Property");
    appendCell(head, "th", "Value");
    appendCell(head, "th", "");
    table.appendChild(head);
    for (var rowIndex = 0; rowIndex < visible.length; rowIndex++) {
      var row = document.createElement("tr");
      var propertyName = visible[rowIndex].name;
      appendCell(row, "td", propertyName);
      appendPropertyValue(row, visible[rowIndex].value);
      row.appendChild(visibilityButton(propertyName, propertyToggleNext(view, propertyName), propertyToggleLabel(view, propertyName)));
      table.appendChild(row);
    }
    wrap.appendChild(table);
    return wrap;
  }

  function appendCell(row, tag, text) {
    var cell = document.createElement(tag);
    cell.textContent = text;
    row.appendChild(cell);
    return cell;
  }

  function appendPropertyValue(row, value) {
    var cell = document.createElement("td");
    var crop = propertyDisplayCrop(value);
    var expanded = false;
    cell.className = "property-value";
    cell.textContent = crop.shown;
    if (crop.cropped) {
      cell.classList.add("is-cropped");
      cell.addEventListener("click", function () {
        var next = propertyValueClick(expanded, crop);
        expanded = next.expanded;
        cell.textContent = next.text;
      });
    }
    row.appendChild(cell);
    return cell;
  }

  function visibilityButton(name, visibility, label) {
    var cell = document.createElement("td");
    var button = document.createElement("button");
    button.type = "button";
    setToolIcon(button, label, label === "Hide" ? TOOL_ICONS.eyeOff : TOOL_ICONS.eye);
    button.addEventListener("click", function () { setVisibility(name, visibility); });
    cell.appendChild(button);
    return cell;
  }

  function renderPropertyChanges(runs, kind, value) {
    var host = byId("property-changes");
    host.innerHTML = "";
    if (!kind) {
      host.textContent = "Choose a classname to list its properties.";
      return;
    }
    var names = propertyNames(runs, kind, value);
    if (!names.length) {
      host.textContent = "No JUnit properties for this classname.";
      return;
    }
    var list = document.createElement("ul");
    list.className = "property-toggles";
    for (var i = 0; i < names.length; i++) {
      var item = document.createElement("li");
      var label = document.createElement("span");
      label.textContent = names[i];
      if (propertyNameBold(view, names[i])) label.className = "is-shown";
      item.appendChild(label);
      var button = document.createElement("button");
      button.type = "button";
      setToolIcon(button, propertyToggleLabel(view, names[i]), propertyToggleLabel(view, names[i]) === "Hide" ? TOOL_ICONS.eyeOff : TOOL_ICONS.eye);
      (function (name) {
        button.addEventListener("click", function () { setVisibility(name, propertyToggleNext(view, name)); });
      })(names[i]);
      item.appendChild(button);
      list.appendChild(item);
    }
    host.appendChild(list);
  }

  function currentPropertyNames() {
    var seen = {};
    var names = [];
    var tests = (state.currentRun && state.currentRun.tests) || [];
    for (var i = 0; i < tests.length; i++) {
      var props = tests[i].properties || [];
      for (var p = 0; p < props.length; p++) {
        var name = props[p].name || "";
        if (!name || seen[name]) continue;
        seen[name] = true;
        names.push(name);
      }
    }
    return names;
  }

  function refreshPropertySuggestions() {
    var input = byId("property-query");
    var box = byId("property-suggest");
    if (!input || !box) return;
    var names = propertySuggestions(currentPropertyNames(), input.value, input.selectionStart);
    box.innerHTML = "";
    if (!names.length) {
      box.hidden = true;
      return;
    }
    for (var i = 0; i < names.length; i++) {
      var button = document.createElement("button");
      button.type = "button";
      button.textContent = names[i];
      button.addEventListener("mousedown", function (event) { event.preventDefault(); });
      button.addEventListener("click", function () { takePropertySuggestion(this.textContent); });
      box.appendChild(button);
    }
    box.hidden = false;
  }

  function takePropertySuggestion(name) {
    var input = byId("property-query");
    if (!input) return;
    var accepted = acceptPropertySuggestion(input.value, input.selectionStart, name);
    input.value = accepted.text;
    state.propertyQuery = accepted.text;
    input.focus();
    if (input.setSelectionRange) input.setSelectionRange(accepted.caret, accepted.caret);
    refreshPropertySuggestions();
    applyFilter();
  }

  function applyFilter() {
    var articles = document.querySelectorAll("#tests article");
    var numberShown = 0;
    var tests = (state.currentRun && state.currentRun.tests) || [];
    for (var i = 0; i < articles.length; i++) {
      var index = parseInt(articles[i].getAttribute("data-index"), 10);
      var properties = tests[index] ? tests[index].properties : [];
      var name = articles[i].getAttribute("data-name");
      var status = articles[i].getAttribute("data-status");
      if (testVisible(name, status, state.status, state.testNumbers)) numberShown += 1;
      var show = testVisible(
        name,
        status,
        state.status,
        state.testNumbers,
        properties,
        state.propertyQuery
      );
      if (show) articles[i].classList.remove("is-hidden");
      else articles[i].classList.add("is-hidden");
    }
    var note = byId("test-filter-note");
    if (note) {
      if (!String(state.testNumbers || "").replace(/^\s+|\s+$/g, "")) {
        note.textContent = "Showing all tests.";
      } else if (!numberShown) {
        note.textContent = "No tests match " + state.testNumbers + ".";
      } else {
        note.textContent = "Showing tests " + state.testNumbers + ".";
      }
    }
    var queryNote = byId("property-query-note");
    if (queryNote) {
      var parsed = parsePropertyQuery(state.propertyQuery);
      queryNote.textContent = parsed.ok ? "" : "That property query is not valid, so it is not applied.";
    }
    paintStatusCounts();
  }

  function paintStatusCounts() {
    var tests = (state.currentRun && state.currentRun.tests) || [];
    var counts = statusFilterCounts(tests, state.testNumbers, state.propertyQuery);
    var labels = { all: "All", passed: "Passed", failed: "Failed", error: "Errors", skipped: "Skipped" };
    var buttons = document.querySelectorAll("[data-filter]");
    for (var i = 0; i < buttons.length; i++) {
      var key = buttons[i].getAttribute("data-filter");
      if (!labels[key]) continue;
      buttons[i].textContent = labels[key] + " " + counts[key];
    }
  }

  function pickSyslogTime(index) {
    var schedule = state.testSchedule || [];
    if (!schedule[index]) return;
    if (state.syslogPending === null) {
      state.syslogPending = index;
      state.syslogStart = { index: index, stamp: syslogStamp(schedule[index].start) };
      state.syslogEnd = null;
      paintSyslogHighlights();
      return;
    }
    var startRaw = schedule[state.syslogStart.index].start;
    var endRaw = schedule[index].end;
    var ordered = orderSyslogRange(startRaw, endRaw);
    state.syslogStart = { index: state.syslogStart.index, stamp: syslogStamp(startRaw) };
    state.syslogEnd = { index: index, stamp: syslogStamp(endRaw) };
    state.syslogPending = null;
    paintSyslogHighlights();
    copyText(syslogCommand(syslogStamp(ordered.start), syslogStamp(ordered.end)));
  }

  function paintSyslogHighlights() {
    var starts = document.querySelectorAll("#tests .test-start");
    var ends = document.querySelectorAll("#tests .test-end");
    for (var i = 0; i < starts.length; i++) starts[i].classList.remove("is-syslog-pick");
    for (var j = 0; j < ends.length; j++) ends[j].classList.remove("is-syslog-pick");
    if (state.syslogStart) {
      var startCard = document.querySelector('#tests article[data-index="' + state.syslogStart.index + '"] .test-start');
      if (startCard) startCard.classList.add("is-syslog-pick");
    }
    if (state.syslogEnd) {
      var endCard = document.querySelector('#tests article[data-index="' + state.syslogEnd.index + '"] .test-end');
      if (endCard) endCard.classList.add("is-syslog-pick");
    }
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).catch(function () { copyTextFallback(text); });
      return;
    }
    copyTextFallback(text);
  }

  function copyTextFallback(text) {
    var box = document.createElement("textarea");
    box.value = text;
    box.setAttribute("readonly", "readonly");
    box.style.position = "fixed";
    box.style.left = "-9999px";
    document.body.appendChild(box);
    box.select();
    document.execCommand("copy");
    document.body.removeChild(box);
  }

  function renderTests(run) {
    var host = byId("tests");
    host.innerHTML = "";
    var tests = run.tests || [];
    if (!tests.length) {
      host.textContent = "This run has no test cases.";
      return;
    }
    state.currentRun = run;
    state.testSchedule = testSchedule(run.timestamp, tests);
    for (var i = 0; i < tests.length; i++) host.appendChild(testArticle(tests[i], i));
    paintSyslogHighlights();
    applyFilter();
    refreshPropertySuggestions();
  }

  function attachHistogramPointer(svg) {
    var readout = svg.querySelector(".hist-pointer");
    if (!readout) return;
    var lo = parseFloat(svg.getAttribute("data-lo"));
    var bin = parseFloat(svg.getAttribute("data-bin"));
    var binCount = parseInt(svg.getAttribute("data-bin-count"), 10);
    var whole = svg.getAttribute("data-whole") === "1";
    var padLeft = parseFloat(svg.getAttribute("data-pad-left"));
    var plotWidth = parseFloat(svg.getAttribute("data-plot-width"));
    svg.addEventListener("mousemove", function (event) {
      var rect = svg.getBoundingClientRect();
      if (!(rect.width > 0)) return;
      var viewWidth = 800;
      var pointerX = (event.clientX - rect.left) * (viewWidth / rect.width);
      var value = histogramBarValue(pointerX, padLeft, plotWidth, lo, bin, binCount, whole);
      if (state.quickQueryKey && state.quickQueryKey === svg.getAttribute("data-quick-key")) {
        value = quickQueryHoverValue(pointerX, padLeft, plotWidth, lo, parseFloat(svg.getAttribute("data-hi")), value);
      }
      readout.textContent = formatNumber(value);
      readout.setAttribute("x", String(pointerX));
      readout.setAttribute("visibility", "visible");
      previewQuickRange(svg, pointerX, value);
    });
    svg.addEventListener("mouseleave", function () {
      readout.setAttribute("visibility", "hidden");
      previewQuickRange(svg, null, null);
    });
  }

  function customIpmiPlot(series, name) {
    var plotted = [];
    var list = series || [];
    for (var i = 0; i < list.length; i++) {
      if (!list[i] || list[i].source !== name || !list[i].values || !list[i].values.length) continue;
      plotted.push({
        name: list[i].name,
        values: list[i].values,
        color: OVERLAY_COLORS[plotted.length % OVERLAY_COLORS.length]
      });
    }
    return plotted;
  }

  function bootOverlay(series) {
    var overlay = [];
    var list = series || [];
    for (var i = 0; i < list.length; i++) {
      if (!list[i] || !isIpmiSel(list[i].source || "")) continue;
      if (!list[i].values || !list[i].values.length) continue;
      overlay.push({
        name: list[i].name,
        values: list[i].values,
        color: OVERLAY_COLORS[overlay.length % OVERLAY_COLORS.length],
        source: list[i].source
      });
    }
    return overlay;
  }

  function seriesValues(series, name) {
    for (var i = 0; i < (series || []).length; i++) {
      if (series[i].name === name) return series[i].values || [];
    }
    return [];
  }

  function appendHistogramMetrics(block, values, side) {
    var metrics = document.createElement("p");
    metrics.className = "hist-metrics";
    metrics.textContent = (side ? side + "  " : "") + histogramMetricsText(values);
    block.appendChild(metrics);
  }

  function appendHistogramChart(block, values, title, key, side) {
    var chart = document.createElement("div");
    chart.className = "chart";
    chart.innerHTML = histogram(values, title, state.logScale ? "log" : "linear", zoomRangeFor(key, values), histogramHeight(!!side));
    var svg = chart.querySelector("svg");
    if (svg) {
      attachHistogramPointer(svg);
      attachQuickQuery(svg, key, title);
    }
    block.appendChild(chart);
    return chart;
  }

  function combinedSeries(series, seriesB) {
    var out = [];
    var seen = {};
    function take(list) {
      for (var i = 0; i < (list || []).length; i++) {
        var id = (list[i].source || "") + "\n" + list[i].name;
        if (seen[id]) continue;
        seen[id] = true;
        out.push(list[i]);
      }
    }
    take(series);
    take(seriesB);
    return out;
  }

  function drawHistograms(host, series, scope, seriesB) {
    host.innerHTML = "";
    var drawn = 0;
    var bootDrawn = {};
    var compare = !!seriesB;
    var listed = compare ? combinedSeries(series, seriesB) : series;
    for (var i = 0; i < listed.length; i++) {
      if (isHidden(listed[i].source || listed[i].name)) continue;
      var valuesA = compare ? seriesValues(series, listed[i].name) : listed[i].values;
      var valuesB = compare ? seriesValues(seriesB, listed[i].name) : [];
      if (!valuesA.length && !valuesB.length) continue;
      if (isIpmiSel(listed[i].source || "")) {
        if (bootDrawn[listed[i].source]) continue;
        bootDrawn[listed[i].source] = true;
        drawBootHistogram(host, series, listed[i].source, scope, seriesB);
        drawn += 1;
        continue;
      }
      var block = document.createElement("div");
      block.className = "panel histogram-card";
      var title = document.createElement("h3");
      title.textContent = listed[i].name;
      block.appendChild(title);
      var key = scope + ":" + listed[i].name;
      var chart;
      if (compare) {
        appendHistogramMetrics(block, valuesA, "A");
        chart = document.createElement("div");
        chart.className = "chart";
        addHistogramTools(block, chart, key, listed[i].name);
        chart = appendHistogramChart(block, valuesA, listed[i].name, key, "A");
        appendHistogramMetrics(block, valuesB, "B");
        appendHistogramChart(block, valuesB, listed[i].name, key, "B");
      } else {
        appendHistogramMetrics(block, valuesA, "");
        chart = document.createElement("div");
        chart.className = "chart";
        addHistogramTools(block, chart, key, listed[i].name);
        chart = appendHistogramChart(block, valuesA, listed[i].name, key, "");
      }
      bindHistogramCard(block, chart, key);
      host.appendChild(block);
      drawn += 1;
    }
    if (!drawn) host.textContent = "No numeric property values for this classname.";
  }

  function bootOverlayFor(series, source) {
    var overlay = [];
    for (var i = 0; i < (series || []).length; i++) {
      if (series[i].source !== source || !series[i].values.length) continue;
      overlay.push({
        name: series[i].name,
        values: series[i].values,
        color: OVERLAY_COLORS[overlay.length % OVERLAY_COLORS.length]
      });
    }
    return overlay;
  }

  function appendBootChart(block, overlay, key, side) {
    var legend = document.createElement("ul");
    legend.className = "boot-legend";
    var allValues = [];
    for (var n = 0; n < overlay.length; n++) {
      var entry = document.createElement("li");
      var swatch = document.createElement("span");
      swatch.style.background = overlay[n].color;
      entry.appendChild(swatch);
      entry.appendChild(document.createTextNode((side ? side + " " : "") + overlay[n].name + "  " + histogramMetricsText(overlay[n].values)));
      legend.appendChild(entry);
      allValues = allValues.concat(overlay[n].values);
    }
    var chart = document.createElement("div");
    chart.className = "chart";
    chart.innerHTML = overlayHistogram(overlay, state.logScale ? "log" : "linear", zoomRangeFor(key, allValues), histogramHeight(!!side));
    var svg = chart.querySelector("svg");
    if (svg && overlay.length) {
      attachHistogramPointer(svg);
      attachQuickQuery(svg, key, overlay[0].name);
    }
    block.appendChild(legend);
    block.appendChild(chart);
    return chart;
  }

  function drawBootHistogram(host, series, source, scope, seriesB) {
    var overlay = bootOverlayFor(series, source);
    var overlayB = seriesB ? bootOverlayFor(seriesB, source) : [];
    if (!overlay.length && !overlayB.length) return;
    var block = document.createElement("div");
    block.className = "panel histogram-card";
    var title = document.createElement("h3");
    title.textContent = source;
    block.appendChild(title);
    var key = scope + ":" + source;
    var chart;
    if (seriesB) {
      chart = document.createElement("div");
      chart.className = "chart";
      addHistogramTools(block, chart, key, overlay.length ? overlay[0].name : source);
      chart = appendBootChart(block, overlay, key, "A");
      appendBootChart(block, overlayB, key, "B");
    } else {
      chart = appendBootChart(block, overlay, key, "");
      addHistogramTools(block, chart, key, overlay.length ? overlay[0].name : source);
      block.insertBefore(block.querySelector(".histogram-tools"), chart);
    }
    bindHistogramCard(block, chart, key);
    host.appendChild(block);
  }

  function addHistogramTools(block, chart, key, propertyName) {
    var tools = document.createElement("div");
    tools.className = "histogram-tools";
    addQuickQueryButton(tools, chart, key, propertyName);
    addScaleButton(tools);
    addZoomButton(tools, key);
    block.appendChild(tools);
  }

  function addQuickQueryButton(block, chart, key, propertyName) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "quick-query";
    var active = state.quickQueryKey === key;
    setToolIcon(button, active ? "Quick query on" : "Quick query", active ? TOOL_ICONS.queryOn : TOOL_ICONS.query);
    if (active) button.classList.add("is-active");
    button.addEventListener("click", function () {
      if (state.quickQueryKey === key) {
        state.quickQueryKey = "";
        state.quickQuery = { property: "", pending: null, side: "" };
        setToolIcon(button, "Quick query", TOOL_ICONS.query);
        button.classList.remove("is-active");
        return;
      }
      state.quickQueryKey = key;
      state.quickQuery = { property: propertyName || "", pending: null, side: "" };
      delete state.quickMarks[key];
      if (state.zoomedHistograms[key]) {
        delete state.zoomedHistograms[key];
        render();
        return;
      }
      var zoomButton = block.querySelector(".zoom-tool");
      if (zoomButton) zoomButton.hidden = true;
      setToolIcon(button, "Quick query on", TOOL_ICONS.queryOn);
      button.classList.add("is-active");
      var card = block.parentNode;
      var charts = card && card.querySelectorAll ? card.querySelectorAll(".chart") : [];
      var hiddenChart = chart && chart.hidden;
      for (var c = 0; c < charts.length; c++) if (charts[c].hidden) hiddenChart = true;
      if (hiddenChart) {
        if (chart) chart.hidden = false;
        for (var h = 0; h < charts.length; h++) charts[h].hidden = false;
        state.expandedHistograms[key] = true;
        if (card && card.classList) card.classList.add("is-expanded");
      }
    });
    block.appendChild(button);
  }

  function zoomRangeFor(key, values) {
    if (!state.zoomedHistograms[key]) return null;
    var extent = dataExtent(values);
    if (!extent) return null;
    return histogramZoomRange(state.quickMarks[key], extent.lo, extent.hi);
  }

  function addZoomButton(block, key) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "zoom-tool";
    button.setAttribute("aria-label", "Zoom");
    button.setAttribute("title", "Zoom");
    if (state.zoomedHistograms[key]) button.classList.add("is-active");
    button.hidden = !state.quickMarks[key];
    button.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><circle cx="10" cy="10" r="6" fill="none" stroke="currentColor" stroke-width="2"></circle><line x1="14.5" y1="14.5" x2="20" y2="20" stroke="currentColor" stroke-width="2"></line></svg>';
    button.addEventListener("click", function () {
      var was = !!state.zoomedHistograms[key];
      var zoomed = nextHistogramZoom(was, !!state.quickMarks[key]);
      if (zoomed === was) return;
      if (zoomed) state.zoomedHistograms[key] = true;
      else delete state.zoomedHistograms[key];
      render();
    });
    block.appendChild(button);
  }

  function addScaleButton(block) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "y-scale";
    var scaleLabel = state.logScale ? "Linear y-axis" : "Log y-axis";
    button.innerHTML = "<span>" + (state.logScale ? "LIN" : "LOG") + "</span><span>y-axis</span>";
    button.setAttribute("aria-label", scaleLabel);
    button.setAttribute("title", scaleLabel);
    button.addEventListener("click", function () {
      state.logScale = !state.logScale;
      render();
    });
    block.appendChild(button);
  }

  function histogramValueX(svg, value) {
    var lo = parseFloat(svg.getAttribute("data-lo"));
    var bin = parseFloat(svg.getAttribute("data-bin"));
    var binCount = parseInt(svg.getAttribute("data-bin-count"), 10);
    var padLeft = parseFloat(svg.getAttribute("data-pad-left"));
    var plotWidth = parseFloat(svg.getAttribute("data-plot-width"));
    if (value === "left") return padLeft;
    if (value === "right") return padLeft + plotWidth;
    if (!(bin > 0) || !(binCount > 0) || !(plotWidth > 0)) return padLeft;
    var index = Math.round((value - lo) / bin);
    if (index < 0) index = 0;
    if (index >= binCount) index = binCount - 1;
    var slot = plotWidth / binCount;
    return padLeft + slot * index + slot / 2;
  }

  function drawQuickMarks(svg, marks) {
    var old = svg.querySelectorAll(".quick-line, .quick-range");
    for (var i = 0; i < old.length; i++) old[i].parentNode.removeChild(old[i]);
    if (!marks) return;
    var top = parseFloat(svg.getAttribute("data-plot-top"));
    var bottom = parseFloat(svg.getAttribute("data-plot-bottom"));
    var padLeft = parseFloat(svg.getAttribute("data-pad-left"));
    var plotWidth = parseFloat(svg.getAttribute("data-plot-width"));
    var ns = "http://www.w3.org/2000/svg";
    if (marks.low !== null || marks.lowOpen || marks.high !== null || marks.highOpen) {
      var x1 = marks.lowOpen ? padLeft : histogramValueX(svg, marks.low);
      var x2 = marks.highOpen ? padLeft + plotWidth : histogramValueX(svg, marks.high);
      if (marks.low === null && !marks.lowOpen) x1 = x2;
      if (marks.high === null && !marks.highOpen) x2 = x1;
      if (x1 !== null && x2 !== null && (marks.low !== null || marks.lowOpen) && (marks.high !== null || marks.highOpen)) {
        var bar = document.createElementNS(ns, "rect");
        bar.setAttribute("class", "quick-range");
        bar.setAttribute("x", String(Math.min(x1, x2)));
        bar.setAttribute("y", String(bottom + 4));
        bar.setAttribute("width", String(Math.max(2, Math.abs(x2 - x1))));
        bar.setAttribute("height", "6");
        svg.appendChild(bar);
      }
    }
    for (var n = 0; n < marks.lines.length; n++) {
      var line = document.createElementNS(ns, "line");
      var x = histogramValueX(svg, marks.lines[n]);
      line.setAttribute("class", "quick-line");
      line.setAttribute("x1", String(x));
      line.setAttribute("x2", String(x));
      line.setAttribute("y1", String(top));
      line.setAttribute("y2", String(bottom));
      svg.appendChild(line);
    }
  }

  function previewQuickRange(svg, pointerX, hoverValue) {
    var key = svg.getAttribute("data-quick-key");
    if (!key) return;
    if (state.quickQueryKey === key) {
      drawQuickMarks(svg, quickRangeMarks(state.quickQuery, hoverValue));
      return;
    }
    if (state.quickMarks[key]) drawQuickMarks(svg, state.quickMarks[key]);
  }

  function attachQuickQuery(svg, key, fallbackProperty) {
    svg.setAttribute("data-quick-key", key);
    if (state.quickMarks[key]) drawQuickMarks(svg, state.quickMarks[key]);
    svg.addEventListener("click", function (event) {
      if (state.quickQueryKey !== key) return;
      var rect = svg.getBoundingClientRect();
      if (!(rect.width > 0)) return;
      var pointerX = (event.clientX - rect.left) * (800 / rect.width);
      var padLeft = parseFloat(svg.getAttribute("data-pad-left"));
      var plotWidth = parseFloat(svg.getAttribute("data-plot-width"));
      var click;
      if (pointerX < padLeft) click = { kind: "left" };
      else if (pointerX > padLeft + plotWidth) click = { kind: "right" };
      else {
        var target = event.target;
        var property = fallbackProperty;
        if (target && target.getAttribute && target.getAttribute("data-series")) property = target.getAttribute("data-series");
        click = {
          kind: "bar",
          property: property,
          value: histogramBarValue(
            pointerX,
            padLeft,
            plotWidth,
            parseFloat(svg.getAttribute("data-lo")),
            parseFloat(svg.getAttribute("data-bin")),
            parseInt(svg.getAttribute("data-bin-count"), 10),
            svg.getAttribute("data-whole") === "1"
          )
        };
      }
      var next = quickQueryStep(state.quickQuery, click);
      state.quickQuery = { property: next.property, pending: next.pending, side: next.side };
      if (!next.query) {
        drawQuickMarks(svg, quickRangeMarks(state.quickQuery, click.kind === "bar" ? click.value : null));
        return;
      }
      var finished = { lines: [], low: null, high: null, lowOpen: false, highOpen: false };
      if (next.query.indexOf(">=") >= 0 && next.query.indexOf("<=") >= 0) {
        var andAt = next.query.indexOf(" AND ");
        finished.low = parseFloat(next.query.slice(next.query.indexOf(">=") + 2, andAt));
        finished.high = parseFloat(next.query.slice(next.query.lastIndexOf("<=") + 2));
        finished.lines = [finished.low, finished.high];
      } else if (next.query.indexOf(">=") >= 0) {
        finished.low = parseFloat(next.query.slice(next.query.indexOf(">=") + 2));
        finished.highOpen = true;
        finished.lines = [finished.low, "right"];
      } else {
        finished.high = parseFloat(next.query.slice(next.query.indexOf("<=") + 2));
        finished.lowOpen = true;
        finished.lines = ["left", finished.high];
      }
      state.quickMarks[key] = finished;
      drawQuickMarks(svg, finished);
      state.propertyQuery = next.query;
      var input = byId("property-query");
      if (input) input.value = next.query;
      applyFilter();
      state.quickQueryKey = "";
      state.quickQuery = { property: "", pending: null, side: "" };
      var card = svg.parentNode && svg.parentNode.parentNode;
      render();
    });
  }

  function setCardChartsHidden(block, hidden) {
    var charts = block.querySelectorAll(".chart");
    for (var i = 0; i < charts.length; i++) charts[i].hidden = hidden;
  }

  function bindHistogramCard(block, chart, key) {
    var expanded = !!state.expandedHistograms[key];
    if (chart) chart.hidden = !expanded;
    setCardChartsHidden(block, !expanded);
    if (expanded) block.classList.add("is-expanded");
    var charts = block.querySelectorAll(".chart");
    for (var c = 0; c < charts.length; c++) {
      charts[c].addEventListener("click", function (event) {
        event.stopPropagation();
      });
    }
    block.addEventListener("click", function (event) {
      var node = event.target;
      while (node && node !== block) {
        if ((node.classList && node.classList.contains("chart")) || (node.tagName && node.tagName.toLowerCase() === "button")) return;
        node = node.parentNode;
      }
      var first = block.querySelector(".chart");
      var open = first ? !first.hidden : block.classList.contains("is-expanded");
      var next = histogramCardToggle(open, false, state.quickQueryKey === key);
      if (chart) chart.hidden = !next;
      setCardChartsHidden(block, !next);
      if (next) {
        state.expandedHistograms[key] = true;
        block.classList.add("is-expanded");
      } else {
        delete state.expandedHistograms[key];
        block.classList.remove("is-expanded");
      }
    });
  }

  function seriesColor(name, selected) {
    var index = 0;
    selected = selected || state.dynamicProperties || [];
    for (var i = 0; i < selected.length; i++) {
      if (!propertyShown(view, selected[i])) continue;
      if (selected[i] === name) return OVERLAY_COLORS[index % OVERLAY_COLORS.length];
      index += 1;
    }
    return OVERLAY_COLORS[0];
  }

  function renderDynamicHistograms(host, series, seriesB) {
    if (!host) return;
    host.innerHTML = "";
    var histograms = state.customHistograms && state.customHistograms.length ? state.customHistograms : [[]];
    for (var i = 0; i < histograms.length; i++) renderDynamicHistogram(host, series, i, seriesB);
    var addHistogram = document.createElement("button");
    addHistogram.type = "button";
    addHistogram.className = "dynamic-add-histogram";
    addHistogram.textContent = "Add histogram";
    addHistogram.addEventListener("click", function () {
      state.customHistograms.push([]);
      view.customHistograms = state.customHistograms.map(function (item) { return item.slice(); });
      view.histogramProperties = (state.customHistograms[0] || []).slice();
      saveView();
      render();
    });
    host.appendChild(addHistogram);
  }

  function customPlotted(series, selected) {
    var plotted = [];
    var byName = {};
    for (var s = 0; s < (series || []).length; s++) byName[series[s].name] = series[s];
    for (var n = 0; n < selected.length; n++) {
      if (!propertyShown(view, selected[n])) continue;
      if (isIpmiSel(selected[n])) {
        var bootPlot = customIpmiPlot(series, selected[n]);
        for (var b = 0; b < bootPlot.length; b++) plotted.push(bootPlot[b]);
        continue;
      }
      var item = byName[selected[n]];
      if (!item || !item.values.length) continue;
      plotted.push({ name: item.name, values: item.values, color: seriesColor(item.name, selected) });
    }
    return plotted;
  }

  function appendOverlayChart(block, plotted, key, side) {
    var chart = document.createElement("div");
    chart.className = "chart";
    var overlayValues = [];
    for (var ov = 0; ov < plotted.length; ov++) overlayValues = overlayValues.concat(plotted[ov].values);
    chart.innerHTML = overlayHistogram(plotted, state.logScale ? "log" : "linear", zoomRangeFor(key, overlayValues), histogramHeight(!!side));
    var svg = chart.querySelector("svg");
    if (svg && plotted.length) {
      attachHistogramPointer(svg);
      attachQuickQuery(svg, key, plotted[0].name);
    }
    if (side) {
      var label = document.createElement("p");
      label.className = "hist-metrics";
      label.textContent = side;
      block.appendChild(label);
    }
    block.appendChild(chart);
    return chart;
  }

  function renderDynamicHistogram(host, series, histogramIndex, seriesB) {
    if (!host) return;
    var block = document.createElement("div");
    block.className = "panel dynamic-histogram histogram-card";
    var scope = host.id === "dynamic-run" ? "run" : "across";
    var picks = document.createElement("div");
    picks.className = "dynamic-picks";
    var add = document.createElement("button");
    add.type = "button";
    add.className = "dynamic-add";
    setToolIcon(add, "Add", TOOL_ICONS.plus);
    add.addEventListener("click", function () { openDynamicPopup(histogramIndex); });
    picks.appendChild(add);
    var selected = (state.customHistograms && state.customHistograms[histogramIndex]) || [];
    block.appendChild(picks);
    var plotted = [];
    var byName = {};
    for (var s = 0; s < series.length; s++) byName[series[s].name] = series[s];
    for (var n = 0; n < selected.length; n++) {
      if (!propertyShown(view, selected[n])) continue;
      if (isIpmiSel(selected[n])) {
        var bootPlot = customIpmiPlot(series, selected[n]);
        for (var b = 0; b < bootPlot.length; b++) plotted.push(bootPlot[b]);
        continue;
      }
      var item = byName[selected[n]];
      if (!item || !item.values.length) continue;
      plotted.push({ name: item.name, values: item.values, color: seriesColor(item.name, selected) });
    }
    if (selected.length) {
      var legend = document.createElement("ul");
      legend.className = "dynamic-legend";
      for (var p = 0; p < selected.length; p++) {
        if (isIpmiSel(selected[p])) {
          var bootLegend = customIpmiPlot(series, selected[p]);
          for (var h = 0; h < bootLegend.length; h++) {
            var bootEntry = document.createElement("li");
            var bootSwatch = document.createElement("span");
            bootSwatch.style.background = bootLegend[h].color;
            bootEntry.appendChild(bootSwatch);
            bootEntry.appendChild(document.createTextNode(bootLegend[h].name + "  " + histogramMetricsText(bootLegend[h].values)));
            if (h === bootLegend.length - 1) bootEntry.appendChild(dynamicRemoveButton(selected[p], histogramIndex));
            legend.appendChild(bootEntry);
          }
          if (!bootLegend.length) {
            var emptyEntry = document.createElement("li");
            emptyEntry.appendChild(document.createTextNode(selected[p]));
            emptyEntry.appendChild(dynamicRemoveButton(selected[p], histogramIndex));
            legend.appendChild(emptyEntry);
          }
          continue;
        }
        var entry = document.createElement("li");
        var plottedItem = null;
        for (var q = 0; q < plotted.length; q++) if (plotted[q].name === selected[p]) plottedItem = plotted[q];
        if (plottedItem) {
          var swatch = document.createElement("span");
          swatch.style.background = plottedItem.color;
          entry.appendChild(swatch);
          entry.appendChild(document.createTextNode(plottedItem.name + "  " + histogramMetricsText(plottedItem.values)));
        } else {
          entry.appendChild(document.createTextNode(selected[p]));
        }
        entry.appendChild(dynamicRemoveButton(selected[p], histogramIndex));
        legend.appendChild(entry);
      }
      block.appendChild(legend);
    }
    var plottedB = seriesB ? customPlotted(seriesB, selected) : [];
    if (plotted.length || plottedB.length) {
      var key = scope + ":dynamic:" + histogramIndex;
      var toolChart = document.createElement("div");
      toolChart.className = "chart";
      addHistogramTools(block, toolChart, key, plotted.length ? plotted[0].name : (plottedB[0] && plottedB[0].name) || "");
      if (seriesB) {
        appendOverlayChart(block, plotted, key, "A");
        appendOverlayChart(block, plottedB, key, "B");
      } else {
        appendOverlayChart(block, plotted, key, "");
      }
    }
    bindHistogramCard(block, block.querySelector(".chart"), scope + ":dynamic:" + histogramIndex);
    host.appendChild(block);
  }

  function saveCustomHistograms() {
    view.customHistograms = state.customHistograms.map(function (item) { return item.slice(); });
    view.histogramProperties = (state.customHistograms[0] || []).slice();
    state.dynamicProperties = view.histogramProperties.slice();
    saveView();
  }

  function dynamicRemoveButton(name, histogramIndex) {
    var remove = document.createElement("button");
    remove.type = "button";
    remove.className = "dynamic-remove";
    setToolIcon(remove, "Remove " + name, TOOL_ICONS.times);
    remove.addEventListener("click", function () {
      var next = [];
      var selected = (state.customHistograms && state.customHistograms[histogramIndex]) || [];
      for (var i = 0; i < selected.length; i++) if (selected[i] !== name) next.push(selected[i]);
      state.customHistograms[histogramIndex] = next;
      saveCustomHistograms();
      render();
    });
    return remove;
  }

  function openDynamicPopup(histogramIndex) {
    state.dynamicHistogramIndex = histogramIndex || 0;
    var popup = byId("dynamic-popup");
    var list = byId("dynamic-choices");
    if (!popup || !list) return;
    list.innerHTML = "";
    var sel = typeSelection();
    var names = propertyNames(data.runs || [], sel && sel.kind, sel && sel.value);
    var selected = (state.customHistograms && state.customHistograms[state.dynamicHistogramIndex]) || [];
    var choices = overlayChoices(names, view, selected);
    if (!choices.length) {
      list.textContent = "No other shown properties. Show a property first, then add it here.";
    }
    for (var i = 0; i < choices.length; i++) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "run-row";
      button.textContent = choices[i];
      button.addEventListener("click", function () {
        var index = state.dynamicHistogramIndex || 0;
        if (!state.customHistograms[index]) state.customHistograms[index] = [];
        state.customHistograms[index].push(this.textContent);
        saveCustomHistograms();
        render();
        openDynamicPopup(index);
      });
      list.appendChild(button);
    }
    popup.hidden = false;
  }

  function closeDynamicPopup() {
    var popup = byId("dynamic-popup");
    if (popup) popup.hidden = true;
  }

  function compareActive() {
    if (!state.compareOn) return false;
    if (state.compareMode === "date") return !!state.compareCutoff;
    return !!state.compareProperty;
  }

  function renderComparedHistograms(dynamicHost, shownHost, runs, sel, scope) {
    if (!compareActive()) {
      var series = numericSeries(runs, sel && sel.kind, sel && sel.value);
      renderDynamicHistograms(dynamicHost, series);
      drawHistograms(shownHost, series, scope);
      return;
    }
    var runsA;
    var runsB;
    if (state.compareMode === "date") {
      runsA = runsForDateCompare(runs, state.compareCutoff, "A");
      runsB = runsForDateCompare(runs, state.compareCutoff, "B");
    } else {
      runsA = runsForCompare(runs, state.compareProperty, state.compareA);
      runsB = runsForCompare(runs, state.compareProperty, state.compareB);
    }
    var seriesA = numericSeries(runsA, sel && sel.kind, sel && sel.value);
    var seriesB = numericSeries(runsB, sel && sel.kind, sel && sel.value);
    renderDynamicHistograms(dynamicHost, seriesA, seriesB);
    drawHistograms(shownHost, seriesA, scope, seriesB);
  }

  function closeComparePopup() {
    var popup = byId("compare-popup");
    if (popup) popup.hidden = true;
    var trigger = byId("compare-histograms");
    if (trigger) trigger.setAttribute("aria-expanded", "false");
  }

  function paintComparePopup() {
    var mode = byId("compare-mode");
    var propertyPanel = byId("compare-property-panel");
    var datePanel = byId("compare-date-panel");
    var cutoff = byId("compare-cutoff");
    if (mode) mode.value = state.compareMode === "date" ? "date" : "property";
    if (propertyPanel) propertyPanel.hidden = state.compareMode === "date";
    if (datePanel) datePanel.hidden = state.compareMode !== "date";
    if (cutoff) cutoff.value = state.compareCutoff || "";
    var select = byId("compare-property");
    var host = byId("compare-values");
    if (!select || !host) return;
    var names = suiteCompareNames(data.runs || []);
    select.innerHTML = "";
    for (var i = 0; i < names.length; i++) {
      var option = document.createElement("option");
      option.value = names[i];
      option.textContent = names[i];
      select.appendChild(option);
    }
    if (state.compareProperty) select.value = state.compareProperty;
    else if (names.length) state.compareProperty = names[0];
    host.innerHTML = "";
    var values = suiteCompareValues(data.runs || [], select.value || state.compareProperty);
    for (var v = 0; v < values.length; v++) {
      var row = document.createElement("div");
      row.className = "compare-value";
      var label = document.createElement("span");
      label.textContent = values[v];
      row.appendChild(label);
      row.appendChild(compareAssignButton(values[v], "A"));
      row.appendChild(compareAssignButton(values[v], "B"));
      host.appendChild(row);
    }
  }

  function compareAssignButton(value, side) {
    var button = document.createElement("button");
    button.type = "button";
    button.textContent = side;
    var chosen = side === "A" ? state.compareA : state.compareB;
    if (chosen.indexOf(value) >= 0) button.className = "is-active";
    button.addEventListener("click", function () {
      var target = side === "A" ? state.compareA : state.compareB;
      var other = side === "A" ? state.compareB : state.compareA;
      var at = target.indexOf(value);
      if (at >= 0) target.splice(at, 1);
      else target.push(value);
      var otherAt = other.indexOf(value);
      if (otherAt >= 0) other.splice(otherAt, 1);
      state.compareMode = "property";
      state.compareOn = state.compareA.length > 0 || state.compareB.length > 0;
      paintComparePopup();
      render();
    });
    return button;
  }

  function openComparePopup() {
    var popup = byId("compare-popup");
    if (!popup) return;
    paintComparePopup();
    popup.hidden = false;
    var trigger = byId("compare-histograms");
    if (trigger) trigger.setAttribute("aria-expanded", "true");
  }

  function render() {
    var runs = data.runs || [];
    var index = runIndex();
    if (index < 0 || !runs.length) {
      byId("summary").textContent = "Choose an evidence folder. Each subfolder is one test run, with junit.xml, pytest.xml, or results.xml inside it.";
      if (byId("suite-properties")) byId("suite-properties").innerHTML = "";
      byId("stats").textContent = "";
      byId("trend").textContent = "";
      if (byId("dynamic-trend")) byId("dynamic-trend").textContent = "";
      byId("property-changes").textContent = "";
      byId("run-charts").textContent = "";
      if (byId("dynamic-run")) byId("dynamic-run").textContent = "";
      byId("tests").textContent = "";
      byId("trend-caption").textContent = "";
      return;
    }
    var run = runs[index];
    renderSummary(run);
    renderSuiteProperties(run);
    var sel = typeSelection();
    var trendPoints = collectTrend(runs, sel && sel.kind, sel && sel.value);
    var typeLabel = sel ? sel.value : "classname";
    byId("trend-caption").textContent = "Histograms of numeric properties for " + typeLabel + ". Each x-axis runs from the smallest to the largest value in that histogram, including every run with this classname.";
    renderStats(trendPoints);
    renderComparedHistograms(byId("dynamic-trend"), byId("trend"), runs, sel, "across");
    renderPropertyChanges(runs, sel && sel.kind, sel && sel.value);
    renderComparedHistograms(byId("dynamic-run"), byId("run-charts"), [run], sel, "run");
    renderTests(run);
  }

  function showError(message) { byId("error").textContent = message || ""; }

  function loadChosenFolder(payload) {
    loadModel(buildModel(payload.files || []), payload.label || "Evidence folder", payload.path || "");
    var folderButton = document.querySelector('label[for="folder"]');
    if (folderButton) folderButton.classList.remove("needs-folder");
  }
  root.JUnitViewer.loadChosenFolder = loadChosenFolder;

  function loadModel(model, folderLabel, folderPath) {
    data = model;
    data.folderLabel = folderLabel;
    data.folderPath = folderPath || "";
    showError("");
    var folderButton = document.querySelector('label[for="folder"]');
    if (folderButton) folderButton.classList.remove("needs-folder");
    fillRuns();
    fillTypes();
    render();
  }

  on(byId("run-trigger"), "click", openRunPopup);
  on(byId("run-close"), "click", closeRunPopup);
  on(byId("run-backdrop"), "click", closeRunPopup);
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeRunPopup();
      closePropertyPopup();
      closeDynamicPopup();
      closeComparePopup();
    }
  });
  on(byId("dynamic-close"), "click", closeDynamicPopup);
  on(byId("dynamic-backdrop"), "click", closeDynamicPopup);
  on(byId("property-visibility"), "click", openPropertyPopup);
  on(byId("compare-histograms"), "click", openComparePopup);
  on(byId("compare-close"), "click", closeComparePopup);
  on(byId("compare-backdrop"), "click", closeComparePopup);
  on(byId("compare-off"), "click", function () {
    state.compareOn = false;
    state.compareA = [];
    state.compareB = [];
    state.compareCutoff = "";
    closeComparePopup();
    render();
  });
  on(byId("compare-mode"), "change", function () {
    state.compareMode = this.value === "date" ? "date" : "property";
    state.compareOn = state.compareMode === "date" ? !!state.compareCutoff : (state.compareA.length > 0 || state.compareB.length > 0);
    paintComparePopup();
    render();
  });
  on(byId("compare-cutoff"), "change", function () {
    state.compareCutoff = this.value || "";
    state.compareMode = "date";
    state.compareOn = !!state.compareCutoff;
    paintComparePopup();
    render();
  });
  on(byId("compare-property"), "change", function () {
    state.compareProperty = this.value;
    state.compareA = [];
    state.compareB = [];
    state.compareOn = false;
    paintComparePopup();
    render();
  });
  on(byId("property-close"), "click", closePropertyPopup);
  on(byId("property-backdrop"), "click", closePropertyPopup);
  function applyHistogramTab() {
    var view = histogramTabView(state.histogramTab);
    state.histogramTab = view.selected;
    var across = byId("panel-across");
    var run = byId("panel-run");
    if (across) across.hidden = !view.acrossSelected;
    if (run) run.hidden = !view.runSelected;
    var acrossTab = byId("tab-across");
    var runTab = byId("tab-run");
    if (acrossTab) {
      acrossTab.setAttribute("aria-selected", view.acrossSelected ? "true" : "false");
      if (view.acrossSelected) acrossTab.classList.add("is-active");
      else acrossTab.classList.remove("is-active");
    }
    if (runTab) {
      runTab.setAttribute("aria-selected", view.runSelected ? "true" : "false");
      if (view.runSelected) runTab.classList.add("is-active");
      else runTab.classList.remove("is-active");
    }
  }

  on(byId("tab-across"), "click", function () {
    state.histogramTab = "across";
    applyHistogramTab();
  });
  on(byId("tab-run"), "click", function () {
    state.histogramTab = "run";
    applyHistogramTab();
  });
  applyHistogramTab();
  on(byId("run"), "change", function () {
    fillTypes();
    render();
  });
  on(byId("type"), "change", render);
  function showRunFolderError(message) {
    var note = byId("run-folder-note");
    if (note) note.textContent = message || "";
    showError(message);
  }

  function xmlAttr(value) {
    return escapeHtml(value).replace(/"/g, "&quot;");
  }

  function rebuildRunXml(run) {
    var summary = (run && run.summary) || {};
    var tests = (run && run.tests) || [];
    var parts = ['<?xml version="1.0" encoding="utf-8"?>', "<testsuites>", "<testsuite"];
    parts.push(' name="' + xmlAttr((run && run.label) || "run") + '"');
    parts.push(' tests="' + tests.length + '"');
    parts.push(' failures="' + (Number(summary.failed) || 0) + '"');
    parts.push(' errors="' + (Number(summary.errors) || 0) + '"');
    parts.push(' skipped="' + (Number(summary.skipped) || 0) + '"');
    if (run && run.timestamp) parts.push(' timestamp="' + xmlAttr(run.timestamp) + '"');
    if (run && run.hostname) parts.push(' hostname="' + xmlAttr(run.hostname) + '"');
    if (summary.duration_seconds != null) parts.push(' time="' + xmlAttr(summary.duration_seconds) + '"');
    parts.push(">");
    var suiteProperties = (run && run.suiteProperties) || [];
    if (suiteProperties.length) {
      parts.push("<properties>");
      for (var s = 0; s < suiteProperties.length; s++) {
        parts.push('<property name="' + xmlAttr(suiteProperties[s].name) + '" value="' + xmlAttr(suiteProperties[s].value) + '"/>');
      }
      parts.push("</properties>");
    }
    for (var i = 0; i < tests.length; i++) {
      var test = tests[i];
      parts.push('<testcase classname="' + xmlAttr(test.classname) + '" name="' + xmlAttr(test.name) + '" time="' + xmlAttr(test.time) + '"');
      if (test.file) parts.push(' file="' + xmlAttr(test.file) + '"');
      if (test.line) parts.push(' line="' + xmlAttr(test.line) + '"');
      parts.push(">");
      var properties = test.properties || [];
      if (properties.length) {
        parts.push("<properties>");
        for (var p = 0; p < properties.length; p++) {
          parts.push('<property name="' + xmlAttr(properties[p].name) + '" value="' + xmlAttr(properties[p].value) + '"/>');
        }
        parts.push("</properties>");
      }
      if (test.status === "failed") {
        parts.push('<failure message="' + xmlAttr(test.message) + '">' + escapeHtml(test.detail || "") + "</failure>");
      } else if (test.status === "error") {
        parts.push('<error message="' + xmlAttr(test.message) + '">' + escapeHtml(test.detail || "") + "</error>");
      } else if (test.status === "skipped") {
        parts.push('<skipped message="' + xmlAttr(test.message) + '">' + escapeHtml(test.detail || "") + "</skipped>");
      }
      if (test.system_out) parts.push("<system-out>" + escapeHtml(test.system_out) + "</system-out>");
      if (test.system_err) parts.push("<system-err>" + escapeHtml(test.system_err) + "</system-err>");
      parts.push("</testcase>");
    }
    parts.push("</testsuite>", "</testsuites>");
    return parts.join("");
  }

  function openRunXml(runId) {
    var run = null;
    var runs = data.runs || [];
    for (var i = 0; i < runs.length; i++) {
      if (runs[i].label === runId) run = runs[i];
    }
    if (!run) {
      showRunFolderError("The run XML could not be opened.");
      return;
    }
    var xml = rebuildRunXml(run);
    var blob = new Blob([xml], { type: "application/xml;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var tab = window.open(url, "_blank");
    if (!tab) {
      showRunFolderError("The run XML could not be opened.");
      return;
    }
    showRunFolderError("");
  }

  on(byId("folder"), "change", function () {
    var input = byId("folder");
    var files = input.files;
    var jobs = [];
    for (var i = 0; i < files.length; i++) {
      var file = files[i];
      var rel = String(file.webkitRelativePath || file.name).replace(/\\/g, "/");
      if (!isReport(rel)) continue;
      jobs.push({ file: file, path: rel });
    }
    if (!jobs.length) {
      showError("That folder has no junit.xml, pytest.xml, or results.xml files inside run subfolders.");
      return;
    }
    var pending = jobs.length;
    var payload = [];
    var folderLabel = jobs[0].path.split("/")[0] || "Evidence folder";
    for (var j = 0; j < jobs.length; j++) {
      readJob(jobs[j], function (item) {
        payload.push(item);
        pending -= 1;
        if (pending === 0) {
          loadModel(buildModel(payload), folderLabel);
          state.folderLookupRetried = false;
          locateEvidencePath(folderLabel, jobs);
        }
      });
    }
  });

  var OPEN_URL = "http://127.0.0.1:8766/open-folder";

  function openRunFolder(runId) {
    if (!runId) {
      showRunFolderError("The run folder could not be opened.");
      return;
    }
    if (state.folderLookup === "pending") {
      showRunFolderError("The evidence folder is still being located.");
      state.pendingRunFolder = runId;
      return;
    }
    if (!data.folderPath) {
      confirmEvidencePath(runId);
      return;
    }
    var xhr = new XMLHttpRequest();
    xhr.open("POST", OPEN_URL);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.onload = function () {
      var opened = "";
      try {
        opened = JSON.parse(xhr.responseText).path || "";
      } catch (err) {
        opened = "";
      }
      if (xhr.status !== 200 || !opened) {
        showRunFolderError("The run folder could not be opened.");
        return;
      }
      showRunFolderError("Opened " + opened);
    };
    xhr.onerror = function () {
      showRunFolderError("The run folder could not be opened.");
    };
    xhr.send(JSON.stringify({ run: runId, path: data.folderPath }));
  }

  function confirmEvidencePath(runId) {
    showRunFolderError("The evidence folder path is not known. Choose the same evidence folder to open this run.");
    var files = state.evidenceFiles || [];
    var xhr = new XMLHttpRequest();
    xhr.open("POST", "http://127.0.0.1:8766/confirm-folder");
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.onload = function () {
      var payload = null;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch (err) {
        payload = null;
      }
      if (xhr.status !== 200 || !payload || !payload.path) {
        showRunFolderError("The evidence folder path is not known. Choose the same evidence folder to open this run.");
        return;
      }
      data.folderPath = payload.path;
      openRunFolder(runId);
    };
    xhr.onerror = function () {
      showRunFolderError("The evidence folder path is not known. Choose the same evidence folder to open this run.");
    };
    xhr.send(JSON.stringify({ name: data.folderLabel, files: files }));
  }

  function locateEvidencePath(folderLabel, jobs) {
    var files = [];
    for (var i = 0; i < jobs.length; i++) {
      files.push({
        path: jobs[i].path,
        size: jobs[i].file && typeof jobs[i].file.size === "number" ? jobs[i].file.size : null
      });
    }
    state.folderLookup = "pending";
    if (!state.folderLookupRetried) state.folderLookupRetried = false;
    data.folderPath = "";
    var xhr = new XMLHttpRequest();
    xhr.open("POST", "http://127.0.0.1:8766/locate-folder");
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.timeout = 4000;
    function finishLookup(path) {
      if (path) {
        state.folderLookup = "ready";
        data.folderPath = path;
        if (state.pendingRunFolder) {
          var runId = state.pendingRunFolder;
          state.pendingRunFolder = "";
          openRunFolder(runId);
        }
        return;
      }
      state.folderLookup = "failed";
      if (state.pendingRunFolder) {
        var pendingId = state.pendingRunFolder;
        state.pendingRunFolder = "";
        confirmEvidencePath(pendingId);
      }
    }
    xhr.onload = function () {
      var payload = null;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch (err) {
        payload = null;
      }
      var path = xhr.status === 200 && payload && payload.path ? payload.path : "";
      if (!path && !state.folderLookupRetried) {
        state.folderLookupRetried = true;
        setTimeout(function () { locateEvidencePath(folderLabel, jobs); }, 400);
        return;
      }
      finishLookup(path);
    };
    xhr.onerror = function () {
      finishLookup("");
    };
    xhr.ontimeout = function () {
      finishLookup("");
    };
    xhr.send(JSON.stringify({ name: folderLabel, files: files }));
    state.evidenceFiles = files;
    data.folderLabel = folderLabel;
  }

  function readJob(job, done) {
    var reader = new FileReader();
    reader.onload = function () { done({ path: job.path, text: String(reader.result || "") }); };
    reader.onerror = function () { done({ path: job.path, text: "" }); };
    reader.readAsText(job.file);
  }

  paintStaticToolIcons();
  refreshInstallBuild();
  loadView(function () { render(); });
})(typeof globalThis !== "undefined" ? globalThis : this);
