/*
 * 지도 진단 패널 (주소 끝에 ?debug=1 이 있을 때만 동작).
 * - 지도 오른쪽 위에 작은 패널을 띄우고 6개 항목을 통과/실패 아이콘과 한 줄 사유로 보여 준다. 같은 내용을 console.table 로도 출력한다.
 * - 키 값은 절대 출력하지 않는다. (키 '길이'만) 좌표와 내 위치도 표시하지 않고, 어디에도 저장하지 않는다. (메모리에만)
 * - ?debug=1 이 없으면 아무 것도 만들지 않는다.
 */
(function (global) {
  "use strict";

  var enabled = /(?:^|[?&])debug=1(?:&|$)/.test(global.location.search);
  var state = { data: null, geo: null };
  var panel = null;
  var body = null;
  var printTimer = null;
  var collapsed = false;

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  var HINT_SDK = "키 종류(JavaScript 키), 카카오맵 사용 설정 ON, 현재 주소(location.origin)가 JavaScript SDK 도메인에 등록됐는지 확인하세요.";

  function dataRow() {
    var dt = state.data;
    var row = { no: "5", label: "institutions.json" };
    if (!dt) { row.status = "wait"; row.reason = "불러오는 중…"; }
    else if (dt.source !== "institutions") {
      row.status = "fail";
      row.reason = "읽지 못해 [예시] mock 으로 대체했어요" + (dt.error ? " (" + dt.error + ")" : "") + ". 파일 경로와 서버 루트를 확인하세요.";
    } else if (dt.points === 0 || dt.withGeocode === 0) {
      row.status = "fail";
      row.reason = "읽음 · point 장소 " + dt.points + "곳 · geocodeQuery 있는 장소 " + dt.withGeocode + "곳. python scripts/build-institutions.py 를 다시 실행하세요.";
    } else {
      row.status = "ok";
      row.reason = "읽음 · point 장소 " + dt.points + "곳 · geocodeQuery 있는 장소 " + dt.withGeocode + "곳 · keywordQuery 있는 장소 " + dt.withKeyword + "곳";
    }
    return row;
  }

  function geoRow() {
    var g = state.geo;
    var row = { no: "6", label: "좌표 변환" };
    if (!g) { row.status = "wait"; row.reason = "지도와 데이터가 준비되면 시작해요."; return row; }
    var counts = "주소 검색 성공 " + g.addr + " / 키워드 검색 성공 " + g.kw + " / 실패 " + g.fail;
    if (g.done < g.total) { row.status = "wait"; row.reason = "진행 중 " + g.done + "/" + g.total + " · " + counts; }
    else { row.status = g.fail === 0 ? "ok" : "fail"; row.reason = "완료 " + g.done + "/" + g.total + " · " + counts; }
    return row;
  }

  /** 화면과 console.table 이 같은 표를 쓴다. status: ok | fail | wait */
  function buildRows() {
    var K = global.MapKakao;
    var origin = global.location.origin;
    var isHttp = /^https?:$/.test(global.location.protocol);
    var rows = [];

    rows.push({
      no: "1", label: "페이지 주소", status: isHttp ? "ok" : "fail",
      reason: isHttp ? "http(s)로 열렸어요 (" + global.location.protocol + ")" : "file:// 로 열렸어요. Live Server 주소로 여세요."
    });

    var cfg = K ? K.config() : { exists: false, keyLength: 0 };
    rows.push({
      no: "2", label: "키 설정 파일", status: cfg.exists && cfg.keyLength > 0 ? "ok" : "fail",
      reason: !cfg.exists ? "window.KAKAO_CONFIG 없음 (kakao-config.js 가 없거나 읽지 못했어요)"
        : cfg.keyLength === 0 ? "KAKAO_CONFIG 는 있지만 JavaScript 키가 비어 있어요 (키 길이 0)"
        : "KAKAO_CONFIG 있음 · 키 길이 " + cfg.keyLength
    });

    var d = K ? K.diag() : { sdk: "idle", servicesOk: null };
    var sdk = { no: "3", label: "SDK 로딩" };
    if (d.sdk === "success") { sdk.status = "ok"; sdk.reason = "성공 · origin " + origin; }
    else if (d.sdk === "timeout") { sdk.status = "fail"; sdk.reason = "시간 초과. " + HINT_SDK + " origin: " + origin; }
    else if (d.sdk === "failed") { sdk.status = "fail"; sdk.reason = "실패. " + HINT_SDK + " origin: " + origin; }
    else if (d.sdk === "skipped") { sdk.status = "fail"; sdk.reason = "키가 없어 불러오지 않았어요. origin: " + origin; }
    else { sdk.status = "wait"; sdk.reason = "불러오는 중… origin: " + origin; }
    rows.push(sdk);

    var svc = { no: "4", label: "kakao.maps.services" };
    if (d.servicesOk === true) { svc.status = "ok"; svc.reason = "있음"; }
    else if (d.servicesOk === false) { svc.status = "fail"; svc.reason = "없음. SDK 주소의 libraries=services 가 빠졌어요."; }
    else { svc.status = "wait"; svc.reason = "SDK 로딩 뒤에 확인해요."; }
    rows.push(svc);

    rows.push(dataRow());
    rows.push(geoRow());
    return rows;
  }

  function statusIcon(status) {
    var wrap = el("span", "map-dbg__mark map-dbg__mark--" + status);
    if (status === "ok") wrap.appendChild(global.MapLabels.icon("check", 16));
    else if (status === "fail") wrap.appendChild(global.MapLabels.icon("x", 16));
    else wrap.textContent = "…";
    return wrap;
  }

  function statusWord(status) { return status === "ok" ? "통과" : status === "fail" ? "실패" : "대기"; }

  function render() {
    if (!enabled || !body) return;
    var rows = buildRows();
    body.textContent = "";
    var ul = el("ul", "map-dbg__list");
    rows.forEach(function (r) {
      var li = el("li", "map-dbg__row");
      li.appendChild(statusIcon(r.status));
      var text = el("div", "map-dbg__text");
      text.appendChild(el("strong", null, r.no + ". " + r.label + " · " + statusWord(r.status)));
      text.appendChild(el("span", null, r.reason));
      li.appendChild(text);
      ul.appendChild(li);
    });
    body.appendChild(ul);

    var g = state.geo;
    if (g && g.failures.length) {
      var box = el("div", "map-dbg__fails");
      box.appendChild(el("strong", null, "좌표를 못 찾은 장소 " + g.failures.length + "곳"));
      var fl = el("ul");
      g.failures.forEach(function (f) {
        fl.appendChild(el("li", null, f.name + " — 주소 검색 " + f.address + " / 키워드 검색 " + f.keyword));
      });
      box.appendChild(fl);
      body.appendChild(box);
    }
    schedulePrint(rows);
  }

  function schedulePrint(rows) {
    if (printTimer) clearTimeout(printTimer);
    printTimer = setTimeout(function () {
      printTimer = null;
      console.table(rows.map(function (r) { return { "항목": r.no + ". " + r.label, "결과": statusWord(r.status), "사유": r.reason }; }));
      var g = state.geo;
      if (g && g.failures.length) {
        console.table(g.failures.map(function (f) { return { "장소": f.name, "주소 검색": f.address, "키워드 검색": f.keyword }; }));
      }
    }, 400);
  }

  function mount(host) {
    if (!enabled || panel) return;
    panel = el("aside", "map-dbg");
    panel.setAttribute("aria-label", "지도 진단 패널");
    var head = el("div", "map-dbg__head");
    head.appendChild(el("span", "map-dbg__title", "지도 진단"));
    var toggle = el("button", "map-dbg__toggle", "접기");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", "true");
    toggle.addEventListener("click", function () {
      collapsed = !collapsed;
      body.hidden = collapsed;
      toggle.textContent = collapsed ? "펼치기" : "접기";
      toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
    });
    head.appendChild(toggle);
    panel.appendChild(head);
    body = el("div", "map-dbg__body");
    panel.appendChild(body);
    host.appendChild(panel);
    render();
  }

  /** 데이터 요약. places: 장소 배열(map-data 의 buildPlaces 결과) */
  function setData(source, error, places) {
    if (!enabled) return;
    var withGeocode = 0;
    var withKeyword = 0;
    places.forEach(function (p) { if (p.geocodeQuery) withGeocode++; if (p.keywordQuery) withKeyword++; });
    state.data = { source: source, error: error || "", points: places.length, withGeocode: withGeocode, withKeyword: withKeyword };
    render();
  }

  function startGeo(total) {
    if (!enabled) return;
    state.geo = { total: total, done: 0, addr: 0, kw: 0, fail: 0, failures: [] };
    render();
  }

  /** 장소 하나의 변환 결과. 좌표는 받지 않고 방식과 상태값만 기록한다. */
  function recordGeo(name, method, info) {
    if (!enabled || !state.geo) return;
    var g = state.geo;
    g.done++;
    if (method === "address") g.addr++;
    else if (method === "keyword") g.kw++;
    else {
      g.fail++;
      g.failures.push({ name: name, address: info ? info.address : "-", keyword: info ? info.keyword : "-" });
    }
    render();
  }

  global.MapDebug = { enabled: enabled, mount: mount, setData: setData, startGeo: startGeo, recordGeo: recordGeo, refresh: render };
})(window);
