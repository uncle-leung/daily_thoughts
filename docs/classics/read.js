function shanghaiYmd(offset) {
  var parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit"
  }).formatToParts(new Date());
  var y = 0, m = 0, d = 0;
  for (var i = 0; i < parts.length; i++) {
    if (parts[i].type === "year") y = Number(parts[i].value);
    if (parts[i].type === "month") m = Number(parts[i].value);
    if (parts[i].type === "day") d = Number(parts[i].value);
  }
  var utc = new Date(Date.UTC(y, m - 1, d));
  utc.setUTCDate(utc.getUTCDate() - (offset || 0));
  function pad(n) { return n < 10 ? "0" + n : String(n); }
  return {
    y: utc.getUTCFullYear(),
    m: utc.getUTCMonth() + 1,
    d: utc.getUTCDate(),
    text: utc.getUTCFullYear() + "-" + pad(utc.getUTCMonth() + 1) + "-" + pad(utc.getUTCDate())
  };
}

function toOrdinal(year, month, day) {
  var months = [0, 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
  var leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  var before = (year - 1) * 365 + Math.floor((year - 1) / 4) - Math.floor((year - 1) / 100) + Math.floor((year - 1) / 400);
  return before + months[month] + (month > 2 && leap ? 1 : 0) + day;
}

function selectSlice(ordinal, total, count) {
  var usable = Math.floor(total / count) * count;
  var windows = Math.max(1, Math.floor(usable / count));
  var index = ((ordinal % windows) + windows) % windows;
  return { start: index * count, count: count, windows: windows, index: index };
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

var NUMERALS = ["壹", "贰", "叁", "肆", "伍", "陆", "柒", "捌", "玖", "拾"];

function cardHtml(piece, number) {
  return '<li><a href="classics/' + encodeURIComponent(piece.id) + '.html">' +
    '<span class="classic-no">' + NUMERALS[number] + '</span>' +
    '<span class="classic-meta">' + escapeHtml(piece.dynasty) + ' · ' + escapeHtml(piece.author) + ' · ' + escapeHtml(piece.genre) + '</span>' +
    '<strong>' + escapeHtml(piece.title) + '</strong>' +
    '<span class="classic-lead">' + escapeHtml(piece.lead) + '</span>' +
    '<span class="classic-note"><b>表达</b>' + escapeHtml(piece.express) + '</span>' +
    '<span class="classic-note"><b>意境</b>' + escapeHtml(piece.mood) + '</span>' +
    '<span class="classic-note"><b>好在</b>' + escapeHtml(piece.why_short) + '</span>' +
    '</a></li>';
}

function loadCatalog(done) {
  var node = document.getElementById("classics-catalog");
  if (node) {
    done(JSON.parse(node.textContent || "[]"));
    return;
  }
  var request = new XMLHttpRequest();
  request.open("GET", "catalog.json", true);
  request.onload = function () {
    if (request.status >= 200 && request.status < 300) done(JSON.parse(request.responseText));
  };
  request.send();
}

function bootIndex(catalog) {
  var root = document.querySelector("[data-classics-root]");
  if (!root) return;
  var today = shanghaiYmd(0);
  var slice = selectSlice(toOrdinal(today.y, today.m, today.d), catalog.length, 10);
  var dateNode = root.querySelector("[data-classics-date]");
  if (dateNode) {
    dateNode.textContent = today.text + " · 上海 · 第 " + (slice.index + 1) + " 组 / 共 " + slice.windows + " 组 · 明天换十篇";
  }
  if (root.getAttribute("data-built") !== today.text) {
    var list = root.querySelector("[data-classics-list]");
    var html = "";
    for (var i = 0; i < slice.count; i++) html += cardHtml(catalog[slice.start + i], i);
    if (list) list.innerHTML = html;
    root.setAttribute("data-built", today.text);
  }
  if (location.hash === "#classics" && typeof showLetterPanel === "function") {
    var host = document.querySelector("[data-letters]");
    showLetterPanel(host, "panel-channel-classics");
  }
}

function bootDetail(catalog) {
  var main = document.querySelector("main[data-piece]");
  var list = document.querySelector("[data-classics-siblings]");
  if (!main || !list) return;
  var today = shanghaiYmd(0);
  var slice = selectSlice(toOrdinal(today.y, today.m, today.d), catalog.length, 10);
  var current = main.getAttribute("data-piece");
  var html = "";
  for (var i = 0; i < slice.count; i++) {
    var piece = catalog[slice.start + i];
    if (piece.id === current) {
      html += '<li class="current">' + escapeHtml(piece.title) + ' · 正在读</li>';
    } else {
      html += '<li><a href="' + encodeURIComponent(piece.id) + '.html">' + escapeHtml(piece.title) + '</a></li>';
    }
  }
  list.innerHTML = html;
}

function boot() {
  loadCatalog(function (catalog) {
    bootIndex(catalog);
    bootDetail(catalog);
  });
  document.addEventListener("click", function (event) {
    var tab = event.target.closest ? event.target.closest(".letter-tabs [role='tab']") : null;
    if (!tab) return;
    var id = tab.getAttribute("aria-controls") || "";
    if (id === "panel-channel-classics") history.replaceState(null, "", "#classics");
    else if (location.hash === "#classics") history.replaceState(null, "", location.pathname + location.search);
  });
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
}
