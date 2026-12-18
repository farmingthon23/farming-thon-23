/*
 * 보호자 메인(피드) 스크립트: mock.json 으로 숏폼 배너(3개 순환) / 전체 피드 / 연동 자녀 / 이번 주 놀이 참여를 그린다.
 * - 세션은 EduSession.get() 만 사용한다. 연동 세션이 없으면 데모 세션(demo-child)으로 동작한다. (리다이렉트 없음)
 * - care 쪽 파일을 읽거나 import 하지 않는다. (홈카드의 ../care/ 링크만 있음)
 */
(function () {
  "use strict";

  var list = document.getElementById("feed-list");
  var titleEl = document.getElementById("feed-banner-title");
  var descEl = document.getElementById("feed-banner-desc");
  var dotsEl = document.getElementById("feed-dots");
  var statusEl = document.getElementById("feed-status");
  var allSection = document.getElementById("feed-all");
  var allToggle = document.getElementById("feed-all-toggle");
  var introEl = document.getElementById("feed-intro");

  var items = [];
  var index = 0;
  var timer = null;
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ── 연동 자녀 탭 + 이번 주 놀이 참여 n/5 ─────────────────────
  function renderChildren(weekly) {
    var session = EduSession.get();
    var tabs = document.getElementById("feed-child-tabs");
    tabs.textContent = "";
    session.children.forEach(function (child) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "e-chip";
      btn.textContent = child.name || child.id;
      btn.setAttribute("aria-pressed", child.id === session.activeChildId ? "true" : "false");
      btn.addEventListener("click", function () {
        Array.prototype.forEach.call(tabs.children, function (b) { b.setAttribute("aria-pressed", "false"); });
        btn.setAttribute("aria-pressed", "true");
        EduEventBus.emit("parent:child-changed", { childId: child.id });
      });
      tabs.appendChild(btn);
    });

    var total = weekly && typeof weekly.total === "number" ? weekly.total : 5;
    var done = weekly && typeof weekly.done === "number" ? weekly.done : null; // null = 아직 데이터 없음 → n 으로 표시
    var week = document.getElementById("feed-week");
    week.textContent = "";
    for (var i = 0; i < total; i++) {
      var dot = document.createElement("span");
      dot.className = "feed-week__dot" + (done !== null && i < done ? " is-done" : "");
      week.appendChild(dot);
    }
    var label = (done === null ? "n" : String(done)) + "/" + total;
    document.getElementById("feed-week-text").textContent = label;
    week.setAttribute("aria-label", "이번 주 놀이 참여 " + label);
  }

  // ── 숏폼 배너 (3개 순환) ─────────────────────────────────────
  function show(i) {
    if (!items.length) return;
    index = (i + items.length) % items.length;
    titleEl.textContent = items[index].title;
    descEl.textContent = items[index].description || "";
    Array.prototype.forEach.call(dotsEl.children, function (dot, n) {
      dot.setAttribute("aria-current", n === index ? "true" : "false");
    });
    statusEl.textContent = "";
  }

  function start() {
    stop();
    // 움직임 줄이기 설정이면 자동 순환하지 않고, 점 버튼으로만 넘긴다.
    if (reduceMotion || items.length < 2) return;
    timer = window.setInterval(function () { show(index + 1); }, 6000);
  }

  function stop() {
    if (timer) window.clearInterval(timer);
    timer = null;
  }

  function renderBanner() {
    dotsEl.textContent = "";
    items.slice(0, 3).forEach(function (item, n) {
      var dot = document.createElement("button");
      dot.type = "button";
      dot.className = "feed-dot";
      dot.setAttribute("aria-label", (n + 1) + "번째 배너: " + item.title);
      dot.addEventListener("click", function () { show(n); start(); });
      dotsEl.appendChild(dot);
    });
    items = items.slice(0, 3);
    show(0);
    start();
    var banner = document.querySelector(".feed-banner");
    banner.addEventListener("mouseenter", stop);
    banner.addEventListener("mouseleave", start);
    banner.addEventListener("focusin", stop);
    banner.addEventListener("focusout", start);
  }

  // ── 전체 피드 목록 ───────────────────────────────────────────
  function renderList(all) {
    list.textContent = "";
    all.forEach(function (item) {
      var li = document.createElement("li");
      li.className = "feed-item";

      var title = document.createElement("p");
      title.className = "feed-item-title";
      title.textContent = item.title;

      var desc = document.createElement("p");
      desc.className = "e-muted";
      desc.textContent = item.description || "";

      li.appendChild(title);
      li.appendChild(desc);
      list.appendChild(li);
    });
  }

  document.getElementById("feed-play").addEventListener("click", function () {
    statusEl.textContent = "[영상 재생 자리 · 추후 연결]";
  });

  allToggle.addEventListener("click", function () {
    var open = allSection.hidden;
    allSection.hidden = !open;
    allToggle.setAttribute("aria-expanded", open ? "true" : "false");
    allToggle.textContent = open ? "전체 피드 닫기" : "전체 피드 보기";
    if (open) allSection.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  });

  function renderAll(data) {
    if (data.intro) introEl.textContent = data.intro;
    items = data.items || [];
    renderBanner();
    renderList(items);
    renderChildren(data.weeklyPlay);
  }

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 API 연동
    titleEl.textContent = "API 모드는 아직 연결되지 않았습니다.";
    renderChildren(null);
    return;
  }

  fetch("./mock.json")
    .then(function (res) { return res.json(); })
    .then(renderAll)
    .catch(function (err) {
      console.error("[feed] mock load failed:", err);
      titleEl.textContent = "데이터를 불러오지 못했습니다.";
      renderChildren(null);
    });
})();
