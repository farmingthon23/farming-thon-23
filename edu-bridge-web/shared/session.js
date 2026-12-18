/*
 * 보호자·아동 연동 세션 헬퍼 (전역 EduSession)
 * - 지금은 USE_MOCK 모드 전용으로 localStorage 에 저장한다. (비밀번호·토큰은 저장하지 않는다)
 * - 저장된 세션이 없으면 "데모 세션"을 대신 돌려준다. → 어느 화면을 직접 열어도
 *   (VS Code Show Preview 포함) 로그인 페이지로 강제 이동하지 않고 바로 렌더링된다.
 * - 백엔드 연동 시 이 파일의 get / registerParent / loginChild 내부만 API 호출로 교체한다.
 *
 * 저장 키
 *   edu:session      { parent: {nickname, region}, children: [{id, name}], activeChildId }
 *   edu:child-login  아동 로그인 화면에서 입장한 아동 아이디 (string)
 */
(function (global) {
  "use strict";

  var KEYS = {
    SESSION: "edu:session",
    CHILD_LOGIN: "edu:child-login"
  };
  var DEMO_CHILD_ID = "demo-child";
  var ID_PATTERN = /^[a-z0-9-]{3,20}$/;
  var ID_RULE_MESSAGE = "아동 아이디는 영문 소문자·숫자·하이픈(-) 3~20자로 입력하세요.";

  function demoSession() {
    return {
      parent: { nickname: "테스트 보호자", region: "서울" },
      children: [{ id: DEMO_CHILD_ID, name: "데모 아동" }],
      activeChildId: DEMO_CHILD_ID,
      isDemo: true
    };
  }

  function readRaw(key) {
    try {
      return global.localStorage.getItem(key);
    } catch (err) {
      return null;
    }
  }

  function writeRaw(key, value) {
    try {
      global.localStorage.setItem(key, value);
      return true;
    } catch (err) {
      return false;
    }
  }

  function readJson(key) {
    try {
      return JSON.parse(readRaw(key));
    } catch (err) {
      return null;
    }
  }

  function normalizeId(value) {
    return String(value || "").trim().toLowerCase();
  }

  function fail(message) {
    return { ok: false, error: message };
  }

  /** 현재 보호자 세션. 저장된 값이 없거나 형식이 올바르지 않으면 데모 세션. */
  function get() {
    var s = readJson(KEYS.SESSION);
    if (!s || !s.parent || !s.parent.nickname || !Array.isArray(s.children)) return demoSession();

    var children = s.children.filter(function (c) {
      return c && typeof c.id === "string" && c.id;
    });
    if (!children.length) return demoSession();

    var active = children.some(function (c) { return c.id === s.activeChildId; })
      ? s.activeChildId
      : children[0].id;

    return { parent: s.parent, children: children, activeChildId: active, isDemo: false };
  }

  /** 아동 화면의 현재 아동. 아동 로그인 기록 → 보호자 세션의 활성 아동 → 데모 순. */
  function getChild() {
    var loginId = readRaw(KEYS.CHILD_LOGIN);
    if (loginId) return { id: loginId, isDemo: loginId === DEMO_CHILD_ID };
    var s = get();
    return { id: s.activeChildId, isDemo: s.isDemo };
  }

  global.EduSession = {
    KEYS: KEYS,
    DEMO_CHILD_ID: DEMO_CHILD_ID,
    get: get,
    getChild: getChild
  };

  /** 보호자 가입 + 아동 아이디 등록·연동 (mock). 성공 시 {ok:true, childId}. */
  global.EduSession.registerParent = function (parent, child) {
    var nickname = String((parent && parent.nickname) || "").trim();
    var region = String((parent && parent.region) || "").trim();
    var childId = normalizeId(child && child.id);
    var childName = String((child && child.name) || "").trim();

    if (!nickname || nickname.length > 20) return fail("보호자 닉네임을 1~20자로 입력하세요.");
    if (!ID_PATTERN.test(childId)) return fail(ID_RULE_MESSAGE);
    if (childId === DEMO_CHILD_ID) return fail(DEMO_CHILD_ID + " 는 데모용 예약 아이디입니다. 다른 아이디를 사용하세요.");

    var prev = readJson(KEYS.SESSION);
    var children = prev && Array.isArray(prev.children)
      ? prev.children.filter(function (c) { return c && c.id && c.id !== childId; })
      : [];
    children.push({ id: childId, name: childName });

    var saved = writeRaw(KEYS.SESSION, JSON.stringify({
      parent: { nickname: nickname, region: region },
      children: children,
      activeChildId: childId
    }));
    return saved ? { ok: true, childId: childId } : fail("브라우저 저장소를 사용할 수 없습니다.");
  };

  /** 아동 로그인 (mock). 보호자가 등록한 아이디 또는 데모 아이디만 허용. */
  global.EduSession.loginChild = function (id) {
    var childId = normalizeId(id);
    if (!ID_PATTERN.test(childId)) return fail(ID_RULE_MESSAGE);

    var registered = get().children.some(function (c) { return c.id === childId; });
    if (!registered && childId !== DEMO_CHILD_ID) {
      return fail("등록되지 않은 아이디예요. 보호자 가입·연동을 먼저 하거나 데모 아이디로 입장하세요.");
    }
    return writeRaw(KEYS.CHILD_LOGIN, childId)
      ? { ok: true, childId: childId }
      : fail("브라우저 저장소를 사용할 수 없습니다.");
  };

  /** 디버깅용: 저장된 세션을 모두 지워 데모 세션으로 되돌린다. (콘솔에서 EduSession.reset()) */
  global.EduSession.reset = function () {
    try {
      global.localStorage.removeItem(KEYS.SESSION);
      global.localStorage.removeItem(KEYS.CHILD_LOGIN);
    } catch (err) { /* 무시 */ }
  };

  /** 아동용 아이디 후보 생성 (예: kid-a7k2). 보안 토큰이 아니라 단순 식별자. */
  global.EduSession.generateChildId = function () {
    var chars = "abcdefghjkmnpqrstuvwxyz23456789";
    var out = "kid-";
    for (var i = 0; i < 4; i++) out += chars.charAt(Math.floor(Math.random() * chars.length));
    return out;
  };

  /**
   * 페이지 맨 위에 가벼운 상태 바를 넣는다. (스타일: common.css 의 .session-bar-*)
   * opts: { role: "parent" | "child", links: [{ label, href }] }  ← href 는 호출 페이지 기준 상대 경로
   */
  global.EduSession.renderBar = function (opts) {
    var role = (opts && opts.role) || "parent";
    var links = (opts && opts.links) || [];
    var text;
    var isDemo;

    if (role === "child") {
      var c = getChild();
      isDemo = c.isDemo;
      text = (isDemo ? "데모 모드 · " : "") + "아동 아이디 " + c.id;
    } else {
      var s = get();
      isDemo = s.isDemo;
      text = (isDemo ? "데모 모드 · " : s.parent.nickname + " 보호자 · ") + "연동 아동 " + s.activeChildId;
    }

    var old = document.querySelector(".session-bar");
    if (old) old.parentNode.removeChild(old);

    var bar = document.createElement("div");
    bar.className = "session-bar" + (isDemo ? " is-demo" : "");

    var label = document.createElement("span");
    label.className = "session-bar-label";
    label.textContent = text;
    bar.appendChild(label);

    var wrap = document.createElement("span");
    wrap.className = "session-bar-links";
    links.forEach(function (link) {
      var a = document.createElement("a");
      a.href = link.href;
      a.textContent = link.label;
      wrap.appendChild(a);
    });
    bar.appendChild(wrap);

    document.body.insertBefore(bar, document.body.firstChild);
  };
})(window);
