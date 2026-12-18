/* 보호자 피드 진입 스크립트 (껍데기): mock.json 을 읽어 목록만 렌더링 */
(function () {
  "use strict";

  var list = document.getElementById("feed-list");

  function render(items) {
    list.textContent = "";
    items.forEach(function (item) {
      var li = document.createElement("li");
      li.className = "feed-item";

      var title = document.createElement("p");
      title.className = "feed-item-title";
      title.textContent = item.title;

      var desc = document.createElement("p");
      desc.className = "text-muted";
      desc.textContent = item.description || "";

      li.appendChild(title);
      li.appendChild(desc);
      list.appendChild(li);
    });
  }

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 API 연동
    list.textContent = "API 모드는 아직 연결되지 않았습니다.";
    return;
  }

  fetch("./mock.json")
    .then(function (res) { return res.json(); })
    .then(function (data) { render(data.items || []); })
    .catch(function (err) {
      console.error("[feed] mock load failed:", err);
      list.textContent = "데이터를 불러오지 못했습니다.";
    });
})();
