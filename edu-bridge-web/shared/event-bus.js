/*
 * 간단한 Pub/Sub 껍데기 (전역 EduEventBus)
 * 사용 예:
 *   const off = EduEventBus.on("topic", function (payload) { ... });
 *   EduEventBus.emit("topic", { a: 1 });
 *   off(); // 구독 해제
 */
(function (global) {
  "use strict";

  const listeners = {};

  global.EduEventBus = {
    on: function (topic, handler) {
      (listeners[topic] = listeners[topic] || []).push(handler);
      return function () {
        global.EduEventBus.off(topic, handler);
      };
    },
    off: function (topic, handler) {
      listeners[topic] = (listeners[topic] || []).filter(function (h) {
        return h !== handler;
      });
    },
    emit: function (topic, payload) {
      (listeners[topic] || []).slice().forEach(function (h) {
        try {
          h(payload);
        } catch (err) {
          console.error("[event-bus] handler error on '" + topic + "':", err);
        }
      });
    }
  };
})(window);

// STEP09 v4: 게임 종료 이벤트 구독 및 영속 전송 대기열.
(function(){
  if (!window.EDU_CONFIG || EDU_CONFIG.USE_MOCK || EDU_CONFIG.CHILD_DEMO) return;
  const open = () => new Promise((resolve,reject)=>{
    const r=indexedDB.open('edu-outbox-v4',1);
    r.onupgradeneeded=()=>r.result.createObjectStore('records',{keyPath:'id'});
    r.onsuccess=()=>resolve(r.result); r.onerror=()=>reject(r.error);
  });
  async function op(mode,fn){const db=await open();return new Promise((resolve,reject)=>{
    const t=db.transaction('records',mode), r=fn(t.objectStore('records'));
    t.oncomplete=()=>{db.close();resolve(r.result)};t.onabort=t.onerror=()=>{db.close();reject(t.error)};
  });}
  let busy=false;
  async function flush(){
    if(busy || !window.BridgeUser || BridgeUser.role!=='child' || !BridgeUser.consent) return;
    busy=true;try{
      const scope=BridgeUser.queue;
      for(const row of await op('readonly',s=>s.getAll())){
        if(row.scope!==scope) continue;
        const raw=await crypto.subtle.decrypt({name:'AES-GCM',iv:row.iv,additionalData:new TextEncoder().encode(scope)},row.key,row.data);
        try { await BridgeApi('sessions',JSON.parse(new TextDecoder().decode(raw))); } catch(e) { if(e.status===401 || e.status===403) break; if(e.status===422 || e.status===409){notice('전송 보류 기록이 있습니다.');continue;} throw e; }
        await op('readwrite',s=>s.delete(row.id));
      }
    }finally{busy=false;}
  }
  async function enqueue(session){
    if(!window.BridgeUser || BridgeUser.role!=='child' || !BridgeUser.consent || !BridgeUser.queue) throw Error('인증 필요');
    if(!session || session.child_id!==BridgeUser.child || session.grade!==BridgeUser.grade || typeof session.session_id!=='string') throw Error('기록 불일치');
    const scope=BridgeUser.queue, id=scope+':'+session.session_id;
    const key=await crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt']);
    const iv=crypto.getRandomValues(new Uint8Array(12));
    const data=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:new TextEncoder().encode(scope)},key,new TextEncoder().encode(JSON.stringify(session)));
    await op('readwrite',s=>s.put({id,scope,key,iv,data}));
    flush().catch(()=>{});
  }
  function notice(msg){let n=document.getElementById('bridge-outbox-status');if(!n){n=document.createElement('p');n.id='bridge-outbox-status';n.setAttribute('role','status');document.body.append(n);}n.textContent=msg;}
  EduEventBus.on('game_end',p=>{enqueue(p.session).then(()=>notice('기록 저장 완료 · 연결 시 자동 전송')).catch(()=>notice('기록 저장 실패 · 화면을 닫기 전에 다시 확인하세요.'));});
  window.addEventListener('online',()=>flush().catch(()=>{}));
  window.addEventListener('pageshow',()=>flush().catch(()=>{}));
  setInterval(()=>flush().catch(()=>{}),15000);
})();
