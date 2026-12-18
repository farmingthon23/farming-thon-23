/*
 * 보호자·아동 연동 세션 헬퍼 (전역 EduSession)
 * - 지금은 USE_MOCK 모드 전용으로 localStorage 에 저장한다. (비밀번호·토큰은 저장하지 않는다)
 * - 저장된 세션이 없으면 "데모 세션"을 대신 돌려준다. → 어느 화면을 직접 열어도
 *   (VS Code Show Preview 포함) 로그인 페이지로 강제 이동하지 않고 바로 렌더링된다.
 * - 백엔드 연동 시 이 파일의 get / registerParent / loginChild 내부만 API 호출로 교체한다.
 *
 * 저장 키
 *   edu:session      {
 *                      parent: {nickname, region},          region = 거주 지역(시·군·구)
 *                      children: [{id, name, grade}],       grade = 학년 숫자 1~6 (초1~초6, 생년월일·주민번호는 받지 않음)
 *                      activeChildId,
 *                      consentSigned,                       법정대리인 동의 여부 (boolean)
 *                      consentSignedAt,                     동의 시각 (ISO 8601 문자열)
 *                      hasSupportFilter                     지원 제도 추천 선택 여부 (boolean 만 저장)
 *                    }
 *   edu:child-login  아동 로그인 화면에서 입장한 아동 아이디 (string)
 *
 * EduSession.get() 반환: { parent, children, activeChildId, childGrade, consentSigned,
 *                          consentSignedAt, hasSupportFilter, isDemo }
 *   - childGrade 는 활성 아동의 학년이다. 데모 세션 기본값은 3.
 *
 * [민감 정보 원칙] supportTags(선택 체크 항목) 원문과 점수·등급은 localStorage 에 저장하지 않는다.
 *   USE_MOCK=true  → registerParent 가 supportTags 를 읽어 hasSupportFilter(boolean) 만 남기고 버린다.
 *   USE_MOCK=false → TODO: auth/parent-signup.html 의 안내대로 서버(FastAPI)로만 전송한다.
 *                    브라우저에는 저장하지 않으며, 서버가 암호화해 Supabase 에 보관한다.
 */
