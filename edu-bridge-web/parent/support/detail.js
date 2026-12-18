/*
 * 지원 제도 상세 스크립트 (detail.html?id=<id>)
 * - 데이터는 support-data.js 가 읽는다. (../../data/supports.json, 실패하면 ./mock.json [예시])
 * - 빈 값은 "원문에서 확인"으로 보여 주고, 없는 내용을 지어내지 않는다. 표시할 때만 MapLabels.soften 을 쓴다.
 * - 복지로 원문 버튼은 새 창으로 열고, 주소가 없으면 눌리지 않는 안내를 보여 준다.
 * - 모든 글은 textContent 로만 넣는다. id 는 URL 에서 읽고 저장하지 않는다.
 */
(function () {
  "use strict";

  var SD = window.SupportData;
  var el = SD.el;
  var soften = SD.soften;
  var EMPTY = "원문에서 확인";

  var loadingEl = document.getElementById("sup-detail-loading");
  var boxEl = document.getElementById("sup-detail");
  var missingEl = document.getElementById("sup-detail-missing");

  function idFromUrl() {
    var m = /(?:^|[?&])id=([^&]*)/.exec(window.location.search);
    if (!m) return "";
    try { return decodeURIComponent(m[1].replace(/\+/g, " ")); } catch (e) { return ""; }
  }

  function showMissing(text) {
    loadingEl.hidden = true;
    boxEl.hidden = true;
    if (text) document.getElementById("sup-detail-missing-text").textContent = text;
    missingEl.hidden = false;
  }

  function fillSection(id, value) {
    var p = document.getElementById(id);
    var text = typeof value === "string" ? value.trim() : "";
    p.textContent = text ? soften(text) : EMPTY;
    p.className = text ? "sup-detail__text" : "sup-detail__text sup-detail__text--empty";
  }

  function render(item, data) {
    document.title = "Edu Bridge · " + soften(item.name);
    document.getElementById("sup-detail-name").textContent = soften(item.name);

    var tags = document.getElementById("sup-detail-tags");
    tags.textContent = "";
    var lv = SD.levelLabel(item);
    if (lv) tags.appendChild(el("span", "sup-card__level", lv));
    if (item.field) tags.appendChild(el("span", "e-tag", item.field));

    fillSection("sd-target-text", item.target);
    fillSection("sd-content-text", item.content);
    fillSection("sd-apply-text", item.howToApply);
    fillSection("sd-contact-text", item.contact);

    var note = document.getElementById("sup-detail-note");
    var actions = document.getElementById("sup-detail-actions");
    actions.textContent = "";

    if (item.sourceUrl) {
      var a = el("a", "e-btn e-btn--primary", "복지로에서 원문 보기");
      a.href = item.sourceUrl;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.setAttribute("aria-label", "복지로에서 원문 보기, 새 창으로 열려요");
      actions.appendChild(a);
    } else {
      var off = el("span", "e-btn sup-detail__off", "복지로 원문 [추후 연결]");
      off.setAttribute("aria-disabled", "true");
      actions.appendChild(off);
    }
    actions.appendChild(SD.saveButton(item, function (now) {
      note.textContent = now ? "저장함에 담았어요." : "저장함에서 뺐어요.";
    }));

    var src = document.getElementById("sup-detail-source");
    src.textContent = "출처 " + (soften(item.sourceName) || EMPTY) + " · 수집일 " + (item.collectedAt || data.lastCollectedAt || "[수집일]");

    loadingEl.hidden = true;
    missingEl.hidden = true;
    boxEl.hidden = false;
  }

  var id = idFromUrl();
  if (!id) {
    showMissing("주소에 제도 번호가 없어요. 목록에서 제도를 골라 주세요.");
    return;
  }

  SD.load()
    .then(function (data) {
      var item = null;
      data.items.forEach(function (it) { if (it.id === id) item = it; });
      if (!item) { showMissing("찾는 제도가 목록에 없어요. 목록에서 다시 골라 주세요."); return; }
      render(item, data);
    })
    .catch(function (err) {
      console.error("[support] detail load failed:", err);
      showMissing("제도 정보를 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.");
    });
})();
