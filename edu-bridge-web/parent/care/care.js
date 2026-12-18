/* 보호자 케어 진입 스크립트 (껍데기): mock.json 을 읽어 카드만 렌더링 */
(function () {
  "use strict";

  var list = document.getElementById("care-list");

  function render(items) {
    list.textContent = "";
    items.forEach(function (item) {
      var li = document.createElement("li");
      li.className = "care-card";

      var title = document.createElement("p");
      title.className = "care-card-title";
      title.textContent = item.title;

      var desc = document.createElement("p");
      desc.className = "e-muted";
      desc.textContent = item.description || "";

      li.appendChild(title);
      li.appendChild(desc);
      list.appendChild(li);
    });
  }

  if (!EDU_CONFIG.USE_MOCK) {
    // TODO: EDU_CONFIG.API_BASE_URL 로 실제 API 연동
    BridgeApi('report').then(r=>{render([{title:'실제 플레이 기록',description:'수신 '+r.play.received+'판 / 유효 '+r.play.sessionCount+'판 / 보류 '+r.play.held+'판'},{title:'별도 합성 시연',description:r.example.sessionCount+'판 (실제 기록과 분리)'}]);const b=document.createElement('button');b.textContent='기록 이용 동의 철회';b.onclick=async()=>{if(confirm('기록 이용 동의를 철회할까요?')){await BridgeApi('withdraw',{});location.href='/';}};list.after(b)}).catch(()=>{list.textContent='기록 이용 동의 및 로그인 상태를 확인하세요.'});
    return;
  }

  fetch("./mock.json")
    .then(function (res) { return res.json(); })
    .then(function (data) { render(data.items || []); })
    .catch(function (err) {
      console.error("[care] mock load failed:", err);
      list.textContent = "데이터를 불러오지 못했습니다.";
    });
})();
