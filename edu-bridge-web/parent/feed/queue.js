/*
 * 숏폼 카드 큐 생성 (전역 EduFeedQueue)
 * - 외부 라이브러리 없음. DOM·네트워크에 의존하지 않는 순수 함수만 둔다. (feed.js 가 호출)
 *
 * buildShortformQueue(cards, options) → 정렬 + BGM 배정이 끝난 새 배열 (입력 cards 는 바꾸지 않는다)
 *
 *   cards   [{ id, category: "education" | "learning-guide", image, alt }, ...]
 *   options
 *     mode            "baseline"(기본) | "ratio"
 *                     · baseline : 카드 전체를 균등하게 무작위 셔플한다. (카테고리 가중 없음, 모든 카드 확률 동일)
 *                     · ratio    : guideRatio 로 learning-guide 노출 비중을 맞춘다.
 *                     · mode 를 생략하고 guideRatio 에 숫자만 넘기면 자동으로 "ratio" 로 동작한다.
 *     guideRatio      null(기본) | 0~1   큐 안에서 learning-guide 카드가 차지할 비율. 예) 0.25, 0.3
 *                     카드를 중복 없이 한 번씩만 쓰므로, 비율을 맞추려고 남는 쪽 카드를 큐에서 덜어낸다.
 *     minGuideGap     (ratio) learning-guide 카드 사이에 최소로 끼울 education 카드 수. 기본 2
 *     firstGuideAfter (ratio) 첫 learning-guide 카드 앞에 최소로 둘 education 카드 수. 기본 1
 *     weights         (ratio) { 카드id: 숫자 } 값이 클수록 같은 카테고리 안에서 먼저 뽑힌다. 기본 1
 *     bgm             BGM 경로 배열. 카드마다 하나씩 랜덤 배정(바로 앞 카드와 같은 곡은 피함)
 *     random          () => 0~1 난수 함수 (테스트용). 기본 Math.random
 *
 * 추후 2×2 매트릭스(Q1~Q4) 결과는 guideRatio / weights 값만 바꿔 넘기면 된다. 이 파일은 고치지 않는다.
 * USE_MOCK=false 일 때 서버(FastAPI)가 이미 정렬한 배열은 buildShortformQueue 를 거치지 않고
 * assignBgm(cards, bgmList) 만 호출해 BGM 만 붙인다.
 */
