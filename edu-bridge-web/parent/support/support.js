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
  function fits(item) {
    var regionOk = !picked.region || item.regions.indexOf(picked.region) !== -1;
    var gradeOk = !picked.grade || item.grades.indexOf(picked.grade) !== -1;
    var fieldOk = !picked.fields.length || picked.fields.indexOf(item.field) !== -1;
    return regionOk && gradeOk && fieldOk;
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
    li.appendChild(head);
    li.appendChild(el("h3", "sup-card__name", item.name));

    var target = el("p", "sup-card__row");
    target.appendChild(el("strong", "", "대상 "));
    target.appendChild(document.createTextNode(item.target));
    li.appendChild(target);

    var source = el("p", "sup-card__row sup-card__src");
    source.appendChild(el("strong", "", "출처 "));
    source.appendChild(document.createTextNode(item.sourceName + " · "));
    source.appendChild(linkOrPlaceholder(item.sourceUrl, "출처 원문", ""));
    li.appendChild(source);

    li.appendChild(el("p", "sup-card__row e-muted", "마지막 수집 " + (item.collectedAt || data.lastCollectedAt)));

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
    collectedEl.textContent = "마지막 수집 시각 " + (data.lastCollectedAt || "[마지막 수집 시각]") + " · 제도 정보는 출처 원문과 다를 수 있으니 신청 전 꼭 확인하세요.";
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
      li.appendChild(el("span", "", item.name));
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
    fillSelect(regionEl, "전체 지역", data.regions);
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

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 지원 제도 API 연동
    resultEl.textContent = "API 모드는 아직 연결되지 않았습니다.";
    return;
  }

  fetch("./mock.json")
    .then(function (res) { return res.json(); })
    .then(init)
    .catch(function (err) {
      console.error("[support] mock load failed:", err);
      resultEl.textContent = "데이터를 불러오지 못했습니다.";
    });
})();
