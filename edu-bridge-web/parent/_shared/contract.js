/*
 * feed / care 공통 데이터 키·규격 (최소 계약)
 * - feed 와 care 는 서로의 파일을 import 하지 않고, 이 파일의 규격만 공유한다.
 * - 규격을 바꿀 때는 양쪽 담당자가 함께 합의한 뒤 수정한다.
 *
 * [세션] shared/session.js 의 EduSession 를 사용한다. (feed/care 는 직접 localStorage 를 읽지 않는다)
 *   EduSession.get()  → { parent, children, activeChildId, childGrade, consentSigned,
 *                         consentSignedAt, hasSupportFilter, isDemo }
 *   - parent          { nickname, region(거주 지역 시·군·구) }
 *   - children        [{ id, name, grade }]  grade = 1~6 (초1~초6)
 *   - childGrade      활성 아동의 학년(1~6). 데모 세션 기본값 3. 이전 세션 등 값이 없으면 null.
 *   - consentSigned   법정대리인 동의 여부(boolean), consentSignedAt 은 동의 시각(ISO 8601 문자열 또는 null)
 *   - hasSupportFilter 지원 제도 추천 선택 여부(boolean). 선택 항목 원문(supportTags)은 제공하지 않는다.
 *   - 연동 세션이 없으면 데모 세션(isDemo=true, activeChildId="demo-child", childGrade=3)을 돌려준다.
 *   - 따라서 Show Preview 로 feed/care 를 직접 열어도 리다이렉트 없이 mock.json 이 렌더링된다.
 *
 * [민감 정보 원칙]
 *   - 주민번호·생년월일은 받지 않는다. 학년(childGrade)만 코호트 매핑에 쓴다.
 *   - supportTags 원문과 점수·등급은 localStorage 에 저장하지 않는다. (USE_MOCK=true 에서는 hasSupportFilter 만 저장)
 *   - USE_MOCK=false 에서는 supportTags 를 서버(POST /api/v1/auth/parent-signup)로만 보내고, 서버가 암호화해 보관한다.
 *   - feed/care 는 supportTags 를 읽지 않으며, 필요하면 hasSupportFilter 또는 서버 응답만 사용한다.
 *
 * [localStorage 키] (접두어 "edu:")  ← EduSession 이 관리
 *   edu:session           보호자·아동 연동 정보
 *                         { parent, children, activeChildId, consentSigned, consentSignedAt, hasSupportFilter }
 *   edu:child-login       아동 로그인 화면에서 입장한 아동 ID
 *   edu:saved             저장함. 기관·지원 제도 id 문자열 배열만 보관 (EduSession.getSaved / toggleSaved / isSaved)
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
