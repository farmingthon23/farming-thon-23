/*
 * 지원 제도 공통 데이터 헬퍼 (목록 index.html 과 상세 detail.html 이 함께 쓴다).
 * - 기본: ../../data/supports.json. 읽지 못하면 ./mock.json [예시] 로 대체한다.
 * - 원문은 그대로 두고, 화면에 보일 때만 MapLabels.soften 을 쓴다. (경계선·저소득·위험 등 표현 순화)
 * - 저장은 EduSession.toggleSaved("sup:<id>") 로 id 만 보관한다.
 */
(function (global) {
  "use strict";

  var SUPPORTS_URL = "../../data/supports.json";
  var MOCK_URL = "./mock.json";
  var FIELD_ORDER = ["돌봄", "학습", "바우처·현금", "상담"];
  var GRADES = ["초1", "초2", "초3", "초4", "초5", "초6"];

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null && text !== "") node.textContent = text;
    return node;
  }

  function soften(text) {
    if (typeof text !== "string") return text;
    return global.MapLabels ? global.MapLabels.soften(text) : text;
  }

  function safeUrl(value) { if (global.EDU_CONFIG && global.EDU_CONFIG.USE_MOCK) return value || ""; try { var u = new URL(value); return u.protocol === "https:" && !u.username && !u.password ? u.href : ""; } catch (_) { return ""; } }

  function savedKey(id) { return "sup:" + id; }

  function getJson(url) {
    return fetch(url).then(function (res) {
      if (!res.ok) throw new Error(url + " " + res.status);
      return res.json();
    });
  }

  /** 상세 화면으로 가는 상대 주소 */
  function detailHref(id) { return "./detail.html?id=" + encodeURIComponent(id); }

  /** 수준 태그 글자: 중앙 / 서울시 / ○○구 */
  function levelLabel(item) {
    if (item.level === "자치구" && item.district) return item.district;
    return item.level || "";
  }

  // supports.json 한 건 → 화면용. 원문은 그대로(빈 값은 null).
  function adapt(s, collectedAt) {
    var gu = s.district || null;
    return {
      id: s.id,
      name: s.name || "",
      field: s.category,
      level: s.level,
      district: gu,
      regions: gu ? [gu] : ["*"],          // "*" = 서울 전체 또는 전국 제도
      grades: GRADES,
      summary: s.summary || null,
      target: s.target || null,
      content: s.content || null,
      howToApply: s.howToApply || null,
      contact: s.contact || null,
      sourceName: s.source || "",
      sourceUrl: safeUrl(s.url),
      collectedAt: s.fetchedAt || collectedAt
    };
  }

  function fromSupports(list) {
    var fetchedAt = "";
    list.forEach(function (s) { if (s.fetchedAt && s.fetchedAt > fetchedAt) fetchedAt = s.fetchedAt; });
    var items = list.map(function (s) { return adapt(s, fetchedAt); });
    var fields = FIELD_ORDER.filter(function (f) { return items.some(function (i) { return i.field === f; }); });
    var regions = [];
    items.forEach(function (i) { if (i.district && regions.indexOf(i.district) === -1) regions.push(i.district); });
    regions.sort(function (a, b) { return a.localeCompare(b, "ko"); });
    return { real: true, regions: regions, grades: GRADES, fields: fields, items: items, lastCollectedAt: fetchedAt };
  }

  // mock.json([예시]) → 같은 모양. 요약은 대상 안내 앞부분을 그대로 쓴다.
  function fromMock(json) {
    var items = (json.items || []).map(function (m) {
      return {
        id: m.id, name: m.name, field: m.field, level: null, district: null,
        regions: m.regions || ["*"], grades: m.grades || GRADES,
        summary: m.target || null, target: m.target || null, content: null, howToApply: null, contact: null,
        sourceName: m.sourceName || "", sourceUrl: safeUrl(m.sourceUrl), collectedAt: m.collectedAt || json.lastCollectedAt
      };
    });
    return { real: false, regions: json.regions || [], grades: json.grades || GRADES, fields: json.fields || [], items: items, lastCollectedAt: json.lastCollectedAt || "" };
  }

  /** 실데이터 → 실패하면 mock 으로 대체. 결과 data.real 로 구분한다. */
  function load() {
    return getJson(SUPPORTS_URL)
      .then(function (list) {
        if (!Array.isArray(list) || !list.length) throw new Error("supports.json is empty");
        return fromSupports(list);
      })
      .catch(function (err) {
        console.warn("[support] supports.json 을 읽지 못해 mock.json 으로 대체합니다:", err);
        if (!global.EDU_CONFIG || !global.EDU_CONFIG.USE_MOCK) throw err;
        return getJson(MOCK_URL).then(fromMock);
      });
  }

  // 선 아이콘(16px, 선 1.75)
  function checkIcon() {
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    var attrs = {
      "class": "sup-icon", width: "16", height: "16", viewBox: "0 0 24 24", fill: "none",
      stroke: "currentColor", "stroke-width": "1.75", "stroke-linecap": "round", "stroke-linejoin": "round",
      "aria-hidden": "true", focusable: "false"
    };
    Object.keys(attrs).forEach(function (k) { svg.setAttribute(k, attrs[k]); });
    var path = document.createElementNS(NS, "path");
    path.setAttribute("d", "M5 12.5l4.5 4.5L19 7.5");
    svg.appendChild(path);
    return svg;
  }

  // 외부 링크 선 아이콘(16px, 선 1.75)
  function externalIcon() {
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    var attrs = {
      "class": "sup-icon", width: "16", height: "16", viewBox: "0 0 24 24", fill: "none",
      stroke: "currentColor", "stroke-width": "1.75", "stroke-linecap": "round", "stroke-linejoin": "round",
      "aria-hidden": "true", focusable: "false"
    };
    Object.keys(attrs).forEach(function (k) { svg.setAttribute(k, attrs[k]); });
    ["M14 4h6v6", "M20 4l-9 9", "M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"].forEach(function (d) {
      var path = document.createElementNS(NS, "path");
      path.setAttribute("d", d);
      svg.appendChild(path);
    });
    return svg;
  }

  // 헤더의 저장함 숫자(공통 헤더가 만든 .e-hdr__saved)를 새로고침 없이 갱신한다.
  function refreshHeaderCount() {
    var count = global.EduSession.getSaved().length;
    var tag = document.querySelector(".e-hdr__saved .e-tag");
    if (tag) tag.textContent = String(count);
    var link = document.querySelector(".e-hdr__saved");
    if (link) link.setAttribute("aria-label", "저장함 " + count + "개");
  }

  /** 저장 버튼. onChange(now) 는 저장 상태가 바뀐 뒤 호출된다. */
  function saveButton(item, onChange) {
    var btn = el("button", "e-btn e-btn--line sup-save");
    btn.type = "button";
    function paint() {
      var saved = global.EduSession.isSaved(savedKey(item.id));
      btn.textContent = "";
      if (saved) btn.appendChild(checkIcon());
      btn.appendChild(el("span", "", saved ? "저장됨" : "저장하기"));
      btn.setAttribute("aria-pressed", saved ? "true" : "false");
      btn.setAttribute("aria-label", (saved ? "저장함에서 빼기: " : "저장함에 담기: ") + soften(item.name));
    }
    paint();
    btn.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation(); // 카드 전체가 링크라서 저장 버튼 클릭이 상세로 넘어가지 않게 한다
      if (global.EduSession.get().isGuest) { location.href="../../auth/parent-login.html"; return; }
      var now = global.EduSession.toggleSaved(savedKey(item.id));
      paint();
      refreshHeaderCount();
      if (onChange) onChange(now);
    });
    return btn;
  }

  global.SupportData = {
    el: el, soften: soften, savedKey: savedKey, detailHref: detailHref, levelLabel: levelLabel, load: load,
    saveButton: saveButton, refreshHeaderCount: refreshHeaderCount, checkIcon: checkIcon, externalIcon: externalIcon
  };
})(window);
