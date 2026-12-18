/*
 * 보호자 메인(피드) 스크립트: mock.json 으로 숏폼 배너(3개 순환) / 전체 피드 / 연동 자녀 / 이번 주 놀이 참여를 그린다.
 * - 세션은 EduSession.get() 만 사용한다. 연동 세션이 없으면 데모 세션(demo-child)으로 동작한다. (리다이렉트 없음)
 * - care 쪽 파일을 읽거나 import 하지 않는다. (홈카드의 ../care/ 링크만 있음)
 * - 숏폼 카드 큐는 queue.js(EduFeedQueue), 세로 스와이프 뷰어·BGM 은 reels.js(EduReels) 가 맡는다.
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

  // ── 자녀 추가 (mock: EduSession.addChild) ────────────────────
  (function setupAddChild() {
    var toggle = document.getElementById("feed-add-toggle");
    var form = document.getElementById("feed-add");
    if (!toggle || !form) return;
    var idEl = document.getElementById("add-id");
    var errEl = document.getElementById("add-err");

    function close() {
      form.hidden = true;
      form.reset();
      errEl.textContent = "";
      toggle.setAttribute("aria-expanded", "false");
      toggle.focus();
    }
    toggle.addEventListener("click", function () {
      if (!form.hidden) { close(); return; }
      form.hidden = false;
      toggle.setAttribute("aria-expanded", "true");
      document.getElementById("add-name").focus();
    });
    document.getElementById("add-cancel").addEventListener("click", close);
    document.getElementById("add-gen").addEventListener("click", function () {
      idEl.value = EduSession.generateChildId();
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var res = EduSession.addChild({
        id: idEl.value,
        name: document.getElementById("add-name").value,
        childGrade: Number(document.getElementById("add-grade").value)
      });
      if (!res.ok) { errEl.textContent = res.error; return; }
      close();
      renderChildren(null);
      EduEventBus.emit("parent:child-changed", { childId: res.childId });
    });
  })();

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

  // ── 숏폼 카드 큐 + 세로 스와이프 뷰어 ───────────────────────
  var thumbBtn = document.getElementById("feed-thumb");
  var thumbImg = document.getElementById("feed-thumb-img");
  var playBtn = document.getElementById("feed-play");
  var viewerReady = false;

  // 추후 추천 알고리즘(2×2 매트릭스 Q1~Q4) 결과는 이 값만 바꿔 넘기면 된다. (자세한 옵션은 queue.js 머리말)
  //   예) { mode: "ratio", guideRatio: 0.25 }  /  { guideRatio: 0.3, minGuideGap: 3, weights: { "card-13": 2 } }
  // 초기 기본값은 mock.json 의 shortform.queueOptions (baseline, guideRatio: null → 카테고리 구분 없이 동일 확률 셔플).
  var DEFAULT_QUEUE_OPTIONS = { mode: "baseline", guideRatio: null };

  function setupViewer(queue) {
    EduReels.init(queue);
    viewerReady = queue.length > 0;
    if (viewerReady) {
      // 배너 미리보기: 9:16 어두운 프레임 안에 첫 번째 정사각 카드를 가운데에 놓는다.
      thumbImg.src = queue[0].image;
      thumbImg.alt = queue[0].alt || "";
      thumbImg.hidden = false;
    }
    playBtn.disabled = !viewerReady;
    thumbBtn.disabled = !viewerReady;
  }

  // USE_MOCK=true : mock.json 의 카드·BGM 목록으로 프런트에서 큐를 만든다.
  function prepareMockQueue(data) {
    var sf = data.shortform || {};
    var options = {};
    Object.keys(DEFAULT_QUEUE_OPTIONS).forEach(function (key) { options[key] = DEFAULT_QUEUE_OPTIONS[key]; });
    Object.keys(sf.queueOptions || {}).forEach(function (key) { options[key] = sf.queueOptions[key]; });
    options.bgm = sf.bgm || [];
    return EduFeedQueue.buildShortformQueue(sf.cards || [], options);
  }

  // USE_MOCK=false : 백엔드(FastAPI)가 이미 정렬해 준 카드 배열을 그대로 받는다.
  // TODO: EDU_CONFIG.API_BASE_URL 의 숏폼 카드 API 를 호출해 serverCards 를 받은 뒤 아래처럼 연결한다.
  //   - 서버 배열의 순서를 그대로 쓰고, buildShortformQueue 로 다시 섞지 않는다.
  //   - BGM 은 서버가 주지 않으면 EduFeedQueue.assignBgm(serverCards, bgmList) 로 붙인다.
  //   - 예: fetch(EDU_CONFIG.API_BASE_URL + "/...").then(function (res) { return res.json(); })
  //         .then(function (serverCards) { setupViewer(EduFeedQueue.assignBgm(serverCards, BGM_LIST)); });
  //   (카드 항목 형식: { id, category, image, alt, bgm? })  이미지·BGM 경로는 ./ 상대 경로로 맞춘다.

  function openViewer() {
    // 클릭 핸들러 안에서 동기로 호출해야 BGM 자동 재생이 허용된다.
    if (viewerReady) EduReels.open();
  }
  playBtn.addEventListener("click", openViewer);
  thumbBtn.addEventListener("click", openViewer);
  playBtn.disabled = true;
  thumbBtn.disabled = true;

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
    setupViewer(prepareMockQueue(data));
  }

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 API 연동 (숏폼 카드 배열은 위 "USE_MOCK=false" TODO 참고)
    async function refresh(){try{const data=await (await fetch('./mock.json')).json();const result=await BridgeApi('feed/shortform');const cards=result.cards.map(c=>({...c,category:c.type,image:'./assets/cards/'+c.id.slice(-2)+'-'+c.type+'.png',alt:c.title}));items=cards.map(c=>({...c,description:c.summary}));renderBanner();renderList(items);renderChildren(null);setupViewer(EduFeedQueue.assignBgm(cards,data.shortform.bgm));introEl.textContent='서버 추천 콘텐츠 '+cards.length+'장';}catch(e){titleEl.textContent='추천 정보를 불러오지 못했어요.';}}
    const controls=document.createElement('section');const opt=document.createElement('input');opt.type='checkbox';opt.checked=!!window.BridgeUser?.opt;const label=document.createElement('label');label.append(opt,' 학습 지원 숏폼 수신 동의');controls.append(label);opt.onchange=async()=>{try{await BridgeApi('preference',{enabled:opt.checked});await refresh()}catch(e){opt.checked=!opt.checked;alert('동의 변경 실패')}};
    BridgeApi('config').then(c=>{if(c.USE_MOCK){const b=document.createElement('button');b.textContent='별도 합성 이력 시연 (초3)';b.onclick=async()=>{try{await BridgeApi('example',{});await refresh()}catch(e){alert('초3 및 기록 동의가 필요합니다.')}};controls.append(b)}});introEl.after(controls);refresh();return;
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