(function (global) {
  "use strict";

  var KEYS = {
    SESSION: "edu:session",
    CHILD_LOGIN: "edu:child-login",
    SAVED: "edu:saved"
  };
  var DEMO_CHILD_ID = "demo-child";
  var ID_PATTERN = /^[a-z0-9-]{3,20}$/;
  var ID_RULE_MESSAGE = "아동 아이디는 영문 소문자·숫자·하이픈(-) 3~20자로 입력하세요.";
  var DEMO_CHILD_GRADE = 3;
  // supportTags 허용 값. 값 자체는 어디에도 저장하지 않고, 하나라도 유효하면 hasSupportFilter=true 로만 기록한다.
  var SUPPORT_TAG_IDS = ["edu-benefit", "care-gap", "mentoring"];

  function demoSession() {
    return {
      parent: { nickname: "테스트 보호자", region: "서울" },
      children: [{ id: DEMO_CHILD_ID, name: "데모 아동", grade: DEMO_CHILD_GRADE }],
      activeChildId: DEMO_CHILD_ID,
      childGrade: DEMO_CHILD_GRADE,
      consentSigned: false,
      consentSignedAt: null,
      hasSupportFilter: false,
      isDemo: true
    };
  }

  function isGrade(value) {
    return typeof value === "number" && value >= 1 && value <= 6 && Math.floor(value) === value;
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
    if (EDU_CONFIG.CHILD_DEMO) return demoSession();
    if (!EDU_CONFIG.USE_MOCK) { if (BridgePublicPage() && (!window.BridgeUser || BridgeUser.role !== "parent")) return {parent:{nickname:"",region:""},children:[],activeChildId:null,childGrade:null,consentSigned:false,isDemo:false,isGuest:true}; if (!window.BridgeSession) throw Error("인증 필요"); return window.BridgeSession; }
    var s = readJson(KEYS.SESSION);
    if (!s || !s.parent || !s.parent.nickname || !Array.isArray(s.children)) return demoSession();

    var children = s.children.filter(function (c) {
      return c && typeof c.id === "string" && c.id;
    });
    if (!children.length) return demoSession();

    var active = children.some(function (c) { return c.id === s.activeChildId; })
      ? s.activeChildId
      : children[0].id;

    var activeChild = children.filter(function (c) { return c.id === active; })[0];

    return {
      parent: s.parent,
      children: children,
      activeChildId: active,
      // 이전 버전에서 저장된 세션처럼 학년이 없으면 null (데모 세션만 기본값 3).
      childGrade: isGrade(activeChild.grade) ? activeChild.grade : null,
      consentSigned: s.consentSigned === true,
      consentSignedAt: typeof s.consentSignedAt === "string" ? s.consentSignedAt : null,
      hasSupportFilter: s.hasSupportFilter === true,
      isDemo: false
    };
  }

  /** 아동 화면의 현재 아동. 아동 로그인 기록 → 보호자 세션의 활성 아동 → 데모 순. */
  function getChild() {
    if (EDU_CONFIG.CHILD_DEMO) return {id:DEMO_CHILD_ID,isDemo:true};
    if (!EDU_CONFIG.USE_MOCK) { if (!window.BridgeUser || BridgeUser.role!=="child") throw Error("아동 인증 필요"); return {id:BridgeSession.activeChildId,isDemo:false}; }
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

  /**
   * 보호자 가입 + 아동 아이디 등록·연동 (mock). 성공 시 {ok:true, childId}.
   * parent: { nickname, region, consentSigned, consentSignedAt?, supportTags? }
   * child : { id, name?, childGrade }   childGrade = 1~6 (초1~초6)
   * supportTags 는 hasSupportFilter(boolean) 계산에만 쓰고 저장하지 않는다.
   */
  global.EduSession.registerParent = function (parent, child) {
    if (!EDU_CONFIG.USE_MOCK) return fail("서버 가입 화면을 사용하세요.");
    var nickname = String((parent && parent.nickname) || "").trim();
    var region = String((parent && parent.region) || "").trim();
    var childId = normalizeId(child && child.id);
    var childName = String((child && child.name) || "").trim();
    var childGrade = Number(child && child.childGrade);

    if (!nickname || nickname.length > 20) return fail("보호자 닉네임을 1~20자로 입력하세요.");
    if (!region || region.length > 30) return fail("거주 지역(시·군·구)을 입력하세요.");
    if (!ID_PATTERN.test(childId)) return fail(ID_RULE_MESSAGE);
    if (childId === DEMO_CHILD_ID) return fail(DEMO_CHILD_ID + " 는 데모용 예약 아이디입니다. 다른 아이디를 사용하세요.");
    if (!isGrade(childGrade)) return fail("아이의 학년(초1~초6)을 선택하세요.");
    if (!parent || parent.consentSigned !== true) return fail("법정대리인 동의가 필요합니다.");

    var consentSignedAt = String(parent.consentSignedAt || "");
    if (!consentSignedAt) consentSignedAt = new Date().toISOString();
    if (isNaN(Date.parse(consentSignedAt))) return fail("동의 시각 형식이 올바르지 않습니다.");

    // 원문(supportTags)은 여기서 버리고 boolean 만 남긴다.
    var hasSupportFilter = Array.isArray(parent.supportTags) && parent.supportTags.some(function (tag) {
      return SUPPORT_TAG_IDS.indexOf(tag) !== -1;
    });

    var prev = readJson(KEYS.SESSION);
    var children = prev && Array.isArray(prev.children)
      ? prev.children.filter(function (c) { return c && c.id && c.id !== childId; })
      : [];
    children.push({ id: childId, name: childName, grade: childGrade });

    var saved = writeRaw(KEYS.SESSION, JSON.stringify({
      parent: { nickname: nickname, region: region },
      children: children,
      activeChildId: childId,
      consentSigned: true,
      consentSignedAt: consentSignedAt,
      hasSupportFilter: hasSupportFilter
    }));
    return saved ? { ok: true, childId: childId } : fail("브라우저 저장소를 사용할 수 없습니다.");
  };

  /**
   * 자녀 추가 (mock). 가입한 보호자 세션에 아이를 한 명 더 연결한다. 성공 시 {ok:true, childId}.
   * child : { id, name?, childGrade }  최대 5명. 백엔드 연동 시 POST 로 교체한다.
   */
  global.EduSession.addChild = function (child) {
    if (!EDU_CONFIG.USE_MOCK) return fail("서버 모드에서는 보호자 가입 화면에서 아이를 연결하세요.");
    var childId = normalizeId(child && child.id);
    var childName = String((child && child.name) || "").trim();
    var childGrade = Number(child && child.childGrade);

    if (!ID_PATTERN.test(childId)) return fail(ID_RULE_MESSAGE);
    if (childId === DEMO_CHILD_ID) return fail(DEMO_CHILD_ID + " 는 데모용 예약 아이디입니다. 다른 아이디를 사용하세요.");
    if (childName.length > 20) return fail("아이 이름은 20자 이내로 입력하세요.");
    if (!isGrade(childGrade)) return fail("아이의 학년(초1~초6)을 선택하세요.");

    var cur = get();
    if (cur.children.length >= 5) return fail("자녀는 최대 5명까지 연결할 수 있어요.");
    if (cur.children.some(function (c) { return c.id === childId; })) return fail("이미 연결된 아이디예요. 다른 아이디를 사용하세요.");

    var children = cur.children.map(function (c) { return { id: c.id, name: c.name || "", grade: c.grade }; });
    children.push({ id: childId, name: childName, grade: childGrade });

    var saved = writeRaw(KEYS.SESSION, JSON.stringify({
      parent: { nickname: cur.parent.nickname, region: cur.parent.region },
      children: children,
      activeChildId: childId,
      consentSigned: cur.consentSigned,
      consentSignedAt: cur.consentSignedAt,
      hasSupportFilter: cur.hasSupportFilter
    }));
    return saved ? { ok: true, childId: childId } : fail("브라우저 저장소를 사용할 수 없습니다.");
  };

  /** 아동 로그인 (mock). 보호자가 등록한 아이디 또는 데모 아이디만 허용. */
  global.EduSession.loginChild = function (id) {
    if (!EDU_CONFIG.USE_MOCK) return fail("서버 로그인 화면을 사용하세요.");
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
    if (!EDU_CONFIG.USE_MOCK) { try { BridgeSync("logout",{}); } catch(e) { alert("로그아웃 실패"); throw e; } }
    try {
      global.localStorage.removeItem(KEYS.SESSION);
      global.localStorage.removeItem(KEYS.CHILD_LOGIN);
      global.localStorage.removeItem(KEYS.SAVED);
    } catch (err) { /* 무시 */ }
  };

  /** 저장함: 기관·지원 제도의 id 문자열 목록만 보관한다. (개인 정보·선택 항목 원문 없음) */
  global.EduSession.getSaved = function () {
    if (!EDU_CONFIG.USE_MOCK) return window.BridgeUser && BridgeUser.role === "parent" ? (window.BridgeSaved || []) : [];
    var list = readJson(KEYS.SAVED);
    return Array.isArray(list)
      ? list.filter(function (v) { return typeof v === "string" && v; })
      : [];
  };

  /** id 를 저장함에 넣거나 뺀다. 반환: 토글 후 저장 여부(boolean). */
  global.EduSession.toggleSaved = function (id) {
    var key = String(id || "");
    if (!key) return false;
    var list = global.EduSession.getSaved();
    if (!EDU_CONFIG.USE_MOCK) { if (!window.BridgeUser || BridgeUser.role !== "parent") { location.href="/auth/parent-login.html"; return false; } try { window.BridgeSaved=BridgeSync("auth/saved",{id:key}).ids; return BridgeSaved.includes(key); } catch(e) { alert("저장하지 못했어요."); return list.includes(key); } }
    var idx = list.indexOf(key);
    if (idx === -1) list.push(key);
    else list.splice(idx, 1);
    writeRaw(KEYS.SAVED, JSON.stringify(list));
    return idx === -1;
  };

  global.EduSession.isSaved = function (id) {
    return global.EduSession.getSaved().indexOf(String(id || "")) !== -1;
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

function BridgePublicPage(){return ["/about.html","/parent/map/index.html","/parent/support/index.html","/parent/support/detail.html","/parent/faq/index.html"].includes(location.pathname)}
function BridgeSync(path,data){const x=new XMLHttpRequest();x.open(data===undefined?'GET':'POST','/api/v1/'+path,false);x.setRequestHeader('X-Bridge','09');x.setRequestHeader('Content-Type','application/json');x.send(data===undefined?null:JSON.stringify(data));if(x.status!==200)throw Error('request');return JSON.parse(x.responseText)}
async function BridgeApi(path,data){const r=await fetch('/api/v1/'+path,{method:data===undefined?'GET':'POST',headers:{'X-Bridge':'09','Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data),cache:'no-store'});if(!r.ok){const e=Error('request');e.status=r.status;throw e;}return r.json()}
if(!EDU_CONFIG.USE_MOCK && !EDU_CONFIG.CHILD_DEMO){try{const u=BridgeSync('auth/session');window.BridgeUser=u;window.BridgeSession={parent:{nickname:u.nickname||'',region:u.region||''},children:[{id:u.child,name:u.childName||'',grade:u.grade}],activeChildId:u.child,childGrade:u.grade,consentSigned:u.consent,consentSignedAt:u.consentSignedAt,hasSupportFilter:!!u.hasSupportFilter,isDemo:false};if(u.role==='parent')window.BridgeSaved=BridgeSync('auth/saved').ids}catch(e){if(!BridgePublicPage() && /^\/(child|parent)\//.test(location.pathname))location.replace('/auth/'+(location.pathname.startsWith('/child')?'child':'parent')+'-login.html')}}
