/*
 * 지도 화면 표시용 라벨·문구 헬퍼 (순수 함수: 저장·전송·DOM 접근 없음).
 * - institutions.json 원문은 그대로 두고, 화면에 보일 때만 중립 표현으로 바꾼다. (비낙인 원칙)
 * - 아래 SPECS 의 value 는 JSON 원문과 맞추기 위한 키이고, 화면에는 label 만 보인다.
 */
(function (global) {
  "use strict";

  var CATEGORIES = {
    "특화기관": { label: "특화 기관", color: "#2B4C8C" },
    "교육지원청": { label: "교육지원청", color: "#0F766E" },
    "특수교육지원센터": { label: "특수교육지원센터", color: "#6D4C9F" },
    "병원": { label: "병원", color: "#B42318" },
    "지역아동센터": { label: "지역아동센터", color: "#9A6700" },
    "키움센터": { label: "키움센터", color: "#C2410C" },
    "특수학교": { label: "특수학교", color: "#475569" }
  };
  var CATEGORY_ORDER = ["특화기관", "교육지원청", "특수교육지원센터", "병원", "지역아동센터", "키움센터", "특수학교"];
  var FALLBACK_COLOR = "#5F6B7A";

  // 특화 정도: JSON 원문 값 → 화면 라벨
  var SPECS = [
    { value: "경계선지능 전용", label: "전용" },
    { value: "경계선지능 포함", label: "함께 이용" },
    { value: "느린 학습자 전용", label: "느린 학습자 전용" },
    { value: "일반 아동 대상", label: "일반 아동 대상" }
  ];

  /** 본문 텍스트를 화면용으로 바꾼다. 원문 데이터는 건드리지 않는다. */
  function soften(text) {
    if (typeof text !== "string") return text;
    return text
      .replace(/경계[선성]\s*지능인?/g, "느린 학습자")
      .replace(/\(?\s*IQ\s*\d+\s*[~\-–]\s*\d+\s*\)?/gi, "(기준은 기관에 확인)")
      .replace(/기준\s*중위소득\s*\d+\s*%\s*이하/g, "소득 기준 있음(기관에 확인)");
  }

  function categoryLabel(category) {
    var c = CATEGORIES[category];
    return c ? c.label : soften(category || "");
  }

  function categoryColor(category) {
    var c = CATEGORIES[category];
    return c ? c.color : FALLBACK_COLOR;
  }

  function specLabel(value) {
    for (var i = 0; i < SPECS.length; i++) {
      if (SPECS[i].value === value) return SPECS[i].label;
    }
    return soften(value || "");
  }

  function isFree(cost) {
    return typeof cost === "string" && /^\s*무료/.test(cost);
  }

  // 검사·상담 안내가 "있다"고 적힌 경우만 true. "없음", "확인 필요", "구마다 다름"은 제외한다.
  function hasAssessInfo(text) {
    if (typeof text !== "string") return false;
    var t = text.trim();
    return !!t && !/^(없음|확인 필요|구마다 다름)/.test(t);
  }

  /** 하버사인 공식 (km) */
  function haversineKm(lat1, lng1, lat2, lng2) {
    var R = 6371;
    var rad = Math.PI / 180;
    var dLat = (lat2 - lat1) * rad;
    var dLng = (lng2 - lng1) * rad;
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function formatKm(km) {
    return (km < 10 ? km.toFixed(1) : String(Math.round(km))) + "km";
  }

  /** 문자열 안의 전화번호를 찾는다. 예: "02-733-8950", "1588-5700", 맨 앞의 "120" */
  function phones(text) {
    var out = [];
    if (typeof text !== "string") return out;
    var re = /\d{2,4}-\d{3,4}(?:-\d{4})?/g;
    var m;
    while ((m = re.exec(text))) {
      if (out.indexOf(m[0]) === -1) out.push(m[0]);
    }
    if (!out.length) {
      var s = /^\s*(1\d{2})(?=\s|\(|$)/.exec(text);
      if (s) out.push(s[1]);
    }
    return out;
  }

  /** 구청 누리집 값을 안전한 https 링크로 바꾼다. 주소 형식이 아니면 null. */
  function websiteHref(site) {
    if (typeof site !== "string") return null;
    var s = site.trim();
    if (/^https:\/\/\S+$/i.test(s)) return s;
    if (/^[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(s)) return "https://" + s;
    return null;
  }

  // 선 아이콘 (24x24 좌표, 선 1.75, currentColor). 이모지 대신 쓴다. 화면 크기는 16~18px.
  var SVG_NS = "http://www.w3.org/2000/svg";
  var ICON_SHAPES = {
    pin: [
      ["path", { d: "M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z" }],
      ["circle", { cx: "12", cy: "10", r: "2.5" }]
    ],
    phone: [
      ["path", { d: "M6.5 3.5h3l1.5 4-2 1.2a11 11 0 0 0 5.3 5.3l1.2-2 4 1.5v3a2 2 0 0 1-2 2A15 15 0 0 1 4.5 5.5a2 2 0 0 1 2-2z" }]
    ],
    check: [["path", { d: "M5 12.5l4.5 4.5L19 7.5" }]],
    x: [["path", { d: "M6 6l12 12M18 6L6 18" }]]
  };

  function icon(name, size) {
    var shapes = ICON_SHAPES[name] || [];
    var px = String(size || 16);
    var svg = document.createElementNS(SVG_NS, "svg");
    var attrs = {
      "class": "map-icon", width: px, height: px, viewBox: "0 0 24 24", fill: "none",
      stroke: "currentColor", "stroke-width": "1.75", "stroke-linecap": "round", "stroke-linejoin": "round",
      "aria-hidden": "true", focusable: "false"
    };
    Object.keys(attrs).forEach(function (k) { svg.setAttribute(k, attrs[k]); });
    shapes.forEach(function (s) {
      var node = document.createElementNS(SVG_NS, s[0]);
      Object.keys(s[1]).forEach(function (k) { node.setAttribute(k, s[1][k]); });
      svg.appendChild(node);
    });
    return svg;
  }

  global.MapLabels = {
    icon: icon,
    CATEGORY_ORDER: CATEGORY_ORDER,
    SPECS: SPECS,
    soften: soften,
    categoryLabel: categoryLabel,
    categoryColor: categoryColor,
    specLabel: specLabel,
    isFree: isFree,
    hasAssessInfo: hasAssessInfo,
    haversineKm: haversineKm,
    formatKm: formatKm,
    phones: phones,
    websiteHref: websiteHref
  };
})(window);
