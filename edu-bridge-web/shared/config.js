/*
 * 공통 설정 (전역 EDU_CONFIG)
 * - 공개 가능한 값만 둔다. API 키·비밀번호 금지.
 * - USE_MOCK = true  : 데모 모드. 각 영역의 mock.json 과 브라우저 저장소 사용 (GitHub Pages·Live Server 시연용)
 * - USE_MOCK = false : 서버 모드. 같은 주소의 백엔드(FastAPI /api/v1) 호출
 *
 * 모드 자동 선택
 *   github.io, Live Server(5500), 로컬 정적 서버(3000), 파일 열기 → 데모 모드
 *   그 밖의 주소(예: 백엔드 서버가 화면까지 함께 띄운 주소)      → 서버 모드
 * 직접 바꾸기: 주소 뒤에 ?mode=demo 또는 ?mode=api (이 탭에서 계속 유지, ?mode=auto 로 해제)
 */
(function (global) {
  "use strict";

  var KEY = "edu:mode";
  var mode = null;
  try {
    var q = new URLSearchParams(location.search).get("mode");
    if (q === "demo" || q === "api") sessionStorage.setItem(KEY, q);
    if (q === "auto") sessionStorage.removeItem(KEY);
    mode = sessionStorage.getItem(KEY);
  } catch (err) { /* 저장소를 못 쓰면 자동 선택 */ }

  if (mode !== "demo" && mode !== "api") {
    var host = location.hostname;
    var port = location.port;
    var isStatic = location.protocol === "file:" ||
      /\.github\.io$/.test(host) ||
      port === "5500" || port === "3000";
    mode = isStatic ? "demo" : "api";
  }

  global.EDU_CONFIG = {
    API_BASE_URL: location.origin,
    USE_MOCK: mode === "demo",
    MODE: mode,
    // 서버 모드 전용: 아동 체험(?demo=1) 화면
    CHILD_DEMO: mode === "api" && new URLSearchParams(location.search).get("demo") === "1" && /^\/child\/(play\/index\.html|games\/g(?:0[1-9]|10)\/index\.html)$/.test(location.pathname)
  };

  // 모드에 맞지 않는 입력 칸·버튼을 숨긴다.
  document.addEventListener("DOMContentLoaded", function () {
    var hide = global.EDU_CONFIG.USE_MOCK
      ? ["account-email", "account-password", "child-pin"] // 데모 모드: 서버 계정용 칸
      : ["feed-add-toggle"];                                // 서버 모드: 브라우저 저장 방식 자녀 추가
    hide.forEach(function (id) {
      var el = document.getElementById(id);
      if (!el) return;
      var box = el.closest("label") || el;
      box.hidden = true;
      box.style.display = "none";
    });
    // 서버 모드: 서버가 받는 학년은 초1~초3
    if (!global.EDU_CONFIG.USE_MOCK) {
      var grade = document.getElementById("child-grade");
      if (grade) Array.prototype.slice.call(grade.options).forEach(function (o) { if (Number(o.value) > 3) o.remove(); });
    }
  });
})(window);
