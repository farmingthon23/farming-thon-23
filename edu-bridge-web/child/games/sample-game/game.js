/* 게임 템플릿 껍데기: 시작 버튼 → 이벤트 발행 + 화면 출력 */
(function () {
  "use strict";

  var GAME_ID = "sample-game";
  var output = document.getElementById("game-output");

  document.getElementById("game-start").addEventListener("click", function () {
    EduEventBus.emit("game:start", { gameId: GAME_ID });
    output.textContent = "게임이 시작되었습니다. (여기에 게임 로직 구현)";
  });
})();
