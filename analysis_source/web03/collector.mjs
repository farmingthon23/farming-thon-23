// 개발용 독립 수집기. 실제 게임 이벤트 이름이나 API 주소를 가정하지 않는다.
const copy = x => structuredClone(x);
const privateKeys = new Set(['nickname','regionCode','supportTags','consentSigned','token','access_token','authorization','birthDate','birthdate','email','name','childName','child_name','phone']);
function clean(x){if(Array.isArray(x))return x.map(clean);if(x&&typeof x==='object')return Object.fromEntries(Object.entries(x).filter(([k])=>!privateKeys.has(k)).map(([k,v])=>[k,clean(v)]));return x;}
// 17번 수정: 서버가 필수로 요구하는 schema_version 을 보낸다 (전에는 빠져서 서버가 422 로 거절). 선택 항목 stopped_early 도 보존한다 (조기 종료 표시에 쓰임).
const optional=['stopped_early'];
const fields='schema_version session_id child_id grade game_id domain started_at duration_ms level form_id session_no_overall session_no_game status level_result device app_version motor_baseline_ms summary trials'.split(' ');
export function payload(s,account){
 if(!account?.childId||![1,2,3].includes(account.childGrade)||!account.owner)throw Error('검증된 계정 필요');
 if(s.child_id!==account.childId || (s.grade!=null&&s.grade!==account.childGrade))throw Error('자녀 불일치');
 const p=clean(Object.fromEntries([...fields,...optional].filter(k=>k in s).map(k=>[k,s[k]])));p.grade=account.childGrade;
 if(fields.some(k=>!(k in p))||!p.session_id||!Array.isArray(p.trials)||!Number.isFinite(Date.parse(p.started_at))||!Number.isInteger(p.level)||p.level<1||p.level>10||!['A','B','C'].includes(p.form_id)||!['session_no_game','session_no_overall'].every(k=>Number.isInteger(p[k])&&p[k]>0))throw Error('세션 필드 오류');
 if(new Set(p.trials.map(t=>t.trial_no)).size!==p.trials.length)throw Error('중복 문항');return p;
}
// 저장소는 한 트랜잭션에서 진행 기록과 대기 기록을 변경한다.
export class MemoryStore { constructor(){this.rows=new Map();} async change(id,fn){const next=fn(copy(this.rows.get(id)));if(next===undefined)this.rows.delete(id);else this.rows.set(id,copy(next));return copy(next);} async list(){return copy([...this.rows.values()]);}}
export class IndexedStore {
 constructor(db){this.db=db;}
 static open(name='hangeoreum-dev03'){return new Promise((resolve,reject)=>{const r=indexedDB.open(name,1);r.onupgradeneeded=()=>r.result.createObjectStore('records',{keyPath:'id'});r.onsuccess=()=>resolve(new IndexedStore(r.result));r.onerror=()=>reject(r.error);});}
 change(id,fn){return new Promise((resolve,reject)=>{const tx=this.db.transaction('records','readwrite'),s=tx.objectStore('records'),r=s.get(id);let next,err; r.onsuccess=()=>{try{next=fn(r.result);if(next===undefined)s.delete(id);else s.put(next);}catch(e){err=e;tx.abort();}};tx.oncomplete=()=>resolve(next);tx.onabort=tx.onerror=()=>reject(err||tx.error);});}
 list(){return new Promise((resolve,reject)=>{const tx=this.db.transaction('records'),r=tx.objectStore('records').getAll();r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});}
}
export class Collector {
 constructor(store,account,send){this.store=store;this.account=copy(account);this.send=send;this.busy=false;}
 async save(s,final=false){const p=payload(s,this.account),id=p.session_id,owner=this.account.owner;
 if(final&&!['completed','abandoned'].includes(p.status))throw Error('종료 상태 필요');
 return this.store.change(id,old=>{if(old&&(old.owner!==owner||old.payload.child_id!==p.child_id))throw Error('계정 충돌');if(old&&old.state!=='draft'){if(JSON.stringify(old.payload)!==JSON.stringify(p))throw Error('동일 ID 내용 충돌');return old;}if(old){for(const k of ['started_at','game_id','level','form_id','session_no_game','session_no_overall'])if(old.payload[k]!==p[k])throw Error('고정 필드 변경');if(p.trials.length<old.payload.trials.length)throw Error('문항 손실');}return {id,owner,payload:p,state:final?'queued':'draft'};});}
 async flush(){if(this.busy)return;this.busy=true;try{for(const r of await this.store.list()){if(r.owner!==this.account.owner||r.payload.child_id!==this.account.childId||r.state!=='queued')continue;
 // 다중 탭 잠금은 Web Locks가 있는 환경에서만 보장한다.
 const work=async()=>{const current=(await this.store.list()).find(x=>x.id===r.id);if(current?.state!=='queued')return;let ack;try{ack=await this.send(copy(r.payload));}catch{return;}if(ack?.stored===true&&ack.session_id===r.id)await this.store.change(r.id,x=>({...x,state:'acked'}));else if([400,401,403,409,422].includes(ack?.status))await this.store.change(r.id,x=>({...x,state:'blocked'}));};
 if(globalThis.navigator?.locks)await navigator.locks.request('hangeoreum:'+r.id,work);else await work();
 }}finally{this.busy=false;}}
 async pending(){return (await this.store.list()).filter(r=>r.owner===this.account.owner&&r.payload.child_id===this.account.childId&&r.state==='queued').length;}
}
// 실제 게임 연결 시 완성 세션 콜백 하나만 연결한다. 자동 복구는 호출자가 계정 검증 후 등록한다.
export function attachRecovery(collector,target=globalThis){const f=()=>collector.flush();target.addEventListener('online',f);void f();return ()=>target.removeEventListener('online',f);}
