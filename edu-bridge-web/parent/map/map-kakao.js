/*
 * 카카오맵 JavaScript SDK 래퍼.
 * - 키는 parent/map/kakao-config.js (window.KAKAO_CONFIG.JS_KEY) 에서만 읽는다. 키 값을 출력·저장하지 않는다.
 * - 좌표·주소 검색 결과는 메모리에만 두고 localStorage·sessionStorage·파일에 저장하지 않는다.
 * - SDK 는 libraries=services,clusterer 로 불러온다. 실패하면 reject 하고, 호출한 쪽이 목록 전용 모드로 바꾼다.
 */
(function (global) {
  "use strict";

  var SDK_URL = "https://dapi.kakao.com/v2/maps/sdk.js";
  var SEOUL_CENTER = { lat: 37.5665, lng: 126.978 };

  var kk = null;
  var map = null;
  var clusterer = null;
  var geocoder = null;
  var placesSvc = null;
  var userMarker = null;
  var circle = null;
  var markers = [];
  var selectedMarker = null;
  var imageCache = {};
  var districtCenters = {};
  // 진단용 상태 (키 값은 담지 않는다). sdk: idle | skipped | loading | success | timeout | failed
  var diag = { sdk: "idle", servicesOk: null };

  function readKey() {
    var cfg = global.KAKAO_CONFIG || {};
    var candidates = [cfg.JS_KEY, cfg.jsKey, cfg.appKey, cfg.appkey, global.KAKAO_JS_KEY, global.KAKAO_APP_KEY, global.KAKAO_MAP_KEY];
    for (var i = 0; i < candidates.length; i++) {
      if (typeof candidates[i] === "string" && candidates[i].trim()) return candidates[i].trim();
    }
    return "";
  }

  function load(timeoutMs) {
    return new Promise(function (resolve, reject) {
      var key = readKey();
      if (!key) { diag.sdk = "skipped"; reject(new Error("no-key")); return; }
      diag.sdk = "loading";
      var done = false;
      var timer = setTimeout(function () { fail("timeout"); }, timeoutMs || 10000);
      function ok() {
        if (done) return;
        done = true;
        clearTimeout(timer);
        diag.sdk = "success";
        kk = global.kakao.maps;
        diag.servicesOk = !!kk.services;
        if (!kk.services) { reject(new Error("no-services")); return; }
        resolve();
      }
      function fail(reason) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        diag.sdk = reason === "timeout" ? "timeout" : "failed";
        reject(new Error(reason));
      }

      if (global.kakao && global.kakao.maps && global.kakao.maps.services) {
        global.kakao.maps.load(ok);
        return;
      }
      var s = document.createElement("script");
      s.async = true;
      s.src = SDK_URL + "?appkey=" + encodeURIComponent(key) + "&libraries=services,clusterer&autoload=false";
      s.onload = function () {
        if (!global.kakao || !global.kakao.maps) { fail("load-failed"); return; }
        global.kakao.maps.load(ok);
      };
      s.onerror = function () { fail("load-failed"); };
      document.head.appendChild(s);
    });
  }

  function createMap(container) {
    map = new kk.Map(container, { center: new kk.LatLng(SEOUL_CENTER.lat, SEOUL_CENTER.lng), level: 8 });
    clusterer = new kk.MarkerClusterer({ map: map, averageCenter: true, minLevel: 6 });
    geocoder = new kk.services.Geocoder();
    placesSvc = new kk.services.Places();
    return map;
  }

  function inSeoul(lat, lng) {
    return lat >= 37.42 && lat <= 37.72 && lng >= 126.76 && lng <= 127.19;
  }

  // 서울 안이고(좌표 범위 + 주소에 "서울"), 구를 알면 주소에 그 구가 들어 있는 결과만 쓴다.
  function acceptable(addressText, lat, lng, district) {
    if (isNaN(lat) || isNaN(lng) || !inSeoul(lat, lng)) return false;
    var t = String(addressText || "");
    if (t.indexOf("서울") === -1) return false;
    if (district && t.indexOf(district) === -1) return false;
    return true;
  }

  /**
   * 장소 하나의 좌표를 실시간으로 구한다.
   * query = { address: geocodeQuery|null, keyword: keywordQuery|null }
   * done(result|null, info)
   *   result = { lat, lng, method: "address" | "keyword" }
   *   info   = { address, keyword }  각 검색의 Kakao 상태값(OK / ZERO_RESULT / ERROR), 검색하지 않았으면 NO_QUERY,
   *            결과는 있었지만 서울·해당 구 밖이라 버렸으면 OUT_OF_AREA. (좌표는 담지 않는다)
   */
  function resolve(query, district, done) {
    var S = kk.services.Status;
    var info = { address: query.address ? "-" : "NO_QUERY", keyword: query.keyword ? "-" : "NO_QUERY" };

    function tryKeyword() {
      if (!query.keyword) { done(null, info); return; }
      placesSvc.keywordSearch(query.keyword, function (data, status) {
        info.keyword = status;
        if (status === S.OK) {
          for (var i = 0; i < data.length; i++) {
            var lat = parseFloat(data[i].y);
            var lng = parseFloat(data[i].x);
            if (acceptable((data[i].road_address_name || "") + " " + (data[i].address_name || ""), lat, lng, district)) {
              done({ lat: lat, lng: lng, method: "keyword" }, info);
              return;
            }
          }
          info.keyword = "OUT_OF_AREA";
        }
        done(null, info);
      }, { size: 5 });
    }

    if (!query.address) { tryKeyword(); return; }
    geocoder.addressSearch(query.address, function (result, status) {
      info.address = status;
      if (status === S.OK) {
        for (var i = 0; i < result.length; i++) {
          var lat = parseFloat(result[i].y);
          var lng = parseFloat(result[i].x);
          if (acceptable(result[i].address_name, lat, lng, district)) {
            done({ lat: lat, lng: lng, method: "address" }, info);
            return;
          }
        }
        info.address = "OUT_OF_AREA";
      }
      tryKeyword();
    });
  }

  function pinImage(color, selected) {
    var cacheKey = color + (selected ? "!" : "");
    if (imageCache[cacheKey]) return imageCache[cacheKey];
    var w = selected ? 40 : 32;
    var h = selected ? 52 : 42;
    var stroke = selected ? "#1B2130" : "#FFFFFF";
    var svg = "<svg xmlns='http://www.w3.org/2000/svg' width='" + w + "' height='" + h + "' viewBox='0 0 32 42'>" +
      "<path d='M16 1C8 1 2 7 2 15c0 10 14 26 14 26s14-16 14-26C30 7 24 1 16 1z' fill='" + color + "' stroke='" + stroke + "' stroke-width='2'/>" +
      "<circle cx='16' cy='15' r='5' fill='#FFFFFF'/></svg>";
    var img = new kk.MarkerImage(
      "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg),
      new kk.Size(w, h),
      { offset: new kk.Point(w / 2, h) }
    );
    imageCache[cacheKey] = img;
    return img;
  }

  function clearMarkers() {
    if (clusterer) clusterer.clear();
    if (selectedMarker) selectedMarker.setMap(null);
    selectedMarker = null;
    markers = [];
  }

  /** list: [{ id, lat, lng, color, title }]. 선택한 기관은 노랑 핀으로 따로 두고 클러스터에 묶지 않는다. */
  function setMarkers(list, selectedId, onClick) {
    if (!map) return;
    clearMarkers();
    list.forEach(function (p) {
      var isSel = p.id === selectedId;
      var marker = new kk.Marker({
        position: new kk.LatLng(p.lat, p.lng),
        image: isSel ? pinImage("#F4C24E", true) : pinImage(p.color, false),
        title: p.title,
        zIndex: isSel ? 10 : 1
      });
      kk.event.addListener(marker, "click", function () { onClick(p.id); });
      if (isSel) {
        marker.setMap(map);
        selectedMarker = marker;
      } else {
        markers.push(marker);
      }
    });
    clusterer.addMarkers(markers);
  }

  function panTo(lat, lng, level) {
    if (!map) return;
    // 카카오맵 level 은 숫자가 클수록 멀리 보인다. 너무 멀리 있으면 level 까지 가까이 당긴다.
    if (level && map.getLevel() > level) map.setLevel(level);
    map.panTo(new kk.LatLng(lat, lng));
  }

  function resetView() {
    if (!map) return;
    map.setLevel(8);
    map.setCenter(new kk.LatLng(SEOUL_CENTER.lat, SEOUL_CENTER.lng));
  }

  function fitPoints(pts) {
    if (!map || !pts.length) return;
    if (pts.length === 1) {
      map.setLevel(5);
      map.setCenter(new kk.LatLng(pts[0].lat, pts[0].lng));
      return;
    }
    var bounds = new kk.LatLngBounds();
    pts.forEach(function (p) { bounds.extend(new kk.LatLng(p.lat, p.lng)); });
    map.setBounds(bounds);
  }

  /** 구 이름으로 지도를 옮긴다. 구 중심은 실시간 검색 후 메모리에만 둔다. 못 찾으면 기관 좌표로 맞춘다. */
  function focusDistrict(name, pts) {
    if (!map) return;
    function go(c) {
      map.setLevel(6);
      map.setCenter(new kk.LatLng(c.lat, c.lng));
    }
    if (districtCenters[name]) { go(districtCenters[name]); return; }
    geocoder.addressSearch("서울특별시 " + name, function (result, status) {
      if (status === kk.services.Status.OK && result[0]) {
        var lat = parseFloat(result[0].y);
        var lng = parseFloat(result[0].x);
        if (!isNaN(lat) && !isNaN(lng) && inSeoul(lat, lng)) {
          districtCenters[name] = { lat: lat, lng: lng };
          go(districtCenters[name]);
          return;
        }
      }
      fitPoints(pts);
    });
  }

  function userImage() {
    var svg = "<svg xmlns='http://www.w3.org/2000/svg' width='28' height='28' viewBox='0 0 28 28'>" +
      "<circle cx='14' cy='14' r='12' fill='#FFFFFF'/><circle cx='14' cy='14' r='8' fill='#2B4C8C'/></svg>";
    return new kk.MarkerImage(
      "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg),
      new kk.Size(28, 28),
      { offset: new kk.Point(14, 14) }
    );
  }

  function fitCircle(radiusKm, pos) {
    try {
      map.setBounds(circle.getBounds());
    } catch (e) {
      map.setLevel(radiusKm <= 1 ? 5 : radiusKm <= 3 ? 7 : 8);
      map.setCenter(pos);
    }
  }

  function clearUser() {
    if (userMarker) userMarker.setMap(null);
    if (circle) circle.setMap(null);
    userMarker = null;
    circle = null;
  }

  /** 내 위치 마커와 반경 원을 그린다. 좌표는 이 모듈 변수에만 잠깐 두고 저장하지 않는다. */
  function showUser(lat, lng, radiusKm) {
    if (!map) return;
    clearUser();
    var pos = new kk.LatLng(lat, lng);
    userMarker = new kk.Marker({ position: pos, image: userImage(), title: "내 위치", zIndex: 20 });
    userMarker.setMap(map);
    circle = new kk.Circle({
      center: pos,
      radius: radiusKm * 1000,
      strokeWeight: 2,
      strokeColor: "#2B4C8C",
      strokeOpacity: 0.8,
      fillColor: "#2B4C8C",
      fillOpacity: 0.1
    });
    circle.setMap(map);
    fitCircle(radiusKm, pos);
  }

  function setRadius(radiusKm) {
    if (!map || !circle) return;
    circle.setRadius(radiusKm * 1000);
    fitCircle(radiusKm, userMarker.getPosition());
  }

  function relayout() {
    if (map) map.relayout();
  }

  /** 진단용: 설정 객체 존재 여부와 키 '길이'만 알려 준다. 키 값은 돌려주지 않는다. */
  function configInfo() {
    var cfg = global.KAKAO_CONFIG;
    return { exists: !!cfg && typeof cfg === "object", keyLength: readKey().length };
  }

  global.MapKakao = {
    config: configInfo,
    diag: function () { return { sdk: diag.sdk, servicesOk: diag.servicesOk }; },
    hasKey: function () { return !!readKey(); },
    load: load,
    createMap: createMap,
    resolve: resolve,
    setMarkers: setMarkers,
    panTo: panTo,
    resetView: resetView,
    focusDistrict: focusDistrict,
    showUser: showUser,
    setRadius: setRadius,
    clearUser: clearUser,
    relayout: relayout
  };
})(window);
