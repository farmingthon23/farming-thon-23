/*
 * 보호자 공통 UI 주입: 상단 세션 상태 바 + 하단 탭.
 * 사용: 각 페이지 body 끝에서 (shared/session.js 다음에) 로드하고,
 *       <body data-parent-tab="feed|care"> 로 현재 탭을 지정한다.
 * 경로는 feed/care 가 같은 깊이(parent/feed, parent/care)라는 전제의 상대 경로다.
 * 스타일은 파일 수 절약을 위해 이 파일에서 직접 주입한다. (접두어: parent-nav-*)
 */
(function () {
  "use strict";

  var TABS = [
    { id: "feed", label: "메인", href: "../feed/index.html" },
    { id: "care", label: "케어", href: "../care/index.html" },
    { id: "home", label: "시작", href: "../../index.html" }
  ];

  // 상단 상태 바: 연동 아동 아이디(또는 데모 모드) + 가입·연동 / 시작 페이지 링크.
  // 미로그인이어도 리다이렉트하지 않고 데모 세션으로 표시한다.
  if (window.EduSession) {
    window.EduSession.renderBar({
      role: "parent",
      links: [
        { label: "가입·연동", href: "../../auth/parent-signup.html" },
        { label: "시작 페이지", href: "../../index.html" }
      ]
    });
  }

  var style = document.createElement("style");
  style.textContent =
    ".parent-nav{position:fixed;left:0;right:0;bottom:0;display:flex;" +
    "background:var(--color-surface,#fff);border-top:1px solid var(--color-border,#e5e7eb);z-index:100}" +
    ".parent-nav-item{flex:1;padding:14px 0;text-align:center;color:var(--color-text-muted,#6b7280)}" +
    ".parent-nav-item.is-active{color:var(--color-primary,#4f7cff);font-weight:700}" +
    "body{padding-bottom:56px}";
  document.head.appendChild(style);

  var current = document.body.getAttribute("data-parent-tab");
  var nav = document.createElement("nav");
  nav.className = "parent-nav";

  TABS.forEach(function (tab) {
    var a = document.createElement("a");
    a.className = "parent-nav-item" + (tab.id === current ? " is-active" : "");
    a.href = tab.href;
    a.textContent = tab.label;
    nav.appendChild(a);
  });

  document.body.appendChild(nav);
})();
