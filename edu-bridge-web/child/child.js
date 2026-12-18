/* 아동 영역 진입 스크립트 (껍데기) */
(function () {
  "use strict";

  // 미로그인이어도 리다이렉트하지 않는다. 세션이 없으면 데모 아동으로 표시한다.
  EduSession.renderBar({
    role: "child",
    links: [
      { label: "아동 입장", href: "../auth/child-login.html" },
      { label: "시작 페이지", href: "../index.html" }
    ]
  });

  var child = EduSession.getChild();
  var status = document.getElementById("child-status");
  status.textContent = "안녕, " + child.id + "! (USE_MOCK=" + EDU_CONFIG.USE_MOCK + ")";

  EduEventBus.emit("child:ready", { childId: child.id, at: Date.now() });
})();
