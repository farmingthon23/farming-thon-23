/*
 * 보호자 케어: 코칭 · 성장 기록 · 추천 기관 카드 3장.
 * - 서버 모드: STEP09 /api/v1/report(놀이 관찰값)와 /api/v1/feed/shortform(서버 추천 순서)을 사용한다.
 * - 데모 모드: 브라우저의 놀이 진행 기록, 없으면 mock.json 예시 값을 쓴다(화면에 '예시' 표시).
 * - 진단·점수·등급·또래 비교 문구를 만들지 않는다. 기관 추천은 돌봄·학습 상담 창구로만 한정한다.
 */
(function () {
  "use strict";

  var list = document.getElementById("care-list");
  var ROOT = "../../";

  // 놀이 기록만으로 추천하지 않는 기관(전문가 판단이 필요한 곳, 소득·장애 기준 기관)은 제외한다.
  var EXCLUDE_CATEGORY = ["병원", "특수학교", "특수교육지원센터"];
  var EXCLUDE_NAME = /드림스타트|장애|평생교육/;
  var REASON = {
    "교육지원청": "학습 방법을 함께 상담할 수 있는 창구",
    "키움센터": "방과 후 돌봄과 놀이 활동",
    "지역아동센터": "동네에서 이용하는 방과 후 돌봄·학습",
    "특화기관": "서울시 아동 학습·성장 지원"
  };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function soft(t) { return window.MapLabels ? MapLabels.soften(t || "") : (t || ""); }
  function num(v) { return typeof v === "number" && isFinite(v) ? v : null; }

  function card(title, badge) {
    var li = el("li", "care-card");
    var head = el("p", "care-card-title", title);
    if (badge) head.appendChild(el("span", "care-badge", badge));
    li.appendChild(head);
    list.appendChild(li);
    return li;
  }

  // ── 1) 코칭: 놀이 중 힌트를 보고 스스로 해결한 순간 ─────────────
  function coachingCard(r, badge, name) {
    var li = card("코칭 기록", badge);
    var hint = num(r.hintResolved);
    if (hint === null) {
      li.appendChild(el("p", "e-muted", "놀이 기록이 쌓이면 아이가 도움을 받아 해낸 순간을 알려 드려요."));
    } else if (hint > 0) {
      li.appendChild(el("p", "care-big", "힌트를 보고 스스로 해결한 순간 " + hint + "번"));
      li.appendChild(el("p", "e-muted", "막혔을 때 도움을 받아 끝까지 해냈어요."));
    } else {
      li.appendChild(el("p", "care-big", "도움 없이 차근차근 진행했어요"));
    }
    li.appendChild(el("p", "care-tip", "이렇게 말해 보세요: \"어떻게 해냈어? 방법을 알려 줄래?\""));
    basis(li, "놀이 문항 중 힌트를 본 뒤 맞힌 문항 수 (STEP09 분석값 hintResolved)");
  }

  function basis(li, text) { li.appendChild(el("p", "care-basis", "판단 근거 · " + text)); }

  // 놀이 단계(1~10)를 부담 없는 말로 바꾼다. 또래 비교·등급 표현은 쓰지 않는다.
  var MAX_LEVEL = 10;
  function stageText(level) {
    if (level <= 3) return "기초를 차근차근 다지는 단계";
    if (level <= 6) return "익숙해지며 넓혀 가는 단계";
    return "어려운 문제에 도전하는 단계";
  }
  // 상담 권유: 서버가 반복 관찰 신호를 줄 때만. 판정·병명 없이 '다음 행동'만 안내한다.
  function consultCard(c, insts, region) {
    var li = el("li", "care-card care-card--consult");
    var head = el("p", "care-card-title", "함께 살펴보면 좋아요");
    if (c.badge) head.appendChild(el("span", "care-badge", c.badge));
    li.appendChild(head);
    li.appendChild(el("p", "care-big", "놀이에서 비슷한 부분을 여러 번 어려워했어요"));
    li.appendChild(el("p", "e-muted", "아이에게 잘 맞는 공부 방법을 찾을 수 있도록, 가까운 학습 상담 창구에서 한 번 이야기 나눠 보시면 좋아요. 무엇이 문제라는 뜻이 아니라, 도움을 받으면 더 편하게 배울 수 있는지 알아보는 과정이에요."));
    var office = insts.filter(function (x) { return x.category === "교육지원청" && x.district && region.indexOf(x.district) !== -1; })[0];
    if (office) {
      var box = el("p", "care-tip");
      box.appendChild(el("strong", "", soft(office.name)));
      box.appendChild(document.createTextNode(" · " + office.district + " · 담임 선생님이나 관할 교육지원청을 통해 문의할 수 있어요."));
      li.appendChild(box);
    }
    li.appendChild(el("p", "care-note", "이 안내는 진단이 아니에요. 상담 여부는 보호자가 정해요."));
    basis(li, "같은 놀이를 서로 다른 날 2번 이상 했을 때 첫 시도 오답이 반복되고(정답 70% 이하), 보조 분석도 같은 결과일 때만 보여요" + (c.source === "example" ? " · 지금은 시연용 합성 기록 기준" : ""));
    list.insertBefore(li, list.firstChild);
  }

  function track(level) {
    var wrap = el("div", "care-track");
    wrap.setAttribute("role", "img");
    wrap.setAttribute("aria-label", MAX_LEVEL + "단계 중 " + level + "단계");
    for (var i = 1; i <= MAX_LEVEL; i++) wrap.appendChild(el("span", "care-track__dot" + (i <= level ? " is-on" : "")));
    return wrap;
  }

  // ── 2) 성장 기록: 점수·등급 대신 '끝까지 한 놀이'와 '지금 놀이 단계' ─
  function reportCard(r, badge, name) {
    var li = card("성장 기록", badge);
    var done = num(r.sessionCount) || 0;
    var level = num(r.level);
    if (!done) {
      li.appendChild(el("p", "e-muted", "아직 끝까지 마친 놀이가 없어요. 아이와 함께 짧은 놀이부터 시작해 보세요."));
    } else {
      li.appendChild(el("p", "care-big", "끝까지 마친 놀이 " + done + "판"));
      if (level) {
        li.appendChild(el("p", "care-stage", "지금은 " + MAX_LEVEL + "단계 중 " + level + "단계 · " + stageText(level)));
        li.appendChild(track(level));
        var next = level < MAX_LEVEL ? "이 단계가 익숙해지면 " + (level + 1) + "단계로 자연스럽게 넘어가요." : "가장 높은 단계까지 도전하고 있어요.";
        li.appendChild(el("p", "e-muted", next + (r.recentDate ? " (최근 놀이 " + r.recentDate + ")" : "")));
      } else {
        li.appendChild(el("p", "e-muted", "꾸준히 놀이를 이어 가고 있어요."));
      }
    }
    var held = num(r.held);
    if (held) li.appendChild(el("p", "care-tip", held + "판은 기록을 한 번 더 확인하고 있어요. 아이의 실력과는 관계없어요."));
    li.appendChild(el("p", "care-note", "진단이나 평가가 아니라 놀이 참여를 정리한 기록이에요."));
    basis(li, "끝까지 마친 놀이 수(sessionCount)와 가장 최근 놀이의 단계(level, 1~10)");
  }

  // ── 3) 추천 기관: 사는 구 + 서버 추천 순서(설명·코칭 자료가 앞이면 상담 창구 우선) ─
  function pick(insts, region, coachingFirst) {
    var pool = insts.filter(function (x) {
      return EXCLUDE_CATEGORY.indexOf(x.category) === -1 && !EXCLUDE_NAME.test(x.name) && REASON[x.category];
    });
    var near = function (x) { return x.district && region.indexOf(x.district) !== -1; };
    var order = coachingFirst
      ? ["교육지원청", "특화기관", "키움센터", "지역아동센터"]
      : ["키움센터", "지역아동센터", "특화기관", "교육지원청"];
    pool.sort(function (a, b) {
      var oa = order.indexOf(a.category), ob = order.indexOf(b.category);
      if (oa !== ob) return oa - ob;
      return (near(b) ? 1 : 0) - (near(a) ? 1 : 0);
    });
    // 교육지원청은 우리 구 센터 하나만
    var out = [], seenOffice = false;
    pool.forEach(function (x) {
      if (out.length >= 3) return;
      if (x.category === "교육지원청") {
        if (seenOffice || (region && !near(x))) return;
        seenOffice = true;
      }
      out.push(x);
    });
    return out;
  }

  function agencyCard(insts, region, coachingFirst, fromServer) {
    var li = card("추천 기관");
    var picked = pick(insts, region, coachingFirst);
    if (!picked.length) {
      li.appendChild(el("p", "e-muted", "우리 동네 교육기관에서 가까운 곳을 찾아보세요."));
    } else {
      var ul = el("ul", "care-agencies");
      picked.forEach(function (x) {
        var item = el("li");
        item.appendChild(el("strong", "", soft(x.name)));
        var meta = [REASON[x.category], x.district || "서울 어디서나"];
        if (/^무료/.test(x.cost || "")) meta.push("무료");
        item.appendChild(el("span", "e-muted", meta.join(" · ")));
        ul.appendChild(item);
      });
      li.appendChild(ul);
    }
    var a = el("a", "care-link", "우리 동네 교육기관에서 더 보기");
    a.href = ROOT + "parent/map/index.html";
    li.appendChild(a);
    li.appendChild(el("p", "care-note", "이용 전 기관에 운영 시간과 신청 방법을 확인해 주세요."));
    basis(li, fromServer
      ? "가입 지역" + (region ? "(" + region + ")" : "") + " · 서버 학습 자료 추천 순서(" + (coachingFirst ? "설명·코칭 자료 우선 → 학습 상담 창구 먼저" : "일반 순서 → 돌봄 기관 먼저") + ")"
      : "가입 지역" + (region ? "(" + region + ")" : "") + " · 데모 모드는 돌봄 기관을 먼저 보여 줘요");
  }

  function renderAll(r, badge, insts, region, coachingFirst, name, consult) {
    list.textContent = "";
    list.classList.toggle("care-list--consult", !!(consult && consult.suggested));
    coachingCard(r, badge, name);
    reportCard(r, badge, name);
    agencyCard(insts, region, coachingFirst, !EDU_CONFIG.USE_MOCK);
    if (consult && consult.suggested) consultCard(consult, insts, region);
  }

  function loadInstitutions() {
    return fetch(ROOT + "data/institutions.json").then(function (res) { return res.json(); })
      .then(function (d) { return Array.isArray(d) ? d : (d.items || []); })
      .catch(function () { return []; });
  }

  function childName(session) {
    var c = (session.children || []).filter(function (x) { return x.id === session.activeChildId; })[0];
    return (c && c.name) || "아이";
  }

  // ── 서버 모드 (STEP09) ─────────────────────────────────────
  if (!EDU_CONFIG.USE_MOCK) {
    Promise.all([
      BridgeApi("report"),
      BridgeApi("feed/shortform").catch(function () { return null; }),
      loadInstitutions()
    ]).then(function (res) {
      var rep = res[0], feed = res[1], insts = res[2];
      var session = EduSession.get();
      var r = rep.play, badge = null;
      if (!num(r.sessionCount) && rep.example && num(rep.example.sessionCount)) { r = rep.example; badge = "시연용 예시 기록"; }
      var first = feed && feed.cards && feed.cards[0];
      var tag = first && first.tags && first.tags[0];
      var consult = rep.consult || {};
      var coachingFirst = tag === "explanation" || tag === "coaching" || !!consult.suggested;
      renderAll(r, badge, insts, (session.parent && session.parent.region) || "", coachingFirst, childName(session),
        { suggested: !!consult.suggested, source: consult.source, badge: consult.source === "example" ? "시연용 예시 기록" : null });

      var b = el("button", "e-btn e-btn--line care-withdraw", "기록 이용 동의 철회");
      b.type = "button";
      b.onclick = async function () {
        if (confirm("기록 이용 동의를 철회할까요?")) { await BridgeApi("withdraw", {}); location.href = "/"; }
      };
      list.after(b);
    }).catch(function () {
      list.textContent = "기록 이용 동의 및 로그인 상태를 확인하세요.";
    });
    return;
  }

  // ── 데모 모드 ──────────────────────────────────────────────
  var session = EduSession.get();
  var progress = null;
  try { progress = JSON.parse(localStorage.getItem("edu-child-progress-" + session.activeChildId) || "null"); } catch (e) { /* 무시 */ }

  Promise.all([
    fetch("./mock.json").then(function (res) { return res.json(); }).catch(function () { return {}; }),
    loadInstitutions()
  ]).then(function (res) {
    var r, badge = null;
    if (progress && progress.runs_total > 0) {
      var levels = Object.keys(progress.levels || {}).map(function (k) { return Number(progress.levels[k]) || 0; });
      r = { sessionCount: progress.runs_total, level: levels.length ? Math.max.apply(null, levels) : null, held: 0, hintResolved: null };
    } else {
      r = (res[0] && res[0].report) || {};
      badge = "예시";
    }
    var c = badge && res[0] && res[0].consult;
    renderAll(r, badge, res[1], (session.parent && session.parent.region) || "", !!(c && c.suggested), childName(session),
      c ? { suggested: !!c.suggested, source: "example", badge: "예시" } : null);
  });
})();
