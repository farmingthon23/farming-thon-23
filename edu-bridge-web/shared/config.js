/*
 * 공통 설정 (전역 EDU_CONFIG)
 * - 공개 가능한 값만 둔다. API 키·비밀번호 금지.
 * - USE_MOCK = true  : 각 영역의 mock.json 사용
 * - USE_MOCK = false : API_BASE_URL 의 백엔드 호출
 */
(function (global) {
  "use strict";

  global.EDU_CONFIG = {
    API_BASE_URL: location.origin,
    USE_MOCK: false,
    CHILD_DEMO: new URLSearchParams(location.search).get("demo") === "1" && /^\/child\/(play\/index\.html|games\/g(?:0[1-9]|10)\/index\.html)$/.test(location.pathname)
  };
})(window);
