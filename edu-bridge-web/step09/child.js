"use strict";
let user;
function say(t){document.getElementById('play-status').textContent=t;}
async function api(path,data){const r=await fetch('/api/v1/'+path,{method:data?'POST':'GET',headers:{'Content-Type':'application/json','X-Bridge':'09'},body:data?JSON.stringify(data):undefined,cache:'no-store'});if(!r.ok)throw Error('request');return r.json();}
window.currentPlayer=()=>({queue:user.queue,progress:{child_id:user.child,grade:user.grade,levels:{},runs_total:user.runs,runs_game:{...user.counts},last_form:{},baseline_ms:null,stars:0,cleared:{},played_day:{},last_game:null}});
const encode=b=>btoa(String.fromCharCode(...new Uint8Array(b)));
const bytes=s=>new TextEncoder().encode(s);
// 브라우저에는 계정별 암호문만 보관한다. 개인키는 서버 프로세스에 남는다.
window.finishGame=async(s,q)=>{
 try{
 if(!user||user.queue!==q)return;
 const pub=await crypto.subtle.importKey('spki',Uint8Array.from(atob(user.public),c=>c.charCodeAt(0)),{name:'RSA-OAEP',hash:'SHA-256'},false,['encrypt']);
 const key=await crypto.subtle.generateKey({name:'AES-GCM',length:256},true,['encrypt']);
 const iv=crypto.getRandomValues(new Uint8Array(12));
 const wrapped=await crypto.subtle.encrypt({name:'RSA-OAEP'},pub,await crypto.subtle.exportKey('raw',key));
 const data=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:bytes(q)},key,bytes(JSON.stringify(s)));
 localStorage.setItem('hg09.'+q+'.'+s.session_id, JSON.stringify({iv:encode(iv),wrapped:encode(wrapped),data:encode(data)}));
 await flush()
 }catch{say('전송을 확인하지 못했어요. 연결 후 재시도해 주세요.')}
};
async function flush(){
 if(!user?.consent)return;
 const q=user.queue;
 for(const k of Object.keys(localStorage).filter(k=>k.startsWith('hg09.'+q+'.'))){
   if(user?.queue!==q)return;
   await api('sessions',JSON.parse(localStorage.getItem(k))); localStorage.removeItem(k)
 }

}

window.bridgeChildReady=api('me').then(u=>{user=u;flush().catch(()=>say('연결 후 재시도해 주세요.'));return u;});
window.addEventListener('online',()=>flush().catch(()=>say('연결 후 재시도해 주세요.')));
