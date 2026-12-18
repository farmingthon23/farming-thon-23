/*
 * 보호자 지도 스크립트: mock.json 의 기관을 [좌 목록] 과 [우 번호핀] 으로 함께 그린다.
 * - 종류칩·검색어는 목록과 핀을 함께 필터한다. (같은 filtered 배열을 두 곳에 사용)
 * - 선택한 기관은 노랑 핀 + 상세카드(길찾기/저장하기). 저장은 EduSession.toggleSaved("map:<id>") 로 id 만 보관한다.
 * - 기관 정보는 전부 [예시] 자리 표시다. 길찾기는 외부 지도 연결 전이라 안내 문구만 보여 준다.
 */
(function () {
  "use strict";

  var listEl = document.getElementById("map-list");
  var pinsEl = document.getElementById("map-pins");
  var chipsEl = document.getElementById("map-chips");
  var countEl = document.getElementById("map-count");
  var qEl = document.getElementById("map-q");
  var detail = document.getElementById("map-detail");
  var statusEl = document.getElementById("map-detail-status");
  var saveBtn = document.getElementById("map-save");

  var all = [];
  var types = [];
  var activeType = "전체";
  var query = "";
  var selectedId = null;

  function savedKey(id) { return "map:" + id; }

  function matches(item) {
    var typeOk = activeType === "전체" || item.type === activeType;
    var q = query.trim().toLowerCase();
    var qOk = !q || item.name.toLowerCase().indexOf(q) !== -1 || item.address.toLowerCase().indexOf(q) !== -1;
    return typeOk && qOk;
  }

  function renderChips() {
    chipsEl.textContent = "";
    ["전체"].concat(types).forEach(function (type) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "e-chip";
      btn.textContent = type;
      btn.setAttribute("aria-pressed", type === activeType ? "true" : "false");
      btn.addEventListener("click", function () {
        activeType = type;
        renderChips();
        render();
      });
      chipsEl.appendChild(btn);
    });
  }

  function updateSaveButton() {
    var saved = selectedId ? EduSession.isSaved(savedKey(selectedId)) : false;
    saveBtn.setAttribute("aria-pressed", saved ? "true" : "false");
    saveBtn.textContent = saved ? "저장됨 ✓" : "저장하기";
  }

  function select(id) {
    selectedId = id;
    render();
    var item = all.filter(function (p) { return p.id === id; })[0];
    if (!item) return;
    document.getElementById("map-detail-type").textContent = item.type;
    document.getElementById("map-detail-name").textContent = item.name;
    document.getElementById("map-detail-address").textContent = "주소 · " + item.address;
    document.getElementById("map-detail-hours").textContent = "운영 · " + item.hours;
    statusEl.textContent = "";
    updateSaveButton();
    detail.hidden = false;
  }

  function renderListItem(item) {
    var no = all.indexOf(item) + 1; // 번호는 필터와 관계없이 고정
    var li = document.createElement("li");
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "map-item";
    btn.setAttribute("aria-current", item.id === selectedId ? "true" : "false");

    var badge = document.createElement("span");
    badge.className = "map-item__no";
    badge.textContent = String(no);

    var text = document.createElement("span");
    var name = document.createElement("span");
    name.className = "map-item__name";
    name.textContent = item.name;
    var meta = document.createElement("span");
    meta.className = "map-item__meta";
    meta.textContent = item.type + " · " + item.address;
    text.appendChild(name);
    text.appendChild(meta);

    btn.appendChild(badge);
    btn.appendChild(text);
    btn.addEventListener("click", function () { select(item.id); });
    li.appendChild(btn);
    listEl.appendChild(li);
  }

  function renderPin(item) {
    var no = all.indexOf(item) + 1;
    var pin = document.createElement("button");
    pin.type = "button";
    pin.className = "map-pin";
    pin.style.left = item.x + "%";
    pin.style.top = item.y + "%";
    pin.setAttribute("aria-pressed", item.id === selectedId ? "true" : "false");
    pin.setAttribute("aria-label", no + "번 " + item.name);
    var label = document.createElement("span");
    label.textContent = String(no);
    pin.appendChild(label);
    pin.addEventListener("click", function () { select(item.id); });
    pinsEl.appendChild(pin);
  }

  function render() {
    var filtered = all.filter(matches);

    // 선택한 기관이 필터에서 빠지면 상세카드도 닫는다. (목록과 핀이 항상 같은 기준)
    if (selectedId && !filtered.some(function (p) { return p.id === selectedId; })) {
      selectedId = null;
      detail.hidden = true;
    }

    countEl.textContent = "기관 " + filtered.length + "곳";

    listEl.textContent = "";
    if (!filtered.length) {
      var empty = document.createElement("li");
      empty.className = "map-empty";
      empty.textContent = "조건에 맞는 기관이 없어요. 종류나 검색어를 바꿔 보세요.";
      listEl.appendChild(empty);
    }
    filtered.forEach(renderListItem);

    pinsEl.textContent = "";
    filtered.forEach(renderPin);
  }

  document.getElementById("map-search-form").addEventListener("submit", function (event) {
    event.preventDefault();
    query = qEl.value;
    render();
  });
  qEl.addEventListener("input", function () {
    query = qEl.value;
    render();
  });

  document.getElementById("map-detail-close").addEventListener("click", function () {
    selectedId = null;
    detail.hidden = true;
    render();
  });

  document.getElementById("map-route").addEventListener("click", function () {
    statusEl.textContent = "[길찾기 · 지도 서비스 연결 후 사용할 수 있어요]";
  });

  saveBtn.addEventListener("click", function () {
    if (!selectedId) return;
    var nowSaved = EduSession.toggleSaved(savedKey(selectedId));
    updateSaveButton();
    statusEl.textContent = nowSaved ? "저장함에 담았어요." : "저장함에서 뺐어요.";
  });

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 기관 API 연동
    countEl.textContent = "API 모드는 아직 연결되지 않았습니다.";
    return;
  }

  fetch("./mock.json")
    .then(function (res) { return res.json(); })
    .then(function (data) {
      all = data.items || [];
      types = data.types || [];
      renderChips();
      render();
    })
    .catch(function (err) {
      console.error("[map] mock load failed:", err);
      countEl.textContent = "데이터를 불러오지 못했습니다.";
    });
})();