(function (global) {
  "use strict";

  var GUIDE = "learning-guide";

  function normalizeRatio(value) {
    if (typeof value !== "number" || !isFinite(value)) return null;
    return Math.max(0, Math.min(1, value));
  }

  function normalizeCount(value, fallback) {
    return typeof value === "number" && isFinite(value) && value >= 0 ? Math.floor(value) : fallback;
  }

  /** Fisher–Yates 균등 셔플 (새 배열 반환). */
  function shuffle(list, random) {
    var out = list.slice();
    for (var i = out.length - 1; i > 0; i--) {
      var j = Math.floor(random() * (i + 1));
      var tmp = out[i];
      out[i] = out[j];
      out[j] = tmp;
    }
    return out;
  }

  function weightOf(card, weights) {
    var w = weights ? weights[card.id] : 1;
    return typeof w === "number" && isFinite(w) && w > 0 ? w : 1;
  }

  /** 가중 무작위 정렬(Efraimidis–Spirakis). 가중치가 모두 같으면 균등 셔플과 같다. */
  function weightedShuffle(list, weights, random) {
    return list
      .map(function (card) {
        var u = Math.max(random(), 1e-12);
        return { card: card, key: Math.pow(u, 1 / weightOf(card, weights)) };
      })
      .sort(function (a, b) { return b.key - a.key; })
      .map(function (entry) { return entry.card; });
  }

  /** 카드를 중복 없이 쓰면서 guideRatio 에 가장 가까운 education / guide 장수를 구한다. (둘 다 1장 이상일 때만 호출) */
  function pickCounts(eduTotal, guideTotal, ratio) {
    if (ratio <= 0) return { edu: eduTotal, guide: 0 };
    if (ratio >= 1) return { edu: 0, guide: guideTotal };
    var total = Math.min(eduTotal / (1 - ratio), guideTotal / ratio);
    var guide = Math.min(guideTotal, Math.max(1, Math.round(total * ratio)));
    var edu = Math.min(eduTotal, Math.round((guide * (1 - ratio)) / ratio));
    return { edu: edu, guide: guide };
  }

  /**
   * guide 카드를 education 카드 사이에 흩뿌린다.
   * guide 앞뒤 구간(g+1개)에 education 장수를 배분: 첫 구간 ≥ firstAfter, 사이 구간 ≥ minGap, 남는 장수는 무작위 배분.
   */
  function interleave(edus, guides, minGap, firstAfter, random) {
    var g = guides.length;
    var e = edus.length;
    if (!g) return edus.slice();
    if (!e) return guides.slice();

    var first = Math.min(firstAfter, e);
    var gap = g === 1 ? 0 : minGap;
    if (g > 1 && first + gap * (g - 1) > e) gap = Math.floor((e - first) / (g - 1));

    var buckets = [];
    var used = 0;
    var i;
    for (i = 0; i <= g; i++) {
      var min = i === 0 ? first : i < g ? gap : 0;
      buckets.push(min);
      used += min;
    }
    for (var left = e - used; left > 0; left--) {
      buckets[Math.floor(random() * buckets.length)]++;
    }

    var out = [];
    var cursor = 0;
    for (i = 0; i <= g; i++) {
      for (var n = 0; n < buckets[i]; n++) out.push(edus[cursor++]);
      if (i < g) out.push(guides[i]);
    }
    return out;
  }

  function withBgm(card, bgm) {
    var out = {};
    Object.keys(card).forEach(function (key) { out[key] = card[key]; });
    out.bgm = bgm;
    return out;
  }

  /** 카드마다 BGM 을 하나씩 랜덤 배정한다. 곡이 2개 이상이면 바로 앞 카드와 같은 곡은 피한다. */
  function assignBgm(cards, bgmList, random) {
    var rand = typeof random === "function" ? random : Math.random;
    var songs = Array.isArray(bgmList) ? bgmList.filter(Boolean) : [];
    var prev = null;
    return (Array.isArray(cards) ? cards : []).map(function (card) {
      var pool = songs.filter(function (song) { return song !== prev; });
      if (!pool.length) pool = songs;
      var pick = pool.length ? pool[Math.floor(rand() * pool.length)] : null;
      prev = pick;
      return withBgm(card, pick);
    });
  }

  function buildShortformQueue(cards, options) {
    var opts = options || {};
    var random = typeof opts.random === "function" ? opts.random : Math.random;
    var ratio = normalizeRatio(opts.guideRatio);
    var mode = opts.mode || (ratio === null ? "baseline" : "ratio");

    var valid = (Array.isArray(cards) ? cards : []).filter(function (card) { return card && card.image; });
    var edus = valid.filter(function (card) { return card.category !== GUIDE; });
    var guides = valid.filter(function (card) { return card.category === GUIDE; });

    var ordered;
    if (mode === "baseline" || ratio === null || !edus.length || !guides.length) {
      // 기본값: 카테고리 구분 없이 카드 전체를 균등 셔플 (모든 카드가 같은 확률)
      ordered = shuffle(valid, random);
    } else {
      var counts = pickCounts(edus.length, guides.length, ratio);
      ordered = interleave(
        weightedShuffle(edus, opts.weights, random).slice(0, counts.edu),
        weightedShuffle(guides, opts.weights, random).slice(0, counts.guide),
        normalizeCount(opts.minGuideGap, 2),
        normalizeCount(opts.firstGuideAfter, 1),
        random
      );
    }
    return assignBgm(ordered, opts.bgm, random);
  }

  global.EduFeedQueue = {
    buildShortformQueue: buildShortformQueue,
    assignBgm: assignBgm
  };
})(window);
