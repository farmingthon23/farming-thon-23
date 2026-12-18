/*
 * 숏폼 카드 세로 스와이프 뷰어 (전역 EduReels)
 * - 외부 라이브러리 없음. 마크업은 index.html 의 #feed-reels, 스타일은 feed.css 의 .feed-reels-* / .feed-reels__*.
 * - 터치: CSS scroll-snap(y mandatory) 으로 처리. 마우스: 위/아래 드래그(손을 떼면 이전/다음 카드로).
 *   보조: 마우스 휠, 키보드 ArrowUp / ArrowDown, 닫기는 × 버튼 · ESC · (PC) 바깥 여백 클릭.
 * - BGM: <audio> 1개를 계속 재사용(loop). open() 은 배너 버튼 클릭 안에서 동기로 호출되므로
 *   그 클릭이 브라우저의 오디오 재생 제스처가 된다. 카드가 바뀌면 IntersectionObserver 가 알려 주고, 카드별 곡으로 바꾼다.
 * - 닫거나 탭이 숨겨지면(visibilitychange) 즉시 정지한다.
 *
 * 사용: EduReels.init(queue)  // queue = EduFeedQueue.buildShortformQueue(...) 결과 ({ image, alt, bgm, ... }[])
 *       EduReels.open()       // 반드시 사용자 클릭 핸들러 안에서 호출
 */
