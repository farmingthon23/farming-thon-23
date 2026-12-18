/* 관리자 대시보드 껍데기: 시연용 더미 수치만 표시 (인증 없음 — 실서비스 전 서버 인증 필요) */
(function () {
  "use strict";

  var DEMO_STATS = [
    { label: "활성 아동", value: 0 },
    { label: "연결 보호자", value: 0 },
    { label: "오늘 플레이", value: 0 },
    { label: "리포트 발송", value: 0 }
  ];

  var wrap = document.getElementById("admin-cards");

  DEMO_STATS.forEach(function (stat) {
    var card = document.createElement("div");
    card.className = "admin-card";

    var value = document.createElement("p");
    value.className = "admin-card-value";
    value.textContent = String(stat.value);

    var label = document.createElement("p");
    label.className = "text-muted";
    label.textContent = stat.label;

    card.appendChild(value);
    card.appendChild(label);
    wrap.appendChild(card);
  });
})();
