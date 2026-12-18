/*
 * 보호자 공통 UI 주입 (E안): 기관띠 + 헤더 / footer / 모바일 하단 탭바.  ← 1번만 만들고 모든 보호자 화면이 재사용한다.
 * 사용: 페이지에서 shared/session.js 다음에 로드한다. (스타일: parent/_shared/parent-shell.css, 토큰: shared/common.css)
 *   <body class="e-body" data-e-root="../../" data-parent-tab="feed|map|support|care|faq">
 *   - data-e-root     : 현재 페이지에서 edu-bridge-web 루트까지의 상대 경로. (parent/xxx/ 는 "../../", auth/ 는 "../")
 *   - data-parent-tab : 현재 메뉴 강조 + 모바일 탭바 표시. 값이 탭이 아니면(예: "signup") 탭바 없이 상단·하단만 붙는다.
 * 미로그인이어도 리다이렉트하지 않는다. EduSession.get() 이 데모 세션(demo-child)을 돌려준다.
 * 서비스명·기관 로고·정책 링크는 [ ] 자리 표시다. 실제 값은 확정되면 이 파일 상단 상수만 바꾼다.
 */
(function () {
  "use strict";

  var SERVICE_NAME = "[서비스명]";
  var ORG_STRIP_TEXT = "[기관명] 연계 안내";
  var ROOT = document.body.getAttribute("data-e-root") || "../../";
  var CURRENT = document.body.getAttribute("data-parent-tab") || "";

  var MENU = [
    { id: "intro", label: "서비스 소개", href: ROOT + "index.html" },
    { id: "map", label: "우리 동네 교육기관", href: ROOT + "parent/map/index.html" },
    { id: "support", label: "지원 제도 안내", href: ROOT + "parent/support/index.html" },
    { id: "faq", label: "자주 묻는 질문", href: ROOT + "parent/faq/index.html" }
  ];
  var TABS = [
    { id: "feed", label: "피드", href: ROOT + "parent/feed/index.html" },
    { id: "map", label: "지도", href: ROOT + "parent/map/index.html" },
    { id: "support", label: "지원", href: ROOT + "parent/support/index.html" },
    { id: "care", label: "리포트", href: ROOT + "parent/care/index.html" }
  ];
  var FOOTER_LINKS = ["개인정보처리방침", "아동 개인정보 보호 정책", "이용약관", "데이터 출처"];

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function link(href, text, className) {
    var a = el("a", className, text);
    a.href = href;
    return a;
  }

  function wrap(extraClass) {
    return el("div", "e-wrap " + (extraClass || ""));
  }

  document.body.classList.add("e-body");

  var session = window.EduSession ? window.EduSession.get() : null;
  var greeting = session && !session.isDemo ? session.parent.nickname + " 보호자님" : "○○ 보호자님";
  var savedCount = window.EduSession ? window.EduSession.getSaved().length : 0;

  // ── 상단: 기관띠 h48 + 헤더 h80 ──────────────────────────────
  var top = el("div", "e-top");

  var strip = el("div", "e-top-strip");
  var stripIn = wrap("e-top-strip__in");
  stripIn.appendChild(el("span", "e-top-strip__logo", "[기관 로고]"));
  stripIn.appendChild(el("span", "", ORG_STRIP_TEXT));
  strip.appendChild(stripIn);
  top.appendChild(strip);

  var header = el("header", "e-hdr");
  var hdrIn = wrap("e-hdr__in");
  hdrIn.appendChild(link(ROOT + "parent/feed/index.html", SERVICE_NAME, "e-hdr__brand"));

  var nav = el("nav");
  nav.setAttribute("aria-label", "주요 메뉴");
  nav.style.flex = "1";
  var menu = el("ul", "e-hdr__menu");
  MENU.forEach(function (item) {
    var li = el("li");
    var a = link(item.href, item.label);
    if (item.id === CURRENT) a.setAttribute("aria-current", "page");
    li.appendChild(a);
    menu.appendChild(li);
  });
  nav.appendChild(menu);
  hdrIn.appendChild(nav);

  var user = el("div", "e-hdr__user");
  var saved = link(ROOT + "parent/support/index.html#saved", "", "e-hdr__saved");
  saved.appendChild(el("span", "e-hdr__saved-text", "저장함"));
  saved.appendChild(el("span", "e-tag e-tag--yellow", String(savedCount)));
  saved.setAttribute("aria-label", "저장함 " + savedCount + "개");
  user.appendChild(saved);
  user.appendChild(el("span", "e-hdr__name", greeting));
  // 데모 세션(demo-child)일 때만 "데모 모드" 작은 배지를 이름 옆에 표시한다. 가입한 세션에서는 표시하지 않는다.
  if (session && session.isDemo) {
    var demoBadge = el("span", "e-tag e-tag--yellow", "데모 모드");
    demoBadge.setAttribute("title", "저장된 가입 정보 없이 데모 데이터로 보고 있어요.");
    user.appendChild(demoBadge);
  }

  var logout = el("button", "e-hdr__logout", "로그아웃");
  logout.type = "button";
  logout.addEventListener("click", function () {
    // 모의 로그아웃: 저장된 세션을 지우고(EduSession.reset) 시작 페이지로 돌아간다.
    if (window.EduSession) window.EduSession.reset();
    location.href = ROOT + "index.html";
  });
  user.appendChild(logout);
  hdrIn.appendChild(user);
  header.appendChild(hdrIn);
  top.appendChild(header);

  document.body.insertBefore(top, document.body.firstChild);

  // ── 하단: 어두운 footer ──────────────────────────────────────
  var footer = el("footer", "e-ftr e-on-dark");
  var ftrIn = wrap("e-ftr__in");
  var links = el("ul", "e-ftr__links");
  FOOTER_LINKS.forEach(function (label) {
    var li = el("li");
    // 정책 문서 페이지는 아직 없다. [추후 연결] 자리이므로 이동하지 않는다.
    var a = link("#", label);
    a.addEventListener("click", function (event) { event.preventDefault(); });
    li.appendChild(a);
    links.appendChild(li);
  });
  ftrIn.appendChild(links);
  ftrIn.appendChild(el("p", "e-ftr__note", "[서비스명] · 각 문서 링크는 [추후 연결]입니다. 진단·등급·점수를 제공하지 않으며, 지역 교육·지원 정보를 안내하는 참고용 서비스입니다."));
  footer.appendChild(ftrIn);
  document.body.appendChild(footer);

  // ── 모바일(<768): 하단 탭바 피드/지도/지원/리포트 ─────────────
  var isTabPage = TABS.some(function (tab) { return tab.id === CURRENT; });
  if (isTabPage) {
    document.body.classList.add("e-has-tabbar");
    var tabbar = el("nav", "e-tabbar");
    tabbar.setAttribute("aria-label", "하단 탭");
    TABS.forEach(function (tab) {
      var a = link(tab.href, tab.label);
      if (tab.id === CURRENT) a.setAttribute("aria-current", "page");
      tabbar.appendChild(a);
    });
    document.body.appendChild(tabbar);
  }
})();
