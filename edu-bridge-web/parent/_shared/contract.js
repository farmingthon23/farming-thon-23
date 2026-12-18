/*
 * feed / care 공통 데이터 키·규격 (최소 계약)
 * - feed 와 care 는 서로의 파일을 import 하지 않고, 이 파일의 규격만 공유한다.
 * - 규격을 바꿀 때는 양쪽 담당자가 함께 합의한 뒤 수정한다.
 *
 * [세션] shared/session.js 의 EduSession 를 사용한다. (feed/care 는 직접 localStorage 를 읽지 않는다)
 *   EduSession.get()  → { parent, children, activeChildId, isDemo }
 *   - 연동 세션이 없으면 데모 세션(isDemo=true, activeChildId="demo-child")을 돌려준다.
 *   - 따라서 Show Preview 로 feed/care 를 직접 열어도 리다이렉트 없이 mock.json 이 렌더링된다.
 *
 * [localStorage 키] (접두어 "edu:")  ← EduSession 이 관리
 *   edu:session           보호자·아동 연동 정보
 *   edu:child-login       아동 로그인 화면에서 입장한 아동 ID
 *
 * [EduEventBus 토픽]
 *   parent:child-changed  payload: { childId: string }
 *
 * [mock.json 최상위 규격] (각 영역 자체 파일, 필드는 영역에서 자유롭게 확장)
 *   { "items": [ { "id": string, "title": string, ... } ] }
 */
(function (global) {
  "use strict";

  global.ParentContract = {
    STORAGE_KEYS: {
      SESSION: "edu:session",
      CHILD_LOGIN: "edu:child-login"
    },
    EVENTS: {
      CHILD_CHANGED: "parent:child-changed"
    }
  };
})(window);
