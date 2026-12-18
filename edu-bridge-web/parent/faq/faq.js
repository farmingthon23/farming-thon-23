/*
 * 보호자 FAQ 스크립트: mock.json 의 질문을 분야칩으로 필터하고 아코디언(버튼 + aria-expanded)으로 보여 준다.
 * 질문·답변은 [예시] 자리 표시다. 진단·등급·점수에 관한 문구는 만들지 않는다.
 */
(function () {
  "use strict";

  var chipsEl = document.getElementById("faq-chips");
  var accEl = document.getElementById("faq-acc");
  var fields = [];
  var items = [];
  var active = "전체";

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function renderChips() {
    chipsEl.textContent = "";
    ["전체"].concat(fields).forEach(function (field) {
      var btn = el("button", "e-chip", field);
      btn.type = "button";
      btn.setAttribute("aria-pressed", field === active ? "true" : "false");
      btn.addEventListener("click", function () {
        active = field;
        renderChips();
        renderList();
      });
      chipsEl.appendChild(btn);
    });
  }

  function renderItem(item) {
    var wrap = el("div");
    var heading = el("h2", "faq-q");
    heading.style.fontSize = "1rem";

    var btn = el("button", "faq-q__btn");
    btn.type = "button";
    btn.id = "faq-btn-" + item.id;
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", "faq-panel-" + item.id);
    btn.appendChild(el("span", "", item.q));
    var mark = el("span", "faq-q__mark", "+");
    mark.setAttribute("aria-hidden", "true");
    btn.appendChild(mark);

    var panel = el("p", "faq-a", item.a);
    panel.id = "faq-panel-" + item.id;
    panel.setAttribute("role", "region");
    panel.setAttribute("aria-labelledby", btn.id);
    panel.hidden = true;

    btn.addEventListener("click", function () {
      var open = panel.hidden;
      panel.hidden = !open;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      mark.textContent = open ? "−" : "+";
    });

    heading.appendChild(btn);
    wrap.appendChild(heading);
    wrap.appendChild(panel);
    accEl.appendChild(wrap);
  }

  function renderList() {
    accEl.textContent = "";
    var shown = items.filter(function (item) { return active === "전체" || item.field === active; });
    if (!shown.length) accEl.appendChild(el("p", "faq-empty", "이 분야의 질문이 아직 없어요."));
    shown.forEach(renderItem);
  }

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 FAQ API 연동
    accEl.textContent = "API 모드는 아직 연결되지 않았습니다.";
    return;
  }

  fetch("./mock.json")
    .then(function (res) { return res.json(); })
    .then(function (data) {
      fields = data.fields || [];
      items = data.items || [];
      renderChips();
      renderList();
    })
    .catch(function (err) {
      console.error("[faq] mock load failed:", err);
      accEl.textContent = "데이터를 불러오지 못했습니다.";
    });
})();
