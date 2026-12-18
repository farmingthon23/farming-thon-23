"use strict";
const el=id=>document.getElementById(id);
let user, demo, batch=[], generation=0;
function say(t){el('notice').textContent=t}
function clear(){
  generation++;
  user=null; batch=[]; el('deck').replaceChildren(); el('summary').textContent='';

  for(const id of ['join','home','logout'])el(id).hidden=true;
  el('login').hidden=false;el('agree').checked=false; el('opt').checked=false;
  el('tag').selectedIndex=0; EduReels.init([]);
}
async function api(path,data){
 const r=await fetch('/api/v1/'+path,{method:data?'POST':'GET',headers:{'Content-Type':'application/json','X-Bridge':'09'},body:data?JSON.stringify(data):undefined,cache:'no-store'});
 if(r.status===401){clear();say('로그인이 필요해요.');}
 if(!r.ok)throw Error('request');
 return r.json();
}
function run(fn){return async()=>{try{await fn()}catch{say('처리를 완료하지 못했어요. 로그인과 연결 상태를 확인하세요.')}}}
function action(id,fn){el(id).onclick=run(fn)}
async function login(body){clear();await api('login',body);await refresh()}
el('auth').onsubmit=e=>{e.preventDefault();const [a,b]=e.target.elements;const data={email:a.value,password:b.value};e.target.reset();run(()=>login(data))()};
action('a',()=>login({account:'A'}));action('b',()=>login({account:'B'}));
action('logout',async()=>{clear();await api('logout',{});location.replace('/')});
action('signup',async()=>{
 if(!el('agree').checked)return say('먼저 동의 여부를 확인해 주세요.');
 const t=el('tag').value;
 await api('guardian/signup',{nickname:'보호자',regionCode:'demo',childId:user.child,childGrade:user.grade,supportTags:demo&&t?[t]:[],consentSigned:true});
 await refresh();
});
action('withdraw',async()=>{await api('withdraw',{});location.replace('/')});
action('example',async()=>{await api('example',{});await refresh()});
el('opt').onchange=run(async()=>{await api('preference',{enabled:el('opt').checked});await refresh()});
async function refresh(){
 const n=++generation, u=await api('me');if(n!==generation)return;
 if(!Object.hasOwn(u,'opt')){clear();say('보호자 계정으로 다시 로그인하세요.');return;}
 user=u; el('login').hidden=true;el('logout').hidden=false;
 el('join').hidden=u.consent;el('home').hidden=!u.consent;el('example').hidden=!demo;el('support').hidden=!demo;
 if(!u.consent)return say('기록 이용 동의를 확인해 주세요.');
 el('opt').checked=u.opt;
 const r=await api('report');if(n!==generation)return;
 el('summary').textContent='직접 플레이 · 수신 '+r.play.received+'판 · 유효한 완료 기록 '+r.play.sessionCount+'판'+(r.play.sessionCount?' · 힌트 후 해결 '+r.play.hintResolved+'문항':'')+(r.play.held?' · 제외 '+r.play.held+'판 ('+r.play.notice+')':'')+(u.examples?'  /  별도 합성 자료 · 두 게임, 이틀간 '+r.example.sessionCount+'판':'');
 say(u.examples?'별도 합성 이력을 불러왔어요. 직접 플레이한 기록과 분리됩니다.':'현재 계정의 기록입니다.');
 await deck(false)
}
async function deck(saved){
 const n=++generation;el('deck').replaceChildren();el('play').disabled=true;
 const {cards}=await api(saved?'care':'feed/shortform');if(n!==generation)return;
 batch=cards.map(c=>({...c,image:'/parent/feed/assets/cards/'+c.id.slice(-2)+'-'+c.type+'.png',alt:c.title}));
 el('count').textContent=(saved?'저장한 카드 ':'전체 피드 ')+cards.length+'장';
 for(const c of batch){
  const a=document.createElement('article'),img=new Image(),link=document.createElement('a'),btn=document.createElement('button');
  img.src=c.image;img.alt=c.title;link.textContent=c.institutionName+' 안내 ↗';link.href=c.targetUrl;link.target='_blank';link.rel='noopener noreferrer';
  btn.textContent='저장';btn.onclick=run(async()=>{await api('save',{id:c.id});btn.textContent='저장됨'});
  a.append(img);if(!saved)a.append(btn,'  ');a.append(link);el('deck').append(a);
 }
 EduReels.init(batch);el('play').disabled=!batch.length;
}
action('care',()=>deck(true));action('feed',()=>deck(false));action('play',()=>EduReels.open());
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
run(async()=>{
 demo=(await api('config')).USE_MOCK;
 el('env').textContent=demo?'로컬 시연 · 익명 예시':'개발 계정 · Supabase';
 el('local').hidden=!demo;el('auth').hidden=demo;
 await refresh()
})();
