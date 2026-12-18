/*
 * 보호자 지원 제도 스크립트
 * - 30초 체크: 지역 / 학년 / 관심 분야만 사용한다. 소득·가족 상황 등 민감 정보는 묻지 않고, 점수·등급·판정도 만들지 않는다.
 *   결과는 조건에 맞는 제도 "n건"이라는 개수만 보여 준다.
 * - 지원 제도 목록 카드: 이름, 수준 태그, 분야 칩, 요약 한 줄, 저장 버튼만. 카드 전체가 detail.html?id=<id> 로 연결된다.
 *   대상·내용·신청 방법·문의·출처는 상세 화면(detail.html, detail.js)에서 본다.
 * - 저장은 EduSession.toggleSaved("sup:<id>") 로 id 만 보관한다. (저장함 목록은 이 페이지 아래 #saved)
 * - 데이터 읽기·라벨·저장 버튼은 support-data.js 가 맡는다. mock.json 의 이름·출처·시각은 [예시]·[ ] 자리 표시다.
 */
(function () {
  "use strict";

  // 데이터 읽기·라벨·저장 버튼은 support-data.js(SupportData)를 상세 화면과 함께 쓴다.
  var SD = window.SupportData;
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

  var savedKey = SD.savedKey;
  var el = SD.el;
  var softenText = SD.soften;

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

  // 목록 카드: 이름, 수준 태그(중앙/서울시/○○구), 분야 칩, 요약 한 줄(말줄임), 저장 버튼만.
  // 카드 전체가 상세(detail.html?id=<id>) 링크다. 저장 버튼은 링크 안에 넣지 않고(버튼 안의 링크·링크 안의 버튼 금지)
  // 카드 오른쪽 아래에 겹쳐 둔다.
  function renderCard(item) {
    var li = el("li", "sup-card");

    var link = el("a", "sup-card__link");
    link.href = SD.detailHref(item.id);
    link.setAttribute("aria-label", softenText(item.name) + " 상세 보기");

    var head = el("span", "sup-card__head");
    var lv = SD.levelLabel(item);
    if (lv) head.appendChild(el("span", "sup-card__level", lv));
    head.appendChild(el("span", "e-tag", item.field));
    link.appendChild(head);

    link.appendChild(el("span", "sup-card__name", softenText(item.name)));
    link.appendChild(el("span", "sup-card__summary", softenText(item.summary || "") || "원문에서 확인"));
    li.appendChild(link);

    var save = SD.saveButton(item, function (now) {
      note.textContent = now ? "저장함에 담았어요." : "저장함에서 뺐어요.";
      renderSaved();
    });
    var note = el("span", "sup-card__note");
    note.setAttribute("role", "status");
    var actions = el("div", "sup-card__actions");
    actions.appendChild(save);

    // 신청하러 가기: 카드 링크 밖에 둬서 눌러도 상세로 넘어가지 않는다. url(복지로 상세)이 없으면 회색 안내 글자.
    if (item.sourceUrl) {
      var apply = el("a", "e-btn e-btn--primary sup-apply");
      apply.href = item.sourceUrl;
      apply.target = "_blank";
      apply.rel = "noopener noreferrer";
      apply.setAttribute("aria-label", "신청하러 가기: " + softenText(item.name) + ", 새 창으로 열려요");
      apply.appendChild(el("span", "", "신청하러 가기"));
      apply.appendChild(SD.externalIcon());
      actions.appendChild(apply);
    } else {
      actions.appendChild(el("span", "sup-card__nourl", "원문에서 확인"));
    }
    actions.appendChild(note);
    li.appendChild(actions);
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

  var refreshHeaderCount = SD.refreshHeaderCount;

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
    var session = EduSession.get();
    var region = EDU_CONFIG.USE_MOCK ? "" : ((session.parent && session.parent.region) || "");
    var matched = data.regions.find(function(r){return region.includes(r);});
    if(matched){regionEl.value=matched;picked.region=matched;}
    var childGrade = session.childGrade;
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

  // TODO: EDU_CONFIG.USE_MOCK=false 이면 EDU_CONFIG.API_BASE_URL 의 지원 제도 API 로 교체한다.
  //       지금은 두 모드 모두 정적 파일(../../data/supports.json)을 읽고, 읽지 못하면 ./mock.json [예시] 로 대체한다. (SupportData.load)
  SD.load()
    .then(function (json) {
      usingReal = json.real;
      init(json);
    })
    .catch(function (err) {
      console.error("[support] load failed:", err);
      resultEl.textContent = "데이터를 불러오지 못했습니다.";
    });
})();
