/*
 * 보호자 지도 스크립트 (우리 동네 교육기관).
 * 데이터: ../../data/institutions.json (없으면 ./mock.json [예시]) → map-data.js
 * 라벨·거리 계산: map-labels.js / 카카오맵: map-kakao.js (키 파일 없거나 SDK 실패 시 목록 전용 모드)
 *
 * 원칙
 * - 좌표·내 위치는 메모리(state)에만 둔다. localStorage·sessionStorage·파일에 저장하지 않고 서버로 보내지 않는다.
 * - 저장함에는 EduSession.toggleSaved("map:<기관 id>") 로 id 만 보관한다.
 * - JSON 원문은 그대로 두고, 화면에 쓸 때만 MapLabels.soften 으로 중립 표현으로 바꾼다.
 * - 값이 "확인 필요"이면 그대로 보여 주고 채워 넣지 않는다. 모든 문구는 textContent 로만 넣는다.
 */
(function () {
  "use strict";

  var L = window.MapLabels;
  var D = window.MapData;
  var K = window.MapKakao;
  var RADII = [1, 3, 5];

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  var els = {
    q: $("map-q"), count: $("map-count"), list: $("map-list"), notice: $("map-notice"),
    nearBtn: $("map-near-btn"), district: $("map-district"),
    radius: $("map-radius"), radiusChips: $("map-radius-chips"), nearEnd: $("map-near-end"),
    fCategory: $("f-category"), fSpec: $("f-spec"), fFree: $("f-free"), fAssess: $("f-assess"),
    sheet: $("map-sheet"), sheetToggle: $("map-sheet-toggle"), sheetLabel: $("map-sheet-label"),
    citywide: $("map-citywide"), citywideSummary: $("map-citywide-summary"), citywideList: $("map-citywide-list"),
    dinfo: $("map-dinfo"), dinfoTitle: $("map-dinfo-title"), dinfoList: $("map-dinfo-list"),
    canvas: $("map-canvas"), fallback: $("map-fallback"), fallbackText: $("map-fallback-text"), banner: $("map-banner"), legend: $("map-legend"), legendList: $("map-legend-list"),
    detail: $("map-detail"), detailBody: $("map-detail-body"), detailStatus: $("map-detail-status"),
    detailClose: $("map-detail-close"),
    modal: $("map-modal"), modalAgree: $("map-modal-agree"), modalCancel: $("map-modal-cancel")
  };

  var state = {
    places: [], citywide: [], districtScope: [], districts: [], source: "",
    mapMode: "loading",          // loading | kakao | list
    category: "", spec: "", free: false, assess: false, query: "", district: "",
    near: null,                  // { lat, lng, radius } — 메모리에만 둔다
    selected: null,              // place.key 또는 "cw:<기관 id>"
    sheetOpen: false
  };
  var lastFocus = null;

  function savedKey(id) { return "map:" + id; }

  /* ───────── 표시용 문구 ───────── */
  function shortName(it) {
    return L.soften(it.name || "").replace(/^.*?\s·\s/, "").replace(/\s*\([^)]*\)\s*$/, "");
  }

  function placeTitle(p) {
    if (p.items.length === 1) return L.soften(p.items[0].name || "");
    var prefixes = p.items.map(function (it) { var m = /^(.*?)\s·\s/.exec(it.name || ""); return m ? m[1] : null; });
    var same = prefixes[0] && prefixes.every(function (x) { return x === prefixes[0]; });
    return same ? prefixes[0] + " 지역센터" : L.soften(p.address || "여러 서비스");
  }

  function placeMeta(p) {
    var cats = [];
    p.items.forEach(function (it) { var c = L.categoryLabel(it.category); if (cats.indexOf(c) === -1) cats.push(c); });
    var parts = [cats.join(" · ")];
    if (p.items.length > 1) parts.push(p.items.map(shortName).join(" · "));
    if (p.district) parts.push(p.district);
    return parts.join(" · ");
  }

  function placeStatusText(p) {
    if (p.state === "ok" || p.state === "nomap") return "";
    var incomplete = p.items.some(function (it) { return it.addressIncomplete; });
    return incomplete ? "지도 위치 확인 중 (주소 확인 필요)" : "지도 위치 확인 중";
  }

  /* ───────── 필터 ───────── */
  function itemMatches(it) {
    if (state.category && it.category !== state.category) return false;
    if (state.spec && it.specialization !== state.spec) return false;
    if (state.free && !L.isFree(it.cost)) return false;
    if (state.assess && !L.hasAssessInfo(it.assessment)) return false;
    var q = state.query.trim().toLowerCase();
    if (q) {
      var hay = [it.name, L.soften(it.name || ""), it.address, it.district, it.program].join(" ").toLowerCase();
      if (hay.indexOf(q) === -1) return false;
    }
    return true;
  }

  function placeMatches(p) {
    if (state.district && p.district !== state.district) return false;
    return p.items.some(itemMatches);
  }

  /** 지금 조건에 맞는 장소 목록. 내 주변 모드에서는 반경 안·거리순이고, 좌표를 아직 못 구한 곳 수를 함께 돌려준다. */
  function visiblePlaces() {
    var list = state.places.filter(placeMatches);
    var skipped = 0;
    if (state.near) {
      var inRange = [];
      list.forEach(function (p) {
        if (p.lat === null) { skipped++; return; }
        p.dist = L.haversineKm(state.near.lat, state.near.lng, p.lat, p.lng);
        if (p.dist <= state.near.radius) inRange.push(p);
      });
      inRange.sort(function (a, b) { return a.dist - b.dist; });
      list = inRange;
    } else {
      state.places.forEach(function (p) { p.dist = null; });
    }
    return { list: list, skipped: skipped };
  }

  function visibleCitywide() {
    return state.citywide.filter(itemMatches);
  }

  /* ───────── 필터 칩 ───────── */
  function renderChipGroup(container, options, current, onPick) {
    container.textContent = "";
    options.forEach(function (opt) {
      var btn = el("button", "e-chip", opt.label);
      btn.type = "button";
      btn.setAttribute("aria-pressed", opt.value === current ? "true" : "false");
      btn.addEventListener("click", function () { onPick(opt.value); });
      container.appendChild(btn);
    });
  }

  function renderFilters() {
    var present = {};
    state.places.forEach(function (p) { p.items.forEach(function (it) { present[it.category] = true; }); });
    state.citywide.forEach(function (it) { present[it.category] = true; });
    var cats = [{ value: "", label: "전체" }];
    L.CATEGORY_ORDER.forEach(function (c) { if (present[c]) cats.push({ value: c, label: L.categoryLabel(c) }); });
    Object.keys(present).forEach(function (c) {
      if (L.CATEGORY_ORDER.indexOf(c) === -1) cats.push({ value: c, label: L.categoryLabel(c) });
    });
    renderChipGroup(els.fCategory, cats, state.category, function (v) { state.category = v; renderFilters(); refresh(); });

    var specs = [{ value: "", label: "전체" }].concat(L.SPECS.map(function (s) { return { value: s.value, label: s.label }; }));
    renderChipGroup(els.fSpec, specs, state.spec, function (v) { state.spec = v; renderFilters(); refresh(); });

    els.fFree.setAttribute("aria-pressed", state.free ? "true" : "false");
    els.fAssess.setAttribute("aria-pressed", state.assess ? "true" : "false");
  }

  /* ───────── 목록 ───────── */
  function renderListItem(p, index) {
    var li = el("li");
    var btn = el("button", "map-item");
    btn.type = "button";
    btn.setAttribute("data-key", p.key);
    btn.setAttribute("aria-current", p.key === state.selected ? "true" : "false");

    var dot = el("span", "map-item__dot");
    dot.style.background = L.categoryColor(p.items[0].category);
    dot.setAttribute("aria-hidden", "true");
    dot.textContent = String(index + 1);

    var text = el("span", "map-item__text");
    text.appendChild(el("span", "map-item__name", placeTitle(p)));
    text.appendChild(el("span", "map-item__meta", placeMeta(p)));
    var status = placeStatusText(p);
    if (status) text.appendChild(el("span", "map-item__pending", status));
    if (p.dist !== null) text.appendChild(el("span", "map-item__dist", "내 위치에서 " + L.formatKm(p.dist)));

    btn.appendChild(dot);
    btn.appendChild(text);
    btn.addEventListener("click", function () { selectPlace(p.key, true); });
    li.appendChild(btn);
    els.list.appendChild(li);
  }

  /** 목록 안에서 위/아래 방향키로 항목을 옮긴다. (Home/End 포함) */
  function bindListKeys() {
    els.list.addEventListener("keydown", function (e) {
      var keys = ["ArrowDown", "ArrowUp", "Home", "End"];
      if (keys.indexOf(e.key) === -1) return;
      var buttons = Array.prototype.slice.call(els.list.querySelectorAll("button.map-item"));
      if (!buttons.length) return;
      var i = buttons.indexOf(document.activeElement);
      var next = e.key === "ArrowDown" ? i + 1 : e.key === "ArrowUp" ? i - 1 : e.key === "Home" ? 0 : buttons.length - 1;
      next = Math.max(0, Math.min(buttons.length - 1, next));
      e.preventDefault();
      buttons[next].focus();
    });
  }

  function emptyMessage(skipped) {
    if (state.near && skipped > 0) {
      return "반경 " + state.near.radius + "km 안에 위치가 확인된 기관이 아직 없어요. 반경을 넓히거나 구를 골라 보세요.";
    }
    if (state.near) return "반경 " + state.near.radius + "km 안에 맞는 기관이 없어요. 반경을 넓혀 보세요.";
    return "조건에 맞는 기관이 없어요. 종류나 검색어를 바꿔 보세요.";
  }

  function renderList(vis) {
    var scrollTop = els.list.scrollTop; // 좌표가 하나씩 확인되며 다시 그려도 스크롤이 맨 위로 튀지 않게 한다
    els.list.textContent = "";
    if (!vis.list.length) {
      els.list.appendChild(el("li", "map-empty", emptyMessage(vis.skipped)));
    } else {
      vis.list.forEach(renderListItem);
    }
    var cw = visibleCitywide().length;
    var msg = "장소 " + vis.list.length + "곳";
    if (cw) msg += " · 서울 어디서나 이용 " + cw + "건";
    if (state.near && vis.skipped) msg += " · 위치를 아직 찾지 못한 " + vis.skipped + "곳은 거리순에서 제외";
    els.count.textContent = msg;
    els.sheetLabel.textContent = (state.sheetOpen ? "목록 닫기" : "목록 열기") + " · " + vis.list.length + "곳";
    els.list.scrollTop = scrollTop;
  }

  /* ───────── 상세카드 ───────── */
  function addRow(dl, label, value) {
    if (value === null || value === undefined || !String(value).trim()) return null;
    dl.appendChild(el("dt", null, label));
    var dd = el("dd", null, L.soften(String(value)));
    dl.appendChild(dd);
    return dd;
  }

  function addPhoneRow(dl, label, value) {
    if (value === null || value === undefined || !String(value).trim()) return;
    var text = String(value).trim();
    var nums = L.phones(text);
    dl.appendChild(el("dt", null, label));
    var dd = el("dd");
    if (!(nums.length === 1 && text === nums[0])) dd.appendChild(el("span", "map-kv__text", L.soften(text)));
    nums.forEach(function (n) {
      var a = el("a", "map-tel");
      a.appendChild(L.icon("phone", 16));
      a.appendChild(el("span", null, n));
      a.href = "tel:" + n.replace(/[^0-9+]/g, "");
      a.setAttribute("aria-label", "전화 걸기 " + n);
      dd.appendChild(a);
    });
    dl.appendChild(dd);
  }

  function refreshHeaderCount() {
    var count = EduSession.getSaved().length;
    var tag = document.querySelector(".e-hdr__saved .e-tag");
    if (tag) tag.textContent = String(count);
    var link = document.querySelector(".e-hdr__saved");
    if (link) link.setAttribute("aria-label", "저장함 " + count + "개");
  }

  function saveButton(it) {
    var btn = el("button", "e-btn e-btn--line map-save");
    btn.type = "button";
    function paint() {
      var saved = EduSession.isSaved(savedKey(it.id));
      btn.textContent = "";
      if (saved) btn.appendChild(L.icon("check", 16));
      btn.appendChild(el("span", null, saved ? "저장됨" : "저장하기"));
      btn.setAttribute("aria-pressed", saved ? "true" : "false");
      btn.setAttribute("aria-label", (saved ? "저장함에서 빼기: " : "저장함에 담기: ") + L.soften(it.name || ""));
    }
    paint();
    btn.addEventListener("click", function () {
      if (EduSession.get().isGuest) { location.href="../../auth/parent-login.html"; return; }
      var now = EduSession.toggleSaved(savedKey(it.id));
      paint();
      refreshHeaderCount();
      els.detailStatus.textContent = now ? "저장함에 담았어요." : "저장함에서 뺐어요.";
    });
    return btn;
  }

  function renderItemBlock(it, showName) {
    var box = el("section", "map-svc");
    var head = el("div", "map-svc__head");
    head.appendChild(el("span", "e-tag", L.categoryLabel(it.category)));
    if (it.specialization) head.appendChild(el("span", "map-svc__spec", L.specLabel(it.specialization)));
    box.appendChild(head);
    if (showName) box.appendChild(el("h3", "map-svc__name", L.soften(it.name || "")));

    var dl = el("dl", "map-kv");
    addRow(dl, "특화 프로그램", it.program);
    addRow(dl, "하는 일", it.description);
    addRow(dl, "대상", it.target);
    addRow(dl, "비용", it.cost);
    addRow(dl, "신청·이용 방법", it.howToApply);
    addPhoneRow(dl, "문의처", it.phone);
    addRow(dl, "상담·검사 안내", it.assessment);
    if (it.scope === "citywide" && !it.hours) addRow(dl, "이용 장소", it.locationText);
    addRow(dl, "운영 시간", it.hours);
    addRow(dl, "출처·확인일", (it.source || "확인 필요") + " · 확인일 " + (it.checkedAt || "확인 필요"));
    addRow(dl, "주의", it.note);
    box.appendChild(dl);
    box.appendChild(saveButton(it));
    return box;
  }

  function findPlace(key) {
    for (var i = 0; i < state.places.length; i++) if (state.places[i].key === key) return state.places[i];
    return null;
  }

  function routeLink(p) {
    if (p.lat === null) {
      return el("p", "map-route map-route--off", "지도 위치를 확인하면 길찾기를 쓸 수 있어요.");
    }
    var a = el("a", "e-btn e-btn--primary map-route", "카카오맵에서 길찾기");
    a.href = "https://map.kakao.com/link/to/" + encodeURIComponent(placeTitle(p)) + "," + p.lat + "," + p.lng;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.setAttribute("aria-label", placeTitle(p) + " 길찾기, 카카오맵이 새 창으로 열려요");
    return a;
  }

  var lastDetailSig = "";
  function renderDetail() {
    var key = state.selected;
    var place = null;
    var items = [];
    if (key && key.indexOf("cw:") === 0) {
      items = state.citywide.filter(function (it) { return "cw:" + it.id === key; });
    } else if (key) {
      place = findPlace(key);
      items = place ? place.items : [];
    }
    if (!items.length) {
      lastDetailSig = "";
      els.detail.hidden = true;
      return;
    }
    // 같은 내용이면 다시 그리지 않는다. (위치 확인이 진행되는 동안 저장 안내 문구·포커스가 사라지지 않게)
    var sig = key + "|" + (place ? place.state + "|" + place.method : "");
    if (sig === lastDetailSig && !els.detail.hidden) return;
    lastDetailSig = sig;
    els.detailBody.textContent = "";
    els.detailStatus.textContent = "";

    els.detailBody.appendChild(el("h2", "map-detail__name", place ? placeTitle(place) : L.soften(items[0].name || "")));
    if (place) {
      if (place.address) els.detailBody.appendChild(el("p", "map-detail__row", "주소 · " + L.soften(place.address)));
      var st = placeStatusText(place);
      if (st) els.detailBody.appendChild(el("p", "map-detail__row map-detail__row--pending", st));
      if (place.method === "keyword") {
        els.detailBody.appendChild(el("p", "map-detail__row e-muted", "위치는 장소 이름으로 찾았어요. 실제 위치와 조금 다를 수 있어요."));
      }
      if (state.mapMode === "kakao") els.detailBody.appendChild(routeLink(place));
    }
    items.forEach(function (it) { els.detailBody.appendChild(renderItemBlock(it, !!place && items.length > 1)); });
    els.detail.hidden = false;
  }

  /* ───────── 서울 어디서나 이용 ───────── */
  function renderCitywide() {
    var shown = visibleCitywide();
    els.citywide.hidden = !state.citywide.length;
    els.citywideSummary.textContent = "서울 어디서나 이용 (" + shown.length + "건)";
    els.citywideList.textContent = "";
    if (!shown.length) {
      els.citywideList.appendChild(el("p", "map-empty-inline", "조건에 맞는 항목이 없어요."));
      return;
    }
    shown.forEach(function (it) {
      var b = el("button", "map-cw");
      b.type = "button";
      b.setAttribute("aria-current", ("cw:" + it.id) === state.selected ? "true" : "false");
      b.appendChild(el("span", "map-cw__name", L.soften(it.name || "")));
      b.appendChild(el("span", "map-cw__meta", L.categoryLabel(it.category) + (it.cost ? " · " + L.soften(it.cost) : "")));
      b.addEventListener("click", function () { selectKey("cw:" + it.id, false); });
      els.citywideList.appendChild(b);
    });
  }

  /* ───────── 구 정보 패널 ───────── */
  function renderDistrictInfo() {
    var name = state.district;
    els.dinfo.hidden = !name;
    if (!name) return;
    var info = null;
    state.districts.forEach(function (d) { if (d.district === name) info = d; });
    els.dinfoTitle.textContent = name + " 안내";
    var dl = els.dinfoList;
    dl.textContent = "";
    if (!info) {
      addRow(dl, "안내", "이 구의 안내 정보가 아직 없어요.");
      return;
    }
    if (info.eduOffice) addRow(dl, "관할 교육지원청", /교육지원청/.test(info.eduOffice) ? info.eduOffice : info.eduOffice + " 교육지원청");
    addPhoneRow(dl, "특수교육지원센터 전화", info.specialEdPhone);
    addPhoneRow(dl, "드림스타트 문의", info.dreamStart);
    if (info.website) {
      dl.appendChild(el("dt", null, "구청 누리집"));
      var dd = el("dd");
      var href = L.websiteHref(info.website);
      if (href) {
        var a = el("a", "map-link", String(info.website));
        a.href = href;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.setAttribute("aria-label", name + " 누리집, 새 창으로 열려요");
        dd.appendChild(a);
      } else {
        dd.textContent = String(info.website);
      }
      dl.appendChild(dd);
    }
    if (info.localInstitutions && String(info.localInstitutions).trim() !== "-") {
      addRow(dl, "구 안에 있는 기관·사업", info.localInstitutions);
    }
    state.districtScope.forEach(function (it) { addRow(dl, "드림스타트 이용 방법", it.howToApply); });
    addRow(dl, "참고", info.note);
  }

  /* ───────── 선택 · 지도 모드 · 화면 갱신 ───────── */
  var refreshTimer = null;
  function scheduleRefresh() {
    if (refreshTimer) return;
    refreshTimer = setTimeout(function () { refreshTimer = null; refresh(); }, 150);
  }

  function setNotice(text) { els.notice.textContent = text || ""; }

  function setMapMode(mode, message) {
    state.mapMode = mode;
    els.canvas.hidden = mode !== "kakao";
    els.fallback.hidden = mode === "kakao";
    els.canvas.parentNode.classList.toggle("is-list", mode !== "kakao");
    els.fallbackText.textContent = message || "";
  }

  // 지도를 쓸 수 없는 이유별 사용자 안내 한 줄. (키 값·내부 주소는 담지 않는다)
  var MAP_MSG = {
    "no-key": "지도 키 파일이 없어 지도 없이 목록으로 보여 드려요.",
    "no-services": "지도의 장소 검색 기능을 불러오지 못해 지도 없이 목록으로 보여 드려요.",
    "timeout": "지도를 불러오는 데 시간이 오래 걸려 목록으로 보여 드려요.",
    "load-failed": "지도를 불러오지 못해 목록으로 보여 드려요."
  };
  var MSG_NO_QUERY = "이 목록에는 지도 위치를 찾을 주소 정보가 없어요. 목록과 상세 안내는 그대로 볼 수 있어요.";

  // 지도가 떠 있는 상태에서 지도 영역 위에 보여 주는 안내 한 줄
  function setBanner(text) {
    els.banner.textContent = text || "";
    els.banner.hidden = !text;
  }

  function isNarrow() { return window.matchMedia("(max-width: 767px)").matches; }

  function setSheet(open) {
    state.sheetOpen = open;
    els.sheet.classList.toggle("is-open", open);
    els.sheetToggle.setAttribute("aria-expanded", open ? "true" : "false");
    els.sheetLabel.textContent = (open ? "목록 닫기" : "목록 열기") + " · " + visiblePlaces().list.length + "곳";
  }

  function selectKey(key, pan) {
    state.selected = key;
    refresh();
    if (pan && state.mapMode === "kakao") {
      var p = findPlace(key);
      if (p && p.lat !== null) K.panTo(p.lat, p.lng, 5);
    }
    if (isNarrow() && state.sheetOpen) setSheet(false); // 모바일: 목록을 접어 지도와 상세카드를 보여 준다
  }
  function selectPlace(key, pan) { selectKey(key, pan); }

  function updateMarkers(list) {
    if (state.mapMode !== "kakao") return;
    var pts = [];
    list.forEach(function (p) {
      if (p.lat === null) return;
      pts.push({ id: p.key, lat: p.lat, lng: p.lng, color: L.categoryColor(p.items[0].category), title: placeTitle(p) });
    });
    K.setMarkers(pts, state.selected, function (key) { selectKey(key, false); });
  }

  function refresh() {
    var active = document.activeElement;
    var activeKey = active && active.getAttribute ? active.getAttribute("data-key") : null;
    var vis = visiblePlaces();
    if (state.selected) {
      var stillThere = state.selected.indexOf("cw:") === 0
        ? visibleCitywide().some(function (it) { return "cw:" + it.id === state.selected; })
        : vis.list.some(function (p) { return p.key === state.selected; });
      if (!stillThere) state.selected = null;
    }
    renderList(vis);
    renderCitywide();
    renderDistrictInfo();
    renderDetail();
    updateMarkers(vis.list);
    if (activeKey) {
      var again = document.querySelector('[data-key="' + activeKey.replace(/"/g, "") + '"]');
      if (again) again.focus();
    }
  }

  /* ───────── 좌표는 열릴 때 실시간으로만 조회 (메모리에만 보관) ───────── */
  // 동시에 보내는 요청은 3개 이하로 제한하고, 하나가 끝나면 다음을 보낸다. (429 방지)
  var GEO_CONCURRENCY = 3;

  function resolveAll() {
    var queue = state.places.filter(function (p) { return p.state === "pending"; });
    var active = 0;
    var failed = 0;
    var D2 = window.MapDebug;
    if (D2) D2.startGeo(queue.length);

    if (!queue.length) return; // 찾을 주소 정보가 없는 경우의 안내는 startMap 에서 이미 보여 줬다

    function finish(p, res, info) {
      active--;
      if (res) {
        p.lat = res.lat; p.lng = res.lng; p.method = res.method; p.state = "ok";
      } else {
        p.state = "failed";
        failed++;
      }
      if (D2) D2.recordGeo(placeTitle(p), res ? res.method : null, info);
      scheduleRefresh();
      pump();
    }

    function start(p) {
      active++;
      try {
        K.resolve({ address: p.geocodeQuery, keyword: p.keywordQuery }, p.district, function (res, info) { finish(p, res, info); });
      } catch (e) {
        console.warn("[map] 위치 검색 오류:", e);
        finish(p, null, { address: "ERROR", keyword: "ERROR" });
      }
    }

    function pump() {
      while (active < GEO_CONCURRENCY && queue.length) start(queue.shift());
      if (!active && !queue.length && failed) {
        setBanner("일부 장소의 위치를 찾지 못했어요. 목록과 상세 안내는 그대로 볼 수 있어요.");
      }
    }
    pump();
  }

  function startMap() {
    var anyQuery = state.places.some(function (p) { return p.geocodeQuery || p.keywordQuery || p.lat !== null; });
    K.load(10000).then(function () {
      setMapMode("kakao");
      K.createMap(els.canvas);
      refresh();
      if (!anyQuery && state.source === "institutions") {
        // 지도는 뜨지만 찾을 주소 정보가 없는 경우: 지도 영역에 한 줄 안내 (python scripts/build-institutions.py 재실행 필요)
        setBanner(MSG_NO_QUERY);
      }
      resolveAll();
    }).catch(function (err) {
      var reason = err && err.message ? err.message : "load-failed";
      console.info("[map] 목록 전용 모드:", reason, "(진단: 주소 끝에 ?debug=1)");
      setMapMode("list", MAP_MSG[reason] || MAP_MSG["load-failed"]);
      state.places.forEach(function (p) { if (p.state === "pending") p.state = "nomap"; });
      refresh();
      if (window.MapDebug) window.MapDebug.refresh();
    });
  }

  /* ───────── 내 주변 보기 (위치 동의) ───────── */
  function renderRadius() {
    var opts = RADII.map(function (r) { return { value: r, label: r + "km" }; });
    renderChipGroup(els.radiusChips, opts, state.near ? state.near.radius : 0, function (r) {
      if (!state.near) return;
      state.near.radius = r;
      if (state.mapMode === "kakao") K.setRadius(r);
      renderRadius();
      refresh();
    });
  }

  function goDistrictChoice(message) {
    endNear(true);
    setNotice(message);
    els.district.focus();
  }

  function endNear(keepNotice) {
    state.near = null;
    if (state.mapMode === "kakao") K.clearUser();
    els.radius.hidden = true;
    if (!keepNotice) setNotice("");
    refresh();
  }

  function onPosition(pos) {
    var lat = pos.coords.latitude;
    var lng = pos.coords.longitude;
    if (state.mapMode !== "kakao") {
      goDistrictChoice("지도를 쓸 수 없어 거리순 목록을 만들 수 없어요. 구를 선택해 주세요.");
      return;
    }
    // 위치는 이 변수에만 두고, 저장하거나 전송하지 않는다.
    state.near = { lat: lat, lng: lng, radius: 3 };
    state.district = "";
    els.district.value = "";
    els.radius.hidden = false;
    renderRadius();
    K.showUser(lat, lng, state.near.radius);
    setNotice("내 주변 " + state.near.radius + "km 안의 기관을 가까운 순서로 보여 드려요.");
    refresh();
    if (isNarrow()) setSheet(true);
  }

  function onPositionError() {
    goDistrictChoice("위치를 사용할 수 없어요. 구를 선택해 주세요.");
  }

  function requestPosition() {
    if (!navigator.geolocation) { onPositionError(); return; }
    setNotice("현재 위치를 확인하고 있어요. 잠시만 기다려 주세요.");
    navigator.geolocation.getCurrentPosition(onPosition, onPositionError, {
      enableHighAccuracy: true,
      timeout: 10000,
      maximumAge: 0
    });
  }

  /* ───────── 안내 모달 ───────── */
  function openModal() {
    lastFocus = document.activeElement;
    els.modal.hidden = false;
    els.modalAgree.focus();
  }

  function closeModal() {
    els.modal.hidden = true;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  function onModalKey(e) {
    if (els.modal.hidden) return;
    if (e.key === "Escape") { closeModal(); return; }
    if (e.key !== "Tab") return;
    var first = els.modalAgree;
    var last = els.modalCancel;
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  /* ───────── 구 선택 ───────── */
  function fillDistricts() {
    var names = state.districts.map(function (d) { return d.district; });
    if (!names.length) {
      state.places.forEach(function (p) { if (p.district && names.indexOf(p.district) === -1) names.push(p.district); });
    }
    names = names.filter(Boolean).sort(function (a, b) { return a.localeCompare(b, "ko"); });
    names.forEach(function (n) {
      var o = el("option", null, n);
      o.value = n;
      els.district.appendChild(o);
    });
    els.district.parentNode.hidden = !names.length;
  }

  function onDistrictChange() {
    state.district = els.district.value;
    if (state.near) endNear(false);
    setNotice(state.district ? state.district + "의 기관을 보여 드려요." : "");
    refresh();
    if (state.mapMode !== "kakao") return;
    if (!state.district) { K.resetView(); return; }
    var pts = visiblePlaces().list.filter(function (p) { return p.lat !== null; })
      .map(function (p) { return { lat: p.lat, lng: p.lng }; });
    K.focusDistrict(state.district, pts);
  }

  /* ───────── 범례: 유형별 핀 색과 중립 라벨 (지도에 있는 유형만) ───────── */
  function renderLegend() {
    var present = {};
    state.places.forEach(function (p) { p.items.forEach(function (it) { present[it.category] = true; }); });
    var order = L.CATEGORY_ORDER.filter(function (c) { return present[c]; });
    Object.keys(present).forEach(function (c) { if (order.indexOf(c) === -1) order.push(c); });

    els.legendList.textContent = "";
    order.forEach(function (c) {
      var li = el("li", "map-legend__item");
      var dot = el("span", "map-legend__dot");
      dot.style.background = L.categoryColor(c);
      dot.setAttribute("aria-hidden", "true");
      li.appendChild(dot);
      li.appendChild(el("span", null, L.categoryLabel(c)));
      els.legendList.appendChild(li);
    });
    var sel = el("li", "map-legend__item");
    var selDot = el("span", "map-legend__dot map-legend__dot--selected");
    selDot.setAttribute("aria-hidden", "true");
    sel.appendChild(selDot);
    sel.appendChild(el("span", null, "선택한 기관"));
    els.legendList.appendChild(sel);

    els.legend.hidden = !order.length;
    if (isNarrow()) els.legend.open = false; // 좁은 화면에서는 접어 두어 지도를 가리지 않는다
  }

  /* ───────── 이벤트 연결 ───────── */
  function bindEvents() {
    $("map-search-form").addEventListener("submit", function (e) {
      e.preventDefault();
      state.query = els.q.value;
      refresh();
    });
    els.q.addEventListener("input", function () { state.query = els.q.value; refresh(); });

    els.fFree.addEventListener("click", function () { state.free = !state.free; renderFilters(); refresh(); });
    els.fAssess.addEventListener("click", function () { state.assess = !state.assess; renderFilters(); refresh(); });

    els.district.addEventListener("change", onDistrictChange);
    els.nearBtn.addEventListener("click", openModal);
    els.nearEnd.addEventListener("click", function () { endNear(false); });
    els.modalCancel.addEventListener("click", function () {
      closeModal();
      setNotice("위치를 사용하지 않아요. 구를 선택해 주세요.");
    });
    els.modalAgree.addEventListener("click", function () {
      closeModal(); // 포커스를 눌렀던 버튼으로 돌려놓고 위치를 요청한다
      requestPosition();
    });
    els.modal.addEventListener("click", function (e) { if (e.target === els.modal) closeModal(); });
    document.addEventListener("keydown", onModalKey);

    els.detailClose.addEventListener("click", function () { state.selected = null; refresh(); });
    els.sheetToggle.addEventListener("click", function () { setSheet(!state.sheetOpen); });
    window.addEventListener("resize", function () { K.relayout(); });
    bindListKeys();
  }

  /* ───────── 시작 ───────── */
  function showLoadError() {
    els.count.textContent = "";
    els.list.textContent = "";
    var li = el("li", "map-empty", "기관 정보를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.");
    li.setAttribute("role", "alert");
    var retry = el("button", "e-btn e-btn--line", "다시 불러오기");
    retry.type = "button";
    retry.addEventListener("click", function () { window.location.reload(); });
    li.appendChild(document.createElement("br"));
    li.appendChild(retry);
    els.list.appendChild(li);
    setMapMode("list", "기관 정보를 불러오지 못해 지도를 표시할 수 없어요.");
  }

  function init() {
    bindEvents();
    els.count.textContent = "기관 정보를 불러오는 중이에요…";
    els.canvas.hidden = true;
    if (window.MapDebug && window.MapDebug.enabled) window.MapDebug.mount(els.canvas.parentNode); // ?debug=1 일 때만

    // TODO: EDU_CONFIG.USE_MOCK=false 이면 EDU_CONFIG.API_BASE_URL 의 기관 API 로 교체한다.
    //       지금은 두 모드 모두 정적 파일(../../data/institutions.json)을 읽고, 읽지 못하면 ./mock.json 으로 대체한다.
    D.load().then(function (data) {
      var built = D.buildPlaces(data.items);
      state.places = built.places;
      state.citywide = built.citywide;
      state.districtScope = built.districtScope;
      state.districts = data.districts;
      state.source = data.source;
      if (data.source === "mock") setNotice("[예시] 데이터로 보여 드려요. 실제 기관 정보는 data/institutions.json 을 만든 뒤 나타나요.");
      if (window.MapDebug) window.MapDebug.setData(data.source, data.error, state.places);
      fillDistricts();
      var region=EDU_CONFIG.USE_MOCK?"":(EduSession.get().parent.region||"");
      var match=Array.from(els.district.options).find(o=>o.value&&region.includes(o.value));
      if(match){els.district.value=match.value;state.district=match.value;}
      renderLegend();
      renderFilters();
      refresh();
      startMap();
    }).catch(function (err) {
      console.error("[map] 데이터 로드 실패:", err);
      showLoadError();
    });
  }

  init();
})();
