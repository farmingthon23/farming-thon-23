/* =====================================================================
   adapters.js - 이 파일만 팀 공용 코드(shared/)와 맞닿는다.
   게임 코드는 아래 EduAdapters 의 함수만 부른다.
   shared/event-bus.js, shared/session.js 의 실제 이름을 확인해서 TODO 표시 부분만 고치면 된다.
   (게임 코드 안에는 저장·전송 코드를 넣지 않는다 - 이벤트만 발행한다)
   ===================================================================== */
(function(){
  'use strict';

  // ---- 1) 이벤트 발행 -------------------------------------------------
  // 발행하는 이벤트 이름과 내용은 child/README.md 의 "이벤트" 표를 참고.
  function publish(type, payload){
    const detail = {type: type, payload: payload, at: new Date().toISOString()};
    try{
      // TODO(이진우와 확인): shared/event-bus.js 가 내보내는 객체 이름과 함수 이름
      const bus = window.EduEventBus || window.EventBus || window.eventBus;
      if(bus){
        if(typeof bus.emit === 'function') bus.emit(type, payload);
        else if(typeof bus.publish === 'function') bus.publish(type, payload);
        else if(typeof bus.dispatch === 'function') bus.dispatch(type, payload);
      }
    }catch(e){ console.warn('[edu] event bus error', e); }
    // 이벤트 버스와 상관없이 화면 안에서도 들을 수 있게 같은 이벤트를 문서에 한 번 더 보낸다 (확인용)
    try{ document.dispatchEvent(new CustomEvent('edu-game-event', {detail: detail})); }catch(e){}
    if(!window.EDU_CONFIG || EDU_CONFIG.USE_MOCK) (window.__EDU_EVENTS = window.__EDU_EVENTS || []).push(detail);
    // 통합 화면(child/play)의 iframe 안에서 열렸다면, 게임이 끝났다는 사실만 바깥 화면에 알려 준다 (진행 n/10 자동 체크용).
    // 점수·정답률 같은 내용은 보내지 않는다. 끝까지 했는지(finished)만 보낸다.
    try{
      if(type === 'game_end' && window.parent && window.parent !== window){
        const lr = payload && payload.session && payload.session.level_result;
        window.parent.postMessage({source: 'edu-game', type: 'game_end', game_id: payload.game_id,
          status: payload.status, finished: !!(lr && lr.finished)}, location.origin);
      }
    }catch(e){}
  }

  // ---- 2) 지금 게임하는 아이 -----------------------------------------
  // 로그인 정보 입력은 다른 담당(auth/, shared/session.js)이다. 여기서는 아이 코드와 학년만 읽는다.
  function getChild(){
    if(window.EDU_CONFIG && EDU_CONFIG.CHILD_DEMO) return {child_id:"demo-child",grade:3};
    if(window.BridgeUser && BridgeUser.role === "child") return {child_id:BridgeUser.child,grade:BridgeUser.grade};
    if(window.EDU_CONFIG && !EDU_CONFIG.USE_MOCK) throw Error("아동 인증 필요");
    try{
      const s = window.EduSession || window.session;
      if(s){
        // 1순위: shared/session.js 의 getChild() = 지금 입장한 아이 {id, isDemo}.
        //        학년은 보호자 세션 get().children 에서 같은 아이의 grade 를 찾는다. (get() 자체는 child_id 가 아니라 activeChildId·childGrade 를 돌려준다)
        if(typeof s.getChild === 'function'){
          const c = s.getChild();
          if(c && c.id){
            const info = typeof s.get === 'function' ? s.get() : null;
            const kid = info && Array.isArray(info.children) ? info.children.filter(function(x){ return x && x.id === c.id; })[0] : null;
            const g = kid && kid.grade != null ? +kid.grade : (c.isDemo ? 3 : null);   // 데모 아이는 session.js 기본 학년(3)
            return {child_id: c.id, grade: g};
          }
        }
        // 2순위: 예전 모양(child_id / childId 필드)도 받아 준다.
        const info2 = typeof s.get === 'function' ? s.get() : (typeof s.current === 'function' ? s.current() : s);
        if(info2 && (info2.child_id || info2.childId)) return {child_id: info2.child_id || info2.childId, grade: info2.grade != null ? +info2.grade : null};
      }
    }catch(e){}
    return {child_id: 'demo-child', grade: null};   // EduSession 이 없는 화면(단독으로 연 경우)은 데모 세션
  }

  // ---- 3) 진행 상태(단계·실행 횟수) -----------------------------------
  // 지금은 브라우저(localStorage)에만 저장한다. 서버 저장은 이진우 모듈로 교체할 것.
  const key = id => 'edu-child-progress-' + id;
  function emptyProgress(child){
    return {child_id: child.child_id, grade: child.grade, levels: {}, runs_total: 0, runs_game: {}, last_form: {}, baseline_ms: null,
            stars: 0, cleared: {}, played_day: {}, last_game: null};   // 보상용(별·스티커·오늘의 게임). 분석 데이터가 아니다
  }
  function loadProgress(){
    const child = getChild();
    let p = null;
    try{ p = JSON.parse(localStorage.getItem(key(child.child_id)) || 'null'); }catch(e){}
    if(!p) p = emptyProgress(child);
    if(window.BridgeUser && !EDU_CONFIG.CHILD_DEMO){p.runs_total=BridgeUser.runs;p.runs_game=BridgeUser.counts||{};}
    p.child_id = child.child_id; p.grade = child.grade;
    if(p.stars == null) p.stars = 0;
    if(!p.cleared) p.cleared = {};
    if(!p.played_day) p.played_day = {};
    return p;
  }
  function saveProgress(p){
    try{ localStorage.setItem(key(p.child_id), JSON.stringify(p)); }catch(e){}
  }

  window.EduAdapters = {publish: publish, getChild: getChild, loadProgress: loadProgress, saveProgress: saveProgress};
})();