(function (global) {
  "use strict";

  var modal = document.getElementById("feed-reels");
  var track = document.getElementById("feed-reels-track");
  var countEl = document.getElementById("feed-reels-count");
  var hintEl = document.getElementById("feed-reels-hint");
  var muteBtn = document.getElementById("feed-reels-mute");
  var closeBtn = document.getElementById("feed-reels-close");
  if (!modal || !track || !countEl || !muteBtn || !closeBtn) return;

  var SWIPE_MIN = 48;          // 마우스 드래그로 넘김 판정하는 최소 이동(px)
  var WHEEL_LOCK_MS = 650;     // 휠 한 번에 한 장만 넘기기 위한 잠금 시간
  var BGM_DELAY_MS = 150;      // 빠르게 넘길 때 곡이 번갈아 시작되지 않도록 두는 짧은 지연
  var HINT_DEFAULT = "위아래로 넘겨 보세요";
  var HINT_LAST = "마지막 카드예요";

  var reduceMotion = !!(global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches);

  var cards = [];
  var slides = [];
  var index = 0;
  var opened = false;
  var lastFocus = null;
  var activeObserver = null;
  var loadObserver = null;

  var audio = null;            // 재사용하는 단 하나의 오디오 요소
  var currentSrc = "";
  var soundOn = true;          // 사용자가 소리를 켜 둔 상태인지
  var blocked = false;         // 브라우저가 자동 재생을 막았는지
  var fadeId = 0;
  var bgmTimer = null;
  var wheelLockUntil = 0;
  var drag = null;

  // ── BGM ─────────────────────────────────────────────────────
  function getAudio() {
    if (!audio) {
      audio = new Audio();
      audio.loop = true;
      audio.preload = "auto";
    }
    return audio;
  }

  function bgmOf(i) {
    return cards[i] && cards[i].bgm ? cards[i].bgm : "";
  }

  function fadeIn(a) {
    var id = ++fadeId;
    if (reduceMotion) { a.volume = 1; return; }
    a.volume = 0;
    var start = global.performance.now();
    function step(now) {
      if (id !== fadeId) return;
      var t = Math.min(1, Math.max(0, (now - start) / 600));
      a.volume = t;
      if (t < 1) global.requestAnimationFrame(step);
    }
    global.requestAnimationFrame(step);
  }

  function syncMute() {
    var on = soundOn && !blocked;
    muteBtn.textContent = on ? "소리 끄기" : "소리 켜기";
    muteBtn.setAttribute("aria-pressed", on ? "false" : "true");
  }

  function playBgm(src) {
    if (!opened || !soundOn || !src) return;
    var a = getAudio();
    if (currentSrc !== src) {
      currentSrc = src;
      a.src = src;
      fadeIn(a);
    }
    var p = a.play();
    if (p && typeof p.then === "function") {
      p.then(function () {
        if (blocked) { blocked = false; syncMute(); }
      }).catch(function (err) {
        // 곡을 빠르게 바꿀 때의 AbortError 는 정상이다. 자동 재생 차단만 표시한다.
        if (err && err.name === "NotAllowedError") { blocked = true; syncMute(); }
      });
    }
  }

  function pauseBgm() {
    fadeId++;
    if (audio) audio.pause();
  }

  function stopBgm() {
    fadeId++;
    window.clearTimeout(bgmTimer);
    if (!audio) return;
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    currentSrc = "";
  }

  function toggleSound() {
    if (soundOn && !blocked) {
      soundOn = false;
      pauseBgm();
    } else {
      soundOn = true;
      blocked = false;
      playBgm(bgmOf(index));
    }
    syncMute();
  }

  // ── 현재 카드 표시 ───────────────────────────────────────────
  function setIndex(i) {
    index = i;
    countEl.textContent = (i + 1) + " / " + cards.length;
    if (hintEl) hintEl.textContent = i === cards.length - 1 ? HINT_LAST : HINT_DEFAULT;
    window.clearTimeout(bgmTimer);
    bgmTimer = window.setTimeout(function () { playBgm(bgmOf(index)); }, BGM_DELAY_MS);
  }

  function goTo(i) {
    if (!cards.length) return;
    var next = Math.max(0, Math.min(cards.length - 1, i));
    setIndex(next);
    track.scrollTo({ top: next * track.clientHeight, behavior: reduceMotion ? "auto" : "smooth" });
  }

  // ── 슬라이드 만들기 ──────────────────────────────────────────
  function loadImage(img) {
    if (img.getAttribute("src") || !img.dataset.src) return;
    img.src = img.dataset.src;
  }

  function render(list) {
    cards = Array.isArray(list) ? list : [];
    slides = [];
    track.textContent = "";
    if (activeObserver) activeObserver.disconnect();
    if (loadObserver) loadObserver.disconnect();
    activeObserver = null;
    loadObserver = null;

    cards.forEach(function (card, n) {
      var slide = document.createElement("div");
      slide.className = "feed-reels__slide";
      slide.dataset.index = String(n);
      slide.setAttribute("role", "group");
      slide.setAttribute("aria-roledescription", "슬라이드");
      slide.setAttribute("aria-label", (n + 1) + " / " + cards.length);

      var img = document.createElement("img");
      img.className = "feed-reels__img";
      img.alt = card.alt || "";
      img.draggable = false;
      img.setAttribute("draggable", "false");
      img.decoding = "async";
      img.dataset.src = card.image;

      slide.appendChild(img);
      track.appendChild(slide);
      slides.push(slide);
    });

    if (!("IntersectionObserver" in global)) {
      // 관찰자를 쓸 수 없는 환경: 이미지를 모두 불러온다. (카운터·BGM 은 goTo 로 넘길 때만 갱신)
      slides.forEach(function (slide) { loadImage(slide.firstChild); });
      return;
    }

    // 현재 카드 ±1 장만 이미지를 불러온다. (카드 1장이 1MB 안팎이라 한꺼번에 받지 않는다)
    loadObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        loadImage(entry.target.firstChild);
        loadObserver.unobserve(entry.target);
      });
    }, { root: track, rootMargin: "100% 0px 100% 0px", threshold: 0 });

    // 화면에 60% 이상 보이는 카드가 바뀌면 카운터·BGM 을 갱신한다.
    activeObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!opened || !entry.isIntersecting || entry.intersectionRatio < 0.6) return;
        var i = Number(entry.target.dataset.index);
        if (i !== index) setIndex(i);
      });
    }, { root: track, threshold: [0.6] });

    slides.forEach(function (slide) {
      loadObserver.observe(slide);
      activeObserver.observe(slide);
    });
  }

  // ── 열기 / 닫기 ──────────────────────────────────────────────
  function open() {
    if (opened || !cards.length) return false;
    opened = true;
    lastFocus = document.activeElement;
    modal.hidden = false;
    document.documentElement.classList.add("feed-reels-lock");
    track.scrollTop = 0;
    setIndex(0);
    window.clearTimeout(bgmTimer);
    syncMute();
    playBgm(bgmOf(0)); // 클릭 제스처 안에서 바로 재생을 시작한다.
    closeBtn.focus({ preventScroll: true });
    return true;
  }

  function close() {
    if (!opened) return;
    opened = false;
    drag = null;
    track.classList.remove("is-dragging");
    stopBgm();
    modal.hidden = true;
    document.documentElement.classList.remove("feed-reels-lock");
    if (lastFocus && typeof lastFocus.focus === "function") lastFocus.focus({ preventScroll: true });
    lastFocus = null;
  }

  // ── 입력 ─────────────────────────────────────────────────────
  // 마우스 위/아래 드래그: 누른 채로 끌면 카드가 따라오고, 손을 떼면 이전/다음 카드로 붙는다. (터치는 기본 스크롤 스냅)
  track.addEventListener("pointerdown", function (e) {
    if (e.pointerType !== "mouse" || e.button !== 0) return;
    drag = { id: e.pointerId, y: e.clientY, top: track.scrollTop, from: index };
    track.classList.add("is-dragging");
    try { track.setPointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
  });

  track.addEventListener("pointermove", function (e) {
    if (!drag || e.pointerId !== drag.id) return;
    track.scrollTop = drag.top + (drag.y - e.clientY);
  });

  function endDrag(e, cancelled) {
    if (!drag || e.pointerId !== drag.id) return;
    var dy = drag.y - e.clientY;
    var from = drag.from;
    drag = null;
    track.classList.remove("is-dragging");
    if (cancelled || Math.abs(dy) < SWIPE_MIN) goTo(from);
    else goTo(from + (dy > 0 ? 1 : -1));
  }
  track.addEventListener("pointerup", function (e) { endDrag(e, false); });
  track.addEventListener("pointercancel", function (e) { endDrag(e, true); });

  // 마우스 휠: 한 번에 한 장씩.
  modal.addEventListener("wheel", function (e) {
    if (!opened) return;
    e.preventDefault();
    var now = Date.now();
    if (Math.abs(e.deltaY) < 4 || now < wheelLockUntil) return;
    wheelLockUntil = now + WHEEL_LOCK_MS;
    goTo(index + (e.deltaY > 0 ? 1 : -1));
  }, { passive: false });

  document.addEventListener("keydown", function (e) {
    if (!opened) return;
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "ArrowDown") { e.preventDefault(); goTo(index + 1); return; }
    if (e.key === "ArrowUp") { e.preventDefault(); goTo(index - 1); return; }
    if (e.key === "Tab") {
      // 포커스가 뒤쪽 페이지로 빠지지 않도록 두 버튼 사이에서만 돈다.
      var active = document.activeElement;
      if (e.shiftKey && active === muteBtn) { e.preventDefault(); closeBtn.focus(); }
      else if (!e.shiftKey && active === closeBtn) { e.preventDefault(); muteBtn.focus(); }
      else if (active !== muteBtn && active !== closeBtn) { e.preventDefault(); muteBtn.focus(); }
    }
  });

  muteBtn.addEventListener("click", toggleSound);
  closeBtn.addEventListener("click", close);
  // PC: 9:16 스테이지 바깥(딤드 여백)을 누르면 닫는다.
  modal.addEventListener("click", function (e) { if (e.target === modal) close(); });

  // 탭이 숨겨지면 즉시 정지하고, 돌아오면 소리를 켜 둔 경우에만 이어서 재생한다.
  document.addEventListener("visibilitychange", function () {
    if (!opened) return;
    if (document.hidden) {
      window.clearTimeout(bgmTimer);
      pauseBgm();
    } else {
      playBgm(bgmOf(index));
    }
  });
  global.addEventListener("pagehide", stopBgm);

  syncMute();

  global.EduReels = {
    init: render,
    open: open,
    close: close,
    isOpen: function () { return opened; },
    size: function () { return cards.length; }
  };
})(window);
