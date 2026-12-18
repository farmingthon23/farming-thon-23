/*
 * 아이 놀이 화면 스크립트 (껍데기)
 * - 놀이 5개 목록 / 진행 n/5 / "게임 화면 자리 [추후 구현]" / 잠깐 쉬기 / 다음 놀이.
 * - 점수·등급·판정·비교 문구를 만들지 않는다. "다 했어요"를 누른 놀이 개수만 센다.
 * - 진행은 이 화면 안(메모리)에서만 센다. 저장하지 않으므로 새로고침하면 처음부터 시작한다. (실제 기록은 게임 구현 후 API 로 연결)
 * - 미로그인이어도 리다이렉트하지 않는다. 세션이 없으면 데모 아동(demo-child)으로 표시한다.
 */
(function () {
  "use strict";

  // 놀이 이름은 [ ] 자리 표시. 실제 놀이가 정해지면 이 배열만 바꾼다.
  var GAMES = [
    { id: "g01", name: "놀이 1", href: "../games/g01/index.html" },
    { id: "g02", name: "놀이 2", href: "../games/g02/index.html" },
    { id: "g03", name: "놀이 3", href: "../games/g03/index.html" },
    { id: "g04", name: "놀이 4", href: "../games/g04/index.html" },
    { id: "g05", name: "놀이 5", href: "../games/g05/index.html" },
    { id: "g06", name: "놀이 6", href: "../games/g06/index.html" },
    { id: "g07", name: "놀이 7", href: "../games/g07/index.html" },
    { id: "g08", name: "놀이 8", href: "../games/g08/index.html" },
    { id: "g09", name: "놀이 9", href: "../games/g09/index.html" },
    { id: "g10", name: "놀이 10", href: "../games/g10/index.html" }
  ];

  var screenEl = document.getElementById("play-stage-screen");
  var listEl = document.getElementById("play-list");
  var dotsEl = document.getElementById("play-progress-dots");
  var textEl = document.getElementById("play-progress-text");
  var titleEl = document.getElementById("play-stage-title");
  var statusEl = document.getElementById("play-status");
  var restPanel = document.getElementById("play-rest-panel");
  var restOpenBtn = document.getElementById("play-rest");

  var current = 0;
  var done = {};

  function doneCount() {
    return GAMES.filter(function (g) { return done[g.id]; }).length;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function renderProgress() {
    var n = doneCount();
    var label = n + "/" + GAMES.length;
    textEl.textContent = label;
    dotsEl.setAttribute("aria-label", "오늘 한 놀이 " + label);
    dotsEl.textContent = "";
    GAMES.forEach(function (g) {
      dotsEl.appendChild(el("span", "play-dot" + (done[g.id] ? " is-done" : "")));
    });
  }

  function renderList() {
    listEl.textContent = "";
    GAMES.forEach(function (game, i) {
      var li = el("li");
      var btn = el("button", "play-item" + (done[game.id] ? " is-done" : ""));
      btn.type = "button";
      btn.setAttribute("aria-current", i === current ? "true" : "false");
      btn.appendChild(el("span", "play-item__no", String(i + 1)));
      btn.appendChild(el("span", "", game.name));
      btn.appendChild(el("span", "play-item__state", done[game.id] ? "했어요" : ""));
      btn.addEventListener("click", function () { go(i); });
      li.appendChild(btn);
      listEl.appendChild(li);
    });
  }

  function render() {
    var game = GAMES[current];
    titleEl.textContent = "놀이 " + (current + 1) + " · " + game.name;

    // 이미 같은 게임이 열려 있지 않을 때만 iframe 교체 (다 했어요 클릭 시 게임 리셋 방지)
    if (screenEl.dataset.gameId !== game.id) {
      screenEl.dataset.gameId = game.id;
      screenEl.textContent = "";
      var frame = document.createElement("iframe");
      frame.className = "play-stage__frame";
      frame.src = game.href;
      frame.title = game.name;
      screenEl.appendChild(frame);
    }

    renderList();
    renderProgress();
  }

  function go(i) {
    current = (i + GAMES.length) % GAMES.length;
    statusEl.textContent = "";
    render();
  }

  document.getElementById("play-done").addEventListener("click", function () {
    done[GAMES[current].id] = true;
    render();
    statusEl.textContent = doneCount() === GAMES.length ? "오늘 놀이를 다 했어요. 잘했어요!" : "잘했어요!";
  });

  document.getElementById("play-next").addEventListener("click", function () { go(current + 1); });

  // 잠깐 쉬기: 안내 창을 열고, 닫으면 눌렀던 버튼으로 포커스를 돌려준다.
  restOpenBtn.addEventListener("click", function () {
    restPanel.hidden = false;
    document.getElementById("play-rest-close").focus();
  });
  function closeRest() {
    restPanel.hidden = true;
    restOpenBtn.focus();
  }
  document.getElementById("play-rest-close").addEventListener("click", closeRest);
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !restPanel.hidden) closeRest();
  });

  var child = EduSession.getChild();
  document.getElementById("play-hello").textContent = "안녕, " + child.id + "!";
  EduEventBus.emit("child:ready", { childId: child.id, at: Date.now() });

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 놀이 목록·참여 기록 API 연동
    statusEl.textContent = "API 모드는 아직 연결되지 않았습니다.";
  }
  render();
})();
