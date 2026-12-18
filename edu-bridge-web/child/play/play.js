/*
 * 아이 놀이 화면 스크립트 (껍데기)
 * - 놀이 5개 목록 / 진행 n/5 / "게임 화면 자리 [추후 구현]" / 잠깐 쉬기 / 다음 놀이.
 * - 점수·등급·판정·비교 문구를 만들지 않는다. "다 했어요"를 누른 놀이 개수만 센다.
 * - 진행은 이 화면 안(메모리)에서만 센다. 저장하지 않으므로 새로고침하면 처음부터 시작한다. (실제 기록은 게임 구현 후 API 로 연결)
 * - 미로그인이어도 리다이렉트하지 않는다. 세션이 없으면 데모 아동(demo-child)으로 표시한다.
 */
(function () {
  "use strict";

  // 놀이 목록은 games/common/games-meta.js 의 EDU_GAMES 를 그대로 쓴다 (이름·영역을 한 곳에서 관리).
  var GAMES = EDU_GAMES.map(function (g) {
    return { id: g.folder, name: g.name, dom: g.dom, sticker: g.sticker, href: "../games/" + g.folder + "/index.html" };
  });

  // 영역(dom) 순서대로 묶는다: [{ dom, items: [{ game, index }] }]
  var DOMAINS = [];
  GAMES.forEach(function (game, i) {
    var last = DOMAINS[DOMAINS.length - 1];
    if (!last || last.dom !== game.dom) {
      last = { dom: game.dom, items: [] };
      DOMAINS.push(last);
    }
    last.items.push({ game: game, index: i });
  });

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
    // 몇 번 게임을 했는지와 상관없이, 완료한 개수(n)만큼 첫 칸부터 차례로 채운다.
    GAMES.forEach(function (g, i) {
      dotsEl.appendChild(el("span", "play-dot" + (i < n ? " is-done" : "")));
    });
  }

  function renderList() {
    listEl.textContent = "";
    DOMAINS.forEach(function (group) {
      var groupLi = el("li", "play-group");
      groupLi.appendChild(el("h3", "play-group__title", group.dom));
      var ul = el("ul", "play-group__items");
      group.items.forEach(function (entry) {
        var game = entry.game;
        var i = entry.index;
        var li = el("li");
        var btn = el("button", "play-item" + (done[game.id] ? " is-done" : ""));
        btn.type = "button";
        btn.setAttribute("aria-current", i === current ? "true" : "false");
        btn.appendChild(el("span", "play-item__no", String(i + 1)));
        btn.appendChild(el("span", "play-item__name", game.name));
        btn.appendChild(el("span", "play-item__state", done[game.id] ? "했어요" : ""));
        btn.addEventListener("click", function () { go(i); });
        li.appendChild(btn);
        ul.appendChild(li);
      });
      groupLi.appendChild(ul);
      listEl.appendChild(groupLi);
    });
  }

  function render() {
    var game = GAMES[current];
    titleEl.textContent = game.dom + " · " + game.name;

    // 이미 같은 게임이 열려 있지 않을 때만 iframe 교체 (다 했어요 클릭 시 게임 리셋 방지)
    if (screenEl.dataset.gameId !== game.id) {
      screenEl.dataset.gameId = game.id;
      screenEl.textContent = "";
      var frame = document.createElement("iframe");
      frame.className = "play-stage__frame";
      frame.src = game.href + (EDU_CONFIG.CHILD_DEMO ? "?demo=1" : "");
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

  // 게임(iframe)이 끝까지 진행되면 자동으로 "했어요" 체크. (games/common/adapters.js 가 postMessage 로 알려 준다)
  // 그만하기·오류로 끝난 경우(finished=false)는 체크하지 않는다.
  window.addEventListener("message", function (event) {
    var data = event.data;
    if (event.origin !== location.origin || !data || data.source !== "edu-game") return;
    var frame = screenEl.querySelector("iframe");
    if (!frame || event.source !== frame.contentWindow) return;
    // 게임 결과 화면의 "다음 놀이" 버튼
    if (data.type === "next") { go(current + 1); return; }
    if (data.type !== "game_end") return;
    if (data.status !== "completed" || !data.finished) return;
    done[screenEl.dataset.gameId] = true;
    renderList();
    renderProgress();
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

  if (EDU_CONFIG.CHILD_DEMO) {
    statusEl.textContent = "체험 모드 · 기록은 서버에 저장되지 않아요.";
    document.getElementById("play-hello").textContent = "안녕! 체험 놀이를 시작해요.";
  } else if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 놀이 목록·참여 기록 API 연동
    statusEl.textContent = "";
  }
  render();
})();
