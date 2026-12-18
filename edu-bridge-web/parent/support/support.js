/*
 * 보호자 지원 제도 스크립트
 * - 30초 체크: 지역 / 학년 / 관심 분야만 사용한다. 소득·가족 상황 등 민감 정보는 묻지 않고, 점수·등급·판정도 만들지 않는다.
 *   결과는 조건에 맞는 제도 "n건"이라는 개수만 보여 준다.
 * - 지원 제도 목록: 분야칩 필터, 대상, 출처 원문 링크, 저장하기 / 신청 페이지로. 마지막 수집 시각 표시.
 * - 저장은 EduSession.toggleSaved("sup:<id>") 로 id 만 보관한다. (저장함 목록은 이 페이지 아래 #saved)
 * - 제도 이름·대상·출처·시각은 mock.json 의 [예시]·[ ] 자리 표시다. URL 이 비어 있으면 링크 대신 [추후 연결]을 보여 준다.
 */
(function () {
  "use strict";

  // 실데이터(../../data/supports.json)를 읽을 수 없으면 ./mock.json [예시] 로 대체한다.
  var SUPPORTS_URL = "../../data/supports.json";
  var FIELD_ORDER = ["돌봄", "학습", "바우처·현금", "상담"];
  var GRADES = ["초1", "초2", "초3", "초4", "초5", "초6"];
  var usingReal = false;
  var data = { regions: [], grades: [], fields: [], items: [], lastCollectedAt: "" };
  var picked = { region: "", grade: "", fields: [] };
  var listField = "전체";

  var regionEl = document.getElementById("sup-region");
  var gradeEl = document.getElementById("sup-grade");
  var fieldsEl = document.getElementById("sup-fields");
  var resultEl = document.getElementById("sup-result");
  var listChipsEl = document.getElementById("sup-list-chips");
  var listEl = document.getElementById("sup-list");
  var collectedEl = document.getElementById("sup-collected");
  var savedListEl = document.getElementById("sup-saved-list");

  function savedKey(id) { return "sup:" + id; }

  // 선 아이콘(16px, 선 1.75, 글자색을 따름): 문자 기호·이모지 대신 SVG 로 그린다.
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

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  // 30초 체크 조건과 맞는 제도인지: 비어 있는 조건(전체)은 통과한다.
  // - 구: 서울 전체·전국 제도(중앙·서울시)는 항상 포함하고, 고른 구의 자치구 제도를 더한다.
  // - 학년: 실데이터에는 학년 칸이 없다. 대상 원문에 학년·연령 표현(초등/초N/N학년/만 N세)이 있을 때만 맞는지 보고,
  //   표현이 없거나 학년을 알 수 없으면 걸러 내지 않는다. (없는 정보를 추측해 제외하지 않는다)
  // - 분야: 고른 분야 중 하나와 같으면 통과.
  function regionFits(item) {
    return !picked.region || item.regions.indexOf("*") !== -1 || item.regions.indexOf(picked.region) !== -1;
  }

  function gradeFits(item) {
    if (!picked.grade) return true;
    if (!usingReal) return item.grades.indexOf(picked.grade) !== -1;
    var n = parseInt(picked.grade.replace("초", ""), 10);
    var text = String(item.target || "");
    var m = text.match(/초(?:등)?\s*([1-6])\s*(?:~|-|부터)\s*(?:초(?:등)?\s*)?([1-6])/);
    if (m) return n >= parseInt(m[1], 10) && n <= parseInt(m[2], 10);
    var age = text.match(/만\s*(\d{1,2})\s*세\s*(?:~|-|부터)\s*(?:만\s*)?(\d{1,2})\s*세/);
    if (age) return (n + 6) >= parseInt(age[1], 10) && (n + 6) <= parseInt(age[2], 10);
    return true;
  }

  function fits(item) {
    var fieldOk = !picked.fields.length || picked.fields.indexOf(item.field) !== -1;
    return regionFits(item) && gradeFits(item) && fieldOk;
  }

  // supports.json 한 건을 화면에서 쓰는 모양으로 바꾼다. 원문은 그대로 두고, 표시할 때만 soften 을 쓴다.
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
      target: s.target,
      content: s.content,
      howToApply: s.howToApply,
      contact: s.contact,
      sourceName: s.source || "",
      sourceUrl: s.url || "",
      applyUrl: s.url || "",
      collectedAt: s.fetchedAt || collectedAt
    };
  }

  function softenText(text) {
    if (typeof text !== "string") return text;
    return window.MapLabels ? window.MapLabels.soften(text) : text;
  }

  function fillSelect(select, allLabel, values) {
    select.textContent = "";
    [""].concat(values).forEach(function (value) {
      var option = el("option", "", value || allLabel);
      option.value = value;
      select.appendChild(option);
    });
  }

  function renderFieldChips() {
    fieldsEl.textContent = "";
    data.fields.forEach(function (field) {
      var btn = el("button", "e-chip", field);
      btn.type = "button";
      var on = picked.fields.indexOf(field) !== -1;
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.addEventListener("click", function () {
        var i = picked.fields.indexOf(field);
        if (i === -1) picked.fields.push(field);
        else picked.fields.splice(i, 1);
        renderFieldChips();
        renderResult();
      });
      fieldsEl.appendChild(btn);
    });
  }

  function renderResult() {
    var count = data.items.filter(fits).length;
    resultEl.textContent = "조건에 맞는 지원 제도 " + count + "건";
  }

  function renderListChips() {
    listChipsEl.textContent = "";
    ["전체"].concat(data.fields).forEach(function (field) {
      var btn = el("button", "e-chip", field);
      btn.type = "button";
      btn.setAttribute("aria-pressed", field === listField ? "true" : "false");
      btn.addEventListener("click", function () {
        listField = field;
        renderListChips();
        renderList();
      });
      listChipsEl.appendChild(btn);
    });
  }

  function linkOrPlaceholder(url, label, className) {
    if (url) {
      var a = el("a", className, label);
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      return a;
    }
    return el("span", "e-ph", "[" + label + " · 추후 연결]");
  }

  function renderCard(item) {
    var li = el("li", "sup-card");

    var head = el("div", "sup-card__head");
    head.appendChild(el("span", "e-tag", item.field));
    if (item.level) head.appendChild(el("span", "sup-card__level", item.level === "자치구" && item.district ? item.district : item.level));
    li.appendChild(head);
    li.appendChild(el("h3", "sup-card__name", softenText(item.name)));

    function row(label, value, cls) {
      if (!value) return;
      var p = el("p", "sup-card__row" + (cls ? " " + cls : ""));
      p.appendChild(el("strong", "", label + " "));
      p.appendChild(document.createTextNode(softenText(value)));
      li.appendChild(p);
    }
    row("대상", item.target || (usingReal ? "원문에서 확인" : ""));
    if (usingReal) {
      row("내용", item.content, "sup-card__long");
      row("신청 방법", item.howToApply, "sup-card__long");
      row("문의", item.contact);
    }

    var source = el("p", "sup-card__row sup-card__src");
    source.appendChild(el("strong", "", "출처 "));
    source.appendChild(document.createTextNode(item.sourceName + " · "));
    source.appendChild(linkOrPlaceholder(item.sourceUrl, "출처 원문", ""));
    li.appendChild(source);

    li.appendChild(el("p", "sup-card__row e-muted", "수집일 " + (item.collectedAt || data.lastCollectedAt)));
    li.appendChild(el("p", "sup-card__row sup-card__check", "이용 전 원문을 꼭 확인하세요."));

    var note = el("p", "sup-card__note");
    note.setAttribute("role", "status");

    var actions = el("div", "sup-card__actions");
    var save = el("button", "e-btn e-btn--line");
    save.type = "button";
    function paintSave() {
      var saved = EduSession.isSaved(savedKey(item.id));
      save.textContent = "";
      if (saved) save.appendChild(checkIcon());
      save.appendChild(el("span", "", saved ? "저장됨" : "저장하기"));
      save.setAttribute("aria-pressed", saved ? "true" : "false");
    }
    paintSave();
    save.addEventListener("click", function () {
      var now = EduSession.toggleSaved(savedKey(item.id));
      paintSave();
      note.textContent = now ? "저장함에 담았어요." : "저장함에서 뺐어요.";
      renderSaved();
      refreshHeaderCount();
    });
    actions.appendChild(save);

    if (item.applyUrl) {
      var apply = el("a", "e-btn e-btn--primary", "신청 페이지로");
      apply.href = item.applyUrl;
      apply.target = "_blank";
      apply.rel = "noopener noreferrer";
      actions.appendChild(apply);
    } else {
      var off = el("span", "e-btn", "신청 페이지로 [추후 연결]");
      off.setAttribute("aria-disabled", "true");
      actions.appendChild(off);
    }
    li.appendChild(actions);
    li.appendChild(note);
    return li;
  }

  function renderList() {
    var shown = data.items.filter(function (item) {
      return listField === "전체" || item.field === listField;
    });
    listEl.textContent = "";
    if (!shown.length) listEl.appendChild(el("li", "sup-empty", "이 분야의 지원 제도가 아직 없어요."));
    shown.forEach(function (item) { listEl.appendChild(renderCard(item)); });
    collectedEl.textContent = (usingReal ? "수집일 " : "마지막 수집 시각 ") + (data.lastCollectedAt || "[마지막 수집 시각]") +
      " · 이용 전 원문 확인 · 제도 정보는 출처 원문과 다를 수 있으니 신청 전 꼭 확인하세요.";
  }

  // 저장함: 이 페이지에서 저장한 제도(sup:)만 이름으로 보여 준다. 기관(map:)은 id 개수만 헤더에 합산된다.
  function renderSaved() {
    savedListEl.textContent = "";
    var ids = EduSession.getSaved().filter(function (k) { return k.indexOf("sup:") === 0; });
    if (!ids.length) {
      savedListEl.appendChild(el("li", "sup-empty", "아직 저장한 제도가 없어요."));
      return;
    }
    ids.forEach(function (key) {
      var item = data.items.filter(function (p) { return savedKey(p.id) === key; })[0];
      if (!item) return;
      var li = el("li", "sup-saved-item");
      li.appendChild(el("span", "", softenText(item.name)));
      var remove = el("button", "e-btn e-btn--ghost", "빼기");
      remove.type = "button";
      remove.addEventListener("click", function () {
        EduSession.toggleSaved(key);
        renderSaved();
        renderList();
        refreshHeaderCount();
      });
      li.appendChild(remove);
      savedListEl.appendChild(li);
    });
  }

  // 헤더의 저장함 숫자(공통 헤더가 만든 .e-hdr__saved)를 새로고침 없이 갱신한다.
  function refreshHeaderCount() {
    var count = EduSession.getSaved().length;
    var tag = document.querySelector(".e-hdr__saved .e-tag");
    if (tag) tag.textContent = String(count);
    var link = document.querySelector(".e-hdr__saved");
    if (link) link.setAttribute("aria-label", "저장함 " + count + "개");
  }

  document.getElementById("sup-form").addEventListener("submit", function (event) {
    event.preventDefault();
    picked.region = regionEl.value;
    picked.grade = gradeEl.value;
    renderResult();
  });
  regionEl.addEventListener("change", function () { picked.region = regionEl.value; renderResult(); });
  gradeEl.addEventListener("change", function () { picked.grade = gradeEl.value; renderResult(); });

  function init(json) {
    data = json;
    // 기본값: 세션의 학년(데모 3)이 있으면 학년 칸을 미리 고른다. 값은 저장하지 않고 화면에만 쓴다.
    fillSelect(regionEl, "전체 지역 (서울·전국 제도 포함)", data.regions);
    fillSelect(gradeEl, "전체 학년", data.grades);
    var childGrade = EduSession.get().childGrade;
    if (childGrade && data.grades.indexOf("초" + childGrade) !== -1) {
      gradeEl.value = "초" + childGrade;
      picked.grade = gradeEl.value;
    }
    renderFieldChips();
    renderResult();
    renderListChips();
    renderList();
    renderSaved();
  }

  function getJson(url) {
    return fetch(url).then(function (res) {
      if (!res.ok) throw new Error(url + " " + res.status);
      return res.json();
    });
  }

  // supports.json(배열)을 화면용 data 로 바꾼다. 분야·구 목록은 데이터에 실제로 있는 값만 쓴다.
  function fromSupports(list) {
    var fetchedAt = "";
    list.forEach(function (s) { if (s.fetchedAt && s.fetchedAt > fetchedAt) fetchedAt = s.fetchedAt; });
    var items = list.map(function (s) { return adapt(s, fetchedAt); });
    var fields = FIELD_ORDER.filter(function (f) { return items.some(function (i) { return i.field === f; }); });
    var regions = [];
    items.forEach(function (i) { if (i.district && regions.indexOf(i.district) === -1) regions.push(i.district); });
    regions.sort(function (a, b) { return a.localeCompare(b, "ko"); });
    return { regions: regions, grades: GRADES, fields: fields, items: items, lastCollectedAt: fetchedAt };
  }

  // TODO: EDU_CONFIG.USE_MOCK=false 이면 EDU_CONFIG.API_BASE_URL 의 지원 제도 API 로 교체한다.
  //       지금은 두 모드 모두 정적 파일(../../data/supports.json)을 읽고, 읽지 못하면 ./mock.json [예시] 로 대체한다.
  getJson(SUPPORTS_URL)
    .then(function (list) {
      if (!Array.isArray(list) || !list.length) throw new Error("supports.json is empty");
      usingReal = true;
      init(fromSupports(list));
    })
    .catch(function (err) {
      console.warn("[support] supports.json 을 읽지 못해 mock.json 으로 대체합니다:", err);
      usingReal = false;
      getJson("./mock.json")
        .then(init)
        .catch(function (err2) {
          console.error("[support] mock load failed:", err2);
          resultEl.textContent = "데이터를 불러오지 못했습니다.";
        });
    });
})();
