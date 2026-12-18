/*
 * 지도 화면의 데이터 읽기와 장소 묶기.
 * - 기본: ../../data/institutions.json (+ districts.json). 읽지 못하면 ./mock.json [예시] 로 대체한다.
 * - 같은 locationKey 의 기관은 장소(place) 하나로 묶는다. (마커 하나 + 상세카드에 여러 서비스)
 * - scope: point → 장소 / citywide → "서울 어디서나 이용" 카드 / district → 구 정보 패널(지도 마커 없음)
 * - 좌표는 JSON 에 공공데이터 값(provided)이 있을 때만 쓴다. 나머지는 map.js 가 실시간으로 조회해 메모리에만 둔다.
 */
(function (global) {
  "use strict";

  var INSTITUTIONS_URL = "../../data/institutions.json";
  var DISTRICTS_URL = "../../data/districts.json";
  var MOCK_URL = "./mock.json";

  function getJson(url) {
    return fetch(url).then(function (res) {
      if (!res.ok) throw new Error(url + " " + res.status);
      return res.json();
    });
  }

  // 예전 mock.json 형식({ items: [{ id, name, type, address, hours }] })을 기관 형식으로 맞춘다. 좌표·검색어는 없다.
  function fromMock(data) {
    return (data.items || []).map(function (m) {
      return {
        id: m.id,
        name: m.name,
        category: m.type,
        program: null,
        description: null,
        target: null,
        cost: null,
        howToApply: null,
        phone: null,
        assessment: null,
        district: null,
        address: m.address,
        lat: null,
        lng: null,
        scope: "point",
        source: "[예시]",
        checkedAt: "[ ]",
        note: null,
        specialization: null,
        locationKey: null,
        geocodeQuery: null,
        keywordQuery: null,
        hours: m.hours || null
      };
    });
  }

  function load() {
    var districtsPromise = getJson(DISTRICTS_URL).catch(function () { return []; });
    return getJson(INSTITUTIONS_URL)
      .then(function (items) {
        if (!Array.isArray(items) || !items.length) throw new Error("institutions.json is empty");
        return districtsPromise.then(function (districts) {
          return { items: items, districts: Array.isArray(districts) ? districts : [], source: "institutions" };
        });
      })
      .catch(function (err) {
        console.warn("[map] institutions.json 을 읽지 못해 mock.json 으로 대체합니다:", err);
        return getJson(MOCK_URL).then(function (data) {
          return { items: fromMock(data), districts: [], source: "mock", error: err && err.message ? String(err.message) : "unknown" };
        });
      });
  }

  function hasCoord(it) {
    return typeof it.lat === "number" && typeof it.lng === "number";
  }

  function buildPlaces(items) {
    var places = [];
    var byKey = {};
    var citywide = [];
    var districtScope = [];

    items.forEach(function (it) {
      if (it.scope === "citywide") { citywide.push(it); return; }
      if (it.scope === "district") { districtScope.push(it); return; }

      var key = it.locationKey ? "loc:" + it.locationKey : "item:" + it.id;
      var p = byKey[key];
      if (!p) {
        p = byKey[key] = {
          key: key,
          items: [],
          district: it.district || null,
          address: it.address || null,
          geocodeQuery: null,
          keywordQuery: null,
          lat: null,
          lng: null,
          state: "pending", // pending(조회 전·중) | ok | failed | nomap(목록 전용 모드)
          method: null,
          dist: null
        };
        places.push(p);
      }
      p.items.push(it);
      if (!p.geocodeQuery && it.geocodeQuery) p.geocodeQuery = it.geocodeQuery;
      if (!p.keywordQuery && it.keywordQuery) p.keywordQuery = it.keywordQuery;
      if (p.lat === null && hasCoord(it)) { p.lat = it.lat; p.lng = it.lng; }
    });

    places.forEach(function (p) {
      if (p.lat !== null) p.state = "ok";
      else if (!p.geocodeQuery && !p.keywordQuery) p.state = "failed";
    });

    return { places: places, citywide: citywide, districtScope: districtScope };
  }

  global.MapData = { load: load, buildPlaces: buildPlaces };
})(window);
